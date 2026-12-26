from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrRetardoRegla(models.Model):
    _name = "hr.retardo.regla"
    _description = "Regla de Retardos y Salidas Tempranas"
    _order = "is_default desc, name, id"

    name = fields.Char(string="Nombre de la regla", required=True)
    active = fields.Boolean(default=True)
    is_default = fields.Boolean(
        string="Regla por defecto",
        default=False,
        help="Si está activa, se aplica automáticamente a los empleados que no tengan una regla asignada.",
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
    apply_all_shifts = fields.Boolean(
        string="Aplicar a todos los turnos del día",
        default=True,
        help="En turno partido (mañana y tarde), evalúa el retardo en cada entrada.",
    )
    apply_weekends = fields.Boolean(
        string="Aplicar en fines de semana",
        default=True,
        help="Evalúa retardos y salidas tempranas también en sábados y domingos.",
    )
    early_exit_tolerance_minutes = fields.Integer(
        string="Tolerancia de salida temprana (min)",
        default=5,
        help="Minutos antes de la hora de salida que no se descuentan (ej. 5 min: salir 7:25–7:29 pm cuenta como 7:30 pm).",
    )
    cap_extra_minutes = fields.Boolean(
        string="No sumar minutos extra en nómina",
        default=True,
        help="Si el empleado entra antes o sale después de su horario, la nómina topa el cálculo a su hora programada.",
    )
    project_open_shifts_today = fields.Boolean(
        string="Proyectar turnos en curso de hoy",
        default=True,
        help="Si se genera/paga la nómina antes de que el empleado registre su salida hoy (ej. domingo 12 pm o viernes 6 pm), "
             "se proyecta su salida a la hora programada de ese turno para no marcarlo como 'Falta salida'.",
    )
    line_ids = fields.One2many(
        "hr.retardo.escala",
        "rule_id",
        string="Escala de retardos",
        copy=True,
    )
    day_hours_ids = fields.One2many(
        "hr.retardo.dia.horas",
        "rule_id",
        string="Horas pagables por día",
        copy=True,
    )

    @api.constrains("early_exit_tolerance_minutes")
    def _check_early_tolerance(self):
        for rule in self:
            if rule.early_exit_tolerance_minutes < 0:
                raise ValidationError(_("La tolerancia de salida temprana no puede ser negativa."))

    def _unset_other_defaults(self):
        for rule in self:
            if not rule.is_default or not rule.active:
                continue
            others = self.search([
                ("id", "!=", rule.id),
                ("company_id", "=", rule.company_id.id),
                ("is_default", "=", True),
                ("active", "=", True),
            ])
            if others:
                super(HrRetardoRegla, others).write({"is_default": False})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._unset_other_defaults()
        return records

    def write(self, vals):
        res = super().write(vals)
        if vals.get("is_default") or vals.get("active") or "company_id" in vals:
            self._unset_other_defaults()
        return res

    @api.model
    def get_default_rule(self, company):
        rule = self.search([
            ("company_id", "=", company.id),
            ("is_default", "=", True),
            ("active", "=", True),
        ], limit=1)
        if not rule:
            rule = self.search([
                ("company_id", "=", company.id),
                ("active", "=", True),
            ], limit=1)
        return rule

    def get_day_override_hours(self, work_date):
        """Retorna las horas pagables fijas configuradas para ese día de la semana, o 0.0 si no aplica."""
        self.ensure_one()
        if not work_date:
            return 0.0
        dow = str(work_date.weekday())
        line = self.day_hours_ids.filtered(lambda r: r.dayofweek == dow)[:1]
        return line.horas_pagables_fijas if line else 0.0

    def evaluate_late_minutes(self, late_minutes):
        """Evalúa los minutos de retardo truncados contra los escalones configurados.

        Retorna un dict con penalty_type, amount, hours_to_deduct y label.
        """
        self.ensure_one()
        mins = max(int(late_minutes or 0), 0)
        for line in self.line_ids.sorted(key=lambda r: (r.min_from, r.sequence, r.id)):
            in_lower = mins >= line.min_from
            in_upper = (line.min_to == 0) or (mins <= line.min_to)
            if in_lower and in_upper:
                if line.penalty_type == "tolerance":
                    range_txt = f"{line.min_from}–{line.min_to} min" if line.min_to else f"{line.min_from}+ min"
                    return {
                        "penalty_type": "tolerance",
                        "amount": 0.0,
                        "hours_to_deduct": 0.0,
                        "percent_of_day": 0.0,
                        "label": line.note or _("Tolerancia (%s)", range_txt),
                    }
                if line.penalty_type == "fixed_amount":
                    range_txt = (
                        f"{line.min_from} min"
                        if line.min_from == line.min_to
                        else (f"{line.min_from}–{line.min_to} min" if line.min_to else f"{line.min_from}+ min")
                    )
                    return {
                        "penalty_type": "fixed_amount",
                        "amount": line.amount or 0.0,
                        "hours_to_deduct": 0.0,
                        "percent_of_day": 0.0,
                        "label": line.note or _("Retardo %s", range_txt),
                    }
                if line.penalty_type == "pct_day_pay":
                    pct = line.percent_of_day or 0.0
                    return {
                        "penalty_type": "pct_day_pay",
                        "amount": 0.0,
                        "hours_to_deduct": 0.0,
                        "percent_of_day": pct,
                        "label": line.note or _("Retardo %s%% del día", f"{pct:g}"),
                    }
                hrs = line.hours_to_deduct if line.hours_to_deduct > 0 else 1.0
                return {
                    "penalty_type": "deduct_hour",
                    "amount": 0.0,
                    "hours_to_deduct": hrs,
                    "percent_of_day": 0.0,
                    "label": line.note or _("Retardo ≥ %s min (descuenta %.2f h)", line.min_from, hrs),
                }
        return {
            "penalty_type": "tolerance",
            "amount": 0.0,
            "hours_to_deduct": 0.0,
            "percent_of_day": 0.0,
            "label": _("Sin penalización (%s min)", mins) if mins else _("A tiempo"),
        }


class HrRetardoEscala(models.Model):
    _name = "hr.retardo.escala"
    _description = "Escalón de Regla de Retardo"
    _order = "min_from asc, sequence asc, id asc"

    rule_id = fields.Many2one(
        "hr.retardo.regla",
        string="Regla",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    currency_id = fields.Many2one(
        "res.currency",
        related="rule_id.currency_id",
        readonly=True,
    )
    min_from = fields.Integer(string="Desde (min)", required=True, default=0)
    min_to = fields.Integer(
        string="Hasta (min)",
        default=0,
        help="Usa 0 para indicar 'en adelante' sin límite superior.",
    )
    penalty_type = fields.Selection(
        [
            ("tolerance", "Tolerancia ($0)"),
            ("fixed_amount", "Monto fijo ($)"),
            ("deduct_hour", "Descontar hora(s) normal(es)"),
            ("pct_day_pay", "Porcentaje del día (%)"),
        ],
        string="Tipo de sanción",
        required=True,
        default="fixed_amount",
    )
    amount = fields.Monetary(
        string="Monto de descuento",
        currency_field="currency_id",
        default=0.0,
    )
    hours_to_deduct = fields.Float(
        string="Horas a descontar",
        digits=(16, 2),
        default=1.0,
    )
    percent_of_day = fields.Float(
        string="% del día",
        digits=(16, 2),
        default=0.0,
        help="Porcentaje del pago de la jornada completa de ese día (ej. 10 = 10% de las horas del día × tarifa por hora).",
    )
    note = fields.Char(string="Etiqueta / Descripción")

    @api.constrains("min_from", "min_to", "amount", "hours_to_deduct", "percent_of_day", "penalty_type")
    def _check_bracket(self):
        for rec in self:
            if rec.min_from < 0 or rec.min_to < 0:
                raise ValidationError(_("Los minutos no pueden ser negativos."))
            if rec.min_to and rec.min_to < rec.min_from:
                raise ValidationError(_("El límite superior ('Hasta') no puede ser menor que 'Desde'."))
            if rec.amount < 0:
                raise ValidationError(_("El monto de descuento no puede ser negativo."))
            if rec.percent_of_day < 0:
                raise ValidationError(_("El porcentaje del día no puede ser negativo."))
            if rec.penalty_type == "deduct_hour" and rec.hours_to_deduct <= 0:
                raise ValidationError(_("Las horas a descontar deben ser mayores que cero."))
            if rec.penalty_type == "pct_day_pay" and not (0 < rec.percent_of_day <= 100):
                raise ValidationError(_("El porcentaje del día debe ser mayor a 0 y máximo 100%."))


class HrRetardoDiaHoras(models.Model):
    _name = "hr.retardo.dia.horas"
    _description = "Horas Pagables Fijas por Día"
    _order = "dayofweek asc, id asc"

    rule_id = fields.Many2one(
        "hr.retardo.regla",
        string="Regla",
        required=True,
        ondelete="cascade",
    )
    dayofweek = fields.Selection(
        [
            ("0", "Lunes"),
            ("1", "Martes"),
            ("2", "Miércoles"),
            ("3", "Jueves"),
            ("4", "Viernes"),
            ("5", "Sábado"),
            ("6", "Domingo"),
        ],
        string="Día de la semana",
        required=True,
        default="6",
    )
    horas_pagables_fijas = fields.Float(
        string="Horas pagables",
        digits=(16, 2),
        required=True,
        default=6.0,
        help="Reemplaza la duración del horario en nómina para ese día en todos los casos (asistencia, proyectado, vacaciones, festivo).",
    )
    note = fields.Char(string="Motivo / Descripción")

    _sql_constraints = [
        (
            "uniq_rule_dayofweek",
            "unique(rule_id, dayofweek)",
            "Solo puedes configurar una regla de horas pagables por día de la semana.",
        ),
    ]

    @api.constrains("horas_pagables_fijas")
    def _check_horas_pagables_fijas(self):
        for rec in self:
            if rec.horas_pagables_fijas <= 0:
                raise ValidationError(_("Las horas pagables fijas deben ser mayores que cero."))
