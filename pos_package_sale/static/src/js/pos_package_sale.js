/** @odoo-module */

import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { Order, Orderline as PosOrderline } from "@point_of_sale/app/store/models";
import { Orderline } from "@point_of_sale/app/generic_components/orderline/orderline";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { formatFloat } from "@web/core/utils/numbers";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { onMounted, useRef, useState } from "@odoo/owl";

function m2oId(value) {
    return Array.isArray(value) ? value[0] : value || false;
}

function packagePieces(product) {
    return Number(product?.x_package_quantity || 0);
}

function packageLocationId(product) {
    return m2oId(product?.pos_package_location_id);
}

function packagePrice(product) {
    return Number(product?.x_package_price || 0);
}

function canUsePackageSale(product) {
    return Boolean(product?.x_allow_package_sale && packagePieces(product) > 1);
}

function canUsePackagePrice(product) {
    return Boolean(product?.x_use_package_price && packagePrice(product) > 0);
}

function packageUnitPrice(product, pieces) {
    return packagePrice(product);
}

function packageLineUnitPrice(product, pieces, packageQty, options = {}) {
    if (canUsePackagePrice(product)) {
        return packageUnitPrice(product, pieces);
    }
    if (Number.isFinite(Number(options.price))) {
        return Number(options.price) * Number(pieces || 1);
    }
    if (options.sourceLine?.sale_order_line_id || options.sourceLine?.sale_order_origin_id) {
        return options.sourceLine.get_unit_price() * Number(pieces || 1);
    }
    if (options.sourceLine?.price_type === "manual") {
        return options.sourceLine.get_unit_price() * Number(pieces || 1);
    }
    const totalPieces = Math.abs(Number(packageQty || 1)) * Number(pieces || 1);
    const priceExtra = options.sourceLine?.get_price_extra ? options.sourceLine.get_price_extra() : 0;
    const order = options.order || options.sourceLine?.order;
    if (product?.get_price && order) {
        return product.get_price(order.pricelist, totalPieces, priceExtra) * Number(pieces || 1);
    }
    return false;
}

function recomputePackageLineUnitPrice(line, order = line?.order) {
    if (!line?.is_package_line || line.price_type !== "original") {
        return false;
    }
    const pieces = Number(line.pieces_per_package || packagePieces(line.product));
    const packageQty = Number(line.package_qty || line.get_quantity() || 0);
    const unitPrice = packageLineUnitPrice(line.product, pieces, packageQty, {
        order,
        sourceLine: line,
    });
    if (unitPrice === false) {
        return false;
    }
    line.set_unit_price(unitPrice);
    order?.fix_tax_included_price(line);
    return true;
}

function formatPackageLabel(packageQty, pieces) {
    const absQty = Math.abs(Number(packageQty || 0));
    const unit = absQty === 1 ? _t("paquete") : _t("paquetes");
    return `${packageQty} ${unit} x${pieces} ${_t("piezas")}`;
}

function saleLineId(line) {
    const value = line?.sale_order_line_id;
    if (!value) {
        return false;
    }
    return typeof value === "object" ? value.id : value;
}

export class PackageSalePopup extends AbstractAwaitablePopup {
    static template = "pos_package_sale.PackageSalePopup";
    static defaultProps = {
        title: _t("Venta por paquete"),
        confirmText: _t("Confirmar"),
        cancelText: _t("Cancelar"),
        productName: "",
        packageQuantity: 0,
        defaultPackages: 1,
    };

    setup() {
        super.setup();
        this.state = useState({
            packages: String(this.props.defaultPackages > 0 ? this.props.defaultPackages : 1),
        });
        this.inputRef = useRef("packageCountInput");
        onMounted(() => this.inputRef.el?.focus());
    }

    getPayload() {
        const packages = Number.parseFloat(this.state.packages);
        return Number.isFinite(packages) && packages > 0 ? packages : 1;
    }
}

export class PackageConversionPopup extends AbstractAwaitablePopup {
    static template = "pos_package_sale.PackageConversionPopup";
    static defaultProps = {
        title: _t("Conversion por paquete detectada"),
        confirmText: _t("Aplicar conversion"),
        cancelText: _t("Mantener en piezas"),
        productName: "",
        capturedQty: 0,
        pieces: 0,
        packages: 0,
        remainder: 0,
        mandatory: false,
    };
}

patch(PosOrderline.prototype, {
    setup() {
        super.setup(...arguments);
        if (!this.is_package_line) {
            this.is_package_line = false;
            this.package_qty = 0;
            this.pieces_per_package = 0;
            this.stock_qty = this.get_quantity ? this.get_quantity() : 0;
            this.package_source_location_id = false;
            this.package_display_name = "";
        }
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.is_package_line = Boolean(json.is_package_line);
        this.package_qty = Number(json.package_qty || 0);
        this.pieces_per_package = Number(json.pieces_per_package || 0);
        this.stock_qty = Number(json.stock_qty || json.qty || 0);
        this.package_source_location_id = json.package_source_location_id || false;
        this.package_display_name = json.package_display_name || "";
    },

    setPackageSaleData(packageQty, pieces, locationId, keepPrice = true) {
        const normalizedPackageQty = Number(packageQty || 0);
        const normalizedPieces = Number(pieces || this.pieces_per_package || packagePieces(this.product));
        const stockQty = normalizedPackageQty * normalizedPieces;
        this.is_package_line = true;
        this.package_qty = normalizedPackageQty;
        this.pieces_per_package = normalizedPieces;
        this.stock_qty = stockQty;
        this.package_source_location_id = locationId || this.package_source_location_id || false;
        this.package_display_name = formatPackageLabel(normalizedPackageQty, normalizedPieces);
        this._settingPackageStockQuantity = true;
        let result;
        try {
            result = super.set_quantity(normalizedPackageQty, keepPrice);
        } finally {
            this._settingPackageStockQuantity = false;
        }
        if (canUsePackagePrice(this.product)) {
            this.price_type = "manual";
            this.set_discount(0);
            this.set_unit_price(packageUnitPrice(this.product, normalizedPieces));
        } else if (!keepPrice) {
            recomputePackageLineUnitPrice(this);
        }
        return result;
    },

    set_quantity(quantity, keep_price) {
        if (this.is_package_line && !this._settingPackageStockQuantity) {
            if (quantity === "remove") {
                return super.set_quantity(...arguments);
            }
            return this.setPackageSaleData(
                quantity,
                this.pieces_per_package || packagePieces(this.product),
                this.package_source_location_id || packageLocationId(this.product),
                keep_price
            );
        }
        const result = super.set_quantity(...arguments);
        if (!this.is_package_line) {
            this.stock_qty = this.get_quantity();
        }
        return result;
    },

    can_be_merged_with(orderline) {
        if (Boolean(this.is_package_line) !== Boolean(orderline.is_package_line)) {
            return false;
        }
        if (this.is_package_line || orderline.is_package_line) {
            return false;
        }
        return super.can_be_merged_with(...arguments);
    },

    export_as_JSON() {
        const result = super.export_as_JSON(...arguments);
        return {
            ...result,
            is_package_line: Boolean(this.is_package_line),
            package_qty: Number(this.package_qty || 0),
            pieces_per_package: Number(this.pieces_per_package || 0),
            stock_qty: Number(this.is_package_line ? this.stock_qty || this.get_quantity() : this.get_quantity()),
            package_source_location_id: this.package_source_location_id || false,
            package_display_name: this.package_display_name || "",
        };
    },

    getDisplayData() {
        const result = super.getDisplayData(...arguments);
        const pieces = packagePieces(this.product);
        const allowPackageSale = Boolean(
            canUsePackageSale(this.product) && !this.order.locked && !this.order.finalized
        );
        if (this.is_package_line) {
            const packageQty = Number(this.package_qty || 0);
            const linePieces = Number(this.pieces_per_package || pieces);
            const totalPieces = packageQty * linePieces;
            const oldUnitPrice = this.get_old_unit_display_price();
            result.qty = formatFloat(totalPieces, {
                digits: [69, this.pos.dp["Product Unit of Measure"]],
                trailingZeros: false,
            });
            result.unit = Math.abs(totalPieces) === 1 ? _t("pieza") : _t("piezas");
            result.unitPrice = this.env.utils.formatCurrency(this.get_unit_display_price() / linePieces);
            result.oldUnitPrice = oldUnitPrice
                ? this.env.utils.formatCurrency(oldUnitPrice / linePieces)
                : false;
            result.price_without_discount = this.env.utils.formatCurrency(
                this.getUnitDisplayPriceBeforeDiscount() / linePieces
            );
        }

        return {
            ...result,
            allowPackageSale,
            packageQuantity: pieces,
            isPackageLine: Boolean(this.is_package_line),
            packageQty: Number(this.package_qty || 0),
            stockQty: Number(this.stock_qty || this.get_quantity()),
            packageSourceLocationId: this.package_source_location_id || false,
            packageButtonLabel: this.is_package_line ? _t("Editar paquete") : _t("Paquete"),
            orderlineCid: this.cid,
        };
    },
});

patch(Order.prototype, {
    _getPackageBaseOptions(sourceLine) {
        const options = {
            merge: false,
            discount: sourceLine.get_discount(),
            tax_ids: sourceLine.tax_ids,
            extras: {
                price_type: sourceLine.price_type || "original",
            },
        };
        if (sourceLine.price_type === "manual") {
            options.price = sourceLine.get_unit_price();
        }
        if (sourceLine.sale_order_origin_id || sourceLine.sale_order_line_id) {
            options.price = sourceLine.get_unit_price();
            options.extras.price_type = "manual";
        }
        if (sourceLine.sale_order_origin_id) {
            options.sale_order_origin_id = sourceLine.sale_order_origin_id;
        }
        if (sourceLine.sale_order_line_id) {
            options.sale_order_line_id = sourceLine.sale_order_line_id;
        }
        if (sourceLine.down_payment_details) {
            options.down_payment_details = sourceLine.down_payment_details;
        }
        if (sourceLine.get_customer_note?.()) {
            options.customer_note = sourceLine.get_customer_note();
        }
        return options;
    },

    async add_product(product, options = {}) {
        const resultLine = await super.add_product(...arguments);
        if (!resultLine || options.skip_package_conversion) {
            return resultLine;
        }

        // Product clicks and barcode scans can merge into an existing line without going
        // through the numpad hook, so conversion is checked here as well.
        const selectedLine = this.get_selected_orderline();
        const line = this.orderlines.includes(resultLine) ? resultLine : selectedLine;
        if (
            line &&
            this.orderlines.includes(line) &&
            !line.__packageConversionPrompting &&
            this._getPackageConversion(line)
        ) {
            line.__packageConversionPrompting = true;
            try {
                await this.handlePackageConversionForLine(line);
            } finally {
                line.__packageConversionPrompting = false;
            }
        }
        return resultLine;
    },

    async addPackageSaleLine(product, packageQty, options = {}) {
        const pieces = packagePieces(product);
        const locationId = packageLocationId(product);
        const hasFixedPackagePrice = canUsePackagePrice(product);
        if (!canUsePackageSale(product) || !locationId) {
            await this.env.services.popup.add(ErrorPopup, {
                title: _t("Paquete no configurado"),
                body: _t("El producto no tiene piezas por paquete o ubicacion de paquete configurada."),
            });
            return false;
        }
        const packagePrice = packageLineUnitPrice(product, pieces, packageQty, {
            ...options,
            order: this,
        });
        const line = await this.add_product(product, {
            ...options,
            quantity: packageQty,
            ...(packagePrice !== false ? { price: packagePrice } : {}),
            ...(hasFixedPackagePrice ? { discount: 0, extras: { price_type: "manual" } } : {}),
            merge: false,
            skip_package_conversion: true,
        });
        line.setPackageSaleData(packageQty, pieces, locationId, true);
        if (hasFixedPackagePrice) {
            line.price_type = "manual";
            line.set_discount(0);
            line.set_unit_price(packagePrice);
        }
        if (options.sourceLine?.get_customer_note()) {
            line.set_customer_note(options.sourceLine.get_customer_note());
        }
        line.set_full_product_name();
        this.select_orderline(line);
        return line;
    },

    set_pricelist(pricelist) {
        const result = super.set_pricelist(...arguments);
        for (const line of this.get_orderlines()) {
            recomputePackageLineUnitPrice(line, this);
        }
        return result;
    },

    _getPackageConversion(line) {
        if (!line || line.is_package_line || !canUsePackageSale(line.get_product())) {
            return false;
        }
        const pieces = packagePieces(line.get_product());
        const qty = Number(line.get_quantity() || 0);
        if (qty < pieces) {
            return false;
        }
        const packages = Math.floor(qty / pieces);
        const remainder = qty - packages * pieces;
        if (packages <= 0) {
            return false;
        }
        return { qty, pieces, packages, remainder };
    },

    async _askPackageConversion(line, conversion) {
        const mode = line.get_product().pos_package_conversion_mode || "suggest";
        const { confirmed } = await this.env.services.popup.add(PackageConversionPopup, {
            productName: line.get_full_product_name(),
            capturedQty: conversion.qty,
            pieces: conversion.pieces,
            packages: conversion.packages,
            remainder: conversion.remainder,
            mandatory: mode === "mandatory",
            cancelText: mode === "mandatory" ? _t("Cancelar") : _t("Mantener en piezas"),
        });
        return confirmed;
    },

    async applyPackageConversion(line, conversion) {
        if (!line || !this.orderlines.includes(line)) {
            return true;
        }
        if (line.__packageConversionApplied) {
            return true;
        }
        line.__packageConversionApplied = true;
        const product = line.get_product();
        const baseOptions = this._getPackageBaseOptions(line);
        const customerNote = line.get_customer_note();
        const sourceSaleLineId = saleLineId(line);
        let packageLine = false;
        if (sourceSaleLineId) {
            packageLine = this.orderlines.find((candidate) => (
                candidate !== line &&
                candidate.is_package_line &&
                candidate.get_product()?.id === product.id &&
                saleLineId(candidate) === sourceSaleLineId &&
                Number(candidate.package_qty || 0) === Number(conversion.packages || 0)
            ));
        }
        if (!packageLine) {
            packageLine = await this.addPackageSaleLine(product, conversion.packages, {
                ...baseOptions,
                sourceLine: line,
            });
        }
        if (!packageLine) {
            line.__packageConversionApplied = false;
            return false;
        }
        if (this.orderlines.includes(line)) {
            this.removeOrderline(line);
        }
        if (conversion.remainder > 0) {
            let remainderLine = false;
            if (sourceSaleLineId) {
                remainderLine = this.orderlines.find((candidate) => (
                    !candidate.is_package_line &&
                    candidate.get_product()?.id === product.id &&
                    saleLineId(candidate) === sourceSaleLineId &&
                    Number(candidate.get_quantity() || 0) === Number(conversion.remainder || 0)
                ));
            }
            if (!remainderLine) {
                remainderLine = await this.add_product(product, {
                    ...baseOptions,
                    quantity: conversion.remainder,
                    merge: false,
                    skip_package_conversion: true,
                });
            }
            if (customerNote) {
                remainderLine.set_customer_note(customerNote);
            }
            this.select_orderline(remainderLine);
        }
        return true;
    },

    async handlePackageConversionForLine(line, { force = false } = {}) {
        const conversion = this._getPackageConversion(line);
        if (!conversion) {
            return true;
        }
        const mode = line.get_product().pos_package_conversion_mode || "suggest";
        if (mode === "manual") {
            return true;
        }
        if (
            !force &&
            mode === "suggest" &&
            line.package_conversion_declined_qty === conversion.qty
        ) {
            return true;
        }
        const confirmed = await this._askPackageConversion(line, conversion);
        if (confirmed) {
            return await this.applyPackageConversion(line, conversion);
        }
        if (mode === "mandatory") {
            await this.env.services.popup.add(ErrorPopup, {
                title: _t("Conversion obligatoria"),
                body: _t("Debes aplicar la conversion por paquete antes de continuar."),
            });
            return false;
        }
        line.package_conversion_declined_qty = conversion.qty;
        return true;
    },

    async validatePackageConversionsBeforePayment() {
        let guard = 0;
        while (guard < this.orderlines.length + 5) {
            guard += 1;
            const line = this.orderlines.find((candidate) => {
                const conversion = this._getPackageConversion(candidate);
                if (!conversion) {
                    return false;
                }
                const mode = candidate.get_product().pos_package_conversion_mode || "suggest";
                return (
                    mode !== "manual" &&
                    !(mode === "suggest" && candidate.package_conversion_declined_qty === conversion.qty)
                );
            });
            if (!line) {
                return true;
            }
            const proceed = await this.handlePackageConversionForLine(line, { force: true });
            if (!proceed) {
                return false;
            }
        }
        return true;
    },

    async warnPackageStockBeforePayment() {
        const payload = this.orderlines.map((line) => ({
            product_id: line.get_product().id,
            product_name: line.get_full_product_name(),
            qty: line.get_quantity(),
            is_package_line: Boolean(line.is_package_line),
            package_qty: Number(line.package_qty || 0),
            pieces_per_package: Number(line.pieces_per_package || 0),
            stock_qty: Number(line.is_package_line ? line.stock_qty || line.get_quantity() : line.get_quantity()),
            package_source_location_id: line.package_source_location_id || false,
        }));
        let result;
        try {
            result = await this.env.services.orm.call(
                "pos.session",
                "check_pos_package_stock",
                [[this.pos.pos_session.id], payload]
            );
        } catch {
            await this.env.services.popup.add(ErrorPopup, {
                title: _t("Aviso de stock"),
                body: _t(
                    "No fue posible comprobar el stock en este momento. Puede continuar con la venta."
                ),
            });
            return;
        }
        if (!result?.ok) {
            const stockMessage =
                result?.message || _t("No hay suficiente stock para completar la venta.");
            await this.env.services.popup.add(ErrorPopup, {
                title: _t("Aviso de stock"),
                body: `${stockMessage}\n\n${_t("Puede continuar con la venta.")}`,
            });
        }
    },

    async pay() {
        if (!(await this.validatePackageConversionsBeforePayment())) {
            return;
        }
        await this.warnPackageStockBeforePayment();
        return await super.pay(...arguments);
    },
});

patch(ProductScreen.prototype, {
    async updateSelectedOrderline() {
        const order = this.pos.get_order();
        const selectedLine = order?.get_selected_orderline();
        const mode = this.pos.numpadMode;
        await super.updateSelectedOrderline(...arguments);
        if (mode !== "quantity" || !selectedLine || !order?.orderlines?.includes(selectedLine)) {
            return;
        }
        if (
            order._getPackageConversion(selectedLine) &&
            !selectedLine.__packageConversionPrompting
        ) {
            selectedLine.__packageConversionPrompting = true;
            try {
                await order.handlePackageConversionForLine(selectedLine);
            } finally {
                selectedLine.__packageConversionPrompting = false;
            }
            this.numberBuffer.reset();
        }
    },
});

patch(TicketScreen.prototype, {
    _getToRefundDetail(orderline) {
        const detail = super._getToRefundDetail(...arguments);
        detail.orderline.is_package_line = Boolean(orderline.is_package_line);
        detail.orderline.package_qty = Number(orderline.package_qty || 0);
        detail.orderline.pieces_per_package = Number(orderline.pieces_per_package || 0);
        detail.orderline.stock_qty = Number(orderline.stock_qty || orderline.qty || 0);
        detail.orderline.package_source_location_id = orderline.package_source_location_id || false;
        detail.orderline.package_display_name = orderline.package_display_name || "";
        return detail;
    },

    _prepareRefundOrderlineOptions(toRefundDetail) {
        const options = super._prepareRefundOrderlineOptions(...arguments);
        const orderline = toRefundDetail.orderline;
        if (orderline.is_package_line) {
            const pieces = Number(orderline.pieces_per_package || 0);
            const packageQty = Number(toRefundDetail.qty || 0);
            options.extras = {
                ...(options.extras || {}),
                is_package_line: true,
                package_qty: -packageQty,
                pieces_per_package: pieces,
                stock_qty: -Math.abs(packageQty * pieces),
                package_source_location_id: orderline.package_source_location_id || false,
                package_display_name: formatPackageLabel(-packageQty, pieces),
            };
        }
        return options;
    },
});

patch(Orderline.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
        this.popup = useService("popup");
    },

    async onClickPackageSale() {
        const orderline = this.pos.get_order()?.orderlines?.getByCID(this.props.line.orderlineCid);
        if (!orderline) {
            return;
        }

        const packageQuantity = Number(this.props.line.packageQuantity || 0);
        if (!this.props.line.allowPackageSale || packageQuantity <= 1) {
            return;
        }

        const { confirmed, payload } = await this.popup.add(PackageSalePopup, {
            productName: orderline.get_full_product_name(),
            packageQuantity,
            defaultPackages: Math.abs(orderline.package_qty || 1),
        });

        if (!confirmed) {
            return;
        }

        if (orderline.is_package_line) {
            orderline.setPackageSaleData(
                payload,
                packageQuantity,
                orderline.package_source_location_id || packageLocationId(orderline.get_product()),
                true
            );
            orderline.order.select_orderline(orderline);
            return;
        }

        const order = orderline.order;
        const product = orderline.get_product();
        const baseOptions = order._getPackageBaseOptions(orderline);
        const packageLine = await order.addPackageSaleLine(product, payload, {
            ...baseOptions,
            sourceLine: orderline,
        });
        if (packageLine) {
            order.removeOrderline(orderline);
        }
    },
});
