from datetime import date, datetime

import pytz

from psycopg2 import IntegrityError

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAguinaldo(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tz = "America/Mexico_City"
        cls.cal_base = cls.env.ref("hr_pago_horas.calendar_refaccionaria_base")
        cls.cal_wknd = cls.env.ref("hr_pago_horas.calendar_refaccionaria_fin_semana")
        cls.cal_brandon = cls.env["resource.calendar"].create({
            "name": "Horario Contratado Brandon Aguinaldo QA",
            "tz": cls.tz,
            "attendance_ids": [
                (0, 0, {"name": "Lun mañana", "dayofweek": "0", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Mar mañana", "dayofweek": "1", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Mar tarde", "dayofweek": "1", "hour_from": 16.0, "hour_to": 19.5, "day_period": "afternoon"}),
                (0, 0, {"name": "Mié mañana", "dayofweek": "2", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Mié tarde", "dayofweek": "2", "hour_from": 16.0, "hour_to": 19.5, "day_period": "afternoon"}),
                (0, 0, {"name": "Vie mañana", "dayofweek": "4", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Vie tarde", "dayofweek": "4", "hour_from": 16.0, "hour_to": 19.5, "day_period": "afternoon"}),
                (0, 0, {"name": "Sábado", "dayofweek": "5", "hour_from": 8.5, "hour_to": 14.5, "day_period": "morning"}),
                (0, 0, {"name": "Domingo", "dayofweek": "6", "hour_from": 8.5, "hour_to": 14.0, "day_period": "morning"}),
            ],
        })

    def test_01_full_year_14_vs_15_days_and_sunday_rule(self):
        emp = self.env["hr.employee"].create({
            "name": "QA Aguinaldo Fijo",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "horario_contratado_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2023, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        # 4 días * 9.5 + sáb 6.0 + dom 6.0 (regla domingo) = 50.0 h/sem
        self.assertAlmostEqual(emp._get_contract_weekly_hours(), 50.0, places=2)

        ag = self.env["hr.aguinaldo"].create({
            "anio": 2026,
            "dias_aguinaldo": 15.0,
            "modo_calculo_default": "contrato",
        })
        line = self.env["hr.aguinaldo.linea"].create({
            "aguinaldo_id": ag.id,
            "employee_id": emp.id,
            "pago_por_horas": 100.0,
            "modo_calculo": "contrato",
        })
        line._refresh_metrics()
        self.assertEqual(line.dias_trabajados_efectivos, 365)
        self.assertAlmostEqual(line.salario_semanal, 5000.0, places=2)
        # 15 días LFT: (50/7)*100*15 = 10714.29
        self.assertAlmostEqual(line.monto_aguinaldo, 10714.29, places=2)

        # 14 días (2 semanas exactas): (50/7)*100*14 = 10000.00
        ag.dias_aguinaldo = 14.0
        self.assertAlmostEqual(line.monto_aguinaldo, 10000.00, places=2)

    def test_02_proportional_contract_and_art89_manual(self):
        # Brandon: 6 + 9.5 + 9.5 + 9.5 + 6 + 6 = 46.5 h/sem, ingreso 2026-07-01 -> 184 días en 2026
        brandon = self.env["hr.employee"].create({
            "name": "QA Brandon Aguinaldo",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "horario_contratado_id": self.cal_brandon.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2026, 7, 1),
            "vacaciones_tipo": "art_76",
        })
        # Julio: art_77 con 2 checadas reales en 2026 (9.5 h y 6.0 h -> promedio 7.75 h/día)
        julio = self.env["hr.employee"].create({
            "name": "QA Julio Aguinaldo",
            "tz": self.tz,
            "resource_calendar_id": self.cal_wknd.id,
            "horario_contratado_id": self.cal_wknd.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2022, 2, 7),
            "vacaciones_tipo": "art_77",
        })
        tz = pytz.timezone(self.tz)
        for d, h1, m1, h2, m2 in (
            (date(2026, 12, 12), 8, 30, 14, 30),  # 6.0 h
            (date(2026, 12, 14), 8, 0, 14, 0),    # 6.0 h + 3.5 h = 9.5 h
            (date(2026, 12, 14), 16, 0, 19, 30),
        ):
            self.env["hr.attendance"].create({
                "employee_id": julio.id,
                "check_in": tz.localize(datetime(d.year, d.month, d.day, h1, m1)).astimezone(pytz.utc).replace(tzinfo=None),
                "check_out": tz.localize(datetime(d.year, d.month, d.day, h2, m2)).astimezone(pytz.utc).replace(tzinfo=None),
            })

        ag = self.env["hr.aguinaldo"].create({
            "anio": 2026,
            "fecha_pago": date(2026, 12, 19),
            "dias_aguinaldo": 15.0,
        })
        lb = self.env["hr.aguinaldo.linea"].create({
            "aguinaldo_id": ag.id,
            "employee_id": brandon.id,
            "pago_por_horas": 100.0,
            "modo_calculo": "contrato",
        })
        lj = self.env["hr.aguinaldo.linea"].create({
            "aguinaldo_id": ag.id,
            "employee_id": julio.id,
            "pago_por_horas": 100.0,
            "modo_calculo": "promedio_art89",
        })
        lb._refresh_metrics()
        lj._refresh_metrics()

        self.assertAlmostEqual(lb.horas_semanales_contrato, 46.5, places=2)
        self.assertEqual(lb.dias_trabajados_auto, 184)
        expected_b = round((46.5 / 7.0) * 100.0 * (15.0 * 184 / 365.0), 2)
        self.assertAlmostEqual(lb.monto_aguinaldo, expected_b, places=2)

        self.assertEqual(lj.dias_trabajados_auto, 2)
        self.assertEqual(lj.dias_art89_usados, 2)
        self.assertAlmostEqual(lj.horas_diarias_promedio_art89, 7.75, places=2)
        # Override manual de días asistidos (ej. arranque sin checador = 120 días)
        lj.dias_trabajados_manual = 120
        expected_j = round(7.75 * 100.0 * (15.0 * 120 / 365.0), 2)
        self.assertAlmostEqual(lj.monto_aguinaldo, expected_j, places=2)

        # Ajuste extra, confirmar pagado, protecciones y render PDF 58 mm sin firma
        lb.ajuste_extra = 200.0
        self.assertAlmostEqual(ag.total_neto, round(expected_b + 200.0 + expected_j, 2), places=2)

        ag.action_confirm_paid()
        self.assertEqual(ag.estado, "pagado")
        with self.assertRaises(UserError):
            ag.action_cancel()
        with self.assertRaises(UserError):
            ag.unlink()

        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_aguinaldo_ticket_58mm",
            [lb.id, lj.id],
        )
        html_text = html.decode("utf-8")
        self.assertIn("RECIBO DE AGUINALDO", html_text)
        self.assertIn("QA Brandon Aguinaldo", html_text)
        self.assertIn("QA Julio Aguinaldo", html_text)
        self.assertNotIn("Recibí de conformidad", html_text)

    def test_03_load_employees_refresh_rate_and_constraints(self):
        emp = self.env["hr.employee"].create({
            "name": "QA Aguinaldo Constraints",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "horario_contratado_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        ag = self.env["hr.aguinaldo"].create({
            "anio": 2026,
            "dias_aguinaldo": 15.0,
            "modo_calculo_default": "contrato",
        })
        ag.action_load_employees()
        line = ag.line_ids.filtered(lambda l: l.employee_id == emp)
        self.assertEqual(len(line), 1)
        self.assertAlmostEqual(line.pago_por_horas, 100.0, places=2)

        # Actualizar tarifa del empleado y volver a cargar en borrador debe refrescar pago_por_horas
        emp.pago_por_horas = 120.0
        ag.action_load_employees()
        self.assertAlmostEqual(line.pago_por_horas, 120.0, places=2)

        # Días manuales negativos deben ser rechazados
        with self.assertRaises(ValidationError):
            line.write({"dias_trabajados_manual": -5})

        # Empleado duplicado en el mismo cálculo debe ser rechazado por UNIQUE(aguinaldo_id, employee_id)
        with self.assertRaises(IntegrityError):
            with self.env.cr.savepoint():
                self.env["hr.aguinaldo.linea"].create({
                    "aguinaldo_id": ag.id,
                    "employee_id": emp.id,
                    "pago_por_horas": 120.0,
                    "modo_calculo": "contrato",
                })
