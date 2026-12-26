from odoo import api, fields, models, _
from odoo.exceptions import UserError

from ..models.pago_empleado import _current_week_bounds


class HrPagoGenerarWizard(models.TransientModel):
    _name = "hr.pago.generar.wizard"
    _description = "Generar Nómina Semanal"

    date_from = fields.Date(
        string="Desde",
        required=True,
        default=lambda self: _current_week_bounds(self.env, 0)[0],
    )
    date_to = fields.Date(
        string="Hasta",
        required=True,
        default=lambda self: _current_week_bounds(self.env, 0)[1],
    )
    fecha = fields.Date(
        string="Fecha de pago",
        required=True,
        default=fields.Date.context_today,
    )
    employee_ids = fields.Many2many(
        "hr.employee",
        string="Empleados",
        help="Déjalo vacío para incluir a todos los empleados activos con Pago por Hora mayor a 0.",
    )
    empleados_preview = fields.Char(
        string="Se incluirán",
        compute="_compute_empleados_preview",
    )
    cargar_saldos = fields.Boolean(
        string="Cargar préstamos y saldos POS con abono acordado",
        default=True,
    )

    @api.depends("employee_ids")
    def _compute_empleados_preview(self):
        Employee = self.env["hr.employee"]
        for rec in self:
            if rec.employee_ids:
                names = rec.employee_ids.mapped("name")
                rec.empleados_preview = _("Seleccionados (%s): %s", len(names), ", ".join(names))
            else:
                auto_emps = Employee.search([
                    ("active", "=", True),
                    ("company_id", "=", self.env.company.id),
                    ("pago_por_horas", ">", 0),
                ], order="name asc, id asc")
                if auto_emps:
                    names = auto_emps.mapped("name")
                    preview = ", ".join(names[:8]) + ("…" if len(names) > 8 else "")
                    rec.empleados_preview = _(
                        "Automático (%s con Pago por Hora > 0): %s", len(names), preview
                    )
                else:
                    rec.empleados_preview = _("Ningún empleado activo tiene 'Pago por Hora' > 0.")

    def action_set_this_week(self):
        date_from, date_to = _current_week_bounds(self.env, 0)
        self.write({"date_from": date_from, "date_to": date_to})
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_set_last_week(self):
        date_from, date_to = _current_week_bounds(self.env, 1)
        self.write({"date_from": date_from, "date_to": date_to})
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_generate(self):
        self.ensure_one()
        if self.date_to < self.date_from:
            raise UserError(_("La fecha 'Hasta' no puede ser anterior a 'Desde'."))
        employees = self.employee_ids or self.env["hr.employee"].search([
            ("active", "=", True),
            ("company_id", "=", self.env.company.id),
            ("pago_por_horas", ">", 0),
        ])
        if not employees:
            raise UserError(_("No hay empleados seleccionados ni empleados con 'Pago por Hora' configurado."))

        Pago = self.env["hr.pago.empleado"]
        Semana = self.env["hr.nomina.semana"]
        company = self.env.company
        week = Semana._get_or_create_week(self.date_from, self.date_to, company, self.fecha)
        for emp in employees:
            existing = Pago.search([
                ("employee_id", "=", emp.id),
                ("company_id", "=", company.id),
                ("date_from", "=", self.date_from),
                ("date_to", "=", self.date_to),
                ("estado", "!=", "cancelado"),
            ], limit=1)
            if existing:
                if not existing.semana_id:
                    existing.semana_id = week.id
                if existing.estado == "borrador":
                    existing.action_calculate()
                    if self.cargar_saldos and emp._get_account_partner():
                        existing.action_load_open_accounts()
                continue
            overlapping = Pago.search([
                ("employee_id", "=", emp.id),
                ("company_id", "=", company.id),
                ("estado", "in", ("borrador", "pagado")),
                ("date_from", "<=", self.date_to),
                ("date_to", ">=", self.date_from),
            ], limit=1)
            if overlapping:
                continue
            pago = Pago.create({
                "semana_id": week.id,
                "employee_id": emp.id,
                "company_id": company.id,
                "date_from": self.date_from,
                "date_to": self.date_to,
                "fecha": self.fecha,
                "pago_por_horas": emp.pago_por_horas,
            })
            pago.action_calculate()
            if self.cargar_saldos and emp._get_account_partner():
                pago.action_load_open_accounts()

        return {
            "type": "ir.actions.act_window",
            "name": week.name,
            "res_model": "hr.nomina.semana",
            "res_id": week.id,
            "view_mode": "form",
            "target": "current",
        }
