from datetime import date

from odoo import fields, models, _
from odoo.exceptions import UserError


class HrVacacionesGenerarWizard(models.TransientModel):
    _name = "hr.vacaciones.generar.wizard"
    _description = "Calcular Asignaciones de Vacaciones LFT"

    target_year = fields.Integer(
        string="Año de otorgamiento",
        required=True,
        default=lambda self: fields.Date.context_today(self).year + 1,
        help="Ej. 2027 evalúa asistencias y antigüedad del año 2026 (corte anual) o el aniversario que cae en 2027.",
    )
    employee_ids = fields.Many2many(
        "hr.employee",
        string="Empleados",
        help="Déjalo vacío para calcular todos los empleados activos con Fecha de ingreso capturada.",
    )
    auto_validate = fields.Boolean(
        string="Validar asignaciones automáticamente",
        default=False,
        help="Si se desmarca, quedan en borrador/por aprobar para revisarlas antes de validar.",
    )
    omitir_art77_sin_checadas = fields.Boolean(
        string="Omitir Art. 77 con 0 checadas en el periodo",
        default=True,
        help="Evita crear asignaciones de 0 días cuando no existían registros previos en el checador (úsalas por entrada manual).",
    )

    def action_generate_allocations(self):
        self.ensure_one()
        if not self.env.user.has_group("hr.group_hr_user"):
            raise UserError(_("No tienes permisos de RR. HH. para generar asignaciones de vacaciones."))
        company = self.env.company
        employees = self.employee_ids or self.env["hr.employee"].search([
            ("active", "=", True),
            ("company_id", "=", company.id),
            ("fecha_ingreso", "!=", False),
        ])
        if not employees:
            raise UserError(_(
                "No hay empleados activos con 'Fecha de ingreso' capturada. "
                "Configúrala en Empleados › Ajustes de RR. HH. › Vacaciones (LFT)."
            ))

        Allocation = self.env["hr.leave.allocation"].sudo()
        Regla = self.env["hr.vacaciones.regla"].sudo()
        LeaveType = self.env["hr.leave.type"].sudo()
        default_rule = Regla.get_default_rule(company)
        if not default_rule:
            raise UserError(_("No hay una regla de vacaciones LFT configurada para la empresa."))

        created = Allocation.browse()
        skipped_no_att = []
        skipped_no_hire = []
        for emp in employees:
            if not emp.fecha_ingreso:
                skipped_no_hire.append(emp.name)
                continue
            rule = (emp.vacaciones_regla_id or default_rule).sudo()
            leave_type = rule.leave_type_id.sudo() or LeaveType.search([("es_vacaciones_lft", "=", True)], limit=1)
            if not leave_type:
                raise UserError(_("No hay un tipo de ausencia marcado como 'Vacaciones pagadas (LFT)'."))

            existing = Allocation.search([
                ("employee_id", "=", emp.id),
                ("holiday_status_id", "=", leave_type.id),
                ("lft_anio", "=", self.target_year),
                ("state", "!=", "refuse"),
            ], limit=1)
            if existing:
                created |= existing
                continue

            res = rule.compute_period_and_days(
                emp.sudo(),
                target_year=self.target_year,
                ref_date=date(self.target_year, 1, 1),
                count_attendances=True,
            )
            if self.omitir_art77_sin_checadas and res["vac_type"] == "art_77" and res["attended_days"] == 0:
                skipped_no_att.append(emp.name)
                continue

            note_parts = [
                _("Cálculo %(tipo)s (corte %(corte)s) · Periodo evaluado: %(d1)s a %(d2)s",
                  tipo="Art. 77" if res["vac_type"] == "art_77" else "Art. 76",
                  corte=res["cutoff"],
                  d1=res["eval_start"],
                  d2=res["eval_end"]),
                _("Años cumplidos: %s · Días tabla LFT: %.2f", res["years_completed"], res["table_days"]),
            ]
            if res["vac_type"] == "art_77":
                note_parts.append(
                    _("Días asistidos (checador): %s / base %s → %.2f días",
                      res["attended_days"], rule.dias_base_anio_art77, res["final_days"])
                )

            label = _("Vacaciones LFT %s — %s", self.target_year, emp.name)
            alloc = Allocation.create({
                "name": label,
                "private_name": label,
                "holiday_type": "employee",
                "employee_id": emp.id,
                "holiday_status_id": leave_type.id,
                "allocation_type": "regular",
                "date_from": res["grant_start"],
                "date_to": res["expiry_date"],
                "number_of_days": res["final_days"],
                "lft_origen": "lft_auto",
                "lft_regla_id": rule.id,
                "lft_tipo": res["vac_type"],
                "lft_corte": res["cutoff"],
                "lft_anio": self.target_year,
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
            if self.auto_validate and alloc.state in ("draft", "confirm"):
                alloc.action_validate()
            created |= alloc

        if not created:
            details = []
            if skipped_no_hire:
                details.append(_("Sin fecha de ingreso: %s", ", ".join(skipped_no_hire)))
            if skipped_no_att:
                details.append(_("Art. 77 sin checadas (usa entrada manual): %s", ", ".join(skipped_no_att)))
            raise UserError(_("No se generaron asignaciones nuevas. %s", " | ".join(details)))

        return {
            "type": "ir.actions.act_window",
            "name": _("Asignaciones de vacaciones LFT %s", self.target_year),
            "res_model": "hr.leave.allocation",
            "view_mode": "tree,form",
            "domain": [("id", "in", created.ids)],
        }
