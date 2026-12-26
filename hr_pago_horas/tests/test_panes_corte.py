from datetime import date, datetime
from unittest.mock import patch

import pytz

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged


def _mx_to_utc(year, month, day, hour, minute, second=0):
    tz = pytz.timezone("America/Mexico_City")
    return tz.localize(datetime(year, month, day, hour, minute, second)).astimezone(pytz.utc).replace(tzinfo=None)


@tagged("post_install", "-at_install")
class TestPanesCorte(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tz = "America/Mexico_City"
        cls.cal_base = cls.env.ref("hr_pago_horas.calendar_refaccionaria_base")
        cls.e1 = cls.env["hr.employee"].create({
            "name": "QA Panes 1",
            "tz": cls.tz,
            "resource_calendar_id": cls.cal_base.id,
            "pago_por_horas": 100.0,
        })
        cls.e2 = cls.env["hr.employee"].create({
            "name": "QA Panes 2",
            "tz": cls.tz,
            "resource_calendar_id": cls.cal_base.id,
            "pago_por_horas": 100.0,
        })
        cls.e3 = cls.env["hr.employee"].create({
            "name": "QA Panes 3",
            "tz": cls.tz,
            "resource_calendar_id": cls.cal_base.id,
            "pago_por_horas": 100.0,
        })

    def _make_receipt(self, emp, d1, d2, fecha_pago, lines, semana=False):
        p = self.env["hr.pago.empleado"].create({
            "employee_id": emp.id,
            "date_from": d1,
            "date_to": d2,
            "fecha": fecha_pago,
            "pago_por_horas": 100.0,
            "semana_id": semana.id if semana else False,
        })
        for vals in lines:
            self.env["hr.pago.empleado.linea"].create({
                "pago_id": p.id,
                **vals,
            })
        return p

    def test_01_exact_example_only_real_hours(self):
        # Fondo = 100, horas reales = 20 / 20 / 10 (total 50) -> 40 / 40 / 20
        # Vacaciones y festivos NO deben contar para el reparto
        self._make_receipt(self.e1, date(2027, 1, 4), date(2027, 1, 10), date(2027, 1, 10), [
            {"work_date": date(2027, 1, 4), "status": "ok", "horas_pagables": 20.0},
            {"work_date": date(2027, 1, 5), "status": "vacation", "horas_pagables": 9.5},
        ])
        self._make_receipt(self.e2, date(2027, 1, 4), date(2027, 1, 10), date(2027, 1, 10), [
            {"work_date": date(2027, 1, 4), "status": "late", "horas_pagables": 20.0, "penalty_type": "fixed_amount", "fixed_penalty_amount": 100.0},
            {"work_date": date(2027, 1, 5), "status": "holiday", "horas_pagables": 9.5},
        ])
        self._make_receipt(self.e3, date(2027, 1, 4), date(2027, 1, 10), date(2027, 1, 10), [
            {"work_date": date(2027, 1, 4), "status": "ok", "horas_pagables": 10.0},
        ])

        corte = self.env["hr.panes.corte"].create({
            "name": "Panes QA Enero",
            "date_from": date(2027, 1, 1),
            "date_to": date(2027, 1, 10),
        })
        corte.action_compute()
        self.assertAlmostEqual(corte.fondo_total, 100.0, places=2)
        self.assertAlmostEqual(corte.total_horas, 50.0, places=2)
        by_emp = {l.employee_id.id: l.monto_panes for l in corte.line_ids}
        self.assertAlmostEqual(by_emp[self.e1.id], 40.0, places=2)
        self.assertAlmostEqual(by_emp[self.e2.id], 40.0, places=2)
        self.assertAlmostEqual(by_emp[self.e3.id], 20.0, places=2)

    def test_02_auto_cutoff_on_first_payment_last_week_and_rollover(self):
        # Aísla enero 2027 de cualquier corte real previo en diciembre 2026
        existing_prev = self.env["hr.panes.corte"].search([
            ("company_id", "=", self.e1.company_id.id),
            ("estado", "=", "cerrado"),
            ("date_to", "<", date(2027, 1, 1)),
        ], order="date_to desc", limit=1)
        prev_start = (existing_prev.date_to + __import__("datetime").timedelta(days=1)) if existing_prev else date(2026, 12, 1)
        if prev_start <= date(2026, 12, 31):
            self.env["hr.panes.corte"].create({
                "name": "Panes QA Cierre Dic",
                "company_id": self.e1.company_id.id,
                "date_from": prev_start,
                "date_to": date(2026, 12, 31),
                "estado": "cerrado",
            })

        # Última semana de enero 2027: 2027-01-25 .. 2027-01-31
        week = self.env["hr.nomina.semana"].create({
            "date_from": date(2027, 1, 25),
            "date_to": date(2027, 1, 31),
            "fecha_pago": date(2027, 1, 29),
        })
        self.assertTrue(week.es_semana_reparto_panes)

        # Asistencias reales (Lun 25 y Mar 26 ene; y Sáb 30 ene posterior al corte)
        self.env["hr.attendance"].create([
            {"employee_id": self.e1.id, "check_in": _mx_to_utc(2027, 1, 25, 8, 0), "check_out": _mx_to_utc(2027, 1, 25, 14, 0)},
            {"employee_id": self.e1.id, "check_in": _mx_to_utc(2027, 1, 26, 8, 0), "check_out": _mx_to_utc(2027, 1, 26, 14, 0)},
            # Valeria: retardo 25 min lunes 25 ($100, 6.00 h reales) y retardo 10 min sábado 30 ($70, 6.00 h reales)
            {"employee_id": self.e2.id, "check_in": _mx_to_utc(2027, 1, 25, 8, 25), "check_out": _mx_to_utc(2027, 1, 25, 14, 25)},
            {"employee_id": self.e2.id, "check_in": _mx_to_utc(2027, 1, 26, 8, 0), "check_out": _mx_to_utc(2027, 1, 26, 14, 0)},
            {"employee_id": self.e2.id, "check_in": _mx_to_utc(2027, 1, 30, 8, 40), "check_out": _mx_to_utc(2027, 1, 30, 14, 40)},
        ])

        # Brenda paga el viernes 29 ene (primer pago de la última semana)
        p_brenda = self.env["hr.pago.empleado"].create({
            "employee_id": self.e1.id,
            "date_from": date(2027, 1, 25),
            "date_to": date(2027, 1, 31),
            "fecha": date(2027, 1, 29),
            "pago_por_horas": 100.0,
            "semana_id": week.id,
        })
        p_valeria = self.env["hr.pago.empleado"].create({
            "employee_id": self.e2.id,
            "date_from": date(2027, 1, 25),
            "date_to": date(2027, 1, 31),
            "fecha": date(2027, 1, 31),
            "pago_por_horas": 100.0,
            "semana_id": week.id,
        })

        p_brenda.action_confirm_paid()
        self.assertTrue(week.panes_corte_id)
        corte_ene = week.panes_corte_id
        self.assertEqual(corte_ene.estado, "cerrado")
        self.assertEqual(corte_ene.date_to, date(2027, 1, 29))
        # El retardo del sábado 30 NO entró al corte de enero
        self.assertAlmostEqual(corte_ene.fondo_total, 100.0, places=2)
        self.assertAlmostEqual(corte_ene.total_horas, 24.0, places=2)
        # Brenda recibió +50 antes de quedar Pagada; Valeria lo tiene en Borrador
        self.assertAlmostEqual(p_brenda.total_percepciones, 50.0, places=2)
        self.assertAlmostEqual(p_valeria.total_percepciones, 50.0, places=2)

        with self.assertRaises(UserError):
            corte_ene.action_cancel()
        with self.assertRaises(UserError):
            corte_ene.unlink()
        with self.assertRaises(UserError):
            corte_ene.action_reopen_draft()

        # El corte de febrero empieza el 30 ene y recoge únicamente los $70 / 6 h del sábado 30
        d_from_feb = self.env["hr.panes.corte"]._get_next_date_from(week.company_id, date(2027, 2, 26))
        self.assertEqual(d_from_feb, date(2027, 1, 30))
        corte_feb = self.env["hr.panes.corte"].create({
            "name": "Panes Febrero 2027",
            "date_from": d_from_feb,
            "date_to": date(2027, 2, 26),
        })
        corte_feb.action_compute()
        self.assertAlmostEqual(corte_feb.fondo_total, 70.0, places=2)
        self.assertAlmostEqual(corte_feb.total_horas, 6.0, places=2)

    def test_03_largest_remainder_cent_rounding(self):
        # 100 / 3 con horas iguales (10, 10, 10) -> 33.34 + 33.33 + 33.33 = 100.00
        self._make_receipt(self.e1, date(2027, 3, 1), date(2027, 3, 7), date(2027, 3, 7), [
            {"work_date": date(2027, 3, 1), "status": "late", "horas_pagables": 10.0, "penalty_type": "fixed_amount", "fixed_penalty_amount": 100.0},
        ])
        self._make_receipt(self.e2, date(2027, 3, 1), date(2027, 3, 7), date(2027, 3, 7), [
            {"work_date": date(2027, 3, 1), "status": "ok", "horas_pagables": 10.0},
        ])
        self._make_receipt(self.e3, date(2027, 3, 1), date(2027, 3, 7), date(2027, 3, 7), [
            {"work_date": date(2027, 3, 1), "status": "ok", "horas_pagables": 10.0},
        ])
        corte = self.env["hr.panes.corte"].create({
            "name": "Panes Marzo QA",
            "date_from": date(2027, 3, 1),
            "date_to": date(2027, 3, 7),
        })
        corte.action_compute()
        amounts = sorted(corte.line_ids.mapped("monto_panes"))
        self.assertEqual(amounts, [33.33, 33.33, 33.34])
        self.assertAlmostEqual(corte.total_repartido, 100.0, places=2)

        # Revertir corte cuando todos los recibos siguen en Borrador retira bonos y libera la semana
        week = self.env["hr.nomina.semana"].create({
            "date_from": date(2027, 3, 1),
            "date_to": date(2027, 3, 7),
            "fecha_pago": date(2027, 3, 7),
        })
        p1 = self._make_receipt(self.e1, date(2027, 3, 1), date(2027, 3, 7), date(2027, 3, 7), [
            {"work_date": date(2027, 3, 2), "status": "ok", "horas_pagables": 5.0},
        ], semana=week)
        corte.semana_id = week.id
        corte.action_close_and_apply()
        self.assertEqual(week.panes_corte_id, corte)
        self.assertAlmostEqual(p1.total_percepciones, 42.86, places=2)

        corte.action_reopen_draft()
        self.assertEqual(corte.estado, "borrador")
        self.assertFalse(week.panes_corte_id)
        self.assertAlmostEqual(p1.total_percepciones, 0.0, places=2)
        corte.action_cancel()
        self.assertEqual(corte.estado, "cancelado")
        corte.unlink()

    def test_04_codex4_real_closed_hours_and_double_apply_blocked(self):
        # Sunday 2027-05-02: real schedule 08:30–14:00 = 5.50h (payroll rounds to 6.00h)
        sun = date(2027, 5, 2)
        att_closed = self.env["hr.attendance"].create({
            "employee_id": self.e1.id,
            "check_in": _mx_to_utc(2027, 5, 2, 8, 30, 0),
            "check_out": _mx_to_utc(2027, 5, 2, 14, 0, 0),
        })
        # e2 has a projected (open) Sunday shift -> must count 0.00h in Panes
        att_open = self.env["hr.attendance"].create({
            "employee_id": self.e2.id,
            "check_in": _mx_to_utc(2027, 5, 2, 8, 30, 0),
        })
        sun_noon_utc = _mx_to_utc(2027, 5, 2, 12, 0, 0)
        with patch("odoo.fields.Datetime.now", return_value=sun_noon_utc):
            p1 = self.env["hr.pago.empleado"].create({
                "employee_id": self.e1.id,
                "date_from": sun,
                "date_to": sun,
                "pago_por_horas": 100.0,
            })
            p1.action_calculate()
            p2 = self.env["hr.pago.empleado"].create({
                "employee_id": self.e2.id,
                "date_from": sun,
                "date_to": sun,
                "pago_por_horas": 100.0,
            })
            p2.action_calculate()
        # Payroll rounds e1 Sunday to 6.00h, e2 is projected
        self.assertAlmostEqual(p1.line_ids.horas_pagables, 6.0, places=2)
        self.assertEqual(p2.line_ids.status, "projected")

        # Add a $100 late penalty line on e3 so there is a fund to split
        self._make_receipt(self.e3, date(2027, 5, 1), date(2027, 5, 1), date(2027, 5, 1), [
            {"work_date": date(2027, 5, 1), "status": "late", "horas_pagables": 5.5, "penalty_type": "fixed_amount", "fixed_penalty_amount": 100.0},
        ])
        corte = self.env["hr.panes.corte"].create({
            "name": "Panes QA Mayo Real",
            "date_from": date(2027, 5, 1),
            "date_to": date(2027, 5, 2),
        })
        corte.action_compute()
        by_emp_h = {l.employee_id.id: l.horas_trabajadas for l in corte.line_ids}
        # e1 counts EXACT closed duration 5.50h (not 6.00h rounded!), e2 projected counts 0.00h
        self.assertAlmostEqual(by_emp_h.get(self.e1.id, 0.0), 5.5, places=2)
        self.assertAlmostEqual(by_emp_h.get(self.e2.id, 0.0), 0.0, places=2)
        self.assertAlmostEqual(corte.total_horas, 11.0, places=2)
        self.assertAlmostEqual(corte.total_repartido, 100.0, places=2)
        # Ensure we use att_closed/att_open cleanly
        self.assertTrue(att_closed.check_out and not att_open.check_out)

        # Applying to a week locks semana_id on closed corte
        week1 = self.env["hr.nomina.semana"].create({
            "date_from": date(2027, 5, 3),
            "date_to": date(2027, 5, 9),
            "fecha_pago": date(2027, 5, 9),
        })
        week2 = self.env["hr.nomina.semana"].create({
            "date_from": date(2027, 5, 10),
            "date_to": date(2027, 5, 16),
            "fecha_pago": date(2027, 5, 16),
        })
        self._make_receipt(self.e1, date(2027, 5, 3), date(2027, 5, 9), date(2027, 5, 9), [
            {"work_date": date(2027, 5, 3), "status": "ok", "horas_pagables": 6.0},
        ], semana=week1)
        self._make_receipt(self.e1, date(2027, 5, 10), date(2027, 5, 16), date(2027, 5, 16), [
            {"work_date": date(2027, 5, 10), "status": "ok", "horas_pagables": 6.0},
        ], semana=week2)
        corte.semana_id = week1.id
        corte.action_close_and_apply()
        with self.assertRaises(UserError):
            corte.write({"semana_id": week2.id})
        # Even if bypassed directly in SQL, action_apply_to_week blocks double-apply to week2
        self.env.cr.execute(
            "UPDATE hr_panes_corte SET semana_id = %s WHERE id = %s",
            (week2.id, corte.id),
        )
        corte.invalidate_recordset(["semana_id"])
        with self.assertRaises(UserError):
            corte.action_apply_to_week()
