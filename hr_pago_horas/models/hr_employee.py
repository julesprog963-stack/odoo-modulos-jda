import calendar
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from dateutil.relativedelta import relativedelta
import pytz

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from odoo.addons.hr_zk_adms.models.hr_attendance import _to_local_dt


class HrEmpleadoHorarioVigencia(models.Model):
    _name = "hr.empleado.horario.vigencia"
    _description = "Horario Temporal por Rango de Fechas"
    _order = "date_from desc, id desc"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="cascade",
        index=True,
    )
    calendar_id = fields.Many2one(
        "resource.calendar",
        string="Horario temporal",
        required=True,
        ondelete="restrict",
    )
    date_from = fields.Date(string="Desde", required=True)
    date_to = fields.Date(string="Hasta", required=True)
    motivo = fields.Char(string="Motivo")

    @api.constrains("date_from", "date_to", "employee_id")
    def _check_dates_no_overlap(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise ValidationError(_("La fecha 'Hasta' no puede ser anterior a 'Desde'."))
            overlap = self.search([
                ("id", "!=", rec.id),
                ("employee_id", "=", rec.employee_id.id),
                ("date_from", "<=", rec.date_to),
                ("date_to", ">=", rec.date_from),
            ], limit=1)
            if overlap:
                raise ValidationError(_(
                    "El rango %(f1)s – %(t1)s se empalma con otro horario temporal del empleado (%(f2)s – %(t2)s).",
                    f1=rec.date_from,
                    t1=rec.date_to,
                    f2=overlap.date_from,
                    t2=overlap.date_to,
                ))


class HrEmpleadoBonoProgramado(models.Model):
    _name = "hr.empleado.bono.programado"
    _description = "Bono o Deducción Programada por Empleado"
    _order = "employee_id asc, id asc"

    active = fields.Boolean(string="Activo", default=True)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Empresa",
        related="employee_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Moneda",
        related="company_id.currency_id",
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
    monto = fields.Monetary(
        string="Monto",
        currency_field="currency_id",
        required=True,
        default=0.0,
    )
    frecuencia = fields.Selection(
        [
            ("first_sunday_month", "Primer domingo del mes"),
            ("last_sunday_month", "Último domingo del mes"),
            ("weekly", "Todas las semanas"),
            ("day_of_month", "Día específico del mes"),
            ("once", "Una sola vez (fecha)"),
        ],
        string="Frecuencia",
        required=True,
        default="first_sunday_month",
    )
    dia_mes = fields.Integer(
        string="Día del mes",
        default=1,
        help="Para frecuencia 'Día específico del mes' (1–31). En meses más cortos usa el último día del mes.",
    )
    fecha_unica = fields.Date(
        string="Fecha",
        help="Para frecuencia 'Una sola vez'.",
    )
    date_from = fields.Date(
        string="Vigente desde",
        help="Opcional: déjalo vacío para aplicar siempre.",
    )
    date_to = fields.Date(
        string="Vigente hasta",
        help="Opcional: déjalo vacío para sin fecha de fin.",
    )

    @api.constrains("monto", "date_from", "date_to", "frecuencia", "dia_mes", "fecha_unica")
    def _check_values(self):
        for rec in self:
            if rec.monto <= 0:
                raise ValidationError(_("El monto del bono/deducción programada debe ser mayor que cero."))
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError(_("La fecha 'Vigente hasta' no puede ser anterior a 'Vigente desde'."))
            if rec.frecuencia == "day_of_month" and not (1 <= (rec.dia_mes or 0) <= 31):
                raise ValidationError(_("El día del mes debe estar entre 1 y 31."))
            if rec.frecuencia == "once" and not rec.fecha_unica:
                raise ValidationError(_("Indica la fecha para un bono/deducción de 'Una sola vez'."))

    def matches_period(self, p_from, p_to):
        """Indica si este bono/deducción programado aplica a la semana [p_from, p_to]."""
        self.ensure_one()
        if not self.active or not p_from or not p_to or p_to < p_from:
            return False
        eff_from = max(p_from, self.date_from) if self.date_from else p_from
        eff_to = min(p_to, self.date_to) if self.date_to else p_to
        if eff_from > eff_to:
            return False

        if self.frecuencia == "weekly":
            return True
        if self.frecuencia == "once":
            return bool(self.fecha_unica and eff_from <= self.fecha_unica <= eff_to)

        cur = eff_from
        while cur <= eff_to:
            if self.frecuencia == "first_sunday_month":
                if cur.weekday() == 6 and 1 <= cur.day <= 7:
                    return True
            elif self.frecuencia == "last_sunday_month":
                if cur.weekday() == 6 and (cur + timedelta(days=7)).month != cur.month:
                    return True
            elif self.frecuencia == "day_of_month":
                last_dom = calendar.monthrange(cur.year, cur.month)[1]
                target_dom = min(self.dia_mes or 1, last_dom)
                if cur.day == target_dom:
                    return True
            cur += timedelta(days=1)
        return False


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    pago_por_horas = fields.Monetary(
        string="Pago por Hora",
        currency_field="currency_id",
        groups="hr.group_hr_user",
        help="Tarifa base por hora trabajada para calcular la nómina de este empleado.",
    )
    late_rule_id = fields.Many2one(
        "hr.retardo.regla",
        string="Regla de retardos",
        groups="hr.group_hr_user",
        help="Si se deja vacío, se aplica la regla marcada por defecto en la empresa.",
    )
    horario_contratado_id = fields.Many2one(
        "resource.calendar",
        string="Horario contratado",
        groups="hr.group_hr_user",
        help="Horario base pactado por contrato (usado al elegir 'Usar como vacaciones contrato'). "
             "Si se deja vacío, usa 'Horas laborales'.",
    )
    cuenta_partner_id = fields.Many2one(
        "res.partner",
        string="Cuenta de Saldos (Préstamos / Piezas)",
        groups="hr.group_hr_user",
        help="Opcional: déjalo vacío si el empleado usa su propio contacto de trabajo. "
             "Por defecto muestra solo contactos de empleados activos.",
    )
    mostrar_todos_contactos_saldos = fields.Boolean(
        string="Mostrar todos los contactos",
        default=False,
        store=False,
        groups="hr.group_hr_user",
        help="Actívalo solo si necesitas vincular un contacto duplicado en Punto de venta que aún no esté asociado a un empleado.",
    )
    allowed_cuenta_partner_ids = fields.Many2many(
        "res.partner",
        compute="_compute_allowed_cuenta_partner_ids",
        groups="hr.group_hr_user",
    )
    horario_vigencia_ids = fields.One2many(
        "hr.empleado.horario.vigencia",
        "employee_id",
        string="Horarios por fecha",
        groups="hr.group_hr_user",
    )
    bono_programado_ids = fields.One2many(
        "hr.empleado.bono.programado",
        "employee_id",
        string="Bonos / deducciones programados",
        groups="hr.group_hr_user",
    )
    cuenta_saldo_pendiente = fields.Monetary(
        string="Saldo pendiente",
        currency_field="currency_id",
        compute="_compute_cuenta_saldo_pendiente",
        groups="hr.group_hr_user",
    )
    fecha_ingreso = fields.Date(
        string="Fecha de ingreso",
        groups="hr.group_hr_user",
        help="Fecha de inicio laboral para calcular antigüedad y corte de vacaciones LFT.",
    )
    vacaciones_tipo = fields.Selection(
        [
            ("art_76", "Fijo / continuo (Art. 76 — por antigüedad)"),
            ("art_77", "Discontinuo / temporada (Art. 77 — proporcional a días asistidos)"),
        ],
        string="Esquema de vacaciones (LFT)",
        default="art_76",
        groups="hr.group_hr_user",
    )
    vacaciones_corte = fields.Selection(
        [
            ("rule", "Según regla general"),
            ("auto", "Automático (>1 año: anual · ≤1 año: aniversario)"),
            ("anual", "Corte anual (1 ene – 31 dic)"),
            ("aniversario", "Por aniversario laboral"),
        ],
        string="Corte de vacaciones",
        default="rule",
        groups="hr.group_hr_user",
    )
    vacaciones_regla_id = fields.Many2one(
        "hr.vacaciones.regla",
        string="Regla de vacaciones (LFT)",
        groups="hr.group_hr_user",
        help="Si se deja vacío, se aplica la regla de vacaciones por defecto de la empresa.",
    )
    antiguedad_anios = fields.Float(
        string="Antigüedad (años)",
        digits=(16, 1),
        compute="_compute_vacaciones_info",
        groups="hr.group_hr_user",
    )
    vacaciones_corte_efectivo = fields.Selection(
        [
            ("anual", "Corte anual (1 ene – 31 dic)"),
            ("aniversario", "Aniversario laboral"),
        ],
        string="Corte efectivo actual",
        compute="_compute_vacaciones_info",
        groups="hr.group_hr_user",
    )
    dias_asistidos_anio_actual = fields.Integer(
        string="Días asistidos (este año)",
        compute="_compute_dias_asistidos_anuales",
        groups="hr.group_hr_user",
        help="Días calendario distintos con checada en el año actual (mañana y tarde cuentan como 1 solo día).",
    )
    dias_asistidos_anio_anterior = fields.Integer(
        string="Días asistidos (año pasado)",
        compute="_compute_dias_asistidos_anuales",
        groups="hr.group_hr_user",
        help="Días calendario distintos con checada en el año anterior (base para Art. 77 y aguinaldo).",
    )

    @api.depends("fecha_ingreso", "vacaciones_corte", "vacaciones_regla_id", "company_id")
    def _compute_vacaciones_info(self):
        today = fields.Date.context_today(self)
        Regla = self.env["hr.vacaciones.regla"]
        for emp in self:
            if not emp.fecha_ingreso:
                emp.antiguedad_anios = 0.0
                emp.vacaciones_corte_efectivo = False
                continue
            diff = relativedelta(today, emp.fecha_ingreso)
            emp.antiguedad_anios = round(max((today - emp.fecha_ingreso).days / 365.25, 0.0), 1)
            rule = emp.vacaciones_regla_id or Regla.get_default_rule(emp.company_id or self.env.company)
            if rule:
                emp.vacaciones_corte_efectivo = rule.resolve_cutoff_mode(emp, ref_date=today)
            else:
                emp.vacaciones_corte_efectivo = "anual" if diff.years >= 1 else "aniversario"

    def _compute_dias_asistidos_anuales(self):
        today = fields.Date.context_today(self)
        cur_year = today.year
        prev_year = cur_year - 1
        emp_ids = [eid for eid in self.ids if eid]
        if not emp_ids:
            for emp in self:
                emp.dias_asistidos_anio_actual = 0
                emp.dias_asistidos_anio_anterior = 0
            return
        start_bound = datetime.combine(date(prev_year, 1, 1) - timedelta(days=1), time.min)
        end_bound = datetime.combine(date(cur_year, 12, 31) + timedelta(days=1), time.max)
        atts = self.env["hr.attendance"].sudo().search([
            ("employee_id", "in", emp_ids),
            ("check_in", ">=", start_bound),
            ("check_in", "<=", end_bound),
        ])
        tz_by_emp = {
            emp.id: (emp.tz or self.env.user.tz or "America/Mexico_City")
            for emp in self
        }
        cur_days = defaultdict(set)
        prev_days = defaultdict(set)
        for att in atts:
            eid = att.employee_id.id
            tz_name = tz_by_emp.get(eid) or "America/Mexico_City"
            local_d = _to_local_dt(att.check_in, tz_name).date()
            if local_d.year == cur_year:
                cur_days[eid].add(local_d)
            elif local_d.year == prev_year:
                prev_days[eid].add(local_d)
        for emp in self:
            emp.dias_asistidos_anio_actual = len(cur_days.get(emp.id, ()))
            emp.dias_asistidos_anio_anterior = len(prev_days.get(emp.id, ()))

    def _reconcile_worked_vacation_day(self, work_date):
        """Si el empleado registró asistencia en `work_date` y tenía vacaciones LFT aprobadas
        que cubran esa fecha, rechaza la solicitud (si era de 1 día) o la divide excluyendo
        `work_date` (si era de varios días) para devolver el día automáticamente al saldo.
        """
        self.ensure_one()
        if not work_date:
            return False
        Leave = self.env["hr.leave"].sudo()
        leaves = Leave.search([
            ("employee_id", "=", self.id),
            ("state", "=", "validate"),
            ("holiday_status_id.es_vacaciones_lft", "=", True),
            ("request_date_from", "<=", work_date),
            ("request_date_to", ">=", work_date),
        ])
        if not leaves:
            return False

        refunded = False
        Attendance = self.env["hr.attendance"].sudo()
        tz_name = self.tz or self.env.user.tz or "America/Mexico_City"
        tz = pytz.timezone(tz_name)
        day_start_utc = tz.localize(datetime.combine(work_date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        day_end_utc = tz.localize(datetime.combine(work_date, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        day_atts = Attendance.search([
            ("employee_id", "=", self.id),
            ("check_in", ">=", day_start_utc),
            ("check_in", "<=", day_end_utc),
        ])
        for lv in leaves:
            if lv.request_unit_half and lv.date_from and lv.date_to:
                overlaps = any(
                    (att.check_in < lv.date_to and att.check_out > lv.date_from)
                    if att.check_out
                    else (lv.date_from <= att.check_in < lv.date_to)
                    for att in day_atts
                )
                if not overlaps:
                    continue
            orig_from = lv.request_date_from
            orig_to = lv.request_date_to
            if orig_from == orig_to:
                lv.action_refuse()
                lv.message_post(body=_(
                    "Vacación devuelta automáticamente al saldo porque el empleado registró asistencia el %s.",
                    work_date,
                ))
                refunded = True
                continue

            # Solicitud de varios días: rechaza la original y recrea los sub-rangos sin `work_date`
            common_vals = {
                "name": lv.name,
                "employee_id": self.id,
                "holiday_status_id": lv.holiday_status_id.id,
                "vacaciones_modo_pago": lv.vacaciones_modo_pago or "contrato",
                "incluir_prima_vacacional": lv.incluir_prima_vacacional,
                "prima_vacacional_pct": lv.prima_vacacional_pct,
            }
            lv.action_refuse()
            lv.message_post(body=_(
                "Vacación ajustada automáticamente porque el empleado registró asistencia el %s; "
                "se conservaron los demás días en nuevas solicitudes.",
                work_date,
            ))
            sub_ranges = []
            if orig_from < work_date:
                sub_ranges.append((orig_from, work_date - timedelta(days=1)))
            if work_date < orig_to:
                sub_ranges.append((work_date + timedelta(days=1), orig_to))
            for d_from, d_to in sub_ranges:
                try:
                    with self.env.cr.savepoint():
                        new_lv = Leave.create({
                            **common_vals,
                            "request_date_from": d_from,
                            "request_date_to": d_to,
                        })
                        if new_lv.number_of_days > 0:
                            if new_lv.state in ("draft", "confirm", "validate1"):
                                new_lv.action_validate()
                        else:
                            new_lv.unlink()
                except ValidationError:
                    continue
            refunded = True
        return refunded

    def _count_distinct_attendance_days(self, date_from, date_to):
        """Cuenta los días calendario locales distintos con al menos una checada en hr.attendance."""
        self.ensure_one()
        if not date_from or not date_to or date_to < date_from:
            return 0
        tz_name = self.tz or self.env.user.tz or "America/Mexico_City"
        tz = pytz.timezone(tz_name)
        start_utc = tz.localize(datetime.combine(date_from, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        end_utc = tz.localize(datetime.combine(date_to, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        atts = self.env["hr.attendance"].sudo().search([
            ("employee_id", "=", self.id),
            ("check_in", ">=", start_utc),
            ("check_in", "<=", end_utc),
        ])
        distinct_days = set()
        for att in atts:
            local_d = _to_local_dt(att.check_in, tz_name).date()
            if date_from <= local_d <= date_to:
                distinct_days.add(local_d)
        return len(distinct_days)

    def _get_account_partner(self):
        self.ensure_one()
        return self.cuenta_partner_id or self.work_contact_id or self.user_id.partner_id

    @api.depends("mostrar_todos_contactos_saldos", "cuenta_partner_id")
    def _compute_allowed_cuenta_partner_ids(self):
        Partner = self.env["res.partner"].sudo()
        emp_partner_ids = set(self.env["pos.customer.account"].sudo()._get_employee_partner_ids())
        for emp in self:
            if emp.mostrar_todos_contactos_saldos:
                # El dominio XML deja la lista sin restringir cuando este toggle está activo.
                emp.allowed_cuenta_partner_ids = Partner.browse()
            else:
                ids = set(emp_partner_ids)
                if emp.cuenta_partner_id:
                    ids.add(emp.cuenta_partner_id.id)
                emp.allowed_cuenta_partner_ids = Partner.browse(list(ids))

    def _get_contract_calendar(self):
        """Devuelve el horario contratado del empleado (fallback a Horas laborales)."""
        self.ensure_one()
        return self.horario_contratado_id or self.resource_calendar_id or self.company_id.resource_calendar_id

    def _get_contract_weekly_hours(self, rule=None):
        """Suma las horas semanales del Horario contratado aplicando reglas diarias (ej. domingo 6 h)."""
        self.ensure_one()
        contract_cal = self._get_contract_calendar()
        if not contract_cal:
            return 0.0
        if rule is None:
            rule = self.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(
                self.company_id or self.env.company
            )
        ref_monday = datetime(2026, 12, 14).date()
        tz = pytz.timezone(self.tz or contract_cal.tz or "America/Mexico_City")
        Pago = self.env["hr.pago.empleado"]
        total = 0.0
        for dow in range(7):
            d = ref_monday + timedelta(days=dow)
            slots = Pago._get_calendar_day_slots(contract_cal, d, tz, rule=rule)
            total += sum(s["hours"] for s in slots)
        return round(total, 2)

    def _compute_art89_average_daily_hours(self, ref_date, rule=None, max_days=30):
        """Calcula el promedio diario de horas trabajadas (Art. 89 LFT) sobre los últimos `max_days`
        días efectivamente trabajados estrictamente anteriores a `ref_date`.

        Prioriza líneas ya calculadas en `hr.pago.empleado.linea` (prefiriendo recibos pagados sobre
        borradores) y completa fechas faltantes desde `hr.attendance` cerradas.
        Retorna `(promedio_horas, dias_usados)`.
        """
        self.ensure_one()
        if not ref_date or max_days <= 0:
            return 0.0, 0

        worked_statuses = ("ok", "late", "early_exit", "late_and_early", "continuous", "extra_day")
        hours_by_date = {}

        # Fuente 1: líneas de nómina ya calculadas (borrador / pagado) con ventana acotada
        lookback_start = ref_date - timedelta(days=max(max_days * 4, 120))
        lines = self.env["hr.pago.empleado.linea"].sudo().search([
            ("pago_id.employee_id", "=", self.id),
            ("pago_id.estado", "in", ("borrador", "pagado")),
            ("work_date", ">=", lookback_start),
            ("work_date", "<", ref_date),
            ("status", "in", worked_statuses),
            ("horas_pagables", ">", 0),
        ], order="work_date desc, id desc", limit=max_days * 12)
        best_receipt_by_date = {}
        line_hours_by_date_pago = defaultdict(float)
        for line in lines:
            d = line.work_date
            rank = (1 if line.pago_id.estado == "pagado" else 0, line.pago_id.id)
            prev = best_receipt_by_date.get(d)
            if prev is None or rank > prev[0]:
                best_receipt_by_date[d] = (rank, line.pago_id.id)
            line_hours_by_date_pago[(d, line.pago_id.id)] += line.horas_pagables

        for d, (_rank, pago_id) in best_receipt_by_date.items():
            total_h = line_hours_by_date_pago.get((d, pago_id), 0.0)
            if total_h > 0:
                hours_by_date[d] = total_h

        # Fuente 2: checadas cerradas en hr.attendance para fechas sin recibo
        tz_name = self.tz or self.env.user.tz or "America/Mexico_City"
        tz = pytz.timezone(tz_name)
        ref_start_utc = tz.localize(datetime.combine(ref_date, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        lookback_utc = tz.localize(datetime.combine(lookback_start, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        atts = self.env["hr.attendance"].sudo().search([
            ("employee_id", "=", self.id),
            ("check_in", ">=", lookback_utc),
            ("check_in", "<", ref_start_utc),
            ("check_out", "!=", False),
            ("zk_incomplete_checkout", "=", False),
        ], order="check_in desc", limit=max_days * 12)

        atts_by_date = defaultdict(list)
        for att in atts:
            local_d = _to_local_dt(att.check_in, tz_name).date()
            if local_d < ref_date and local_d not in hours_by_date:
                atts_by_date[local_d].append(att)

        if atts_by_date:
            Pago = self.env["hr.pago.empleado"]
            if rule is None:
                rule = self.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(
                    self.company_id or self.env.company
                )
            tol_h = ((rule.early_exit_tolerance_minutes if rule else 5) or 0) / 60.0
            cap_extra = bool(rule.cap_extra_minutes) if rule else True
            for d, day_atts in atts_by_date.items():
                raw_h = sum(max((a.check_out - a.check_in).total_seconds() / 3600.0, 0.0) for a in day_atts)
                if raw_h <= 0:
                    continue
                cal = self._get_calendar_for_date(d)
                slots = Pago._get_calendar_day_slots(cal, d, tz, rule=rule) if cal else []
                if slots:
                    sched_h = sum(s["hours"] for s in slots)
                    real_sched_h = sum(s["real_hours"] for s in slots)
                    if cap_extra:
                        if raw_h >= real_sched_h - tol_h:
                            day_h = sched_h
                        else:
                            day_h = max(min(sched_h - (real_sched_h - raw_h), sched_h), 0.0)
                    else:
                        day_h = raw_h + max(sched_h - real_sched_h, 0.0)
                else:
                    day_h = raw_h
                if day_h > 0:
                    hours_by_date[d] = day_h

        if not hours_by_date:
            return 0.0, 0

        recent_dates = sorted(hours_by_date.keys(), reverse=True)[:max_days]
        total = sum(hours_by_date[d] for d in recent_dates)
        days_used = len(recent_dates)
        return round(total / days_used, 2), days_used

    def _get_calendar_for_date(self, target_date):
        """Devuelve el horario vigente para una fecha específica (respetando cambios temporales)."""
        self.ensure_one()
        if target_date and self.horario_vigencia_ids:
            override = self.horario_vigencia_ids.filtered(
                lambda r: r.date_from <= target_date <= r.date_to
            )[:1]
            if override:
                return override.calendar_id
        return self.resource_calendar_id or self.company_id.resource_calendar_id

    def _compute_cuenta_saldo_pendiente(self):
        partner_by_emp = {emp.id: emp._get_account_partner() for emp in self}
        partner_ids = {p.id for p in partner_by_emp.values() if p}
        company_ids = {emp.company_id.id for emp in self if emp.company_id}
        totals = {}
        if partner_ids and company_ids:
            Account = self.env["pos.customer.account"].sudo()
            groups = Account._read_group(
                [
                    ("partner_id", "in", list(partner_ids)),
                    ("company_id", "in", list(company_ids)),
                    ("state", "=", "open"),
                ],
                groupby=["partner_id", "company_id"],
                aggregates=["remaining_amount:sum"],
            )
            for partner, company, rem_sum in groups:
                totals[(partner.id, company.id)] = rem_sum or 0.0
        for emp in self:
            partner = partner_by_emp.get(emp.id)
            if not partner or not emp.company_id:
                emp.cuenta_saldo_pendiente = 0.0
            else:
                emp.cuenta_saldo_pendiente = totals.get((partner.id, emp.company_id.id), 0.0)

    def action_open_customer_accounts(self):
        self.ensure_one()
        partner = self._get_account_partner()
        domain = [("company_id", "=", self.company_id.id)]
        ctx = {"search_default_open": 1, "default_account_type": "loan"}
        if partner:
            domain.append(("partner_id", "=", partner.id))
            ctx["default_partner_id"] = partner.id
        return {
            "type": "ir.actions.act_window",
            "name": _("Saldos y Préstamos - %s", self.name),
            "res_model": "pos.customer.account",
            "view_mode": "tree,form",
            "domain": domain,
            "context": ctx,
        }
