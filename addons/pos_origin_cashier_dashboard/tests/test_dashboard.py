# -*- coding: utf-8 -*-
from datetime import datetime

import pytz

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPosOriginCashierDashboard(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.employee = cls.env["hr.employee"].create(
            {"name": "Vendedor Dashboard", "company_id": cls.company.id}
        )
        cls.config = cls.env["pos.config"].search(
            [("company_id", "=", cls.company.id)], limit=1
        )
        if not cls.config:
            cls.config = cls.env["pos.config"].create({"name": "Sucursal Dashboard"})

    def test_daily_hours_unique_and_range(self):
        values = {
            "date": "2026-07-10",
            "config_id": self.config.id,
            "employee_id": self.employee.id,
            "manual_hours": 8.0,
        }
        record = self.env["pos.cashier.daily.hours"].create(values)
        self.assertEqual(record.manual_hours, 8.0)
        with self.assertRaises(ValidationError):
            record.manual_hours = 25.0

    def test_dashboard_empty_period_and_timezone_bounds(self):
        model = self.env["pos.cashier.daily.hours"]
        result = model.get_dashboard_data(
            {"date_from": "2099-01-01", "date_to": "2099-01-31"}
        )
        self.assertEqual(result["kpis"]["tickets"], 0)
        self.assertEqual(len(result["hourly"]), 24)
        self.assertFalse(result["kpis"]["sales_per_hour"])
        self.assertFalse(result["kpis"]["tickets_per_hour"])

        start, end, _timezone = model._local_utc_bounds(
            datetime(2026, 7, 1).date(), datetime(2026, 7, 1).date()
        )
        self.assertEqual((end - start).total_seconds(), 24 * 3600)

    def test_manual_hours_drive_productivity(self):
        self.env["pos.cashier.daily.hours"].create(
            {
                "date": "2098-12-01",
                "config_id": self.config.id,
                "employee_id": self.employee.id,
                "manual_hours": 7.5,
            }
        )
        result = self.env["pos.cashier.daily.hours"].get_dashboard_data(
            {"date_from": "2098-12-01", "date_to": "2098-12-01"}
        )
        seller = next(row for row in result["sellers"] if row["id"] == self.employee.id)
        self.assertEqual(seller["manual_hours"], 7.5)
        self.assertFalse(seller["sales_per_hour"])
        self.assertFalse(seller["tickets_per_hour"])

    def test_productivity_hours_use_estimate_as_fallback(self):
        model = self.env["pos.cashier.daily.hours"]
        self.assertEqual(model._select_productivity_hours(8.0, 7.0), (8.0, "declared"))
        self.assertEqual(model._select_productivity_hours(0.0, 7.0), (7.0, "estimated"))
        self.assertEqual(model._select_productivity_hours(0.0, 0.0), (0.0, "none"))

    def test_activity_intervals_split_long_gaps_and_allow_single_sales(self):
        timezone = pytz.timezone("America/Mexico_City")
        activity = [
            timezone.localize(datetime(2026, 6, 1, hour, minute))
            for hour, minute in [
                (8, 0),
                (8, 10),
                (8, 15),
                (8, 17),
                (8, 30),
                (8, 32),
                (8, 41),
                (8, 50),
                (9, 10),
                (9, 15),
                (9, 40),
                (9, 50),
                (11, 10),
                (13, 5),
                (13, 10),
                (13, 15),
            ]
        ]

        hours, blocks = self.env[
            "pos.cashier.daily.hours"
        ]._activity_interval_summary(activity)

        self.assertEqual(blocks, 3)
        self.assertAlmostEqual(hours, 2.75)

    def test_refund_is_deducted_from_original_seller_and_not_counted_as_sale(self):
        returner = self.env["hr.employee"].create(
            {"name": "Cajero que devuelve", "company_id": self.company.id}
        )
        product = self.env["product.product"].create(
            {"name": "Producto devolución dashboard", "available_in_pos": True}
        )
        session = self.env["pos.session"].search(
            [("config_id", "=", self.config.id)], order="id desc", limit=1
        )
        if not session:
            session = self.env["pos.session"].create(
                {"config_id": self.config.id, "user_id": self.env.user.id}
            )
        sale = self.env["pos.order"].create(
            {
                "name": "Venta original dashboard",
                "pos_reference": "Order TEST-SALE",
                "session_id": session.id,
                "company_id": self.company.id,
                "date_order": "2097-07-10 16:00:00",
                "state": "done",
                "origin_cashier_id": self.employee.id,
                "amount_paid": 100.0,
                "amount_return": 0.0,
                "amount_tax": 0.0,
                "amount_total": 100.0,
                "lines": [
                    (
                        0,
                        0,
                        {
                            "name": product.name,
                            "product_id": product.id,
                            "qty": 1.0,
                            "price_unit": 100.0,
                            "price_subtotal": 100.0,
                            "price_subtotal_incl": 100.0,
                        },
                    )
                ],
            }
        )
        refund_values = {
            "session_id": session.id,
            "company_id": self.company.id,
            "date_order": "2097-07-10 17:00:00",
            "origin_cashier_id": returner.id,
            "amount_paid": -100.0,
            "amount_return": 0.0,
            "amount_tax": 0.0,
            "amount_total": -100.0,
            "lines": [
                (
                    0,
                    0,
                    {
                        "name": product.name,
                        "product_id": product.id,
                        "qty": -1.0,
                        "price_unit": 100.0,
                        "price_subtotal": -100.0,
                        "price_subtotal_incl": -100.0,
                        "refunded_orderline_id": sale.lines.id,
                    },
                )
            ],
        }
        refund = self.env["pos.order"].create(
            {
                **refund_values,
                "name": "Devolución final dashboard",
                "pos_reference": "Order TEST-REFUND",
                "state": "done",
            }
        )
        self.env["pos.order"].create(
            {
                **refund_values,
                "name": "Devolución cancelada dashboard",
                "pos_reference": "Order TEST-CANCEL",
                "state": "cancel",
            }
        )

        result = self.env["pos.cashier.daily.hours"].get_dashboard_data(
            {"date_from": "2097-07-10", "date_to": "2097-07-10"}
        )
        seller = next(row for row in result["sellers"] if row["id"] == self.employee.id)
        self.assertEqual(seller["tickets"], 1)
        self.assertEqual(seller["net_sales"], 0.0)
        self.assertNotIn(returner.id, [row["id"] for row in result["sellers"]])
        self.assertEqual(len(result["returns"]), 1)
        self.assertEqual(result["returns"][0]["id"], self.employee.id)
        self.assertEqual(result["returns"][0]["orders"], 1)
        self.assertEqual(result["returns"][0]["units"], 1.0)
        self.assertEqual(result["returns"][0]["amount"], 100.0)
        self.assertEqual(result["returns"][0]["order_ids"], [refund.id])
