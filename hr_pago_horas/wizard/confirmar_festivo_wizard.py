from odoo import fields, models, _


class HrNominaConfirmarFestivoWizard(models.TransientModel):
    _name = "hr.nomina.confirmar.festivo.wizard"
    _description = "Confirmar Aplicación de Días Festivos en Nómina"

    semana_id = fields.Many2one("hr.nomina.semana", string="Nómina semanal", ondelete="cascade")
    pago_id = fields.Many2one("hr.pago.empleado", string="Recibo", ondelete="cascade")
    line_ids = fields.One2many(
        "hr.nomina.confirmar.festivo.wizard.line",
        "wizard_id",
        string="Días festivos",
    )

    def action_confirm(self):
        self.ensure_one()
        Decision = self.env["hr.nomina.semana.festivo"]
        for line in self.line_ids:
            if not line.leave_id:
                continue
            domain = [("leave_id", "=", line.leave_id.id)]
            vals = {
                "leave_id": line.leave_id.id,
                "modo_aplicado": line.modo_aplicado,
            }
            if self.semana_id:
                domain.append(("semana_id", "=", self.semana_id.id))
                domain.append(("pago_id", "=", False))
                vals["semana_id"] = self.semana_id.id
                vals["pago_id"] = False
            else:
                domain.append(("pago_id", "=", self.pago_id.id))
                domain.append(("semana_id", "=", False))
                vals["pago_id"] = self.pago_id.id
                vals["semana_id"] = False

            existing = Decision.search(domain, limit=1)
            if existing:
                existing.write({"modo_aplicado": line.modo_aplicado})
            else:
                Decision.create(vals)

            if self.semana_id and not self.pago_id:
                draft_pago_ids = self.semana_id.pago_ids.filtered(lambda p: p.estado == "borrador").ids
                if draft_pago_ids:
                    Decision.search([
                        ("semana_id", "=", False),
                        ("pago_id", "in", draft_pago_ids),
                        ("leave_id", "=", line.leave_id.id),
                    ]).unlink()

        if self.semana_id:
            drafts = self.semana_id.pago_ids.filtered(lambda p: p.estado == "borrador")
            if self.pago_id and self.pago_id.estado == "borrador" and self.pago_id not in drafts:
                drafts |= self.pago_id
            if drafts:
                drafts.with_context(skip_holiday_confirm=True).action_calculate()
            elif not self.pago_id:
                self.semana_id.with_context(skip_holiday_confirm=True).action_recalculate_week()
        elif self.pago_id:
            self.pago_id.with_context(skip_holiday_confirm=True).action_calculate()
        return {"type": "ir.actions.act_window_close"}


class HrNominaConfirmarFestivoWizardLine(models.TransientModel):
    _name = "hr.nomina.confirmar.festivo.wizard.line"
    _description = "Línea de Confirmación de Día Festivo"
    _order = "holiday_date asc, id asc"

    wizard_id = fields.Many2one(
        "hr.nomina.confirmar.festivo.wizard",
        string="Asistente",
        required=True,
        ondelete="cascade",
    )
    leave_id = fields.Many2one(
        "resource.calendar.leaves",
        string="Día festivo",
        required=True,
        ondelete="cascade",
    )
    holiday_date = fields.Date(string="Fecha", readonly=True)
    holiday_name = fields.Char(string="Festivo", readonly=True)
    modo_aplicado = fields.Selection(
        [
            ("completo", "Día completo (horario del día)"),
            ("contrato", "Horario contratado"),
            ("ninguno", "No aplicar (solo checadas)"),
        ],
        string="¿Cómo pagar este festivo?",
        required=True,
        default="completo",
    )
