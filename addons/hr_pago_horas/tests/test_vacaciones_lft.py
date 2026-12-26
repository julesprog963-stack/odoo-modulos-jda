from datetime import date, datetime, timedelta

import pytz

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged


def _mx_to_utc(year, month, day, hour, minute, second=0):
    tz = pytz.timezone("America/Mexico_City")
    return tz.localize(datetime(year, month, day, hour, minute, second)).astimezone(pytz.utc).replace(tzinfo=None)


@tagged("post_install", "-at_install")
class TestVacacionesLFT(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tz = "America/Mexico_City"
        cls.cal_base = cls.env.ref("hr_pago_horas.calendar_refaccionaria_base")
        cls.leave_type = cls.env.ref("hr_pago_horas.holiday_type_vacaciones_lft")
        cls.rule = cls.env.ref("hr_pago_horas.vacaciones_regla_lft_default")
        cls.rule.write({
            "default_cutoff_mode": "auto",
            "prima_vacacional_pct": 25.0,
            "dias_base_anio_art77": 365,
            "art77_rounding_mode": "exact",
        })
        # Ensure test user has Time Off Manager so approvals work smoothly
        cls.env.user.groups_id |= cls.env.ref("hr_holidays.group_hr_holidays_manager")

    def _att(self, emp, d, h1, mi1, h2, mi2):
        return self.env["hr.attendance"].create({
            "employee_id": emp.id,
            "check_in": _mx_to_utc(d.year, d.month, d.day, h1, mi1),
            "check_out": _mx_to_utc(d.year, d.month, d.day, h2, mi2),
        })

    def test_01_lft_art76_table_and_extension(self):
        expected = {
            1: 12.0,
            2: 14.0,
            3: 16.0,
            4: 18.0,
            5: 20.0,
            6: 22.0,
            10: 22.0,
            11: 24.0,
            15: 24.0,
            16: 26.0,
            20: 26.0,
            21: 28.0,
            25: 28.0,
            26: 30.0,
            30: 30.0,
            31: 32.0,
            35: 32.0,
            36: 34.0,
            41: 36.0,
        }
        for yrs, days in expected.items():
            self.assertEqual(self.rule.get_lft_days(yrs), days, f"years={yrs}")

    def test_02_cutoff_modes_auto_annual_vs_anniversary(self):
        emp_old = self.env["hr.employee"].create({
            "name": "QA Antigüo Art 76",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2023, 3, 10),
            "vacaciones_tipo": "art_76",
            "vacaciones_corte": "rule",
        })
        res_old = self.rule.compute_period_and_days(emp_old, target_year=2027, ref_date=date(2026, 12, 22))
        self.assertEqual(res_old["cutoff"], "anual")
        self.assertEqual(res_old["eval_start"], date(2026, 1, 1))
        self.assertEqual(res_old["eval_end"], date(2026, 12, 31))
        self.assertEqual(res_old["years_completed"], 3)
        self.assertEqual(res_old["final_days"], 16.0)
        self.assertEqual(res_old["grant_start"], date(2027, 1, 1))
        self.assertEqual(res_old["deadline_date"], date(2027, 7, 1))
        self.assertEqual(res_old["expiry_date"], date(2028, 7, 1))

        emp_new = self.env["hr.employee"].create({
            "name": "QA Nuevo Aniversario",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2026, 6, 15),
            "vacaciones_tipo": "art_76",
            "vacaciones_corte": "rule",
        })
        res_new = self.rule.compute_period_and_days(emp_new, target_year=2027, ref_date=date(2026, 12, 22))
        self.assertEqual(res_new["cutoff"], "aniversario")
        self.assertEqual(res_new["eval_start"], date(2026, 6, 15))
        self.assertEqual(res_new["eval_end"], date(2027, 6, 14))
        self.assertEqual(res_new["years_completed"], 1)
        self.assertEqual(res_new["final_days"], 12.0)
        self.assertEqual(res_new["grant_start"], date(2027, 6, 15))
        self.assertEqual(res_new["deadline_date"], date(2027, 12, 15))
        self.assertEqual(res_new["expiry_date"], date(2028, 12, 15))

        # Override por empleado: forzar corte anual en el nuevo
        emp_new.vacaciones_corte = "anual"
        self.assertEqual(self.rule.resolve_cutoff_mode(emp_new, ref_date=date(2026, 12, 22)), "anual")

    def test_03_art77_distinct_days_and_rounding_modes(self):
        emp_disc = self.env["hr.employee"].create({
            "name": "QA Discontinuo Art 77",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2022, 1, 1),
            "vacaciones_tipo": "art_77",
            "vacaciones_corte": "anual",
        })
        # Día con turno partido (2 checadas el mismo día) debe contar como 1 solo día asistido
        self._att(emp_disc, date(2026, 1, 5), 8, 0, 14, 0)
        self._att(emp_disc, date(2026, 1, 5), 16, 0, 19, 30)
        # 99 días distintos más = 100 días distintos en 2026
        cur = date(2026, 1, 6)
        for _ in range(99):
            self._att(emp_disc, cur, 8, 30, 14, 0)
            cur += timedelta(days=1)

        # 5 años cumplidos al 2027-01-01 -> tabla 20 días; 100 / 365 * 20 = 5.4794...
        self.rule.art77_rounding_mode = "exact"
        res_exact = self.rule.compute_period_and_days(emp_disc, target_year=2027, ref_date=date(2026, 12, 22))
        self.assertEqual(res_exact["attended_days"], 100)
        self.assertEqual(res_exact["years_completed"], 5)
        self.assertEqual(res_exact["table_days"], 20.0)
        self.assertAlmostEqual(res_exact["final_days"], 5.48, places=2)

        self.rule.art77_rounding_mode = "half_up"
        self.assertEqual(self.rule.round_art77_days(5.48), 5.5)
        self.assertEqual(self.rule.round_art77_days(1.21), 1.5)

        self.rule.art77_rounding_mode = "ceil"
        self.assertEqual(self.rule.round_art77_days(1.21), 2.0)

        self.rule.art77_rounding_mode = "standard"
        self.assertEqual(self.rule.round_art77_days(1.21), 1.0)
        self.assertEqual(self.rule.round_art77_days(5.50), 6.0)

        # Captura manual de días asistidos en hr.leave.allocation -> calcula automáticamente Art. 77
        self.rule.art77_rounding_mode = "exact"
        emp_julio_sim = self.env["hr.employee"].create({
            "name": "QA Julio Manual Days",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2022, 2, 7),
            "vacaciones_tipo": "art_77",
            "vacaciones_corte": "anual",
        })
        alloc_manual_days = self.env["hr.leave.allocation"].create({
            "name": "Vacaciones 2027 QA",
            "private_name": "Vacaciones 2027 QA",
            "holiday_type": "employee",
            "employee_id": emp_julio_sim.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "lft_anio": 2027,
            "lft_dias_asistidos_manual": 120,
        })
        alloc_manual_days.action_compute_lft()
        self.assertEqual(alloc_manual_days.lft_periodo_desde, date(2026, 1, 1))
        self.assertEqual(alloc_manual_days.lft_periodo_hasta, date(2026, 12, 31))
        self.assertEqual(alloc_manual_days.lft_antiguedad_anios, 4)
        self.assertEqual(alloc_manual_days.lft_dias_tabla, 18.0)
        self.assertEqual(alloc_manual_days.lft_dias_asistidos, 120)
        self.assertAlmostEqual(alloc_manual_days.number_of_days, 5.92, places=2)
        self.assertEqual(alloc_manual_days.date_from, date(2027, 1, 1))
        self.assertEqual(alloc_manual_days.lft_fecha_limite_otorgamiento, date(2027, 7, 1))
        self.assertEqual(alloc_manual_days.date_to, date(2028, 7, 1))
        self.assertIn("captura manual", alloc_manual_days.notes)

    def test_04_manual_allocation_and_wizard_skip_zero_art77(self):
        emp_76 = self.env["hr.employee"].create({
            "name": "QA Wizard Art 76",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        emp_77_empty = self.env["hr.employee"].create({
            "name": "QA Wizard Art 77 Sin Checadas",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_77",
        })
        wiz = self.env["hr.vacaciones.generar.wizard"].create({
            "target_year": 2027,
            "employee_ids": [(6, 0, [emp_76.id, emp_77_empty.id])],
            "auto_validate": True,
            "omitir_art77_sin_checadas": True,
        })
        action = wiz.action_generate_allocations()
        allocs = self.env["hr.leave.allocation"].search(action["domain"])
        self.assertEqual(len(allocs), 1)
        self.assertEqual(allocs.employee_id, emp_76)
        self.assertEqual(allocs.state, "validate")
        self.assertEqual(allocs.lft_origen, "lft_auto")
        self.assertEqual(allocs.number_of_days, 16.0)  # 2024->2027 = 3 años

    def test_05_leave_in_payroll_and_prima_vacacional_checkbox(self):
        emp = self.env["hr.employee"].create({
            "name": "QA Vacaciones Nomina",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        # Entrada manual (arranque 2026) en módulo estándar Tiempo personal
        alloc = self.env["hr.leave.allocation"].create({
            "name": "Saldo inicial manual 2026",
            "private_name": "Saldo inicial manual 2026",
            "holiday_type": "employee",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "date_from": date(2026, 1, 1),
            "date_to": date(2027, 12, 31),
            "number_of_days": 14.0,
            "lft_origen": "manual",
        })
        alloc.action_validate()

        leave = self.env["hr.leave"].create({
            "name": "Vacaciones lunes QA",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 14),
            "request_date_to": date(2026, 12, 14),
            "incluir_prima_vacacional": True,
            "prima_vacacional_pct": 25.0,
        })
        leave.action_validate()

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2026, 12, 14),
            "date_to": date(2026, 12, 14),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()

        self.assertEqual(pago.falta_count, 0)
        self.assertEqual(pago.vacation_count, 2)  # Lunes mañana 6h + tarde 3.5h
        self.assertTrue(all(l.status == "vacation" for l in pago.line_ids))
        self.assertTrue(pago.incluir_prima_vacacional)
        self.assertAlmostEqual(pago.horas_trabajadas, 9.5, places=2)
        self.assertAlmostEqual(pago.subtotal_horas, 950.0, places=2)
        self.assertAlmostEqual(pago.total_prima_vacacional, 237.5, places=2)
        self.assertAlmostEqual(pago.total_neto, 1187.5, places=2)

        # Desactivar checkbox -> quita la prima vacacional extra
        pago.incluir_prima_vacacional = False
        self.assertAlmostEqual(pago.total_prima_vacacional, 0.0, places=2)
        self.assertAlmostEqual(pago.total_neto, 950.0, places=2)

        # Volver a activar checkbox -> vuelve a sumar y aparece en ticket 58mm
        pago.incluir_prima_vacacional = True
        self.assertAlmostEqual(pago.total_neto, 1187.5, places=2)
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_nomina_ticket_58mm",
            [pago.id],
        )
        html_text = html.decode("utf-8")
        self.assertIn("Vacaciones", html_text)
        self.assertIn("rest.", html_text)
        self.assertNotIn("Vacaciones pagadas", html_text)
        self.assertIn("Prima vacacional", html_text)
        self.assertIn("237.50", html_text.replace(",", "."))

    def test_06_saldos_menu_filters_employees_only(self):
        emp_partner = self.env["res.partner"].create({"name": "QA Emp Cuenta"})
        cust_partner = self.env["res.partner"].create({"name": "QA Cliente Externo"})
        self.env["hr.employee"].create({
            "name": "QA Emp Saldo",
            "cuenta_partner_id": emp_partner.id,
        })
        acc_emp = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": emp_partner.id,
            "concept": "Préstamo QA",
            "charge_amount": 300.0,
        })
        acc_cust = self.env["pos.customer.account"].create({
            "account_type": "loan",
            "partner_id": cust_partner.id,
            "concept": "Cliente externo QA",
            "charge_amount": 400.0,
        })
        self.assertTrue(acc_emp.is_employee_account)
        self.assertFalse(acc_cust.is_employee_account)
        found = self.env["pos.customer.account"].search([("is_employee_account", "=", True)])
        self.assertIn(acc_emp, found)
        self.assertNotIn(acc_cust, found)
        found_non = self.env["pos.customer.account"].search([("is_employee_account", "=", False)])
        self.assertIn(acc_cust, found_non)
        self.assertNotIn(acc_emp, found_non)

        # El dropdown cuenta_partner_id en hr.employee solo muestra empleados por defecto
        emp_test = self.env["hr.employee"].create({"name": "QA Dropdown Emp"})
        self.assertIn(emp_partner, emp_test.allowed_cuenta_partner_ids)
        self.assertNotIn(cust_partner, emp_test.allowed_cuenta_partner_ids)
        emp_test.mostrar_todos_contactos_saldos = True
        emp_test._compute_allowed_cuenta_partner_ids()
        # Ya no carga res.partner.search([]) en memoria; el dominio XML abre la lista completa.
        self.assertFalse(emp_test.allowed_cuenta_partner_ids)
        view_arch = self.env.ref("hr_pago_horas.view_employee_form_inherit_pago_horas").arch_db
        self.assertIn("[] if mostrar_todos_contactos_saldos", view_arch)

    def test_07_navidad_holiday_and_inline_wizards(self):
        # Verifica que Navidad (25 dic 2026) quedó sembrada como festivo global LFT Art. 74
        navidad = self.env.ref("hr_pago_horas.festivo_lft_2026_12_25")
        self.assertFalse(navidad.resource_id)
        self.assertIn("Navidad", navidad.name)

        emp = self.env["hr.employee"].create({
            "name": "QA Navidad Emp",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        alloc = self.env["hr.leave.allocation"].create({
            "name": "Saldo QA Navidad",
            "private_name": "Saldo QA Navidad",
            "holiday_type": "employee",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "date_from": date(2026, 1, 1),
            "date_to": date(2027, 12, 31),
            "number_of_days": 10.0,
            "lft_origen": "manual",
        })
        alloc.action_validate()

        # Checadas reales lunes 21 y martes 22 (sin checadas mié 23–dom 27)
        self._att(emp, date(2026, 12, 21), 8, 0, 14, 0)
        self._att(emp, date(2026, 12, 21), 16, 0, 19, 30)
        self._att(emp, date(2026, 12, 22), 8, 0, 14, 0)
        self._att(emp, date(2026, 12, 22), 16, 0, 19, 30)

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 27),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        fri_lines = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 25))
        self.assertEqual(len(fri_lines), 2)
        self.assertTrue(all(l.status == "holiday" for l in fri_lines))
        self.assertAlmostEqual(sum(fri_lines.mapped("horas_pagables")), 9.5, places=2)
        self.assertEqual(pago.holiday_count, 2)
        self.assertEqual(pago.total_prima_vacacional, 0.0)

        # Marcar vacaciones Mié 23–Dom 27 desde el asistente inline:
        # Jue 24 es descanso y Vie 25 es Navidad -> solo descuenta 3 días (Mié 23, Sáb 26, Dom 27)
        wiz_vac = self.env["hr.pago.aplicar.dia.wizard"].create({
            "pago_id": pago.id,
            "mode": "vacation",
            "date_from": date(2026, 12, 23),
            "date_to": date(2026, 12, 27),
            "description": "Vacaciones dic QA",
            "incluir_prima_vacacional": True,
            "prima_vacacional_pct": 25.0,
        })
        wiz_vac.action_apply()

        self.assertEqual(pago.falta_count, 0)
        self.assertEqual(pago.holiday_count, 2)  # Vie 25 sigue siendo Festivo (NO se sobreescribe con vacación)
        self.assertEqual(pago.vacation_count, 4)  # Mié mañana+tarde (2) + Sáb (1) + Dom (1)
        # Horas: Lun(9.5) + Mar(9.5) + Mié(9.5 vac) + Vie(9.5 fest) + Sáb(6.0 vac) + Dom(6.0 vac) = 50.0
        self.assertAlmostEqual(pago.horas_trabajadas, 50.0, places=2)
        # Prima vacacional solo sobre horas de vacaciones (9.5 + 6.0 + 6.0 = 21.5 h -> $2,150 * 25% = $537.50)
        self.assertAlmostEqual(pago.subtotal_vacaciones, 2150.0, places=2)
        self.assertAlmostEqual(pago.total_prima_vacacional, 537.5, places=2)
        self.assertAlmostEqual(pago.total_neto, 5537.5, places=2)

        # Confirmar que la solicitud en hr.leave solo descontó 3 días (no 4 ni 5)
        leave = self.env["hr.leave"].search([("employee_id", "=", emp.id)], limit=1)
        self.assertEqual(leave.state, "validate")
        self.assertAlmostEqual(leave.number_of_days, 3.0, places=2)

        # Probar ticket PDF HTML con Festivo y Vacaciones
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_nomina_ticket_58mm",
            [pago.id],
        )
        html_text = html.decode("utf-8")
        self.assertIn("Festivo", html_text)
        self.assertNotIn("Festivo pagado", html_text)
        self.assertIn("Vacaciones (9 rest.)", html_text)
        self.assertIn("Vacaciones (8 rest.)", html_text)
        self.assertIn("Vacaciones (7 rest.)", html_text)
        self.assertNotIn("Vacaciones pagadas", html_text)

        # Probar asistente inline para marcar otro día festivo global (ej. Sáb 26 dic) -> se convierte en Festivo
        wiz_hol = self.env["hr.pago.aplicar.dia.wizard"].create({
            "pago_id": pago.id,
            "mode": "holiday",
            "date_from": date(2026, 12, 26),
            "date_to": date(2026, 12, 26),
            "description": "Puente QA",
            "apply_all_company": True,
        })
        wiz_hol.action_apply()
        sat_line = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 26))
        self.assertEqual(sat_line.status, "holiday")
        self.assertEqual(sat_line.regla_aplicada, "Puente QA (horario contratado)")

    def test_08_quick_day_three_dots_actions(self):
        emp = self.env["hr.employee"].create({
            "name": "QA Three Dots Emp",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        alloc = self.env["hr.leave.allocation"].create({
            "name": "Saldo QA Dots",
            "private_name": "Saldo QA Dots",
            "holiday_type": "employee",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "date_from": date(2026, 1, 1),
            "date_to": date(2027, 12, 31),
            "number_of_days": 5.0,
            "lft_origen": "manual",
        })
        alloc.action_validate()
        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 27),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()

        # 1. Marcar Lun 21 dic como festivo solo para este empleado
        mon_line = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21))[0]
        mon_line.action_quick_day_action("holiday_emp")
        mon_lines_after = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21))
        self.assertTrue(all(l.status == "holiday" for l in mon_lines_after))

        # 2. Quitar ese festivo
        mon_lines_after[0].action_quick_day_action("reset_day")
        mon_lines_reset = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21))
        self.assertTrue(all(l.status == "falta" for l in mon_lines_reset))

        # 3. Usar Mié 23 dic como vacaciones con prima
        wed_line = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23))[0]
        wed_line.action_quick_day_action("vacation_prima")
        wed_lines_after = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23))
        self.assertTrue(all(l.status == "vacation" for l in wed_lines_after))
        self.assertTrue(pago.incluir_prima_vacacional)
        self.assertAlmostEqual(pago.total_prima_vacacional, 950.0 * 0.25, places=2)

        # 4. Quitar vacaciones de 1 día (mié 23: mañana puede ser falta o futuro según la hora del día)
        wed_lines_after[0].action_quick_day_action("reset_day")
        wed_lines_reset = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23))
        self.assertTrue(all(l.status in ("falta", "future") for l in wed_lines_reset))

    def test_09_vacation_contract_vs_art89_average(self):
        from datetime import datetime, timedelta
        import pytz

        tz = pytz.timezone(self.tz)

        def _att(emp, d, h1, m1, h2, m2):
            return self.env["hr.attendance"].create({
                "employee_id": emp.id,
                "check_in": tz.localize(datetime(d.year, d.month, d.day, h1, m1)).astimezone(pytz.utc).replace(tzinfo=None),
                "check_out": tz.localize(datetime(d.year, d.month, d.day, h2, m2)).astimezone(pytz.utc).replace(tzinfo=None),
            })

        def _alloc(emp, days=10.0):
            alloc = self.env["hr.leave.allocation"].create({
                "name": f"Saldo QA {emp.name}",
                "private_name": f"Saldo QA {emp.name}",
                "holiday_type": "employee",
                "employee_id": emp.id,
                "holiday_status_id": self.leave_type.id,
                "allocation_type": "regular",
                "date_from": date(2026, 1, 1),
                "date_to": date(2027, 12, 31),
                "number_of_days": days,
                "lft_origen": "manual",
            })
            alloc.action_validate()
            return alloc

        # 1) Brandon: horario contratado lunes solo mañana (6 h), aunque temporalmente esté en cal_base (9.5 h)
        cal_brandon = self.env["resource.calendar"].create({
            "name": "Horario Contratado Brandon QA",
            "tz": self.tz,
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
        brandon = self.env["hr.employee"].create({
            "name": "QA Brandon Contrato",
            "tz": self.tz,
            "resource_calendar_id": cal_brandon.id,
            "horario_contratado_id": cal_brandon.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        self.env["hr.empleado.horario.vigencia"].create({
            "employee_id": brandon.id,
            "calendar_id": self.cal_base.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 27),
            "motivo": "Cobertura temporal",
        })
        _alloc(brandon, 10.0)
        pago_b = self.env["hr.pago.empleado"].create({
            "employee_id": brandon.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 27),
            "pago_por_horas": 100.0,
        })
        pago_b.action_calculate()
        mon_b = pago_b.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21))[0]
        mon_b.action_quick_day_action("vacation_contract")
        mon_b_lines = pago_b.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21))
        self.assertEqual(len(mon_b_lines), 1)
        self.assertEqual(mon_b_lines.status, "vacation")
        self.assertAlmostEqual(mon_b_lines.horas_pagables, 6.0, places=2)
        lv_b = self.env["hr.leave"].search([("employee_id", "=", brandon.id)], limit=1)
        self.assertEqual(lv_b.vacaciones_modo_pago, "contrato")
        self.assertAlmostEqual(lv_b.number_of_days, 1.0, places=2)

        # 2) Julio: base/contratado = fin de semana (Sáb 6h, Dom 6h), temporal dic = cal_base
        cal_wknd = self.env.ref("hr_pago_horas.calendar_refaccionaria_fin_semana")
        julio = self.env["hr.employee"].create({
            "name": "QA Julio Art 89",
            "tz": self.tz,
            "resource_calendar_id": cal_wknd.id,
            "horario_contratado_id": cal_wknd.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2022, 2, 7),
            "vacaciones_tipo": "art_77",
        })
        self.env["hr.empleado.horario.vigencia"].create({
            "employee_id": julio.id,
            "calendar_id": self.cal_base.id,
            "date_from": date(2026, 12, 14),
            "date_to": date(2026, 12, 27),
            "motivo": "Vacaciones escolares",
        })
        _alloc(julio, 5.0)
        # 6 días de fin de semana (6.0 h c/u = 36.0 h; incluye domingo redondeado a 6.0 h)
        for d in (
            date(2026, 11, 28), date(2026, 11, 29),
            date(2026, 12, 5), date(2026, 12, 6),
            date(2026, 12, 12), date(2026, 12, 13),
        ):
            if d.weekday() == 5:
                _att(julio, d, 8, 30, 14, 30)
            else:
                _att(julio, d, 8, 30, 14, 0)
        # 4 días entre semana (9.5 h c/u = 38.0 h) -> total 74.0 / 10 = 7.40 h
        for d in (date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 18)):
            _att(julio, d, 8, 0, 14, 0)
            _att(julio, d, 16, 0, 19, 30)

        pago_j = self.env["hr.pago.empleado"].create({
            "employee_id": julio.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 27),
            "pago_por_horas": 100.0,
        })
        pago_j.action_calculate()
        wed_j = pago_j.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23))[0]
        wed_j.action_quick_day_action("vacation_avg")
        wed_j_lines = pago_j.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23))
        self.assertEqual(len(wed_j_lines), 1)
        self.assertEqual(wed_j_lines.status, "vacation")
        self.assertAlmostEqual(wed_j_lines.horas_pagables, 7.40, places=2)
        lv_j = self.env["hr.leave"].search([("employee_id", "=", julio.id)])
        self.assertEqual(len(lv_j), 1)
        self.assertEqual(lv_j.vacaciones_modo_pago, "promedio_art89")
        self.assertAlmostEqual(lv_j.number_of_days, 1.0, places=2)

        pago_j.incluir_prima_vacacional = True
        self.assertAlmostEqual(pago_j.total_prima_vacacional, 740.0 * 0.25, places=2)

        # 3) Cambiar el mismo miércoles a 'vacation_contract' actualiza la misma solicitud (sin duplicar)
        wed_j_lines[0].action_quick_day_action("vacation_contract")
        wed_j_contract = pago_j.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23))
        self.assertEqual(len(wed_j_contract), 1)
        self.assertAlmostEqual(wed_j_contract.horas_pagables, 6.0, places=2)
        lv_j_after = self.env["hr.leave"].search([("employee_id", "=", julio.id)])
        self.assertEqual(len(lv_j_after), 1)
        self.assertEqual(lv_j_after.vacaciones_modo_pago, "contrato")
        self.assertAlmostEqual(lv_j_after.number_of_days, 1.0, places=2)

        # 4) Tope de 30 días efectivos en _compute_art89_average_daily_hours
        emp_35 = self.env["hr.employee"].create({
            "name": "QA Cap 30 Dias",
            "tz": self.tz,
            "pago_por_horas": 100.0,
        })
        start_d = date(2026, 10, 1)
        for i in range(5):
            _att(emp_35, start_d + timedelta(days=i), 8, 0, 12, 0)  # 4 h (más viejos, deben quedar fuera)
        for i in range(5, 35):
            _att(emp_35, start_d + timedelta(days=i), 8, 0, 16, 0)  # 8 h (30 más recientes)
        avg_30, days_30 = emp_35._compute_art89_average_daily_hours(start_d + timedelta(days=35), max_days=30)
        self.assertEqual(days_30, 30)
        self.assertAlmostEqual(avg_30, 8.0, places=2)

    def test_10_attendance_counters_and_auto_refund_worked_vacation(self):
        from datetime import datetime
        import pytz

        tz = pytz.timezone(self.tz)
        today = fields.Date.context_today(self.env.user)
        cur_y = today.year
        prev_y = cur_y - 1

        def _att(emp, d, h1, m1, h2, m2):
            return self.env["hr.attendance"].create({
                "employee_id": emp.id,
                "check_in": tz.localize(datetime(d.year, d.month, d.day, h1, m1)).astimezone(pytz.utc).replace(tzinfo=None),
                "check_out": tz.localize(datetime(d.year, d.month, d.day, h2, m2)).astimezone(pytz.utc).replace(tzinfo=None),
            })

        emp = self.env["hr.employee"].create({
            "name": "QA Auto Refund Vac",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(prev_y - 1, 1, 1),
            "vacaciones_tipo": "art_77",
        })
        alloc = self.env["hr.leave.allocation"].create({
            "name": "Saldo QA Refund",
            "private_name": "Saldo QA Refund",
            "holiday_type": "employee",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "date_from": date(cur_y, 1, 1),
            "date_to": date(cur_y + 1, 12, 31),
            "number_of_days": 5.0,
            "lft_origen": "manual",
        })
        alloc.action_validate()

        # 1) Contadores anuales: mañana y tarde el mismo día = 1 solo día distinto
        _att(emp, date(cur_y, 12, 14), 8, 0, 14, 0)
        _att(emp, date(cur_y, 12, 14), 16, 0, 19, 30)
        _att(emp, date(prev_y, 12, 10), 8, 0, 14, 0)
        emp.invalidate_recordset(["dias_asistidos_anio_actual", "dias_asistidos_anio_anterior"])
        self.assertEqual(emp.dias_asistidos_anio_actual, 1)
        self.assertEqual(emp.dias_asistidos_anio_anterior, 1)

        # 2) Vacación de 1 día (Mié 23 dic) -> al checar asistencia ese día se rechaza automáticamente
        lv_single = self.env["hr.leave"].create({
            "name": "Vacación 1 día QA",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 23),
            "request_date_to": date(2026, 12, 23),
        })
        lv_single.action_validate()
        self.assertEqual(lv_single.state, "validate")
        _att(emp, date(2026, 12, 23), 8, 0, 14, 0)
        self.assertEqual(lv_single.state, "refuse")

        # 3) Vacación de varios días (Mié 23 – Dom 27 dic, omitiendo jue descanso y vie Navidad = 3 días)
        #    Si checa el Sáb 26 dic, se parte y conserva solo Mié 23 y Dom 27 (2 días en total).
        lv_multi = self.env["hr.leave"].create({
            "name": "Vacación multi QA",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 23),
            "request_date_to": date(2026, 12, 27),
        })
        lv_multi.action_validate()
        # Quitar primero la asistencia de mié 23 solo para simular solicitud multi nueva limpia
        self.assertAlmostEqual(lv_multi.number_of_days, 3.0, places=2)
        _att(emp, date(2026, 12, 26), 8, 30, 14, 30)
        self.assertEqual(lv_multi.state, "refuse")
        active_leaves = self.env["hr.leave"].search([
            ("employee_id", "=", emp.id),
            ("state", "=", "validate"),
            ("holiday_status_id", "=", self.leave_type.id),
        ], order="request_date_from asc")
        self.assertEqual(len(active_leaves), 2)
        self.assertEqual(active_leaves[0].request_date_from, date(2026, 12, 23))
        self.assertEqual(active_leaves[0].request_date_to, date(2026, 12, 25))
        self.assertEqual(active_leaves[1].request_date_from, date(2026, 12, 27))
        self.assertEqual(active_leaves[1].request_date_to, date(2026, 12, 27))
        self.assertAlmostEqual(sum(active_leaves.mapped("number_of_days")), 2.0, places=2)

    def test_11_ticket_hides_falta_and_holiday_modes(self):
        import pytz
        from datetime import datetime

        tz = pytz.timezone(self.tz)
        cal_wknd = self.env.ref("hr_pago_horas.calendar_refaccionaria_fin_semana")
        cal_brandon = self.env["resource.calendar"].create({
            "name": "Brandon Festivo QA",
            "tz": self.tz,
            "attendance_ids": [
                (0, 0, {"name": "Lun mañana", "dayofweek": "0", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Mar mañana", "dayofweek": "1", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Mar tarde", "dayofweek": "1", "hour_from": 16.0, "hour_to": 19.5, "day_period": "afternoon"}),
                (0, 0, {"name": "Sábado", "dayofweek": "5", "hour_from": 8.5, "hour_to": 14.5, "day_period": "morning"}),
                (0, 0, {"name": "Domingo", "dayofweek": "6", "hour_from": 8.5, "hour_to": 14.0, "day_period": "morning"}),
            ],
        })
        # Ambos tienen horario general cal_base, pero distinto Horario contratado
        brandon = self.env["hr.employee"].create({
            "name": "QA Brandon Festivo",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "horario_contratado_id": cal_brandon.id,
            "pago_por_horas": 100.0,
        })
        julio = self.env["hr.employee"].create({
            "name": "QA Julio Festivo",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "horario_contratado_id": cal_wknd.id,
            "pago_por_horas": 100.0,
        })
        # Festivo automático (contrato) lunes 2026-05-04
        lun_holiday = self.env["resource.calendar.leaves"].create({
            "name": "Día del Trabajo QA",
            "date_from": tz.localize(datetime(2026, 5, 4, 0, 0, 0)).astimezone(pytz.utc).replace(tzinfo=None),
            "date_to": tz.localize(datetime(2026, 5, 4, 23, 59, 59)).astimezone(pytz.utc).replace(tzinfo=None),
            "time_type": "leave",
            "company_id": brandon.company_id.id,
            "resource_id": False,
            "festivo_modo_nomina": "contrato",
        })
        # Festivo automático (confirmar) martes 2026-05-05
        self.env["resource.calendar.leaves"].create({
            "name": "Día Especial Confirmar QA",
            "date_from": tz.localize(datetime(2026, 5, 5, 0, 0, 0)).astimezone(pytz.utc).replace(tzinfo=None),
            "date_to": tz.localize(datetime(2026, 5, 5, 23, 59, 59)).astimezone(pytz.utc).replace(tzinfo=None),
            "time_type": "leave",
            "company_id": brandon.company_id.id,
            "resource_id": False,
            "festivo_modo_nomina": "confirmar",
        })

        semana = self.env["hr.nomina.semana"].create({
            "company_id": brandon.company_id.id,
            "date_from": date(2026, 5, 4),
            "date_to": date(2026, 5, 5),
        })
        pb = self.env["hr.pago.empleado"].create({
            "semana_id": semana.id,
            "employee_id": brandon.id,
            "date_from": date(2026, 5, 4),
            "date_to": date(2026, 5, 5),
            "pago_por_horas": 100.0,
        })
        pj = self.env["hr.pago.empleado"].create({
            "semana_id": semana.id,
            "employee_id": julio.id,
            "date_from": date(2026, 5, 4),
            "date_to": date(2026, 5, 5),
            "pago_por_horas": 100.0,
        })

        # 1) Al recalcular semana, debe abrir wizard de confirmación para martes 2026-05-05
        action = semana.action_recalculate_week()
        self.assertIsInstance(action, dict)
        self.assertEqual(action.get("res_model"), "hr.nomina.confirmar.festivo.wizard")
        wiz = self.env["hr.nomina.confirmar.festivo.wizard"].browse(action["res_id"])
        self.assertEqual(len(wiz.line_ids), 1)
        self.assertEqual(wiz.line_ids.holiday_date, date(2026, 5, 5))

        # 2) Confirmar como Día completo: ambos cobran 9.5 h el martes; lunes (contrato) Brandon 6.0 h / Julio 6.0 h (promedio contrato fin de semana)
        wiz.line_ids.modo_aplicado = "completo"
        wiz.action_confirm()
        self.assertAlmostEqual(sum(pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 4)).mapped("horas_pagables")), 6.0, places=2)
        self.assertEqual(pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 4)).status, "holiday")
        self.assertAlmostEqual(sum(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 4)).mapped("horas_pagables")), 6.0, places=2)
        self.assertEqual(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 4)).slot_label, "Contrato (6.00 h)")
        self.assertAlmostEqual(sum(pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 9.5, places=2)
        self.assertAlmostEqual(sum(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 9.5, places=2)
        self.assertTrue(all(l.status == "holiday" for l in pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5))))

        # 3) Volver a recalcular semana ya NO abre wizard (retorna True directo)
        self.assertIs(semana.action_recalculate_week(), True)

        # 4) Cambiar confirmación a 'contrato': Brandon cobra 9.5 h (martes en su contrato), Julio cobra 6.0 h (equivalente 1 día contrato)
        action2 = semana.action_confirm_festivos()
        wiz2 = self.env["hr.nomina.confirmar.festivo.wizard"].browse(action2["res_id"])
        wiz2.line_ids.modo_aplicado = "contrato"
        wiz2.action_confirm()
        self.assertAlmostEqual(sum(pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 9.5, places=2)
        self.assertAlmostEqual(sum(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 6.0, places=2)
        self.assertEqual(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).status, "holiday")

        # 4b) Empleado en época de clases (Horas laborales = Fin de semana): sin turno entre semana -> 0.0 h
        julio_clases = self.env["hr.employee"].create({
            "name": "QA Julio Clases",
            "tz": self.tz,
            "resource_calendar_id": cal_wknd.id,
            "horario_contratado_id": cal_wknd.id,
            "pago_por_horas": 100.0,
        })
        pjc = self.env["hr.pago.empleado"].create({
            "semana_id": semana.id,
            "employee_id": julio_clases.id,
            "date_from": date(2026, 5, 4),
            "date_to": date(2026, 5, 5),
            "pago_por_horas": 100.0,
        })
        pjc.action_calculate()
        self.assertAlmostEqual(pjc.horas_trabajadas, 0.0, places=2)

        # 5) Cambiar confirmación a 'ninguno': ninguno cobra martes; queda como Falta y NO aparece en ticket 58mm
        action3 = semana.action_confirm_festivos()
        wiz3 = self.env["hr.nomina.confirmar.festivo.wizard"].browse(action3["res_id"])
        wiz3.line_ids.modo_aplicado = "ninguno"
        wiz3.action_confirm()
        self.assertAlmostEqual(sum(pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 0.0, places=2)
        self.assertAlmostEqual(sum(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 0.0, places=2)
        self.assertTrue(pj.falta_count > 0)
        # Ticket 58mm NO imprime filas de Falta
        pj_tue = self.env["hr.pago.empleado"].create({
            "semana_id": semana.id,
            "employee_id": julio.id,
            "date_from": date(2026, 5, 5),
            "date_to": date(2026, 5, 5),
            "pago_por_horas": 100.0,
        })
        pj_tue.action_calculate()
        self.assertEqual(len(pj_tue._get_ticket_daily_summary()), 0)
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "hr_pago_horas.action_report_nomina_ticket_58mm",
            [pj_tue.id],
        )
        self.assertNotIn("Falta", html.decode("utf-8"))

        # 6) Aplicar festivo individual con ⋮ -> holiday_emp hereda nombre 'Día Especial Confirmar QA'
        tue_b = pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5))[0]
        tue_b.action_quick_day_action("holiday_emp")
        tue_b_after = pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5))
        self.assertTrue(all(l.status == "holiday" for l in tue_b_after))
        self.assertEqual(tue_b_after[0].regla_aplicada, "Día Especial Confirmar QA")
        self.assertAlmostEqual(sum(tue_b_after.mapped("horas_pagables")), 9.5, places=2)
        # Julio sigue sin tenerlo
        self.assertAlmostEqual(sum(pj.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 5)).mapped("horas_pagables")), 0.0, places=2)

        # 7) Quitar festivo global con ⋮ -> reset_day NO debe borrar el festivo global en resource.calendar.leaves
        mon_b = pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 4))[0]
        self.assertEqual(mon_b.status, "holiday")
        mon_b.action_quick_day_action("reset_day")
        self.assertTrue(lun_holiday.exists())
        self.assertAlmostEqual(sum(pb.line_ids.filtered(lambda l: l.work_date == date(2026, 5, 4)).mapped("horas_pagables")), 0.0, places=2)

    def test_12_per_shift_holiday_and_half_day_vacation(self):
        import pytz
        from datetime import datetime

        tz = pytz.timezone(self.tz)
        self.leave_type.sudo().write({"request_unit": "half_day"})
        emp = self.env["hr.employee"].create({
            "name": "QA Turnos Separados",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        alloc = self.env["hr.leave.allocation"].create({
            "name": "Saldo QA Half",
            "private_name": "Saldo QA Half",
            "holiday_type": "employee",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "date_from": date(2026, 1, 1),
            "date_to": date(2027, 12, 31),
            "number_of_days": 5.0,
            "lft_origen": "manual",
        })
        alloc.action_validate()

        # 1) Lun 2026-12-21: trabajó mañana 8:00-14:00 (6.0 h); tarde = holiday_slot (3.5 h)
        self.env["hr.attendance"].create({
            "employee_id": emp.id,
            "check_in": tz.localize(datetime(2026, 12, 21, 8, 0)).astimezone(pytz.utc).replace(tzinfo=None),
            "check_out": tz.localize(datetime(2026, 12, 21, 14, 0)).astimezone(pytz.utc).replace(tzinfo=None),
        })
        # 2) Mar 2026-12-22: trabajó mañana 8:00-14:00 (6.0 h); tarde = vacation_slot (0.5 d -> 3.5 h)
        self.env["hr.attendance"].create({
            "employee_id": emp.id,
            "check_in": tz.localize(datetime(2026, 12, 22, 8, 0)).astimezone(pytz.utc).replace(tzinfo=None),
            "check_out": tz.localize(datetime(2026, 12, 22, 14, 0)).astimezone(pytz.utc).replace(tzinfo=None),
        })

        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 23),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()

        mon_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21) and l.slot_index == 1)
        mon_pm.action_quick_day_action("holiday_slot")
        mon_am = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21) and l.slot_index == 0)
        mon_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 21) and l.slot_index == 1)
        self.assertEqual(mon_am.status, "ok")
        self.assertAlmostEqual(mon_am.horas_pagables, 6.0, places=2)
        self.assertEqual(mon_pm.status, "holiday")
        self.assertAlmostEqual(mon_pm.horas_pagables, 3.5, places=2)

        tue_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 22) and l.slot_index == 1)
        tue_pm.action_quick_day_action("vacation_slot")
        # Recalcular no debe devolver la vacación de medio día porque la asistencia fue en la mañana
        pago.action_calculate()
        tue_am = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 22) and l.slot_index == 0)
        tue_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 22) and l.slot_index == 1)
        self.assertEqual(tue_am.status, "ok")
        self.assertAlmostEqual(tue_am.horas_pagables, 6.0, places=2)
        self.assertEqual(tue_pm.status, "vacation")
        self.assertAlmostEqual(tue_pm.horas_pagables, 3.5, places=2)
        self.assertTrue(tue_pm.leave_id.request_unit_half)
        self.assertEqual(tue_pm.leave_id.request_date_from_period, "pm")
        self.assertAlmostEqual(tue_pm.leave_id.number_of_days, 0.5, places=2)
        rem_map = pago._get_ticket_vacation_remaining_map()
        self.assertEqual(rem_map.get(date(2026, 12, 22)), "4.5")

        # 3) Mié 2026-12-23 sin asistencias: mañana holiday_slot (6.0 h) + tarde vacation_slot (3.5 h)
        wed_am = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23) and l.slot_index == 0)
        wed_am.action_quick_day_action("holiday_slot")
        wed_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23) and l.slot_index == 1)
        wed_pm.action_quick_day_action("vacation_slot")
        wed_am = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23) and l.slot_index == 0)
        wed_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23) and l.slot_index == 1)
        self.assertEqual(wed_am.status, "holiday")
        self.assertAlmostEqual(wed_am.horas_pagables, 6.0, places=2)
        self.assertEqual(wed_pm.status, "vacation")
        self.assertAlmostEqual(wed_pm.horas_pagables, 3.5, places=2)

        # reset_day en mañana quita SOLO el festivo de la mañana, dejando vacaciones de la tarde intactas
        wed_am.action_quick_day_action("reset_day")
        wed_am = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23) and l.slot_index == 0)
        wed_pm = pago.line_ids.filtered(lambda l: l.work_date == date(2026, 12, 23) and l.slot_index == 1)
        self.assertIn(wed_am.status, ("falta", "future"))
        self.assertEqual(wed_pm.status, "vacation")
        self.assertAlmostEqual(wed_pm.horas_pagables, 3.5, places=2)

    def test_13_open_morning_punch_vs_pm_half_day_vacation(self):
        """Codex #3: un check-in abierto a las 08:00 no debe rechazar vacación PM 16:00-19:30;
        cerrarlo a las 14:00 conserva 0.5 d y paga 9.5 h; cerrarlo a las 16:06 la rechaza y devuelve."""
        self.leave_type.sudo().write({"request_unit": "half_day"})
        emp = self.env["hr.employee"].create({
            "name": "QA Codex 3 Half Day",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "pago_por_horas": 100.0,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        alloc = self.env["hr.leave.allocation"].create({
            "name": "Saldo QA Codex 3",
            "private_name": "Saldo QA Codex 3",
            "holiday_type": "employee",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "allocation_type": "regular",
            "date_from": date(2026, 1, 1),
            "date_to": date(2027, 12, 31),
            "number_of_days": 5.0,
            "lft_origen": "manual",
        })
        alloc.action_validate()

        # Vacación PM (16:00–19:30) el lunes 2026-12-21
        lv_pm = self.env["hr.leave"].create({
            "name": "Vacación tarde QA Codex 3",
            "employee_id": emp.id,
            "holiday_status_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 21),
            "request_date_to": date(2026, 12, 21),
            "request_unit_half": True,
            "request_date_from_period": "pm",
        })
        lv_pm.action_validate()
        self.assertEqual(lv_pm.state, "validate")
        self.assertAlmostEqual(lv_pm.number_of_days, 0.5, places=2)

        # 1) Check-in abierto a las 08:00 -> NO debe rechazar la vacación PM
        att = self.env["hr.attendance"].create({
            "employee_id": emp.id,
            "check_in": _mx_to_utc(2026, 12, 21, 8, 0),
        })
        self.assertEqual(lv_pm.state, "validate")

        # 2) Cerrar a las 14:00 -> sigue sin traslaparse; 0.5 d intacto y pago = 6.0 + 3.5 = 9.5 h
        att.write({"check_out": _mx_to_utc(2026, 12, 21, 14, 0)})
        self.assertEqual(lv_pm.state, "validate")
        pago = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": date(2026, 12, 21),
            "date_to": date(2026, 12, 21),
            "pago_por_horas": 100.0,
        })
        pago.action_calculate()
        self.assertAlmostEqual(pago.horas_trabajadas, 9.5, places=2)
        self.assertEqual(lv_pm.state, "validate")

        # 3) Editar check_out a las 16:06 -> traslapa 16:00-19:30 -> rechaza y devuelve 0.5 d
        att.write({"check_out": _mx_to_utc(2026, 12, 21, 16, 6)})
        self.assertEqual(lv_pm.state, "refuse")

    def test_14_hr_user_can_run_generar_vacaciones_wizard(self):
        """Codex #6: un usuario interno con SOLO hr.group_hr_user debe poder ejecutar el wizard 2027."""
        hr_user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "QA HR User Only",
            "login": "qa_hr_user_vac_wizard",
            "email": "qa_hr_user_vac_wizard@example.com",
            "groups_id": [(6, 0, [
                self.env.ref("base.group_user").id,
                self.env.ref("hr.group_hr_user").id,
            ])],
        })
        self.assertFalse(hr_user.has_group("hr_holidays.group_hr_holidays_manager"))
        emp_fixed = self.env["hr.employee"].create({
            "name": "QA Fixed 2024 HR Wizard",
            "tz": self.tz,
            "resource_calendar_id": self.cal_base.id,
            "fecha_ingreso": date(2024, 1, 1),
            "vacaciones_tipo": "art_76",
        })
        wiz = self.env["hr.vacaciones.generar.wizard"].with_user(hr_user).create({
            "target_year": 2027,
            "employee_ids": [(6, 0, [emp_fixed.id])],
            "auto_validate": True,
            "omitir_art77_sin_checadas": True,
        })
        action = wiz.action_generate_allocations()
        alloc = self.env["hr.leave.allocation"].sudo().search(action["domain"])
        self.assertEqual(len(alloc), 1)
        self.assertEqual(alloc.employee_id, emp_fixed)
        self.assertEqual(alloc.state, "validate")
        self.assertEqual(alloc.lft_anio, 2027)
        self.assertEqual(alloc.number_of_days, 16.0)
