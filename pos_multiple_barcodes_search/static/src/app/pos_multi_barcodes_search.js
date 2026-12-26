/** @odoo-module */

import { PosDB } from "@point_of_sale/app/store/db";
import { patch } from "@web/core/utils/patch";

patch(PosDB.prototype, {
    _product_search_string(product) {
        const base = super._product_search_string(...arguments);
        const extraBarcodes = product.pos_multi_barcodes || [];
        if (!extraBarcodes.length) {
            return base;
        }
        return base.replace("\n", `|${extraBarcodes.join("|")}\n`);
    },

    add_products(products) {
        super.add_products(...arguments);
        const productList = Array.isArray(products) ? products : [products];
        for (const product of productList) {
            if (!product?.active) {
                continue;
            }
            const extraBarcodes = product.pos_multi_barcodes || [];
            for (const extraBarcode of extraBarcodes) {
                this.product_by_barcode[extraBarcode] = product;
            }
        }
    },

    remove_products(products_id) {
        const ids = Array.isArray(products_id) ? products_id : [products_id];
        const removedProducts = ids.map((id) => this.product_by_id[id]).filter(Boolean);
        super.remove_products(...arguments);
        for (const product of removedProducts) {
            const extraBarcodes = product.pos_multi_barcodes || [];
            for (const extraBarcode of extraBarcodes) {
                delete this.product_by_barcode[extraBarcode];
            }
        }
    },
});
