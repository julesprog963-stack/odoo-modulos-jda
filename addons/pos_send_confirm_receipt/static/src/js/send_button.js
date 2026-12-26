/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { SaveButton } from "@point_of_sale/app/screens/product_screen/control_buttons/save_button/save_button";
import { ConfirmPopup } from "@point_of_sale/app/utils/confirm_popup/confirm_popup";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { patch } from "@web/core/utils/patch";
import { Component, toRaw } from "@odoo/owl";
import { Order } from "@point_of_sale/app/store/models";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { uuidv4 } from "@point_of_sale/utils";
import { useAsyncLockedMethod } from "@point_of_sale/app/utils/hooks";
import { formatDateTime } from "@web/core/l10n/dates";

const retiredOrders = new WeakSet();

patch(PosStore.prototype, {
    _onReactiveOrderUpdated(order) {
        if (!retiredOrders.has(toRaw(order))) {
            return super._onReactiveOrderUpdated(...arguments);
        }
    },

    async load_orders() {
        if (this.config.trusted_config_ids?.length) {
            const cached = this.db.get_unpaid_orders();
            const ids = cached.map((order) => order.server_id).filter(Boolean);
            if (ids.length) {
                // Antes de reconstruir líneas, conservar la copia original si ya se cerró.
                let closed;
                try {
                    closed = await this.orm.silent.searchRead("pos.order", [
                        ["id", "in", ids],
                        ["state", "in", ["paid", "done", "invoiced", "cancel"]],
                    ], ["id", "pos_reference"]);
                } catch {
                    // Sin confirmación del servidor se conserva el trabajo local.
                    return super.load_orders(...arguments);
                }
                const references = new Map(closed.map((row) => [row.id, row.pos_reference]));
                const stale = cached.filter((order) =>
                    order.server_id && references.get(order.server_id) === order.name
                );
                if (stale.length) {
                    const held = this.db.load("closed_order_copies", {});
                    for (const order of stale) {
                        held[order.uid] = order;
                    }
                    this.db.save("closed_order_copies", held);
                    for (const order of stale) {
                        this.db.remove_unpaid_order(order);
                    }
                    this.env.services.notification.add(
                        _t("Se apartaron %s copias de pedidos cerrados para revisión local.", stale.length),
                        { type: "warning" }
                    );
                }
            }
        }
        return super.load_orders(...arguments);
    },
});

patch(Order.prototype, {
    async ensureOpenPosIdentity(popup) {
        const id = this.server_id || this.backendId;
        if (!id) {
            return true;
        }
        const [row] = await this.pos.orm.silent.searchRead(
            "pos.order", [["id", "=", id]], ["state", "pos_reference"], { limit: 1 }
        );
        if (row?.state === "draft" && row.pos_reference === this.get_name()) {
            return true;
        }
        if (!row || row.pos_reference !== this.get_name() || this.locked || this.finalized ||
            this.local_saved_order_id || this.get_paymentlines().length || this.getHasRefundLines()) {
            throw new Error(_t("Este pedido ya no está disponible. Verifica su estado en caja."));
        }
        const { confirmed } = await popup.add(ConfirmPopup, {
            title: _t("El folio anterior está cerrado"),
            body: _t("Verifica el cobro anterior. ¿Crear una venta nueva con estos productos?"),
            confirmText: _t("Crear venta nueva"),
            cancelText: _t("Cancelar"),
        });
        if (!confirmed || this.pos.get_order() !== this) {
            return false;
        }
        const oldUid = this.uid;
        this.pos.ordersToUpdateSet.delete(this);
        this.server_id = this.backendId = this.state = false;
        this.local_explicit_send = false;
        this.pos_session_id = this.session_id = this.pos.pos_session.id;
        this.sequence_number = this.pos.pos_session.sequence_number++;
        this.uid = this.generate_unique_id();
        this.name = _t("Order %s", this.uid);
        this.access_token = uuidv4();
        this.ticketCode = this._generateTicketCode();
        this.trackingNumber = String((this.pos_session_id % 10) * 100 + this.sequence_number % 100);
        this.firstDraft = true;
        this.date_order = luxon.DateTime.now();
        for (const line of this.get_orderlines()) {
            line.uuid = uuidv4();
        }
        this.save_to_db();
        this.pos.db.remove_unpaid_order({ uid: oldUid });
        return true;
    },
});

export class SendReceipt58mm extends Component {
    static template = "pos_send_confirm_receipt.SendReceipt58mm";
    static props = {
        data: Object,
    };
}

export class SendButton extends SaveButton {
    static template = "pos_send_confirm_receipt.SendButton";

    setup() {
        super.setup();
        this.popup = useService("popup");
        this.printer = useService("printer");
        this.onClick = useAsyncLockedMethod(this.onClick);
    }

    async _saveCurrentOrderForLater() {
        const orderToSend = this.pos.get_order();
        orderToSend.save_to_db();
        // Fuerza incluir la orden actual, incluso si vino del cache y no tuvo cambios hoy.
        this.pos.addOrderToUpdateSet();
        await this.pos.sendDraftToServer();
        const saved = await this._assertOrderWasSavedInServer(orderToSend);
        retiredOrders.add(toRaw(orderToSend));
        this.pos.ordersToUpdateSet.delete(orderToSend);

        // La orden enviada ya vive en servidor para caja central; no debe quedar como orden local removible.
        if (orderToSend?.server_id || orderToSend?.backendId) {
            this.pos.removeOrder(orderToSend, false);
        }

        const emptyOrder = this.pos
            .get_order_list()
            .find((posOrder) => posOrder !== orderToSend && !posOrder.server_id && !posOrder.backendId && posOrder.is_empty());
        if (emptyOrder) {
            this.pos.set_order(emptyOrder);
            return saved;
        }

        const newOrder = this.pos.createReactiveOrder();
        this.pos.orders.add(newOrder);
        this.pos.set_order(newOrder);
        return saved;
    }

    async _ensureOrderCanBeSavedAsDraft(order) {
        if (!await order.ensureOpenPosIdentity(this.popup) || this.pos.get_order() !== order) {
            throw new Error(_t("Envío cancelado."));
        }
    }

    async _assertOrderWasSavedInServer(order) {
        const serverId = order?.server_id || order?.backendId;
        if (!serverId) {
            throw new Error(_t("Odoo no confirmó el guardado de la orden. Intenta enviarla de nuevo."));
        }

        const savedDraft = await this.pos.orm.silent.searchRead(
            "pos.order",
            [
                ["id", "=", serverId],
                ["state", "=", "draft"],
                ["pos_reference", "=", order.get_name()],
            ],
            ["id", "pos_reference", "amount_total"],
            { limit: 1 }
        );
        if (!savedDraft.length) {
            throw new Error(
                _t("La orden no quedó abierta en caja central. Intenta enviarla de nuevo.")
            );
        }
        if (Math.abs(savedDraft[0].amount_total - order.get_total_with_tax()) >= this.pos.currency.rounding / 2) {
            throw new Error(_t("El total guardado en caja es distinto. Revisa la orden antes de imprimir."));
        }
        return savedDraft[0];
    }

    _getBarcodeTicketCode(orderName) {
        return (orderName || "").replace(/^(Order|Orden)\s+/i, "").trim();
    }

    async onClick() {
        const order = this.pos.get_order();
        const hasProducts = order?.get_orderlines().length;
        if (!hasProducts) {
            await this.popup.add(ErrorPopup, {
                title: _t("Pedido vacío"),
                body: _t("Agrega productos antes de enviar la orden"),
                confirmText: _t("OK"),
            });
            return;
        }

        const { confirmed } = await this.popup.add(ConfirmPopup, {
            title: _t("¿Seguro de enviar la orden?"),
            body: _t("Se enviará la orden actual."),
            confirmText: _t("Enviar"),
            cancelText: _t("Cancelar"),
        });

        if (!confirmed) {
            return;
        }

        let saved;
        while (!saved) {
            try {
                if (this.pos.get_order() !== order || !await order.ensureOpenPosIdentity(this.popup)) {
                    return;
                }
                if (order.validateMinimumPrices && !await order.validateMinimumPrices(this.popup)) {
                    return;
                }
                if (this.pos.get_order() !== order) {
                    return;
                }
                saved = await this._saveCurrentOrderForLater();
            } catch (error) {
                const { confirmed: retry } = await this.popup.add(ConfirmPopup, {
                    title: _t("No se pudo enviar"),
                    body: error?.data?.message || error.message,
                    confirmText: _t("Reintentar"),
                    cancelText: _t("Cancelar"),
                });
                if (!retry) {
                    return;
                }
            }
        }
        const code = this._getBarcodeTicketCode(saved.pos_reference);
        const receiptData = {
            companyName: this.pos.company.name,
            orderName: code,
            date: formatDateTime(luxon.DateTime.now()),
            total: this.env.utils.formatCurrency(saved.amount_total),
            barcodeSrc: `/report/barcode/?barcode_type=Code128&value=${encodeURIComponent(code)}&width=900&height=260&humanreadable=0&quiet=0`,
        };
        try {
            await this._printConfirmedFolio(saved, receiptData);
        } catch (error) {
            await this.popup.add(ErrorPopup, {
                title: _t("Pedido enviado. Falló la impresión"),
                body: _t("El folio %s ya está en caja. Revisa la impresora.", saved.pos_reference),
            });
            return;
        }
        await this.popup.add(ErrorPopup, {
            title: _t("Orden enviada"),
            body: _t("%s enviada con éxito", saved.pos_reference),
            confirmText: _t("OK"),
        });
    }

    async _printConfirmedFolio(saved, receiptData) {
        for (let copy = 0; copy < 2; copy++) {
            const printed = await this.printer.print(
                SendReceipt58mm,
                { data: receiptData },
                { webPrintFallback: true }
            );
            if (!printed) {
                throw new Error(_t("Error de impresión"));
            }
        }
    }
}

patch(Navbar, {
    components: { ...Navbar.components, SendButton },
});
