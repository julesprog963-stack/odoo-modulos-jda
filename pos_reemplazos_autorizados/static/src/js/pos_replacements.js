/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { Order, Orderline } from "@point_of_sale/app/store/models";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { Component, useRef, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";

function productName(product) {
    return product?.display_name || product?.name || _t("Producto");
}

function quantityOf(line) {
    return line?.get_quantity?.() ?? line?.quantity ?? line?.qty ?? 0;
}

function readableOdooError(error, fallback) {
    return (
        error?.data?.arguments?.[0] ||
        error?.data?.message ||
        (error?.message && error.message !== "Odoo Server Error" ? error.message : false) ||
        fallback
    );
}

function cancelPendingAuthorization(pos, payload) {
    const authorizationId = payload?.authorization_id;
    if (!authorizationId || !pos?.orm || !pos?.config?.id) return;
    pos.orm.call("pos.replacement.authorization", "pos_cancel_authorization", [authorizationId, pos.config.id]).catch(() => {});
}

function isOrderSavedOnServer(order) {
    return Boolean(order?.server_id || order?.backendId);
}

class AdminPasswordPopup extends AbstractAwaitablePopup {
    static template = "pos_reemplazos_autorizados.AdminPasswordPopup";
    static defaultProps = { title: _t("Confirmar administrador"), configId: false };

    setup() {
        super.setup();
        this.orm = useService("orm");
        this.passwordInput = useRef("adminPasswordInput");
        this.state = useState({ password: "", error: "", busy: false });
    }

    async confirm() {
        const password = (this.passwordInput.el?.value || this.state.password || "").trim();
        if (!password) { this.state.error = _t("Capture la contraseña del administrador."); return; }
        this.state.busy = true; this.state.error = "";
        try {
            await this.orm.call("pos.replacement.pin", "pos_verify_reveal_password", [password, this.props.configId]);
            this.props.close({ confirmed: true });
        } catch (error) {
            this.state.error = readableOdooError(error, _t("No fue posible confirmar al administrador."));
        } finally { this.state.busy = false; }
    }
}

class ReplacementPopup extends AbstractAwaitablePopup {
    static template = "pos_reemplazos_autorizados.ReplacementPopup";
    static defaultProps = { title: _t("Autorizar reemplazo") };

    setup() {
        super.setup();
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.pinInput = useRef("pinInput");
        this.state = useState({
            replacementSearch: "", replacement: null,
            quantity: "1", customerName: "", reason: "", pin: "", showPin: false, error: "", busy: false,
        });
    }

    productsFor(term) {
        const value = term.trim();
        const products = value ? this.pos.db.search_product_in_category(0, value) : this.pos.db.get_product_by_category(0);
        return products.slice(0, 20);
    }
    get replacementProducts() { return this.productsFor(this.state.replacementSearch); }
    selectReplacement(product) { this.state.replacement = product; this.state.replacementSearch = ""; }
    clearReplacement() { this.state.replacement = null; }
    async togglePin() {
        if (this.state.showPin) { this.state.showPin = false; return; }
        const result = await this.popup.add(AdminPasswordPopup, { configId: this.pos.config.id });
        if (result?.confirmed) this.state.showPin = true;
    }

    async confirm() {
        if (this.state.busy) return;
        const quantity = Number(this.state.quantity);
        // Password managers can populate a password input without emitting an
        // input event, so use the displayed value as the source of truth.
        const pin = (this.pinInput.el?.value || this.state.pin || "").trim();
        if (!this.state.replacement || !Number.isFinite(quantity) || quantity <= 0) {
            this.state.error = _t("Selecciona el producto de reemplazo e indica una cantidad mayor que cero."); return;
        }
        if (!/^\d{4,8}$/.test(pin)) {
            this.state.error = _t("Ingresa un PIN de autorización de 4 a 8 dígitos."); return;
        }
        this.state.busy = true; this.state.error = "";
        try {
            const authorization = await this.orm.call("pos.replacement.authorization", "pos_prepare_authorization", [{
                config_id: this.pos.config.id, operation_uid: this.props.order.uid,
                replacement_product_id: this.state.replacement.id,
                quantity, customer_name: this.state.customerName.trim(), reason: this.state.reason.trim(),
                pin,
            }]);
            this.props.close({ confirmed: true, payload: { authorization, replacement: this.state.replacement, quantity, customerName: this.state.customerName.trim(), reason: this.state.reason.trim() } });
        } catch (error) {
            this.state.error = readableOdooError(error, _t("No fue posible autorizar el reemplazo."));
        } finally { this.state.busy = false; }
    }
}

export class ReplacementButton extends Component {
    static template = "pos_reemplazos_autorizados.ReplacementButton";
    setup() { this.pos = usePos(); this.popup = useService("popup"); }
    async onClick() {
        const order = this.pos.get_order();
        if (!order || order.get_orderlines().length || order.pos_replacement_payload) {
            await this.popup.add(ErrorPopup, { title: _t("Reemplazo"), body: _t("Inicia una orden nueva y vacía para registrar un reemplazo.") }); return;
        }
        const result = await this.popup.add(ReplacementPopup, { order });
        if (!result?.confirmed) return;
        const { authorization, replacement, quantity, customerName, reason } = result.payload;
        const line = await order.add_product(replacement, { quantity, price: 0, merge: false });
        line.pos_replacement_authorization_id = authorization.id;
        line.set_unit_price(0);
        line.set_customer_note?.(`${_t("REEMPLAZO AUTORIZADO")} ${authorization.name}\n${_t("Autorizó")}: ${authorization.authorizer_name}`);
        order.pos_replacement_payload = { authorization_id: authorization.id, operation_uid: order.uid, customer_name: customerName || false, reason: reason || false };
        order.trigger?.("change", order); order.save_to_db();
    }
}

ProductScreen.addControlButton({ component: ReplacementButton, condition: () => true });

patch(Order.prototype, {
    setup() { super.setup(...arguments); this.pos_replacement_payload = this.pos_replacement_payload || false; },
    init_from_JSON(json) { super.init_from_JSON(...arguments); this.pos_replacement_payload = json.pos_replacement_payload || false; },
    export_as_JSON() { const json = super.export_as_JSON(...arguments); json.pos_replacement_payload = this.pos_replacement_payload || false; return json; },
    export_for_printing() { const data = super.export_for_printing(...arguments); data.pos_replacement_payload = this.pos_replacement_payload || false; return data; },
    removeOrderline(line) {
        const replacementPayload = this.pos_replacement_payload;
        const result = super.removeOrderline(...arguments);
        if (line?.pos_replacement_authorization_id) {
            cancelPendingAuthorization(this.pos, replacementPayload);
            this.pos_replacement_payload = false;
            this.save_to_db();
        }
        return result;
    },
});

patch(Orderline.prototype, {
    setup() { super.setup(...arguments); this.pos_replacement_authorization_id = this.pos_replacement_authorization_id || false; },
    init_from_JSON(json) { super.init_from_JSON(...arguments); this.pos_replacement_authorization_id = json.pos_replacement_authorization_id || false; },
    export_as_JSON() { const json = super.export_as_JSON(...arguments); if (this.pos_replacement_authorization_id) json.pos_replacement_authorization_id = this.pos_replacement_authorization_id; return json; },
    set_quantity(quantity, keepPrice) { if (this.pos_replacement_authorization_id && Math.abs(Number(quantity) - Number(quantityOf(this))) > 0.00001) return; return super.set_quantity(...arguments); },
    set_unit_price(price) { if (this.pos_replacement_authorization_id && Math.abs(Number(price)) > 0.00001) return; return super.set_unit_price(...arguments); },
});

patch(PosStore.prototype, {
    removeOrder(order) {
        // A shared POS removes the local copy immediately after sending it as a
        // draft to the central checkout. That is not an abandoned replacement:
        // retain the authorization until the central checkout finalizes the order.
        if (!isOrderSavedOnServer(order)) {
            cancelPendingAuthorization(this, order?.pos_replacement_payload);
        }
        return super.removeOrder(...arguments);
    },
});
