/** @odoo-module **/

import { Component } from "@odoo/owl";

export class RefundVoucherReceipt extends Component {
    static template = "pos_vales_de_devolucion.RefundVoucherReceipt";
    static props = {
        data: Object,
        formatCurrency: Function,
    };
}
