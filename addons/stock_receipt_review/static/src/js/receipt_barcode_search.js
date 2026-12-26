/** @odoo-module **/

import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";


export class ReceiptBarcodeSearchField extends Component {
    static template = "stock_receipt_review.ReceiptBarcodeSearchField";
    static props = { ...standardFieldProps };

    setup() {
        this.inputRef = useRef("input");
        this.state = useState({ value: this.props.value || "" });
        this.formRoot = null;
        this.observer = null;
        this.searchTimer = null;
        this.searchRun = 0;
        this.searchPage = null;

        onMounted(() => {
            this.formRoot = this.inputRef.el.closest(".o_form_view");
            this.applyFilter();
            if (this.formRoot) {
                this.observer = new MutationObserver(() => this.applyFilter());
                this.observer.observe(this.formRoot, { childList: true, subtree: true });
            }
        });
        onWillUnmount(() => {
            this.observer?.disconnect();
            clearTimeout(this.searchTimer);
        });
    }

    onInput(event) {
        this.state.value = event.target.value;
        this.applyFilter(event.target.value);
        clearTimeout(this.searchTimer);
        const run = ++this.searchRun;
        this.searchTimer = setTimeout(() => {
            this.searchTimer = null;
            this.searchAllPages(run);
        }, 120);
    }

    onKeydown(event) {
        if (event.key === "Enter" || (event.key === "Tab" && event.target.value)) {
            event.preventDefault();
            event.stopPropagation();
            this.state.value = event.target.value;
            clearTimeout(this.searchTimer);
            this.searchAllPages(++this.searchRun);
        }
    }

    applyFilter(value = this.state.value) {
        if (!this.formRoot) {
            return;
        }
        const term = String(value || "").trim().toLowerCase();
        const records = new Map((this.moveList?.records || []).map(record => [String(record.id), record]));
        for (const row of this.formRoot.querySelectorAll(
            "[name='move_ids_without_package'] tr.o_data_row"
        )) {
            const record = records.get(row.dataset.id);
            const barcode = record ? this.recordBarcodes(record) : this.normalize(
                row.querySelector("td[name='reception_product_barcode']")?.textContent
            );
            const editing = record && record === this.moveList?.editedRecord;
            row.classList.toggle("d-none", Boolean(term) && !barcode.includes(term) && !editing);
        }
    }

    get moveList() {
        return this.props.record?.data?.move_ids_without_package;
    }

    get currentPage() {
        const list = this.moveList;
        if (!list) {
            return null;
        }
        return {
            offset: list.offset,
            limit: list.limit,
        };
    }

    normalize(value) {
        return String(value || "")
            .trim()
            .toLowerCase();
    }

    pageContains(term) {
        const normalizedTerm = this.normalize(term);
        return Boolean(
            this.moveList?.records?.some((record) =>
                this.recordBarcodes(record).includes(normalizedTerm)
            )
        );
    }

    recordBarcodes(record) {
        return this.normalize(record.data.reception_search_barcodes || record.data.reception_product_barcode);
    }

    leaveSearchEditMode(list) {
        return list.leaveEditMode({ validate: true, canAbandon: false });
    }

    async searchAllPages(run) {
        const term = this.normalize(this.state.value);
        const list = this.moveList;
        if (!list || typeof list.load !== "function") {
            return;
        }

        if (!term) {
            await this.restoreSearchPage(run);
            return;
        }

        if (!this.searchPage) {
            this.searchPage = this.currentPage;
        }
        if (!this.searchPage || run !== this.searchRun) {
            return;
        }

        const canProceed = await this.leaveSearchEditMode(list);
        if (!canProceed || run !== this.searchRun) {
            return;
        }

        const pageSize = this.searchPage.limit || list.limit;
        const total = list.count;
        let matchingOffset = null;

        for (let offset = 0; offset < total; offset += pageSize) {
            if (run !== this.searchRun) {
                return;
            }
            await list.load({ offset, limit: pageSize });
            if (run !== this.searchRun) {
                return;
            }
            if (this.pageContains(term)) {
                matchingOffset = offset;
                break;
            }
        }

        if (matchingOffset === null && run === this.searchRun) {
            await list.load(this.searchPage);
        }
        if (run === this.searchRun) {
            this.applyFilter(term);
        }
    }

    async restoreSearchPage(run) {
        const page = this.searchPage;
        this.searchPage = null;
        if (page && this.moveList && run === this.searchRun) {
            const canProceed = await this.leaveSearchEditMode(this.moveList);
            if (canProceed && run === this.searchRun) {
                await this.moveList.load(page);
            }
        }
        if (run === this.searchRun) {
            this.applyFilter("");
        }
    }
}

registry.category("fields").add("stock_receipt_barcode_search", {
    component: ReceiptBarcodeSearchField,
    displayName: "Búsqueda de código de barras en recepción",
    supportedTypes: ["char"],
});
