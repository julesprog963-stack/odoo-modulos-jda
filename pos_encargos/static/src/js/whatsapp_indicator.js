/** @odoo-module **/

import { Component, onMounted, onWillDestroy, useEffect, useExternalListener, useState } from "@odoo/owl";
import { Thread } from "@mail/core/common/thread";
import { patch } from "@web/core/utils/patch";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { deserializeDateTime } from "@web/core/l10n/dates";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";

class WhatsappAttentionIndicator extends Component {
    static template = "pos_encargos.WhatsappAttentionIndicator";
    static props = {};
    static components = { Dropdown, DropdownItem };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.threadService = this.env.services["mail.thread"];
        this.notification = useService("notification");
        this.state = useState({ enabled: false, count: 0, open: false, pending: [] });
        this.requestId = 0;
        const bus = this.env.services.bus_service;
        useBus(bus, "notification", ({ detail }) => {
            if (detail.some(({ type }) => type === "pos_encargos/whatsapp_attention")) {
                this.refresh();
            }
        });
        useBus(bus, "reconnect", () => this.refresh());
        useExternalListener(window, "focus", () => this.refresh());
        useBus(this.env.bus, "RPC:RESPONSE", ({ detail }) => {
            const params = detail.data?.params;
            if (!detail.error && (params?.thread_model === "discuss.channel" && params.post_data ||
                params?.model === "pos.encargo.whatsapp.reply.wizard" && params.method === "action_send_reply")) {
                this.refresh();
            }
        });
        onMounted(() => {
            this.refresh();
            this.timer = setInterval(() => {
                if (!document.hidden && !this.refreshing && this.authorized !== false) {
                    this.refresh();
                }
            }, 8000);
        });
        onWillDestroy(() => {
            clearInterval(this.timer);
            this.requestId++;
        });
    }

    async refresh(previews = this.state.open) {
        const requestId = ++this.requestId;
        this.refreshing = true;
        try {
            const data = await this.orm.silent.call("pos.encargo.whatsapp.log", "get_whatsapp_attention", [previews]);
            if (requestId === this.requestId) {
                this.authorized = data !== false;
                this.state.enabled = this.authorized;
                this.state.count = previews ? data.count || 0 : data || 0;
                if (previews) {
                    this.state.pending = data.pending || [];
                }
            }
        } catch {
            // Retry on the next timer tick if the server is temporarily unavailable.
        } finally {
            if (requestId === this.requestId) {
                this.refreshing = false;
            }
        }
    }

    get label() {
        if (!this.state.count) {
            return _t("WhatsApp: sin conversaciones por atender");
        }
        return this.state.count === 1
            ? _t("WhatsApp: 1 conversación por atender")
            : _t("WhatsApp: %s conversaciones por atender", this.state.count);
    }

    beforeOpen() {
        return this.refresh(true);
    }

    dateLabel(value) {
        return value ? deserializeDateTime(value).toRelative() : "";
    }

    openAllPending() {
        return this.action.doAction("pos_encargos.action_pos_encargo_whatsapp_center", {
            additionalContext: { search_default_pending_attention: 1 },
        });
    }

    async openConversation(entry) {
        const id = await this.orm.call("pos.encargo.whatsapp.log", "get_whatsapp_conversation_channel", [[entry.id]]);
        const thread = await this.threadService.fetchChannel(id);
        if (thread) {
            this.threadService.open(thread);
        } else {
            this.notification.add(_t("No se pudo abrir esta conversación."), { type: "warning" });
        }
    }
}

registry.category("systray").add(
    "pos_encargos.whatsapp_attention",
    { Component: WhatsappAttentionIndicator },
    { sequence: 24 }
);

// A loaded Discuss channel normally relies entirely on bus notifications.
// Only poll mounted WhatsApp conversations, never the user's other threads.
patch(Thread.prototype, {
    setup() {
        super.setup(...arguments);
        useEffect((thread, name) => {
            if (thread.model !== "discuss.channel" || !name?.startsWith("WhatsApp · ")) {
                return;
            }
            let active = true;
            let fetching = false;
            const sync = async () => {
                const after = thread.newestPersistentMessage?.id;
                if (fetching || document.hidden || !after || !thread.isLoaded || thread.loadNewer ||
                    thread.status === "loading") {
                    return;
                }
                try {
                    fetching = true;
                    const service = this.threadService;
                    const { messages: rows } = await service.rpc(service.getFetchRoute(thread), {
                        ...service.getFetchParams(thread), after, limit: 30,
                    }, { silent: true });
                    if (!active || thread.loadNewer || !thread.messages.some(m => m.id === after)) {
                        return;
                    }
                    const known = new Set(thread.messages.map(m => m.id));
                    const fresh = rows.filter(m => !known.has(m.id));
                    const missing = this.store.Message.insert(fresh.reverse(), { html: true });
                    if (missing.length) {
                        thread.messages.push(...missing);
                        thread.messages.sort((a, b) => a.id - b.id);
                    }
                } catch {
                    // Leave the current history and draft intact during a disconnect.
                } finally {
                    fetching = false;
                }
            };
            const timer = setInterval(sync, 8000);
            window.addEventListener("focus", sync);
            return () => {
                active = false;
                clearInterval(timer);
                window.removeEventListener("focus", sync);
            };
        }, () => [this.props.thread, this.props.thread.name]);
    },
});
