/** @odoo-module **/

import { toRaw } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { Order } from "@point_of_sale/app/store/models";
import { SendButton } from "@pos_send_confirm_receipt/js/send_button";
import {
    getOriginCashierName,
    isOriginCashierChangeLocked,
    normalizeOriginCashierId,
} from "@pos_origin_cashier/js/origin_cashier_utils";

// El permiso de envío vive fuera del pedido reactivo. Al liberarlo no se vuelve a guardar.
const explicitSends = new WeakSet();

// Mantiene el campo origin_cashier_id en las órdenes creadas desde el POS.
patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.origin_cashier_id = this.origin_cashier_id || null;
        this.origin_cashier_name = this.origin_cashier_name || null;
    },
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.origin_cashier_id = normalizeOriginCashierId(json.origin_cashier_id);
        this.origin_cashier_name = getOriginCashierName(
            this.pos?.employee_by_id,
            this.origin_cashier_id,
            json.origin_cashier_name || null
        );
    },
    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.origin_cashier_id = normalizeOriginCashierId(this.origin_cashier_id);
        json.origin_cashier_name = getOriginCashierName(
            this.pos?.employee_by_id,
            json.origin_cashier_id,
            this.origin_cashier_name
        );
        json.origin_cashier_explicit_send = explicitSends.has(toRaw(this));
        return json;
    },
    setOriginCashier(employee, { save = true } = {}) {
        const employeeId = normalizeOriginCashierId(employee?.id);
        if (!employeeId) {
            return false;
        }
        if (this.isOriginCashierLocked() && this.origin_cashier_id !== employeeId) {
            return false;
        }
        const changed = this.origin_cashier_id !== employeeId;
        this.origin_cashier_id = employeeId;
        this.origin_cashier_name = employee.name || this.origin_cashier_name || null;
        if (save && changed) {
            this.save_to_db();
        }
        return changed;
    },
    isOriginCashierLocked() {
        return isOriginCashierChangeLocked(this);
    },
    captureSendingCashier() {
        if (this.finalized || ["paid", "done", "invoiced", "cancel"].includes(this.state)) {
            return false;
        }
        const cashier = this.pos?.get_cashier?.();
        if (!cashier?.id) {
            return false;
        }
        const cashierId = normalizeOriginCashierId(cashier.id);
        const changed = this.origin_cashier_id !== cashierId;
        this.origin_cashier_id = cashierId;
        this.origin_cashier_name = cashier.name || null;
        if (changed) {
            this.save_to_db();
        }
        return changed;
    },
});

// Solo el botón Enviar define el vendedor de origen.
patch(SendButton.prototype, {
    async _saveCurrentOrderForLater() {
        const order = this.pos.get_order();
        if (!order?.pos?.config?.module_pos_hr || !order.pos.get_cashier?.()?.id) {
            throw new Error("Selecciona un cajero antes de enviar la orden.");
        }
        const previousId = order.origin_cashier_id;
        const previousName = order.origin_cashier_name;
        order.captureSendingCashier();
        explicitSends.add(toRaw(order));
        try {
            return await super._saveCurrentOrderForLater(...arguments);
        } catch (error) {
            order.origin_cashier_id = previousId;
            order.origin_cashier_name = previousName;
            order.save_to_db();
            throw error;
        } finally {
            explicitSends.delete(toRaw(order));
        }
    },
});
