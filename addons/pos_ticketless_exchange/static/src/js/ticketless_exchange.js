/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { Order, Orderline } from "@point_of_sale/app/store/models";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { Component, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";

function getLineQuantity(line) {
    if (!line) {
        return 0;
    }
    if (typeof line.get_quantity === "function") {
        return line.get_quantity();
    }
    return line.quantity || line.qty || 0;
}

function setExchangeLineNote(line, role) {
    if (!line?.set_customer_note) {
        return;
    }
    const notes = {
        in: _t("Entrada por intercambio sin ticket"),
        out: _t("Salida por intercambio sin ticket"),
    };
    const currentNote = line.get_customer_note?.() || "";
    if (!currentNote || Object.values(notes).includes(currentNote)) {
        line.set_customer_note(notes[role] || "");
    }
}

async function showOrderExchangeError(order, body) {
    await order?.pos?.env?.services?.popup?.add(ErrorPopup, {
        title: _t("Intercambio sin ticket"),
        body,
    });
}

patch(Orderline.prototype, {
    setup() {
        super.setup(...arguments);
        this.ticketless_exchange_role = this.ticketless_exchange_role || false;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.ticketless_exchange_role = json.ticketless_exchange_role || false;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        const role =
            this.ticketless_exchange_role ||
            (this.order?.is_ticketless_exchange && json.qty > 0 ? "out" : false);
        if (role) {
            json.ticketless_exchange_role = role;
        }
        return json;
    },

    set_ticketless_exchange_role(role) {
        if (!["in", "out", false, null].includes(role)) {
            return;
        }
        this.ticketless_exchange_role = role || false;
        if (this.ticketless_exchange_role) {
            setExchangeLineNote(this, this.ticketless_exchange_role);
        }
        this.trigger?.("change", this);
        this.order?.save_to_db?.();
    },
});

patch(Order.prototype, {
    setup() {
        super.setup(...arguments);
        this.is_ticketless_exchange = Boolean(this.is_ticketless_exchange);
        this.ticketless_exchange_reason = this.ticketless_exchange_reason || "";
        this.ticketless_exchange_pending_role = false;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.is_ticketless_exchange = Boolean(json.is_ticketless_exchange);
        this.ticketless_exchange_reason = json.ticketless_exchange_reason || "";
        this.ticketless_exchange_pending_role = false;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.is_ticketless_exchange = Boolean(this.is_ticketless_exchange);
        json.ticketless_exchange_reason = this.ticketless_exchange_reason || false;
        return json;
    },

    export_for_printing() {
        const data = super.export_for_printing(...arguments);
        data.is_ticketless_exchange = Boolean(this.is_ticketless_exchange);
        data.ticketless_exchange_reason = this.ticketless_exchange_reason || "";
        data.ticketless_exchange_amount_in = this.get_ticketless_exchange_amount("in");
        data.ticketless_exchange_amount_out = this.get_ticketless_exchange_amount("out");
        data.ticketless_exchange_difference =
            data.ticketless_exchange_amount_out - data.ticketless_exchange_amount_in;
        return data;
    },

    set_ticketless_exchange(reason = "") {
        this.assert_editable();
        this.is_ticketless_exchange = true;
        this.ticketless_exchange_reason = reason || "";
        this.ensureOriginCashier?.();
        this.mark_positive_exchange_lines();
        this.trigger?.("change", this);
        this.save_to_db();
    },

    cancel_ticketless_exchange() {
        this.assert_editable();
        for (const line of [...this.get_ticketless_exchange_lines()]) {
            this.removeOrderline(line);
        }
        this.is_ticketless_exchange = false;
        this.ticketless_exchange_reason = "";
        this.ticketless_exchange_pending_role = false;
        this.trigger?.("change", this);
        this.save_to_db();
    },

    mark_positive_exchange_lines() {
        for (const line of this.get_orderlines()) {
            if (!line.ticketless_exchange_role && getLineQuantity(line) > 0) {
                line.set_ticketless_exchange_role("out");
            }
        }
    },

    async add_product(product, options = {}) {
        const role = this.ticketless_exchange_pending_role;
        const previousLines = new Set(this.get_orderlines());
        const exchangeOptions = role
            ? {
                  ...options,
                  quantity:
                      role === "in"
                          ? -Math.abs(Number(options.quantity) || 1)
                          : Math.abs(Number(options.quantity) || 1),
                  merge: false,
              }
            : options;
        const line = await super.add_product(product, exchangeOptions);
        if (line && this.is_ticketless_exchange) {
            const affectedLines = role
                ? this.get_orderlines().filter((orderline) => !previousLines.has(orderline))
                : [];
            for (const affectedLine of affectedLines) {
                const quantity = Math.abs(getLineQuantity(affectedLine)) || 1;
                affectedLine.set_quantity(role === "in" ? -quantity : quantity, true);
                affectedLine.set_ticketless_exchange_role(role);
            }
            this.mark_positive_exchange_lines();
            this.trigger?.("change", this);
            this.save_to_db();
        }
        return line;
    },

    get_ticketless_exchange_lines(role = null) {
        const lines = this.get_orderlines().filter((line) => line.ticketless_exchange_role);
        return role ? lines.filter((line) => line.ticketless_exchange_role === role) : lines;
    },

    get_ticketless_exchange_amount(role) {
        return Math.abs(
            this.get_ticketless_exchange_lines(role).reduce(
                (total, line) => total + (line.get_price_with_tax?.() || 0),
                0
            )
        );
    },

    async validate_ticketless_exchange({ showError = false } = {}) {
        if (!this.is_ticketless_exchange) {
            return true;
        }
        this.mark_positive_exchange_lines();
        if (!this.get_ticketless_exchange_lines("in").length) {
            if (showError) {
                await showOrderExchangeError(
                    this,
                    _t("Agrega al menos un producto que recibe la tienda.")
                );
            }
            return false;
        }
        if (!this.get_ticketless_exchange_lines("out").length) {
            if (showError) {
                await showOrderExchangeError(
                    this,
                    _t("Agrega al menos un producto que se lleva el cliente.")
                );
            }
            return false;
        }
        if (this.pos_refund_voucher_issue_requested || this.has_refund_voucher?.()) {
            if (showError) {
                await showOrderExchangeError(
                    this,
                    _t("El intercambio sin ticket no puede mezclarse con vales de devolución.")
                );
            }
            return false;
        }
        return true;
    },
});

class TicketlessExchangePopup extends AbstractAwaitablePopup {
    static template = "pos_ticketless_exchange.TicketlessExchangePopup";
    static defaultProps = {
        title: _t("Intercambio sin ticket"),
        order: null,
        formatCurrency: (amount) => Number(amount || 0).toFixed(2),
    };

    setup() {
        super.setup();
        this.pos = usePos();
        this.notification = useService("pos_notification");
        this.state = useState({
            reason: this.props.order?.ticketless_exchange_reason || "",
            addingRole: false,
            search: "",
            revision: 0,
            busy: false,
            confirmingCancel: false,
        });
    }

    get incomingLines() {
        this.state.revision;
        return this.props.order?.get_ticketless_exchange_lines("in") || [];
    }

    get outgoingLines() {
        this.state.revision;
        return this.props.order?.get_ticketless_exchange_lines("out") || [];
    }

    get incomingAmount() {
        this.state.revision;
        return this.props.order?.get_ticketless_exchange_amount("in") || 0;
    }

    get outgoingAmount() {
        this.state.revision;
        return this.props.order?.get_ticketless_exchange_amount("out") || 0;
    }

    get difference() {
        return this.outgoingAmount - this.incomingAmount;
    }

    get visibleProducts() {
        const term = this.state.search.trim();
        const products = term
            ? this.pos.db.search_product_in_category(0, term)
            : this.pos.db.get_product_by_category(0);
        const tipProductId = this.pos.config.tip_product_id?.[0] || this.pos.config.tip_product_id;
        return products
            .filter((product) => product.id !== tipProductId)
            .sort((left, right) => left.display_name.localeCompare(right.display_name))
            .slice(0, 30);
    }

    get roleTitle() {
        return this.state.addingRole === "in"
            ? _t("Buscar producto que recibe la tienda")
            : _t("Buscar producto que se lleva el cliente");
    }

    lineName(line) {
        return (
            line.get_full_product_name?.() ||
            line.product?.display_name ||
            line.product?.name ||
            _t("Producto")
        );
    }

    lineQuantity(line) {
        return Math.abs(getLineQuantity(line));
    }

    lineAmount(line) {
        return Math.abs(line.get_price_with_tax?.() || 0);
    }

    selectRole(role) {
        this.state.addingRole = role;
        this.state.search = "";
    }

    stopAdding() {
        this.state.addingRole = false;
        this.state.search = "";
    }

    async addProduct(product) {
        const order = this.props.order;
        const role = this.state.addingRole;
        if (!order || !role || this.state.busy) {
            return;
        }
        this.state.busy = true;
        order.set_ticketless_exchange(this.state.reason.trim());
        order.ticketless_exchange_pending_role = role;
        try {
            await this.pos.addProductToCurrentOrder(product, { merge: false });
            this.state.revision++;
            this.state.search = "";
            this.notification.add(
                role === "in"
                    ? _t("Producto agregado a lo que recibe la tienda.")
                    : _t("Producto agregado a lo que se lleva el cliente.")
            );
        } finally {
            order.ticketless_exchange_pending_role = false;
            this.state.busy = false;
        }
    }

    changeQuantity(line, delta) {
        const quantity = this.lineQuantity(line) + delta;
        if (quantity <= 0) {
            this.removeLine(line);
            return;
        }
        line.set_quantity(line.ticketless_exchange_role === "in" ? -quantity : quantity, true);
        this.props.order.save_to_db();
        this.state.revision++;
    }

    removeLine(line) {
        this.props.order.removeOrderline(line);
        this.props.order.save_to_db();
        this.state.revision++;
    }

    requestExchangeCancel() {
        this.stopAdding();
        this.state.confirmingCancel = true;
    }

    keepExchange() {
        this.state.confirmingCancel = false;
    }

    confirmExchangeCancel() {
        this.props.order?.cancel_ticketless_exchange();
        this.props.close({ confirmed: false, payload: { cancelledExchange: true } });
    }

    finish() {
        if (this.props.order?.is_ticketless_exchange) {
            this.props.order.set_ticketless_exchange(this.state.reason.trim());
        }
        this.props.close({ confirmed: true, payload: null });
    }
}

export class TicketlessExchangeButton extends Component {
    static template = "pos_ticketless_exchange.TicketlessExchangeButton";

    setup() {
        this.pos = usePos();
        this.popup = useService("popup");
    }

    get currentOrder() {
        return this.pos.get_order();
    }

    async onClick() {
        const order = this.currentOrder;
        if (!order) {
            return;
        }
        const formatCurrency =
            this.env.utils?.formatCurrency ||
            ((amount) => `${this.pos.currency?.symbol || "$"} ${Number(amount || 0).toFixed(2)}`);
        await this.popup.add(TicketlessExchangePopup, { order, formatCurrency });
    }
}

ProductScreen.addControlButton({
    component: TicketlessExchangeButton,
});

patch(PosStore.prototype, {
    async sendDraftToServer() {
        for (const order of this.ordersToUpdateSet || []) {
            if (!(await order.validate_ticketless_exchange?.({ showError: true }))) {
                return;
            }
        }
        return await super.sendDraftToServer(...arguments);
    },
});

patch(PaymentScreen.prototype, {
    canIssueRefundVoucher() {
        if (this.currentOrder?.is_ticketless_exchange) {
            return false;
        }
        if (typeof super.canIssueRefundVoucher === "function") {
            return super.canIssueRefundVoucher(...arguments);
        }
        const order = this.currentOrder;
        return Boolean(
            order &&
                order.get_total_with_tax() < 0 &&
                order.getHasRefundLines &&
                order.getHasRefundLines()
        );
    },

    async _isOrderValid(isForceValidate) {
        const valid = await super._isOrderValid(...arguments);
        if (!valid) {
            return false;
        }
        const order = this.currentOrder;
        if (order?.validate_ticketless_exchange) {
            return await order.validate_ticketless_exchange({ showError: true });
        }
        return true;
    },
});
