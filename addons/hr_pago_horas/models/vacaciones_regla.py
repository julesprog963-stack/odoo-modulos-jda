from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import math

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrVacacionesRegla(models.Model):
    _name = "hr.vacaciones.regla"
    _description = "Regla de Vacaciones (LFT)"
    _order = "is_default desc, name, id"

    name = fields.Char(string="Nombre de la regla", required=True)
    active = fields.Boolean(default=True)
    is_default = fields.Boolean(
        string="Regla por defecto",
        default=False,
        help="Si está activa, se aplica automáticamente a los empleados sin regla específica.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    leave_type_id = fields.Many2one(
        "hr.leave.type",
        string="Tipo de ausencia (Vacaciones)",
        domain=[("requires_allocation", "=", "yes")],
        help="Tipo de tiempo personal de Odoo donde se crearán las asignaciones LFT.",
    )
    default_cutoff_mode = fields.Selection(
        [
            ("auto", "Automático (>1 año: anual ene–dic · ≤1 año: aniversario)"),
            ("anual", "Corte anual (1 ene – 31 dic)"),
            ("aniversario", "Por aniversario laboral (fecha de ingreso)"),
        ],
        string="Corte por defecto",
        default="auto",
        required=True,
        help="Define cómo se calcula el periodo para empleados que tengan 'Según regla general'.",
    )
    prima_vacacional_pct = fields.Float(
        string="Prima vacacional (%)",
        digits=(16, 2),
        default=25.0,
        help="Art. 80 LFT: mínimo 25% sobre el salario correspondiente a los días de vacaciones.",
    )
    dias_base_anio_art77 = fields.Integer(
        string="Días base anual (Art. 77)",
        default=365,
        help="Divisor estándar para trabajadores discontinuos / de temporada: (días asistidos ÷ base) × días tabla LFT.",
    )
    art77_rounding_mode = fields.Selection(
        [
            ("exact", "Decimales exactos (2 dec. — criterio LFT / pro operario)"),
            ("half_up", "Medio día hacia arriba (0.5)"),
            ("ceil", "Entero hacia arriba (a favor del trabajador)"),
            ("standard", "Redondeo estándar (≥0.5 sube a entero)"),
        ],
        string="Redondeo Art. 77",
        default="exact",
        required=True,
        help="La LFT no exige redondear a enteros; conservar decimales exactos evita afectar al trabajador al calcular el pago proporcional.",
    )
    meses_otorgamiento = fields.Integer(
        string="Plazo para otorgarlas (meses)",
        default=6,
        help="Art. 81 LFT: las vacaciones deben concederse dentro de los 6 meses siguientes al cumplimiento del año.",
    )
    meses_prescripcion = fields.Integer(
        string="Prescripción legal (meses)",
        default=18,
        help="Art. 81 + Art. 516 LFT: 6 meses para otorgarlas + 12 meses de prescripción = 18 meses.",
    )
    line_ids = fields.One2many(
        "hr.vacaciones.escala",
        "rule_id",
        string="Tabla LFT (Art. 76)",
        copy=True,
    )

    @api.constrains("prima_vacacional_pct", "dias_base_anio_art77", "meses_otorgamiento", "meses_prescripcion")
    def _check_values(self):
        for rec in self:
            if rec.prima_vacacional_pct < 0:
                raise ValidationError(_("La prima vacacional no puede ser negativa."))
            if rec.dias_base_anio_art77 <= 0:
                raise ValidationError(_("Los días base anual (Art. 77) deben ser mayores a cero."))
            if rec.meses_otorgamiento < 0 or rec.meses_prescripcion < 0:
                raise ValidationError(_("Los meses de plazo/prescripción no pueden ser negativos."))

    @api.constrains("is_default", "company_id", "active")
    def _check_single_default(self):
        for rec in self:
            if not rec.is_default or not rec.active:
                continue
            others = self.search([
                ("id", "!=", rec.id),
                ("company_id", "=", rec.company_id.id),
                ("is_default", "=", True),
                ("active", "=", True),
            ])
            if others:
                others.write({"is_default": False})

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

    def get_lft_days(self, years_of_service):
        """Devuelve los días de vacaciones según la tabla Art. 76 configurada.

        Si years_of_service excede el último escalón, suma +2 días por cada 5 años adicionales.
        """
        self.ensure_one()
        yrs = max(int(years_of_service or 0), 1)
        lines = self.line_ids.sorted(key=lambda l: (l.year_from, l.sequence, l.id))
        for line in lines:
            in_low = yrs >= line.year_from
            in_high = (line.year_to == 0) or (yrs <= line.year_to)
            if in_low and in_high:
                return float(line.vacation_days)
        if lines:
            last = lines[-1]
            if last.year_to and yrs > last.year_to:
                extra_blocks = math.ceil((yrs - last.year_to) / 5.0)
                return float(last.vacation_days + extra_blocks * 2.0)
        # Fallback legal Art. 76 LFT si vacían la tabla
        if yrs <= 5:
            return float(10 + yrs * 2)
        return float(20 + ((yrs - 1) // 5) * 2)

    def round_art77_days(self, raw_days):
        self.ensure_one()
        val = max(float(raw_days or 0.0), 0.0)
        if self.art77_rounding_mode == "half_up":
            return math.ceil(val * 2.0 - 1e-9) / 2.0
        if self.art77_rounding_mode == "ceil":
            return float(math.ceil(val - 1e-9))
        if self.art77_rounding_mode == "standard":
            return float(Decimal(str(val)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return round(val, 2)

    def resolve_cutoff_mode(self, employee, ref_date=None):
        """Resuelve 'anual' o 'aniversario' según configuración del empleado y la regla."""
        self.ensure_one()
        mode = employee.vacaciones_corte or "rule"
        if mode == "rule":
            mode = self.default_cutoff_mode
        if mode in ("anual", "aniversario"):
            return mode
        # Modo 'auto': >1 año de antigüedad -> corte anual; <=1 año -> aniversario laboral
        ref_date = ref_date or fields.Date.context_today(self)
        if not employee.fecha_ingreso:
            return "aniversario"
        years = relativedelta(ref_date, employee.fecha_ingreso).years
        return "anual" if years >= 1 else "aniversario"

    def compute_period_and_days(self, employee, target_year, ref_date=None, count_attendances=True, manual_attended_days=None):
        """Calcula periodo evaluado, ventana de goce/prescripción y días LFT (Art. 76 o Art. 77).

        - Corte anual (target_year): evalúa [target_year-1-01-01, target_year-1-12-31] y otorga a partir de target_year-01-01.
        - Corte aniversario (target_year): evalúa el año cumplido cuyo aniversario cae en target_year
          y otorga a partir de la fecha de aniversario (si la fecha de ingreso fue en target_year, usa el 1.er aniversario).
        """
        self.ensure_one()
        hire_date = employee.fecha_ingreso
        if not hire_date:
            raise ValidationError(_(
                "El empleado %s no tiene configurada su 'Fecha de ingreso'. "
                "Captúrala en Empleados › Ajustes de RR. HH. › Vacaciones (LFT).",
                employee.name,
            ))
        ref_date = ref_date or date(target_year, 1, 1)
        cutoff = self.resolve_cutoff_mode(employee, ref_date=ref_date)
        vac_type = employee.vacaciones_tipo or "art_76"

        if cutoff == "anual":
            eval_start = max(date(target_year - 1, 1, 1), hire_date)
            eval_end = date(target_year - 1, 12, 31)
            grant_start = date(target_year, 1, 1)
            years_completed = max(relativedelta(eval_end + relativedelta(days=1), hire_date).years, 0)
        else:
            try:
                anniv_in_year = date(target_year, hire_date.month, hire_date.day)
            except ValueError:
                # 29 de febrero en año no bisiesto
                anniv_in_year = date(target_year, 2, 28)
            if anniv_in_year <= hire_date:
                try:
                    anniv_in_year = date(target_year + 1, hire_date.month, hire_date.day)
                except ValueError:
                    anniv_in_year = date(target_year + 1, 2, 28)
            eval_start = max(anniv_in_year - relativedelta(years=1), hire_date)
            eval_end = anniv_in_year - relativedelta(days=1)
            grant_start = anniv_in_year
            years_completed = max(relativedelta(anniv_in_year, hire_date).years, 0)

        table_days = self.get_lft_days(max(years_completed, 1))
        if manual_attended_days is not None and manual_attended_days > 0:
            attended_days = int(manual_attended_days)
        else:
            attended_days = 0
            if count_attendances and eval_end >= eval_start:
                attended_days = employee._count_distinct_attendance_days(eval_start, eval_end)

        if vac_type == "art_77":
            base = float(self.dias_base_anio_art77 or 365)
            raw_days = (attended_days / base) * table_days if base > 0 else 0.0
            final_days = self.round_art77_days(raw_days)
        elif cutoff == "anual" and years_completed < 1:
            if eval_start > eval_end:
                table_days = 0.0
                raw_days = 0.0
                final_days = 0.0
            else:
                days_in_period = (eval_end - eval_start).days + 1
                year_days = (date(target_year - 1, 12, 31) - date(target_year - 1, 1, 1)).days + 1
                raw_days = (days_in_period / float(year_days)) * table_days if year_days > 0 else 0.0
                final_days = round(raw_days, 2)
        else:
            raw_days = table_days
            final_days = table_days

        deadline_date = grant_start + relativedelta(months=max(int(self.meses_otorgamiento), 0))
        expiry_date = grant_start + relativedelta(months=max(int(self.meses_prescripcion), 0))

        return {
            "vac_type": vac_type,
            "cutoff": cutoff,
            "target_year": target_year,
            "eval_start": eval_start,
            "eval_end": eval_end,
            "grant_start": grant_start,
            "deadline_date": deadline_date,
            "expiry_date": expiry_date,
            "years_completed": years_completed,
            "attended_days": attended_days,
            "table_days": table_days,
            "raw_days": round(raw_days, 4),
            "final_days": final_days,
        }


class HrVacacionesEscala(models.Model):
    _name = "hr.vacaciones.escala"
    _description = "Escalón de Antigüedad de Vacaciones (LFT Art. 76)"
    _order = "year_from asc, sequence asc, id asc"

    rule_id = fields.Many2one(
        "hr.vacaciones.regla",
        string="Regla",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    year_from = fields.Integer(string="Desde (años)", required=True, default=1)
    year_to = fields.Integer(
        string="Hasta (años)",
        default=0,
        help="Usa 0 para indicar sin límite superior.",
    )
    vacation_days = fields.Float(
        string="Días LFT",
        digits=(16, 2),
        required=True,
        default=12.0,
    )
    note = fields.Char(string="Referencia")

    @api.constrains("year_from", "year_to", "vacation_days")
    def _check_bracket(self):
        for rec in self:
            if rec.year_from < 0 or rec.year_to < 0:
                raise ValidationError(_("Los años de antigüedad no pueden ser negativos."))
            if rec.year_to and rec.year_to < rec.year_from:
                raise ValidationError(_("El año 'Hasta' no puede ser menor que 'Desde'."))
            if rec.vacation_days < 0:
                raise ValidationError(_("Los días de vacaciones no pueden ser negativos."))
