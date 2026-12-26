/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { parseFloat } from "@web/views/fields/parsers";
import { Order } from "@point_of_sale/app/store/models";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { ConfirmPopup } from "@point_of_sale/app/utils/confirm_popup/confirm_popup";
import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";
import { SelectionPopup } from "@point_of_sale/app/utils/input_popups/selection_popup";
import { clearObsoleteRefundOrders } from "@pos_abonos_cuenta_cliente/js/refund_order_cleanup";

const MODEL = "pos.customer.refund.credit";
const errorBody = (error) => error?.data?.message || error?.message || "No se pudo confirmar la operación. Reintenta para consultar su resultado; no se duplicará el abono.";

patch(Order.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.customer_refund_credit_id = json.customer_refund_credit_id || false;
        this.customer_refund_attempt = json.customer_refund_attempt || false;
    },
    export_as_JSON() {
        return { ...super.export_as_JSON(...arguments),
            customer_refund_credit_id: this.customer_refund_credit_id || false,
            customer_refund_attempt: this.customer_refund_attempt || false };
    },
});

patch(PaymentScreen.prototype, {
    setup() {
        super.setup(...arguments);
        this.refundBalance = useState({ hasDebts: false });
        onWillStart(() => this.loadRefundDebts());
    },
    async loadRefundDebts() {
        this.refundBalance.hasDebts = false;
        const order = this.currentOrder;
        const partner = order?.get_partner();
        if (!partner || !this.pos.config.is_customer_account_cashier || order.get_total_with_tax() >= 0) return;
        try {
            if (order.customer_refund_credit_id) {
                const details = await this.orm.call(MODEL, "get_details", [this.pos.pos_session.id, order.customer_refund_credit_id]);
                if (clearObsoleteRefundOrders(this.pos, details.credit)) {
                    this.notification.add("El saldo de esta devolución cambió. Se retiró el remanente anterior del carrito.");
                    this.pos.showScreen("ProductScreen");
                    return;
                }
            }
            const data = await this.orm.call(MODEL, "get_customer_balances", [this.pos.pos_session.id, partner.id]);
            if (this.currentOrder === order && order.get_partner()?.id === partner.id) {
                this.refundBalance.hasDebts = data.accounts.length > 0;
            }
        } catch {
            this.notification.add("No se pudieron consultar las deudas. Revisa la conexión antes de aplicar un saldo a favor.");
        }
    },
    async selectPartner() {
        if (this.currentOrder.customer_refund_credit_id || this.currentOrder.customer_refund_attempt) {
            return this.popup.add(ErrorPopup, { title: "Cliente de la devolución", body: "No se puede cambiar el cliente de un saldo a favor iniciado." });
        }
        await super.selectPartner(...arguments);
        await this.loadRefundDebts();
    },
    get canApplyRefundToDebt() {
        const order = this.currentOrder;
        return this.refundBalance.hasDebts && order.get_total_with_tax() < 0 &&
            (order.customer_refund_credit_id || order.getHasRefundLines());
    },
    async openRefundDebts() {
        if (this.currentOrder.get_paymentlines().length) {
            return this.popup.add(ErrorPopup, {title: "Pago ya seleccionado", body: "Retira los métodos de pago antes de aplicar el saldo a una deuda."});
        }
        this.pos.showScreen("RefundCreditScreen", { creditId: this.currentOrder.customer_refund_credit_id || false });
    },
    async _isOrderValid() {
        if (this.currentOrder.customer_refund_attempt) {
            await this.popup.add(ErrorPopup, { title: "Aplicación pendiente de confirmar", body: "Abre Abonar a saldo pendiente y reintenta la aplicación iniciada antes de continuar." });
            return false;
        }
        if (this.currentOrder.customer_refund_credit_id) {
            const data = await this.orm.call(MODEL, "get_details", [this.pos.pos_session.id, this.currentOrder.customer_refund_credit_id]);
            if (Math.abs(-this.currentOrder.get_total_with_tax() - data.credit.remaining_amount) > 0.00001 || data.credit.remaining_amount <= 0) {
                await this.popup.add(ErrorPopup, {title: "Saldo actualizado", body: "El remanente cambió. Recupera el saldo a favor para cargar su importe actual."});
                return false;
            }
        }
        return super._isOrderValid(...arguments);
    },
});

patch(Navbar.prototype, {
    async recoverRefundCredit() {
        this.closeMenu();
        const pos = this.pos;
        const popup = this.env.services.popup;
        const partner = pos.get_order()?.get_partner();
        if (!partner) return popup.add(ErrorPopup, {title: "Selecciona un cliente", body: "Selecciona al cliente en el carrito para consultar sus saldos a favor por devolución."});
        try {
            const creditId = pos.get_order()?.customer_refund_credit_id;
            if (creditId) {
                const details = await this.env.services.orm.call(MODEL, "get_details", [pos.pos_session.id, creditId]);
                clearObsoleteRefundOrders(pos, details.credit);
            }
            const result = await this.env.services.orm.call(MODEL, "get_customer_balances", [pos.pos_session.id, partner.id]);
            if (!result.credits.length) return popup.add(ErrorPopup, {title: "Saldos a favor", body: "Este cliente no tiene remanentes de devolución disponibles."});
            const {confirmed, payload} = await popup.add(SelectionPopup, {title: "Recuperar saldo a favor", list: result.credits.map(c => ({id: c.id, item: c.id, label: `${c.reference} — ${this.env.utils.formatCurrency(c.remaining_amount)}`}))});
            if (confirmed) pos.showScreen("RefundCreditScreen", {creditId: payload});
        } catch (error) { await popup.add(ErrorPopup, {title: "No se pudo consultar", body: errorBody(error)}); }
    },
});

export class RefundCreditReceipt extends Component {
    static template = "pos_abonos_cuenta_cliente.RefundCreditReceipt";
    static props = {data: Object, formatCurrency: Function};
}

export class RefundCreditScreen extends Component {
    static template = "pos_abonos_cuenta_cliente.RefundCreditScreen";
    static components = {RefundCreditReceipt};
    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.printer = useService("printer");
        this.sourceOrder = this.props.creditId ? null : this.pos.get_order();
        this.state = useState({credit: null, accounts: [], receipt: null, busy: false, loaded: false, printError: false});
        onWillStart(() => this.refresh());
    }
    get available() { return this.state.credit ? this.state.credit.remaining_amount : -(this.sourceOrder?.get_total_with_tax() || 0); }
    async refresh() {
        try {
            if (this.sourceOrder?.customer_refund_attempt) {
                const result = await this.orm.call(MODEL, "recover_attempt", [this.pos.pos_session.id,
                    this.sourceOrder.customer_refund_attempt.key, this.sourceOrder.get_partner().id]);
                if (result) {
                    this.state.credit = result.credit;
                    this.state.accounts = result.accounts;
                    this.state.receipt = result.receipt;
                    this.releaseSourceOrder();
                    clearObsoleteRefundOrders(this.pos, result.credit);
                    this.state.loaded = true;
                    return;
                }
            }
            const creditId = this.state.credit?.id || this.props.creditId;
            const data = creditId ? await this.orm.call(MODEL, "get_details", [this.pos.pos_session.id, creditId]) :
                await this.orm.call(MODEL, "get_customer_balances", [this.pos.pos_session.id, this.sourceOrder.get_partner().id]);
            this.state.accounts = data.accounts;
            if (data.credit) {
                this.state.credit = data.credit;
                clearObsoleteRefundOrders(this.pos, data.credit);
                this.state.receipt = data.credit.receipts.at(-1) || null;
            }
            this.state.loaded = true;
        } catch (error) { await this.popup.add(ErrorPopup, {title: "Consulta no disponible", body: errorBody(error)}); }
    }
    releaseSourceOrder() {
        if (!this.sourceOrder) return;
        const source = this.sourceOrder;
        // La devolución se confirmó por RPC directa y no por el sincronizador
        // normal del POS. Reutilizamos su hook para retirar la selección y
        // recargar el ticket de origen con su cantidad ya reembolsada.
        this.pos._after_flush_orders([{ data: source.export_as_JSON() }]);
        source.finalized = true;
        this.pos.ordersToUpdateSet.delete(source);
        this.pos.removeOrder(source, false);
        this.pos.add_new_order().set_partner(source.get_partner());
        this.sourceOrder = null;
    }
    discardFailedSourceOrder() {
        if (!this.sourceOrder) return;
        const source = this.sourceOrder;
        const partner = source.get_partner();
        // La aplicación fue rechazada por el servidor: este reembolso no existe.
        // Se retira tanto del POS como del borrador compartido para que el core no
        // lo cuente como una cantidad ya reembolsada al volver a intentarlo.
        this.pos.ordersToUpdateSet.delete(source);
        this.pos.removeOrder(source);
        this.pos.add_new_order().set_partner(partner);
        this.sourceOrder = null;
    }
    async apply(account) {
        if (this.state.busy) return;
        const max = Math.min(this.available, account.remaining_amount);
        let attempt = this.sourceOrder?.customer_refund_attempt || this.attempt;
        if (attempt && attempt.account_id !== account.id) {
            return this.popup.add(ErrorPopup, {title: "Operación pendiente", body: "Reintenta primero el abono anterior para confirmar su resultado."});
        }
        if (!attempt) {
            const {confirmed, payload} = await this.popup.add(NumberPopup, {title: max === account.remaining_amount ? "Liquidar saldo pendiente" : "Abonar a saldo pendiente", startingValue: max, isInputSelected: true, nbrDecimal: this.pos.currency.decimal_places});
            if (!confirmed) return;
            const amount = parseFloat(payload || "0");
            if (!Number.isFinite(amount) || amount <= 0 || amount > max + 0.00001) {
                return this.popup.add(ErrorPopup, {title: "Importe inválido", body: "El importe debe ser positivo y no superar la deuda ni el saldo a favor."});
            }
            if (!this.state.credit) {
                const decision = await this.popup.add(ConfirmPopup, {title: "Confirmar devolución y abono", body: "Se guardará la devolución y se aplicará este importe a la deuda. El remanente quedará disponible para devolverlo en efectivo, vale u otro método. ¿Continuar?"});
                if (!decision.confirmed) return;
            }
            attempt = {key: crypto.randomUUID(), account_id: account.id, amount};
            this.attempt = attempt;
            if (this.sourceOrder) { this.sourceOrder.customer_refund_attempt = attempt; this.sourceOrder.save_to_db(); }
        }
        this.state.busy = true;
        try {
            const result = await this.orm.call(MODEL, "apply_to_account", [this.pos.pos_session.id, this.state.credit?.id || false,
                this.sourceOrder?.export_as_JSON() || false, account.id, attempt.amount, attempt.key]);
            this.state.credit = result.credit;
            this.state.accounts = result.accounts;
            this.state.receipt = result.receipt;
            this.attempt = null;
            this.releaseSourceOrder();
            clearObsoleteRefundOrders(this.pos, result.credit);
            await this.printReceipt();
            if ((!this.state.accounts.length || this.available <= 0) && !this.state.printError) await this.returnToPayment();
        } catch (error) {
            // Una excepción funcional confirma que no se aplicó nada. A diferencia de
            // una respuesta perdida, no debemos conservar un borrador de devolución.
            if (error?.data?.name?.startsWith("odoo.exceptions.")) {
                this.attempt = null;
                this.discardFailedSourceOrder();
            }
            await this.popup.add(ErrorPopup, {title: "No se confirmó la aplicación", body: errorBody(error)});
        } finally { this.state.busy = false; }
    }
    async printReceipt() {
        if (!this.state.receipt) return;
        this.state.printError = false;
        try {
            const printed = await this.printer.print(RefundCreditReceipt, {data: this.state.receipt, formatCurrency: this.env.utils.formatCurrency}, {webPrintFallback: true});
            this.state.printError = !printed;
        } catch { this.state.printError = true; }
    }
    async returnToPayment() {
        if (!this.state.credit) { this.pos.showScreen("PaymentScreen"); return; }
        const data = await this.orm.call(MODEL, "get_details", [this.pos.pos_session.id, this.state.credit.id]);
        this.state.credit = data.credit;
        clearObsoleteRefundOrders(this.pos, data.credit);
        if (data.credit.remaining_amount <= 0) { this.pos.showScreen("ProductScreen"); return; }
        const productId = await this.orm.call("pos.customer.account", "get_payment_product_id", [this.pos.pos_session.id]);
        await this.pos._addProducts([productId], false);
        await this.pos._loadPartners([data.credit.partner_id]);
        let order = this.pos.get_order();
        if (order?.customer_refund_credit_id !== data.credit.id) {
            order = this.pos.get_order_list().find(candidate => !candidate.finalized && candidate.customer_refund_credit_id === data.credit.id);
            if (order) this.pos.set_order(order);
            else order = this.pos.add_new_order();
        }
        for (const line of [...order.get_paymentlines()]) order.remove_paymentline(line);
        for (const line of [...order.get_orderlines()]) order.removeOrderline(line);
        order.set_partner(this.pos.db.get_partner_by_id(data.credit.partner_id));
        order.customer_refund_credit_id = data.credit.id;
        const line = await order.add_product(this.pos.db.get_product_by_id(productId), {price: data.credit.remaining_amount, quantity: -1, merge: false, extras: {price_type: "manual"}});
        line.set_customer_note(`Remanente de devolución ${data.credit.reference}`);
        order.save_to_db();
        this.pos.showScreen("PaymentScreen");
    }
    async back() {
        if (this.state.busy) return;
        try { await this.returnToPayment(); }
        catch (error) { await this.popup.add(ErrorPopup, {title: "No se pudo volver a cobro", body: errorBody(error)}); }
    }
}
registry.category("pos_screens").add("RefundCreditScreen", RefundCreditScreen);
