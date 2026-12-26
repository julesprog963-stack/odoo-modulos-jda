/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { onMounted, onWillUnmount, useState } from "@odoo/owl";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { Navbar } from "@point_of_sale/app/navbar/navbar";

function productWriteDate(product) {
    return product?.write_date || "1970-01-01 00:00:00";
}

function pricelistFingerprint(pricelists) {
    return JSON.stringify(
        (pricelists || []).map((pricelist) => [
            pricelist.id,
            pricelist.name,
            pricelist.display_name,
            pricelist.discount_policy,
            pricelist.minimum_rule_active,
            pricelist.minimum_rule_amount,
            (pricelist.items || []).map((item) => [
                item.id,
                item.product_tmpl_id,
                item.product_id,
                item.pricelist_id,
                item.categ_id,
                item.brand_id,
                item.min_quantity,
                item.date_start,
                item.date_end,
                item.compute_price,
                item.fixed_price,
                item.percent_price,
                item.base,
                item.base_pricelist_id,
                item.price_discount,
                item.price_round,
                item.price_surcharge,
                item.price_min_margin,
                item.price_max_margin,
            ]),
        ])
    );
}

patch(PosStore.prototype, {
    async after_load_server_data() {
        const result = await super.after_load_server_data(...arguments);

        // A POS session can stay open for days, while pricelist rules may be
        // created or changed in the backend. Refresh the custom snapshot as
        // soon as the POS has finished loading its initial data so category,
        // product and global rules are all current without requiring the
        // cashier to press the Synchronize button.
        try {
            await this.syncBackendProducts();
        } catch (error) {
            // Do not prevent the POS from opening if the optional refresh is
            // temporarily unavailable. The cashier can still retry manually.
            console.warn("Automatic POS product/pricelist synchronization failed", error);
        }

        return result;
    },

    getProductDeltaSyncKey() {
        const configId = this.config?.id || "unknown";
        return `pos_product_delta_sync.last_sync.${configId}`;
    },

    getProductDeltaLastSync() {
        const savedDate = window.localStorage.getItem(this.getProductDeltaSyncKey());
        if (savedDate) {
            return savedDate;
        }
        const productDates = Object.values(this.db.product_by_id || {}).map(productWriteDate);
        return productDates.sort().at(-1) || "1970-01-01 00:00:00";
    },

    setProductDeltaLastSync(serverTime) {
        if (serverTime) {
            window.localStorage.setItem(this.getProductDeltaSyncKey(), serverTime);
        }
    },

    applyPricelistSnapshot(pricelistSnapshot) {
        const previousFingerprint = pricelistFingerprint(this.pricelists);
        const currentById = new Map(this.pricelists.map((pricelist) => [pricelist.id, pricelist]));
        const nextPricelists = pricelistSnapshot.map((data) => {
            const pricelist = currentById.get(data.id) || {};
            Object.assign(pricelist, data, { items: data.items || [] });
            return pricelist;
        });
        const changed = previousFingerprint !== pricelistFingerprint(nextPricelists);

        this.pricelists = nextPricelists;
        const defaultPricelistId = this.default_pricelist?.id;
        this.default_pricelist =
            nextPricelists.find((pricelist) => pricelist.id === defaultPricelistId) ||
            this.default_pricelist;

        const products = Object.values(this.db.product_by_id || {});
        const productsById = new Map(products.map((product) => [product.id, product]));
        const productsByTemplateId = new Map();
        for (const product of products) {
            product.applicablePricelistItems = {};
            const templateProducts = productsByTemplateId.get(product.product_tmpl_id) || [];
            templateProducts.push(product);
            productsByTemplateId.set(product.product_tmpl_id, templateProducts);
        }

        for (const pricelist of nextPricelists) {
            for (const item of pricelist.items) {
                let matchingProducts = products;
                if (item.product_id) {
                    matchingProducts = [productsById.get(item.product_id[0])].filter(Boolean);
                } else if (item.product_tmpl_id) {
                    matchingProducts = productsByTemplateId.get(item.product_tmpl_id[0]) || [];
                }
                for (const product of matchingProducts) {
                    this._assignApplicableItems(pricelist, product, item);
                }
            }
        }

        if (changed) {
            for (const order of this.get_order_list()) {
                if (order.finalized || order.locked || !order.pricelist) {
                    continue;
                }
                const currentPricelist = nextPricelists.find(
                    (pricelist) => pricelist.id === order.pricelist.id
                );
                if (order.refreshMinimumPrices) {
                    order.refreshMinimumPrices();
                } else if (currentPricelist) {
                    order.set_pricelist(currentPricelist);
                }
            }
        }

        return {
            changed,
            ruleCount: nextPricelists.reduce(
                (count, pricelist) => count + pricelist.items.length,
                0
            ),
        };
    },

    async syncBackendProducts() {
        const knownProductIds = Object.keys(this.db.product_by_id || {}).map((id) => Number(id));
        const delta = await this.orm.call("pos.session", "get_pos_product_delta", [
            odoo.pos_session_id,
            this.getProductDeltaLastSync(),
            knownProductIds,
        ]);
        const products = delta.products || [];
        const changedProductIds = products.map((product) => product.id);
        const removedProductIds = delta.removed_product_ids || [];
        const idsToReplace = [...new Set([...changedProductIds, ...removedProductIds])];

        if (idsToReplace.length) {
            this.db.remove_products(idsToReplace);
        }
        if (products.length) {
            const missingComboProductIds = await this._loadMissingPosCombos(products);
            if (missingComboProductIds?.length) {
                products.push(...(await this._loadProductByIds(missingComboProductIds)));
                this.db.remove_products(missingComboProductIds);
            }
            await this._loadMissingPricelistItems(products);
            this._loadProductProduct(products);
        }
        const pricelistResult = delta.pricelists
            ? this.applyPricelistSnapshot(delta.pricelists)
            : {
                  changed: false,
                  ruleCount: this.pricelists.reduce(
                      (count, pricelist) => count + (pricelist.items || []).length,
                      0
                  ),
              };
        this.setProductDeltaLastSync(delta.server_time);

        return {
            addedOrUpdated: products.length,
            removed: removedProductIds.length,
            pricelistChanged: pricelistResult.changed,
            pricelistRules: pricelistResult.ruleCount,
        };
    },
});

patch(Navbar.prototype, {
    setup() {
        super.setup(...arguments);
        this.productDeltaSyncState = useState({ loading: false });
        onMounted(() => this.mountProductDeltaSyncButton());
        onWillUnmount(() => this.unmountProductDeltaSyncButton());
    },

    mountProductDeltaSyncButton() {
        this.unmountProductDeltaSyncButton();
        const statusButtons = document.querySelector(".pos-topheader .status-buttons");
        if (!statusButtons) {
            return;
        }
        statusButtons
            .querySelectorAll(".o_pos_product_delta_sync_button")
            .forEach((button) => button.remove());

        const button = document.createElement("button");
        button.type = "button";
        button.className =
            "navbar-button btn d-flex align-items-center justify-content-center o_pos_product_delta_sync_button";
        button.title = "Sincronizar productos";
        button.style.minWidth = "174px";
        button.style.height = "100%";

        const image = document.createElement("img");
        image.className = "o_pos_product_delta_sync_img";
        image.src = "/pos_product_delta_sync/static/src/img/sincronizar_2_0.png?v=20260530b";
        image.alt = "Sincronizar";
        image.style.width = "162px";
        image.style.maxHeight = "42px";
        image.style.objectFit = "contain";
        button.appendChild(image);

        this.productDeltaSyncButton = button;
        this.productDeltaSyncButtonClick = () => this.onProductDeltaSyncClick();
        button.addEventListener("click", this.productDeltaSyncButtonClick);
        statusButtons.appendChild(button);
        this.updateProductDeltaSyncButton();
    },

    unmountProductDeltaSyncButton() {
        if (this.productDeltaSyncButton && this.productDeltaSyncButtonClick) {
            this.productDeltaSyncButton.removeEventListener(
                "click",
                this.productDeltaSyncButtonClick
            );
        }
        this.productDeltaSyncButton?.remove();
        this.productDeltaSyncButton = null;
        this.productDeltaSyncButtonClick = null;
    },

    updateProductDeltaSyncButton() {
        if (this.productDeltaSyncButton) {
            this.productDeltaSyncButton.disabled = this.productDeltaSyncState.loading;
            this.productDeltaSyncButton.classList.toggle(
                "o_pos_product_delta_sync_loading",
                this.productDeltaSyncState.loading
            );
        }
    },

    async onProductDeltaSyncClick() {
        if (this.productDeltaSyncState.loading) {
            return;
        }
        this.productDeltaSyncState.loading = true;
        this.updateProductDeltaSyncButton();
        try {
            const result = await this.pos.syncBackendProducts();
            if (result.addedOrUpdated || result.removed || result.pricelistChanged) {
                this.notification.add(
                    _t(
                        "Sincronización completa: %s productos actualizados, %s removidos, %s reglas de precio",
                        result.addedOrUpdated,
                        result.removed,
                        result.pricelistRules
                    ),
                    5000
                );
            } else {
                this.notification.add(_t("No hay cambios de productos"), 3000);
            }
        } catch (error) {
            console.error("Product delta sync failed", error);
            this.notification.add(_t("No se pudieron sincronizar los productos"), 5000);
        } finally {
            this.productDeltaSyncState.loading = false;
            this.updateProductDeltaSyncButton();
        }
    },
});
