/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { ConfirmPopup } from "@point_of_sale/app/utils/confirm_popup/confirm_popup";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { Order } from "@point_of_sale/app/store/models";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { SendButton } from "@pos_send_confirm_receipt/js/send_button";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { useAsyncLockedMethod } from "@point_of_sale/app/utils/hooks";
import { uuidv4 } from "@point_of_sale/utils";

// Permission belongs to one explicit send operation, never to the entire POS.
const sendingLocalOrders = new Set();
const sendingOrderUids = new Set();
const orderPayload = (order) => order?.data || order || {};
const isUnsentLocalOrder = (order) => {
    const payload = orderPayload(order);
    return Boolean(payload.local_saved_order_id && !payload.server_id && !payload.backendId);
};
const canSyncLocalOrder = (order, pos) => {
    const payload = orderPayload(order);
    if (isUnsentLocalOrder(payload) ||
        (payload.local_saved_order_id && payload.local_saved_config_id === pos.config.id)) {
        return sendingLocalOrders.has(payload.local_saved_order_id);
    }
    // Existing server drafts (including orders received by Caja Central) keep
    // their native synchronization. Fresh shared tickets require Enviar.
    return Boolean(payload.server_id || payload.backendId) ||
        !(pos.config.trusted_config_ids?.length) || sendingOrderUids.has(payload.uid);
};
const mustSendToCentral = (order) => Boolean(order?.local_saved_order_id &&
    (!order.server_id || order.local_saved_config_id === order.pos?.config?.id));

function getSessionId(pos) {
    return pos.pos_session?.id || pos.session?.id || false;
}

function errorMessage(error, fallback) {
    return (
        error?.data?.message ||
        error?.data?.arguments?.[0] ||
        error?.message ||
        fallback
    );
}

function showError(component, body) {
    return component.popup.add(ErrorPopup, {
        title: _t("Órdenes locales"),
        body,
        confirmText: _t("OK"),
    });
}

class SavedLocalOrdersPopup extends AbstractAwaitablePopup {
    static template = "pos_local_order_save.SavedLocalOrdersPopup";
    static defaultProps = {
        title: _t("Órdenes guardadas"),
        orders: [],
        formatCurrency: (amount) => amount,
    };

    setup() {
        super.setup();
        this.state = useState({ term: "" });
    }

    get filteredOrders() {
        const term = this.state.term.trim().toLowerCase();
        if (!term) {
            return this.props.orders || [];
        }
        return (this.props.orders || []).filter((record) =>
            [record.name, record.source_uid, record.partner_name]
                .filter(Boolean)
                .some((value) => String(value).toLowerCase().includes(term))
        );
    }

    select(record) {
        this.props.close({ confirmed: true, payload: { record } });
    }
}

class LocalSaveButton extends Component {
    static template = "pos_local_order_save.LocalSaveButton";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
        this.onClick = useAsyncLockedMethod(this.onClick);
    }

    async onClick() {
        const order = this.pos.get_order();
        const lines = order?.get_orderlines?.() || [];
        if (!lines.length) {
            return showError(this, _t("Agrega productos antes de salvar la orden."));
        }
        if ((order.get_paymentlines?.() || []).length) {
            return showError(this, _t("Una orden salvada no puede tener pagos capturados."));
        }

        const { confirmed } = await this.popup.add(ConfirmPopup, {
            title: _t("¿Salvar orden?"),
            body: _t("La orden quedará disponible únicamente en este punto de venta hasta que se cobre."),
            confirmText: _t("Salvar orden"),
            cancelText: _t("Cancelar"),
        });
        if (!confirmed) {
            return;
        }

        try {
            await this._recoverAutomaticDraft(order);
            order.ensureOriginCashier?.();
            const result = await this.orm.call("pos.local.order", "save_from_ui", [
                this.pos.config.id,
                getSessionId(this.pos),
                order.export_as_JSON(),
                order.local_saved_order_id || false,
            ]);
            order.local_saved_order_id = result.id;
            order.local_saved_config_id = this.pos.config.id;
            this.pos.ordersToUpdateSet?.delete(order);
            this.pos.removeOrder(order, false);
            this._selectOrCreateEmptyOrder();
            this.notification.add(_t("Orden salvada en este punto de venta."), 3000);
        } catch (error) {
            await showError(this, errorMessage(error, _t("No se pudo salvar la orden.")));
        }
    }

    async _recoverAutomaticDraft(order) {
        const serverId = order?.server_id || order?.backendId;
        if (!serverId) {
            return;
        }

        const serverOrders = await this.orm.searchRead(
            "pos.order",
            [["id", "=", serverId]],
            ["id", "state", "local_saved_order_id", "local_explicit_send"],
            { limit: 1 }
        );
        if (!serverOrders.length) {
            this._resetAsNewLocalOrder(order);
            return;
        }

        const serverOrder = serverOrders[0];
        if (serverOrder.local_saved_order_id) {
            throw new Error(
                _t("Esta orden ya fue enviada al servidor. Para cobrarla usa el flujo de Caja Central.")
            );
        }

        if (serverOrder.state !== "draft") {
            this._resetAsNewLocalOrder(order);
            return;
        }

        if (serverOrder.local_explicit_send) {
            throw new Error(
                _t("Esta orden ya fue enviada al servidor. Para cobrarla usa el flujo de Caja Central.")
            );
        }

        const removedIds = await this.orm.call("pos.order", "remove_from_ui", [[serverId]]);
        if (!removedIds.includes(serverId)) {
            throw new Error(_t("No se pudo recuperar el borrador automático. Consulta Caja Central."));
        }

        this._clearServerIdentity(order);
    }

    _clearServerIdentity(order, persist = true) {
        order.server_id = false;
        order.backendId = false;
        order.state = false;
        order.locked = false;
        order.finalized = false;
        order.local_explicit_send = false;
        if (persist) {
            order.save_to_db?.();
        }
    }

    _resetAsNewLocalOrder(order) {
        this.pos.db.remove_unpaid_order(order);
        this._clearServerIdentity(order, false);
        order.local_saved_order_id = false;
        order.local_saved_config_id = false;
        order.pos_session_id = getSessionId(this.pos);
        order.session_id = getSessionId(this.pos);
        order.sequence_number = this.pos.pos_session.sequence_number++;
        order.access_token = uuidv4();
        order.ticketCode = order._generateTicketCode();
        order.trackingNumber = (
            (order.pos_session_id % 10) * 100 + (order.sequence_number % 100)
        ).toString();
        order.uid = order.generate_unique_id();
        order.name = _t("Order %s", order.uid);
        order.date_order = luxon.DateTime.now();
        order.firstDraft = true;
        order.save_to_db?.();
    }

    _selectOrCreateEmptyOrder() {
        let emptyOrder = this.pos
            .get_order_list()
            .find((candidate) => candidate.is_empty?.());
        if (!emptyOrder) {
            emptyOrder = this.pos.createReactiveOrder();
            this.pos.orders.add(emptyOrder);
        }
        this.pos.set_order(emptyOrder);
    }
}

class LocalOrdersButton extends Component {
    static template = "pos_local_order_save.LocalOrdersButton";

    setup() {
        this.pos = usePos();
        this.orm = useService("orm");
        this.popup = useService("popup");
        this.notification = useService("pos_notification");
        this.onClick = useAsyncLockedMethod(this.onClick);
    }

    async onClick() {
        let records;
        try {
            records = await this.orm.call("pos.local.order", "list_for_pos", [
                this.pos.config.id,
                getSessionId(this.pos),
            ]);
        } catch (error) {
            return showError(this, errorMessage(error, _t("No se consultaron las órdenes salvadas.")));
        }

        const result = await this.popup.add(SavedLocalOrdersPopup, {
            orders: records,
            formatCurrency: this.env.utils.formatCurrency,
        });
        if (!result.confirmed) {
            return;
        }

        const { record } = result.payload;
        try {
            const response = await this.orm.call("pos.local.order", "get_for_pos", [
                record.id,
                this.pos.config.id,
                getSessionId(this.pos),
            ]);
            const orderData = {
                ...response.order,
                local_saved_order_id: response.id,
                local_saved_config_id: this.pos.config.id,
                server_id: response.order.server_id || false,
                statement_ids: [],
            };

            await this.pos._loadMissingProducts([orderData]);
            await this.pos._loadMissingPartners([orderData]);
            await this.pos._addPricelists([orderData]);
            await this.pos._addFiscalPositions([orderData]);
            if (orderData.lines.some((line) => !this.pos.db.get_product_by_id(line[2].product_id))) {
                throw new Error(_t("Faltan productos de esta orden en el PDV. Revisa el catálogo antes de cargarla."));
            }

            // Replace stale client copies instead of reusing an empty ticket
            // with the same UID left by a previous POS tab/session.
            const staleOrders = this.pos.get_order_list().filter((order) =>
                order.local_saved_order_id === response.id || order.uid === orderData.uid
            );
            for (const staleOrder of staleOrders) {
                this.pos.removeOrder(staleOrder, false);
            }

            const loadedOrder = this.pos.createReactiveOrder(orderData);
            const expectedLineCount = orderData.lines.filter((line) => line[2]?.product_id).length;
            if (loadedOrder.get_orderlines().length !== expectedLineCount) {
                this.pos.removeOrder(loadedOrder, false);
                throw new Error(_t("La orden se encontró, pero no se pudieron reconstruir sus productos en el POS."));
            }
            this.pos.orders.add(loadedOrder);
            this.pos.set_order(loadedOrder);
            this.pos.selectedOrder = loadedOrder;
            this.pos.showScreen("ProductScreen");
            this.notification.add(_t("Orden cargada. Usa Enviar para mandarla a Caja Central."), 3000);
        } catch (error) {
            await showError(this, errorMessage(error, _t("No se pudo cargar la orden salvada.")));
        }
    }
}

patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.local_saved_order_id = this.local_saved_order_id || false;
        this.local_saved_config_id = this.local_saved_config_id || false;
        this.local_explicit_send = this.local_explicit_send || false;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.local_saved_order_id = json.local_saved_order_id || false;
        this.local_saved_config_id = json.local_saved_config_id || false;
        this.local_explicit_send = json.local_explicit_send || false;
        this.local_draft_revision = json.local_draft_revision || 0;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.local_saved_order_id = this.local_saved_order_id || false;
        json.local_saved_config_id = this.local_saved_config_id || false;
        json.local_explicit_send = this.local_explicit_send || false;
        json.local_draft_revision = this.local_draft_revision || 0;
        return json;
    },

    async pay() {
        if (mustSendToCentral(this)) {
            return this.env.services.popup.add(ErrorPopup, {
                title: _t("Cobro en Caja Central"),
                body: _t("Usa Enviar para mandar esta orden a Caja Central."),
            });
        }
        return super.pay(...arguments);
    },
});

patch(PosStore.prototype, {
    _onReactiveOrderUpdated(order) {
        const result = super._onReactiveOrderUpdated(...arguments);
        if (!canSyncLocalOrder(order, this)) {
            this.ordersToUpdateSet.delete(order);
        }
        return result;
    },

    async sendDraftToServer() {
        for (const order of this.ordersToUpdateSet || []) {
            if (!canSyncLocalOrder(order, this)) {
                this.ordersToUpdateSet.delete(order);
            }
        }
        return super.sendDraftToServer(...arguments);
    },

    async _save_to_server(orders, options) {
        if (options?.draft) {
            orders = orders.filter(({ data }) => canSyncLocalOrder(data, this));
        }
        const results = await super._save_to_server(orders, options);
        if (options?.draft) {
            for (const row of results) {
                if (row.local_draft_revision) {
                    const order = this.orders.find(o => o.server_id === row.id);
                    if (order) {
                        order.local_draft_revision = row.local_draft_revision;
                        order.save_to_db();
                    }
                }
            }
        }
        return results;
    },
});

// A local order may enter the existing centralized "Enviar" flow only when
// the cashier explicitly presses Enviar. It must never sync automatically.
patch(SendButton.prototype, {
    async _saveCurrentOrderForLater() {
        const order = this.pos.get_order();
        const localId = order?.local_saved_order_id;
        if (localId && sendingLocalOrders.has(localId)) {
            throw new Error(_t("Esta orden ya se está enviando. Espera la confirmación."));
        }
        // Resolve any stale native identity before granting a UID-specific
        // permit. The base method repeats this check without changing the UID.
        await this._ensureOrderCanBeSavedAsDraft(order);
        const sendingUid = order.uid;
        if (sendingOrderUids.has(sendingUid)) {
            throw new Error(_t("Esta orden ya se está enviando. Espera la confirmación."));
        }
        sendingOrderUids.add(sendingUid);
        if (localId) {
            sendingLocalOrders.add(localId);
        }
        try {
            order.local_explicit_send = true;
            if (localId) {
                order.save_to_db();
            }
            return await super._saveCurrentOrderForLater(...arguments);
        } finally {
            sendingOrderUids.delete(sendingUid);
            if (localId) {
                sendingLocalOrders.delete(localId);
            }
        }
    },
});

patch(PaymentScreen.prototype, {
    async _isOrderValid() {
        const order = this.currentOrder;
        // Odoo sets `finalized` before pushing a paid order. If the network
        // drops during that push, the linked central draft remains payable,
        // but the browser copy is left marked as finalized. Reopen only this
        // recoverable local-order case; never unlock paid/locked orders.
        if (
            order?.finalized &&
            order.local_saved_order_id &&
            order.server_id &&
            !order.locked &&
            (!order.state || order.state === "draft")
        ) {
            order.finalized = false;
            order.save_to_db?.();
        }
        if (mustSendToCentral(this.currentOrder)) {
            await showError(this, _t("Esta orden debe enviarse y cobrarse en Caja Central."));
            return false;
        }
        if (order.local_saved_order_id && order.server_id) {
            const [current] = await this.pos.orm.silent.searchRead("pos.order",
                [["id", "=", order.server_id]], ["state", "local_draft_revision"], { limit: 1 });
            if (current?.state !== "draft" ||
                (current.local_draft_revision || 0) !== (order.local_draft_revision || 0)) {
                await showError(this, _t("La orden cambió o ya fue cobrada. Vuelve a abrir el folio en Órdenes."));
                return false;
            }
        }
        return super._isOrderValid(...arguments);
    },
});

patch(Navbar, {
    components: { ...Navbar.components, LocalSaveButton, LocalOrdersButton },
});
