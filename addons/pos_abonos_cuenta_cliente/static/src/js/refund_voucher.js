/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import "@pos_vales_de_devolucion/js/pos_vales_de_devolucion";

patch(PaymentScreen.prototype, {
    canIssueRefundVoucher() {
        return Boolean(this.currentOrder.customer_refund_credit_id && this.currentOrder.get_total_with_tax() < 0)
            || super.canIssueRefundVoucher(...arguments);
    },
});
