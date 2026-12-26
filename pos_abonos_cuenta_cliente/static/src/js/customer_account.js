/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { parseFloat } from "@web/views/fields/parsers";
import { patch } from "@web/core/utils/patch";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { debounce } from "@web/core/utils/timing";
import { Component, onWillStart, onWillUnmount, useState } from "@odoo/owl";

import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Order } from "@point_of_sale/app/store/models";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { ConfirmPopup } from "@point_of_sale/app/utils/confirm_popup/confirm_popup";
import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";

function hasCustomerAccountPayment(order) {
    return order
        .get_paymentlines()
        .some((line) => line.payment_method.is_customer_account_method && line.amount > 0);
}

patch(Navbar.prototype, {
    openCustomerAccountScreen() {
        this.closeMenu();
        this.pos.showScreen("CustomerAccountScreen");
    },
});

patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.customer_account_payment_account_id = this.customer_account_payment_account_id || false;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.customer_account_payment_account_id = json.customer_account_payment_account_id || false;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.customer_account_payment_account_id = this.customer_account_payment_account_id || false;
        return json;
    },
});

patch(PaymentScreen.prototype, {
    async _isOrderValid(isForceValidate) {
        const currentOrder = this.currentOrder;
        if (hasCustomerAccountPayment(currentOrder) && !currentOrder.get_partner()) {
            this.popup.add(ErrorPopup, {
                title: _t("Cliente obligatorio"),
                body: _t("Selecciona un cliente antes de usar el método de pago de cuenta de cliente."),
            });
            return false;
        }
        if (hasCustomerAccountPayment(currentOrder) && !this.pos.config.is_customer_account_cashier) {
            this.popup.add(ErrorPopup, {
                title: _t("Abonos a cuenta de cliente"),
                body: _t("Los abonos a cuenta de cliente no están habilitados en este Punto de Venta."),
            });
            return false;
        }
        return await super._isOrderValid(...arguments);
    },
});

export class CustomerAccountScreen extends Component {
    static template = "pos_abonos_cuenta_cliente.CustomerAccountScreen";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
        this.state = useState({
            loading: true,
            query: "",
            accounts: [],
            selectedAccount: null,
            detailsLoading: false,
            showHistory: false,
        });
        this.loadAccounts = debounce(this.loadAccounts, 250);
        onWillStart(() => this.loadAccounts());
        onWillUnmount(() => this.loadAccounts.cancel());
    }

    async loadAccounts() {
        this.state.loading = true;
        try {
            const accounts = await this.orm.call("pos.customer.account", "get_pending_accounts", [
                this.pos.pos_session.id,
                this.state.query,
                100,
                this.state.showHistory,
            ]);
            this.state.accounts = accounts;
            if (this.state.selectedAccount) {
                const selected = accounts.find((account) => account.id === this.state.selectedAccount.id);
                if (selected) {
                    const prev = this.state.selectedAccount;
                    this.state.selectedAccount = {
                        ...prev,
                        ...selected,
                        payments: prev.payments || [],
                    };
                } else {
                    this.state.selectedAccount = null;
                }
            }
        } catch (error) {
            this.notification.add(_t("No se pudieron cargar los abonos pendientes."));
        } finally {
            this.state.loading = false;
        }
    }

    onSearchInput(event) {
        this.state.query = event.target.value;
        this.loadAccounts();
    }

    toggleHistory() {
        this.state.showHistory = !this.state.showHistory;
        this.state.selectedAccount = null;
        this.loadAccounts();
    }

    async selectAccount(account) {
        this.state.detailsLoading = true;
        try {
            this.state.selectedAccount = await this.orm.call(
                "pos.customer.account",
                "get_account_details",
                [this.pos.pos_session.id, account.id]
            );
        } catch (error) {
            this.notification.add(_t("No se pudo cargar el detalle del saldo del cliente."));
        } finally {
            this.state.detailsLoading = false;
        }
    }

    async startPayment() {
        const account = this.state.selectedAccount;
        if (!account || account.remaining_amount <= 0) {
            return;
        }
        const currentOrder = this.pos.get_order();
        if (currentOrder?.get_orderlines().length) {
            const { confirmed } = await this.popup.add(ConfirmPopup, {
                title: _t("Venta actual"),
                body: _t("La venta actual permanecerá abierta. ¿Deseas crear un ticket independiente para el abono?"),
            });
            if (!confirmed) {
                return;
            }
        }
        const defaultAmount =
            account.suggested_payment_amount > 0
                ? account.suggested_payment_amount
                : account.remaining_amount;
        const subtitle =
            account.agreed_installment_amount > 0
                ? _t(
                      "Abono acordado: %s · Pendiente: %s",
                      this.env.utils.formatCurrency(account.agreed_installment_amount),
                      this.env.utils.formatCurrency(account.remaining_amount)
                  )
                : _t("Pendiente: %s", this.env.utils.formatCurrency(account.remaining_amount));
        const { confirmed, payload } = await this.popup.add(NumberPopup, {
            title: _t("Registrar abono"),
            subtitle,
            startingValue: defaultAmount,
            isInputSelected: true,
            nbrDecimal: this.pos.currency.decimal_places,
            inputSuffix: this.pos.currency.symbol,
        });
        if (!confirmed) {
            return;
        }
        const amount = parseFloat(payload || "0");
        if (!amount || amount <= 0 || amount - account.remaining_amount > 0.00001) {
            this.popup.add(ErrorPopup, {
                title: _t("Importe inválido"),
                body: _t("Ingresa un importe mayor que cero y no mayor que el saldo pendiente."),
            });
            return;
        }
        try {
            const productId = await this.orm.call("pos.customer.account", "get_payment_product_id", [
                this.pos.pos_session.id,
            ]);
            await this.pos._addProducts([productId], false);
            await this.pos._loadPartners([account.partner_id]);
            const product = this.pos.db.get_product_by_id(productId);
            const partner = this.pos.db.get_partner_by_id(account.partner_id);
            if (!product || !partner) {
                throw new Error("Los datos para registrar el abono a cuenta de cliente no están disponibles");
            }
            const order = this.pos.add_new_order();
            order.set_partner(partner);
            order.customer_account_payment_account_id = account.id;
            const line = await order.add_product(product, {
                price: amount,
                quantity: 1,
                merge: false,
                extras: { price_type: "manual" },
            });
            line.set_customer_note(`${_t("Abono para")} ${account.reference}`);
            order.save_to_db();
            this.pos.showScreen("ProductScreen");
        } catch (error) {
            this.notification.add(_t("No se pudo crear el ticket de abono a cuenta de cliente."));
        }
    }

    formatSignatureDate(value) {
        if (!value) {
            return "";
        }
        try {
            return formatDateTime(deserializeDateTime(value));
        } catch {
            // Conserva la fecha si proviene de un ticket legado con un formato distinto.
            return value;
        }
    }

    back() {
        this.pos.showScreen("ProductScreen");
    }
}

registry.category("pos_screens").add("CustomerAccountScreen", CustomerAccountScreen);
