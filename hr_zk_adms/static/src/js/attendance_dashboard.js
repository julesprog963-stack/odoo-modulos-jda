/** @odoo-module **/

import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

const BUS_CHANNEL = "hr_zk_adms.attendance";

function toIsoDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
}

function getWeekRange(weeksAgo = 0) {
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const diffToMonday = (today.getDay() + 6) % 7;
    const monday = new Date(today);
    monday.setDate(today.getDate() - diffToMonday - weeksAgo * 7);
    const sunday = new Date(monday);
    sunday.setDate(monday.getDate() + 6);
    return { from: toIsoDate(monday), to: toIsoDate(sunday) };
}

export class ZkAttendanceDashboard extends Component {
    static template = "hr_zk_adms.AttendanceDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.bus = this.env.services.bus_service;
        const currentWeek = getWeekRange(0);
        this.state = useState({
            loading: true,
            error: "",
            items: [],
            employees: [],
            counts: { all: 0, working: 0, missing_out: 0, complete: 0 },
            query: "",
            employeeId: "",
            status: "all",
            dateFrom: currentWeek.from,
            dateTo: currentWeek.to,
            offset: 0,
            total: 0,
            updated: "",
        });
        this.sequence = 0;
        this.onNotification = ({ detail }) => {
            if (detail.some((item) => item.type === "attendance_changed")) {
                this.refreshSoon();
            }
        };
        this.onFocus = () => this.reload(true);

        onWillStart(() => this.reload());
        onMounted(() => {
            this.bus.addChannel(BUS_CHANNEL);
            this.bus.addEventListener("notification", this.onNotification);
            this.bus.start();
            this.timer = setInterval(() => {
                if (!document.hidden) {
                    this.reload(true);
                }
            }, 15000);
            window.addEventListener("focus", this.onFocus);
        });
        onWillUnmount(() => {
            this.destroyed = true;
            clearInterval(this.timer);
            clearTimeout(this.searchTimer);
            clearTimeout(this.refreshTimer);
            this.bus.removeEventListener("notification", this.onNotification);
            this.bus.deleteChannel(BUS_CHANNEL);
            window.removeEventListener("focus", this.onFocus);
        });
    }

    get pageStart() {
        return this.state.total ? this.state.offset + 1 : 0;
    }

    get pageEnd() {
        return Math.min(this.state.offset + 36, this.state.total);
    }

    get activePeriod() {
        const current = getWeekRange(0);
        if (this.state.dateFrom === current.from && this.state.dateTo === current.to) {
            return "this_week";
        }
        const previous = getWeekRange(1);
        if (this.state.dateFrom === previous.from && this.state.dateTo === previous.to) {
            return "last_week";
        }
        if (!this.state.dateFrom && !this.state.dateTo) {
            return "all";
        }
        return "";
    }

    setPeriod(period) {
        if (period === "this_week") {
            const range = getWeekRange(0);
            this.state.dateFrom = range.from;
            this.state.dateTo = range.to;
        } else if (period === "last_week") {
            const range = getWeekRange(1);
            this.state.dateFrom = range.from;
            this.state.dateTo = range.to;
        } else {
            this.state.dateFrom = "";
            this.state.dateTo = "";
        }
        this.filterChanged();
    }

    statusLabel(value) {
        return (
            {
                complete: _t("Completo"),
                working: _t("En turno"),
                missing_out: _t("Falta salida"),
            }[value] || value
        );
    }

    refreshSoon() {
        clearTimeout(this.refreshTimer);
        this.refreshTimer = setTimeout(() => this.reload(true), 250);
    }

    async reload(quiet = false) {
        if (this.destroyed) {
            return;
        }
        const seq = ++this.sequence;
        if (!quiet) {
            this.state.loading = true;
        }
        try {
            const data = await this.orm.call("hr.attendance", "attendance_dashboard_data", [], {
                query: this.state.query,
                employee_id: Number(this.state.employeeId) || false,
                status: this.state.status,
                date_from: this.state.dateFrom || false,
                date_to: this.state.dateTo || false,
                offset: this.state.offset,
                limit: 36,
            });
            if (this.destroyed || seq !== this.sequence) {
                return;
            }
            this.state.items = data.items || [];
            this.state.total = data.total || 0;
            this.state.counts = data.counts || { all: 0, working: 0, missing_out: 0, complete: 0 };
            this.state.employees = data.employees || [];
            this.state.updated = new Date().toLocaleTimeString(undefined, {
                hour: "2-digit",
                minute: "2-digit",
            });
            this.state.error = "";
            if (this.state.offset && !this.state.items.length) {
                this.state.offset = 0;
                return this.reload(quiet);
            }
        } catch (error) {
            if (!this.destroyed && seq === this.sequence) {
                this.state.error =
                    error?.data?.message ||
                    _t("No se pudieron cargar las asistencias. Reintenta en un momento.");
            }
        } finally {
            if (!this.destroyed && seq === this.sequence) {
                this.state.loading = false;
            }
        }
    }

    filterChanged() {
        this.state.offset = 0;
        this.reload();
    }

    searchChanged(event) {
        this.state.query = event.target.value;
        clearTimeout(this.searchTimer);
        this.searchTimer = setTimeout(() => this.filterChanged(), 250);
    }

    setStatus(status) {
        this.state.status = status;
        this.filterChanged();
    }

    clearFilters() {
        this.state.query = "";
        this.state.employeeId = "";
        this.state.status = "all";
        this.state.dateFrom = "";
        this.state.dateTo = "";
        this.filterChanged();
    }

    page(delta) {
        this.state.offset = Math.max(0, this.state.offset + delta * 36);
        this.reload();
    }

    openClassicList() {
        this.action.doAction("hr_attendance.hr_attendance_action");
    }

    openDayRecords(item) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: `${item.employee_name} — ${item.day_label}`,
            res_model: "hr.attendance",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: [["id", "in", item.attendance_ids]],
            context: { default_employee_id: item.employee_id },
        });
    }
}

registry.category("actions").add("zk_attendance_dashboard", ZkAttendanceDashboard);
