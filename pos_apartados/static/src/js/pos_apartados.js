/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { Component, useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { Order, Orderline } from "@point_of_sale/app/store/models";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { ConfirmPopup } from "@point_of_sale/app/utils/confirm_popup/confirm_popup";
import {
    getApartadoTicketCustomerName,
    getApartadoTicketNote,
    isValidCustomerPhone,
    normalizeCustomerPhone,
} from "@pos_apartados/js/pos_apartados_utils";

class ApartadoCreatePopup extends AbstractAwaitablePopup {
    static template = "pos_apartados.ApartadoCreatePopup";
    static defaultProps = {
        title: _t("Crear apartado"),
        confirmText: _t("Crear"),
        cancelText: _t("Cancelar"),
    };

    setup() {
        super.setup();
        this.state = useState({
            customerName: "",
            customerPhone: "",
            showPhoneWarning: false,
            initialPayment: "0",
            deadlineDate: "",
            showDeadlineWarning: false,
        });
    }

    get isCustomerPhoneValid() {
        return isValidCustomerPhone(this.state.customerPhone);
    }

    get isDeadlineDateValid() {
        return isValidApartadoDate(this.state.deadlineDate);
    }

    onPhoneInput(event) {
        this.state.customerPhone = normalizeCustomerPhone(event.target.value);
        if (this.isCustomerPhoneValid) {
            this.state.showPhoneWarning = false;
        }
    }

    onDeadlineDateInput(event) {
        this.state.deadlineDate = event.target.value;
        this.state.showDeadlineWarning = false;
    }

    async confirm() {
        if (!this.isCustomerPhoneValid) {
            this.state.showPhoneWarning = true;
            return;
        }
        if (!this.isDeadlineDateValid) {
            this.state.showDeadlineWarning = true;
            return;
        }
        return super.confirm(...arguments);
    }

    getPayload() {
        return {
            customer_name: this.state.customerName.trim(),
            customer_phone: normalizeCustomerPhone(this.state.customerPhone),
            initial_payment: Number(this.state.initialPayment || 0),
            deadline_date: this.state.deadlineDate || false,
        };
    }
}

class ApartadoBrowserPopup extends AbstractAwaitablePopup {
    static template = "pos_apartados.ApartadoBrowserPopup";
    static defaultProps = {
        title: _t("Apartados activos"),
        confirmText: _t("Cerrar"),
        apartados: [],
        cancellationOnly: false,
        formatCurrency: (amount) => amount,
    };

    setup() {
        super.setup();
        this.state = useState({ term: "", selectedLetter: "" });
    }

    get alphabet() {
        return "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
    }

    get filteredApartados() {
        const term = this.state.term.trim().toLowerCase();
        const apartados = this.props.apartados || [];
        const filtered = term
            ? apartados.filter((apartado) =>
                  [apartado.name, apartado.customer_name, apartado.customer_phone]
                      .filter(Boolean)
                      .some((value) => value.toLowerCase().includes(term))
              )
            : apartados;
        return [...filtered].sort((left, right) =>
            (left.customer_name || "").localeCompare(right.customer_name || "", undefined, {
                sensitivity: "base",
            })
        );
    }

    get availableLetters() {
        return new Set(this.filteredApartados.map((apartado) => this.getCustomerInitial(apartado)));
    }

    get groupedApartados() {
        const groups = new Map();
        for (const apartado of this.filteredApartados) {
            const letter = this.getCustomerInitial(apartado);
            if (this.state.selectedLetter && this.state.selectedLetter !== letter) {
                continue;
            }
            if (!groups.has(letter)) {
                groups.set(letter, []);
            }
            groups.get(letter).push(apartado);
        }
        return Array.from(groups, ([letter, apartados]) => ({ letter, apartados })).sort((left, right) =>
            left.letter.localeCompare(right.letter)
        );
    }

    get visibleApartadosCount() {
        return this.groupedApartados.reduce((sum, group) => sum + group.apartados.length, 0);
    }

    getCustomerInitial(apartado) {
        const name = (apartado.customer_name || "").trim();
        const initial = name
            .charAt(0)
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toUpperCase();
        return /^[A-Z]$/.test(initial) ? initial : "#";
    }

    selectLetter(letter) {
        this.state.selectedLetter = this.state.selectedLetter === letter ? "" : letter;
    }

    formatPaymentDate(value) {
        if (!value) {
            return "";
        }
        const date = new Date(`${value.replace(" ", "T")}Z`);
        if (Number.isNaN(date.getTime())) {
            return value;
        }
        return new Intl.DateTimeFormat("es-MX", {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(date);
    }

    selectApartado(apartado, action) {
        this.props.close({ confirmed: true, payload: { apartado, action } });
    }
}

class ApartadoPaymentPopup extends AbstractAwaitablePopup {
    static template = "pos_apartados.ApartadoPaymentPopup";
    static defaultProps = {
        title: _t("Abonar apartado"),
        confirmText: _t("Abonar"),
        cancelText: _t("Cancelar"),
        apartado: null,
        formatCurrency: (amount) => amount,
    };

    setup() {
        super.setup();
        this.state = useState({
            amount: this.props.apartado?.amount_due ? String(this.props.apartado.amount_due) : "0",
        });
    }

    getPayload() {
        return Number(this.state.amount || 0);
    }
}

class ApartadoSettlementPopup extends AbstractAwaitablePopup {
    static template = "pos_apartados.ApartadoSettlementPopup";
    static defaultProps = {
        title: _t("Apartado liquidado"),
        apartado: null,
        amount: 0,
        formatCurrency: (amount) => amount,
    };

    select(action) {
        this.props.close({ confirmed: true, payload: action });
    }
}

function showApartadoError(component, body) {
    component.popup.add(ErrorPopup, {
        title: _t("Apartados"),
        body,
    });
}

function isValidApartadoDate(value) {
    if (!value) {
        return true;
    }
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value));
    if (!match) {
        return false;
    }
    const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
    return (
        date.getUTCFullYear() === Number(match[1]) &&
        date.getUTCMonth() === Number(match[2]) - 1 &&
        date.getUTCDate() === Number(match[3])
    );
}

function roundCurrency(pos, amount) {
    const rounding = pos.currency.rounding || 0.01;
    return Math.round(Number(amount || 0) / rounding) * rounding;
}

function getApartadoLinesTotal(pos, lines) {
    const total = lines.reduce(
        (sum, line) =>
            sum +
            line.get_quantity() *
                line.get_unit_price() *
                (1 - (line.get_discount() || 0) / 100),
        0
    );
    return roundCurrency(pos, total);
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
    const productModel = pos.models?.["product.product"];
    if (typeof productModel?.get === "function") {
        return productModel.get(id);
    }
    if (Array.isArray(productModel)) {
        return productModel.find((product) => product.id === id);
    }
    if (typeof pos.products?.get === "function") {
        return pos.products.get(id);
    }
    if (Array.isArray(pos.products)) {
        return pos.products.find((product) => product.id === id);
    }
    return null;
}

function hasPendingApartadoOperation(order) {
    return Boolean(
        order.pos_apartado_create_payload ||
            order.pos_apartado_payment_payload ||
            order.get_orderlines().some((line) => line.pos_apartado_line_action)
    );
}

function markApartadoPaymentLine(line, apartado, amount, deliverNow = false) {
    line.pos_apartado_id = apartado.id || false;
    line.pos_apartado_payment_amount = amount;
    line.pos_apartado_deliver_on_validate = Boolean(deliverNow);
    line.set_customer_note(getApartadoTicketNote(apartado));
}

async function addApartadoPaymentProductLine(order, product, apartado, amount, options = {}) {
    const paymentAmount = roundCurrency(order.pos, amount);
    const lineAmount = options.action === "refund" ? -Math.abs(paymentAmount) : Math.abs(paymentAmount);
    const existingLines = new Set(order.get_orderlines());
    const addedLine = await order.add_product(product, {
        price: lineAmount,
        quantity: 1,
        discount: 0,
        merge: false,
        tax_ids: [],
        extras: {
            price_type: "manual",
            apartado_id: apartado.id,
            pos_apartado_id: apartado.id,
            pos_apartado_line_action: options.action || "payment",
            pos_apartado_payment_amount: paymentAmount,
        },
    });
    const line =
        addedLine ||
        order.get_selected_orderline?.() ||
        order.get_orderlines().find((orderline) => !existingLines.has(orderline));
    if (line) {
        line.tax_ids = [];
        line.set_discount(0);
        line.set_unit_price(lineAmount);
        markApartadoPaymentLine(line, apartado, paymentAmount);
    }
    return line;
}

patch(Orderline.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_apartado_id = json.pos_apartado_id || false;
        this.pos_apartado_line_action = json.pos_apartado_line_action || false;
        this.pos_apartado_payment_amount = json.pos_apartado_payment_amount || 0;
        this.pos_apartado_deliver_on_validate = Boolean(json.pos_apartado_deliver_on_validate);
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        if (this.pos_apartado_line_action) {
            json.pos_apartado_id = this.pos_apartado_id || false;
            json.pos_apartado_line_action = this.pos_apartado_line_action;
            json.pos_apartado_payment_amount = this.pos_apartado_payment_amount || 0;
            json.pos_apartado_deliver_on_validate = Boolean(this.pos_apartado_deliver_on_validate);
        }
        return json;
    },
});

patch(Order.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_apartado_create_payload = json.pos_apartado_create_payload || null;
        this.pos_apartado_payment_payload = json.pos_apartado_payment_payload || null;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        if (this.pos_apartado_create_payload) {
            json.pos_apartado_create_payload = this.pos_apartado_create_payload;
        }
        if (this.pos_apartado_payment_payload) {
            json.pos_apartado_payment_payload = this.pos_apartado_payment_payload;
        }
        return json;
    },

    export_for_printing() {
        const data = super.export_for_printing(...arguments);
        const apartadoPayload =
            this.pos_apartado_payment_payload || this.pos_apartado_create_payload || null;
        const orderlines = this.get_orderlines();
        data.pos_apartado_ticket_customer_name = getApartadoTicketCustomerName(
            apartadoPayload,
            orderlines.map((line) => line.get_customer_note?.() || ""),
            Boolean(apartadoPayload || orderlines.some((line) => line.pos_apartado_line_action))
        );
        return data;
    },

    removeOrderline(line) {
        const result = super.removeOrderline(...arguments);
        if (line?.pos_apartado_line_action === "create") {
            this.pos_apartado_create_payload = null;
        }
        if (["payment", "refund"].includes(line?.pos_apartado_line_action)) {
            this.pos_apartado_payment_payload = null;
        }
        return result;
    },
});

class CreateApartadoButton extends Component {
    static template = "pos_apartados.CreateApartadoButton";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
    }

    async click() {
        const order = this.pos.get_order();
        const lines = order.get_orderlines();
        if (!lines.length) {
            showApartadoError(this, _t("Agrega productos antes de crear un apartado."));
            return;
        }
        if (hasPendingApartadoOperation(order)) {
            showApartadoError(this, _t("Termina o elimina el apartado pendiente antes de crear otro."));
            return;
        }

        const { confirmed, payload } = await this.popup.add(ApartadoCreatePopup);
        if (!confirmed || !payload) {
            return;
        }
        payload.initial_payment = roundCurrency(this.pos, payload.initial_payment);
        if (!payload.customer_name) {
            showApartadoError(this, _t("Captura el nombre del cliente."));
            return;
        }
        if (!isValidCustomerPhone(payload.customer_phone)) {
            showApartadoError(this, _t("Captura los 10 digitos del telefono del cliente."));
            return;
        }
        if (payload.initial_payment <= 0) {
            showApartadoError(this, _t("Captura un anticipo inicial mayor a cero."));
            return;
        }
        const apartadoTotal = getApartadoLinesTotal(this.pos, lines);
        if (payload.initial_payment > apartadoTotal) {
            showApartadoError(this, _t("El anticipo no puede ser mayor al total del apartado."));
            return;
        }

        const apartadoPayload = {
            ...payload,
            operation_uid: order.uid,
            pos_config_id: this.pos.config.id,
            lines: lines.map((line) => ({
                product_id: line.product.id,
                product_name: line.product.display_name || line.product.name,
                qty: line.get_quantity(),
                price_unit: line.get_unit_price(),
                discount: line.get_discount(),
            })),
        };

        const advanceProductId = this.pos.config.apartado_advance_product_id?.[0];
        if (!advanceProductId) {
            showApartadoError(this, _t("Configura el producto tecnico de anticipo de apartado."));
            return;
        }
        const product = await getPosProductById(this.pos, advanceProductId);
        if (!product) {
            showApartadoError(this, _t("No se encontro el producto tecnico de anticipo."));
            return;
        }

        [...lines].forEach((line) => order.removeOrderline(line));
        order.pos_apartado_create_payload = apartadoPayload;
        order.pos_apartado_payment_payload = null;

        await addApartadoPaymentProductLine(
            order,
            product,
            {
                ...apartadoPayload,
                id: false,
                name: _t("Nuevo apartado"),
            },
            payload.initial_payment,
            { action: "create" }
        );
        this.notification.add(_t("Apartado listo para cobrar. Se creara al validar el pago."), {
            type: "info",
        });
        order.save_to_db();
    }
}

class SearchApartadoButton extends Component {
    static template = "pos_apartados.SearchApartadoButton";

    get cancellationOnly() {
        return false;
    }

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
    }

    async click() {
        await this.openApartadoSearch();
    }

    async openApartadoSearch() {
        let apartados;
        try {
            apartados = await this.orm.call("pos.apartado", "pos_search_apartados", [""]);
        } catch (error) {
            showApartadoError(this, error.message || _t("No se pudo buscar el apartado."));
            return;
        }
        apartados = Array.isArray(apartados) ? apartados : [apartados];
        const selectionResult = await this.popup.add(ApartadoBrowserPopup, {
            apartados,
            cancellationOnly: this.cancellationOnly,
            title: this.cancellationOnly ? _t("Cancelar apartado") : _t("Apartados activos"),
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (selectionResult.confirmed && selectionResult.payload) {
            if (selectionResult.payload.action === "deliver") {
                await this.deliverApartado(selectionResult.payload.apartado);
            } else if (selectionResult.payload.action === "cancel") {
                await this.cancelApartado(selectionResult.payload.apartado);
            } else if (selectionResult.payload.action === "refund_cancel") {
                await this.prepareRefundApartado(selectionResult.payload.apartado);
            } else {
                await this.addPayment(selectionResult.payload.apartado);
            }
        }
    }

    async deliverApartado(apartado) {
        if (apartado.state !== "paid") {
            showApartadoError(this, _t("Solo se puede entregar un apartado pagado."));
            return;
        }
        const confirmation = await this.popup.add(ConfirmPopup, {
            title: _t("Entregar apartado"),
            body: _t("Confirma la entrega del apartado %s a %s.", apartado.name, apartado.customer_name),
            confirmText: _t("Entregar"),
            cancelText: _t("Cancelar"),
        });
        if (!confirmation.confirmed) {
            await this.openApartadoSearch();
            return;
        }
        try {
            await this.orm.call("pos.apartado", "pos_deliver_apartado", [apartado.id]);
        } catch (error) {
            showApartadoError(this, error.message || _t("No se pudo entregar el apartado."));
            return;
        }
        this.notification.add(_t("Apartado entregado: %s", apartado.name), { type: "success" });
    }

    async cancelApartado(apartado) {
        const confirmation = await this.popup.add(ConfirmPopup, {
            title: _t("Cancelar apartado"),
            body: _t(
                "Se cancelará %s y se conservarán sus abonos. ¿Deseas continuar?",
                apartado.name
            ),
            confirmText: _t("Cancelar apartado"),
            cancelText: _t("Volver"),
        });
        if (!confirmation.confirmed) {
            await this.openApartadoSearch();
            return;
        }
        try {
            await this.orm.call("pos.apartado", "pos_cancel_apartado", [apartado.id]);
        } catch (error) {
            showApartadoError(this, error.message || _t("No se pudo cancelar el apartado."));
            return;
        }
        this.notification.add(_t("Apartado cancelado: %s", apartado.name), { type: "warning" });
    }

    async prepareRefundApartado(apartado) {
        const order = this.pos.get_order();
        if (order.get_orderlines().length || hasPendingApartadoOperation(order)) {
            showApartadoError(this, _t("Termina o elimina el apartado pendiente antes de reembolsar otro."));
            return;
        }
        const amount = roundCurrency(this.pos, apartado.amount_paid);
        if (amount <= 0) {
            showApartadoError(this, _t("Este apartado no tiene abonos para reembolsar."));
            return;
        }
        const confirmation = await this.popup.add(ConfirmPopup, {
            title: _t("Cancelar y reembolsar"),
            body: _t(
                "Se preparará un reembolso de %s para %s. Debes validarlo en la pantalla de pago para cancelar el apartado.",
                this.env.utils.formatCurrency(amount),
                apartado.customer_name
            ),
            confirmText: _t("Preparar reembolso"),
            cancelText: _t("Volver"),
        });
        if (!confirmation.confirmed) {
            await this.openApartadoSearch();
            return;
        }

        const advanceProductId = this.pos.config.apartado_advance_product_id?.[0];
        if (!advanceProductId) {
            showApartadoError(this, _t("Configura el producto tecnico de anticipo de apartado."));
            return;
        }
        const product = await getPosProductById(this.pos, advanceProductId);
        if (!product) {
            showApartadoError(this, _t("No se encontro el producto tecnico de anticipo."));
            return;
        }

        order.pos_apartado_payment_payload = {
            action: "refund",
            apartado_id: apartado.id,
            amount,
            customer_name: apartado.customer_name,
            operation_uid: order.uid,
            cancel_on_refund: true,
            reason: _t("Cancelación de apartado"),
        };
        order.pos_apartado_create_payload = null;
        await addApartadoPaymentProductLine(order, product, apartado, amount, { action: "refund" });
        order.save_to_db();
        this.notification.add(
            _t("Reembolso de %s preparado. Valídalo en la pantalla de pago.", apartado.name),
            { type: "info" }
        );
        await order.pay();
    }

    async addPayment(apartado) {
        const order = this.pos.get_order();
        if (hasPendingApartadoOperation(order)) {
            showApartadoError(this, _t("Termina o elimina el apartado pendiente antes de abonar otro."));
            return;
        }
        if (apartado.amount_due <= 0) {
            showApartadoError(this, _t("Este apartado no tiene saldo pendiente."));
            return;
        }
        const paymentResult = await this.popup.add(ApartadoPaymentPopup, {
            apartado,
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (!paymentResult.confirmed) {
            return;
        }
        const amount = roundCurrency(this.pos, paymentResult.payload);
        if (amount <= 0) {
            showApartadoError(this, _t("El abono debe ser mayor a cero."));
            return;
        }
        if (amount > apartado.amount_due) {
            showApartadoError(this, _t("El abono no puede ser mayor al saldo pendiente."));
            return;
        }

        const advanceProductId = this.pos.config.apartado_advance_product_id?.[0];
        if (!advanceProductId) {
            showApartadoError(this, _t("Configura el producto tecnico de anticipo de apartado."));
            return;
        }
        const product = await getPosProductById(this.pos, advanceProductId);
        if (!product) {
            showApartadoError(this, _t("No se encontro el producto tecnico de anticipo."));
            return;
        }

        let settlementAction = "keep";
        if (amount >= apartado.amount_due) {
            const settlementResult = await this.popup.add(ApartadoSettlementPopup, {
                apartado,
                amount,
                formatCurrency: this.env.utils.formatCurrency,
            });
            if (!settlementResult.confirmed) {
                return;
            }
            settlementAction = settlementResult.payload || "keep";
        }

        order.pos_apartado_payment_payload = {
            apartado_id: apartado.id,
            amount,
            customer_name: apartado.customer_name,
            operation_uid: order.uid,
            deliver_on_validate: settlementAction === "deliver",
        };
        order.pos_apartado_create_payload = null;
        await addApartadoPaymentProductLine(order, product, apartado, amount, { action: "payment" });
        order.save_to_db();
        this.notification.add(
            settlementAction === "deliver"
                ? _t("%s - Se entregara al validar el pago.", apartado.name)
                : _t("%s - Abono listo para cobrar.", apartado.name),
            { type: amount >= apartado.amount_due ? "success" : "info" }
        );
    }
}

class CancelApartadoButton extends SearchApartadoButton {
    static template = "pos_apartados.CancelApartadoButton";

    get cancellationOnly() {
        return true;
    }
}

ProductScreen.addControlButton({
    component: CreateApartadoButton,
    condition: function () {
        return true;
    },
});

ProductScreen.addControlButton({
    component: SearchApartadoButton,
    condition: function () {
        return true;
    },
});

ProductScreen.addControlButton({
    component: CancelApartadoButton,
    condition: function () {
        return true;
    },
});
