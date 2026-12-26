import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.hr_zk_adms.models.hr_attendance import _to_local_dt

_logger = logging.getLogger(__name__)


class HrLeaveType(models.Model):
    _inherit = "hr.leave.type"

    es_vacaciones_lft = fields.Boolean(
        string="Vacaciones pagadas (LFT)",
        default=False,
        help="Si se marca, las solicitudes aprobadas de este tipo se pagan en la nómina semanal "
             "(no marcan falta) y permiten activar el checkbox de Prima Vacacional.",
    )


class HrLeaveAllocation(models.Model):
    _inherit = "hr.leave.allocation"

    lft_origen = fields.Selection(
        [
            ("manual", "Entrada manual (arranque)"),
            ("lft_auto", "Cálculo automático LFT"),
        ],
        string="Origen de días",
        default="manual",
    )
    lft_regla_id = fields.Many2one(
        "hr.vacaciones.regla",
        string="Regla LFT",
        groups="hr.group_hr_user",
    )
    lft_tipo = fields.Selection(
        [
            ("art_76", "Fijo / continuo (Art. 76)"),
            ("art_77", "Discontinuo / temporada (Art. 77)"),
        ],
        string="Esquema LFT",
        groups="hr.group_hr_user",
    )
    lft_corte = fields.Selection(
        [
            ("anual", "Corte anual (1 ene – 31 dic)"),
            ("aniversario", "Aniversario laboral"),
        ],
        string="Tipo de corte",
        groups="hr.group_hr_user",
    )
    lft_anio = fields.Integer(
        string="Año de otorgamiento",
        default=lambda self: fields.Date.context_today(self).year,
        groups="hr.group_hr_user",
    )
    lft_periodo_desde = fields.Date(string="Evaluado desde", readonly=True, groups="hr.group_hr_user")
    lft_periodo_hasta = fields.Date(string="Evaluado hasta", readonly=True, groups="hr.group_hr_user")
    lft_antiguedad_anios = fields.Integer(string="Años cumplidos", readonly=True, groups="hr.group_hr_user")
    lft_dias_asistidos_manual = fields.Integer(
        string="Días asistidos (manual)",
        default=0,
        groups="hr.group_hr_user",
        help="Para Art. 77 sin checador completo del año anterior: captura cuántos días vino (ej. 120) "
             "y pulsa 'Calcular según LFT' para que Odoo saque automáticamente la proporción.",
    )
    lft_dias_asistidos = fields.Integer(string="Días asistidos (evaluados)", readonly=True, groups="hr.group_hr_user")
    lft_dias_tabla = fields.Float(string="Días tabla LFT", digits=(16, 2), readonly=True, groups="hr.group_hr_user")
    lft_dias_calculados = fields.Float(string="Días calculados LFT", digits=(16, 2), readonly=True, groups="hr.group_hr_user")
    lft_fecha_limite_otorgamiento = fields.Date(
        string="Límite otorgamiento (Art. 81)",
        readonly=True,
        groups="hr.group_hr_user",
    )
    lft_fecha_prescripcion = fields.Date(
        string="Prescripción (Art. 81/516)",
        readonly=True,
        groups="hr.group_hr_user",
    )
    es_vacaciones_lft = fields.Boolean(
        related="holiday_status_id.es_vacaciones_lft",
        readonly=True,
    )

    def action_compute_lft(self):
        """Calcula los días de vacaciones LFT (Art. 76 o Art. 77) y llena la asignación vanilla."""
        for rec in self:
            if rec.state == "validate":
                raise UserError(_("No puedes recalcular una asignación ya validada."))
            if rec.holiday_type != "employee":
                raise UserError(_("El cálculo LFT solo aplica en modo 'Por empleado'."))
            emp = rec.employee_id
            if not emp and len(rec.employee_ids) == 1:
                emp = rec.employee_ids[0]
            if not emp:
                raise UserError(_(
                    "Selecciona exactamente un empleado para calcular aquí, o usa "
                    "'Nómina › Vacaciones › Calcular vacaciones LFT' para varios empleados."
                ))
            company = emp.company_id or self.env.company
            rule = rec.lft_regla_id or emp.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(company)
            if not rule:
                raise UserError(_("No hay una regla de vacaciones LFT configurada para la empresa."))

            year = rec.lft_anio or fields.Date.context_today(rec).year
            manual_days = rec.lft_dias_asistidos_manual if rec.lft_dias_asistidos_manual > 0 else None
            res = rule.compute_period_and_days(
                emp,
                target_year=year,
                ref_date=fields.Date.context_today(rec),
                count_attendances=True,
                manual_attended_days=manual_days,
            )
            leave_type = rec.holiday_status_id or rule.leave_type_id
            if not leave_type:
                leave_type = self.env["hr.leave.type"].search([("es_vacaciones_lft", "=", True)], limit=1)
            if not leave_type:
                raise UserError(_("Configura un tipo de ausencia marcado como 'Vacaciones pagadas (LFT)'."))

            note_parts = [
                _("Cálculo %(tipo)s (corte %(corte)s) · Periodo evaluado: %(d1)s a %(d2)s",
                  tipo="Art. 77" if res["vac_type"] == "art_77" else "Art. 76",
                  corte=res["cutoff"],
                  d1=res["eval_start"],
                  d2=res["eval_end"]),
                _("Años cumplidos: %s · Días tabla LFT: %.2f", res["years_completed"], res["table_days"]),
            ]
            if res["vac_type"] == "art_77":
                source_txt = _("captura manual") if manual_days else _("checador")
                note_parts.append(
                    _("Días asistidos (%(src)s): %(d)s / base %(b)s → %(f).2f días",
                      src=source_txt,
                      d=res["attended_days"],
                      b=rule.dias_base_anio_art77,
                      f=res["final_days"])
                )
            if res["vac_type"] == "art_77" and res["attended_days"] == 0:
                note_parts.append(_("Aviso: 0 checadas en el periodo; captura 'Días asistidos (manual)' y vuelve a calcular."))

            label = _("Vacaciones LFT %s — %s", year, emp.name)
            rec.write({
                "name": label,
                "private_name": label,
                "holiday_status_id": leave_type.id,
                "allocation_type": "regular",
                "employee_id": emp.id,
                "date_from": res["grant_start"],
                "date_to": res["expiry_date"],
                "number_of_days": res["final_days"],
                "lft_origen": "lft_auto",
                "lft_regla_id": rule.id,
                "lft_tipo": res["vac_type"],
                "lft_corte": res["cutoff"],
                "lft_anio": year,
                "lft_periodo_desde": res["eval_start"],
                "lft_periodo_hasta": res["eval_end"],
                "lft_antiguedad_anios": res["years_completed"],
                "lft_dias_asistidos": res["attended_days"],
                "lft_dias_tabla": res["table_days"],
                "lft_dias_calculados": res["final_days"],
                "lft_fecha_limite_otorgamiento": res["deadline_date"],
                "lft_fecha_prescripcion": res["expiry_date"],
                "notes": "\n".join(note_parts),
            })
        return True


class HrLeave(models.Model):
    _inherit = "hr.leave"

    es_vacaciones_lft = fields.Boolean(
        related="holiday_status_id.es_vacaciones_lft",
        string="Es vacaciones LFT",
        readonly=True,
    )
    incluir_prima_vacacional = fields.Boolean(
        string="Incluir prima vacacional",
        default=False,
        help="Si se marca, la nómina semanal agregará la prima vacacional como percepción extra para estas vacaciones.",
    )
    prima_vacacional_pct = fields.Float(
        string="% Prima vacacional",
        digits=(16, 2),
        default=25.0,
        help="Porcentaje extra sobre el pago de los días de vacaciones (Art. 80 LFT: mínimo 25%).",
    )
    vacaciones_modo_pago = fields.Selection(
        [
            ("contrato", "Vacaciones contrato (horario contratado)"),
            ("promedio_art89", "Vacaciones promedio (Art. 89 LFT — últimos 30 días)"),
        ],
        string="Modo de pago de vacaciones",
        default="contrato",
        help="Define cuántas horas paga cada día de vacaciones en nómina:\n"
             "- Contrato: usa el Horario contratado del empleado.\n"
             "- Promedio (Art. 89 LFT): promedia los últimos 30 días efectivamente trabajados.",
    )

    @api.depends("request_date_from", "request_date_to", "employee_id.horario_vigencia_ids")
    def _compute_resource_calendar_id(self):
        super()._compute_resource_calendar_id()
        for leave in self:
            if leave.holiday_type == "employee" and leave.employee_id and leave.request_date_from:
                temp_cal = leave.employee_id._get_calendar_for_date(leave.request_date_from)
                if temp_cal:
                    leave.resource_calendar_id = temp_cal

    @api.onchange("holiday_status_id", "employee_id")
    def _onchange_vacaciones_lft_prima(self):
        for rec in self:
            if not rec.holiday_status_id.es_vacaciones_lft:
                continue
            company = rec.employee_id.company_id or self.env.company
            rule = rec.employee_id.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(company)
            if rule and rule.prima_vacacional_pct:
                rec.prima_vacacional_pct = rule.prima_vacacional_pct

    def _get_ninguno_holiday_leave_ids(self):
        self.ensure_one()
        if not self.employee_id or not self.request_date_from or not self.request_date_to:
            return []
        Festivo = self.env["hr.nomina.semana.festivo"].sudo()
        pago_overrides = Festivo.search([
            ("pago_id.employee_id", "=", self.employee_id.id),
            ("holiday_date", ">=", self.request_date_from),
            ("holiday_date", "<=", self.request_date_to),
        ])
        override_leave_ids = set(pago_overrides.mapped("leave_id").ids)
        ninguno_ids = set(
            pago_overrides.filtered(lambda f: f.modo_aplicado == "ninguno").mapped("leave_id").ids
        )
        week_overrides = Festivo.search([
            ("pago_id", "=", False),
            ("semana_id.company_id", "=", self.employee_id.company_id.id),
            ("holiday_date", ">=", self.request_date_from),
            ("holiday_date", "<=", self.request_date_to),
            ("modo_aplicado", "=", "ninguno"),
        ])
        for f in week_overrides:
            if f.leave_id.id not in override_leave_ids:
                ninguno_ids.add(f.leave_id.id)
        ctx_skip = self.env.context.get("skip_ninguno_holidays")
        if isinstance(ctx_skip, (list, tuple, set)):
            ninguno_ids.update(ctx_skip)
        return list(ninguno_ids)

    def _get_duration(self, check_leave_type=True, resource_calendar=None):
        self.ensure_one()
        if (
            self.holiday_status_id.es_vacaciones_lft
            and self.employee_id
            and self.date_from
            and self.date_to
        ):
            cal = resource_calendar or self.resource_calendar_id
            if cal:
                ninguno_ids = self._get_ninguno_holiday_leave_ids()
                if not self.request_unit_half and not self.request_unit_hours:
                    domain = [
                        ("time_type", "=", "leave"),
                        ("company_id", "in", self.env.companies.ids + self.env.context.get("allowed_company_ids", [])),
                        "|", ("holiday_id", "=", False), ("holiday_id", "!=", self.id),
                    ]
                    if ninguno_ids:
                        domain.append(("id", "not in", ninguno_ids))
                    work_time_per_day_list = self.employee_id.list_work_time_per_day(
                        self.date_from, self.date_to, calendar=cal, domain=domain
                    )
                    days = float(len(work_time_per_day_list))
                    hours = sum(t[1] for t in work_time_per_day_list)
                    return (days, hours)
                if ninguno_ids:
                    domain = [
                        ("time_type", "=", "leave"),
                        ("company_id", "in", self.env.companies.ids + self.env.context.get("allowed_company_ids", [])),
                        "|", ("holiday_id", "=", False), ("holiday_id", "!=", self.id),
                        ("id", "not in", ninguno_ids),
                    ]
                    work_days_data = self.employee_id._get_work_days_data_batch(
                        self.date_from, self.date_to, domain=domain, calendar=cal
                    )[self.employee_id.id]
                    return (work_days_data["days"], work_days_data["hours"])
        return super()._get_duration(check_leave_type=check_leave_type, resource_calendar=resource_calendar)


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    def _reconcile_vacation_records(self):
        for att in self:
            if not att.employee_id or not att.check_in:
                continue
            tz_name = att.employee_id.tz or self.env.user.tz or "America/Mexico_City"
            local_d = _to_local_dt(att.check_in, tz_name).date()
            try:
                with self.env.cr.savepoint():
                    att.employee_id._reconcile_worked_vacation_day(local_d)
            except Exception:
                _logger.warning(
                    "No se pudo conciliar vacación automática para empleado %s el %s",
                    att.employee_id.id,
                    local_d,
                    exc_info=True,
                )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._reconcile_vacation_records()
        return records

    def write(self, vals):
        res = super().write(vals)
        if "check_in" in vals or "check_out" in vals:
            self._reconcile_vacation_records()
        return res


class ResourceCalendarLeaves(models.Model):
    _inherit = "resource.calendar.leaves"

    festivo_modo_nomina = fields.Selection(
        [
            ("contrato", "Automático (Horario contratado)"),
            ("confirmar", "Automático (Confirmar: completo o contratado)"),
        ],
        string="Aplicación en nómina",
        default="contrato",
        required=True,
        help="Automático (Horario contratado): se paga solo a quienes laboren ese día según su Horario contratado (ej. Día del Trabajo).\n"
             "Automático (Confirmar): al calcular la nómina abre una confirmación para elegir si se paga como día completo o según Horario contratado (o no aplicar).",
    )
