# -*- coding: utf-8 -*-
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


FINAL_ORDER_STATES = ("paid", "done", "invoiced")
ACTIVITY_GAP_MINUTES = 30
ACTIVITY_LEAD_MINUTES = 5
ACTIVITY_TRAIL_MINUTES = 10
ACTIVITY_MIN_BLOCK_MINUTES = 15


class PosCashierDailyHours(models.Model):
    _name = "pos.cashier.daily.hours"
    _description = "Horas diarias de vendedor POS"
    _order = "date desc, config_id, employee_id"

    date = fields.Date(string="Fecha", required=True, default=fields.Date.context_today, index=True)
    config_id = fields.Many2one(
        "pos.config", string="Sucursal POS", required=True, index=True, ondelete="cascade"
    )
    company_id = fields.Many2one(
        related="config_id.company_id", store=True, readonly=True, index=True
    )
    employee_id = fields.Many2one(
        "hr.employee", string="Vendedor", required=True, index=True, ondelete="cascade"
    )
    manual_hours = fields.Float(
        string="Horas declaradas",
        required=True,
        default=0.0,
        help="Horas oficiales capturadas por el responsable para este vendedor y día.",
    )
    note = fields.Text(string="Nota")

    _sql_constraints = [
        (
            "employee_config_date_unique",
            "unique(employee_id, config_id, date)",
            "Ya existe una captura de horas para este vendedor, sucursal y fecha.",
        ),
    ]

    @api.constrains("manual_hours")
    def _check_manual_hours(self):
        for record in self:
            if record.manual_hours < 0 or record.manual_hours > 24:
                raise ValidationError(_("Las horas declaradas deben estar entre 0 y 24."))

    @api.model
    def _local_utc_bounds(self, start_date, end_date):
        timezone = pytz.timezone(self.env.company.partner_id.tz or self.env.user.tz or "UTC")
        start_local = timezone.localize(datetime.combine(start_date, time.min))
        end_local = timezone.localize(datetime.combine(end_date + timedelta(days=1), time.min))
        return (
            start_local.astimezone(pytz.UTC).replace(tzinfo=None),
            end_local.astimezone(pytz.UTC).replace(tzinfo=None),
            timezone,
        )

    @api.model
    def _parse_filters(self, filters):
        filters = filters or {}
        today = fields.Date.context_today(self)
        start_date = fields.Date.to_date(filters.get("date_from")) if filters.get("date_from") else today.replace(day=1)
        end_date = fields.Date.to_date(filters.get("date_to")) if filters.get("date_to") else today
        if start_date > end_date:
            raise ValidationError(_("La fecha inicial no puede ser posterior a la fecha final."))

        available_configs = self.env["pos.config"].search(
            [("company_id", "in", self.env.companies.ids)], order="name"
        )
        configs = available_configs
        config_id = int(filters.get("config_id") or 0)
        if config_id:
            configs = configs.filtered(lambda config: config.id == config_id)
            if not configs:
                raise AccessError(_("No tiene acceso a la sucursal seleccionada."))

        employee_id = int(filters.get("employee_id") or 0)
        return start_date, end_date, configs, available_configs, employee_id

    @api.model
    def _gross_lines(self, lines):
        gross = 0.0
        for line in lines:
            taxes = line.tax_ids.compute_all(
                line.price_unit,
                currency=line.currency_id,
                quantity=line.qty,
                product=line.product_id,
                partner=line.order_id.partner_id,
            )
            gross += taxes["total_included"]
        return gross

    @api.model
    def _build_period_snapshot(self, orders, timezone, employee_id=False):
        seller_stats = defaultdict(
            lambda: {"net_sales": 0.0, "tickets": 0, "activity": defaultdict(list)}
        )
        return_stats = defaultdict(
            lambda: {"orders": set(), "units": 0.0, "amount": 0.0, "lines": 0}
        )
        hourly = [0.0] * 24
        positive_lines = self.env["pos.order.line"]
        sale_orders = self.env["pos.order"]
        relevant_order_ids = set()
        unattributed_sales = {"tickets": 0, "amount": 0.0}

        for order in orders:
            local_dt = pytz.UTC.localize(order.date_order).astimezone(timezone)
            sale_lines = order.lines.filtered(lambda line: line.qty > 0)
            seller = order.origin_cashier_id
            seller_selected = seller and (not employee_id or seller.id == employee_id)
            if sale_lines and seller_selected:
                amount = sum(sale_lines.mapped("price_subtotal_incl"))
                stats = seller_stats[seller.id]
                stats["employee"] = seller
                stats["net_sales"] += amount
                stats["tickets"] += 1
                stats["activity"][(local_dt.date(), order.config_id.id)].append(local_dt)
                hourly[local_dt.hour] += amount
                positive_lines |= sale_lines
                sale_orders |= order
                relevant_order_ids.add(order.id)
            elif sale_lines and not seller and not employee_id:
                unattributed_sales["tickets"] += 1
                unattributed_sales["amount"] += sum(
                    sale_lines.mapped("price_subtotal_incl")
                )

            for line in order.lines.filtered(lambda item: item.qty < 0):
                original_seller = (
                    line.refunded_orderline_id.order_id.origin_cashier_id
                    if line.refunded_orderline_id
                    else self.env["hr.employee"]
                )
                original_selected = original_seller and (
                    not employee_id or original_seller.id == employee_id
                )
                if original_selected:
                    stats = seller_stats[original_seller.id]
                    stats["employee"] = original_seller
                    stats["net_sales"] += line.price_subtotal_incl
                    hourly[local_dt.hour] += line.price_subtotal_incl
                    key = original_seller.id
                    relevant_order_ids.add(order.id)
                elif not original_seller and not employee_id:
                    key = 0
                else:
                    continue
                returns = return_stats[key]
                returns["employee"] = original_seller or False
                returns["orders"].add(order.id)
                returns["units"] += abs(line.qty)
                returns["amount"] += abs(line.price_subtotal_incl)
                returns["lines"] += 1

        payments = self.env["pos.payment"].search(
            [("pos_order_id", "in", list(relevant_order_ids))]
        ) if relevant_order_ids else self.env["pos.payment"]
        return_rows = []
        for seller_id, stats in return_stats.items():
            employee = stats["employee"]
            return_rows.append(
                {
                    "id": seller_id,
                    "name": employee.name if employee else _("Sin vendedor original"),
                    "avatar_url": (
                        f"/web/image/hr.employee/{seller_id}/avatar_128"
                        if employee
                        else False
                    ),
                    "orders": len(stats["orders"]),
                    "units": stats["units"],
                    "amount": stats["amount"],
                    "lines": stats["lines"],
                    "order_ids": sorted(stats["orders"]),
                    "attributed": bool(employee),
                }
            )
        return_rows.sort(key=lambda row: (row["amount"], row["orders"]), reverse=True)
        return {
            "seller_stats": seller_stats,
            "sale_orders": sale_orders,
            "hourly": hourly,
            "returns": return_rows,
            "unattributed": unattributed_sales,
            "totals": {
                "gross_sales": self._gross_lines(positive_lines),
                "net_sales": sum(
                    stats["net_sales"] for stats in seller_stats.values()
                ),
                "collected": sum(payments.mapped("amount")),
                "tickets": sum(stats["tickets"] for stats in seller_stats.values()),
            },
        }

    @staticmethod
    def _percentage_change(current, previous):
        if not previous:
            return False
        return ((current - previous) / abs(previous)) * 100.0

    @staticmethod
    def _select_productivity_hours(manual_hours, estimated_hours):
        if manual_hours:
            return manual_hours, "declared"
        if estimated_hours:
            return estimated_hours, "estimated"
        return 0.0, "none"

    @staticmethod
    def _activity_interval_summary(activity_datetimes):
        """Return productive POS hours and blocks inferred from real sales.

        Sales separated by at most ACTIVITY_GAP_MINUTES belong to the same
        block. Each block includes a small preparation/closing allowance so a
        single real sale contributes useful activity instead of zero hours.
        """
        ordered_activity = sorted(activity_datetimes)
        if not ordered_activity:
            return 0.0, 0

        maximum_gap = timedelta(minutes=ACTIVITY_GAP_MINUTES)
        allowance = timedelta(
            minutes=ACTIVITY_LEAD_MINUTES + ACTIVITY_TRAIL_MINUTES
        )
        minimum_block = timedelta(minutes=ACTIVITY_MIN_BLOCK_MINUTES)
        total_duration = timedelta()
        block_count = 0
        block_start = ordered_activity[0]
        block_end = ordered_activity[0]

        for activity_datetime in ordered_activity[1:]:
            if activity_datetime - block_end <= maximum_gap:
                block_end = activity_datetime
                continue
            total_duration += max(block_end - block_start + allowance, minimum_block)
            block_count += 1
            block_start = activity_datetime
            block_end = activity_datetime

        total_duration += max(block_end - block_start + allowance, minimum_block)
        block_count += 1
        return total_duration.total_seconds() / 3600.0, block_count

    @api.model
    def _estimated_hours_by_employee(self, orders, timezone):
        activity = defaultdict(lambda: defaultdict(list))
        for order in orders:
            local_dt = pytz.UTC.localize(order.date_order).astimezone(timezone)
            activity[order.origin_cashier_id.id][
                (local_dt.date(), order.config_id.id)
            ].append(local_dt)
        result = defaultdict(float)
        for seller_id, daily_activity in activity.items():
            for activity_datetimes in daily_activity.values():
                interval_hours, _block_count = self._activity_interval_summary(
                    activity_datetimes
                )
                result[seller_id] += interval_hours
        return result

    @api.model
    def get_dashboard_data(self, filters=None):
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("Se requieren permisos de Punto de Venta."))

        start_date, end_date, configs, available_configs, employee_id = self._parse_filters(filters)
        start_utc, end_utc, timezone = self._local_utc_bounds(start_date, end_date)
        base_domain = [
            ("state", "in", FINAL_ORDER_STATES),
            ("date_order", ">=", fields.Datetime.to_string(start_utc)),
            ("date_order", "<", fields.Datetime.to_string(end_utc)),
            ("config_id", "in", configs.ids),
        ]
        all_orders = self.env["pos.order"].search(base_domain, order="date_order, id")
        snapshot = self._build_period_snapshot(all_orders, timezone, employee_id)
        seller_stats = snapshot["seller_stats"]

        hours_domain = [
            ("date", ">=", start_date),
            ("date", "<=", end_date),
            ("config_id", "in", configs.ids),
        ]
        if employee_id:
            hours_domain.append(("employee_id", "=", employee_id))
        manual_records = self.search(hours_domain)
        manual_by_employee = defaultdict(float)
        for record in manual_records:
            manual_by_employee[record.employee_id.id] += record.manual_hours
            if record.employee_id.id not in seller_stats:
                seller_stats[record.employee_id.id]["employee"] = record.employee_id

        sellers = []
        for seller_id, stats in seller_stats.items():
            estimated_hours = 0.0
            activity_blocks = 0
            for activity_datetimes in stats["activity"].values():
                interval_hours, block_count = self._activity_interval_summary(
                    activity_datetimes
                )
                estimated_hours += interval_hours
                activity_blocks += block_count
            manual_hours = manual_by_employee[seller_id]
            difference = manual_hours - estimated_hours
            productivity_hours, productivity_source = self._select_productivity_hours(
                manual_hours, estimated_hours
            )
            sellers.append(
                {
                    "id": seller_id,
                    "name": stats["employee"].name,
                    "avatar_url": f"/web/image/hr.employee/{seller_id}/avatar_128",
                    "net_sales": stats["net_sales"],
                    "tickets": stats["tickets"],
                    "manual_hours": manual_hours,
                    "estimated_hours": estimated_hours,
                    "activity_blocks": activity_blocks,
                    "productivity_hours": productivity_hours,
                    "productivity_source": productivity_source,
                    "hours_difference": difference,
                    "has_manual_hours": bool(manual_hours),
                    "warning": bool(manual_hours) and abs(difference) >= 1.0,
                    "sales_per_hour": (
                        stats["net_sales"] / productivity_hours
                        if productivity_hours
                        else False
                    ),
                    "tickets_per_hour": (
                        stats["tickets"] / productivity_hours
                        if productivity_hours
                        else False
                    ),
                }
            )
        sellers.sort(
            key=lambda seller: (
                seller["sales_per_hour"] is not False,
                seller["sales_per_hour"] or 0.0,
                seller["net_sales"],
            ),
            reverse=True,
        )

        available_employee_ids = set(seller_stats) | set(manual_records.mapped("employee_id").ids)
        employees = self.env["hr.employee"].browse(available_employee_ids).exists().sorted("name")
        currency = self.env.company.currency_id
        total_productivity_hours = sum(
            seller["productivity_hours"] for seller in sellers
        )
        current_productivity_source = "none"
        if total_productivity_hours:
            sources = {
                seller["productivity_source"]
                for seller in sellers
                if seller["productivity_source"] != "none"
            }
            current_productivity_source = sources.pop() if len(sources) == 1 else "mixed"
        period_length = (end_date - start_date).days + 1
        previous_end = start_date - timedelta(days=1)
        previous_start = previous_end - timedelta(days=period_length - 1)
        previous_start_utc, previous_end_utc, _previous_timezone = self._local_utc_bounds(
            previous_start, previous_end
        )
        previous_domain = [
            ("state", "in", FINAL_ORDER_STATES),
            ("date_order", ">=", fields.Datetime.to_string(previous_start_utc)),
            ("date_order", "<", fields.Datetime.to_string(previous_end_utc)),
            ("config_id", "in", configs.ids),
        ]
        previous_orders = self.env["pos.order"].search(previous_domain)
        previous_snapshot = self._build_period_snapshot(
            previous_orders, timezone, employee_id
        )
        previous_totals = previous_snapshot["totals"]
        previous_hours_domain = [
            ("date", ">=", previous_start),
            ("date", "<=", previous_end),
            ("config_id", "in", configs.ids),
        ]
        if employee_id:
            previous_hours_domain.append(("employee_id", "=", employee_id))
        previous_manual_by_employee = defaultdict(float)
        for record in self.search(previous_hours_domain):
            previous_manual_by_employee[record.employee_id.id] += record.manual_hours
        previous_estimated_by_employee = self._estimated_hours_by_employee(
            previous_snapshot["sale_orders"], timezone
        )
        previous_seller_ids = set(previous_snapshot["seller_stats"]) | set(
            previous_manual_by_employee
        )
        previous_productivity_hours = sum(
            self._select_productivity_hours(
                previous_manual_by_employee[seller_id],
                previous_estimated_by_employee[seller_id],
            )[0]
            for seller_id in previous_seller_ids
        )
        previous_sales_per_hour = (
            previous_totals["net_sales"] / previous_productivity_hours
            if previous_productivity_hours
            else False
        )
        previous_tickets_per_hour = (
            previous_totals["tickets"] / previous_productivity_hours
            if previous_productivity_hours
            else False
        )
        current_totals = {
            **snapshot["totals"],
            "sales_per_hour": (
                snapshot["totals"]["net_sales"] / total_productivity_hours
                if total_productivity_hours
                else False
            ),
            "tickets_per_hour": (
                snapshot["totals"]["tickets"] / total_productivity_hours
                if total_productivity_hours
                else False
            ),
        }
        previous_totals["sales_per_hour"] = previous_sales_per_hour
        previous_totals["tickets_per_hour"] = previous_tickets_per_hour
        return {
            "filters": {
                "date_from": fields.Date.to_string(start_date),
                "date_to": fields.Date.to_string(end_date),
                "config_id": config_id if (config_id := int((filters or {}).get("config_id") or 0)) else False,
                "employee_id": employee_id or False,
            },
            "options": {
                "configs": [
                    {"id": config.id, "name": config.name} for config in available_configs
                ],
                "employees": [{"id": employee.id, "name": employee.name} for employee in employees],
            },
            "currency": {
                "id": currency.id,
                "name": currency.name,
                "symbol": currency.symbol,
                "position": currency.position,
            },
            "kpis": current_totals,
            "productivity_source": current_productivity_source,
            "activity_policy": {
                "gap_minutes": ACTIVITY_GAP_MINUTES,
                "lead_minutes": ACTIVITY_LEAD_MINUTES,
                "trail_minutes": ACTIVITY_TRAIL_MINUTES,
                "minimum_block_minutes": ACTIVITY_MIN_BLOCK_MINUTES,
            },
            "comparison": {
                key: self._percentage_change(value, previous_totals[key])
                for key, value in current_totals.items()
                if value is not False
            },
            "hourly": [
                {"hour": hour, "amount": amount}
                for hour, amount in enumerate(snapshot["hourly"])
            ],
            "sellers": sellers,
            "returns": snapshot["returns"],
            "unattributed": snapshot["unattributed"],
            "can_manage_hours": self.env.user.has_group("point_of_sale.group_pos_manager"),
            "order_domain": [
                ["state", "in", list(FINAL_ORDER_STATES)],
                ["date_order", ">=", fields.Datetime.to_string(start_utc)],
                ["date_order", "<", fields.Datetime.to_string(end_utc)],
                ["config_id", "in", configs.ids],
            ],
        }
