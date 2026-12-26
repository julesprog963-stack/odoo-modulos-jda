/** @odoo-module */

import { useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";

export class AssociatedProductPopup extends AbstractAwaitablePopup {
    static template = "pos_associated_product.AssociatedProductPopup";
    static defaultProps = {
        title: _t("Configurar producto asociado"),
        confirmText: _t("Confirmar"),
        cancelText: _t("Cancelar"),
        productName: "",
        defaultQuantity: 1,
        defaultIncludeProduct: true,
    };

    setup() {
        super.setup();
        this.state = useState({
            quantity: this.props.defaultQuantity > 0 ? this.props.defaultQuantity : 1,
            includeProduct: this.props.defaultIncludeProduct,
        });
    }

    getPayload() {
        const quantity = Number.parseInt(this.state.quantity, 10);
        return {
            quantity: Number.isInteger(quantity) && quantity > 0 ? quantity : 1,
            includeProduct: !!this.state.includeProduct,
        };
    }
}

patch(PosStore.prototype, {
    async addProductToCurrentOrder(product, options = {}) {
        if (Number.isInteger(product)) {
            product = this.db.get_product_by_id(product);
        }

        if (!product?.x_has_associated_product || !product?.x_associated_product_id) {
            return super.addProductToCurrentOrder(product, options);
        }

        const associatedProductId = Array.isArray(product.x_associated_product_id)
            ? product.x_associated_product_id[0]
            : product.x_associated_product_id;
        const associatedProduct = this.db.get_product_by_id(associatedProductId);

        if (!associatedProduct) {
            return super.addProductToCurrentOrder(product, options);
        }

        const { confirmed, payload } = await this.popup.add(AssociatedProductPopup, {
            productName: associatedProduct.display_name,
            defaultQuantity: options.quantity && options.quantity > 0 ? options.quantity : 1,
            defaultIncludeProduct: true,
        });

        if (!confirmed) {
            return;
        }

        const quantity = payload?.quantity || 1;
        await super.addProductToCurrentOrder(product, {
            ...options,
            quantity,
        });

        if (payload?.includeProduct) {
            await super.addProductToCurrentOrder(associatedProduct, { quantity });
        }
    },
});
