/** @odoo-module **/

import {
    quotationDiscountPercent,
    quotationPublicUnitDisplayPrice,
} from "@pos_quotation_receipt/js/quotation_pricing";

function makeLine({ quantity = 1, pieces = 0, publicPrice = 35, taxRate = 0 } = {}) {
    const priceCalls = [];
    const line = {
        is_package_line: pieces > 0,
        pieces_per_package: pieces,
        pos: {
            currency: { rounding: 0.01 },
            config: { iface_tax_included: "total" },
        },
        get_quantity: () => quantity,
        get_price_extra: () => 0,
        get_product: () => ({
            get_price(pricelist, pricingQuantity) {
                priceCalls.push({ pricelist, pricingQuantity });
                return publicPrice;
            },
        }),
        compute_fixed_price: (price) => price,
        _getProductTaxesAfterFiscalPosition: () => [],
        compute_all: (taxes, price) => ({
            total_excluded: price,
            total_included: price * (1 + taxRate),
        }),
    };
    return { line, priceCalls };
}

QUnit.module("POS quotation pricelist pricing", () => {
    QUnit.test("computes the discount from public and effective unit prices", (assert) => {
        const discount = quotationDiscountPercent(35, 35 / 1.1);
        assert.strictEqual(discount.toFixed(2), "9.09");
    });

    QUnit.test("keeps quantity-rule pricing unitary", (assert) => {
        const publicPricelist = { id: 1 };
        const { line, priceCalls } = makeLine({ quantity: 4, publicPrice: 35 });
        const publicUnitPrice = quotationPublicUnitDisplayPrice(line, publicPricelist);

        assert.strictEqual(publicUnitPrice, 35);
        assert.deepEqual(priceCalls, [{ pricelist: publicPricelist, pricingQuantity: 4 }]);
    });

    QUnit.test("prices packages with their stock quantity and unit multiplier", (assert) => {
        const publicPricelist = { id: 1 };
        const { line, priceCalls } = makeLine({ quantity: 4, pieces: 6, publicPrice: 3 });
        const publicPackagePrice = quotationPublicUnitDisplayPrice(line, publicPricelist);

        assert.strictEqual(publicPackagePrice, 18);
        assert.deepEqual(priceCalls, [{ pricelist: publicPricelist, pricingQuantity: 24 }]);
    });

    QUnit.test("does not report a discount when the net price is not lower", (assert) => {
        assert.strictEqual(quotationDiscountPercent(35, 35), 0);
        assert.strictEqual(quotationDiscountPercent(35, 40), 0);
    });
});
