from collections import defaultdict
from datetime import datetime, time, timedelta

import psycopg2
import pytz

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_is_zero

from odoo.addons.hr_zk_adms.models.hr_attendance import (
    _format_ampm_time,
    _format_duration_hhmm,
    _format_duration_human,
    _format_spanish_date,
    _to_local_dt,
)


_SHORT_WEEKDAYS = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
_SHORT_MONTHS = ("", "ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _format_short_spanish_date(dt):
    if not dt:
        return ""
    return f"{_SHORT_WEEKDAYS[dt.weekday()]} {dt.day} {_SHORT_MONTHS[dt.month]}"


def _is_full_day_res_leave(rl, cur_date, tz_name):
    """Indica si un resource.calendar.leaves abarca el día calendario local completo."""
    start_loc = _to_local_dt(rl.date_from, tz_name)
    end_loc = _to_local_dt(rl.date_to, tz_name)
    covers_start = start_loc.date() < cur_date or (start_loc.hour == 0 and start_loc.minute <= 30)
    covers_end = end_loc.date() > cur_date or (end_loc.hour == 23 and end_loc.minute >= 30)
    return covers_start and covers_end


def _get_payroll_tz_name(env, emp=None):
    for candidate in (
        emp.tz if emp else None,
        env.user.tz,
        env.company.partner_id.tz if env.company and env.company.partner_id else None,
    ):
        if candidate and candidate != "UTC":
            return candidate
    return "America/Mexico_City"


def _current_week_bounds(env, weeks_ago=0):
    tz_name = _get_payroll_tz_name(env)
    today_local = pytz.utc.localize(fields.Datetime.now()).astimezone(pytz.timezone(tz_name)).date()
    monday = today_local - timedelta(days=today_local.weekday() + weeks_ago * 7)
    sunday = monday + timedelta(days=6)
    return monday, sunday


def _float_hour_to_local_dt(work_date, float_hour, tz):
    hour = int(float_hour)
    minute = int(round((float_hour - hour) * 60))
    if minute >= 60:
        hour += 1
        minute -= 60
    if hour >= 24:
        return tz.localize(datetime.combine(work_date + timedelta(days=1), time(hour - 24, minute)))
    return tz.localize(datetime.combine(work_date, time(hour, minute)))


def _format_float_ampm(float_hour):
    hour = int(float_hour) % 24
    minute = int(round((float_hour - int(float_hour)) * 60))
    if minute >= 60:
        hour = (hour + 1) % 24
        minute -= 60
    suffix = "am" if hour < 12 else "pm"
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}"


class HrPagoEmpleado(models.Model):
    _name = "hr.pago.empleado"
    _description = "Recibo de Nómina por Horas"
    _inherit = ["mail.thread"]
    _order = "date_from desc, fecha desc, id desc"
    _sql_constraints = [
        (
            "check_date_range",
            "CHECK(date_to >= date_from)",
            "La fecha fin debe ser igual o posterior a la fecha inicio.",
        ),
    ]

    def init(self):
        super().init()
        cr = self.env.cr
        cr.execute("SELECT 1 FROM pg_extension WHERE extname = 'btree_gist'")
        if not cr.fetchone():
            cr.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        cr.execute("""
            SELECT 1
            FROM pg_constraint
            WHERE conname = 'hr_pago_empleado_no_overlap_paid'
              AND conrelid = 'hr_pago_empleado'::regclass
        """)
        if not cr.fetchone():
            cr.execute("""
                ALTER TABLE hr_pago_empleado
                ADD CONSTRAINT hr_pago_empleado_no_overlap_paid
                EXCLUDE USING gist (
                    employee_id WITH =,
                    company_id WITH =,
                    daterange(date_from, date_to, '[]') WITH &&
                )
                WHERE (estado = 'pagado')
            """)

    name = fields.Char(
        string="Folio",
        required=True,
        copy=False,
        readonly=True,
        default="Nuevo",
    )
    semana_id = fields.Many2one(
        "hr.nomina.semana",
        string="Semana",
        ondelete="set null",
        index=True,
        copy=False,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Moneda",
        related="company_id.currency_id",
        readonly=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Contacto en Saldos",
        compute="_compute_partner_id",
        store=False,
    )
    date_from = fields.Date(
        string="Desde",
        required=True,
        default=lambda self: _current_week_bounds(self.env, 0)[0],
        tracking=True,
    )
    date_to = fields.Date(
        string="Hasta",
        required=True,
        default=lambda self: _current_week_bounds(self.env, 0)[1],
        tracking=True,
    )
    periodo_label = fields.Char(
        string="Periodo",
        compute="_compute_periodo_label",
    )
    fecha = fields.Date(
        string="Fecha de Pago",
        required=True,
        default=fields.Date.context_today,
    )
    pago_por_horas = fields.Monetary(
        string="Pago por Hora",
        currency_field="currency_id",
        tracking=True,
    )
    late_rule_id = fields.Many2one(
        "hr.retardo.regla",
        string="Regla de retardos",
        help="Regla aplicada al calcular retardos y salidas tempranas de este recibo.",
    )
    estado = fields.Selection(
        selection=[
            ("borrador", "Borrador"),
            ("pagado", "Pagado"),
            ("cancelado", "Cancelado"),
        ],
        string="Estado",
        default="borrador",
        readonly=True,
        tracking=True,
    )
    observaciones = fields.Text(string="Observaciones")

    line_ids = fields.One2many(
        "hr.pago.empleado.linea",
        "pago_id",
        string="Detalle de asistencia y retardos",
        copy=False,
    )
    abono_ids = fields.One2many(
        "hr.pago.empleado.abono",
        "pago_id",
        string="Abonos a préstamos / piezas",
        copy=False,
    )
    ajuste_ids = fields.One2many(
        "hr.pago.empleado.ajuste",
        "pago_id",
        string="Otros bonos / deducciones",
        copy=False,
    )
    festivo_decision_ids = fields.One2many(
        "hr.nomina.semana.festivo",
        "pago_id",
        string="Festivos confirmados (recibo)",
    )

    horas_programadas = fields.Float(
        string="Horas Programadas",
        digits=(16, 2),
        compute="_compute_totals",
        store=True,
    )
    horas_trabajadas = fields.Float(
        string="Horas Pagables",
        digits=(16, 2),
        compute="_compute_totals",
        store=True,
    )
    horas_trabajadas_hhmm = fields.Char(
        string="Horas Pagables (hh:mm)",
        compute="_compute_hours_labels",
    )
    horas_descuento_retardo = fields.Float(
        string="Horas Descontadas (Retardos ≥35m)",
        digits=(16, 2),
        compute="_compute_totals",
        store=True,
    )
    subtotal_horas = fields.Monetary(
        string="Subtotal Horas",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    incluir_prima_vacacional = fields.Boolean(
        string="Incluir prima vacacional",
        default=False,
        tracking=True,
        help="Al activarse, agrega la prima vacacional como percepción extra sobre los días de vacaciones incluidos en este recibo.",
    )
    prima_vacacional_pct = fields.Float(
        string="% Prima vacacional",
        digits=(16, 2),
        default=25.0,
    )
    subtotal_vacaciones = fields.Monetary(
        string="Subtotal Vacaciones",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_prima_vacacional = fields.Monetary(
        string="Prima Vacacional",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    vacation_count = fields.Integer(
        string="Turnos de vacaciones",
        compute="_compute_totals",
        store=True,
    )
    holiday_count = fields.Integer(
        string="Turnos festivos",
        compute="_compute_totals",
        store=True,
    )
    total_percepciones = fields.Monetary(
        string="Bonos / Percepciones",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_retardos = fields.Monetary(
        string="Descuento Retardos",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_abonos_cuenta = fields.Monetary(
        string="Abonos Préstamos / Piezas",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_otras_deducciones = fields.Monetary(
        string="Otras Deducciones",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_neto = fields.Monetary(
        string="Neto a Pagar",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    missing_out_count = fields.Integer(
        string="Días sin salida",
        compute="_compute_totals",
        store=True,
    )
    projected_count = fields.Integer(
        string="Turnos proyectados",
        compute="_compute_totals",
        store=True,
    )
    continuous_count = fields.Integer(
        string="Jornadas corridas",
        compute="_compute_totals",
        store=True,
    )
    projected_diff_count = fields.Integer(
        string="Diferencias en salidas proyectadas",
        compute="_compute_projected_diff_count",
    )
    retardo_count = fields.Integer(
        string="Retardos",
        compute="_compute_totals",
        store=True,
    )
    falta_count = fields.Integer(
        string="Faltas",
        compute="_compute_totals",
        store=True,
    )
    ack_missing_out = fields.Boolean(
        string="Confirmar aunque haya checadas sin salida",
        default=False,
        copy=False,
    )

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise ValidationError(_("La fecha 'Hasta' no puede ser anterior a 'Desde'."))

    @api.depends("employee_id")
    def _compute_partner_id(self):
        for rec in self:
            rec.partner_id = rec.employee_id._get_account_partner() if rec.employee_id else False

    @api.depends("date_from", "date_to")
    def _compute_periodo_label(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                rec.periodo_label = f"{_format_spanish_date(rec.date_from)} — {_format_spanish_date(rec.date_to)}"
            else:
                rec.periodo_label = ""

    @api.depends("horas_trabajadas")
    def _compute_hours_labels(self):
        for rec in self:
            rec.horas_trabajadas_hhmm = _format_duration_hhmm(rec.horas_trabajadas)

    @api.depends(
        "pago_por_horas",
        "incluir_prima_vacacional",
        "prima_vacacional_pct",
        "line_ids.horas_programadas",
        "line_ids.horas_pagables",
        "line_ids.descuento_calculado",
        "line_ids.descuento_final",
        "line_ids.hours_to_deduct",
        "line_ids.penalty_type",
        "line_ids.is_projected",
        "line_ids.is_continuous",
        "line_ids.ajuste_retardo",
        "line_ids.status",
        "line_ids.minutos_retardo",
        "abono_ids.amount",
        "ajuste_ids.tipo",
        "ajuste_ids.monto",
    )
    def _compute_totals(self):
        for rec in self:
            round_fn = rec.currency_id.round if rec.currency_id else (lambda v: round(v, 2))
            hrs_prog = sum(rec.line_ids.mapped("horas_programadas"))
            hrs_pag = sum(rec.line_ids.mapped("horas_pagables"))
            hrs_desc_ret = sum(
                l.hours_to_deduct
                for l in rec.line_ids
                if l.penalty_type == "deduct_hour" and l.ajuste_retardo == "normal"
            )
            subtotal = round_fn(hrs_pag * (rec.pago_por_horas or 0.0))
            subtotal_vac = round_fn(sum(
                l.horas_pagables * (rec.pago_por_horas or 0.0)
                for l in rec.line_ids
                if l.status == "vacation"
            ))
            prima_vac = round_fn(
                subtotal_vac * ((rec.prima_vacacional_pct or 0.0) / 100.0)
                if rec.incluir_prima_vacacional
                else 0.0
            )
            percepciones = round_fn(sum(a.monto for a in rec.ajuste_ids if a.tipo == "percepcion"))
            otras_ded = round_fn(sum(a.monto for a in rec.ajuste_ids if a.tipo == "deduccion"))
            retardos = round_fn(sum(rec.line_ids.mapped("descuento_final")))
            abonos = round_fn(sum(rec.abono_ids.mapped("amount")))
            rec.horas_programadas = hrs_prog
            rec.horas_trabajadas = hrs_pag
            rec.horas_descuento_retardo = hrs_desc_ret
            rec.subtotal_horas = subtotal
            rec.subtotal_vacaciones = subtotal_vac
            rec.total_prima_vacacional = prima_vac
            rec.total_percepciones = percepciones
            rec.total_otras_deducciones = otras_ded
            rec.total_retardos = retardos
            rec.total_abonos_cuenta = abonos
            rec.total_neto = round_fn(subtotal + percepciones + prima_vac - retardos - abonos - otras_ded)
            rec.missing_out_count = len(rec.line_ids.filtered(lambda l: l.status == "missing_out"))
            rec.projected_count = len(rec.line_ids.filtered(lambda l: l.is_projected))
            rec.continuous_count = len(rec.line_ids.filtered(lambda l: l.is_continuous))
            rec.vacation_count = len(rec.line_ids.filtered(lambda l: l.status == "vacation"))
            rec.holiday_count = len(rec.line_ids.filtered(lambda l: l.status == "holiday"))
            rec.falta_count = len(rec.line_ids.filtered(lambda l: l.status == "falta"))
            rec.retardo_count = len(rec.line_ids.filtered(lambda l: l.penalty_type != "tolerance" or l.descuento_calculado > 0))

    @api.depends(
        "line_ids.is_projected",
        "line_ids.attendance_id.check_out",
        "line_ids.attendance_id.zk_incomplete_checkout",
    )
    def _compute_projected_diff_count(self):
        for rec in self:
            rec.projected_diff_count = len(rec.line_ids.filtered(lambda l: bool(l.projected_diff_alert)))

    @api.onchange("employee_id")
    def _onchange_employee_id(self):
        for rec in self:
            if rec.employee_id:
                rec.pago_por_horas = rec.employee_id.pago_por_horas
                rec.late_rule_id = rec.employee_id.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(
                    rec.company_id or self.env.company
                )
                new_partner = rec.employee_id._get_account_partner()
                incompatible = rec.abono_ids.filtered(
                    lambda a: not a.account_id
                    or a.account_id.partner_id != new_partner
                    or (rec.company_id and a.account_id.company_id != rec.company_id)
                )
                if incompatible:
                    rec.abono_ids -= incompatible
            else:
                if rec.abono_ids:
                    rec.abono_ids = [(5, 0, 0)]

    _PAID_IMMUTABLE_FIELDS = {
        "employee_id",
        "company_id",
        "date_from",
        "date_to",
        "fecha",
        "pago_por_horas",
        "late_rule_id",
        "incluir_prima_vacacional",
        "prima_vacacional_pct",
        "line_ids",
        "abono_ids",
        "ajuste_ids",
        "estado",
    }

    def write(self, vals):
        if not self.env.context.get("allow_nomina_confirm"):
            touched_immutable = self._PAID_IMMUTABLE_FIELDS.intersection(vals.keys())
            if touched_immutable:
                for rec in self:
                    if rec.estado == "pagado":
                        raise UserError(_(
                            "No puedes modificar un recibo de nómina ya pagado (%s).",
                            rec.name,
                        ))
                    if rec.estado == "cancelado":
                        raise UserError(_(
                            "No puedes modificar un recibo de nómina cancelado (%s).",
                            rec.name,
                        ))
        if "employee_id" in vals or "company_id" in vals:
            for rec in self:
                if rec.estado != "borrador" or not rec.abono_ids:
                    continue
                new_emp = self.env["hr.employee"].browse(vals["employee_id"]) if "employee_id" in vals else rec.employee_id
                new_company = self.env["res.company"].browse(vals["company_id"]) if "company_id" in vals else rec.company_id
                new_partner = new_emp._get_account_partner() if new_emp else False
                new_currency = new_company.currency_id if new_company else rec.currency_id
                incompatible = rec.abono_ids.filtered(
                    lambda a: not a.account_id
                    or not new_partner
                    or a.account_id.partner_id != new_partner
                    or a.account_id.company_id != new_company
                    or a.account_id.currency_id != new_currency
                )
                if incompatible:
                    incompatible.unlink()
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if not vals.get("name") or vals.get("name") == "Nuevo":
                vals["name"] = seq.next_by_code("hr.pago.empleado") or "NOM-NUEVO"
            if vals.get("employee_id") and not vals.get("late_rule_id"):
                emp = self.env["hr.employee"].browse(vals["employee_id"])
                company = self.env["res.company"].browse(vals["company_id"]) if vals.get("company_id") else emp.company_id or self.env.company
                default_rule = emp.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(company)
                if default_rule:
                    vals["late_rule_id"] = default_rule.id
            if vals.get("employee_id") and "pago_por_horas" not in vals:
                emp = self.env["hr.employee"].browse(vals["employee_id"])
                vals["pago_por_horas"] = emp.pago_por_horas
        return super().create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.estado == "pagado":
                raise UserError(_("No puedes eliminar un recibo de nómina ya pagado (%s).", rec.name))
        return super().unlink()

    def action_set_this_week(self):
        date_from, date_to = _current_week_bounds(self.env, 0)
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Solo puedes cambiar el periodo en estado Borrador."))
            rec.write({"date_from": date_from, "date_to": date_to})
            rec.action_calculate()

    def action_set_last_week(self):
        date_from, date_to = _current_week_bounds(self.env, 1)
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Solo puedes cambiar el periodo en estado Borrador."))
            rec.write({"date_from": date_from, "date_to": date_to})
            rec.action_calculate()

    def _get_calendar_day_slots(self, calendar, work_date, tz, rule=None):
        """Obtiene los turnos de un calendario para `work_date`, aplicando override diario de `rule`."""
        if not calendar:
            return []
        dayofweek = str(work_date.weekday())
        cal_lines = calendar.attendance_ids.filtered(
            lambda l: l.dayofweek == dayofweek and l.day_period != "lunch"
        ).sorted("hour_from")
        if calendar.two_weeks_calendar:
            week_type = str(self.env["resource.calendar.attendance"].get_week_type(work_date))
            cal_lines = cal_lines.filtered(lambda l: not l.week_type or l.week_type == week_type)
        slots = []
        for idx, line in enumerate(cal_lines):
            start_dt = _float_hour_to_local_dt(work_date, line.hour_from, tz)
            end_dt = _float_hour_to_local_dt(work_date, line.hour_to, tz)
            if end_dt <= start_dt:
                continue
            real_hours = (end_dt - start_dt).total_seconds() / 3600.0
            slots.append({
                "index": idx,
                "start": start_dt,
                "end": end_dt,
                "hours": real_hours,
                "real_hours": real_hours,
                "day_period": line.day_period,
                "label": f"{_format_float_ampm(line.hour_from)} – {_format_float_ampm(line.hour_to)}",
                "calendar_name": calendar.name,
            })
        if slots and rule:
            override_hours = rule.get_day_override_hours(work_date)
            if override_hours > 0:
                if len(slots) == 1:
                    slots[0]["hours"] = override_hours
                else:
                    total_real = sum(s["real_hours"] for s in slots)
                    slots[-1]["hours"] = max(slots[-1]["real_hours"] + (override_hours - total_real), 0.0)
        return slots

    def _get_contract_calendar_avg_day_hours(self, contract_cal, rule=None):
        """Calcula el promedio diario de horas del horario contratado (aplicando reglas de día)."""
        if not contract_cal:
            return 0.0
        ref_monday = datetime(2026, 12, 14).date()
        tz = pytz.timezone(contract_cal.tz or "America/Mexico_City")
        daily_totals = []
        for dow in range(7):
            d = ref_monday + timedelta(days=dow)
            d_slots = self._get_calendar_day_slots(contract_cal, d, tz, rule=rule)
            if d_slots:
                daily_totals.append(sum(s["hours"] for s in d_slots))
        if not daily_totals:
            return 0.0
        return round(sum(daily_totals) / len(daily_totals), 2)

    def _get_day_slots(self, employee, work_date, tz, rule=None):
        calendar = employee._get_calendar_for_date(work_date)
        if not calendar:
            return calendar, []
        return calendar, self._get_calendar_day_slots(calendar, work_date, tz, rule=rule)

    def _match_day_attendances(self, slots, day_atts, tz):
        """Empareja checadas del día con los turnos programados."""
        if not slots:
            return [], list(day_atts)
        if not day_atts:
            return [(slot, None) for slot in slots], []

        available_slots = list(range(len(slots)))
        matched_slot_to_att = {}
        extra_atts = []
        for att in day_atts:
            att_in = pytz.utc.localize(att.check_in).astimezone(tz)
            att_out = (
                pytz.utc.localize(att.check_out).astimezone(tz)
                if att.check_out and not att.zk_incomplete_checkout
                else att_in + timedelta(minutes=1)
            )
            best_idx = None
            best_score = None
            for s_idx in available_slots:
                slot = slots[s_idx]
                overlap_start = max(att_in, slot["start"])
                overlap_end = min(att_out, slot["end"])
                overlap = max((overlap_end - overlap_start).total_seconds(), 0.0)
                dist = abs((att_in - slot["start"]).total_seconds())
                score = (overlap, -dist)
                if best_score is None or score > best_score:
                    best_score = score
                    best_idx = s_idx
            if best_idx is not None:
                matched_slot_to_att[best_idx] = att
                available_slots.remove(best_idx)
            else:
                extra_atts.append(att)

        pairs = [(slots[i], matched_slot_to_att.get(i)) for i in range(len(slots))]
        return pairs, extra_atts

    def _get_confirmable_holidays(self):
        self.ensure_one()
        if not self.date_from or not self.date_to:
            return self.env["resource.calendar.leaves"]
        tz_name = _get_payroll_tz_name(self.env, self.employee_id)
        tz = pytz.timezone(tz_name)
        holiday_start_utc = tz.localize(datetime.combine(self.date_from, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        holiday_end_utc = tz.localize(datetime.combine(self.date_to, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        candidates = self.env["resource.calendar.leaves"].sudo().search([
            ("holiday_id", "=", False),
            ("resource_id", "=", False),
            ("festivo_modo_nomina", "in", ("confirmar", "manual")),
            ("date_from", "<=", holiday_end_utc),
            ("date_to", ">=", holiday_start_utc),
            "|", ("company_id", "=", False), ("company_id", "=", self.company_id.id),
        ], order="date_from asc, id asc")
        matched = self.env["resource.calendar.leaves"]
        for rl in candidates:
            rl_start_local = _to_local_dt(rl.date_from, tz_name).date()
            rl_end_local = _to_local_dt(rl.date_to, tz_name).date()
            if rl_start_local <= self.date_to and rl_end_local >= self.date_from:
                matched |= rl
        return matched

    def action_calculate_ui(self):
        """Versión para botón de interfaz: solicita confirmar festivos pendientes antes de calcular."""
        if len(self) == 1 and self.estado == "borrador" and not self.env.context.get("skip_holiday_confirm"):
            confirmable = self._get_confirmable_holidays()
            decided_ids = set(self.festivo_decision_ids.mapped("leave_id").ids)
            if self.semana_id:
                decided_ids |= set(self.semana_id.festivo_decision_ids.mapped("leave_id").ids)
            pending = confirmable.filtered(lambda rl: rl.id not in decided_ids)
            if pending:
                if self.semana_id:
                    return self.semana_id._open_confirm_festivos_wizard(pending, pago=self)
                tz_name = _get_payroll_tz_name(self.env, self.employee_id)
                existing = {d.leave_id.id: d.modo_aplicado for d in self.festivo_decision_ids}
                line_vals = []
                for rl in pending:
                    rl_date = _to_local_dt(rl.date_from, tz_name).date()
                    line_vals.append((0, 0, {
                        "leave_id": rl.id,
                        "holiday_date": rl_date,
                        "holiday_name": rl.name or _("Día festivo"),
                        "modo_aplicado": existing.get(rl.id, "completo"),
                    }))
                wiz = self.env["hr.nomina.confirmar.festivo.wizard"].create({
                    "pago_id": self.id,
                    "line_ids": line_vals,
                })
                return {
                    "type": "ir.actions.act_window",
                    "name": _("Confirmar días festivos"),
                    "res_model": "hr.nomina.confirmar.festivo.wizard",
                    "res_id": wiz.id,
                    "view_mode": "form",
                    "target": "new",
                }
        return self.action_calculate()

    def action_calculate(self):
        """Recalcula las líneas de asistencia y retardos desde hr.attendance según el horario del empleado."""
        Attendance = self.env["hr.attendance"].sudo()
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Solo se puede recalcular una nómina en estado Borrador."))
            if not rec.employee_id:
                continue

            emp = rec.employee_id
            rule = rec.late_rule_id or emp.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(rec.company_id)
            if rule and rec.late_rule_id != rule:
                rec.late_rule_id = rule

            # Conserva justificaciones manuales previas al recalcular el mismo periodo
            saved_overrides = {}
            for old_line in rec.line_ids:
                if old_line.ajuste_retardo != "normal" or old_line.motivo_ajuste:
                    key = (old_line.attendance_id.id or 0, old_line.work_date, old_line.slot_index)
                    saved_overrides[key] = {
                        "ajuste_retardo": old_line.ajuste_retardo,
                        "monto_descuento_personalizado": old_line.monto_descuento_personalizado,
                        "motivo_ajuste": old_line.motivo_ajuste,
                    }

            tz_name = _get_payroll_tz_name(self.env, emp)
            tz = pytz.timezone(tz_name)
            now_local = pytz.utc.localize(fields.Datetime.now()).astimezone(tz)
            today_local = now_local.date()

            search_start = datetime.combine(rec.date_from - timedelta(days=1), time.min)
            search_end = datetime.combine(rec.date_to + timedelta(days=1), time.max)
            atts = Attendance.search([
                ("employee_id", "=", emp.id),
                ("check_in", ">=", search_start),
                ("check_in", "<=", search_end),
            ], order="check_in asc, id asc")

            atts_by_date = defaultdict(list)
            for att in atts:
                local_in = _to_local_dt(att.check_in, tz_name)
                local_date = local_in.date()
                if rec.date_from <= local_date <= rec.date_to:
                    atts_by_date[local_date].append(att)

            # Vacaciones aprobadas (LFT) en Tiempo personal de Odoo
            Leave = self.env["hr.leave"].sudo()
            vac_leaves = Leave.search([
                ("employee_id", "=", emp.id),
                ("state", "=", "validate"),
                ("holiday_status_id.es_vacaciones_lft", "=", True),
                ("request_date_from", "<=", rec.date_to),
                ("request_date_to", ">=", rec.date_from),
            ], order="request_date_from asc, id asc")
            full_vac_by_date = {}
            half_vacs_by_date = defaultdict(dict)
            for lv in vac_leaves:
                d_cur = max(lv.request_date_from, rec.date_from)
                d_end = min(lv.request_date_to, rec.date_to)
                if lv.request_unit_half:
                    period = lv.request_date_from_period or "am"
                    while d_cur <= d_end:
                        half_vacs_by_date[d_cur][period] = lv
                        d_cur += timedelta(days=1)
                else:
                    while d_cur <= d_end:
                        full_vac_by_date[d_cur] = lv
                        d_cur += timedelta(days=1)

            if vac_leaves:
                vac_rule = emp.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(rec.company_id)
                prima_leaves = vac_leaves.filtered(lambda l: l.incluir_prima_vacacional)
                if prima_leaves:
                    rec.incluir_prima_vacacional = True
                    rec.prima_vacacional_pct = prima_leaves[0].prima_vacacional_pct or (
                        vac_rule.prima_vacacional_pct if vac_rule else 25.0
                    )
                elif vac_rule and not rec.prima_vacacional_pct:
                    rec.prima_vacacional_pct = vac_rule.prima_vacacional_pct

            # Días festivos oficiales / de empresa en resource.calendar.leaves (sin holiday_id)
            holiday_start_utc = tz.localize(datetime.combine(rec.date_from, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
            holiday_end_utc = tz.localize(datetime.combine(rec.date_to, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
            res_leaves = self.env["resource.calendar.leaves"].sudo().search([
                ("holiday_id", "=", False),
                ("date_from", "<=", holiday_end_utc),
                ("date_to", ">=", holiday_start_utc),
                "|", ("company_id", "=", False), ("company_id", "=", rec.company_id.id),
                "|", ("resource_id", "=", False), ("resource_id", "=", emp.resource_id.id if emp.resource_id else 0),
            ], order="date_from asc, id asc")

            decision_by_leave = {}
            if rec.semana_id:
                for d in rec.semana_id.festivo_decision_ids:
                    decision_by_leave[d.leave_id.id] = d.modo_aplicado
            for d in rec.festivo_decision_ids:
                decision_by_leave[d.leave_id.id] = d.modo_aplicado

            new_lines = []
            art89_cache = {}
            cur_date = rec.date_from
            while cur_date <= rec.date_to:
                calendar, slots = rec._get_day_slots(emp, cur_date, tz, rule=rule)
                day_atts = atts_by_date.get(cur_date, [])
                is_weekend = cur_date.weekday() >= 5

                day_holiday = False
                day_holiday_mode = False
                global_holiday = False
                global_holiday_mode = False
                slot_holidays_by_idx = {}
                for rl in res_leaves:
                    if rl.calendar_id and calendar and rl.calendar_id != calendar:
                        continue
                    rl_start_loc = _to_local_dt(rl.date_from, tz_name)
                    rl_end_loc = _to_local_dt(rl.date_to, tz_name)
                    rl_start_local = rl_start_loc.date()
                    rl_end_local = rl_end_loc.date()
                    if not (rl_start_local <= cur_date <= rl_end_local):
                        continue
                    if not _is_full_day_res_leave(rl, cur_date, tz_name):
                        for sl in slots:
                            if rl_start_loc < sl["end"] and rl_end_loc > sl["start"]:
                                slot_holidays_by_idx[sl["index"]] = rl
                        continue
                    if rl.resource_id:
                        day_holiday = rl
                        day_holiday_mode = "individual"
                        break
                    if not global_holiday:
                        dec = decision_by_leave.get(rl.id)
                        if dec == "ninguno":
                            continue
                        cfg_mode = rl.festivo_modo_nomina or "contrato"
                        if cfg_mode == "contrato":
                            eff_mode = "contrato"
                        else:
                            eff_mode = dec if dec in ("completo", "contrato") else "contrato"
                        global_holiday = rl
                        global_holiday_mode = eff_mode
                if not day_holiday and global_holiday:
                    day_holiday = global_holiday
                    day_holiday_mode = global_holiday_mode

                has_partial_override = bool(slot_holidays_by_idx or half_vacs_by_date.get(cur_date))
                if slots and not day_atts and day_holiday and not has_partial_override:
                    contract_cal = emp._get_contract_calendar()
                    contract_slots = (
                        rec._get_calendar_day_slots(contract_cal, cur_date, tz, rule=rule)
                        if contract_cal
                        else []
                    )
                    if day_holiday.resource_id:
                        holiday_slots = contract_slots or slots
                        regla_txt = day_holiday.name or _("Día festivo pagado")
                    elif day_holiday_mode == "completo":
                        holiday_slots = slots
                        regla_txt = _("%s (día completo)", day_holiday.name or _("Día festivo"))
                    else:
                        holiday_slots = contract_slots
                        regla_txt = _("%s (horario contratado)", day_holiday.name or _("Día festivo"))
                    if holiday_slots:
                        for slot in holiday_slots:
                            new_lines.append({
                                "pago_id": rec.id,
                                "work_date": cur_date,
                                "day_label": _format_spanish_date(cur_date),
                                "slot_index": slot["index"],
                                "slot_label": slot["label"],
                                "calendar_name": slot["calendar_name"],
                                "check_in_label": _("Festivo"),
                                "check_out_label": "",
                                "horas_programadas": slot["hours"],
                                "horas_descontadas_salida": 0.0,
                                "horas_pagables": slot["hours"],
                                "minutos_retardo": 0,
                                "minutos_salida_temprana": 0,
                                "penalty_type": "tolerance",
                                "fixed_penalty_amount": 0.0,
                                "hours_to_deduct": 0.0,
                                "is_projected": False,
                                "projected_end_dt": False,
                                "status": "holiday",
                                "regla_aplicada": regla_txt,
                                "observaciones": day_holiday.name or _("Día festivo pagado"),
                            })
                        cur_date += timedelta(days=1)
                        continue
                    elif day_holiday_mode == "contrato" and contract_cal:
                        fallback_h = rec._get_contract_calendar_avg_day_hours(contract_cal, rule=rule)
                        if fallback_h > 0:
                            new_lines.append({
                                "pago_id": rec.id,
                                "work_date": cur_date,
                                "day_label": _format_spanish_date(cur_date),
                                "slot_index": 0,
                                "slot_label": _("Contrato (%.2f h)", fallback_h),
                                "calendar_name": contract_cal.name if contract_cal else slots[0]["calendar_name"],
                                "check_in_label": _("Festivo"),
                                "check_out_label": "",
                                "horas_programadas": fallback_h,
                                "horas_descontadas_salida": 0.0,
                                "horas_pagables": fallback_h,
                                "minutos_retardo": 0,
                                "minutos_salida_temprana": 0,
                                "penalty_type": "tolerance",
                                "fixed_penalty_amount": 0.0,
                                "hours_to_deduct": 0.0,
                                "percent_of_day": 0.0,
                                "day_total_hours": fallback_h,
                                "is_projected": False,
                                "projected_end_dt": False,
                                "status": "holiday",
                                "regla_aplicada": regla_txt,
                                "observaciones": day_holiday.name or _("Día festivo pagado"),
                            })
                            cur_date += timedelta(days=1)
                            continue

                if day_atts and (cur_date in full_vac_by_date or cur_date in half_vacs_by_date):
                    reconciled = False
                    with self.env.cr.savepoint():
                        reconciled = bool(emp._reconcile_worked_vacation_day(cur_date))
                    if reconciled or cur_date in full_vac_by_date:
                        if cur_date in full_vac_by_date and full_vac_by_date[cur_date].state != "validate":
                            full_vac_by_date.pop(cur_date, None)
                    if reconciled or cur_date in half_vacs_by_date:
                        if cur_date in half_vacs_by_date:
                            half_vacs_by_date[cur_date] = {
                                p: lv for p, lv in half_vacs_by_date[cur_date].items()
                                if lv.state == "validate"
                            }
                            if not half_vacs_by_date[cur_date]:
                                half_vacs_by_date.pop(cur_date, None)

                if slots and not day_atts and cur_date in full_vac_by_date and not has_partial_override:
                    vac_leave = full_vac_by_date[cur_date]
                    vac_mode = vac_leave.vacaciones_modo_pago or "contrato"
                    contract_cal = emp._get_contract_calendar()
                    contract_slots = rec._get_calendar_day_slots(contract_cal, cur_date, tz, rule=rule) if contract_cal else []
                    if vac_mode == "promedio_art89":
                        art89_ref = vac_leave.request_date_from or cur_date
                        if art89_ref not in art89_cache:
                            art89_cache[art89_ref] = emp._compute_art89_average_daily_hours(
                                art89_ref, rule=rule, max_days=30
                            )
                        avg_hours, days_used = art89_cache[art89_ref]
                        if days_used > 0 and avg_hours > 0:
                            pay_hours = avg_hours
                            slot_label = _("Promedio Art. 89 (%s d)", days_used)
                            regla_txt = _("Vacaciones promedio Art. 89 LFT (últimos %s días: %.2f h)", days_used, avg_hours)
                        else:
                            pay_hours = (
                                sum(s["hours"] for s in contract_slots)
                                if contract_slots
                                else (rec._get_contract_calendar_avg_day_hours(contract_cal, rule=rule)
                                      or sum(s["hours"] for s in slots))
                            )
                            slot_label = _("Promedio Art. 89 (sin hist.)")
                            regla_txt = _("Vacaciones promedio Art. 89 LFT (sin historial; respaldo %.2f h)", pay_hours)
                        new_lines.append({
                            "pago_id": rec.id,
                            "work_date": cur_date,
                            "day_label": _format_spanish_date(cur_date),
                            "slot_index": 0,
                            "slot_label": slot_label,
                            "calendar_name": contract_cal.name if contract_cal else slots[0]["calendar_name"],
                            "leave_id": vac_leave.id,
                            "check_in_label": _("Vacaciones (prom.)"),
                            "check_out_label": "",
                            "horas_programadas": pay_hours,
                            "horas_descontadas_salida": 0.0,
                            "horas_pagables": pay_hours,
                            "minutos_retardo": 0,
                            "minutos_salida_temprana": 0,
                            "penalty_type": "tolerance",
                            "fixed_penalty_amount": 0.0,
                            "hours_to_deduct": 0.0,
                            "is_projected": False,
                            "projected_end_dt": False,
                            "status": "vacation",
                            "regla_aplicada": regla_txt,
                            "observaciones": vac_leave.name or vac_leave.holiday_status_id.name,
                        })
                    else:
                        if contract_slots:
                            for slot in contract_slots:
                                new_lines.append({
                                    "pago_id": rec.id,
                                    "work_date": cur_date,
                                    "day_label": _format_spanish_date(cur_date),
                                    "slot_index": slot["index"],
                                    "slot_label": slot["label"],
                                    "calendar_name": slot["calendar_name"],
                                    "leave_id": vac_leave.id,
                                    "check_in_label": _("Vacaciones (contrato)"),
                                    "check_out_label": "",
                                    "horas_programadas": slot["hours"],
                                    "horas_descontadas_salida": 0.0,
                                    "horas_pagables": slot["hours"],
                                    "minutos_retardo": 0,
                                    "minutos_salida_temprana": 0,
                                    "penalty_type": "tolerance",
                                    "fixed_penalty_amount": 0.0,
                                    "hours_to_deduct": 0.0,
                                    "is_projected": False,
                                    "projected_end_dt": False,
                                    "status": "vacation",
                                    "regla_aplicada": _("Vacaciones según horario contratado"),
                                    "observaciones": vac_leave.name or vac_leave.holiday_status_id.name,
                                })
                        else:
                            fallback_h = (
                                rec._get_contract_calendar_avg_day_hours(contract_cal, rule=rule)
                                or sum(s["hours"] for s in slots)
                            )
                            new_lines.append({
                                "pago_id": rec.id,
                                "work_date": cur_date,
                                "day_label": _format_spanish_date(cur_date),
                                "slot_index": 0,
                                "slot_label": _("Contrato (%.2f h)", fallback_h),
                                "calendar_name": contract_cal.name if contract_cal else slots[0]["calendar_name"],
                                "leave_id": vac_leave.id,
                                "check_in_label": _("Vacaciones (contrato)"),
                                "check_out_label": "",
                                "horas_programadas": fallback_h,
                                "horas_descontadas_salida": 0.0,
                                "horas_pagables": fallback_h,
                                "minutos_retardo": 0,
                                "minutos_salida_temprana": 0,
                                "penalty_type": "tolerance",
                                "fixed_penalty_amount": 0.0,
                                "hours_to_deduct": 0.0,
                                "percent_of_day": 0.0,
                                "day_total_hours": fallback_h,
                                "is_projected": False,
                                "projected_end_dt": False,
                                "status": "vacation",
                                "regla_aplicada": _("Vacaciones según promedio de horario contratado"),
                                "observaciones": vac_leave.name or vac_leave.holiday_status_id.name,
                            })
                    cur_date += timedelta(days=1)
                    continue

                # Detección automática de jornada corrida (1 checada que cruza ambos bloques de un horario partido)
                if len(slots) >= 2 and len(day_atts) == 1:
                    single_att = day_atts[0]
                    is_single_missing = bool(single_att.zk_incomplete_checkout or not single_att.check_out)
                    if not is_single_missing:
                        s_in = _to_local_dt(single_att.check_in, tz_name)
                        s_out = _to_local_dt(single_att.check_out, tz_name)
                        if s_in < slots[0]["end"] and s_out > slots[1]["start"]:
                            day_target_hours = sum(s["hours"] for s in slots)
                            real_target_hours = sum(s["real_hours"] for s in slots)
                            first_start = slots[0]["start"]
                            expected_end = first_start + timedelta(hours=real_target_hours)
                            override_key = (single_att.id, cur_date, 0)
                            override = saved_overrides.get(override_key, {})
                            c_vals = {
                                "pago_id": rec.id,
                                "work_date": cur_date,
                                "day_label": _format_spanish_date(cur_date),
                                "slot_index": 0,
                                "slot_label": _("Corrido (%.1f h)", day_target_hours),
                                "calendar_name": slots[0]["calendar_name"],
                                "attendance_id": single_att.id,
                                "check_in_label": _format_ampm_time(single_att.check_in, tz_name),
                                "check_out_label": _format_ampm_time(single_att.check_out, tz_name),
                                "horas_programadas": day_target_hours,
                                "horas_descontadas_salida": 0.0,
                                "horas_pagables": day_target_hours,
                                "minutos_retardo": 0,
                                "minutos_salida_temprana": 0,
                                "penalty_type": "tolerance",
                                "fixed_penalty_amount": 0.0,
                                "hours_to_deduct": 0.0,
                                "percent_of_day": 0.0,
                                "day_total_hours": day_target_hours,
                                "is_projected": False,
                                "projected_end_dt": False,
                                "is_continuous": True,
                                "status": "continuous",
                                "regla_aplicada": "",
                                "observaciones": _(
                                    "Jornada corrida (sin checada intermedia); revisa si fue excepción autorizada o un olvido."
                                ),
                                **override,
                            }
                            eval_late = bool(rule and (rule.apply_weekends or not is_weekend))
                            if eval_late:
                                late_seconds = (s_in - first_start).total_seconds()
                                late_minutes = int(late_seconds // 60) if late_seconds > 0 else 0
                                c_vals["minutos_retardo"] = late_minutes
                                outcome = rule.evaluate_late_minutes(late_minutes)
                                c_vals["penalty_type"] = outcome["penalty_type"]
                                c_vals["fixed_penalty_amount"] = outcome["amount"]
                                c_vals["hours_to_deduct"] = outcome["hours_to_deduct"]
                                c_vals["percent_of_day"] = outcome.get("percent_of_day", 0.0)
                                c_vals["regla_aplicada"] = outcome["label"]
                            else:
                                c_vals["regla_aplicada"] = _("No aplica regla")

                            early_seconds = (expected_end - s_out).total_seconds()
                            tol_seconds = max((rule.early_exit_tolerance_minutes if rule else 0), 0) * 60
                            early_hours = 0.0
                            early_minutes = 0
                            if early_seconds > tol_seconds:
                                early_minutes = int(round(early_seconds / 60.0))
                                early_hours = min(early_minutes / 60.0, day_target_hours)
                            c_vals["minutos_salida_temprana"] = early_minutes
                            c_vals["horas_descontadas_salida"] = early_hours

                            extra_hours = 0.0
                            if rule and not rule.cap_extra_minutes:
                                if s_out > expected_end:
                                    extra_hours += (s_out - expected_end).total_seconds() / 3600.0
                                if s_in < first_start:
                                    extra_hours += (first_start - s_in).total_seconds() / 3600.0

                            if real_target_hours > 0 and early_hours >= real_target_hours:
                                c_vals["horas_pagables"] = 0.0
                            else:
                                c_vals["horas_pagables"] = max(day_target_hours - early_hours + extra_hours, 0.0)
                            new_lines.append(c_vals)
                            cur_date += timedelta(days=1)
                            continue

                pairs, extra_atts = rec._match_day_attendances(slots, day_atts, tz)
                mismatch_note = ""
                if slots and day_atts and len(day_atts) != len(slots):
                    mismatch_note = _(
                        "%(n_att)s registro(s) para %(n_slot)s turno(s) programado(s).",
                        n_att=len(day_atts),
                        n_slot=len(slots),
                    )

                day_total_hours = sum(s["hours"] for s in slots)
                for slot, att in pairs:
                    override_key = (att.id if att else 0, cur_date, slot["index"])
                    override = saved_overrides.get(override_key, {})
                    vals = {
                        "pago_id": rec.id,
                        "work_date": cur_date,
                        "day_label": _format_spanish_date(cur_date),
                        "slot_index": slot["index"],
                        "slot_label": slot["label"],
                        "calendar_name": slot["calendar_name"],
                        "attendance_id": att.id if att else False,
                        "horas_programadas": slot["hours"],
                        "horas_descontadas_salida": 0.0,
                        "horas_pagables": 0.0,
                        "minutos_retardo": 0,
                        "minutos_salida_temprana": 0,
                        "penalty_type": "tolerance",
                        "fixed_penalty_amount": 0.0,
                        "hours_to_deduct": 0.0,
                        "percent_of_day": 0.0,
                        "day_total_hours": day_total_hours,
                        "is_projected": False,
                        "projected_end_dt": False,
                        "regla_aplicada": "",
                        "observaciones": mismatch_note,
                        **override,
                    }

                    if not att:
                        slot_hol = slot_holidays_by_idx.get(slot["index"])
                        half_period = (
                            "pm"
                            if slot.get("day_period") == "afternoon"
                            else ("am" if slot.get("day_period") == "morning" else ("am" if slot["index"] == 0 else "pm"))
                        )
                        half_vac = half_vacs_by_date.get(cur_date, {}).get(half_period)
                        if slot_hol:
                            vals["status"] = "holiday"
                            vals["check_in_label"] = _("Festivo")
                            vals["check_out_label"] = ""
                            vals["horas_pagables"] = slot["hours"]
                            vals["regla_aplicada"] = _("%s (turno)", slot_hol.name or _("Día festivo"))
                            vals["observaciones"] = slot_hol.name or _("Día festivo pagado")
                        elif half_vac:
                            vals["status"] = "vacation"
                            vals["leave_id"] = half_vac.id
                            vals["check_in_label"] = _("Vacaciones (½ día)")
                            vals["check_out_label"] = ""
                            vals["horas_pagables"] = slot["hours"]
                            vals["regla_aplicada"] = _("Vacaciones medio día (turno)")
                            vals["observaciones"] = half_vac.name or half_vac.holiday_status_id.name
                        elif day_holiday:
                            vals["status"] = "holiday"
                            vals["check_in_label"] = _("Festivo")
                            vals["check_out_label"] = ""
                            vals["horas_pagables"] = slot["hours"]
                            vals["regla_aplicada"] = _("%s (día)", day_holiday.name or _("Día festivo"))
                            vals["observaciones"] = day_holiday.name or _("Día festivo pagado")
                        elif cur_date in full_vac_by_date:
                            full_vac = full_vac_by_date[cur_date]
                            vals["status"] = "vacation"
                            vals["leave_id"] = full_vac.id
                            vals["check_in_label"] = _("Vacaciones")
                            vals["check_out_label"] = ""
                            vals["horas_pagables"] = slot["hours"]
                            vals["regla_aplicada"] = _("Vacaciones según horario contratado")
                            vals["observaciones"] = full_vac.name or full_vac.holiday_status_id.name
                        elif cur_date < today_local or (cur_date == today_local and slot["start"] <= now_local):
                            vals["status"] = "falta"
                            vals["regla_aplicada"] = _("Sin checada en turno")
                        else:
                            vals["status"] = "future"
                            vals["horas_programadas"] = 0.0
                            vals["regla_aplicada"] = _("Turno pendiente")
                        new_lines.append(vals)
                        continue

                    local_in = _to_local_dt(att.check_in, tz_name)
                    is_missing_out = bool(att.zk_incomplete_checkout or not att.check_out)
                    vals["check_in_label"] = _format_ampm_time(att.check_in, tz_name)
                    vals["check_out_label"] = "" if is_missing_out else _format_ampm_time(att.check_out, tz_name)

                    # Evaluación de retardo (truncado a minutos completos: 8:03:59 -> 3 min)
                    eval_late = bool(
                        rule
                        and (rule.apply_all_shifts or slot["index"] == 0)
                        and (rule.apply_weekends or not is_weekend)
                    )
                    if eval_late:
                        late_seconds = (local_in - slot["start"]).total_seconds()
                        late_minutes = int(late_seconds // 60) if late_seconds > 0 else 0
                        vals["minutos_retardo"] = late_minutes
                        outcome = rule.evaluate_late_minutes(late_minutes)
                        vals["penalty_type"] = outcome["penalty_type"]
                        vals["fixed_penalty_amount"] = outcome["amount"]
                        vals["hours_to_deduct"] = outcome["hours_to_deduct"]
                        vals["percent_of_day"] = outcome.get("percent_of_day", 0.0)
                        vals["regla_aplicada"] = outcome["label"]
                    else:
                        vals["regla_aplicada"] = _("No aplica regla")

                    if is_missing_out:
                        can_project_today = bool(
                            not att.zk_incomplete_checkout
                            and cur_date == today_local
                            and (rule.project_open_shifts_today if rule else True)
                        )
                        if can_project_today:
                            vals["status"] = "projected"
                            vals["is_projected"] = True
                            vals["projected_end_dt"] = slot["end"].astimezone(pytz.utc).replace(tzinfo=None)
                            vals["check_out_label"] = _("%s (proy.)", _format_float_ampm(slot["end"].hour + slot["end"].minute / 60.0))
                            vals["horas_pagables"] = slot["hours"]
                            note_proj = _("Turno en curso; salida proyectada a hora programada.")
                            vals["observaciones"] = f"{vals['observaciones']} {note_proj}".strip() if vals["observaciones"] else note_proj
                        else:
                            vals["status"] = "missing_out"
                            vals["horas_pagables"] = 0.0
                            if not vals["observaciones"]:
                                vals["observaciones"] = _("Falta checada de salida; revisa Asistencias.")
                        new_lines.append(vals)
                        continue

                    local_out = _to_local_dt(att.check_out, tz_name)
                    early_seconds = (slot["end"] - local_out).total_seconds()
                    tol_seconds = max((rule.early_exit_tolerance_minutes if rule else 0), 0) * 60
                    early_hours = 0.0
                    early_minutes = 0
                    if early_seconds > tol_seconds:
                        early_minutes = int(round(early_seconds / 60.0))
                        early_hours = min(early_minutes / 60.0, slot["hours"])
                    vals["minutos_salida_temprana"] = early_minutes
                    vals["horas_descontadas_salida"] = early_hours

                    extra_hours = 0.0
                    if rule and not rule.cap_extra_minutes:
                        if local_out > slot["end"]:
                            extra_hours += (local_out - slot["end"]).total_seconds() / 3600.0
                        if local_in < slot["start"]:
                            extra_hours += (slot["start"] - local_in).total_seconds() / 3600.0

                    if slot["real_hours"] > 0 and early_hours >= slot["real_hours"]:
                        vals["horas_pagables"] = 0.0
                    else:
                        vals["horas_pagables"] = max(slot["hours"] - early_hours + extra_hours, 0.0)

                    has_late_penalty = vals["penalty_type"] != "tolerance"
                    if has_late_penalty and early_minutes > 0:
                        vals["status"] = "late_and_early"
                    elif has_late_penalty:
                        vals["status"] = "late"
                    elif early_minutes > 0:
                        vals["status"] = "early_exit"
                    else:
                        vals["status"] = "ok"
                    new_lines.append(vals)

                for extra_idx, att in enumerate(extra_atts):
                    is_missing_out = bool(att.zk_incomplete_checkout or not att.check_out)
                    override_key = (att.id, cur_date, 100 + extra_idx)
                    override = saved_overrides.get(override_key, {})
                    new_lines.append({
                        "pago_id": rec.id,
                        "work_date": cur_date,
                        "day_label": _format_spanish_date(cur_date),
                        "slot_index": 100 + extra_idx,
                        "slot_label": _("Fuera de horario"),
                        "calendar_name": calendar.name if calendar else "",
                        "attendance_id": att.id,
                        "check_in_label": _format_ampm_time(att.check_in, tz_name),
                        "check_out_label": "" if is_missing_out else _format_ampm_time(att.check_out, tz_name),
                        "horas_programadas": 0.0,
                        "horas_descontadas_salida": 0.0,
                        "horas_pagables": 0.0 if is_missing_out else (att.worked_hours or 0.0),
                        "status": "missing_out" if is_missing_out else "extra_day",
                        "regla_aplicada": _("Día / turno fuera de horario"),
                        "observaciones": _("Revisar si aplica pago."),
                        **override,
                    })

                cur_date += timedelta(days=1)

            rec.line_ids.unlink()
            if new_lines:
                self.env["hr.pago.empleado.linea"].create(new_lines)
            if not any(l.get("status") == "vacation" for l in new_lines) and rec.incluir_prima_vacacional:
                rec.incluir_prima_vacacional = False
            rec._apply_scheduled_bonuses()

    def _apply_scheduled_bonuses(self):
        """Aplica automáticamente bonos/deducciones programados del empleado para esta semana."""
        Bono = self.env["hr.empleado.bono.programado"].sudo()
        Ajuste = self.env["hr.pago.empleado.ajuste"].sudo()
        for rec in self:
            if rec.estado != "borrador" or not rec.employee_id:
                continue
            rules = Bono.search([
                ("employee_id", "=", rec.employee_id.id),
                ("active", "=", True),
            ])
            matching = rules.filtered(lambda b: b.matches_period(rec.date_from, rec.date_to))
            matching_ids = set(matching.ids)
            existing_scheduled = rec.ajuste_ids.filtered(lambda a: a.bono_programado_id)
            stale = existing_scheduled.filtered(lambda a: a.bono_programado_id.id not in matching_ids)
            if stale:
                stale.unlink()
            kept_by_bono = {a.bono_programado_id.id: a for a in (existing_scheduled - stale)}
            to_create = []
            for bono in matching:
                existing_aj = kept_by_bono.get(bono.id)
                if existing_aj:
                    if (
                        existing_aj.tipo != bono.tipo
                        or existing_aj.concepto != bono.concepto
                        or existing_aj.monto != bono.monto
                    ):
                        existing_aj.write({
                            "tipo": bono.tipo,
                            "concepto": bono.concepto,
                            "monto": bono.monto,
                        })
                    continue
                to_create.append({
                    "pago_id": rec.id,
                    "tipo": bono.tipo,
                    "concepto": bono.concepto,
                    "monto": bono.monto,
                    "bono_programado_id": bono.id,
                })
            if to_create:
                Ajuste.create(to_create)

    def action_load_open_accounts(self):
        """Carga préstamos y saldos POS abiertos del empleado con su abono acordado sugerido."""
        Account = self.env["pos.customer.account"].sudo()
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Solo se pueden cargar abonos en estado Borrador."))
            partner = rec.employee_id._get_account_partner()
            if not partner:
                raise UserError(_(
                    "El empleado %s no tiene vinculado un contacto en 'Cuenta de Saldos (Préstamos / Piezas)'.",
                    rec.employee_id.name,
                ))
            incompatible = rec.abono_ids.filtered(
                lambda a: not a.account_id
                or a.account_id.partner_id != partner
                or a.account_id.company_id != rec.company_id
                or a.account_id.currency_id != rec.currency_id
                or a.account_id.state != "open"
            )
            if incompatible:
                incompatible.unlink()
            open_accounts = Account.search([
                ("partner_id", "=", partner.id),
                ("company_id", "=", rec.company_id.id),
                ("currency_id", "=", rec.currency_id.id),
                ("state", "=", "open"),
            ], order="date_order asc, id asc")
            existing_account_ids = set(rec.abono_ids.mapped("account_id").ids)
            to_create = []
            for acc in open_accounts:
                if acc.id in existing_account_ids:
                    continue
                suggested = acc._get_suggested_payment_amount()
                to_create.append({
                    "pago_id": rec.id,
                    "account_id": acc.id,
                    "amount": suggested,
                })
            if to_create:
                self.env["hr.pago.empleado.abono"].create(to_create)

    def action_confirm_paid(self):
        """Confirma el pago y aplica los abonos a pos.customer.account de forma idempotente."""
        if not self.env.user.has_group("hr.group_hr_user"):
            raise UserError(_("No tienes permisos de RR. HH. para confirmar pagos de nómina."))
        Payment = self.env["pos.customer.account.payment"].sudo()
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Este recibo no está en estado Borrador."))
            overlap_paid = self.search([
                ("id", "!=", rec.id),
                ("employee_id", "=", rec.employee_id.id),
                ("company_id", "=", rec.company_id.id),
                ("estado", "=", "pagado"),
                ("date_from", "<=", rec.date_to),
                ("date_to", ">=", rec.date_from),
            ], limit=1)
            if overlap_paid:
                raise UserError(_(
                    "Ya existe un recibo pagado (%(name)s: %(d1)s – %(d2)s) que se empalma con este periodo para %(emp)s.",
                    name=overlap_paid.name,
                    d1=overlap_paid.date_from,
                    d2=overlap_paid.date_to,
                    emp=rec.employee_id.name,
                ))
            if rec.missing_out_count and not rec.ack_missing_out:
                raise UserError(_(
                    "Hay %(count)s checada(s) con 'Falta salida'. Corrige Asistencias y recalcula, "
                    "o marca 'Confirmar aunque haya checadas sin salida'.",
                    count=rec.missing_out_count,
                ))

            if rec.semana_id and rec.semana_id.es_semana_reparto_panes and not rec.semana_id.panes_corte_id:
                rec.semana_id._ensure_panes_corte(cutoff_date=rec.fecha or fields.Date.context_today(rec))

            rounding = rec.currency_id.rounding or 0.01
            if rec.total_neto < -rounding / 2.0:
                raise UserError(_(
                    "No puedes confirmar un recibo con neto negativo (%(net).2f) para %(emp)s: "
                    "las deducciones/abonos superan el pago bruto.",
                    net=rec.total_neto,
                    emp=rec.employee_id.name,
                ))

            partner = rec.employee_id._get_account_partner()
            nonzero_abonos = rec.abono_ids.filtered(
                lambda a: not float_is_zero(a.amount, precision_rounding=rounding)
            )
            if nonzero_abonos:
                if not partner:
                    raise UserError(_(
                        "El empleado %s no tiene vinculado un contacto en 'Cuenta de Saldos' para aplicar abonos.",
                        rec.employee_id.name,
                    ))
                for abono in nonzero_abonos:
                    if abono.amount < 0:
                        raise UserError(_("El abono para %s no puede ser negativo.", abono.account_id.reference))
                    if abono.account_id.company_id != rec.company_id:
                        raise UserError(_("La cuenta %s pertenece a otra empresa.", abono.account_id.reference))
                    if abono.account_id.currency_id != rec.currency_id:
                        raise UserError(_("La cuenta %s usa una moneda distinta a la del recibo.", abono.account_id.reference))
                    if abono.account_id.partner_id != partner:
                        raise UserError(_(
                            "La cuenta %(ref)s no pertenece al contacto de saldos de %(emp)s.",
                            ref=abono.account_id.reference,
                            emp=rec.employee_id.name,
                        ))

            now = fields.Datetime.now()
            try:
                with self.env.cr.savepoint():
                    rec.with_context(allow_nomina_confirm=True).write({"estado": "pagado"})
                    rec.flush_recordset(["estado"])

                    if nonzero_abonos:
                        acc_ids = tuple(sorted(set(nonzero_abonos.mapped("account_id").ids)))
                        if acc_ids:
                            self.env.cr.execute(
                                "SELECT id FROM pos_customer_account WHERE id IN %s FOR UPDATE",
                                (acc_ids,),
                            )
                            nonzero_abonos.mapped("account_id").invalidate_recordset(
                                ["remaining_amount", "paid_amount", "state"]
                            )

                    for abono in nonzero_abonos:
                        if abono.payment_id:
                            continue
                        manual_ref = f"NOMINA-{rec.id}-ACC-{abono.account_id.id}-{abono.id}"
                        existing_pay = Payment.search([("manual_reference", "=", manual_ref)], limit=1)
                        if existing_pay:
                            abono.with_context(allow_nomina_confirm=True).write({
                                "payment_id": existing_pay.id,
                            })
                            continue
                        before_balance = abono.account_id.remaining_amount
                        if abono.amount - before_balance > 0.00001:
                            raise UserError(_(
                                "El abono (%(amt).2f) supera el saldo pendiente actual (%(rem).2f) de %(ref)s.",
                                amt=abono.amount,
                                rem=before_balance,
                                ref=abono.account_id.reference,
                            ))
                        new_pay = Payment.create({
                            "account_id": abono.account_id.id,
                            "amount": abono.amount,
                            "manual_reference": manual_ref,
                            "manual_date": now,
                            "manual_method_label": _("Descuento en nómina (%s)", rec.name),
                        })
                        after_balance = max(before_balance - abono.amount, 0.0)
                        abono.with_context(allow_nomina_confirm=True).write({
                            "payment_id": new_pay.id,
                            "remaining_before_snap": before_balance,
                            "remaining_after_snap": after_balance,
                            "has_balance_snapshot": True,
                        })
            except psycopg2.errors.ExclusionViolation:
                raise UserError(_(
                    "Ya existe otro recibo pagado que se empalma con el periodo %(d1)s – %(d2)s para %(emp)s.",
                    d1=rec.date_from,
                    d2=rec.date_to,
                    emp=rec.employee_id.name,
                ))

            rec.message_post(body=_("Recibo de nómina confirmado como Pagado. Neto: %s", rec.total_neto))

    def action_cancel(self):
        for rec in self:
            if rec.estado == "pagado":
                raise UserError(_("No se puede cancelar una nómina ya pagada porque sus abonos ya fueron aplicados a saldos."))
            if rec.estado == "cancelado":
                continue
            rec.estado = "cancelado"

    def action_print_ticket_58mm(self):
        self.ensure_one()
        return self.env.ref("hr_pago_horas.action_report_nomina_ticket_58mm").report_action(self)

    def action_open_form(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.name,
            "res_model": "hr.pago.empleado",
            "res_id": self.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_open_apply_vacation_wizard(self):
        self.ensure_one()
        if self.estado != "borrador":
            raise UserError(_("Solo puedes aplicar vacaciones en recibos en estado Borrador."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Marcar vacaciones — %s", self.employee_id.name),
            "res_model": "hr.pago.aplicar.dia.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_pago_id": self.id,
                "default_mode": "vacation",
                "default_date_from": self.date_from,
                "default_date_to": self.date_to,
                "default_description": _("Vacaciones %s", self.employee_id.name),
            },
        }

    def action_open_apply_holiday_wizard(self):
        self.ensure_one()
        if self.estado != "borrador":
            raise UserError(_("Solo puedes marcar días festivos en recibos en estado Borrador."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Marcar día festivo"),
            "res_model": "hr.pago.aplicar.dia.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_pago_id": self.id,
                "default_mode": "holiday",
                "default_date_from": self.date_from,
                "default_date_to": self.date_from,
                "default_apply_all_company": True,
                "default_description": _("Día festivo pagado"),
            },
        }

    def _get_ticket_daily_summary(self):
        self.ensure_one()
        return self.line_ids.filtered(lambda l: l.status not in ("future", "falta")).sorted(
            key=lambda l: (l.work_date, l.slot_index, l.id)
        )

    def _get_ticket_vacation_remaining_map(self):
        self.ensure_one()
        vac_lines = self.line_ids.filtered(lambda l: l.status == "vacation")
        if not vac_lines or not self.employee_id:
            return {}
        distinct_vac_dates = sorted({l.work_date for l in vac_lines if l.work_date})
        if not distinct_vac_dates:
            return {}
        day_weights = {}
        for d in distinct_vac_dates:
            d_lines = vac_lines.filtered(lambda l: l.work_date == d)
            lvs = d_lines.mapped("leave_id")
            if lvs and all(lv.request_unit_half for lv in lvs):
                day_weights[d] = min(0.5 * len(lvs), 1.0)
            else:
                day_weights[d] = 1.0
        total_used_here = sum(day_weights.values())
        emp = self.employee_id
        allocs = self.env["hr.leave.allocation"].sudo().search([
            ("employee_id", "=", emp.id),
            ("state", "=", "validate"),
            ("holiday_status_id.es_vacaciones_lft", "=", True),
            ("date_from", "<=", self.date_to),
            "|", ("date_to", "=", False), ("date_to", ">=", self.date_from),
        ])
        total_alloc = sum(allocs.mapped("number_of_days"))
        alloc_starts = [a.date_from for a in allocs if a.date_from]
        leave_domain = [
            ("employee_id", "=", emp.id),
            ("state", "=", "validate"),
            ("holiday_status_id.es_vacaciones_lft", "=", True),
            ("request_date_from", "<=", self.date_to),
        ]
        if alloc_starts:
            leave_domain.append(("request_date_from", ">=", min(alloc_starts)))
        leaves = self.env["hr.leave"].sudo().search(leave_domain)
        total_taken = 0.0
        for lv in leaves:
            if lv.request_date_to and lv.request_date_to > self.date_to and lv.request_date_from:
                span_total = max((lv.request_date_to - lv.request_date_from).days + 1, 1)
                span_in = max((self.date_to - lv.request_date_from).days + 1, 0)
                total_taken += (lv.number_of_days or 0.0) * (span_in / span_total)
            else:
                total_taken += lv.number_of_days or 0.0
        balance_after = max(total_alloc - total_taken, 0.0)
        balance_before = balance_after + total_used_here
        result = {}
        running = balance_before
        for d in distinct_vac_dates:
            running = max(running - day_weights[d], 0.0)
            rem = running
            if abs(rem - round(rem)) < 0.005:
                result[d] = str(int(round(rem)))
            else:
                result[d] = f"{rem:.2f}".rstrip("0").rstrip(".")
        return result


class HrPagoEmpleadoLinea(models.Model):
    _name = "hr.pago.empleado.linea"
    _description = "Detalle diario de nómina por horas"
    _order = "work_date asc, slot_index asc, id asc"

    pago_id = fields.Many2one(
        "hr.pago.empleado",
        string="Recibo de nómina",
        required=True,
        ondelete="cascade",
        index=True,
    )
    pago_estado = fields.Selection(
        related="pago_id.estado",
        string="Estado recibo",
        readonly=True,
    )
    day_action_menu = fields.Char(
        string="Acciones",
        compute="_compute_day_action_menu",
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="pago_id.currency_id",
        readonly=True,
    )
    work_date = fields.Date(string="Fecha", required=True)
    day_label = fields.Char(string="Día")
    day_short_label = fields.Char(string="Día (corto)", compute="_compute_day_short_label")
    slot_index = fields.Integer(default=0)
    slot_label = fields.Char(string="Horario")
    calendar_name = fields.Char(string="Calendario")
    attendance_id = fields.Many2one("hr.attendance", string="Asistencia", ondelete="set null")
    leave_id = fields.Many2one("hr.leave", string="Vacaciones / Ausencia", ondelete="set null")
    check_in_label = fields.Char(string="Entrada")
    check_out_label = fields.Char(string="Salida")
    horas_programadas = fields.Float(string="Hrs Prog.", digits=(16, 2), default=0.0)
    horas_descontadas_salida = fields.Float(string="Desc. Salida (h)", digits=(16, 2), default=0.0)
    horas_pagables = fields.Float(string="Hrs Pagables", digits=(16, 2), default=0.0)
    minutos_retardo = fields.Integer(string="Min Retardo", default=0)
    minutos_salida_temprana = fields.Integer(string="Min Sal. Temp.", default=0)
    penalty_type = fields.Selection(
        [
            ("tolerance", "Tolerancia"),
            ("fixed_amount", "Monto fijo"),
            ("deduct_hour", "Descuenta hora(s)"),
            ("pct_day_pay", "% del día"),
        ],
        default="tolerance",
        required=True,
    )
    fixed_penalty_amount = fields.Monetary(currency_field="currency_id", default=0.0)
    hours_to_deduct = fields.Float(digits=(16, 2), default=0.0)
    percent_of_day = fields.Float(string="% del día", digits=(16, 2), default=0.0)
    day_total_hours = fields.Float(string="Hrs jornada del día", digits=(16, 2), default=0.0)
    descuento_calculado = fields.Monetary(
        string="Multa Calc.",
        currency_field="currency_id",
        compute="_compute_discounts",
        store=True,
    )
    ajuste_retardo = fields.Selection(
        [
            ("normal", "Aplicar multa"),
            ("perdonado", "Justificado ($0)"),
            ("monto_fijo", "Monto específico"),
        ],
        string="Ajuste retardo",
        default="normal",
        required=True,
    )
    monto_descuento_personalizado = fields.Monetary(
        string="Monto esp.",
        currency_field="currency_id",
        default=0.0,
    )
    descuento_final = fields.Monetary(
        string="Desc. Final",
        currency_field="currency_id",
        compute="_compute_discounts",
        store=True,
    )
    regla_aplicada = fields.Char(string="Regla")
    motivo_ajuste = fields.Char(string="Motivo ajuste")
    observaciones = fields.Char(string="Notas")
    is_projected = fields.Boolean(string="Salida proyectada", default=False)
    is_continuous = fields.Boolean(string="Jornada corrida", default=False)
    projected_end_dt = fields.Datetime(string="Salida proyectada (UTC)")
    projected_diff_alert = fields.Char(
        string="Alerta post-pago",
        compute="_compute_projected_diff_alert",
    )
    status = fields.Selection(
        [
            ("ok", "A tiempo"),
            ("vacation", "Vacaciones"),
            ("holiday", "Festivo"),
            ("projected", "En turno (proy.)"),
            ("continuous", "Corrido (revisar)"),
            ("late", "Retardo"),
            ("early_exit", "Salida temprana"),
            ("late_and_early", "Retardo + sal. temp."),
            ("missing_out", "Falta salida"),
            ("falta", "Falta"),
            ("extra_day", "Día extra"),
            ("future", "Pendiente"),
        ],
        string="Estado",
        default="ok",
    )

    @api.depends("work_date")
    def _compute_day_short_label(self):
        for line in self:
            line.day_short_label = _format_short_spanish_date(line.work_date)

    def _compute_day_action_menu(self):
        for line in self:
            line.day_action_menu = ""

    def action_quick_day_action(self, action_key):
        """Ejecuta acciones rápidas desde el menú de 3 puntos (⋮) de una línea diaria."""
        self.ensure_one()
        pago = self.pago_id
        if pago.estado != "borrador":
            raise UserError(_("Solo puedes modificar días en un recibo en estado Borrador."))
        emp = pago.employee_id
        work_date = self.work_date

        if action_key == "forgive_late":
            self.write({
                "ajuste_retardo": "perdonado",
                "motivo_ajuste": self.motivo_ajuste or _("Justificado"),
            })
            return True

        if action_key == "custom_wizard":
            return {
                "type": "ir.actions.act_window",
                "name": _("Acción del día — %s", self.day_short_label or work_date),
                "res_model": "hr.pago.aplicar.dia.wizard",
                "view_mode": "form",
                "target": "new",
                "context": {
                    "default_pago_id": pago.id,
                    "default_mode": "holiday" if self.status == "holiday" else "vacation",
                    "default_date_from": work_date,
                    "default_date_to": work_date,
                    "default_apply_all_company": True,
                    "default_description": _("Navidad (Art. 74 LFT)") if (work_date.month, work_date.day) == (12, 25) else "",
                },
            }

        tz_name = _get_payroll_tz_name(self.env, emp)
        tz = pytz.timezone(tz_name)
        start_utc = tz.localize(datetime.combine(work_date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        end_utc = tz.localize(datetime.combine(work_date, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        ResLeave = self.env["resource.calendar.leaves"].sudo()

        if action_key in ("holiday_all", "holiday_emp"):
            Decision = self.env["hr.nomina.semana.festivo"].sudo()
            old_overrides = Decision.search([
                ("pago_id", "=", pago.id),
                ("semana_id", "=", False),
            ])
            for ov in old_overrides:
                if ov.leave_id and ov.leave_id.date_from and ov.leave_id.date_to:
                    ov_start = _to_local_dt(ov.leave_id.date_from, tz_name).date()
                    ov_end = _to_local_dt(ov.leave_id.date_to, tz_name).date()
                    if ov_start <= work_date <= ov_end:
                        ov.unlink()
            is_global = action_key == "holiday_all"
            if is_global and pago.semana_id:
                week_overrides = Decision.search([
                    ("semana_id", "=", pago.semana_id.id),
                    ("pago_id", "=", False),
                    ("modo_aplicado", "=", "ninguno"),
                ])
                for wov in week_overrides:
                    if wov.leave_id and wov.leave_id.date_from and wov.leave_id.date_to:
                        wov_start = _to_local_dt(wov.leave_id.date_from, tz_name).date()
                        wov_end = _to_local_dt(wov.leave_id.date_to, tz_name).date()
                        if wov_start <= work_date <= wov_end:
                            wov.unlink()
            if not is_global and emp.resource_id:
                emp_slot_hols = ResLeave.search([
                    ("holiday_id", "=", False),
                    ("resource_id", "=", emp.resource_id.id),
                    ("date_from", "<=", end_utc),
                    ("date_to", ">=", start_utc),
                    "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
                ]).filtered(lambda r: not _is_full_day_res_leave(r, work_date, tz_name))
                if emp_slot_hols:
                    emp_slot_hols.unlink()
            existing = ResLeave.search([
                ("holiday_id", "=", False),
                ("date_from", "<=", end_utc),
                ("date_to", ">=", start_utc),
                "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
                ("resource_id", "=", False if is_global else emp.resource_id.id),
            ], limit=1)
            if not existing:
                global_ref = False
                if not is_global:
                    global_ref = ResLeave.search([
                        ("holiday_id", "=", False),
                        ("resource_id", "=", False),
                        ("date_from", "<=", end_utc),
                        ("date_to", ">=", start_utc),
                        "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
                    ], limit=1)
                default_name = (
                    (global_ref.name if global_ref else False)
                    or (
                        _("Navidad (Art. 74 LFT)")
                        if (work_date.month, work_date.day) == (12, 25)
                        else _("Día festivo pagado")
                    )
                )
                ResLeave.create({
                    "name": default_name,
                    "date_from": start_utc,
                    "date_to": end_utc,
                    "time_type": "leave",
                    "company_id": pago.company_id.id,
                    "calendar_id": False,
                    "resource_id": False if is_global else emp.resource_id.id,
                    "festivo_modo_nomina": "contrato",
                })
            elif is_global and existing.festivo_modo_nomina == "manual":
                existing.festivo_modo_nomina = "contrato"
            pago.action_calculate()
            return True

        if action_key == "holiday_slot":
            rule = pago.late_rule_id or emp.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(pago.company_id)
            _cal, slots = pago._get_day_slots(emp, work_date, tz, rule=rule)
            target_slot = next((s for s in slots if s["index"] == self.slot_index), None)
            if not target_slot:
                raise UserError(_("No se encontró el horario exacto para este turno."))
            slot_start_utc = target_slot["start"].astimezone(pytz.utc).replace(tzinfo=None)
            slot_end_utc = target_slot["end"].astimezone(pytz.utc).replace(tzinfo=None)

            Decision = self.env["hr.nomina.semana.festivo"].sudo()
            global_hols = ResLeave.search([
                ("holiday_id", "=", False),
                ("resource_id", "=", False),
                ("date_from", "<=", end_utc),
                ("date_to", ">=", start_utc),
                "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
            ])
            global_name = False
            for gh in global_hols:
                gh_start = _to_local_dt(gh.date_from, tz_name).date()
                gh_end = _to_local_dt(gh.date_to, tz_name).date()
                if not (gh_start <= work_date <= gh_end):
                    continue
                if not global_name and gh.name:
                    global_name = gh.name
                existing_dec = Decision.search([
                    ("pago_id", "=", pago.id),
                    ("semana_id", "=", False),
                    ("leave_id", "=", gh.id),
                ], limit=1)
                if existing_dec:
                    existing_dec.modo_aplicado = "ninguno"
                else:
                    Decision.create({
                        "pago_id": pago.id,
                        "semana_id": False,
                        "leave_id": gh.id,
                        "modo_aplicado": "ninguno",
                    })

            emp_full_hols = ResLeave.search([
                ("holiday_id", "=", False),
                ("resource_id", "=", emp.resource_id.id if emp.resource_id else -1),
                ("date_from", "<=", end_utc),
                ("date_to", ">=", start_utc),
                "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
            ])
            for eh in emp_full_hols:
                if _is_full_day_res_leave(eh, work_date, tz_name):
                    eh.unlink()

            existing_slot = ResLeave.search([
                ("holiday_id", "=", False),
                ("resource_id", "=", emp.resource_id.id),
                ("date_from", "<", slot_end_utc),
                ("date_to", ">", slot_start_utc),
                "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
            ], limit=1)
            if not existing_slot:
                default_name = (
                    global_name
                    or (
                        _("Navidad (Art. 74 LFT)")
                        if (work_date.month, work_date.day) == (12, 25)
                        else _("Día festivo (turno)")
                    )
                )
                ResLeave.create({
                    "name": default_name,
                    "date_from": slot_start_utc,
                    "date_to": slot_end_utc,
                    "time_type": "leave",
                    "company_id": pago.company_id.id,
                    "calendar_id": False,
                    "resource_id": emp.resource_id.id,
                    "festivo_modo_nomina": "contrato",
                })
            pago.action_calculate()
            return True

        if action_key == "vacation_slot":
            late_rule = pago.late_rule_id or emp.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(pago.company_id)
            _cal, slots = pago._get_day_slots(emp, work_date, tz, rule=late_rule)
            if len(slots) < 2:
                raise UserError(_(
                    "Solo puedes marcar vacaciones de medio día (por turno) en días con 2 o más turnos programados."
                ))
            target_slot = next((s for s in slots if s["index"] == self.slot_index), None)
            if not target_slot:
                raise UserError(_("No se encontró el horario exacto para este turno."))
            rule = emp.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(pago.company_id)
            leave_type = (rule.leave_type_id if rule else False) or self.env["hr.leave.type"].search(
                [("es_vacaciones_lft", "=", True)], limit=1
            )
            if not leave_type:
                raise UserError(_("No hay un tipo de ausencia marcado como 'Vacaciones pagadas (LFT)'."))
            if leave_type.request_unit != "half_day":
                leave_type.sudo().write({"request_unit": "half_day"})

            period = (
                "pm"
                if target_slot.get("day_period") == "afternoon"
                else ("am" if target_slot.get("day_period") == "morning" else ("am" if self.slot_index == 0 else "pm"))
            )
            Leave = self.env["hr.leave"].sudo()
            full_same_day = Leave.search([
                ("employee_id", "=", emp.id),
                ("state", "=", "validate"),
                ("holiday_status_id.es_vacaciones_lft", "=", True),
                ("request_unit_half", "=", False),
                ("request_date_from", "=", work_date),
                ("request_date_to", "=", work_date),
            ])
            for flv in full_same_day:
                flv.action_refuse()

            existing_half = Leave.search([
                ("employee_id", "=", emp.id),
                ("state", "=", "validate"),
                ("holiday_status_id.es_vacaciones_lft", "=", True),
                ("request_unit_half", "=", True),
                ("request_date_from", "=", work_date),
                ("request_date_to", "=", work_date),
                ("request_date_from_period", "=", period),
            ], limit=1)
            if not existing_half:
                lv = Leave.create({
                    "name": _("Vacaciones (½ día %s) %s — %s", "Mañana" if period == "am" else "Tarde", emp.name, _format_short_spanish_date(work_date)),
                    "employee_id": emp.id,
                    "holiday_status_id": leave_type.id,
                    "request_unit_half": True,
                    "request_date_from": work_date,
                    "request_date_to": work_date,
                    "request_date_from_period": period,
                    "vacaciones_modo_pago": "contrato",
                    "incluir_prima_vacacional": False,
                    "prima_vacacional_pct": rule.prima_vacacional_pct if rule else 25.0,
                })
                if lv.state in ("draft", "confirm", "validate1"):
                    lv.action_validate()
            pago.action_calculate()
            return True

        if action_key in ("vacation", "vacation_prima", "vacation_contract", "vacation_avg"):
            vac_mode = "promedio_art89" if action_key == "vacation_avg" else "contrato"
            include_prima = action_key == "vacation_prima"
            rule = emp.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(pago.company_id)
            leave_type = (rule.leave_type_id if rule else False) or self.env["hr.leave.type"].search(
                [("es_vacaciones_lft", "=", True)], limit=1
            )
            if not leave_type:
                raise UserError(_("No hay un tipo de ausencia marcado como 'Vacaciones pagadas (LFT)'."))

            Leave = self.env["hr.leave"].sudo()
            existing_lvs = Leave.search([
                ("employee_id", "=", emp.id),
                ("state", "=", "validate"),
                ("holiday_status_id.es_vacaciones_lft", "=", True),
                ("request_date_from", "<=", work_date),
                ("request_date_to", ">=", work_date),
            ])
            existing_full = existing_lvs.filtered(lambda l: not l.request_unit_half)[:1]
            existing_half = existing_lvs.filtered(lambda l: l.request_unit_half)
            if existing_full:
                existing_full.vacaciones_modo_pago = vac_mode
                if action_key == "vacation_prima":
                    existing_full.incluir_prima_vacacional = True
                    if rule and not existing_full.prima_vacacional_pct:
                        existing_full.prima_vacacional_pct = rule.prima_vacacional_pct
            else:
                if existing_half:
                    if not include_prima and any(l.incluir_prima_vacacional for l in existing_half):
                        include_prima = True
                    for hlv in existing_half:
                        hlv.action_refuse()
                lv = Leave.create({
                    "name": _("Vacaciones %s — %s", emp.name, _format_short_spanish_date(work_date)),
                    "employee_id": emp.id,
                    "holiday_status_id": leave_type.id,
                    "request_date_from": work_date,
                    "request_date_to": work_date,
                    "vacaciones_modo_pago": vac_mode,
                    "incluir_prima_vacacional": include_prima,
                    "prima_vacacional_pct": rule.prima_vacacional_pct if rule else 25.0,
                })
                if lv.state in ("draft", "confirm", "validate1"):
                    lv.action_validate()
            pago.action_calculate()
            return True

        if action_key == "reset_day":
            if self.status == "holiday":
                rule = pago.late_rule_id or emp.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(pago.company_id)
                _cal, slots = pago._get_day_slots(emp, work_date, tz, rule=rule)
                target_slot = next((s for s in slots if s["index"] == self.slot_index), None)
                partial_deleted = False
                if target_slot:
                    slot_start_utc = target_slot["start"].astimezone(pytz.utc).replace(tzinfo=None)
                    slot_end_utc = target_slot["end"].astimezone(pytz.utc).replace(tzinfo=None)
                    emp_slot_hols = ResLeave.search([
                        ("holiday_id", "=", False),
                        ("date_from", "<", slot_end_utc),
                        ("date_to", ">", slot_start_utc),
                        "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
                        ("resource_id", "=", emp.resource_id.id if emp.resource_id else -1),
                    ]).filtered(lambda r: not _is_full_day_res_leave(r, work_date, tz_name))
                    if emp_slot_hols:
                        emp_slot_hols.unlink()
                        partial_deleted = True

                if not partial_deleted:
                    emp_hols = ResLeave.search([
                        ("holiday_id", "=", False),
                        ("date_from", "<=", end_utc),
                        ("date_to", ">=", start_utc),
                        "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
                        ("resource_id", "=", emp.resource_id.id if emp.resource_id else -1),
                    ])
                    if emp_hols:
                        emp_hols.unlink()
                    global_hols = ResLeave.search([
                        ("holiday_id", "=", False),
                        ("date_from", "<=", end_utc),
                        ("date_to", ">=", start_utc),
                        "|", ("company_id", "=", False), ("company_id", "=", pago.company_id.id),
                        ("resource_id", "=", False),
                    ])
                    Decision = self.env["hr.nomina.semana.festivo"].sudo()
                    for gh in global_hols:
                        gh_start = _to_local_dt(gh.date_from, tz_name).date()
                        gh_end = _to_local_dt(gh.date_to, tz_name).date()
                        if not (gh_start <= work_date <= gh_end):
                            continue
                        existing_dec = Decision.search([
                            ("pago_id", "=", pago.id),
                            ("semana_id", "=", False),
                            ("leave_id", "=", gh.id),
                        ], limit=1)
                        if existing_dec:
                            existing_dec.modo_aplicado = "ninguno"
                        else:
                            Decision.create({
                                "pago_id": pago.id,
                                "semana_id": False,
                                "leave_id": gh.id,
                                "modo_aplicado": "ninguno",
                            })
            elif self.status == "vacation" and self.leave_id:
                lv = self.leave_id.sudo()
                if lv.request_date_from != lv.request_date_to:
                    raise UserError(_(
                        "Esta solicitud de vacaciones cubre varios días (%(d1)s al %(d2)s). "
                        "Cancélala o ajústala en Nómina › Vacaciones › Solicitudes.",
                        d1=lv.request_date_from,
                        d2=lv.request_date_to,
                    ))
                if lv.state == "validate":
                    lv.action_refuse()
                else:
                    lv.unlink()
            pago.action_calculate()
            return True

        raise UserError(_("Acción no válida: %s", action_key))

    @api.depends(
        "is_projected",
        "projected_end_dt",
        "attendance_id.check_out",
        "attendance_id.zk_incomplete_checkout",
        "pago_id.late_rule_id.early_exit_tolerance_minutes",
        "pago_id.employee_id.tz",
    )
    def _compute_projected_diff_alert(self):
        for line in self:
            line.projected_diff_alert = False
            if not line.is_projected or not line.attendance_id or not line.projected_end_dt:
                continue
            att = line.attendance_id
            if att.zk_incomplete_checkout:
                line.projected_diff_alert = _("Olvidó checar salida tras pago proyectado.")
                continue
            if not att.check_out:
                continue
            tz_name = _get_payroll_tz_name(self.env, line.pago_id.employee_id)
            early_seconds = (line.projected_end_dt - att.check_out).total_seconds()
            tol_min = line.pago_id.late_rule_id.early_exit_tolerance_minutes if line.pago_id.late_rule_id else 5
            if early_seconds > max(tol_min or 0, 0) * 60:
                mins = int(round(early_seconds / 60.0))
                line.projected_diff_alert = _(
                    "Salió %(mins)s min antes (%(out)s) de lo proyectado.",
                    mins=mins,
                    out=_format_ampm_time(att.check_out, tz_name),
                )

    @api.depends(
        "penalty_type",
        "fixed_penalty_amount",
        "hours_to_deduct",
        "percent_of_day",
        "day_total_hours",
        "horas_programadas",
        "pago_id.pago_por_horas",
        "ajuste_retardo",
        "monto_descuento_personalizado",
    )
    def _compute_discounts(self):
        for line in self:
            if line.penalty_type == "fixed_amount":
                calc = line.fixed_penalty_amount or 0.0
            elif line.penalty_type == "deduct_hour":
                calc = (line.hours_to_deduct or 0.0) * (line.pago_id.pago_por_horas or 0.0)
            elif line.penalty_type == "pct_day_pay":
                day_h = line.day_total_hours or line.horas_programadas or 0.0
                calc = round(day_h * (line.pago_id.pago_por_horas or 0.0) * ((line.percent_of_day or 0.0) / 100.0), 2)
            else:
                calc = 0.0
            line.descuento_calculado = calc
            if line.ajuste_retardo == "perdonado":
                line.descuento_final = 0.0
            elif line.ajuste_retardo == "monto_fijo":
                line.descuento_final = max(line.monto_descuento_personalizado or 0.0, 0.0)
            else:
                line.descuento_final = calc

    @api.onchange("ajuste_retardo")
    def _onchange_ajuste_retardo(self):
        if self.ajuste_retardo == "monto_fijo" and not self.monto_descuento_personalizado:
            self.monto_descuento_personalizado = self.descuento_calculado

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get("allow_nomina_confirm"):
            Pago = self.env["hr.pago.empleado"]
            for vals in vals_list:
                if vals.get("pago_id"):
                    pago = Pago.browse(vals["pago_id"])
                    if pago.exists() and pago.estado != "borrador":
                        raise UserError(_(
                            "No puedes agregar líneas de asistencia a un recibo que no está en Borrador (%s).",
                            pago.name,
                        ))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get("allow_nomina_confirm"):
            for line in self:
                if line.pago_id.estado != "borrador":
                    raise UserError(_(
                        "No puedes modificar líneas de asistencia de un recibo que no está en Borrador (%s).",
                        line.pago_id.name,
                    ))
        return super().write(vals)

    def unlink(self):
        if not self.env.context.get("allow_nomina_confirm"):
            for line in self:
                if line.pago_id.estado != "borrador":
                    raise UserError(_(
                        "No puedes eliminar líneas de asistencia de un recibo que no está en Borrador (%s).",
                        line.pago_id.name,
                    ))
        return super().unlink()


class HrPagoEmpleadoAbono(models.Model):
    _name = "hr.pago.empleado.abono"
    _description = "Abono a Préstamo / Pieza desde Nómina"
    _order = "id asc"

    pago_id = fields.Many2one(
        "hr.pago.empleado",
        string="Recibo de nómina",
        required=True,
        ondelete="cascade",
        index=True,
    )
    semana_id = fields.Many2one(
        "hr.nomina.semana",
        string="Semana",
        related="pago_id.semana_id",
        store=True,
        index=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        related="pago_id.employee_id",
        store=True,
        readonly=True,
    )
    pago_estado = fields.Selection(
        related="pago_id.estado",
        string="Estado recibo",
        readonly=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="pago_id.currency_id",
        readonly=True,
    )
    company_id = fields.Many2one(
        "res.company",
        related="pago_id.company_id",
        readonly=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        related="pago_id.partner_id",
        readonly=True,
    )
    account_id = fields.Many2one(
        "pos.customer.account",
        string="Préstamo / Saldo POS",
        required=True,
        ondelete="restrict",
    )
    account_type = fields.Selection(related="account_id.account_type", string="Tipo", readonly=True)
    concept = fields.Char(related="account_id.concept", string="Concepto", readonly=True)
    agreed_amount = fields.Monetary(
        string="Abono acordado",
        related="account_id.agreed_installment_amount",
        readonly=True,
    )
    _sql_constraints = [
        (
            "unique_pago_account",
            "UNIQUE(pago_id, account_id)",
            "No puedes repetir la misma cuenta/préstamo dos veces en un mismo recibo.",
        ),
    ]

    remaining_before_snap = fields.Monetary(
        string="Saldo previo (congelado)",
        currency_field="currency_id",
        copy=False,
        readonly=True,
    )
    remaining_after_snap = fields.Monetary(
        string="Saldo restante (congelado)",
        currency_field="currency_id",
        copy=False,
        readonly=True,
    )
    has_balance_snapshot = fields.Boolean(
        string="Tiene snapshot de saldo",
        default=False,
        copy=False,
        readonly=True,
    )
    remaining_before = fields.Monetary(
        string="Saldo actual",
        currency_field="currency_id",
        compute="_compute_balances",
    )
    amount = fields.Monetary(
        string="Abono a descontar",
        currency_field="currency_id",
        required=True,
        default=0.0,
    )
    remaining_after = fields.Monetary(
        string="Saldo restante",
        currency_field="currency_id",
        compute="_compute_balances",
    )
    payment_id = fields.Many2one(
        "pos.customer.account.payment",
        string="Abono aplicado",
        readonly=True,
        ondelete="set null",
    )

    @api.constrains("account_id", "pago_id", "amount")
    def _check_account_integrity(self):
        for line in self:
            if line.amount < 0:
                raise ValidationError(_("El abono no puede ser negativo."))
            if not line.account_id or not line.pago_id:
                continue
            acc = line.account_id
            pago = line.pago_id
            if acc.company_id != pago.company_id:
                raise ValidationError(_(
                    "La cuenta %(ref)s pertenece a otra empresa (%(acc_co)s ≠ %(pago_co)s).",
                    ref=acc.reference,
                    acc_co=acc.company_id.name,
                    pago_co=pago.company_id.name,
                ))
            if acc.currency_id != pago.currency_id:
                raise ValidationError(_(
                    "La cuenta %(ref)s usa una moneda distinta a la del recibo.",
                    ref=acc.reference,
                ))
            partner = pago.employee_id._get_account_partner() if pago.employee_id else False
            if not partner or acc.partner_id != partner:
                raise ValidationError(_(
                    "La cuenta %(ref)s no pertenece al empleado %(emp)s.",
                    ref=acc.reference,
                    emp=pago.employee_id.name if pago.employee_id else "",
                ))

    @api.depends(
        "account_id.remaining_amount",
        "amount",
        "payment_id",
        "has_balance_snapshot",
        "remaining_before_snap",
        "remaining_after_snap",
    )
    def _compute_balances(self):
        for line in self:
            if line.has_balance_snapshot:
                line.remaining_before = line.remaining_before_snap
                line.remaining_after = line.remaining_after_snap
            elif line.payment_id:
                after = line.account_id.remaining_amount
                before = after + line.amount
                line.remaining_before = before
                line.remaining_after = after
            else:
                before = line.account_id.remaining_amount if line.account_id else 0.0
                after = max(before - (line.amount or 0.0), 0.0)
                line.remaining_before = before
                line.remaining_after = after

    @api.onchange("account_id")
    def _onchange_account_id(self):
        for line in self:
            if line.account_id:
                line.amount = line.account_id._get_suggested_payment_amount()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get("allow_nomina_confirm"):
            Pago = self.env["hr.pago.empleado"]
            for vals in vals_list:
                if vals.get("pago_id"):
                    pago = Pago.browse(vals["pago_id"])
                    if pago.exists() and pago.estado != "borrador":
                        raise UserError(_(
                            "No puedes agregar abonos a un recibo que no está en Borrador (%s).",
                            pago.name,
                        ))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get("allow_nomina_confirm"):
            for line in self:
                if line.pago_id.estado != "borrador":
                    raise UserError(_(
                        "No puedes modificar abonos de un recibo que no está en Borrador (%s).",
                        line.pago_id.name,
                    ))
        return super().write(vals)

    def unlink(self):
        if not self.env.context.get("allow_nomina_confirm"):
            for line in self:
                if line.pago_id.estado != "borrador":
                    raise UserError(_(
                        "No puedes eliminar abonos de un recibo que no está en Borrador (%s).",
                        line.pago_id.name,
                    ))
        return super().unlink()


class HrPagoEmpleadoAjuste(models.Model):
    _name = "hr.pago.empleado.ajuste"
    _description = "Otro bono o deducción de nómina"
    _order = "id asc"

    pago_id = fields.Many2one(
        "hr.pago.empleado",
        string="Recibo de nómina",
        required=True,
        ondelete="cascade",
        index=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="pago_id.currency_id",
        readonly=True,
    )
    tipo = fields.Selection(
        [
            ("percepcion", "Bono / Percepción (+)"),
            ("deduccion", "Deducción (-)"),
        ],
        string="Tipo",
        required=True,
        default="percepcion",
    )
    concepto = fields.Char(string="Concepto", required=True)
    monto = fields.Monetary(string="Monto", currency_field="currency_id", required=True, default=0.0)
    panes_corte_linea_id = fields.Many2one(
        "hr.panes.corte.linea",
        string="Línea de corte de panes",
        ondelete="set null",
        copy=False,
    )
    bono_programado_id = fields.Many2one(
        "hr.empleado.bono.programado",
        string="Bono programado",
        ondelete="set null",
        copy=False,
    )

    @api.constrains("monto")
    def _check_monto(self):
        for rec in self:
            if rec.monto < 0:
                raise ValidationError(_("El monto no puede ser negativo."))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get("allow_nomina_confirm"):
            Pago = self.env["hr.pago.empleado"]
            for vals in vals_list:
                if vals.get("pago_id"):
                    pago = Pago.browse(vals["pago_id"])
                    if pago.exists() and pago.estado != "borrador":
                        raise UserError(_(
                            "No puedes agregar bonos/deducciones a un recibo que no está en Borrador (%s).",
                            pago.name,
                        ))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get("allow_nomina_confirm"):
            for rec in self:
                if rec.pago_id.estado != "borrador":
                    raise UserError(_(
                        "No puedes modificar bonos/deducciones de un recibo que no está en Borrador (%s).",
                        rec.pago_id.name,
                    ))
        return super().write(vals)

    def unlink(self):
        if not self.env.context.get("allow_nomina_confirm"):
            for rec in self:
                if rec.pago_id.estado != "borrador":
                    raise UserError(_(
                        "No puedes eliminar bonos/deducciones de un recibo que no está en Borrador (%s).",
                        rec.pago_id.name,
                    ))
        return super().unlink()
