from datetime import date

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class HrAguinaldo(models.Model):
    _name = "hr.aguinaldo"
    _description = "Cálculo Anual de Aguinaldo"
    _inherit = ["mail.thread"]
    _order = "anio desc, id desc"

    name = fields.Char(
        string="Nombre",
        required=True,
        default=lambda self: _("Aguinaldo %s", fields.Date.context_today(self).year),
        tracking=True,
    )
    anio = fields.Integer(
        string="Año",
        required=True,
        default=lambda self: fields.Date.context_today(self).year,
        tracking=True,
    )
    fecha_pago = fields.Date(
        string="Fecha de pago",
        required=True,
        default=lambda self: date(fields.Date.context_today(self).year, 12, 19),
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
    dias_aguinaldo = fields.Float(
        string="Días de aguinaldo",
        digits=(16, 2),
        required=True,
        default=15.0,
        tracking=True,
        help="Art. 87 LFT: mínimo legal 15 días de salario. Si deseas calcular exactamente 2 semanas (14 días), cambia este valor a 14.",
    )
    dias_base_anio = fields.Integer(
        string="Días base anual",
        required=True,
        default=365,
        help="Divisor anual para el cálculo proporcional (normalmente 365 días).",
    )
    modo_calculo_default = fields.Selection(
        [
            ("contrato", "Horario contratado (hrs sem. ÷ 7)"),
            ("promedio_art89", "Promedio últimos 30 días (Art. 89 LFT)"),
        ],
        string="Base por defecto",
        required=True,
        default="contrato",
        tracking=True,
    )
    estado = fields.Selection(
        [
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
        "hr.aguinaldo.linea",
        "aguinaldo_id",
        string="Empleados",
        copy=False,
    )
    empleado_count = fields.Integer(
        string="Empleados",
        compute="_compute_totals",
        store=True,
    )
    total_aguinaldo = fields.Monetary(
        string="Subtotal Aguinaldo",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_ajustes = fields.Monetary(
        string="Total Ajustes",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_neto = fields.Monetary(
        string="Total a Pagar",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )

    @api.constrains("dias_aguinaldo", "dias_base_anio", "anio")
    def _check_values(self):
        for rec in self:
            if rec.dias_aguinaldo <= 0:
                raise ValidationError(_("Los días de aguinaldo deben ser mayores que cero."))
            if rec.dias_base_anio <= 0:
                raise ValidationError(_("Los días base anual deben ser mayores que cero."))
            if rec.anio < 2000:
                raise ValidationError(_("El año debe ser válido (≥ 2000)."))

    @api.onchange("anio")
    def _onchange_anio(self):
        for rec in self:
            if rec.anio and rec.anio >= 2000:
                if not rec.name or rec.name.startswith("Aguinaldo "):
                    rec.name = _("Aguinaldo %s", rec.anio)
                rec.fecha_pago = date(rec.anio, 12, 19)

    @api.depends("line_ids.monto_aguinaldo", "line_ids.ajuste_extra", "line_ids.total_neto")
    def _compute_totals(self):
        for rec in self:
            rec.empleado_count = len(rec.line_ids)
            rec.total_aguinaldo = sum(rec.line_ids.mapped("monto_aguinaldo"))
            rec.total_ajustes = sum(rec.line_ids.mapped("ajuste_extra"))
            rec.total_neto = sum(rec.line_ids.mapped("total_neto"))

    def unlink(self):
        for rec in self:
            if rec.estado == "pagado":
                raise UserError(_("No puedes eliminar un aguinaldo ya pagado (%s).", rec.name))
        return super().unlink()

    def action_load_employees(self):
        """Carga empleados activos con tarifa > 0 y recalcula métricas base sin borrar ajustes manuales."""
        Employee = self.env["hr.employee"].sudo()
        Linea = self.env["hr.aguinaldo.linea"]
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Solo puedes cargar o recalcular empleados en estado Borrador."))
            emps = Employee.search([
                ("company_id", "=", rec.company_id.id),
                ("active", "=", True),
                ("pago_por_horas", ">", 0),
            ], order="name asc, id asc")
            existing_emp_ids = set(rec.line_ids.mapped("employee_id").ids)
            new_vals = []
            for emp in emps:
                if emp.id in existing_emp_ids:
                    continue
                new_vals.append({
                    "aguinaldo_id": rec.id,
                    "employee_id": emp.id,
                    "pago_por_horas": emp.pago_por_horas,
                    "modo_calculo": rec.modo_calculo_default or "contrato",
                })
            if new_vals:
                Linea.create(new_vals)
            for line in rec.line_ids:
                line._refresh_metrics()
        return True

    def action_confirm_paid(self):
        if not self.env.user.has_group("hr.group_hr_user"):
            raise UserError(_("No tienes permisos de RR. HH. para confirmar el pago de aguinaldo."))
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Este cálculo de aguinaldo no está en estado Borrador."))
            rec.estado = "pagado"
            rec.message_post(body=_("Aguinaldo confirmado como Pagado. Total: %s", rec.total_neto))
        return True

    def action_cancel(self):
        for rec in self:
            if rec.estado == "pagado":
                raise UserError(_("No se puede cancelar un aguinaldo ya pagado."))
            rec.estado = "cancelado"
        return True

    def action_print_tickets_58mm(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_("No hay empleados cargados para imprimir tickets."))
        return self.env.ref("hr_pago_horas.action_report_aguinaldo_ticket_58mm").report_action(self.line_ids)


class HrAguinaldoLinea(models.Model):
    _name = "hr.aguinaldo.linea"
    _description = "Recibo Individual de Aguinaldo"
    _order = "employee_id asc, id asc"

    _sql_constraints = [
        (
            "uniq_aguinaldo_employee",
            "UNIQUE(aguinaldo_id, employee_id)",
            "Ya existe una línea de aguinaldo para este empleado en el mismo cálculo.",
        ),
    ]

    aguinaldo_id = fields.Many2one(
        "hr.aguinaldo",
        string="Aguinaldo",
        required=True,
        ondelete="cascade",
        index=True,
    )
    estado = fields.Selection(related="aguinaldo_id.estado", readonly=True)
    anio = fields.Integer(related="aguinaldo_id.anio", readonly=True)
    fecha_pago = fields.Date(related="aguinaldo_id.fecha_pago", readonly=True)
    company_id = fields.Many2one(related="aguinaldo_id.company_id", readonly=True)
    currency_id = fields.Many2one(related="aguinaldo_id.currency_id", readonly=True)

    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="restrict",
    )
    fecha_ingreso = fields.Date(related="employee_id.fecha_ingreso", string="Ingreso", readonly=True)
    vacaciones_tipo = fields.Selection(related="employee_id.vacaciones_tipo", string="Esquema", readonly=True)
    pago_por_horas = fields.Monetary(
        string="Pago/hora",
        currency_field="currency_id",
        default=0.0,
    )
    modo_calculo = fields.Selection(
        [
            ("contrato", "Contrato (hrs sem. ÷ 7)"),
            ("promedio_art89", "Promedio Art. 89"),
        ],
        string="Base",
        required=True,
        default="contrato",
    )
    horas_semanales_contrato = fields.Float(
        string="Hrs/sem contrato",
        digits=(16, 2),
        default=0.0,
    )
    horas_diarias_promedio_art89 = fields.Float(
        string="Hrs/día Art. 89",
        digits=(16, 2),
        default=0.0,
    )
    dias_art89_usados = fields.Integer(string="Días Art. 89", default=0)
    dias_trabajados_auto = fields.Integer(string="Días auto.", default=0)
    dias_trabajados_manual = fields.Integer(
        string="Días manual",
        default=0,
        help="Si es mayor que 0 reemplaza los días automáticos (útil para arranque sin checador o descontar faltas injustificadas).",
    )
    dias_trabajados_efectivos = fields.Integer(
        string="Días efec.",
        compute="_compute_amounts",
        store=True,
    )
    horas_diarias_base = fields.Float(
        string="Hrs/día base",
        digits=(16, 2),
        compute="_compute_amounts",
        store=True,
    )
    salario_semanal = fields.Monetary(
        string="Sueldo sem.",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    salario_diario = fields.Monetary(
        string="Salario diario",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    dias_aguinaldo_proporcional = fields.Float(
        string="Días aguin.",
        digits=(16, 2),
        compute="_compute_amounts",
        store=True,
    )
    monto_aguinaldo = fields.Monetary(
        string="Aguinaldo",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    ajuste_extra = fields.Monetary(
        string="Ajuste (+/-)",
        currency_field="currency_id",
        default=0.0,
    )
    total_neto = fields.Monetary(
        string="Total a pagar",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    observaciones = fields.Char(string="Nota")

    @api.constrains("dias_trabajados_manual")
    def _check_dias_trabajados_manual(self):
        for rec in self:
            if rec.dias_trabajados_manual < 0:
                raise ValidationError(_("Los días trabajados manuales no pueden ser negativos."))

    @api.depends(
        "pago_por_horas",
        "modo_calculo",
        "horas_semanales_contrato",
        "horas_diarias_promedio_art89",
        "dias_trabajados_auto",
        "dias_trabajados_manual",
        "ajuste_extra",
        "aguinaldo_id.dias_aguinaldo",
        "aguinaldo_id.dias_base_anio",
    )
    def _compute_amounts(self):
        for line in self:
            base_days = max(line.aguinaldo_id.dias_base_anio or 365, 1)
            dias_aguin_cfg = max(line.aguinaldo_id.dias_aguinaldo or 0.0, 0.0)
            raw_days = line.dias_trabajados_manual if line.dias_trabajados_manual > 0 else line.dias_trabajados_auto
            dias_efec = min(max(int(raw_days or 0), 0), base_days)

            hrs_sem = max(line.horas_semanales_contrato or 0.0, 0.0)
            if line.modo_calculo == "promedio_art89" and line.horas_diarias_promedio_art89 > 0:
                hrs_dia_exact = line.horas_diarias_promedio_art89
            else:
                hrs_dia_exact = hrs_sem / 7.0

            rate = max(line.pago_por_horas or 0.0, 0.0)
            salario_sem = hrs_sem * rate
            salario_dia = hrs_dia_exact * rate
            prop_factor = (dias_aguin_cfg * dias_efec) / float(base_days)
            monto = round(salario_dia * prop_factor, 2)

            line.dias_trabajados_efectivos = dias_efec
            line.horas_diarias_base = round(hrs_dia_exact, 2)
            line.salario_semanal = round(salario_sem, 2)
            line.salario_diario = round(salario_dia, 2)
            line.dias_aguinaldo_proporcional = round(prop_factor, 2)
            line.monto_aguinaldo = monto
            line.total_neto = monto + (line.ajuste_extra or 0.0)

    def _refresh_metrics(self):
        """Actualiza horas de contrato, promedio Art. 89 y días trabajados automáticos."""
        ReglaRet = self.env["hr.retardo.regla"]
        for line in self:
            emp = line.employee_id
            ag = line.aguinaldo_id
            if not emp or not ag:
                continue
            anio = ag.anio or fields.Date.context_today(self).year
            base_days = max(ag.dias_base_anio or 365, 1)
            company = emp.company_id or ag.company_id or self.env.company
            rule = emp.late_rule_id or ReglaRet.get_default_rule(company)

            hrs_sem = emp._get_contract_weekly_hours(rule=rule)
            year_start = date(anio, 1, 1)
            year_end = date(anio, 12, 31)
            ref_date = min(ag.fecha_pago or year_end, year_end)
            avg_h, d_used = emp._compute_art89_average_daily_hours(ref_date, rule=rule, max_days=30)

            if emp.vacaciones_tipo == "art_77":
                dias_auto = emp._count_distinct_attendance_days(year_start, year_end)
            elif emp.fecha_ingreso:
                if emp.fecha_ingreso > year_end:
                    dias_auto = 0
                else:
                    eff_start = max(year_start, emp.fecha_ingreso)
                    dias_auto = min((year_end - eff_start).days + 1, base_days)
            else:
                dias_auto = base_days

            vals = {
                "horas_semanales_contrato": hrs_sem,
                "horas_diarias_promedio_art89": avg_h,
                "dias_art89_usados": d_used,
                "dias_trabajados_auto": dias_auto,
            }
            if emp.pago_por_horas and ag.estado == "borrador":
                vals["pago_por_horas"] = emp.pago_por_horas
            line.write(vals)

    @api.onchange("employee_id")
    def _onchange_employee_id(self):
        for line in self:
            if not line.employee_id:
                continue
            emp = line.employee_id
            ag = line.aguinaldo_id
            line.pago_por_horas = emp.pago_por_horas
            if ag and ag.modo_calculo_default:
                line.modo_calculo = ag.modo_calculo_default
            anio = (ag.anio if ag else False) or fields.Date.context_today(self).year
            base_days = max((ag.dias_base_anio if ag else 365) or 365, 1)
            company = emp.company_id or (ag.company_id if ag else self.env.company)
            rule = emp.late_rule_id or self.env["hr.retardo.regla"].get_default_rule(company)
            line.horas_semanales_contrato = emp._get_contract_weekly_hours(rule=rule)
            year_start = date(anio, 1, 1)
            year_end = date(anio, 12, 31)
            ref_date = min((ag.fecha_pago if ag else year_end) or year_end, year_end)
            avg_h, d_used = emp._compute_art89_average_daily_hours(ref_date, rule=rule, max_days=30)
            line.horas_diarias_promedio_art89 = avg_h
            line.dias_art89_usados = d_used
            if emp.vacaciones_tipo == "art_77":
                line.dias_trabajados_auto = emp._count_distinct_attendance_days(year_start, year_end)
            elif emp.fecha_ingreso:
                if emp.fecha_ingreso > year_end:
                    line.dias_trabajados_auto = 0
                else:
                    eff_start = max(year_start, emp.fecha_ingreso)
                    line.dias_trabajados_auto = min((year_end - eff_start).days + 1, base_days)
            else:
                line.dias_trabajados_auto = base_days

    def action_print_ticket_58mm(self):
        self.ensure_one()
        return self.env.ref("hr_pago_horas.action_report_aguinaldo_ticket_58mm").report_action(self)
