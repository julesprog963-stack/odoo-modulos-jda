/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { Order, Orderline } from "@point_of_sale/app/store/models";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Component } from "@odoo/owl";
import { VoucherRedeemPopup } from "@pos_vales_de_devolucion/js/voucher_redeem_popup";

function roundCurrency(pos, amount) {
    const rounding = pos.currency.rounding || 0.01;
    return Math.round(amount / rounding) * rounding;
}

function showRefundVoucherError(component, body) {
    component.popup.add(ErrorPopup, {
        title: _t("Refund Vouchers"),
        body,
    });
}

function hasNegativeLine(order) {
    return order.get_orderlines().some((line) => {
        const quantity = Number(line.get_quantity?.() || 0);
        const unitPrice = Number(line.get_unit_price?.() || 0);
        const lineTotal = Number(line.get_price_with_tax?.() || 0);
        return quantity < 0 || unitPrice < 0 || lineTotal < 0;
    });
}

async function validateRefundVoucher(component, identifier, orderTotal = null) {
    const order = component.currentOrder || component.pos.get_order();
    return await component.orm.call("pos.refund.voucher", "validate_from_pos", [
        (identifier || "").trim().toUpperCase(),
        orderTotal === null ? order.get_total_with_tax() : orderTotal,
        component.pos.currency.id,
        component.pos.company.id,
    ]);
}

async function getRefundVoucherDiscountProduct(pos, orm) {
    if (!pos.pos_refund_voucher_product_id) {
        pos.pos_refund_voucher_product_id = await orm.call(
            "pos.refund.voucher",
            "get_redeem_discount_product_id",
            []
        );
    }
    const productId = pos.pos_refund_voucher_product_id;
    let product = pos.db?.get_product_by_id(productId);
    if (product) {
        return product;
    }
    if (typeof pos.getProductById === "function") {
        return await pos.getProductById(productId);
    }
    if (typeof pos._addProducts === "function") {
        await pos._addProducts([productId], false);
        product = pos.db?.get_product_by_id(productId);
        if (product) {
            return product;
        }
    }
    if (
        typeof pos._loadProductByIds === "function" &&
        typeof pos._loadProductProduct === "function"
    ) {
        const products = await pos._loadProductByIds([productId]);
        pos._loadProductProduct(products);
        product = pos.db?.get_product_by_id(productId);
        if (product) {
            return product;
        }
    }
    return false;
}

async function applyRefundVoucherAsDiscount(component, voucher, identifier = "") {
    const order = component.currentOrder || component.pos.get_order();
    if (!order) {
        return false;
    }
    if (order.has_refund_voucher && order.has_refund_voucher()) {
        showRefundVoucherError(component, _t("This order already has a voucher applied."));
        return false;
    }
    const voucherInAnotherOrder = component.pos.orders.find(
        (candidate) =>
            candidate !== order &&
            candidate.has_refund_voucher &&
            candidate.has_refund_voucher() &&
            candidate.pos_refund_voucher_id === voucher.id
    );
    if (voucherInAnotherOrder) {
        showRefundVoucherError(component, _t("This voucher is already applied to another open order."));
        return false;
    }
    const saleTotal = order.get_total_with_tax();
    const appliedAmount = roundCurrency(component.pos, Math.min(saleTotal, voucher.available_amount ?? voucher.amount));
    if (appliedAmount <= 0) {
        showRefundVoucherError(component, _t("Vouchers can only be redeemed on sales with a positive total."));
        return false;
    }
    const voucherProduct = await getRefundVoucherDiscountProduct(component.pos, component.orm);
    if (!voucherProduct) {
        showRefundVoucherError(component, _t("The technical voucher redemption product was not found."));
        return false;
    }

    const line = await order.add_product(voucherProduct, {
        price: -appliedAmount,
        quantity: 1,
        merge: false,
        extras: {
            price_type: "manual",
            pos_refund_voucher_discount: true,
        },
    });
    if (line) {
        order.set_refund_voucher(voucher, identifier || voucher.code);
        order.pos_refund_voucher_issue_requested = false;
        order.pos_refund_voucher_sale_total_before_discount = saleTotal;
        line.set_customer_note(`Voucher ${voucher.name || voucher.code}`);
        component.notification.add(
            _t("Voucher applied for %s.", component.env.utils.formatCurrency(appliedAmount))
        );
        order.save_to_db();
    }
    return Boolean(line);
}

patch(Orderline.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_refund_voucher_discount = Boolean(json.pos_refund_voucher_discount);
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        if (this.pos_refund_voucher_discount) {
            json.pos_refund_voucher_discount = true;
        }
        return json;
    },

    set_unit_price(price) {
        if (this.pos_refund_voucher_discount && !this.order?._updating_refund_voucher_line) {
            return;
        }
        return super.set_unit_price(...arguments);
    },

    set_discount(discount) {
        if (this.pos_refund_voucher_discount && !this.order?._updating_refund_voucher_line) {
            return;
        }
        return super.set_discount(...arguments);
    },

    set_quantity(quantity, keep_price) {
        if (this.pos_refund_voucher_discount && !this.order?._updating_refund_voucher_line) {
            return super.set_quantity(1, keep_price);
        }
        return super.set_quantity(...arguments);
    },
});

patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos_refund_voucher = this.pos_refund_voucher || null;
        this.pos_refund_voucher_id = this.pos_refund_voucher_id || false;
        this.pos_refund_voucher_identifier = this.pos_refund_voucher_identifier || "";
        this.pos_refund_voucher_sale_total_before_discount =
            this.pos_refund_voucher_sale_total_before_discount || 0;
        this.pos_refund_voucher_issue_requested =
            this.pos_refund_voucher_issue_requested || false;
        this.pos_refund_voucher_issued = this.pos_refund_voucher_issued || null;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.pos_refund_voucher = json.pos_refund_voucher || null;
        this.pos_refund_voucher_id = json.pos_refund_voucher_id || false;
        this.pos_refund_voucher_identifier = json.pos_refund_voucher_identifier || "";
        this.pos_refund_voucher_sale_total_before_discount =
            json.pos_refund_voucher_sale_total_before_discount || 0;
        this.pos_refund_voucher_issue_requested =
            json.pos_refund_voucher_issue_requested || false;
        this.pos_refund_voucher_issued = json.pos_refund_voucher_issued || null;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.pos_refund_voucher = this.pos_refund_voucher || null;
        json.pos_refund_voucher_issue_requested = Boolean(
            this.pos_refund_voucher_issue_requested
        );
        json.pos_refund_voucher_id =
            (this.pos_refund_voucher && this.pos_refund_voucher.id) ||
            this.pos_refund_voucher_id ||
            false;
        json.pos_refund_voucher_identifier = this.pos_refund_voucher_identifier || false;
        json.pos_refund_voucher_sale_total_before_discount =
            this.pos_refund_voucher_sale_total_before_discount || 0;
        return json;
    },

    export_for_printing() {
        const data = super.export_for_printing(...arguments);
        data.pos_refund_voucher_issued = this.pos_refund_voucher_issued || null;
        return data;
    },

    has_refund_voucher() {
        return Boolean(this.pos_refund_voucher || this.pos_refund_voucher_id);
    },

    set_refund_voucher(voucher, identifier = "") {
        this.assert_editable();
        this.pos_refund_voucher = voucher;
        this.pos_refund_voucher_id = voucher ? voucher.id : false;
        this.pos_refund_voucher_identifier = identifier;
        this.save_to_db();
    },

    clear_refund_voucher() {
        this.pos_refund_voucher_sale_total_before_discount = 0;
        this.set_refund_voucher(null, "");
    },

    getAppliedVoucherAmount() {
        return -this.get_refund_voucher_discount_lines().reduce(
            (sum, line) => sum + line.get_price_with_tax(), 0
        );
    },

    get_refund_voucher_discount_lines() {
        return this.get_orderlines().filter(
            (line) =>
                line.pos_refund_voucher_discount ||
                (this.pos.pos_refund_voucher_product_id &&
                    line?.product?.id === this.pos.pos_refund_voucher_product_id)
        );
    },

    removeOrderline(line) {
        const isVoucherLine =
            line?.pos_refund_voucher_discount ||
            (this.pos.pos_refund_voucher_product_id &&
                line?.product?.id === this.pos.pos_refund_voucher_product_id);
        const result = super.removeOrderline(...arguments);
        if (isVoucherLine) {
            this.clear_refund_voucher();
        }
        return result;
    },
});

export class RefundVoucherButton extends Component {
    static template = "pos_vales_de_devolucion.RefundVoucherButton";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
    }

    get currentOrder() {
        return this.pos.get_order();
    }

    async click() {
        if (this.currentOrder.has_refund_voucher && this.currentOrder.has_refund_voucher()) {
            showRefundVoucherError(this, _t("This order already has a voucher applied."));
            return;
        }
        if (this.currentOrder.get_total_with_tax() <= 0) {
            showRefundVoucherError(this, _t("Vouchers can only be redeemed on sales with a positive total."));
            return;
        }

        const saleTotal = this.currentOrder.get_total_with_tax();
        const { confirmed, payload } = await this.popup.add(VoucherRedeemPopup, {
            validateVoucher: (identifier) => validateRefundVoucher(this, identifier, saleTotal),
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (confirmed && payload) {
            await applyRefundVoucherAsDiscount(this, payload, payload.code);
        }
    }
}

ProductScreen.addControlButton({
    component: RefundVoucherButton,
    condition: function () {
        return true;
    },
});

patch(PosStore.prototype, {
    async _save_to_server(orders, options) {
        const result = await super._save_to_server(...arguments);
        for (const serverOrder of result || []) {
            const order = this.orders.find((candidate) => candidate.name === serverOrder.pos_reference);
            if (order && serverOrder.pos_refund_voucher) {
                order.pos_refund_voucher_issued = serverOrder.pos_refund_voucher;
            }
        }
        return result;
    },
});

patch(PaymentScreen.prototype, {
    _getRefundVoucherPaymentMethod() {
        return this.payment_methods_from_config.find(
            (method) => method.is_pos_refund_voucher_method
        );
    },

    _showRefundVoucherError(body) {
        showRefundVoucherError(this, body);
    },

    _removeVoucherPaymentLines() {
        const method = this._getRefundVoucherPaymentMethod();
        if (!method) {
            return;
        }
        for (const line of [...this.currentOrder.get_paymentlines()]) {
            if (line.payment_method.id === method.id) {
                this.currentOrder.remove_paymentline(line);
            }
        }
    },

    canIssueRefundVoucher() {
        const order = this.currentOrder;
        return Boolean(
            order &&
                order.get_total_with_tax() < 0 &&
                hasNegativeLine(order)
        );
    },

    async clickIssueRefundVoucher() {
        const method = this._getRefundVoucherPaymentMethod();
        if (!method) {
            this._showRefundVoucherError(
                _t("Add a payment method marked as a refund voucher method to this Point of Sale.")
            );
            return;
        }
        if (!this.canIssueRefundVoucher()) {
            this._showRefundVoucherError(
                _t(
                    "A negative POS order with at least one negative line is required " +
                        "to issue a voucher."
                )
            );
            return;
        }

        for (const line of [...this.currentOrder.get_paymentlines()]) {
            this.currentOrder.remove_paymentline(line);
        }
        this.currentOrder.pos_refund_voucher_issue_requested = true;
        this.currentOrder.clear_refund_voucher();
        const paymentLine = this.currentOrder.add_paymentline(method);
        if (paymentLine) {
            paymentLine.set_amount(this.currentOrder.get_total_with_tax());
            this.notification.add(_t("The voucher will be generated when the refund is validated."));
        }
    },

    async _validateRefundVoucher(identifier) {
        return await validateRefundVoucher(this, identifier);
    },

    async clickRedeemVoucher() {
        if (this.currentOrder.has_refund_voucher && this.currentOrder.has_refund_voucher()) {
            this._showRefundVoucherError(_t("This order already has a voucher applied."));
            return;
        }
        if (this.currentOrder.get_total_with_tax() <= 0) {
            this._showRefundVoucherError(_t("Vouchers can only be redeemed on sales with a positive total."));
            return;
        }

        const { confirmed, payload } = await this.popup.add(VoucherRedeemPopup, {
            validateVoucher: this._validateRefundVoucher.bind(this),
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (!confirmed || !payload) {
            return;
        }

        await applyRefundVoucherAsDiscount(this, payload, payload.code);
    },

    async _isOrderValid(isForceValidate) {
        const valid = await super._isOrderValid(...arguments);
        if (!valid) {
            return false;
        }
        if (this.currentOrder.has_refund_voucher && this.currentOrder.has_refund_voucher()) {
            if (!this.currentOrder.pos_refund_voucher) {
                this._showRefundVoucherError(_t("Enter the voucher again before validating the order."));
                return false;
            }
            const voucherLines = this.currentOrder.get_refund_voucher_discount_lines();
            if (voucherLines.length !== 1) {
                this._showRefundVoucherError(_t("The order must have exactly one voucher discount line."));
                return false;
            }
            const appliedAmount = this.currentOrder.getAppliedVoucherAmount();
            const validationTotal = this.currentOrder.get_total_with_tax() + appliedAmount;
            const result = await validateRefundVoucher(
                this,
                this.currentOrder.pos_refund_voucher_identifier ||
                    this.currentOrder.pos_refund_voucher.code,
                validationTotal
            );
            if (!result.valid) {
                this._showRefundVoucherError(result.message || _t("Voucher unavailable"));
                return false;
            }
            if (roundCurrency(this.pos, result.voucher.applicable_amount - appliedAmount) !== 0) {
                this._showRefundVoucherError(_t("El importe del vale cambió. Quite el vale y vuelva a aplicarlo."));
                return false;
            }
        }
        return true;
    },

    async _finalizeValidation() {
        await super._finalizeValidation(...arguments);
    },
});
