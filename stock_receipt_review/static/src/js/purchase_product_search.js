/** @odoo-module **/

import { onWillUnmount, onWillUpdateProps } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { registry } from "@web/core/registry";
import { ReceiptBarcodeSearchField } from "./receipt_barcode_search";

export class PurchaseProductSearchField extends ReceiptBarcodeSearchField {
    static template = "stock_receipt_review.PurchaseProductSearchField";

    setup() {
        super.setup();
        this.searchQueue = Promise.resolve();
        this.destroyed = false;
        this.notification = useService("notification");
        onWillUnmount(() => { this.destroyed = true; this.searchRun++; });
        onWillUpdateProps((nextProps) => {
            if (nextProps.record.id !== this.props.record.id || nextProps.record.resId !== this.props.record.resId) {
                clearTimeout(this.searchTimer);
                this.searchRun++;
                this.searchPage = null;
                this.state.value = "";
            }
        });
    }

    get moveList() {
        return this.props.record?.data?.order_line;
    }

    normalize(value) {
        return String(value || "").trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    }

    recordText(record) {
        const data = record.data;
        const productName = Array.isArray(data.product_id) ? data.product_id[1] : "";
        return this.normalize([data.purchase_search_text, data.name, productName].filter(Boolean).join(" "));
    }

    pageContains(term) {
        const terms = this.normalize(term).split(/\s+/).filter(Boolean);
        return Boolean(this.moveList?.records?.some((record) => terms.every((part) => this.recordText(record).includes(part))));
    }

    applyFilter(value = this.state.value) {
        if (!this.formRoot) return;
        const term = this.normalize(value);
        const records = new Map((this.moveList?.records || []).map((record) => [String(record.id), record]));
        for (const row of this.formRoot.querySelectorAll("[name='order_line'] tr.o_data_row")) {
            const record = records.get(row.dataset.id);
            const text = record ? this.recordText(record) : this.normalize(row.textContent);
            const matches = term.split(/\s+/).filter(Boolean).every((part) => text.includes(part));
            const editing = record && record === this.moveList?.editedRecord;
            row.classList.toggle("d-none", Boolean(term) && !matches && !editing);
        }
    }

    leaveSearchEditMode(list) {
        // Never abandon an incomplete draft line to move between pages.
        return list.leaveEditMode({ validate: true, canAbandon: false });
    }

    async searchAllPages(run) {
        // Serialize loads of the same editable one2many: an old request must
        // finish before a new query moves to another page.
        this.searchQueue = this.searchQueue.catch(() => {}).then(async () => {
            if (this.destroyed || run !== this.searchRun) return;
            if (this.moveList && this.moveList.count <= this.moveList.limit && !this.searchPage) {
                this.applyFilter();
                return;
            }
            await super.searchAllPages(run);
        }).catch(() => {
            if (!this.destroyed && run === this.searchRun) {
                this.notification.add("No se pudo completar la búsqueda. Reintenta sin cerrar la orden.", { type: "danger" });
            }
        });
        return this.searchQueue;
    }

    onKeydown(event) {
        if (!["Enter", "Tab"].includes(event.key)) return;
        if (!event.target.value.trim()) return;
        event.preventDefault();
        event.stopPropagation();
        this.state.value = event.target.value;
        clearTimeout(this.searchTimer);
        this.searchAllPages(++this.searchRun);
    }
}

registry.category("fields").add("purchase_receipt_product_search", {
    component: PurchaseProductSearchField,
    displayName: "Búsqueda de productos en orden de compra",
    supportedTypes: ["char"],
});
