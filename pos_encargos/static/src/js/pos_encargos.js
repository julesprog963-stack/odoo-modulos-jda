/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { Order, Orderline } from "@point_of_sale/app/store/models";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { ConfirmPopup } from "@point_of_sale/app/utils/confirm_popup/confirm_popup";

const STATE_LABELS = {
    pending: "Encargo",
    purchased: "En compra",
    received: "Recibido",
    received_informed: "Recibido - Enterado",
    received_message: "Recibido - Mensaje",
    partial: "Recibido parcial",
    partial_message: "Parcial - Mensaje",
    partial_reorder: "Parcial - Reencargo",
    not_received: "No llegó",
    not_received_message: "No llegó - Mensaje",
    not_received_reorder: "No llegó - Reencargo",
    called: "Llamado",
    message: "Mensaje",
    undefined: "Indefinido",
    refund: "Devolución",
    delivered: "Entregado",
    cancelled: "Cancelado",
};

function defaultExpectedDate() {
    const d = new Date();
    d.setDate(d.getDate() + 7);
    return d.toISOString().slice(0, 10);
}

function emptyLine(previousLine = null) {
    return {
        supplierId: previousLine?.supplierId ? String(previousLine.supplierId) : "",
        supplierLocationId: previousLine?.supplierLocationId ? String(previousLine.supplierLocationId) : "",
        expectedDate: previousLine?.expectedDate || defaultExpectedDate(),
        productName: "",
        motorcycleModel: previousLine?.motorcycleModel || "",
        motorcycleYear: previousLine?.motorcycleYear || "",
        barcode: "",
        quantity: "1",
    };
}

function buildBarcodeUrl(folio) {
    if (!folio) {
        return "";
    }
    return `/report/barcode/?barcode_type=Code128&value=${encodeURIComponent(
        folio
    )}&width=600&height=140&humanreadable=0&quiet=0`;
}

function phoneDigits(value) {
    return value.replace(/\D/g, "");
}

function phoneConfirmationError(phone, confirmation) {
    if (!/^\+?[\d ()-]+$/.test(phone) || !/^\d{10,15}$/.test(phoneDigits(phone))) {
        return _t("Capture un teléfono de 10 dígitos o incluya el código de país.");
    }
    if (!confirmation.trim()) {
        return _t("Vuelva a escribir el teléfono para confirmarlo.");
    }
    if (!/^\+?[\d ()-]+$/.test(confirmation.trim()) || phoneDigits(phone) !== phoneDigits(confirmation)) {
        return _t("Los teléfonos no coinciden. Revise ambos números.");
    }
    return "";
}

class EncargoCreatePopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoCreatePopup";
    static defaultProps = {
        title: _t("Crear encargo"),
        confirmText: _t("Preparar anticipo"),
        cancelText: _t("Cancelar"),
        suppliers: [],
        mode: "create",
        encargo: null,
        initialLine: null,
    };

    get phoneMismatch() {
        const confirmation = this.state.phoneConfirmation.trim();
        return Boolean(confirmation) && phoneDigits(this.state.customerPhone) !== phoneDigits(confirmation);
    }

    setup() {
        super.setup();
        const isAddMode = this.props.mode === "add_line";
        this.state = useState({
            customerName: this.props.encargo?.customer_name || "",
            phoneConfirmation: "",
            customerPhone: this.props.encargo?.customer_phone || "",
            amount: isAddMode ? "0" : "0",
            lines: [emptyLine(this.props.initialLine || null)],
            validationMessage: "",
        });
    }

    get isAddMode() {
        return this.props.mode === "add_line";
    }

    get popupTitle() {
        return this.isAddMode
            ? _t("Agregar pieza a %s", this.props.encargo?.name || "")
            : this.props.title;
    }

    get effectiveConfirmText() {
        if (!this.isAddMode) {
            return this.props.confirmText;
        }
        return Number(this.state.amount || 0) > 0
            ? _t("Preparar anticipo adicional")
            : _t("Agregar pieza(s) al folio");
    }

    addLine() {
        const lastLine = this.state.lines[this.state.lines.length - 1] || null;
        this.state.lines.push(emptyLine(lastLine));
    }

    removeLine(index) {
        if (this.state.lines.length > 1) {
            this.state.lines.splice(index, 1);
        }
    }

    supplierFor(line) {
        return this.props.suppliers.find((item) => item.id === Number(line.supplierId || 0));
    }

    hasMultipleLocations(line) {
        return Boolean(this.supplierFor(line)?.multi_location);
    }

    locationsFor(line) {
        return this.supplierFor(line)?.locations || [];
    }

    isSameId(a, b) {
        return Boolean(a) && String(a) === String(b);
    }

    onSupplierChanged(line, ev) {
        if (ev?.target) {
            line.supplierId = ev.target.value || "";
        }
        line.supplierLocationId = "";
    }

    onLocationChanged(line, ev) {
        if (ev?.target) {
            line.supplierLocationId = ev.target.value || "";
        }
    }

    async confirm() {
        const payload = this.getPayload();
        const error = (!this.isAddMode && phoneConfirmationError(payload.customer_phone, this.state.phoneConfirmation)) ||
            validateCreateEncargoPayload(payload, this.props.suppliers, this.isAddMode);
        if (error) {
            this.state.validationMessage = error;
            return;
        }
        return super.confirm(...arguments);
    }

    dismissValidation() {
        this.state.validationMessage = "";
    }

    getPayload() {
        return {
            customer_name: this.state.customerName.trim(),
            customer_phone: this.state.customerPhone.trim(),
            amount: Number(this.state.amount || 0),
            lines: this.state.lines.map((line) => {
                const supplierId = Number(line.supplierId || 0);
                const supplier = this.props.suppliers.find((item) => item.id === supplierId);
                return {
                    supplier_id: supplierId,
                    supplier_name: supplier?.display_name || "",
                    supplier_location_id: Number(line.supplierLocationId || 0),
                    supplier_location_name:
                        this.locationsFor(line).find(
                            (item) => item.id === Number(line.supplierLocationId || 0)
                        )?.name || "",
                    expected_date: line.expectedDate || false,
                    product_name: line.productName.trim(),
                    motorcycle_model: line.motorcycleModel.trim(),
                    motorcycle_year: line.motorcycleYear.trim(),
                    barcode: line.barcode.trim(),
                    quantity: Number(line.quantity || 0),
                };
            }),
        };
    }
}

class EncargoBrowserPopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoBrowserPopup";
    static defaultProps = {
        title: _t("Consultar encargos"),
        encargos: [],
        formatCurrency: (amount) => amount,
        searchFn: null,
        updatePhoneFn: null,
    };

    get phoneMismatch() {
        const confirmation = this.state.phoneConfirmation.trim();
        return Boolean(confirmation) && phoneDigits(this.state.editingPhoneValue) !== phoneDigits(confirmation);
    }

    setup() {
        super.setup();
        this.searchInput = useRef("searchInput");
        this.state = useState({
            term: "",
            stateFilter: "all",
            encargos: this.props.encargos || [],
            loading: false,
            editingPhoneEncargoId: null,
            editingPhoneValue: "",
            phoneConfirmation: "",
            phoneError: "",
        });
        this._searchTimer = null;
        onMounted(() => {
            this.searchInput.el?.focus();
        });
        onWillUnmount(() => {
            if (this._searchTimer) {
                clearTimeout(this._searchTimer);
            }
        });
    }

    onTermInput() {
        if (this._searchTimer) {
            clearTimeout(this._searchTimer);
        }
        this._searchTimer = setTimeout(() => this.runSearch(), 250);
    }

    onSearchKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            if (this._searchTimer) {
                clearTimeout(this._searchTimer);
            }
            this.runSearch();
        }
    }

    setFilter(filterKey) {
        this.state.stateFilter = filterKey;
        this.runSearch();
    }

    async runSearch() {
        if (!this.props.searchFn) {
            return;
        }
        this.state.loading = true;
        try {
            const results = await this.props.searchFn(this.state.term, this.state.stateFilter);
            this.state.encargos = results || [];
        } finally {
            this.state.loading = false;
        }
    }

    get visibleEncargos() {
        return this.state.encargos || [];
    }

    stateLabel(state) {
        return STATE_LABELS[state] || state;
    }

    badgeClass(state) {
        return `pos-encargo-badge pos-encargo-badge-${state || "pending"}`;
    }

    readyPaidLines(encargo) {
        return (encargo.lines || []).filter((line) => line.can_deliver);
    }

    canClientReject(line) {
        return (
            Number(line.quantity_ready || 0) > 0 &&
            [
                "received",
                "received_informed",
                "received_message",
                "partial",
                "partial_message",
                "partial_reorder",
                "called",
                "message",
                "undefined",
            ].includes(line.state)
        );
    }

    startEditPhone(encargo) {
        this.state.editingPhoneEncargoId = encargo.id;
        this.state.editingPhoneValue = encargo.customer_phone || "";
        this.state.phoneConfirmation = "";
        this.state.phoneError = "";
    }

    cancelEditPhone() {
        this.state.editingPhoneEncargoId = null;
        this.state.editingPhoneValue = "";
        this.state.phoneConfirmation = "";
        this.state.phoneError = "";
    }

    async savePhone(encargo) {
        if (!this.props.updatePhoneFn) {
            return;
        }
        const phone = (this.state.editingPhoneValue || "").trim();
        if (phone === (encargo.customer_phone || "").trim()) {
            this.cancelEditPhone();
            return;
        }
        this.state.phoneError = phoneConfirmationError(phone, this.state.phoneConfirmation);
        if (this.state.phoneError) {
            return;
        }
        try {
            const updated = await this.props.updatePhoneFn(encargo.id, phone);
            if (updated) {
                const idx = this.state.encargos.findIndex((item) => item.id === encargo.id);
                if (idx >= 0) {
                    this.state.encargos[idx] = updated;
                }
            }
            this.cancelEditPhone();
        } catch (error) {
            this.state.phoneError = error.message || _t("No se pudo actualizar el teléfono.");
        }
    }

    select(encargo, line, action) {
        this.props.close({ confirmed: true, payload: { encargo, line, action } });
    }
}

class EncargoAmountPopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoAmountPopup";
    static defaultProps = {
        title: _t("Importe"),
        confirmText: _t("Aceptar"),
        cancelText: _t("Cancelar"),
        amount: 0,
        maxAmount: 0,
        reasonRequired: false,
        defaultReason: "",
        hint: "",
    };

    setup() {
        super.setup();
        this.state = useState({
            amount: String(this.props.amount || 0),
            reason: this.props.defaultReason || "",
            validationMessage: "",
        });
    }

    async confirm() {
        const { amount, reason } = this.getPayload();
        if (!Number.isFinite(amount) || amount <= 0) {
            this.state.validationMessage = _t("Capture un importe mayor a cero.");
            return;
        }
        if (this.props.maxAmount > 0 && amount > this.props.maxAmount + 0.0001) {
            this.state.validationMessage = _t("El importe no puede superar el máximo permitido.");
            return;
        }
        if (this.props.reasonRequired && !reason) {
            this.state.validationMessage = _t("Capture el motivo obligatorio de la devolución.");
            return;
        }
        this.state.validationMessage = "";
        return super.confirm(...arguments);
    }

    getPayload() {
        return {
            amount: Number(this.state.amount || 0),
            reason: this.state.reason.trim(),
        };
    }
}

class EncargoSettlementPopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoSettlementPopup";
    static defaultProps = {
        title: _t("Pieza liquidada"),
        line: null,
        amount: 0,
        formatCurrency: (amount) => amount,
    };

    setup() {
        super.setup();
        this.state = useState({ pickedUpBy: "" });
    }

    select(action) {
        this.props.close({
            confirmed: true,
            payload: { action, pickedUpBy: this.state.pickedUpBy.trim() },
        });
    }
}

class EncargoDeliverPopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoDeliverPopup";
    static defaultProps = {
        title: _t("Confirmar entrega"),
        confirmText: _t("Entregar"),
        cancelText: _t("Cancelar"),
        encargo: null,
        summaryLines: [],
    };

    setup() {
        super.setup();
        this.state = useState({
            pickedUpBy: "",
            note: "",
        });
    }

    getPayload() {
        return {
            picked_up_by: this.state.pickedUpBy.trim(),
            note: this.state.note.trim(),
        };
    }
}

class EncargoRejectChoicePopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoRejectChoicePopup";
    static defaultProps = {
        title: _t("Pieza rechazada por el cliente"),
        encargo: null,
        line: null,
        formatCurrency: (amount) => amount,
    };

    setup() {
        super.setup();
        this.state = useState({
            note: _t("Cliente ya no quiere la pieza (quedó en tienda)"),
        });
    }

    choose(mode) {
        this.props.close({
            confirmed: true,
            payload: {
                mode,
                note: this.state.note.trim(),
            },
        });
    }
}

class EncargoEditPopup extends AbstractAwaitablePopup {
    static template = "pos_encargos.EncargoEditPopup";
    static defaultProps = {
        title: _t("Editar pedido"),
        confirmText: _t("Guardar cambios"),
        cancelText: _t("Cancelar"),
        encargo: null,
        suppliers: [],
        formatCurrency: (amount) => amount,
    };

    get phoneMismatch() {
        const confirmation = this.state.phoneConfirmation.trim();
        return Boolean(confirmation) && phoneDigits(this.state.customerPhone) !== phoneDigits(confirmation);
    }

    setup() {
        super.setup();
        const encargo = this.props.encargo || {};
        const openLines = encargo.lines || [];
        const editable = [];
        const locked = [];
        for (const item of openLines) {
            if (item.edit_mode === "full" || item.edit_mode === "missing_only") {
                const qtyVal =
                    item.edit_mode === "missing_only"
                        ? Number(item.quantity_remaining || 0)
                        : Number(item.quantity || 1);
                editable.push({
                    uid: `line-${item.id}`,
                    lineId: item.id,
                    editMode: item.edit_mode,
                    lineState: item.state,
                    receivedQty: Number(item.quantity_received || 0),
                    missingQty: Number(item.quantity_remaining || 0),
                    supplierId: item.supplier_id ? String(item.supplier_id) : "",
                    supplierLocationId: item.supplier_location_id ? String(item.supplier_location_id) : "",
                    expectedDate: item.expected_date || defaultExpectedDate(),
                    productName: item.product_name || "",
                    motorcycleModel: item.motorcycle_model || "",
                    motorcycleYear: item.motorcycle_year || "",
                    barcode: item.barcode || "",
                    quantity: String(qtyVal),
                    removed: false,
                    isNew: false,
                });
            } else {
                locked.push(item);
            }
        }
        this.state = useState({
            customerName: encargo.customer_name || "",
            phoneConfirmation: "",
            customerPhone: encargo.customer_phone || "",
            editableLines: editable,
            lockedLines: locked,
            validationMessage: "",
            nextNewSeq: 1,
        });
    }

    get popupTitle() {
        return _t("Editar pedido %s", this.props.encargo?.name || "");
    }

    supplierFor(line) {
        return this.props.suppliers.find((item) => item.id === Number(line.supplierId || 0));
    }

    hasMultipleLocations(line) {
        return Boolean(this.supplierFor(line)?.multi_location);
    }

    locationsFor(line) {
        return this.supplierFor(line)?.locations || [];
    }

    isSameId(a, b) {
        return Boolean(a) && String(a) === String(b);
    }

    onSupplierChanged(line, ev) {
        if (ev?.target) {
            line.supplierId = ev.target.value || "";
        }
        line.supplierLocationId = "";
    }

    onLocationChanged(line, ev) {
        if (ev?.target) {
            line.supplierLocationId = ev.target.value || "";
        }
    }

    addLine() {
        const refRow =
            [...this.state.editableLines].reverse().find((r) => !r.removed) ||
            this.state.lockedLines[this.state.lockedLines.length - 1];
        const seed = refRow
            ? {
                  supplierId: refRow.supplierId || refRow.supplier_id || "",
                  supplierLocationId: refRow.supplierLocationId || refRow.supplier_location_id || "",
                  expectedDate: refRow.expectedDate || refRow.expected_date || defaultExpectedDate(),
                  motorcycleModel: refRow.motorcycleModel || refRow.motorcycle_model || "",
                  motorcycleYear: refRow.motorcycleYear || refRow.motorcycle_year || "",
              }
            : null;
        const fresh = emptyLine(seed);
        this.state.editableLines.push({
            ...fresh,
            uid: `new-${this.state.nextNewSeq++}`,
            lineId: null,
            editMode: "new",
            lineState: "pending",
            receivedQty: 0,
            missingQty: 0,
            removed: false,
            isNew: true,
        });
    }

    toggleRemoveLine(row) {
        if (row.isNew) {
            const idx = this.state.editableLines.indexOf(row);
            if (idx >= 0) {
                this.state.editableLines.splice(idx, 1);
            }
            return;
        }
        row.removed = !row.removed;
    }

    dismissValidation() {
        this.state.validationMessage = "";
    }

    stateLabel(state) {
        return STATE_LABELS[state] || state;
    }

    _serializeRow(row) {
        const supplierId = Number(row.supplierId || 0);
        return {
            line_id: row.lineId || false,
            remove: Boolean(row.removed),
            supplier_id: supplierId,
            supplier_location_id: Number(row.supplierLocationId || 0),
            expected_date: row.expectedDate || false,
            product_name: (row.productName || "").trim(),
            motorcycle_model: (row.motorcycleModel || "").trim(),
            motorcycle_year: (row.motorcycleYear || "").trim(),
            barcode: (row.barcode || "").trim(),
            quantity: Number(row.quantity || 0),
        };
    }

    get phoneChanged() {
        return this.state.customerPhone.trim() !== (this.props.encargo.customer_phone || "").trim();
    }

    async confirm() {
        const customerName = (this.state.customerName || "").trim();
        const customerPhone = (this.state.customerPhone || "").trim();
        if (!customerName) {
            this.state.validationMessage = _t("Capture el nombre del cliente.");
            return;
        }
        if (this.phoneChanged) {
            const error = phoneConfirmationError(customerPhone, this.state.phoneConfirmation);
            if (error) {
                this.state.validationMessage = error;
                return;
            }
        }
        const activeEditable = this.state.editableLines.filter((r) => !r.removed);
        if (!this.state.lockedLines.length && !activeEditable.length) {
            this.state.validationMessage = _t(
                "El folio debe conservar al menos una pieza activa. Para cancelarlo completo, use Cancelar o Devolver."
            );
            return;
        }
        const serializedActive = activeEditable.map((r) => this._serializeRow(r));
        if (serializedActive.length) {
            const lineError = validateCreateEncargoPayload(
                { customer_name: customerName, customer_phone: customerPhone, amount: 0, lines: serializedActive },
                this.props.suppliers,
                true
            );
            if (lineError) {
                this.state.validationMessage = lineError;
                return;
            }
        }
        this.state.validationMessage = "";
        return super.confirm(...arguments);
    }

    getPayload() {
        const updates = [];
        const newLines = [];
        for (const row of this.state.editableLines) {
            const data = this._serializeRow(row);
            if (row.isNew) {
                if (!row.removed) {
                    delete data.line_id;
                    delete data.remove;
                    newLines.push(data);
                }
            } else {
                updates.push(data);
            }
        }
        return {
            customer_name: (this.state.customerName || "").trim(),
            customer_phone: (this.state.customerPhone || "").trim(),
            updates,
            new_lines: newLines,
        };
    }
}

function showError(component, body) {
    component.popup.add(ErrorPopup, { title: _t("Encargos"), body });
}

function roundCurrency(pos, amount) {
    const rounding = pos.currency.rounding || 0.01;
    return Math.round(Number(amount || 0) / rounding) * rounding;
}

function validateCreateEncargoPayload(payload, suppliers, isAddMode = false) {
    if (!isAddMode) {
        if (!payload.customer_name) {
            return _t("Capture el nombre del cliente.");
        }
        if (!payload.customer_phone) {
            return _t("Capture el teléfono del cliente.");
        }
        if (!Number.isFinite(payload.amount) || payload.amount <= 0) {
            return _t("Capture un anticipo mayor a cero.");
        }
    } else if (!Number.isFinite(payload.amount) || payload.amount < 0) {
        return _t("El anticipo adicional no puede ser negativo.");
    }
    if (!payload.lines.length) {
        return _t("Agregue al menos una pieza.");
    }
    for (let i = 0; i < payload.lines.length; i++) {
        const line = payload.lines[i];
        const idx = i + 1;
        if (!line.supplier_id) {
            return _t("Seleccione el proveedor en la pieza %s.", idx);
        }
        const supplier = suppliers.find((item) => item.id === line.supplier_id);
        if (supplier?.multi_location && !line.supplier_location_id) {
            return _t("Seleccione la ubicación de %s en la pieza %s.", supplier.display_name, idx);
        }
        if (!line.product_name) {
            return _t("Capture el nombre de la pieza %s.", idx);
        }
        if (!line.motorcycle_model) {
            return _t("Capture el modelo de la moto en la pieza %s.", idx);
        }
        if (!line.barcode) {
            return _t("Capture el código de producto (obligatorio) en la pieza %s.", idx);
        }
        if (!Number.isFinite(line.quantity) || line.quantity <= 0) {
            return _t("Capture una cantidad mayor a cero en la pieza %s.", idx);
        }
        if (!line.expected_date) {
            return _t("Capture la fecha esperada en la pieza %s.", idx);
        }
    }
    return "";
}

async function confirmExistingBarcodes(component, lines) {
    for (const line of lines) {
        if (!line.barcode) {
            continue;
        }
        const matches = await component.orm.call("pos.encargo", "pos_find_existing_products", [
            line.barcode,
        ]);
        const available = matches.find((item) => item.qty_available > 0);
        if (available) {
            const choice = await component.popup.add(ConfirmPopup, {
                title: _t("Código de producto existente"),
                body: _t(
                    "El código %s pertenece a %s y tiene %s unidad(es) disponibles. Continuar como encargo sólo si no se venderá la existencia.",
                    line.barcode,
                    available.name,
                    available.qty_available
                ),
                confirmText: _t("Continuar como encargo"),
                cancelText: _t("Volver al PDV"),
            });
            if (!choice.confirmed) {
                return false;
            }
        }
    }
    return true;
}

async function getPosProductById(pos, productId) {
    const id = Number(Array.isArray(productId) ? productId[0] : productId);
    if (!id) {
        return null;
    }
    if (typeof pos.getProductById === "function") {
        return await pos.getProductById(id);
    }
    if (typeof pos.db?.get_product_by_id === "function") {
        return pos.db.get_product_by_id(id);
    }
    if (pos.db?.product_by_id?.[id]) {
        return pos.db.product_by_id[id];
    }
    const model = pos.models?.["product.product"];
    if (typeof model?.get === "function") {
        return model.get(id);
    }
    return Array.isArray(model) ? model.find((product) => product.id === id) : null;
}

function hasEncargoOperation(order) {
    return Boolean(
        order.pos_encargo_payload ||
            order.get_orderlines().some((line) => line.pos_encargo_action)
    );
}

async function addTechnicalLine(order, product, amount, action, note) {
    const existing = new Set(order.get_orderlines());
    const lineAmount = action === "refund" ? -Math.abs(amount) : Math.abs(amount);
    const added = await order.add_product(product, {
        price: lineAmount,
        quantity: 1,
        discount: 0,
        merge: false,
        tax_ids: [],
        extras: { price_type: "manual", pos_encargo_action: action },
    });
    const line =
        added ||
        order.get_selected_orderline?.() ||
        order.get_orderlines().find((candidate) => !existing.has(candidate));
    if (line) {
        line.pos_encargo_action = action;
        line.tax_ids = [];
        line.set_discount(0);
        line.set_unit_price(lineAmount);
        line.set_customer_note(note);
    }
}

patch(PosStore.prototype, {
    async _save_to_server(orders, options) {
        const result = await super._save_to_server(...arguments);
        for (const serverOrder of result || []) {
            const order = this.orders.find((candidate) => candidate.name === serverOrder.pos_reference);
            if (order && serverOrder.pos_encargo_receipt) {
                order.pos_encargo_receipt = serverOrder.pos_encargo_receipt;
            }
        }
        return result;
    },
});

patch(Orderline.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_encargo_action = json.pos_encargo_action || false;
    },
    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        if (this.pos_encargo_action) {
            json.pos_encargo_action = this.pos_encargo_action;
        }
        return json;
    },
});

patch(Order.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_encargo_payload = json.pos_encargo_payload || null;
        this.pos_encargo_receipt = json.pos_encargo_receipt || null;
    },
    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        if (this.pos_encargo_payload) {
            json.pos_encargo_payload = this.pos_encargo_payload;
        }
        if (this.pos_encargo_receipt) {
            json.pos_encargo_receipt = this.pos_encargo_receipt;
        }
        return json;
    },
    export_for_printing() {
        const data = super.export_for_printing(...arguments);
        if (this.pos_encargo_receipt) {
            data.pos_encargo_receipt = this.pos_encargo_receipt;
        } else if (this.pos_encargo_payload?.encargo_name) {
            const folio = this.pos_encargo_payload.encargo_name;
            data.pos_encargo_receipt = {
                folio,
                customer_name: this.pos_encargo_payload.customer_name || "",
                customer_phone: this.pos_encargo_payload.customer_phone || "",
                barcode_url: buildBarcodeUrl(folio),
            };
        }
        return data;
    },
    removeOrderline(line) {
        const result = super.removeOrderline(...arguments);
        if (line?.pos_encargo_action) {
            this.pos_encargo_payload = null;
            this.pos_encargo_receipt = null;
        }
        return result;
    },
});

class CreateEncargoButton extends Component {
    static template = "pos_encargos.CreateEncargoButton";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
    }

    async click() {
        const order = this.pos.get_order();
        if (order.get_orderlines().length || hasEncargoOperation(order)) {
            return showError(this, _t("Use una orden vacía para preparar el anticipo."));
        }
        let suppliers;
        try {
            suppliers = await this.orm.call("pos.encargo", "pos_list_suppliers", []);
        } catch (error) {
            return showError(this, error.message || _t("No se cargaron los proveedores."));
        }
        const result = await this.popup.add(EncargoCreatePopup, { suppliers });
        if (!result.confirmed) {
            return;
        }
        const payload = result.payload;
        payload.amount = roundCurrency(this.pos, payload.amount);
        const proceed = await confirmExistingBarcodes(this, payload.lines);
        if (!proceed) {
            return;
        }
        const product = await getPosProductById(this.pos, this.pos.config.encargo_payment_product_id?.[0]);
        if (!product) {
            return showError(this, _t("Configure el producto técnico para encargos."));
        }
        order.pos_encargo_payload = {
            ...payload,
            action: "create",
            operation_uid: order.uid,
            pos_config_id: this.pos.config.id,
        };
        const detail = payload.lines
            .map(
                (line) =>
                    `${line.quantity} x ${line.product_name} [${line.barcode}] (${line.supplier_name}${
                        line.supplier_location_name ? ` · ${line.supplier_location_name}` : ""
                    })`
            )
            .join("\n");
        await addTechnicalLine(
            order,
            product,
            payload.amount,
            "create",
            `Anticipo de encargo\n${detail}\n${payload.customer_name} (${payload.customer_phone})`
        );
        order.save_to_db();
        this.notification.add(_t("Anticipo listo para cobrar en Caja Central."), { type: "info" });
    }
}

class SearchEncargoButton extends Component {
    static template = "pos_encargos.SearchEncargoButton";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
    }

    async click() {
        let encargos;
        try {
            encargos = await this.orm.call("pos.encargo", "pos_search_encargos", ["", "all"]);
        } catch (error) {
            return showError(this, error.message || _t("No se consultaron los encargos."));
        }
        const result = await this.popup.add(EncargoBrowserPopup, {
            encargos,
            formatCurrency: this.env.utils.formatCurrency,
            searchFn: async (term, stateFilter) =>
                await this.orm.call("pos.encargo", "pos_search_encargos", [term || "", stateFilter || "all"]),
            updatePhoneFn: async (encargoId, phone) => {
                const updated = await this.orm.call("pos.encargo", "pos_update_phone", [encargoId, phone]);
                this.notification.add(_t("Teléfono actualizado."), { type: "success" });
                return updated;
            },
        });
        if (!result.confirmed) {
            return;
        }
        const { encargo, line, action } = result.payload;
        if (action === "edit_encargo") {
            return this.editEncargo(encargo);
        }
        if (action === "add_line") {
            return this.addLinesToFolio(encargo);
        }
        if (action === "client_reject") {
            return this.rejectReceivedLine(encargo, line);
        }
        if (action === "deliver_all") {
            return this.deliverAll(encargo);
        }
        if (action === "deliver") {
            return this.deliver(encargo, line);
        }
        if (action === "cancel") {
            return this.cancel(encargo, line);
        }
        const extraOptions =
            line?.state === "refund" && line?.cancel_reason === "client_rejected"
                ? {
                      cancelReason: "client_rejected",
                      inStoreStock: true,
                      defaultReason: _t("Cliente ya no quiere la pieza (quedó en tienda)"),
                  }
                : {};
        return this.prepareMoneyOperation(encargo, line, action, extraOptions);
    }

    async addLinesToFolio(encargo) {
        let suppliers;
        try {
            suppliers = await this.orm.call("pos.encargo", "pos_list_suppliers", []);
        } catch (error) {
            return showError(this, error.message || _t("No se cargaron los proveedores."));
        }
        const lastLine = encargo.lines?.[encargo.lines.length - 1];
        const initialLine = lastLine
            ? {
                  supplierId: lastLine.supplier_id || "",
                  supplierLocationId: lastLine.supplier_location_id || "",
                  expectedDate: lastLine.expected_date || defaultExpectedDate(),
                  motorcycleModel: lastLine.motorcycle_model || "",
                  motorcycleYear: lastLine.motorcycle_year || "",
              }
            : null;
        const result = await this.popup.add(EncargoCreatePopup, {
            mode: "add_line",
            encargo,
            initialLine,
            suppliers,
        });
        if (!result.confirmed) {
            return;
        }
        const payload = result.payload;
        payload.amount = roundCurrency(this.pos, payload.amount);
        const proceed = await confirmExistingBarcodes(this, payload.lines);
        if (!proceed) {
            return;
        }

        if (payload.amount <= 0) {
            try {
                await this.orm.call("pos.encargo", "pos_add_lines", [encargo.id, payload.lines]);
                this.notification.add(
                    _t("Se agregó la pieza al folio %s.", encargo.name),
                    { type: "success" }
                );
            } catch (error) {
                showError(this, error.message || _t("No se pudo agregar la pieza al folio."));
            }
            return;
        }

        const order = this.pos.get_order();
        if (order.get_orderlines().length || hasEncargoOperation(order)) {
            return showError(this, _t("Use una orden vacía para preparar el anticipo adicional."));
        }
        const product = await getPosProductById(this.pos, this.pos.config.encargo_payment_product_id?.[0]);
        if (!product) {
            return showError(this, _t("Configure el producto técnico para encargos."));
        }
        order.pos_encargo_payload = {
            action: "add_lines",
            encargo_id: encargo.id,
            encargo_name: encargo.name,
            customer_name: encargo.customer_name,
            customer_phone: encargo.customer_phone,
            amount: payload.amount,
            lines: payload.lines,
            operation_uid: order.uid,
        };
        const detail = payload.lines
            .map(
                (item) =>
                    `${item.quantity} x ${item.product_name} [${item.barcode}] (${item.supplier_name})`
            )
            .join("\n");
        await addTechnicalLine(
            order,
            product,
            payload.amount,
            "add_lines",
            `Pieza adicional ${encargo.name}\n${detail}\n${encargo.customer_name}`
        );
        order.save_to_db();
        this.notification.add(_t("Pieza y anticipo listos para cobrar en Caja Central."), { type: "info" });
    }

    async rejectReceivedLine(encargo, line) {
        const result = await this.popup.add(EncargoRejectChoicePopup, {
            encargo,
            line,
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (!result.confirmed) {
            return;
        }
        const { mode, note } = result.payload;
        if (mode === "refund") {
            return this.prepareMoneyOperation(encargo, line, "refund_cancel", {
                cancelReason: "client_rejected",
                inStoreStock: true,
                defaultReason: note || _t("Cliente ya no quiere la pieza (quedó en tienda)"),
            });
        }
        try {
            await this.orm.call("pos.encargo", "pos_reject_line_no_refund", [line.id, note]);
            this.notification.add(
                _t("Pieza rechazada cancelada reteniendo el anticipo en el folio."),
                { type: "warning" }
            );
        } catch (error) {
            showError(this, error.message || _t("No se pudo cancelar la pieza."));
        }
    }

    async editEncargo(encargo) {
        let suppliers;
        try {
            suppliers = await this.orm.call("pos.encargo", "pos_list_suppliers", []);
        } catch (error) {
            return showError(this, error.message || _t("No se cargaron los proveedores."));
        }
        const originalByLineId = new Map((encargo.lines || []).map((item) => [item.id, item]));
        const result = await this.popup.add(EncargoEditPopup, {
            encargo,
            suppliers,
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (!result.confirmed) {
            return;
        }
        const payload = result.payload;
        const linesToCheckBarcode = [
            ...(payload.new_lines || []),
            ...(payload.updates || []).filter((u) => {
                if (u.remove) {
                    return false;
                }
                const orig = originalByLineId.get(u.line_id);
                return !orig || orig.barcode !== u.barcode;
            }),
        ];
        if (linesToCheckBarcode.length) {
            const proceed = await confirmExistingBarcodes(this, linesToCheckBarcode);
            if (!proceed) {
                return;
            }
        }
        try {
            await this.orm.call("pos.encargo", "pos_edit_encargo", [encargo.id, payload]);
            this.notification.add(_t("Pedido %s actualizado.", encargo.name), { type: "success" });
        } catch (error) {
            showError(this, error.message || _t("No se pudo actualizar el encargo."));
        }
    }

    async deliverAll(encargo) {
        const lines = (encargo.lines || []).filter((line) => line.can_deliver);
        if (!lines.length) {
            return showError(this, _t("No hay piezas listas y liquidadas para entregar."));
        }
        const summaryLines = lines.map((line) => `${line.quantity_ready} x ${line.product_name}`);
        const result = await this.popup.add(EncargoDeliverPopup, {
            title: _t("Entregar todo lo disponible"),
            confirmText: _t("Entregar todo"),
            encargo,
            summaryLines,
        });
        if (!result.confirmed) {
            return;
        }
        const { picked_up_by, note } = result.payload;
        try {
            await this.orm.call("pos.encargo", "pos_deliver_all", [
                encargo.id,
                `${this.pos.get_order().uid}:all`,
                picked_up_by,
                note,
            ]);
            this.notification.add(_t("Se registraron todas las entregas disponibles."), { type: "success" });
        } catch (error) {
            showError(this, error.message || _t("No se registraron las entregas."));
        }
    }

    async deliver(encargo, line) {
        const summaryLines = [`${line.quantity_ready} x ${line.product_name}`];
        const result = await this.popup.add(EncargoDeliverPopup, {
            title: _t("Entregar pieza"),
            confirmText: _t("Entregar"),
            encargo,
            summaryLines,
        });
        if (!result.confirmed) {
            return;
        }
        const { picked_up_by, note } = result.payload;
        try {
            const uid = `${this.pos.get_order().uid}:line:${line.id}`;
            await this.orm.call("pos.encargo", "pos_deliver_line", [
                line.id,
                uid,
                picked_up_by,
                note,
            ]);
            this.notification.add(_t("Entrega registrada."), { type: "success" });
        } catch (error) {
            showError(this, error.message || _t("No se registró la entrega."));
        }
    }

    async cancel(encargo, line) {
        const hasRefundable = Number(line?.refundable_amount || 0) > 0;
        const result = await this.popup.add(ConfirmPopup, {
            title: hasRefundable ? _t("Cancelar pieza sin reembolso") : _t("Cancelar pieza"),
            body: hasRefundable
                ? _t("Se conservará el anticipo en el folio. ¿Cancelar %s?", line.product_name)
                : _t("Esta pieza no tiene saldo reembolsable asignado. ¿Cancelar %s?", line.product_name),
            confirmText: _t("Cancelar pieza"),
            cancelText: _t("Volver"),
        });
        if (!result.confirmed) {
            return;
        }
        try {
            await this.orm.call("pos.encargo", "pos_cancel_line", [line.id]);
            this.notification.add(_t("Pieza cancelada."), { type: "warning" });
        } catch (error) {
            showError(this, error.message || _t("No se canceló la pieza."));
        }
    }

    async prepareMoneyOperation(encargo, line, action, extraOptions = {}) {
        const order = this.pos.get_order();
        if (order.get_orderlines().length || hasEncargoOperation(order)) {
            return showError(this, _t("Use una orden vacía."));
        }
        const isFolioPayment = action === "folio_payment";
        const isFolioRefund = action === "folio_refund";
        const isRefund = isFolioRefund || action === "refund" || action === "refund_cancel";
        const maxAmount = isFolioRefund
            ? encargo.available_credit
            : isRefund
            ? Math.min(encargo.amount_paid, line?.refundable_amount || 0)
            : isFolioPayment
            ? 0
            : line?.amount_due || 0;
        const suggested = isFolioRefund
            ? encargo.available_credit
            : isRefund
            ? maxAmount
            : isFolioPayment
            ? encargo.amount_due
            : line?.amount_due || 0;
        const defaultReason =
            extraOptions.defaultReason ||
            (line?.state === "refund" ? _t("Pieza no llegó / Reembolso al cliente") : "");
        const hint = isRefund
            ? _t("Al pasar a pago (Enviar a Caja) el cajero podrá emitir un Vale de devolución (saldo a favor) o devolver en efectivo.")
            : "";

        const result = await this.popup.add(EncargoAmountPopup, {
            title: isRefund
                ? _t("Devolver importe / Saldo a favor")
                : isFolioPayment
                ? _t("Abonar al folio")
                : _t("Cobrar pieza"),
            confirmText: isRefund ? _t("Preparar devolución") : _t("Preparar cobro"),
            amount: suggested,
            maxAmount,
            reasonRequired: isRefund,
            defaultReason,
            hint,
        });
        if (!result.confirmed) {
            return;
        }
        const amount = roundCurrency(this.pos, result.payload.amount);
        const reason = result.payload.reason;
        if (
            !Number.isFinite(amount) ||
            amount <= 0 ||
            (isRefund && (!reason || amount > maxAmount + 0.0001)) ||
            (!isRefund && !isFolioPayment && amount > (line?.amount_due || 0) + 0.0001)
        ) {
            return showError(this, _t("El importe o el motivo no son válidos."));
        }

        let deliverOnValidate = false;
        let pickedUpBy = "";
        if (!isRefund && !isFolioPayment && line?.quantity_ready > 0 && amount >= line.amount_due) {
            const settlement = await this.popup.add(EncargoSettlementPopup, {
                line,
                amount,
                formatCurrency: this.env.utils.formatCurrency,
            });
            if (!settlement.confirmed) {
                return;
            }
            deliverOnValidate = settlement.payload?.action === "deliver";
            pickedUpBy = settlement.payload?.pickedUpBy || "";
        }

        const product = await getPosProductById(this.pos, this.pos.config.encargo_payment_product_id?.[0]);
        if (!product) {
            return showError(this, _t("No se encontró el producto técnico."));
        }
        order.pos_encargo_payload = {
            action: isRefund ? "refund" : "payment",
            encargo_id: encargo.id,
            encargo_name: encargo.name,
            customer_name: encargo.customer_name,
            customer_phone: encargo.customer_phone,
            encargo_line_id: line?.id || false,
            amount,
            reason,
            operation_uid: order.uid,
            cancel_on_refund: action === "refund_cancel" || line?.state === "refund",
            cancel_reason: extraOptions.cancelReason || false,
            in_store_stock_flag: Boolean(extraOptions.inStoreStock),
            deliver_on_validate: deliverOnValidate,
            picked_up_by: pickedUpBy,
        };
        await addTechnicalLine(
            order,
            product,
            amount,
            isRefund ? "refund" : "payment",
            `${isRefund ? "Devolución" : isFolioPayment ? "Abono al folio" : "Cobro"} ${encargo.name}\n${
                line?.product_name || "Crédito del folio"
            }\n${reason || ""}`
        );
        order.save_to_db();
        this.notification.add(
            isRefund
                ? _t("Devolución lista para Enviar a Caja Central (Efectivo o Vale).")
                : _t("Operación lista para Enviar a Caja Central."),
            { type: "info" }
        );
    }
}

ProductScreen.addControlButton({ component: CreateEncargoButton, condition: () => true });
ProductScreen.addControlButton({ component: SearchEncargoButton, condition: () => true });
