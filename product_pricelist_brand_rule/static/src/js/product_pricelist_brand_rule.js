/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { Product } from "@point_of_sale/app/store/models";

function getMany2oneId(value) {
    if (Array.isArray(value)) {
        return value[0];
    }
    return value || false;
}

function expandBrandPricelistItems(items, products) {
    const expandedItems = [];
    const productsByBrand = {};

    for (const product of products) {
        const brandId = getMany2oneId(product.brand_id);
        if (!brandId) {
            continue;
        }
        if (!productsByBrand[brandId]) {
            productsByBrand[brandId] = [];
        }
        productsByBrand[brandId].push(product);
    }

    for (const item of items) {
        const brandId = getMany2oneId(item.brand_id);
        if (!brandId) {
            expandedItems.push(item);
            continue;
        }

        for (const product of productsByBrand[brandId] || []) {
            expandedItems.push({
                ...item,
                id: `brand-rule-${item.id}-tmpl-${product.product_tmpl_id[0]}`,
                product_tmpl_id: product.product_tmpl_id,
                product_id: false,
            });
        }
    }

    return expandedItems;
}

function assignPricelistToProducts(pos, pricelist, products) {
    const productMap = {};
    const productTemplateMap = {};

    for (const product of products) {
        product.applicablePricelistItems[pricelist.id] = [];
        productMap[product.id] = product;
        const tmplId = getMany2oneId(product.product_tmpl_id);
        if (!productTemplateMap[tmplId]) {
            productTemplateMap[tmplId] = [];
        }
        productTemplateMap[tmplId].push(product);
    }

    for (const pricelistItem of pricelist.items) {
        if (pricelistItem.product_id) {
            const product = productMap[getMany2oneId(pricelistItem.product_id)];
            if (product) {
                pos._assignApplicableItems(pricelist, product, pricelistItem);
            }
            continue;
        }

        if (pricelistItem.product_tmpl_id) {
            const productsByTemplate =
                productTemplateMap[getMany2oneId(pricelistItem.product_tmpl_id)] || [];
            for (const product of productsByTemplate) {
                pos._assignApplicableItems(pricelist, product, pricelistItem);
            }
            continue;
        }

        for (const product of products) {
            pos._assignApplicableItems(pricelist, product, pricelistItem);
        }
    }
}

patch(PosStore.prototype, {
    _assignApplicableItems(pricelist, correspondingProduct, pricelistItem) {
        const ruleBrandId = getMany2oneId(pricelistItem.brand_id);
        if (ruleBrandId && getMany2oneId(correspondingProduct.brand_id) !== ruleBrandId) {
            return;
        }

        return super._assignApplicableItems(...arguments);
    },

    async _loadMissingPricelistItems(products) {
        if (!products.length) {
            return;
        }

        const productTmplIds = products.map((product) => product.product_tmpl_id[0]);
        const productIds = products.map((product) => product.id);
        const pricelistIds = this.pricelists.map((pricelist) => pricelist.id);

        const pricelistItems = await this.orm.call(
            "pos.session",
            "get_pos_ui_product_pricelist_item_by_product",
            [odoo.pos_session_id, productTmplIds, productIds, pricelistIds]
        );

        for (const pricelist of this.pricelists) {
            const itemIds = new Set(pricelist.items.map((item) => item.id));
            const newItems = pricelistItems.filter(
                (item) => item.pricelist_id[0] === pricelist.id && !itemIds.has(item.id)
            );
            pricelist.items = [...newItems, ...pricelist.items];
        }
    },

    _addPosPricelists(pricelistsJson) {
        const loadedProducts = Object.values(this.db.product_by_id);
        for (const pricelist of pricelistsJson) {
            pricelist.items = expandBrandPricelistItems(pricelist.items || [], loadedProducts);
        }

        const message = super._addPosPricelists(...arguments);

        for (const pricelist of pricelistsJson) {
            assignPricelistToProducts(this, pricelist, loadedProducts);
        }

        return message;
    },
});

patch(Product.prototype, {
    isPricelistItemUsable(item, date) {
        const usable = super.isPricelistItemUsable(...arguments);
        const ruleBrandId = getMany2oneId(item.brand_id);
        if (!usable || !ruleBrandId) {
            return usable;
        }

        return getMany2oneId(this.brand_id) === ruleBrandId;
    },
});
