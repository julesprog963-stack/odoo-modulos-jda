/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { serializeDateTime } from "@web/core/l10n/dates";
import { patch } from "@web/core/utils/patch";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { Order } from "@point_of_sale/app/store/models";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { CustomerSignaturePopup } from "@pos_customer_signature/js/customer_signature_popup";

const { DateTime } = luxon;

function isCustomerAccountPayment(paymentline) {
    const method = paymentline?.payment_method;
    const name = (method?.name || "").toLowerCase();
    return method?.type === "pay_later" || name.includes("cuenta de cliente");
}

function orderNeedsCustomerSignature(order) {
    return order
        .get_paymentlines()
        .some((paymentline) => isCustomerAccountPayment(paymentline));
}

patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos_customer_signature = this.pos_customer_signature || false;
        this.pos_customer_signature_date = this.pos_customer_signature_date || false;
        this.pos_customer_signature_name = this.pos_customer_signature_name || "";
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_customer_signature = json.pos_customer_signature || false;
        this.pos_customer_signature_date = json.pos_customer_signature_date || false;
        this.pos_customer_signature_name = json.pos_customer_signature_name || "";
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.pos_customer_signature = this.pos_customer_signature || false;
        json.pos_customer_signature_date = this.pos_customer_signature_date || false;
        json.pos_customer_signature_name = this.pos_customer_signature_name || false;
        return json;
    },

    export_for_printing() {
        const data = super.export_for_printing(...arguments);
        data.pos_customer_signature = this.pos_customer_signature || false;
        data.pos_customer_signature_date = this.pos_customer_signature_date || false;
        data.pos_customer_signature_name = this.pos_customer_signature_name || "";
        return data;
    },

    set_customer_signature(signature, signerName = "") {
        this.assert_editable();
        this.pos_customer_signature = signature || false;
        this.pos_customer_signature_name = signerName || this.get_partner()?.name || "";
        this.pos_customer_signature_date = signature
            ? serializeDateTime(DateTime.local())
            : false;
        this.save_to_db();
    },
});

patch(PaymentScreen.prototype, {
    async _captureCustomerSignatureIfNeeded() {
        const order = this.currentOrder;
        if (!orderNeedsCustomerSignature(order)) {
            order.set_customer_signature(false, "");
            return true;
        }
        if (order.pos_customer_signature) {
            return true;
        }

        const { confirmed, payload } = await this.popup.add(CustomerSignaturePopup, {
            title: _t("Firma para cuenta de cliente"),
            signerName: order.get_partner()?.name || "",
        });
        if (!confirmed || !payload?.signature) {
            this.popup.add(ErrorPopup, {
                title: _t("Firma requerida"),
                body: _t("La cuenta de cliente requiere firma de conformidad antes de validar."),
            });
            return false;
        }

        order.set_customer_signature(payload.signature, payload.signerName);
        return true;
    },

    async _isOrderValid(isForceValidate) {
        const valid = await super._isOrderValid(...arguments);
        if (!valid) {
            return false;
        }
        return await this._captureCustomerSignatureIfNeeded();
    },
});
