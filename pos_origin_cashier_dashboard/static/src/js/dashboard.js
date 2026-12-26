/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { KeepLast } from "@web/core/utils/concurrency";
import { browser } from "@web/core/browser/browser";
import { Component, onWillStart, useState } from "@odoo/owl";

const FILTER_STORAGE_KEY = "pos_origin_cashier_dashboard.filters";

export class OriginCashierDashboard extends Component {
    static template = "pos_origin_cashier_dashboard.Dashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.keepLast = new KeepLast();
        this.loadSequence = 0;
        let savedFilters = {};
        try {
            savedFilters = JSON.parse(browser.sessionStorage.getItem(FILTER_STORAGE_KEY) || "{}");
        } catch {
            browser.sessionStorage.removeItem(FILTER_STORAGE_KEY);
        }
        this.state = useState({
            loading: true,
            data: null,
            filters: {
                date_from: savedFilters.date_from || "",
                date_to: savedFilters.date_to || "",
                config_id: Number(savedFilters.config_id || 0),
                employee_id: Number(savedFilters.employee_id || 0),
            },
        });
        onWillStart(() => this.loadData());
    }

    async loadData() {
        const loadId = ++this.loadSequence;
        this.state.loading = true;
        try {
            const data = await this.keepLast.add(
                this.orm.call("pos.cashier.daily.hours", "get_dashboard_data", [this.state.filters])
            );
            this.state.data = data;
            Object.assign(this.state.filters, data.filters);
            this.saveFilters();
        } catch (error) {
            this.notification.add(error.message || "No fue posible cargar el tablero.", {
                title: "Rendimiento de ventas",
                type: "danger",
            });
        } finally {
            if (loadId === this.loadSequence) {
                this.state.loading = false;
            }
        }
    }

    async onFilterChange(event) {
        const { name, value } = event.target;
        this.state.filters[name] = ["config_id", "employee_id"].includes(name)
            ? Number(value || 0)
            : value;
        // Persist the user's intent before the aggregate request finishes. Historical
        // ranges can take long enough that the user opens a drill-down meanwhile.
        this.saveFilters();
        await this.loadData();
    }

    saveFilters() {
        browser.sessionStorage.setItem(
            FILTER_STORAGE_KEY,
            JSON.stringify(this.state.filters)
        );
    }

    async resetFilters() {
        browser.sessionStorage.removeItem(FILTER_STORAGE_KEY);
        Object.assign(this.state.filters, {
            date_from: "",
            date_to: "",
            config_id: 0,
            employee_id: 0,
        });
        await this.loadData();
    }

    formatMoney(value) {
        if (value === false || value === null || value === undefined) {
            return "—";
        }
        const currency = this.state.data?.currency;
        return new Intl.NumberFormat("es-MX", {
            style: "currency",
            currency: currency?.name || "MXN",
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        }).format(value);
    }

    formatNumber(value) {
        return new Intl.NumberFormat("es-MX").format(value || 0);
    }

    formatRate(value) {
        if (value === false || value === null || value === undefined) {
            return "—";
        }
        return new Intl.NumberFormat("es-MX", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        }).format(value);
    }

    formatHour(value) {
        return `${Number(value || 0)}`.padStart(2, "0");
    }

    formatHours(value) {
        if (value === false || value === null || value === undefined) {
            return "—";
        }
        const sign = value < 0 ? "−" : "";
        const absolute = Math.abs(value);
        let hours = Math.floor(absolute);
        let minutes = Math.round((absolute - hours) * 60);
        if (minutes === 60) {
            hours += 1;
            minutes = 0;
        }
        return `${sign}${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}`;
    }

    trendClass(key) {
        const value = this.state.data?.comparison?.[key];
        if (value === false || value === undefined) {
            return "is-neutral";
        }
        return value >= 0 ? "is-positive" : "is-negative";
    }

    trendText(key) {
        const value = this.state.data?.comparison?.[key];
        if (value === false || value === undefined) {
            return "Sin periodo anterior comparable";
        }
        const arrow = value >= 0 ? "↑" : "↓";
        return `${arrow} ${Math.abs(value).toFixed(1)}% vs. periodo anterior`;
    }

    productivitySourceText(source) {
        if (source === "declared") {
            return "Horas declaradas";
        }
        if (source === "estimated") {
            return "Actividad POS por intervalos";
        }
        if (source === "mixed") {
            return "Horas declaradas con respaldo estimado";
        }
        return "Sin horas disponibles";
    }

    sortedBy(key) {
        return [...(this.state.data?.sellers || [])].sort((left, right) => {
            const a = left[key] === false ? -Infinity : left[key];
            const b = right[key] === false ? -Infinity : right[key];
            return b - a;
        });
    }

    get moneySellers() {
        return this.sortedBy("sales_per_hour");
    }

    get serviceSellers() {
        return this.sortedBy("tickets_per_hour");
    }

    get chartModel() {
        const hourly = this.state.data?.hourly || [];
        const maximum = Math.max(...hourly.map((item) => item.amount), 1);
        const left = 58;
        const top = 20;
        const width = 860;
        const height = 220;
        const points = hourly.map((item, index) => ({
            ...item,
            x: left + (index * width) / 23,
            y: top + height - (Math.max(item.amount, 0) / maximum) * height,
        }));
        const polyline = points.map((point) => `${point.x},${point.y}`).join(" ");
        const area = points.length
            ? `M ${left} ${top + height} L ${polyline.replaceAll(",", " ")} L ${left + width} ${top + height} Z`
            : "";
        const grid = [0, 1, 2, 3, 4].map((index) => ({
            y: top + (height * index) / 4,
            amount: maximum * (1 - index / 4),
        }));
        return { points, polyline, area, grid };
    }

    async openSellerOrders(seller) {
        if (this.state.loading) {
            return;
        }
        const domain = [
            ...this.state.data.order_domain,
            ["origin_cashier_id", "=", seller.id],
            ["lines.qty", ">", 0],
        ];
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: `Ventas de ${seller.name}`,
            res_model: "pos.order",
            views: [[false, "list"], [false, "form"], [false, "pivot"]],
            domain,
        });
    }

    async openReturnOrders(row) {
        if (this.state.loading || !row.order_ids.length) {
            return;
        }
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: `Devoluciones · ${row.name}`,
            res_model: "pos.order",
            views: [[false, "list"], [false, "form"]],
            domain: [["id", "in", row.order_ids]],
        });
    }

    async openHours() {
        await this.action.doAction("pos_origin_cashier_dashboard.action_pos_cashier_daily_hours");
    }
}

registry.category("actions").add(
    "pos_origin_cashier_dashboard.Dashboard",
    OriginCashierDashboard
);
