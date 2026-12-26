/** @odoo-module **/

import { Order, Orderline as PosOrderline } from "@point_of_sale/app/store/models";
import { OrderWidget } from "@point_of_sale/app/generic_components/order_widget/order_widget";
import { _t } from "@web/core/l10n/translation";
import { formatMonetary } from "@web/views/fields/formatters";
import { roundPrecision as round_pr } from "@web/core/utils/numbers";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { patch } from "@web/core/utils/patch";

function m2oId(value) {
    return Array.isArray(value) ? value[0] : value || false;
}

function pricelistHasMinimumRule(pricelist) {
    return Boolean(pricelist?.minimum_rule_active && Number(pricelist.minimum_rule_amount || 0) > 0);
}

function formatCurrency(order, amount) {
    const envFormatter = order.env?.utils?.formatCurrency;
    if (envFormatter) {
        return envFormatter(amount);
    }
    return formatMonetary(amount, {
        currencyId: order.pos.currency.id,
    });
}

patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.minimum_pricelist_rule_state = this.minimum_pricelist_rule_state || {
            active: false,
            allowed: true,
            message: "",
        };
        this.minimum_pricelist_rule_candidate_pricelist =
            this.minimum_pricelist_rule_candidate_pricelist || false;
        this._minimumPricelistRuleApplying = false;
    },

    init_from_JSON(json) {
        // El core carga primero cliente y tarifa, después agrega las líneas una a una.
        this._loadingMinimumLines = true;
        try {
            super.init_from_JSON(...arguments);
        } finally {
            this._loadingMinimumLines = false;
        }
        const partnerList = this.getPartnerPricelist();
        const savedList = this.pos.pricelists.find((p) => p.id === json.minimum_candidate_id);
        const explicitList = this.pricelist?.id !== this.getMinimumPricelistBasePricelist()?.id
            && this.pricelist;
        this.minimum_pricelist_rule_candidate_pricelist = savedList || explicitList || partnerList || this.pricelist;
        if (this.locked || this.finalized || this.get_paymentlines().length) {
            return;
        }
        const candidate = this.getMinimumPricelistCandidate();
        if (!pricelistHasMinimumRule(candidate)) {
            return;
        }
        // Pedidos anteriores a la migración carecen del origen del precio.
        // Un importe de tarifa pública puede aparecer como "manual" por inferencia del core.
        const base = this.getMinimumPricelistBasePricelist();
        for (const line of this.get_orderlines()) {
            if (line.get_quantity() <= 0 || line.refunded_orderline_id) {
                line.price_type = "manual";
            } else if (line._missingPriceOrigin && !line.sale_order_line_id &&
                       !line.comboParent && !line.comboLines?.length && !line.get_price_extra()) {
                const pieces = line.is_package_line ? line.pieces_per_package : 1;
                const matches = [base, candidate].some((list) => {
                    const unit = line.product.get_price(list, line.get_quantity() * pieces) * pieces;
                    return !round_pr(unit - line.get_unit_price(), this.pos.currency.rounding);
                });
                if (matches && !(line.is_package_line && line.product.x_use_package_price)) {
                    line.price_type = "original";
                }
            }
        }
        this.refreshMinimumPrices();
    },

    export_as_JSON() {
        const data = super.export_as_JSON(...arguments);
        data.minimum_candidate_id = this.getMinimumPricelistCandidate()?.id || false;
        return data;
    },

    refreshMinimumPrices() {
        if (this.locked || this.finalized || this.get_paymentlines().length) {
            return;
        }
        for (const line of this.get_orderlines()) {
            if (line.get_quantity() < 0 || line.refunded_orderline_id) {
                line.price_type = "manual";
            }
        }
        const previous = this.getMinimumPricelistCandidate();
        const candidate = this.pos.pricelists.find((p) => p.id === previous?.id)
            || this.getPartnerPricelist() || this.getMinimumPricelistBasePricelist();
        this.applyMinimumPricelistRule(candidate, true);
    },

    async validateMinimumPrices(popup) {
        const candidate = this.getMinimumPricelistCandidate();
        if (!pricelistHasMinimumRule(candidate) && !pricelistHasMinimumRule(this.pricelist)
            && !pricelistHasMinimumRule(this.getPartnerPricelist())) {
            return true;
        }
        try {
            await this.pos.orm.call("pos.order", "check_pos_minimum_prices", [this.export_as_JSON()]);
            return true;
        } catch (error) {
            await popup.add(ErrorPopup, {
                title: _t("Revisa la lista de precios"),
                body: error?.data?.message || error.message || _t("No se pudo comprobar el importe."),
            });
            return false;
        }
    },

    getMinimumPricelistBasePricelist() {
        return this.pos.default_pricelist || this.pos.getDefaultPricelist?.() || this.pricelist;
    },

    getPartnerPricelist(partner = this.get_partner()) {
        const pricelistId = m2oId(partner?.property_product_pricelist);
        return pricelistId
            ? this.pos.pricelists.find((pricelist) => pricelist.id === pricelistId)
            : false;
    },

    getMinimumPricelistCandidate() {
        return this.minimum_pricelist_rule_candidate_pricelist || this.getPartnerPricelist();
    },

    getMinimumPricelistBaseSubtotal(basePricelist = this.getMinimumPricelistBasePricelist()) {
        return round_pr(
            this.get_orderlines().reduce((sum, line) => {
                // A voucher is a settlement of the purchase, not a product that
                // reduces eligibility for the customer's pricelist.
                if (
                    line.pos_refund_voucher_discount ||
                    (this.pos.pos_refund_voucher_product_id &&
                        line.product?.id === this.pos.pos_refund_voucher_product_id)
                ) {
                    return sum;
                }
                const quantity = line.get_quantity();
                // Refund lines must affect the order total, but not the minimum
                // purchase amount required for the replacement products.
                if (quantity <= 0) {
                    return sum;
                }
                if (!line.product || line.price_type !== "original") {
                    return sum + line.get_price_without_tax();
                }
                const pieces = line.is_package_line ? line.pieces_per_package : 1;
                const unitPrice = line.product.get_price(
                    basePricelist, quantity * pieces, line.get_price_extra()
                ) * pieces;
                return sum + round_pr(unitPrice, this.pos.currency.rounding) * quantity;
            }, 0),
            this.pos.currency.rounding
        );
    },

    getMinimumPricelistRuleState(candidatePricelist = this.getPartnerPricelist()) {
        const basePricelist = this.getMinimumPricelistBasePricelist();
        if (!candidatePricelist || !pricelistHasMinimumRule(candidatePricelist)) {
            return {
                active: false,
                allowed: true,
                pricelist: candidatePricelist || basePricelist,
                basePricelist,
                minimumAmount: 0,
                baseSubtotal: 0,
                missingAmount: 0,
                message: "",
            };
        }

        const baseSubtotal = this.getMinimumPricelistBaseSubtotal(basePricelist);
        const minimumAmount = Number(candidatePricelist.minimum_rule_amount || 0);
        const allowed = round_pr(baseSubtotal - minimumAmount, this.pos.currency.rounding) >= 0;
        const missingAmount = allowed ? 0 : Math.max(minimumAmount - baseSubtotal, 0);
        const formattedMinimum = formatCurrency(this, minimumAmount);
        const formattedMissing = formatCurrency(this, missingAmount);
        const template =
            candidatePricelist.minimum_rule_message ||
            _t("Esta lista requiere una compra minima de %(amount)s");
        const message = allowed
            ? ""
            : template.replace("%(amount)s", formattedMinimum);

        return {
            active: true,
            allowed,
            pricelist: allowed ? candidatePricelist : basePricelist,
            basePricelist,
            candidatePricelist,
            minimumAmount,
            baseSubtotal,
            missingAmount,
            message,
            detail: allowed
                ? ""
                : _t("Faltan %s para aplicar la lista especial.").replace("%s", formattedMissing),
        };
    },

    applyMinimumPricelistRule(candidatePricelist = this.getMinimumPricelistCandidate(), force = false) {
        if (this._minimumPricelistRuleApplying || this._loadingMinimumLines || this.locked || this.finalized) {
            return;
        }
        this.minimum_pricelist_rule_candidate_pricelist = candidatePricelist || false;
        const state = this.getMinimumPricelistRuleState(candidatePricelist);
        this.minimum_pricelist_rule_state = state;
        const targetPricelist = state.pricelist || this.getMinimumPricelistBasePricelist();
        if (targetPricelist && (force || this.pricelist?.id !== targetPricelist.id)) {
            this._minimumPricelistRuleApplying = true;
            try {
                this.set_pricelist(targetPricelist);
            } finally {
                this._minimumPricelistRuleApplying = false;
            }
        }
    },

    updatePricelistAndFiscalPosition(newPartner) {
        super.updatePricelistAndFiscalPosition(...arguments);
        this.minimum_pricelist_rule_candidate_pricelist = this.getPartnerPricelist(newPartner);
        this.applyMinimumPricelistRule(this.getPartnerPricelist(newPartner));
    },

    add_orderline(line) {
        const result = super.add_orderline(...arguments);
        this.applyMinimumPricelistRule();
        return result;
    },

    removeOrderline(line) {
        const result = super.removeOrderline(...arguments);
        this.applyMinimumPricelistRule();
        return result;
    },

    set_pricelist(pricelist) {
        const result = super.set_pricelist(...arguments);
        if (!this._minimumPricelistRuleApplying) {
            this.applyMinimumPricelistRule(pricelist);
        }
        return result;
    },
});

patch(PosOrderline.prototype, {
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this._missingPriceOrigin = !json.price_type;
    },

    set_quantity(quantity, keep_price) {
        const result = super.set_quantity(...arguments);
        if (!this.order?._minimumPricelistRuleApplying) {
            this.order?.applyMinimumPricelistRule();
        }
        return result;
    },
});

patch(PaymentScreen.prototype, {
    async _isOrderValid() {
        if (!await super._isOrderValid(...arguments)) {
            return false;
        }
        return this.currentOrder.validateMinimumPrices(this.popup);
    },
});

patch(OrderWidget.prototype, {
    get minimumPricelistRuleState() {
        if (!this.props.editable) {
            return false;
        }
        const currentOrder = this.env.services.pos?.get_order?.();
        const state = currentOrder?.minimum_pricelist_rule_state;
        return state?.active && !state.allowed ? state : false;
    },
});
