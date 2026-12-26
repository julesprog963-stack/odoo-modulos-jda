/** @odoo-module **/
import { Component, onWillStart, onMounted, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";

function date(value) {
    if (!value) return "—";
    const parsed = new Date(value.replace(" ", "T") + "Z");
    return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString(undefined, {
        day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
    });
}
const quantity = (value) => value === null || value === undefined ? "—" :
    new Intl.NumberFormat(undefined, { maximumFractionDigits: 4 }).format(value);

class IncidentNoteDialog extends Component {
    static template = "pos_inventario_inicial.IncidentNoteDialog";
    static components = { Dialog };
    static props = { close: Function, submit: Function, title: String, count: Number, reopen: Boolean };
    setup() { this.state = useState({ note: "", saving: false, error: "" }); }
    async save() {
        if (this.state.saving || !this.state.note.trim()) return;
        this.state.saving = true;
        this.state.error = "";
        try {
            await this.props.submit(this.state.note.trim());
            this.props.close();
        } catch (error) {
            this.state.error = error?.data?.message || _t("No se pudo guardar la atención. Puedes reintentarlo.");
        } finally { this.state.saving = false; }
    }
}

class IncidentDetailDialog extends Component {
    static template = "pos_inventario_inicial.IncidentDetailDialog";
    static components = { Dialog };
    static props = { close: Function, item: Object, count: Boolean };
    date = date;
    quantity = quantity;
    attemptName(kind) {
        return ({ first_count: _t("Primer conteo"), recount: _t("Reconteo"),
            final_confirmation: _t("Confirmación final"), count_correction_add: _t("Corrección: sumar hallazgo"),
            count_correction_replace: _t("Corrección: recontar total") })[kind] || kind;
    }
}

export class IncidentDashboard extends Component {
    static template = "pos_inventario_inicial.IncidentDashboard";
    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.action = useService("action");
        // Odoo 17 marks this object service async=true; useService expects
        // a method list for objects. Event listeners are cleaned up below.
        this.bus = this.env.services.bus_service;
        this.mode = this.props.action.params?.mode === "admin" ? "admin" : "warehouse";
        this.state = useState({ loading: true, error: "", tab: "cases", items: [], types: [],
            query: "", typeId: "", status: "pending", dateFrom: "", dateTo: "", offset: 0,
            total: 0, pending: 0, done: 0, selected: [], updated: "", detailsBusy: false });
        this.sequence = 0;
        this.onNotification = ({ detail }) => {
            if (detail.some((item) => item.type === "inventory_incidents_changed")) this.refreshSoon();
        };
        this.onFocus = () => this.reload(true);
        onWillStart(() => this.reload());
        onMounted(() => {
            this.bus.addChannel("pos.inventory.incidents");
            this.bus.addEventListener("notification", this.onNotification);
            this.bus.start();
            this.timer = setInterval(() => {
                if (!document.hidden) this.reload(true);
            }, 15000);
            window.addEventListener("focus", this.onFocus);
        });
        onWillUnmount(() => {
            this.destroyed = true;
            clearInterval(this.timer);
            clearTimeout(this.searchTimer);
            clearTimeout(this.refreshTimer);
            this.bus.removeEventListener("notification", this.onNotification);
            window.removeEventListener("focus", this.onFocus);
        });
    }
    date = date;
    quantity = quantity;
    get isAdmin() { return this.mode === "admin"; }
    openVirtualStore() { this.action.doAction("pos_inventario_inicial.action_inventory_virtual_store"); }
    get title() { return this.isAdmin ? _t("Administración de inventario") : _t("Encargado de almacén"); }
    get allSelected() {
        const pending = this.state.items.filter((item) => item.state === "pending");
        return pending.length > 0 && pending.every((item) => this.state.selected.includes(item.id));
    }
    get pageStart() { return this.state.total ? this.state.offset + 1 : 0; }
    get pageEnd() { return Math.min(this.state.offset + 36, this.state.total); }
    stateLabel(value) {
        return ({ applied: _t("Aplicado"), review: _t("Revisión"), recount: _t("Reconteo pendiente"),
            final: _t("Confirmación final pendiente"), confirmed: _t("Confirmado") })[value] || value;
    }
    sequenceLabel(item) { return item.attempts.map((attempt) => quantity(attempt.quantity)).join(" → ") || _t("Sin historial"); }
    refreshSoon() {
        clearTimeout(this.refreshTimer);
        this.refreshTimer = setTimeout(() => this.reload(true), 250);
    }
    async reload(quiet = false) {
        if (this.destroyed) return;
        const seq = ++this.sequence;
        if (!quiet) this.state.loading = true;
        try {
            const options = { query: this.state.query, offset: this.state.offset, limit: 36,
                date_from: this.state.dateFrom || false, date_to: this.state.dateTo || false };
            let data;
            if (this.state.tab === "counts") {
                data = await this.orm.call("pos.inventory.incident", "dashboard_counts", [], options);
            } else {
                data = await this.orm.call("pos.inventory.incident", "dashboard_data", [], {
                    ...options, mode: this.mode, type_id: Number(this.state.typeId) || false, state: this.state.status,
                });
            }
            if (this.destroyed || seq !== this.sequence) return;
            this.state.items = data.items;
            this.state.total = data.total;
            if (data.types) {
                this.state.types = data.types;
                this.state.pending = data.pending;
                this.state.done = data.done;
            }
            const allowed = new Set(data.items.filter((item) => item.state === "pending").map((item) => item.id));
            this.state.selected = this.state.selected.filter((id) => allowed.has(id));
            this.state.updated = new Date().toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
            this.state.error = "";
            if (this.state.offset && !data.items.length) {
                this.state.offset = 0;
                return this.reload(quiet);
            }
        } catch (error) {
            if (!this.destroyed && seq === this.sequence) {
                this.state.error = error?.data?.message || _t("No se pudieron actualizar las incidencias. Revisa tu conexión y reintenta.");
            }
        } finally {
            if (!this.destroyed && seq === this.sequence) this.state.loading = false;
        }
    }
    filterChanged() { this.state.offset = 0; this.state.selected = []; this.reload(); }
    searchChanged(event) {
        this.state.query = event.target.value;
        clearTimeout(this.searchTimer);
        this.searchTimer = setTimeout(() => this.filterChanged(), 300);
    }
    switchTab(tab) { this.state.tab = tab; this.filterChanged(); }
    setStatus(status) { this.state.status = status; this.filterChanged(); }
    toggle(id) {
        this.state.selected = this.state.selected.includes(id) ?
            this.state.selected.filter((selected) => selected !== id) : [...this.state.selected, id];
    }
    toggleAll() {
        this.state.selected = this.allSelected ? [] : this.state.items.filter((item) => item.state === "pending").map((item) => item.id);
    }
    page(delta) { this.state.offset = Math.max(0, this.state.offset + delta * 36); this.state.selected = []; this.reload(); }
    attend(ids = this.state.selected, reopen = false) {
        if (!ids.length) return;
        const selectedIds = [...ids];
        this.dialog.add(IncidentNoteDialog, { title: reopen ? _t("Reabrir incidencia") : _t("Atender incidencias"),
            count: selectedIds.length, reopen, submit: async (note) => {
                const result = await this.orm.call("pos.inventory.incident", reopen ? "action_reopen" : "action_attend", [selectedIds, note]);
                this.state.selected = [];
                this.notification.add(result.changed ? _t("El seguimiento quedó guardado para ambos dashboards.") :
                    _t("Estas fichas ya tenían ese estado. Se conservó la atención anterior."), { type: "success" });
                await this.reload(true);
            } });
    }
    async details(item) {
        if (this.state.detailsBusy) return;
        this.state.detailsBusy = true;
        try {
            const count = this.state.tab === "counts";
            const detail = count ? item : await this.orm.call("pos.inventory.incident", "incident_details", [[item.id]]);
            this.dialog.add(IncidentDetailDialog, { item: detail, count });
        } catch (error) { this.state.error = error?.data?.message || _t("No se pudo abrir la ficha."); }
        finally { this.state.detailsBusy = false; }
    }
    configure() { this.action.doAction("pos_inventario_inicial.action_inventory_incident_types"); }
}
registry.category("actions").add("inventory_incident_dashboard", IncidentDashboard);
