from datetime import datetime, time

import pytz

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrPagoAplicarDiaWizard(models.TransientModel):
    _name = "hr.pago.aplicar.dia.wizard"
    _description = "Marcar Vacaciones o Día Festivo desde el Recibo"

    pago_id = fields.Many2one(
        "hr.pago.empleado",
        string="Recibo de nómina",
        required=True,
        ondelete="cascade",
    )
    employee_id = fields.Many2one(
        "hr.employee",
        related="pago_id.employee_id",
        readonly=True,
    )
    mode = fields.Selection(
        [
            ("vacation", "Vacaciones (descuenta de Tiempo personal)"),
            ("holiday", "Día festivo pagado (no descuenta vacaciones)"),
        ],
        string="Tipo de día",
        required=True,
        default="vacation",
    )
    date_from = fields.Date(string="Desde", required=True)
    date_to = fields.Date(string="Hasta", required=True)
    description = fields.Char(string="Motivo / Descripción")
    incluir_prima_vacacional = fields.Boolean(
        string="Incluir prima vacacional",
        default=False,
    )
    vacaciones_modo_pago = fields.Selection(
        [
            ("contrato", "Vacaciones contrato (horario contratado)"),
            ("promedio_art89", "Vacaciones promedio (Art. 89 LFT — últimos 30 días)"),
        ],
        string="Modo de pago de vacaciones",
        default="contrato",
    )
    prima_vacacional_pct = fields.Float(
        string="% Prima vacacional",
        digits=(16, 2),
        default=25.0,
    )
    apply_all_company = fields.Boolean(
        string="Aplicar a toda la empresa (festivo global)",
        default=True,
        help="Si está marcado, crea un día festivo global en Odoo para que se le pague a todos los empleados. "
             "Si lo desmarcas, solo aplica a este empleado.",
    )

    @api.onchange("mode", "pago_id")
    def _onchange_defaults(self):
        for rec in self:
            if rec.mode == "holiday" and not rec.description:
                rec.description = _("Día festivo pagado")
            elif rec.mode == "vacation" and rec.pago_id:
                rule = rec.pago_id.employee_id.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(
                    rec.pago_id.company_id
                )
                if rule:
                    rec.prima_vacacional_pct = rule.prima_vacacional_pct

    def action_apply(self):
        self.ensure_one()
        pago = self.pago_id
        if pago.estado != "borrador":
            raise UserError(_("Solo puedes aplicar vacaciones o festivos en recibos en estado Borrador."))
        if self.date_to < self.date_from:
            raise UserError(_("La fecha 'Hasta' no puede ser anterior a 'Desde'."))

        emp = pago.employee_id
        if self.mode == "holiday":
            tz_name = emp.tz or self.env.user.tz or "America/Mexico_City"
            tz = pytz.timezone(tz_name)
            start_utc = tz.localize(datetime.combine(self.date_from, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
            end_utc = tz.localize(datetime.combine(self.date_to, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
            target_resource_id = False if self.apply_all_company else emp.resource_id.id
            CalLeaves = self.env["resource.calendar.leaves"].sudo()
            existing_holiday = CalLeaves.search([
                ("company_id", "=", pago.company_id.id),
                ("resource_id", "=", target_resource_id),
                ("holiday_id", "=", False),
                ("date_from", "<=", end_utc),
                ("date_to", ">=", start_utc),
            ], limit=1)
            new_name = self.description or _("Día festivo pagado")
            if existing_holiday:
                if existing_holiday.name != new_name and self.description:
                    existing_holiday.name = new_name
            else:
                CalLeaves.create({
                    "name": new_name,
                    "date_from": start_utc,
                    "date_to": end_utc,
                    "time_type": "leave",
                    "company_id": pago.company_id.id,
                    "calendar_id": False,
                    "resource_id": target_resource_id,
                })
            # Limpiar anulaciones locales 'ninguno' en este recibo para las fechas aplicadas
            self.env["hr.nomina.semana.festivo"].sudo().search([
                ("pago_id", "=", pago.id),
                ("holiday_date", ">=", self.date_from),
                ("holiday_date", "<=", self.date_to),
                ("modo_aplicado", "=", "ninguno"),
            ]).unlink()
            pago.action_calculate()
            return {"type": "ir.actions.act_window_close"}

        # mode == 'vacation': crea y valida una solicitud estándar en Tiempo personal (hr.leave)
        rule = emp.vacaciones_regla_id or self.env["hr.vacaciones.regla"].get_default_rule(pago.company_id)
        leave_type = (rule.leave_type_id if rule else False) or self.env["hr.leave.type"].search(
            [("es_vacaciones_lft", "=", True)], limit=1
        )
        if not leave_type:
            raise UserError(_("No hay un tipo de ausencia marcado como 'Vacaciones pagadas (LFT)'."))

        leave_vals = {
            "name": self.description or _("Vacaciones %s", emp.name),
            "employee_id": emp.id,
            "holiday_status_id": leave_type.id,
            "request_date_from": self.date_from,
            "request_date_to": self.date_to,
            "vacaciones_modo_pago": self.vacaciones_modo_pago or "contrato",
            "incluir_prima_vacacional": self.incluir_prima_vacacional,
            "prima_vacacional_pct": self.prima_vacacional_pct or (rule.prima_vacacional_pct if rule else 25.0),
        }
        Leave = self.env["hr.leave"].sudo()
        leave = Leave.create(leave_vals)
        if leave.state in ("draft", "confirm"):
            leave.action_validate()
        elif leave.state == "validate1":
            leave.action_validate()
        pago.action_calculate()
        return {"type": "ir.actions.act_window_close"}
