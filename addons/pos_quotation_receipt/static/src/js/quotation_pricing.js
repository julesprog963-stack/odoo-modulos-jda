/** @odoo-module **/

function finiteNumber(value, fallback = 0) {
    const number = Number(value);
    return Number.isFinite(number) ? number : fallback;
}

function lineProduct(line) {
    return line.get_product ? line.get_product() : line.product;
}

function linePricingQuantity(line) {
    const lineQuantity = Math.abs(finiteNumber(line.get_quantity?.(), 1)) || 1;
    if (!line.is_package_line) {
        return lineQuantity;
    }
    const pieces = Math.abs(finiteNumber(line.pieces_per_package, 1)) || 1;
    return lineQuantity * pieces;
}

function lineUnitMultiplier(line) {
    if (!line.is_package_line) {
        return 1;
    }
    return Math.abs(finiteNumber(line.pieces_per_package, 1)) || 1;
}

export function quotationDiscountPercent(publicPrice, netPrice) {
    const publicAmount = finiteNumber(publicPrice);
    const netAmount = finiteNumber(netPrice);
    if (publicAmount <= 0 || netAmount >= publicAmount) {
        return 0;
    }
    return ((publicAmount - netAmount) / publicAmount) * 100;
}

export function quotationPublicUnitDisplayPrice(line, publicPricelist) {
    const product = lineProduct(line);
    if (!product?.get_price || !publicPricelist) {
        const corePublicPrice = finiteNumber(line.get_taxed_lst_unit_price?.(), NaN);
        return Number.isFinite(corePublicPrice)
            ? corePublicPrice * lineUnitMultiplier(line)
            : finiteNumber(line.get_unit_display_price?.());
    }

    const priceExtra = finiteNumber(line.get_price_extra?.());
    const publicPiecePrice = finiteNumber(
        product.get_price(publicPricelist, linePricingQuantity(line), priceExtra)
    );
    const publicUnitPrice = publicPiecePrice * lineUnitMultiplier(line);
    const fixedPublicUnitPrice = line.compute_fixed_price
        ? line.compute_fixed_price(publicUnitPrice)
        : publicUnitPrice;

    if (!line.compute_all || !line._getProductTaxesAfterFiscalPosition) {
        return fixedPublicUnitPrice;
    }

    const totals = line.compute_all(
        line._getProductTaxesAfterFiscalPosition(),
        fixedPublicUnitPrice,
        1,
        line.pos.currency.rounding
    );
    return line.pos.config.iface_tax_included === "total"
        ? totals.total_included
        : totals.total_excluded;
}
