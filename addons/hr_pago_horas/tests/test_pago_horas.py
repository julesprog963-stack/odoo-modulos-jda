from datetime import date, datetime
from unittest.mock import patch

import pytz

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


def _mx_to_utc(year, month, day, hour, minute, second=0):
    tz = pytz.timezone("America/Mexico_City")
    return tz.localize(datetime(year, month, day, hour, minute, second)).astimezone(pytz.utc).replace(tzinfo=None)


@tagged("post_install", "-at_install")
class TestPagoHoras(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tz = "America/Mexico_City"
        cls.cal_base = cls.env.ref("hr_pago_horas.calendar_refaccionaria_base")
        cls.cal_wknd = cls.env.ref("hr_pago_horas.calendar_refaccionaria_fin_semana")
        cls.rule = cls.env.ref("hr_pago_horas.retardo_regla_default")

        cls.partner_emp = cls.env["res.partner"].create({"name": "QA Empleado Nomina Partner"})
        cls.emp = cls.env["hr.employee"].create({
            "name": "QA Empleado Nomina",
            "tz": cls.tz,
            "resource_calendar_id": cls.cal_base.id,
            "pago_por_horas": 100.0,
            "cuenta_partner_id": cls.partner_emp.id,
        })

    def _att(self, emp, y, m, d, h1, mi1, h2, mi2, s1=0, s2=0):
        return self.env["hr.attendance"].create({
            "employee_id": emp.id,
            "check_in": _mx_to_utc(y, m, d, h1, mi1, s1),
            "check_out": _mx_to_utc(y, m, d, h2, mi2, s2),
        })

    def test_01_tardiness_brackets_exact_rules(self):
        # 0–3 tolerancia, 4 = $50, 5–9 = $60, 10–14 = $70, ..., 30–34 = $110, >=35 = 1h
        expected = [
            (0, "tolerance", 0.0, 0.0),
            (3, "tolerance", 0.0, 0.0),
            (4, "fixed_amount", 50.0, 0.0),
            (5, "fixed_amount", 60.0, 0.0),
            (6, "fixed_amount", 60.0, 0.0),
            (9, "fixed_amount", 60.0, 0.0),
            (10, "fixed_amount", 70.0, 0.0),
            (15, "fixed_amount", 80.0, 0.0),
            (20, "fixed_amount", 90.0, 0.0),
            (25, "fixed_amount", 100.0, 0.0),
            (30, "fixed_amount", 110.0, 0.0),
            (34, "fixed_amount", 110.0, 0.0),
            (35, "deduct_hour", 0.0, 1.0),
            (48, "deduct_hour", 0.0, 1.0),
        ]
        for mins, ptype, amt, hrs in expected:
            res = self.rule.evaluate_late_minutes(mins)
            self.assertEqual(res["penalty_type"], ptype, f"mins={mins}")
            self.assertEqual(res["amount"], amt, f"mins={mins}")
            self.assertEqual(res["hours_to_deduct"], hrs, f"mins={mins}")

    def test_02_seconds_tolerance_and_early_exit_and_cap_extra(self):
        # Lunes 2026-12-14:
        #   Mañana: entra 8:03:59 (tolerancia $0), sale 2:05:00 (extra capado -> 6.00 h)
        #   Tarde:  entra 4:06:10 (6 min -> $60), sale 7:28:00 (2 min antes <= 5 min tol -> 3.50 h)
        self._att(self.emp, 2026, 12, 14, 8, 3, 14, 5, s1=59)
        self._att(self.emp, 2026, 12, 14, 16, 6, 19, 28, s1=10)

        # Martes 2026-12-15:
        #   Mañana: entra 8:04:00 (4 min -> $50), sale 2:00:00 (6.00 h)
        #   Tarde:  entra 4:00:00 ($0), sale 7:00:00 (30 min antes > 5 min tol -> 3.00 h)
        self._att(self.emp, 2026, 12, 15, 8, 4, 14, 0, s1=0)
        self._att(self.emp, 2026, 12, 15, 16, 0, 19, 0)

        # Miércoles 2026-12-16:
        #   Mañana: entra 8:35:00 (35 min -> descuenta 1.0 h normal = $100, NO $110), sale 2:00:00
        #   Tarde:  entra 4:00:00, sale 7:33:00 (3 min extra NO se suman)
        self._att(self.emp, 2026, 12, 16, 8, 35, 14, 0)
        self._att(self.emp, 2026, 12, 16, 16, 0, 19, 33)

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2026, 12, 14),
            "date_to": date(2026, 12, 16),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        lines = pago.line_ids.sorted(key=lambda l: (l.work_date, l.slot_index))
        self.assertEqual(len(lines), 6)

        # Lunes mañana: tolerancia 8:03:59 + extra capado
        self.assertEqual(lines[0].minutos_retardo, 3)
        self.assertEqual(lines[0].descuento_final, 0.0)
        self.assertAlmostEqual(lines[0].horas_pagables, 6.0, places=2)

        # Lunes tarde: 6 min -> $60 + salida 7:28 no descuenta
        self.assertEqual(lines[1].minutos_retardo, 6)
        self.assertEqual(lines[1].descuento_final, 60.0)
        self.assertAlmostEqual(lines[1].horas_pagables, 3.5, places=2)

        # Martes mañana: 8:04:00 -> $50
        self.assertEqual(lines[2].minutos_retardo, 4)
        self.assertEqual(lines[2].descuento_final, 50.0)
        self.assertAlmostEqual(lines[2].horas_pagables, 6.0, places=2)

        # Martes tarde: sale 7:00 -> -0.50 h (3.00 h)
        self.assertEqual(lines[3].minutos_salida_temprana, 30)
        self.assertAlmostEqual(lines[3].horas_descontadas_salida, 0.5, places=2)
        self.assertAlmostEqual(lines[3].horas_pagables, 3.0, places=2)

        # Miércoles mañana: 8:35 -> 1.0 h ($100) sin multa fija
        self.assertEqual(lines[4].penalty_type, "deduct_hour")
        self.assertEqual(lines[4].descuento_final, 100.0)
        self.assertAlmostEqual(lines[4].horas_pagables, 6.0, places=2)

        # Miércoles tarde: 7:33 capado a 7:30 -> 3.50 h
        self.assertAlmostEqual(lines[5].horas_pagables, 3.5, places=2)

        # Total: (9.5 + 9.0 + 9.5) * 100 = 2800 - (60 + 50 + 100) = 2590
        self.assertAlmostEqual(pago.horas_trabajadas, 28.0, places=2)
        self.assertAlmostEqual(pago.subtotal_horas, 2800.0, places=2)
        self.assertAlmostEqual(pago.total_retardos, 210.0, places=2)
        self.assertAlmostEqual(pago.total_neto, 2590.0, places=2)

        # Justificación: perdonar Lunes tarde ($0) y monto específico en Martes mañana ($25)
        lines[1].write({"ajuste_retardo": "perdonado", "motivo_ajuste": "Permiso médico"})
        lines[2].write({"ajuste_retardo": "monto_fijo", "monto_descuento_personalizado": 25.0, "motivo_ajuste": "Acuerdo jefe"})
        self.assertAlmostEqual(pago.total_retardos, 125.0, places=2)
        self.assertAlmostEqual(pago.total_neto, 2675.0, places=2)

        # Recalcular preserva justificaciones manuales
        pago.action_calculate()
        lines_after = pago.line_ids.sorted(key=lambda l: (l.work_date, l.slot_index))
        self.assertEqual(lines_after[1].ajuste_retardo, "perdonado")
        self.assertEqual(lines_after[2].ajuste_retardo, "monto_fijo")
        self.assertEqual(lines_after[2].monto_descuento_personalizado, 25.0)

    def test_03_weekend_rule_and_temporary_schedule_override(self):
        # Sábado 2026-12-12 (8:30–14:30) y Domingo 2026-12-13 (8:30–14:00)
        # Julio con horario base pero horario temporal "Fin de Semana / Clases" esa semana
        self.env["hr.empleado.horario.vigencia"].create({
            "employee_id": self.emp.id,
            "calendar_id": self.cal_wknd.id,
            "date_from": date(2026, 12, 7),
            "date_to": date(2026, 12, 13),
            "motivo": "Clases",
        })
        self._att(self.emp, 2026, 12, 12, 8, 35, 14, 30)  # 5 min tarde sábado -> $60
        self._att(self.emp, 2026, 12, 13, 8, 30, 14, 0)   # a tiempo domingo -> $0

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2026, 12, 7),
            "date_to": date(2026, 12, 13),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        # No debe generar faltas entre semana (L-V) porque estuvo en horario de clases
        self.assertEqual(len(pago.line_ids), 2)
        self.assertEqual(pago.falta_count, 0)
        self.assertEqual(pago.total_retardos, 60.0)
        self.assertAlmostEqual(pago.horas_trabajadas, 12.0, places=2)
        self.assertAlmostEqual(pago.total_neto, 1140.0, places=2)

    def test_04_loan_abono_integration_and_ticket_render(self):
        loan = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": self.partner_emp.id,
            "concept": "Préstamo herramienta",
            "charge_amount": 800.0,
            "agreed_installment_amount": 200.0,
        })
        self._att(self.emp, 2026, 12, 19, 8, 30, 14, 30)
        pago = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2026, 12, 19),
            "date_to": date(2026, 12, 19),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        pago.action_load_open_accounts()
        self.assertEqual(len(pago.abono_ids), 1)
        self.assertEqual(pago.abono_ids.amount, 200.0)
        # Neto: 600 - 200 = 400
        self.assertAlmostEqual(pago.total_neto, 400.0, places=2)

        pago.action_confirm_paid()
        self.assertEqual(pago.estado, "pagado")
        self.assertEqual(loan.paid_amount, 200.0)
        self.assertEqual(loan.remaining_amount, 600.0)
        self.assertTrue(pago.abono_ids.payment_id)

        # No permite cancelar o eliminar un recibo ya pagado
        with self.assertRaises(UserError):
            pago.action_cancel()
        with self.assertRaises(UserError):
            pago.unlink()

        # Render QWeb HTML del ticket 58mm sin errores
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_nomina_ticket_58mm",
            [pago.id],
        )
        html_text = html.decode("utf-8")
        self.assertIn("RECIBO DE NÓMINA", html_text)
        self.assertIn("QA Empleado Nomina", html_text)
        self.assertIn("Préstamo herramienta", html_text)

    def test_05_open_shift_projected_before_checkout_and_diff_alert(self):
        # Escenario 1: Domingo 2026-12-20 a las 12:00 pm (antes de salida 2:00 pm)
        # Entrada 8:36 am (6 min tarde -> $60), sin salida todavía
        att_sun = self.env["hr.attendance"].create({
            "employee_id": self.emp.id,
            "check_in": _mx_to_utc(2026, 12, 20, 8, 36, 0),
        })
        sun_noon_utc = _mx_to_utc(2026, 12, 20, 12, 0, 0)
        with patch("odoo.fields.Datetime.now", return_value=sun_noon_utc):
            pago = self.env["hr.pago.empleado"].create({
                "employee_id": self.emp.id,
                "date_from": date(2026, 12, 20),
                "date_to": date(2026, 12, 20),
                "pago_por_horas": 100.0,
            })
            pago.action_calculate()

        self.assertEqual(len(pago.line_ids), 1)
        line = pago.line_ids[0]
        self.assertEqual(line.status, "projected")
        self.assertTrue(line.is_projected)
        self.assertEqual(line.check_out_label, "2:00 pm (proy.)")
        self.assertAlmostEqual(line.horas_pagables, 6.0, places=2)
        self.assertEqual(line.minutos_retardo, 6)
        self.assertEqual(line.descuento_final, 60.0)
        self.assertEqual(pago.missing_out_count, 0)
        self.assertEqual(pago.projected_count, 1)
        self.assertAlmostEqual(pago.total_neto, 540.0, places=2)

        # Se puede confirmar el pago sin bloquearse por falta de salida
        pago.action_confirm_paid()
        self.assertEqual(pago.estado, "pagado")
        self.assertEqual(pago.projected_diff_count, 0)

        # Si el empleado sí sale dentro de tolerancia (1:58 pm) -> sin alerta
        att_sun.write({"check_out": _mx_to_utc(2026, 12, 20, 13, 58, 0)})
        self.assertFalse(line.projected_diff_alert)
        self.assertEqual(pago.projected_diff_count, 0)

        # Si el empleado salió temprano (1:00 pm) -> alerta automática post-pago
        att_sun.write({"check_out": _mx_to_utc(2026, 12, 20, 13, 0, 0)})
        self.assertIn("60 min antes", line.projected_diff_alert)
        self.assertEqual(pago.projected_diff_count, 1)

        # Escenario 2: Viernes 2026-12-18 a la 1:00 pm (antes de que empiece turno de tarde)
        # No debe marcar el turno de las 4:00 pm como falta
        emp_fri = self.env["hr.employee"].create({
            "name": "QA Brenda Viernes",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
        })
        self.env["hr.attendance"].create({
            "employee_id": emp_fri.id,
            "check_in": _mx_to_utc(2026, 12, 18, 8, 0, 0),
        })
        fri_1pm_utc = _mx_to_utc(2026, 12, 18, 13, 0, 0)
        with patch("odoo.fields.Datetime.now", return_value=fri_1pm_utc):
            pago_fri = self.env["hr.pago.empleado"].create({
                "employee_id": emp_fri.id,
                "date_from": date(2026, 12, 18),
                "date_to": date(2026, 12, 18),
                "pago_por_horas": 100.0,
            })
            pago_fri.action_calculate()
        fri_lines = pago_fri.line_ids.sorted("slot_index")
        self.assertEqual(fri_lines[0].status, "projected")
        self.assertEqual(fri_lines[1].status, "future")
        self.assertEqual(pago_fri.falta_count, 0)

    def test_06_continuous_shift_split_day(self):
        # Julio miércoles 2026-12-16: entra 8:10 am, se queda de 2 a 4 pm, sale 5:39 pm (9 h 29 min)
        self._att(self.emp, 2026, 12, 16, 8, 10, 17, 39)
        pago = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2026, 12, 16),
            "date_to": date(2026, 12, 16),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        self.assertEqual(len(pago.line_ids), 1)
        line = pago.line_ids[0]
        self.assertTrue(line.is_continuous)
        self.assertEqual(line.status, "continuous")
        self.assertEqual(pago.continuous_count, 1)
        self.assertEqual(pago.falta_count, 0)
        self.assertAlmostEqual(line.horas_pagables, 9.5, places=2)
        self.assertEqual(line.minutos_retardo, 10)
        self.assertEqual(line.descuento_final, 70.0)
        self.assertAlmostEqual(pago.total_neto, 880.0, places=2)

        # Justificar el retardo y recalcular debe preservar la justificación en jornada corrida
        line.write({"ajuste_retardo": "perdonado", "motivo_ajuste": "Excepción sistemas"})
        pago.action_calculate()
        self.assertEqual(pago.line_ids[0].ajuste_retardo, "perdonado")
        self.assertAlmostEqual(pago.total_neto, 950.0, places=2)

        # Si en jornada corrida sale a las 5:00 pm (30 min antes de meta 5:30 pm), descuenta 0.50 h
        emp_early = self.env["hr.employee"].create({
            "name": "QA Corrido Temprano",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
        })
        self._att(emp_early, 2026, 12, 16, 8, 0, 17, 0)
        pago_early = self.env["hr.pago.empleado"].create({
            "employee_id": emp_early.id,
            "date_from": date(2026, 12, 16),
            "date_to": date(2026, 12, 16),
            "pago_por_horas": 100.0,
        })
        pago_early.action_calculate()
        self.assertAlmostEqual(pago_early.line_ids[0].horas_pagables, 9.0, places=2)
        self.assertEqual(pago_early.line_ids[0].minutos_salida_temprana, 30)

    def test_07_weekly_payroll_hub_and_combined_ticket(self):
        # Dos empleados en la misma semana (2026-12-14..2026-12-20):
        # - self.emp ya existe con préstamo activo de $500 y abono acordado $150; además creamos recibo borrador suelto
        # - emp2 nuevo con pago_por_horas = 80 y una checada el sábado 2026-12-19
        partner2 = self.env["res.partner"].create({"name": "QA Empleado Semana 2 Partner"})
        emp2 = self.env["hr.employee"].create({
            "name": "QA Empleado Semana 2",
            "tz": self.tz,
            "resource_calendar_id": self.cal_wknd.id,
            "pago_por_horas": 80.0,
            "cuenta_partner_id": partner2.id,
        })
        loan1 = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": self.partner_emp.id,
            "concept": "Préstamo semanal QA",
            "charge_amount": 500.0,
            "agreed_installment_amount": 150.0,
        })
        self._att(self.emp, 2026, 12, 14, 8, 0, 14, 0)
        self._att(self.emp, 2026, 12, 14, 16, 0, 19, 30)
        self._att(self.emp, 2026, 12, 15, 8, 0, 14, 0)
        self._att(self.emp, 2026, 12, 15, 16, 0, 19, 30)
        self._att(self.emp, 2026, 12, 16, 8, 0, 14, 0)
        self._att(self.emp, 2026, 12, 16, 16, 0, 19, 30)
        self._att(self.emp, 2026, 12, 18, 8, 0, 14, 0)
        self._att(self.emp, 2026, 12, 18, 16, 0, 19, 30)
        self._att(self.emp, 2026, 12, 19, 8, 30, 14, 30)
        self._att(self.emp, 2026, 12, 20, 8, 30, 14, 0)

        self._att(emp2, 2026, 12, 19, 8, 30, 14, 30)
        self._att(emp2, 2026, 12, 20, 8, 30, 14, 0)

        existing_draft = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2026, 12, 14),
            "date_to": date(2026, 12, 20),
            "pago_por_horas": 100.0,
        })

        week = self.env["hr.nomina.semana"]._get_or_create_week(
            date(2026, 12, 14),
            date(2026, 12, 20),
        )
        week.action_recalculate_week()

        self.assertEqual(existing_draft.semana_id, week)
        week_pagos = week.pago_ids.filtered(lambda p: p.employee_id in (self.emp, emp2))
        self.assertEqual(len(week_pagos), 2)
        self.assertEqual(existing_draft.line_ids[0].day_short_label, "Lun 14 dic")
        self.assertEqual(
            [l.work_date for l in existing_draft.line_ids],
            sorted(l.work_date for l in existing_draft.line_ids),
        )
        self.assertIn(loan1, week.abono_ids.mapped("account_id"))
        abono_line = week.abono_ids.filtered(lambda a: a.account_id == loan1)
        self.assertEqual(abono_line.amount, 150.0)
        self.assertEqual(abono_line.employee_id, self.emp)

        # Editar abono desde la semana y confirmar toda la semana en un solo paso
        abono_line.amount = 100.0
        self.assertAlmostEqual(existing_draft.total_abonos_cuenta, 100.0, places=2)

        report_action = week.action_print_all_tickets_58mm()
        self.assertEqual(report_action["type"], "ir.actions.report")
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_nomina_ticket_58mm",
            week_pagos.ids,
        )
        html_text = html.decode("utf-8")
        self.assertIn("QA Empleado Nomina", html_text)
        self.assertIn("QA Empleado Semana 2", html_text)

        # Limpiar otros empleados reales sin checadas si tuvieran pago_por_horas > 0
        other_drafts = week.pago_ids - week_pagos
        other_drafts.unlink()

        week.action_confirm_week_paid()
        self.assertEqual(week.estado, "pagado")
        self.assertEqual(existing_draft.estado, "pagado")
        self.assertEqual(loan1.paid_amount, 100.0)
        self.assertEqual(loan1.remaining_amount, 400.0)

    def test_08_sunday_fixed_six_hours_all_cases(self):
        # Domingo 2026-12-20: horario real 8:30 am – 2:00 pm (5.50 h), pero regla redondea a 6.00 h
        sun = date(2026, 12, 20)

        # 1) Asistencia normal (8:30–14:00) -> 6.00 h, sin retardo ni salida temprana
        att_ok = self._att(self.emp, 2026, 12, 20, 8, 30, 14, 0)
        pago = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": sun,
            "date_to": sun,
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        self.assertAlmostEqual(pago.line_ids.horas_pagables, 6.0, places=2)
        self.assertEqual(pago.line_ids.minutos_retardo, 0)
        self.assertEqual(pago.line_ids.minutos_salida_temprana, 0)

        # 2) Salida temprana 30 min (13:30) -> descuenta sobre base 6.00 h = 5.50 h
        att_ok.write({"check_out": _mx_to_utc(2026, 12, 20, 13, 30, 0)})
        pago.action_calculate()
        self.assertEqual(pago.line_ids.minutos_salida_temprana, 30)
        self.assertAlmostEqual(pago.line_ids.horas_pagables, 5.5, places=2)

        # 3) Domingo vacaciones -> 6.00 h
        att_ok.unlink()
        vac_type = self.env.ref("hr_pago_horas.holiday_type_vacaciones_lft")
        self.env["hr.leave.allocation"].create({
            "name": "QA Domingo Vacaciones",
            "holiday_status_id": vac_type.id,
            "employee_id": self.emp.id,
            "number_of_days": 5.0,
            "date_from": date(2026, 1, 1),
            "date_to": date(2027, 12, 31),
        }).action_validate()
        lv = self.env["hr.leave"].create({
            "name": "Vacación domingo",
            "holiday_status_id": vac_type.id,
            "employee_id": self.emp.id,
            "request_date_from": sun,
            "request_date_to": sun,
        })
        lv.action_validate()
        pago.action_calculate()
        self.assertEqual(pago.line_ids.status, "vacation")
        self.assertAlmostEqual(pago.line_ids.horas_pagables, 6.0, places=2)

        # 4) Domingo festivo -> 6.00 h
        lv.action_refuse()
        tz = pytz.timezone(self.tz)
        rl = self.env["resource.calendar.leaves"].create({
            "name": "Festivo domingo QA",
            "company_id": self.emp.company_id.id,
            "resource_id": False,
            "date_from": tz.localize(datetime(2026, 12, 20, 0, 0, 0)).astimezone(pytz.utc).replace(tzinfo=None),
            "date_to": tz.localize(datetime(2026, 12, 20, 23, 59, 59)).astimezone(pytz.utc).replace(tzinfo=None),
        })
        pago.action_calculate()
        self.assertEqual(pago.line_ids.status, "holiday")
        self.assertAlmostEqual(pago.line_ids.horas_pagables, 6.0, places=2)

        # 5) Empleado sin horario de domingo -> 0 líneas, 0.00 h
        cal_lv = self.env["resource.calendar"].create({
            "name": "Solo Lunes a Viernes QA",
            "tz": self.tz,
            "attendance_ids": [
                (0, 0, {"name": "Lun", "dayofweek": "0", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
            ],
        })
        emp_no_sun = self.env["hr.employee"].create({
            "name": "QA Sin Domingo",
            "tz": self.tz,
            "resource_calendar_id": cal_lv.id,
            "pago_por_horas": 100.0,
        })
        pago_no_sun = self.env["hr.pago.empleado"].create({
            "employee_id": emp_no_sun.id,
            "date_from": sun,
            "date_to": sun,
            "pago_por_horas": 100.0,
        })
        pago_no_sun.action_calculate()
        self.assertEqual(len(pago_no_sun.line_ids), 0)
        self.assertAlmostEqual(pago_no_sun.horas_trabajadas, 0.0, places=2)

        # 6) Sin la línea de domingo en la regla -> vuelve a 5.50 h
        sun_override = self.rule.day_hours_ids.filtered(lambda r: r.dayofweek == "6")
        self.assertTrue(sun_override)
        sun_override.unlink()
        pago.action_calculate()
        self.assertAlmostEqual(pago.line_ids.horas_pagables, 5.5, places=2)
        rl.unlink()

    def test_09_percentage_of_full_day_penalty(self):
        # Regla de prueba: 0–3 tolerancia, 4+ min = 10% del pago del día completo
        pct_rule = self.env["hr.retardo.regla"].create({
            "name": "Regla % del día QA",
            "is_default": False,
            "apply_all_shifts": True,
            "apply_weekends": True,
            "line_ids": [
                (0, 0, {"sequence": 10, "min_from": 0, "min_to": 3, "penalty_type": "tolerance"}),
                (0, 0, {"sequence": 20, "min_from": 4, "min_to": 0, "penalty_type": "pct_day_pay", "percent_of_day": 10.0}),
            ],
            "day_hours_ids": [
                (0, 0, {"dayofweek": "6", "horas_pagables_fijas": 6.0}),
            ],
        })
        emp_pct = self.env["hr.employee"].create({
            "name": "QA Empleado Pct",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "late_rule_id": pct_rule.id,
        })
        # Lunes 2026-12-14 (jornada completa = 9.5 h = $950): retardo mañana 10% -> $95.00
        self._att(emp_pct, 2026, 12, 14, 8, 10, 14, 0)
        self._att(emp_pct, 2026, 12, 14, 16, 0, 19, 30)
        # Miércoles 2026-12-16 (corrido = 9.5 h = $950): retardo 10% -> $95.00
        self._att(emp_pct, 2026, 12, 16, 8, 10, 17, 39)
        # Domingo 2026-12-20 (regla domingo = 6.0 h = $600): retardo 10% -> $60.00
        self._att(emp_pct, 2026, 12, 20, 8, 40, 14, 0)

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp_pct.id,
            "date_from": date(2026, 12, 14),
            "date_to": date(2026, 12, 20),
            "pago_por_horas": 100.0,
            "late_rule_id": pct_rule.id,
        })
        pago.action_calculate()
        mon_line = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 14) and l.slot_index == 0)
        wed_line = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 16))
        sun_line = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 20))
        self.assertEqual(mon_line.penalty_type, "pct_day_pay")
        self.assertAlmostEqual(mon_line.descuento_final, 95.0, places=2)
        self.assertAlmostEqual(wed_line.descuento_final, 95.0, places=2)
        self.assertAlmostEqual(sun_line.descuento_final, 60.0, places=2)
        self.assertAlmostEqual(pago.total_retardos, 250.0, places=2)

        # Justificar (perdonado) deja el descuento en $0
        sun_line.ajuste_retardo = "perdonado"
        self.assertAlmostEqual(sun_line.descuento_final, 0.0, places=2)
        self.assertAlmostEqual(pago.total_retardos, 190.0, places=2)

    def test_10_scheduled_bonuses_first_sunday_and_frequencies(self):
        Bono = self.env["hr.empleado.bono.programado"]
        emp = self.env["hr.employee"].create({
            "name": "QA Bono Programado",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
        })
        bono = Bono.create({
            "employee_id": emp.id,
            "tipo": "percepcion",
            "concepto": "Bono mensual sistemas",
            "monto": 2000.0,
            "frecuencia": "first_sunday_month",
        })

        # Semana que incluye el primer domingo de enero 2027 (dom 3 ene)
        p_jan1 = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2026, 12, 28),
            "date_to": date(2027, 1, 3),
            "pago_por_horas": 100.0,
        })
        p_jan1.action_calculate()
        self.assertEqual(len(p_jan1.ajuste_ids.filtered(lambda a: a.bono_programado_id == bono)), 1)
        self.assertAlmostEqual(p_jan1.total_percepciones, 2000.0, places=2)

        # Recalcular no duplica el bono
        p_jan1.action_calculate()
        self.assertEqual(len(p_jan1.ajuste_ids.filtered(lambda a: a.bono_programado_id == bono)), 1)
        self.assertAlmostEqual(p_jan1.total_percepciones, 2000.0, places=2)

        # Ticket 58mm incluye el concepto
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_nomina_ticket_58mm",
            [p_jan1.id],
        )
        self.assertIn("Bono mensual sistemas", html.decode("utf-8"))

        # Segunda semana de enero 2027 (dom 10 ene) -> NO aplica
        p_jan2 = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2027, 1, 4),
            "date_to": date(2027, 1, 10),
            "pago_por_horas": 100.0,
        })
        p_jan2.action_calculate()
        self.assertAlmostEqual(p_jan2.total_percepciones, 0.0, places=2)

        # Primera semana de febrero 2027 (dom 7 feb) -> SÍ aplica
        p_feb1 = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2027, 2, 1),
            "date_to": date(2027, 2, 7),
            "pago_por_horas": 100.0,
        })
        p_feb1.action_calculate()
        self.assertAlmostEqual(p_feb1.total_percepciones, 2000.0, places=2)

        # Otras frecuencias y vigencia
        b_weekly = Bono.create({
            "employee_id": emp.id,
            "concepto": "Apoyo semanal",
            "monto": 100.0,
            "frecuencia": "weekly",
            "date_from": date(2027, 2, 1),
            "date_to": date(2027, 2, 14),
        })
        self.assertTrue(b_weekly.matches_period(date(2027, 2, 1), date(2027, 2, 7)))
        self.assertFalse(b_weekly.matches_period(date(2027, 2, 15), date(2027, 2, 21)))

        b_last = Bono.create({
            "employee_id": emp.id,
            "concepto": "Último dom",
            "monto": 300.0,
            "frecuencia": "last_sunday_month",
        })
        self.assertTrue(b_last.matches_period(date(2027, 1, 25), date(2027, 1, 31)))
        self.assertFalse(b_last.matches_period(date(2027, 1, 18), date(2027, 1, 24)))

        b_dom = Bono.create({
            "employee_id": emp.id,
            "concepto": "Fin de mes",
            "monto": 250.0,
            "frecuencia": "day_of_month",
            "dia_mes": 31,
        })
        # Febrero 2027 tiene 28 días -> aplica en la semana que incluye 28 feb
        self.assertTrue(b_dom.matches_period(date(2027, 2, 22), date(2027, 2, 28)))
        self.assertFalse(b_dom.matches_period(date(2027, 2, 15), date(2027, 2, 21)))

        b_once = Bono.create({
            "employee_id": emp.id,
            "concepto": "Bono único",
            "monto": 500.0,
            "frecuencia": "once",
            "fecha_unica": date(2027, 3, 10),
        })
        self.assertTrue(b_once.matches_period(date(2027, 3, 8), date(2027, 3, 14)))
        self.assertFalse(b_once.matches_period(date(2027, 3, 15), date(2027, 3, 21)))

    def test_11_codex1_cross_partner_debt_blocked(self):
        partner_other = self.env["res.partner"].create({"name": "QA Otro Empleado Partner"})
        emp_other = self.env["hr.employee"].create({
            "name": "QA Otro Empleado",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "cuenta_partner_id": partner_other.id,
        })
        loan_emp = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": self.partner_emp.id,
            "concept": "Préstamo Emp 1",
            "charge_amount": 500.0,
            "agreed_installment_amount": 100.0,
        })
        loan_other = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": partner_other.id,
            "concept": "Préstamo Emp 2",
            "charge_amount": 400.0,
            "agreed_installment_amount": 100.0,
        })
        pago = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 4, 5),
            "date_to": date(2027, 4, 5),
            "pago_por_horas": 100.0,
        })
        pago.action_load_open_accounts()
        self.assertEqual(pago.abono_ids.account_id, loan_emp)

        # Direct ORM cross-partner assignment must raise ValidationError
        with self.assertRaises(ValidationError):
            self.env["hr.pago.empleado.abono"].create({
                "pago_id": pago.id,
                "account_id": loan_other.id,
                "amount": 100.0,
            })

        # Switching employee on draft clears incompatible abonos automatically
        pago.write({"employee_id": emp_other.id})
        self.assertFalse(pago.abono_ids)
        pago.action_load_open_accounts()
        self.assertEqual(pago.abono_ids.account_id, loan_other)

    def test_12_codex2_paid_immutability_and_balance_snapshot(self):
        loan = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": self.partner_emp.id,
            "concept": "Préstamo Snapshot QA",
            "charge_amount": 1000.0,
            "agreed_installment_amount": 200.0,
        })
        # Week 1: work Mon 2027-04-12 (6h = $600), pay $200 loan -> snapshot 1000 -> 800
        self._att(self.emp, 2027, 4, 12, 8, 0, 14, 0)
        p1 = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 4, 12),
            "date_to": date(2027, 4, 12),
            "pago_por_horas": 100.0,
        })
        p1.action_calculate()
        p1.action_load_open_accounts()
        ab1 = p1.abono_ids.filtered(lambda a: a.account_id == loan)
        self.assertEqual(ab1.amount, 200.0)
        p1.action_confirm_paid()
        self.assertTrue(ab1.has_balance_snapshot)
        self.assertAlmostEqual(ab1.remaining_before, 1000.0, places=2)
        self.assertAlmostEqual(ab1.remaining_after, 800.0, places=2)

        # Direct ORM edits/unlinks on paid receipt and children must raise UserError
        with self.assertRaises(UserError):
            p1.write({"pago_por_horas": 150.0})
        with self.assertRaises(UserError):
            ab1.write({"amount": 50.0})
        with self.assertRaises(UserError):
            ab1.unlink()
        with self.assertRaises(UserError):
            p1.line_ids[:1].write({"horas_pagables": 10.0})
        with self.assertRaises(UserError):
            p1.line_ids[:1].unlink()
        with self.assertRaises(UserError):
            self.env["hr.pago.empleado.ajuste"].create({
                "pago_id": p1.id,
                "tipo": "percepcion",
                "concepto": "Bono indebido",
                "monto": 50.0,
            })

        # Week 2: pay another $300 -> live balance is $500, but week 1 snapshot stays 1000 -> 800
        self._att(self.emp, 2027, 4, 19, 8, 0, 14, 0)
        p2 = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 4, 19),
            "date_to": date(2027, 4, 19),
            "pago_por_horas": 100.0,
        })
        p2.action_calculate()
        p2.action_load_open_accounts()
        ab2 = p2.abono_ids.filtered(lambda a: a.account_id == loan)
        ab2.amount = 300.0
        p2.action_confirm_paid()
        self.assertAlmostEqual(loan.remaining_amount, 500.0, places=2)
        self.assertAlmostEqual(ab2.remaining_before, 800.0, places=2)
        self.assertAlmostEqual(ab2.remaining_after, 500.0, places=2)
        # Historical snapshot on p1 must NOT drift
        self.assertAlmostEqual(ab1.remaining_before, 1000.0, places=2)
        self.assertAlmostEqual(ab1.remaining_after, 800.0, places=2)

    def test_13_codex5_overlapping_paid_receipt_blocked(self):
        d = date(2027, 4, 26)
        self._att(self.emp, 2027, 4, 26, 8, 0, 14, 0)
        p1 = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": d,
            "date_to": d,
            "pago_por_horas": 100.0,
        })
        p2 = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": d,
            "date_to": d,
            "pago_por_horas": 100.0,
        })
        p1.action_calculate()
        p2.action_calculate()
        p1.action_confirm_paid()
        with self.assertRaises(UserError):
            p2.action_confirm_paid()

    def test_14_multi_year_vacation_ticket_balance(self):
        vac_type = self.env.ref("hr_pago_horas.holiday_type_vacaciones_lft")
        emp_vac = self.env["hr.employee"].create({
            "name": "QA Multi-Year Vac",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
        })
        # Year 2025: 12 days allocated, 12 taken
        self.env["hr.leave.allocation"].create({
            "name": "QA Vac 2025",
            "holiday_status_id": vac_type.id,
            "employee_id": emp_vac.id,
            "number_of_days": 12.0,
            "date_from": date(2025, 1, 1),
            "date_to": date(2025, 12, 31),
        }).action_validate()
        self.env["hr.leave"].create({
            "name": "Vac 2025",
            "holiday_status_id": vac_type.id,
            "employee_id": emp_vac.id,
            "request_date_from": date(2025, 6, 2),
            "request_date_to": date(2025, 6, 13),
        }).action_validate()

        # Year 2026: 14 days allocated, 2 days taken (Mon 14 - Tue 15 Dec 2026)
        self.env["hr.leave.allocation"].create({
            "name": "QA Vac 2026",
            "holiday_status_id": vac_type.id,
            "employee_id": emp_vac.id,
            "number_of_days": 14.0,
            "date_from": date(2026, 1, 1),
            "date_to": date(2026, 12, 31),
        }).action_validate()
        self.env["hr.leave"].create({
            "name": "Vac 2026",
            "holiday_status_id": vac_type.id,
            "employee_id": emp_vac.id,
            "request_date_from": date(2026, 12, 14),
            "request_date_to": date(2026, 12, 15),
        }).action_validate()

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp_vac.id,
            "date_from": date(2026, 12, 14),
            "date_to": date(2026, 12, 15),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        rem_map = pago._get_ticket_vacation_remaining_map()
        self.assertEqual(rem_map.get(date(2026, 12, 14)), "13")
        self.assertEqual(rem_map.get(date(2026, 12, 15)), "12")

    def test_15_cancelled_receipt_immutable_via_orm(self):
        hr_user = self.env["res.users"].create({
            "name": "QA RH Cancel Test",
            "login": "qa_rh_cancel_test",
            "groups_id": [(6, 0, [
                self.env.ref("base.group_user").id,
                self.env.ref("hr.group_hr_user").id,
            ])],
        })
        pago = self.env["hr.pago.empleado"].with_user(hr_user).create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 5, 3),
            "date_to": date(2027, 5, 3),
            "pago_por_horas": 100.0,
        })
        pago.action_cancel()
        self.assertEqual(pago.estado, "cancelado")
        # Repeating action_cancel() must be idempotent
        pago.action_cancel()
        self.assertEqual(pago.estado, "cancelado")
        # Direct ORM edits on immutable fields of cancelled receipts must raise UserError
        for vals in (
            {"pago_por_horas": 200.0},
            {"date_from": date(2027, 5, 4)},
            {"estado": "borrador"},
        ):
            with self.assertRaises(UserError):
                pago.write(vals)
        self.assertAlmostEqual(pago.pago_por_horas, 100.0, places=2)

    def test_16_pg_exclusion_constraint_blocks_overlapping_paid(self):
        import psycopg2

        self.env.cr.execute("""
            SELECT contype
            FROM pg_constraint
            WHERE conname = 'hr_pago_empleado_no_overlap_paid'
              AND conrelid = 'hr_pago_empleado'::regclass
        """)
        row = self.env.cr.fetchone()
        self.assertTrue(row)
        self.assertEqual(row[0], "x")

        # Draft/cancelled overlapping receipts are allowed
        p_main = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 5, 10),
            "date_to": date(2027, 5, 16),
            "pago_por_horas": 100.0,
        })
        p_same = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 5, 10),
            "date_to": date(2027, 5, 16),
            "pago_por_horas": 100.0,
        })
        p_partial = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 5, 14),
            "date_to": date(2027, 5, 20),
            "pago_por_horas": 100.0,
        })
        p_adj = self.env["hr.pago.empleado"].create({
            "employee_id": self.emp.id,
            "date_from": date(2027, 5, 17),
            "date_to": date(2027, 5, 23),
            "pago_por_horas": 100.0,
        })
        p_main.action_confirm_paid()

        # Direct SQL UPDATE bypassing ORM must still be blocked by PostgreSQL GiST exclusion
        with self.assertRaises(psycopg2.errors.ExclusionViolation):
            with self.env.cr.savepoint():
                self.env.cr.execute(
                    "UPDATE hr_pago_empleado SET estado = 'pagado' WHERE id = %s",
                    (p_same.id,),
                )
        with self.assertRaises(psycopg2.errors.ExclusionViolation):
            with self.env.cr.savepoint():
                self.env.cr.execute(
                    "UPDATE hr_pago_empleado SET estado = 'pagado' WHERE id = %s",
                    (p_partial.id,),
                )

        # Adjacent non-overlapping period succeeds
        p_adj.action_confirm_paid()
        self.assertEqual(p_adj.estado, "pagado")
