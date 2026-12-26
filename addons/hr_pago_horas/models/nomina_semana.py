from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.hr_zk_adms.models.hr_attendance import _to_local_dt

from .pago_empleado import _current_week_bounds, _format_short_spanish_date, _get_payroll_tz_name
from .panes_corte import _panes_period_label


class HrNominaSemanaFestivo(models.Model):
    _name = "hr.nomina.semana.festivo"
    _description = "Confirmación de Día Festivo en Nómina"
    _order = "holiday_date asc, id asc"

    semana_id = fields.Many2one(
        "hr.nomina.semana",
        string="Nómina semanal",
        ondelete="cascade",
        index=True,
    )
    pago_id = fields.Many2one(
        "hr.pago.empleado",
        string="Recibo",
        ondelete="cascade",
        index=True,
    )
    leave_id = fields.Many2one(
        "resource.calendar.leaves",
        string="Día festivo",
        required=True,
        ondelete="cascade",
    )
    holiday_date = fields.Date(
        string="Fecha",
        compute="_compute_holiday_date",
        store=True,
    )
    modo_aplicado = fields.Selection(
        [
            ("completo", "Día completo (horario del día)"),
            ("contrato", "Horario contratado"),
            ("ninguno", "No aplicar (solo checadas)"),
        ],
        string="Aplicación confirmada",
        required=True,
        default="completo",
    )

    @api.depends("leave_id.date_from")
    def _compute_holiday_date(self):
        for rec in self:
            if rec.leave_id and rec.leave_id.date_from:
                tz_name = _get_payroll_tz_name(self.env)
                rec.holiday_date = _to_local_dt(rec.leave_id.date_from, tz_name).date()
            else:
                rec.holiday_date = False


class HrNominaSemana(models.Model):
    _name = "hr.nomina.semana"
    _description = "Nómina Semanal"
    _inherit = ["mail.thread"]
    _order = "date_from desc, id desc"

    _sql_constraints = [
        (
            "uniq_company_week",
            "UNIQUE(company_id, date_from, date_to)",
            "Ya existe una nómina semanal para esta empresa y rango de fechas.",
        ),
    ]

    name = fields.Char(
        string="Semana",
        compute="_compute_name",
        store=True,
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
    fecha_pago = fields.Date(
        string="Fecha de Pago",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    observaciones = fields.Text(string="Observaciones")
    es_semana_reparto_panes = fields.Boolean(
        string="Semana de reparto de panes",
        compute="_compute_es_semana_reparto_panes",
        store=True,
        readonly=False,
        help="Se activa automáticamente cuando es la última semana del mes. "
             "Al confirmar el primer pago de esta semana se hace el corte automático de panes.",
    )
    panes_corte_id = fields.Many2one(
        "hr.panes.corte",
        string="Corte de panes",
        readonly=True,
        copy=False,
    )

    pago_ids = fields.One2many(
        "hr.pago.empleado",
        "semana_id",
        string="Recibos de la semana",
    )
    abono_ids = fields.One2many(
        "hr.pago.empleado.abono",
        "semana_id",
        string="Préstamos y Abonos de la semana",
    )
    festivo_decision_ids = fields.One2many(
        "hr.nomina.semana.festivo",
        "semana_id",
        string="Festivos confirmados",
    )
    has_confirmable_festivos = fields.Boolean(
        string="Tiene festivos por confirmar",
        compute="_compute_has_confirmable_festivos",
    )

    estado = fields.Selection(
        selection=[
            ("borrador", "Borrador"),
            ("parcial", "Parcial"),
            ("pagado", "Pagado"),
        ],
        string="Estado",
        compute="_compute_totals",
        store=True,
        tracking=True,
    )
    recibo_count = fields.Integer(string="Recibos", compute="_compute_totals", store=True)
    borrador_count = fields.Integer(string="Borradores", compute="_compute_totals", store=True)
    total_horas = fields.Float(
        string="Total Horas",
        digits=(16, 2),
        compute="_compute_totals",
        store=True,
    )
    total_subtotal_horas = fields.Monetary(
        string="Subtotal Horas",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    total_percepciones = fields.Monetary(
        string="Bonos / Percepciones",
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
        string="Total a Pagar",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    missing_out_count = fields.Integer(
        string="Turnos sin salida",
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
        string="Alertas post-pago",
        compute="_compute_projected_diff_count",
    )

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise UserError(_("La fecha 'Hasta' no puede ser anterior a 'Desde'."))

    @api.depends("date_from", "date_to")
    def _compute_name(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                rec.name = f"Semana {_format_short_spanish_date(rec.date_from)} – {_format_short_spanish_date(rec.date_to)} {rec.date_to.year}"
            else:
                rec.name = _("Nueva semana")

    @api.depends("date_to")
    def _compute_es_semana_reparto_panes(self):
        for rec in self:
            if rec.date_to:
                rec.es_semana_reparto_panes = (rec.date_to + timedelta(days=7)).month != rec.date_to.month
            else:
                rec.es_semana_reparto_panes = False

    @api.depends(
        "pago_ids.estado",
        "pago_ids.horas_trabajadas",
        "pago_ids.subtotal_horas",
        "pago_ids.total_percepciones",
        "pago_ids.total_prima_vacacional",
        "pago_ids.total_retardos",
        "pago_ids.total_abonos_cuenta",
        "pago_ids.total_otras_deducciones",
        "pago_ids.total_neto",
        "pago_ids.missing_out_count",
        "pago_ids.projected_count",
        "pago_ids.continuous_count",
    )
    def _compute_totals(self):
        for rec in self:
            active_pagos = rec.pago_ids.filtered(lambda p: p.estado != "cancelado")
            draft_pagos = active_pagos.filtered(lambda p: p.estado == "borrador")
            paid_pagos = active_pagos.filtered(lambda p: p.estado == "pagado")
            rec.recibo_count = len(active_pagos)
            rec.borrador_count = len(draft_pagos)
            rec.total_horas = sum(active_pagos.mapped("horas_trabajadas"))
            rec.total_subtotal_horas = sum(active_pagos.mapped("subtotal_horas"))
            rec.total_percepciones = sum(active_pagos.mapped("total_percepciones"))
            rec.total_prima_vacacional = sum(active_pagos.mapped("total_prima_vacacional"))
            rec.total_retardos = sum(active_pagos.mapped("total_retardos"))
            rec.total_abonos_cuenta = sum(active_pagos.mapped("total_abonos_cuenta"))
            rec.total_otras_deducciones = sum(active_pagos.mapped("total_otras_deducciones"))
            rec.total_neto = sum(active_pagos.mapped("total_neto"))
            rec.missing_out_count = sum(active_pagos.mapped("missing_out_count"))
            rec.projected_count = sum(active_pagos.mapped("projected_count"))
            rec.continuous_count = sum(active_pagos.mapped("continuous_count"))
            if active_pagos and len(paid_pagos) == len(active_pagos):
                rec.estado = "pagado"
            elif paid_pagos and draft_pagos:
                rec.estado = "parcial"
            else:
                rec.estado = "borrador"

    @api.depends("pago_ids.projected_diff_count", "pago_ids.estado")
    def _compute_projected_diff_count(self):
        for rec in self:
            active_pagos = rec.pago_ids.filtered(lambda p: p.estado != "cancelado")
            rec.projected_diff_count = sum(active_pagos.mapped("projected_diff_count"))

    def unlink(self):
        for rec in self:
            if rec.pago_ids.filtered(lambda p: p.estado == "pagado"):
                raise UserError(_("No puedes eliminar una semana con recibos ya pagados (%s).", rec.name))
        return super().unlink()

    @api.model
    def _get_or_create_week(self, date_from, date_to, company=None, fecha_pago=None):
        company = company or self.env.company
        week = self.search([
            ("company_id", "=", company.id),
            ("date_from", "=", date_from),
            ("date_to", "=", date_to),
        ], limit=1)
        if not week:
            week = self.create({
                "company_id": company.id,
                "date_from": date_from,
                "date_to": date_to,
                "fecha_pago": fecha_pago or fields.Date.context_today(self),
            })
        week._link_matching_receipts()
        return week

    def _link_matching_receipts(self):
        Pago = self.env["hr.pago.empleado"]
        for rec in self:
            existing_emp_ids = set(
                rec.pago_ids.filtered(lambda p: p.estado != "cancelado").mapped("employee_id").ids
            )
            matching = Pago.search([
                ("company_id", "=", rec.company_id.id),
                ("date_from", "=", rec.date_from),
                ("date_to", "=", rec.date_to),
                ("estado", "!=", "cancelado"),
                ("semana_id", "=", False),
            ], order="id asc")
            to_link = Pago
            for pago in matching:
                if pago.employee_id.id in existing_emp_ids:
                    continue
                existing_emp_ids.add(pago.employee_id.id)
                to_link |= pago
            if to_link:
                to_link.write({"semana_id": rec.id})

    def _open_week_action(self, week):
        return {
            "type": "ir.actions.act_window",
            "name": week.name,
            "res_model": "hr.nomina.semana",
            "res_id": week.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_open_this_week(self):
        date_from, date_to = _current_week_bounds(self.env, 0)
        week = self._get_or_create_week(date_from, date_to, self.company_id or self.env.company)
        return self._open_week_action(week)

    def action_open_last_week(self):
        date_from, date_to = _current_week_bounds(self.env, 1)
        week = self._get_or_create_week(date_from, date_to, self.company_id or self.env.company)
        return self._open_week_action(week)

    @api.depends("date_from", "date_to", "company_id")
    def _compute_has_confirmable_festivos(self):
        for rec in self:
            rec.has_confirmable_festivos = bool(rec._get_confirmable_holidays())

    def _get_confirmable_holidays(self):
        self.ensure_one()
        if not self.date_from or not self.date_to:
            return self.env["resource.calendar.leaves"]
        tz_name = _get_payroll_tz_name(self.env)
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

    def _open_confirm_festivos_wizard(self, leaves, pago=None):
        self.ensure_one()
        tz_name = _get_payroll_tz_name(self.env)
        existing = {d.leave_id.id: d.modo_aplicado for d in self.festivo_decision_ids}
        if pago:
            for d in pago.festivo_decision_ids:
                existing[d.leave_id.id] = d.modo_aplicado
        line_vals = []
        for rl in leaves:
            rl_date = _to_local_dt(rl.date_from, tz_name).date()
            line_vals.append((0, 0, {
                "leave_id": rl.id,
                "holiday_date": rl_date,
                "holiday_name": rl.name or _("Día festivo"),
                "modo_aplicado": existing.get(rl.id, "completo"),
            }))
        wiz = self.env["hr.nomina.confirmar.festivo.wizard"].create({
            "semana_id": self.id,
            "pago_id": pago.id if pago else False,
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

    def action_confirm_festivos(self):
        self.ensure_one()
        leaves = self._get_confirmable_holidays()
        if not leaves:
            raise UserError(_("Esta semana no tiene días festivos configurados para confirmación."))
        return self._open_confirm_festivos_wizard(leaves)

    def action_recalculate_week(self):
        """Vincula recibos existentes de la semana, genera faltantes, recalcula y carga abonos abiertos."""
        if len(self) == 1 and not self.env.context.get("skip_holiday_confirm"):
            confirmable = self._get_confirmable_holidays()
            decided_ids = set(self.festivo_decision_ids.mapped("leave_id").ids)
            pending = confirmable.filtered(lambda rl: rl.id not in decided_ids)
            if pending:
                return self._open_confirm_festivos_wizard(pending)

        Pago = self.env["hr.pago.empleado"]
        Employee = self.env["hr.employee"]
        for rec in self:
            rec._link_matching_receipts()
            employees = Employee.search([
                ("active", "=", True),
                ("company_id", "=", rec.company_id.id),
                ("pago_por_horas", ">", 0),
            ], order="name asc, id asc")

            existing_by_emp = {
                p.employee_id.id: p
                for p in rec.pago_ids.filtered(lambda p: p.estado != "cancelado")
            }
            for emp in employees:
                if emp.id in existing_by_emp:
                    continue
                pago = Pago.create({
                    "semana_id": rec.id,
                    "employee_id": emp.id,
                    "company_id": rec.company_id.id,
                    "date_from": rec.date_from,
                    "date_to": rec.date_to,
                    "fecha": rec.fecha_pago,
                    "pago_por_horas": emp.pago_por_horas,
                })
                existing_by_emp[emp.id] = pago

            drafts = rec.pago_ids.filtered(lambda p: p.estado == "borrador")
            if not drafts and not rec.pago_ids.filtered(lambda p: p.estado != "cancelado"):
                raise UserError(_(
                    "No hay empleados con 'Pago por Hora' mayor a 0 ni recibos en esta semana. "
                    "Configura 'Pago por Hora' en Empleados › Ajustes de RR. HH. o crea el recibo manualmente."
                ))
            for pago in drafts:
                pago.action_calculate()
                if pago.employee_id._get_account_partner():
                    pago.action_load_open_accounts()
            if rec.panes_corte_id and rec.panes_corte_id.estado == "cerrado":
                rec.panes_corte_id.action_apply_to_week()
        return True

    def _ensure_panes_corte(self, cutoff_date=None):
        """Ejecuta el corte de panes si aún no existe para esta semana y aplica el bono a borradores."""
        self.ensure_one()
        if self.panes_corte_id and self.panes_corte_id.estado != "cancelado":
            if self.panes_corte_id.estado == "cerrado":
                self.panes_corte_id.action_apply_to_week()
            return self.panes_corte_id

        cut = cutoff_date or fields.Date.context_today(self)
        if self.date_from and cut < self.date_from:
            cut = self.date_from
        if self.date_to and cut > self.date_to:
            cut = self.date_to

        drafts = self.pago_ids.filtered(lambda p: p.estado == "borrador")
        for pago in drafts:
            pago.action_calculate()

        Corte = self.env["hr.panes.corte"]
        existing_draft = Corte.search([
            ("semana_id", "=", self.id),
            ("company_id", "=", self.company_id.id),
            ("estado", "=", "borrador"),
        ], order="id desc", limit=1)
        if existing_draft:
            existing_draft.action_close_and_apply()
            self.panes_corte_id = existing_draft.id
            return existing_draft

        date_from = Corte._get_next_date_from(self.company_id, cut)
        if date_from > cut:
            date_from = cut

        corte = Corte.create({
            "name": _panes_period_label(self.date_to or cut),
            "company_id": self.company_id.id,
            "semana_id": self.id,
            "date_from": date_from,
            "date_to": cut,
        })
        corte.action_close_and_apply()
        self.panes_corte_id = corte.id
        return corte

    def action_create_panes_corte(self):
        self.ensure_one()
        self._ensure_panes_corte(cutoff_date=self.fecha_pago or fields.Date.context_today(self))
        return True

    def action_load_week_abonos(self):
        """Carga préstamos y saldos POS abiertos en todos los recibos en Borrador de la semana."""
        for rec in self:
            rec._link_matching_receipts()
            drafts = rec.pago_ids.filtered(lambda p: p.estado == "borrador")
            for pago in drafts:
                if pago.employee_id._get_account_partner():
                    pago.action_load_open_accounts()
        return True

    def action_confirm_week_paid(self):
        """Confirma todos los recibos en Borrador de la semana y aplica sus abonos."""
        if not self.env.user.has_group("hr.group_hr_user"):
            raise UserError(_("No tienes permisos de RR. HH. para confirmar pagos de nómina."))
        for rec in self:
            rec._link_matching_receipts()
            drafts = rec.pago_ids.filtered(lambda p: p.estado == "borrador")
            if not drafts:
                raise UserError(_("No hay recibos en Borrador pendientes por confirmar en esta semana."))
            blocked = drafts.filtered(lambda p: p.missing_out_count > 0 and not p.ack_missing_out)
            if blocked:
                names = ", ".join(
                    f"{p.employee_id.name} ({p.missing_out_count} turno(s) sin salida)"
                    for p in blocked
                )
                raise UserError(_(
                    "Hay recibos con 'Falta salida' sin revisar: %s. "
                    "Abre cada recibo para corregir Asistencias y recalcular, o marca 'Confirmar aunque haya checadas sin salida'.",
                    names,
                ))
            drafts.action_confirm_paid()
            rec.message_post(
                body=_(
                    "Se confirmaron %(n)s recibo(s) de la semana como Pagado. Total neto: %(tot).2f",
                    n=len(drafts),
                    tot=sum(drafts.mapped("total_neto")),
                )
            )
        return True

    def action_print_all_tickets_58mm(self):
        """Genera un solo PDF de 58 mm con un ticket por página para todos los recibos activos de la semana."""
        self.ensure_one()
        self._link_matching_receipts()
        active_pagos = self.pago_ids.filtered(lambda p: p.estado != "cancelado").sorted(
            key=lambda p: (p.employee_id.name or "", p.id)
        )
        if not active_pagos:
            raise UserError(_("No hay recibos activos en esta semana para imprimir."))
        return self.env.ref("hr_pago_horas.action_report_nomina_ticket_58mm").report_action(active_pagos)
