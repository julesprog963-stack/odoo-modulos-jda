/** @odoo-module **/

import { formatDateTime } from "@web/core/l10n/dates";
import { _t } from "@web/core/l10n/translation";
import { Component } from "@odoo/owl";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { formatMonetary } from "@web/views/fields/formatters";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { roundDecimals as roundDi } from "@web/core/utils/numbers";
import { fetchUrlAsDataUrl } from "@pos_community_iot/js/receipt_iot_common";
import { normalizePosBarcode } from "@pos_return_barcode/js/order";
import {
    quotationDiscountPercent,
    quotationPublicUnitDisplayPrice,
} from "@pos_quotation_receipt/js/quotation_pricing";

export class PosQuotationReceipt extends Component {
    static template = "pos_quotation_receipt.PosQuotationReceipt";
    static props = {
        data: Object,
        formatCurrency: Function,
    };
}

function getFormatCurrency(component) {
    const envFormatCurrency = component.env?.utils?.formatCurrency;
    if (envFormatCurrency) {
        return envFormatCurrency;
    }
    const currencyId = component.pos.currency.id;
    return (value, hasSymbol = true) =>
        formatMonetary(value, {
            currencyId,
            noSymbol: !hasSymbol,
        });
}

function lineQuantityLabel(line) {
    if (line.is_package_line) {
        return String(line.package_qty || line.get_quantity_str());
    }
    return line.get_quantity_str();
}

function lineUnitLabel(line) {
    if (line.is_package_line && line.pieces_per_package) {
        const packageQty = Math.abs(Number(line.package_qty || line.get_quantity() || 0));
        const packageWord = packageQty === 1 ? _t("paquete") : _t("paquetes");
        return `${packageWord} x${line.pieces_per_package} ${_t("piezas")}`;
    }
    return line.get_unit().name;
}

function partnerAddress(partner) {
    if (!partner) {
        return "";
    }
    return [
        partner.street,
        partner.street2,
        [partner.city, partner.state_id?.[1], partner.zip].filter(Boolean).join(", "),
        partner.country_id?.[1],
    ]
        .filter(Boolean)
        .join("\n");
}

function many2oneLabel(value) {
    if (Array.isArray(value)) {
        return value[1] || "";
    }
    if (value && typeof value === "object") {
        return value.name || value.display_name || "";
    }
    return "";
}

function companyAddress(company) {
    return [
        company.street,
        company.street2,
        [company.city, many2oneLabel(company.state_id), company.zip].filter(Boolean).join(", "),
        many2oneLabel(company.country_id) || company.country?.name,
    ]
        .filter(Boolean)
        .join("\n");
}

function companyFooterAddress(company) {
    return [
        company.name,
        company.street,
        company.street2,
        [company.city, many2oneLabel(company.state_id), company.zip].filter(Boolean).join(", "),
        many2oneLabel(company.country_id) || company.country?.name,
    ]
        .filter(Boolean)
        .join("\n");
}

function lineUnitPriceWithoutTax(line) {
    const qty = Math.abs(Number(line.get_quantity() || 0));
    return qty ? line.get_price_without_tax() / qty : line.get_unit_display_price();
}

function lineUnitPriceWithTax(line) {
    const qty = Math.abs(Number(line.get_quantity() || 0));
    return qty ? line.get_price_with_tax() / qty : line.get_unit_display_price();
}

function netUnitDisplayPrice(line) {
    return line.get_unit_display_price
        ? line.get_unit_display_price()
        : lineUnitPriceWithTax(line);
}

function buildQuotationData(component, order) {
    const receiptData = order.export_for_printing();
    const currencyDecimals = component.pos.currency.decimal_places;
    const partner = order.get_partner();
    const headerData = receiptData.headerData || {};
    const company = headerData.company || component.pos.company || {};
    const priceIncludesTax = component.pos.config.iface_tax_included === "total";
    const pricelist = order.pricelist || component.pos.getDefaultPricelist?.() || component.pos.default_pricelist;
    const publicPricelist = component.pos.default_pricelist || component.pos.getDefaultPricelist?.() || pricelist;

    const rawName = order.get_name();
    const barcode = normalizePosBarcode(rawName);
    const barcodeUrl = barcode
        ? `/report/barcode/?barcode_type=Code128&value=${encodeURIComponent(barcode)}&width=600&height=100`
        : "";

    const orderlines = order.get_orderlines().map((line) => {
        const subtotalWithoutTax = roundDi(line.get_price_without_tax(), currencyDecimals);
        const subtotalWithTax = roundDi(line.get_price_with_tax(), currencyDecimals);
        const netUnitPriceRaw = netUnitDisplayPrice(line);
        const publicUnitPriceRaw = quotationPublicUnitDisplayPrice(line, publicPricelist);
        const netUnitPrice = roundDi(netUnitPriceRaw, currencyDecimals);
        const publicUnitPrice = roundDi(publicUnitPriceRaw, currencyDecimals);
        const calculatedDiscount = publicUnitPrice > netUnitPrice
            ? quotationDiscountPercent(publicUnitPriceRaw, netUnitPriceRaw)
            : 0;
        const taxes = line._getProductTaxesAfterFiscalPosition
            ? line._getProductTaxesAfterFiscalPosition()
            : [];
        const taxNames = taxes
            .map((tax) => tax.invoice_label || tax.name)
            .filter(Boolean)
            .join(", ");

        return {
            id: line.cid,
            productName: line.get_full_product_name(),
            qty: lineQuantityLabel(line),
            unit: lineUnitLabel(line),
            unitPrice: netUnitPrice,
            publicUnitPrice,
            showPublicPrice: publicUnitPrice > netUnitPrice,
            unitPriceWithoutTax: roundDi(lineUnitPriceWithoutTax(line), currencyDecimals),
            unitPriceWithTax: roundDi(lineUnitPriceWithTax(line), currencyDecimals),
            subtotal: priceIncludesTax ? subtotalWithTax : subtotalWithoutTax,
            subtotalWithoutTax,
            subtotalWithTax,
            discount: calculatedDiscount ? `${roundDi(calculatedDiscount, 2)}%` : (line.get_discount_str ? line.get_discount_str() : "0"),
            discountValue: calculatedDiscount || Number(line.get_discount() || 0),
            taxNames: taxNames || (priceIncludesTax ? _t("IVA INCLUIDO") : ""),
            customerNote: line.get_customer_note ? line.get_customer_note() : "",
        };
    });
    const taxDetails = order.get_tax_details ? order.get_tax_details() : [];

    return {
        companyName: company.name || component.pos.company.name,
        companyAddress: companyAddress(company),
        companyFooterAddress: companyFooterAddress(company),
        companyPhone: company.phone || "",
        companyVat: company.vat || "",
        companyEmail: company.email || "",
        companyLogo: component.pos.company_logo_base64 || (company.id ? `/web/image?model=res.company&id=${company.id}&field=logo` : ""),
        date: formatDateTime(luxon.DateTime.now()),
        orderName: order.get_name(),
        barcode,
        barcodeUrl,
        pricelistName: pricelist?.display_name || pricelist?.name || "",
        priceIncludesTax,
        customerName: partner?.name || "",
        customerAddress: partnerAddress(partner),
        customerPhone: partner?.phone || partner?.mobile || "",
        customerVat: partner?.vat || "",
        cashierName: component.pos.get_cashier()?.name || "",
        orderlines,
        hasDiscount: orderlines.some((line) => line.discountValue > 0),
        taxDetails: taxDetails.map((taxLine) => ({
            id: taxLine.tax?.id || taxLine.name,
            name: taxLine.name || taxLine.tax?.name || "",
            amount: taxLine.amount || 0,
        })),
        subtotal: order.get_total_without_tax(),
        tax: order.get_total_tax(),
        total: order.get_total_with_tax(),
        note: _t("Precios sujetos a cambio sin previo aviso. Este documento no es comprobante fiscal y no reserva inventario."),
    };
}

export class QuotationReceiptButton extends Component {
    static template = "pos_quotation_receipt.QuotationReceiptButton";

    setup() {
        this.pos = usePos();
        this.popup = useService("popup");
        this.printer = useService("printer");
        this.notification = useService("pos_notification");
    }

    async click() {
        const order = this.pos.get_order();
        if (!order || !order.get_orderlines().length) {
            await this.popup.add(ErrorPopup, {
                title: _t("Cotizacion vacia"),
                body: _t("Agrega productos antes de imprimir una cotizacion."),
            });
            return;
        }

        try {
            if (order.ensureOpenPosIdentity && !await order.ensureOpenPosIdentity(this.popup)) {
                return;
            }
            if (order.validateMinimumPrices && !await order.validateMinimumPrices(this.popup)) {
                return;
            }
        } catch (error) {
            await this.popup.add(ErrorPopup, {
                title: _t("No se pudo verificar la cotización"),
                body: error?.data?.message || error.message,
            });
            return;
        }
        if (this.pos.get_order() !== order) {
            return;
        }
        const formatCurrency = getFormatCurrency(this);
        const quotationData = buildQuotationData(this, order);
        const iotPrinted = await this.printViaCommunityIot(quotationData);
        if (iotPrinted) {
            this.notification.add(_t("Cotizacion enviada a la impresora IoT."), 3000);
            return;
        }

        const printed = await this.printer.print(
            PosQuotationReceipt,
            {
                data: quotationData,
                formatCurrency,
            },
            { webPrintFallback: true }
        );

        if (!printed) {
            await this.popup.add(ErrorPopup, {
                title: _t("No se pudo imprimir"),
                body: _t("Revisa la impresora o usa la impresion web del navegador."),
            });
        }
    }

    async printViaCommunityIot(quotationData) {
        const config = this.pos.config;
        if (
            !config?.community_iot_quotation_enabled ||
            !config?.community_iot_quotation_device_id
        ) {
            return false;
        }
        try {
            const iotQuotationData = { ...quotationData };
            if (iotQuotationData.companyLogo?.startsWith("/")) {
                iotQuotationData.companyLogo = await fetchUrlAsDataUrl(
                    iotQuotationData.companyLogo
                );
            }
            if (iotQuotationData.barcodeUrl?.startsWith("/")) {
                iotQuotationData.barcodeUrl = await fetchUrlAsDataUrl(
                    iotQuotationData.barcodeUrl
                );
            }
            const result = await this.pos.orm.call(
                "pos.config",
                "action_pos_quotation_receipt_print_iot",
                [
                    [config.id],
                    {
                        order_ref: quotationData.orderName,
                        quotation_data: iotQuotationData,
                        copies: config.community_iot_quotation_copies || 1,
                    },
                ]
            );
            if (!result?.success) {
                this.notification.add(
                    result?.message || _t("No se pudo crear el job IoT de cotizacion."),
                    5000
                );
                return false;
            }
            return true;
        } catch (error) {
            console.warn("POS quotation IoT print failed, falling back to browser print.", error);
            this.notification.add(_t("No se pudo imprimir por IoT. Usando impresion web."), 5000);
            return false;
        }
    }
}

patch(Navbar, {
    components: { ...Navbar.components, QuotationReceiptButton },
});
