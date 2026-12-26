from collections import defaultdict
from datetime import date, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


WORKED_PANES_STATUSES = (
    "ok",
    "late",
    "early_exit",
    "late_and_early",
    "continuous",
    "extra_day",
)

_SPANISH_MONTHS = (
    "",
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
)


def _panes_period_label(dt):
    if not dt:
        return _("Corte de panes")
    return _("Panes %s %s", _SPANISH_MONTHS[dt.month], dt.year)


def _allocate_largest_remainder(total_amount, weights_by_key):
    """Reparte `total_amount` proporcionalmente a `weights_by_key` con precisión de centavos
    garantizando que la suma exacta coincida con `total_amount`.
    """
    total_cents = int(round(max(float(total_amount or 0.0), 0.0) * 100))
    total_weight = sum(max(float(w or 0.0), 0.0) for w in weights_by_key.values())
    if total_cents <= 0 or total_weight <= 0:
        return {k: 0.0 for k in weights_by_key}

    floors = {}
    remainders = []
    for k in sorted(weights_by_key.keys()):
        w = max(float(weights_by_key[k] or 0.0), 0.0)
        exact = (total_cents * w) / total_weight
        floor_c = int(exact)
        floors[k] = floor_c
        remainders.append((exact - floor_c, k))

    leftover = total_cents - sum(floors.values())
    remainders.sort(key=lambda item: (-item[0], item[1]))
    for i in range(max(leftover, 0)):
        floors[remainders[i][1]] += 1

    return {k: round(floors[k] / 100.0, 2) for k in weights_by_key}


class HrPanesCorte(models.Model):
    _name = "hr.panes.corte"
    _description = "Corte y Reparto de Panes (Fondo Común)"
    _inherit = ["mail.thread"]
    _order = "date_to desc, id desc"

    name = fields.Char(
        string="Nombre",
        required=True,
        default=lambda self: _panes_period_label(fields.Date.context_today(self)),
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
    semana_id = fields.Many2one(
        "hr.nomina.semana",
        string="Semana de reparto",
        ondelete="set null",
        index=True,
        help="Semana en cuyos recibos se agregará el bono '+ Reparto de panes'.",
    )
    date_from = fields.Date(
        string="Desde",
        required=True,
        default=lambda self: date(fields.Date.context_today(self).year, 1, 1),
        tracking=True,
    )
    date_to = fields.Date(
        string="Fecha de corte",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        help="Todo lo acumulado hasta esta fecha (inclusive) entra en este corte; "
             "lo posterior pasa automáticamente al corte del siguiente mes.",
    )
    estado = fields.Selection(
        [
            ("borrador", "Borrador"),
            ("cerrado", "Cerrado"),
            ("cancelado", "Cancelado"),
        ],
        string="Estado",
        default="borrador",
        readonly=True,
        tracking=True,
    )
    fondo_total = fields.Monetary(
        string="Fondo de panes",
        currency_field="currency_id",
        readonly=True,
        tracking=True,
    )
    total_horas = fields.Float(
        string="Total horas reales",
        digits=(16, 2),
        readonly=True,
    )
    valor_por_hora = fields.Monetary(
        string="Valor por hora",
        currency_field="currency_id",
        compute="_compute_rate",
    )
    empleado_count = fields.Integer(
        string="Participantes",
        compute="_compute_summary",
        store=True,
    )
    total_repartido = fields.Monetary(
        string="Total repartido",
        currency_field="currency_id",
        compute="_compute_summary",
        store=True,
    )
    observaciones = fields.Text(string="Observaciones")
    line_ids = fields.One2many(
        "hr.panes.corte.linea",
        "corte_id",
        string="Reparto por empleado",
        copy=False,
    )

    @api.constrains("date_from", "date_to", "estado", "company_id")
    def _check_dates_no_overlap(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise ValidationError(_("La fecha de corte no puede ser anterior a 'Desde'."))
            if rec.estado != "cerrado":
                continue
            overlap = self.search([
                ("id", "!=", rec.id),
                ("company_id", "=", rec.company_id.id),
                ("estado", "=", "cerrado"),
                ("date_from", "<=", rec.date_to),
                ("date_to", ">=", rec.date_from),
            ], limit=1)
            if overlap:
                raise ValidationError(_(
                    "El rango %(f1)s – %(t1)s se empalma con el corte cerrado '%(name)s' (%(f2)s – %(t2)s).",
                    f1=rec.date_from,
                    t1=rec.date_to,
                    name=overlap.name,
                    f2=overlap.date_from,
                    t2=overlap.date_to,
                ))

    @api.depends("fondo_total", "total_horas")
    def _compute_rate(self):
        for rec in self:
            rec.valor_por_hora = (rec.fondo_total / rec.total_horas) if rec.total_horas > 0 else 0.0

    @api.depends("line_ids.monto_panes")
    def _compute_summary(self):
        for rec in self:
            rec.empleado_count = len(rec.line_ids)
            rec.total_repartido = sum(rec.line_ids.mapped("monto_panes"))

    @api.model
    def _get_next_date_from(self, company, cutoff_date):
        """Devuelve el día siguiente al último corte cerrado anterior a `cutoff_date`,
        o 1 de enero del año de `cutoff_date` si no hay cortes previos.
        """
        prev = self.search([
            ("company_id", "=", company.id),
            ("estado", "=", "cerrado"),
            ("date_to", "<", cutoff_date),
        ], order="date_to desc, id desc", limit=1)
        if prev:
            return prev.date_to + timedelta(days=1)
        return date(cutoff_date.year, 1, 1)

    def write(self, vals):
        protected = {"semana_id", "date_from", "date_to", "company_id"}
        if protected.intersection(vals.keys()):
            for rec in self:
                if rec.estado != "borrador":
                    raise UserError(_(
                        "No puedes modificar la semana, fechas ni empresa de un corte de panes que no está en Borrador (%s).",
                        rec.name,
                    ))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.estado == "cerrado":
                raise UserError(_("No puedes eliminar un corte de panes cerrado (%s).", rec.name))
        return super().unlink()

    def action_compute(self):
        """Calcula el fondo de panes y el reparto proporcional usando solo horas trabajadas reales."""
        LineaPago = self.env["hr.pago.empleado.linea"].sudo()
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Solo puedes recalcular un corte de panes en estado Borrador."))
            raw_lines = LineaPago.search([
                ("pago_id.company_id", "=", rec.company_id.id),
                ("pago_id.estado", "in", ("borrador", "pagado")),
                ("work_date", ">=", rec.date_from),
                ("work_date", "<=", rec.date_to),
            ])
            # Deduplica por (empleado, fecha) prefiriendo recibos Pagados sobre Borradores
            best_receipt = {}
            grouped = defaultdict(list)
            for l in raw_lines:
                emp_id = l.pago_id.employee_id.id
                if not emp_id:
                    continue
                key = (emp_id, l.work_date)
                rank = (1 if l.pago_id.estado == "pagado" else 0, l.pago_id.id)
                prev = best_receipt.get(key)
                if prev is None or rank > prev[0]:
                    best_receipt[key] = (rank, l.pago_id.id)
                grouped[(emp_id, l.work_date, l.pago_id.id)].append(l)

            emp_hours = defaultdict(float)
            emp_panes = defaultdict(float)
            fondo = 0.0
            for (emp_id, work_date), (_rank, pago_id) in best_receipt.items():
                seen_att_ids = set()
                for l in grouped[(emp_id, work_date, pago_id)]:
                    if l.descuento_final and l.descuento_final > 0:
                        fondo += l.descuento_final
                        emp_panes[emp_id] += l.descuento_final
                    if l.status in WORKED_PANES_STATUSES:
                        if l.attendance_id:
                            att = l.attendance_id
                            if (
                                att.check_in
                                and att.check_out
                                and not att.zk_incomplete_checkout
                                and att.id not in seen_att_ids
                            ):
                                seen_att_ids.add(att.id)
                                real_h = (att.check_out - att.check_in).total_seconds() / 3600.0
                                if real_h > 0:
                                    emp_hours[emp_id] += real_h
                        elif l.horas_pagables > 0:
                            emp_hours[emp_id] += l.horas_pagables

            fondo = round(fondo, 2)
            total_horas = round(sum(emp_hours.values()), 2)
            allocations = _allocate_largest_remainder(fondo, emp_hours)

            rec.line_ids.unlink()
            emp_ids = sorted(set(emp_hours.keys()) | set(emp_panes.keys()))
            Employee = self.env["hr.employee"].sudo()
            emps_by_id = {e.id: e for e in Employee.browse(emp_ids)}
            new_vals = []
            for emp_id in sorted(emp_ids, key=lambda eid: emps_by_id[eid].name or ""):
                hrs = round(emp_hours.get(emp_id, 0.0), 2)
                if hrs <= 0 and emp_panes.get(emp_id, 0.0) <= 0:
                    continue
                pct = round((hrs / total_horas) * 100.0, 2) if total_horas > 0 else 0.0
                new_vals.append({
                    "corte_id": rec.id,
                    "employee_id": emp_id,
                    "horas_trabajadas": hrs,
                    "porcentaje": pct,
                    "panes_aportados": round(emp_panes.get(emp_id, 0.0), 2),
                    "monto_panes": allocations.get(emp_id, 0.0),
                })

            rec.write({
                "fondo_total": fondo,
                "total_horas": total_horas,
            })
            if new_vals:
                self.env["hr.panes.corte.linea"].create(new_vals)
        return True

    def action_close_and_apply(self):
        if not self.env.user.has_group("hr.group_hr_user"):
            raise UserError(_("No tienes permisos de RR. HH. para cerrar el corte de panes."))
        for rec in self:
            if rec.estado != "borrador":
                raise UserError(_("Este corte de panes no está en estado Borrador."))
            rec.action_compute()
            rec.estado = "cerrado"
            if rec.semana_id and not rec.semana_id.panes_corte_id:
                rec.semana_id.panes_corte_id = rec.id
            rec.action_apply_to_week()
            rec.message_post(
                body=_(
                    "Corte de panes cerrado (%(d1)s – %(d2)s). Fondo: %(f).2f · Horas reales: %(h).2f.",
                    d1=rec.date_from,
                    d2=rec.date_to,
                    f=rec.fondo_total,
                    h=rec.total_horas,
                )
            )
        return True

    def action_apply_to_week(self):
        """Agrega o actualiza el bono '+ Reparto de panes' en los recibos en Borrador de la semana."""
        Ajuste = self.env["hr.pago.empleado.ajuste"].sudo()
        for rec in self:
            if rec.estado != "cerrado" or not rec.semana_id:
                continue
            pagos_by_emp = {
                p.employee_id.id: p
                for p in rec.semana_id.pago_ids.filtered(lambda p: p.estado == "borrador")
            }
            concepto = _("Reparto de panes (%s)", rec.name)
            for line in rec.line_ids:
                if line.monto_panes <= 0:
                    continue
                pago = pagos_by_emp.get(line.employee_id.id)
                if not pago:
                    continue
                other_apply = Ajuste.search([
                    ("panes_corte_linea_id", "=", line.id),
                    ("pago_id", "!=", pago.id),
                    ("pago_id.estado", "!=", "cancelado"),
                ], limit=1)
                if other_apply:
                    raise UserError(_(
                        "El reparto de panes de %(emp)s (corte %(corte)s) ya fue aplicado en otro recibo (%(pago)s).",
                        emp=line.employee_id.name,
                        corte=rec.name,
                        pago=other_apply.pago_id.name,
                    ))
                existing = Ajuste.search([
                    ("pago_id", "=", pago.id),
                    ("panes_corte_linea_id", "=", line.id),
                ], limit=1)
                if existing:
                    existing.write({
                        "concepto": concepto,
                        "monto": line.monto_panes,
                    })
                else:
                    Ajuste.create({
                        "pago_id": pago.id,
                        "tipo": "percepcion",
                        "concepto": concepto,
                        "monto": line.monto_panes,
                        "panes_corte_linea_id": line.id,
                    })
                if line.pago_id != pago:
                    line.pago_id = pago.id
        return True

    def action_reopen_draft(self):
        """Revierte un corte cerrado a Borrador y retira sus bonos si ningún recibo ha sido pagado."""
        if not self.env.user.has_group("hr.group_hr_user"):
            raise UserError(_("No tienes permisos de RR. HH. para revertir un corte de panes."))
        Ajuste = self.env["hr.pago.empleado.ajuste"].sudo()
        for rec in self:
            if rec.estado != "cerrado":
                raise UserError(_("Solo puedes revertir un corte en estado Cerrado."))
            ajustes = Ajuste.search([("panes_corte_linea_id", "in", rec.line_ids.ids)])
            paid = ajustes.filtered(lambda a: a.pago_id.estado == "pagado")
            paid_lines = rec.line_ids.filtered(lambda l: l.pago_id.estado == "pagado")
            if paid or paid_lines:
                names = ", ".join(sorted(set(paid.mapped("pago_id.name")) | set(paid_lines.mapped("pago_id.name"))))
                raise UserError(_(
                    "No puedes revertir este corte porque ya hay recibos pagados con su bono aplicado (%s).",
                    names,
                ))
            if ajustes:
                ajustes.unlink()
            rec.line_ids.write({"pago_id": False})
            if rec.semana_id and rec.semana_id.panes_corte_id == rec:
                rec.semana_id.panes_corte_id = False
            rec.estado = "borrador"
            rec.message_post(body=_("Corte de panes revertido a Borrador y bonos retirados de los recibos en Borrador."))
        return True

    def action_cancel(self):
        for rec in self:
            if rec.estado == "cerrado":
                raise UserError(_("No se puede cancelar un corte de panes ya cerrado."))
            rec.estado = "cancelado"
        return True


class HrPanesCorteLinea(models.Model):
    _name = "hr.panes.corte.linea"
    _description = "Reparto Individual de Panes"
    _order = "monto_panes desc, employee_id asc, id asc"

    corte_id = fields.Many2one(
        "hr.panes.corte",
        string="Corte de panes",
        required=True,
        ondelete="cascade",
        index=True,
    )
    estado = fields.Selection(related="corte_id.estado", readonly=True)
    currency_id = fields.Many2one(related="corte_id.currency_id", readonly=True)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Empleado",
        required=True,
        ondelete="restrict",
    )
    horas_trabajadas = fields.Float(
        string="Horas reales",
        digits=(16, 2),
        default=0.0,
    )
    porcentaje = fields.Float(
        string="% Reparto",
        digits=(16, 2),
        default=0.0,
    )
    panes_aportados = fields.Monetary(
        string="Panes generados",
        currency_field="currency_id",
        default=0.0,
    )
    monto_panes = fields.Monetary(
        string="Le corresponde",
        currency_field="currency_id",
        default=0.0,
    )
    pago_id = fields.Many2one(
        "hr.pago.empleado",
        string="Recibo aplicado",
        ondelete="set null",
    )
