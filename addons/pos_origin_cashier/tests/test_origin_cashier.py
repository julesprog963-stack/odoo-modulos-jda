# -*- coding: utf-8 -*-
from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestOriginCashierLocking(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.seller_a = cls.env["hr.employee"].create({"name": "Origin Seller A"})
        cls.seller_b = cls.env["hr.employee"].create({"name": "Origin Seller B"})

    def _open_pos_session(self):
        session = self.env["pos.session"].search([("state", "=", "opened")], limit=1)
        if session:
            return session
        config = self.env["pos.config"].search([], limit=1)
        self.assertTrue(config, "A POS configuration is required for origin cashier tests")
        config.open_ui()
        self.assertTrue(config.current_session_id)
        return config.current_session_id

    def _create_order(self, reference, origin):
        session = self._open_pos_session()
        return self.env["pos.order"].create({
            "company_id": session.company_id.id,
            "session_id": session.id,
            "pos_reference": reference,
            "amount_tax": 0.0,
            "amount_total": 0.0,
            "amount_paid": 0.0,
            "amount_return": 0.0,
            "lines": [],
            "origin_cashier_id": origin.id if origin else False,
        })

    def test_synced_draft_origin_cannot_be_replaced(self):
        order = self._create_order("Order ORIGIN-DRAFT-001", self.seller_a)
        self.assertEqual(order.state, "draft")

        order.write({"origin_cashier_id": self.seller_b.id})

        self.assertEqual(order.origin_cashier_id, self.seller_a)

    def test_explicit_resend_replaces_draft_sender(self):
        order = self._create_order("Order ORIGIN-RESEND-001", self.seller_a)

        order.with_context(origin_cashier_explicit_send=True).write(
            {"origin_cashier_id": self.seller_b.id}
        )

        self.assertEqual(order.origin_cashier_id, self.seller_b)

    def test_create_from_ui_resend_updates_same_draft(self):
        order = self._create_order("Order ORIGIN-RESEND-RPC", self.seller_a)
        product = self.env["product.product"].search([("sale_ok", "=", True)], limit=1)
        self.assertTrue(product)
        line = self.env["pos.order.line"].create({
            "order_id": order.id,
            "name": "Origin resend line",
            "product_id": product.id,
            "qty": 1,
            "price_unit": 0,
            "price_subtotal": 0,
            "price_subtotal_incl": 0,
        })
        data = {
            "name": order.pos_reference,
            "server_id": order.id,
            "uid": "ORIGIN-RESEND-RPC",
            "pos_session_id": order.session_id.id,
            "user_id": order.user_id.id,
            "sequence_number": order.sequence_number,
            "partner_id": False,
            "date_order": fields.Datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "fiscal_position_id": False,
            "amount_paid": 0,
            "amount_total": 0,
            "amount_tax": 0,
            "amount_return": 0,
            "statement_ids": [],
            "lines": [[0, 0, {
                "name": line.name,
                "product_id": product.id,
                "qty": 1,
                "price_unit": 0,
                "price_subtotal": 0,
                "price_subtotal_incl": 0,
                "discount": 0,
            }]],
            "origin_cashier_id": self.seller_b.id,
            "origin_cashier_explicit_send": True,
        }

        result = self.env["pos.order"].create_from_ui([{"data": data}], draft=True)

        self.assertEqual(result[0]["id"], order.id)
        self.assertEqual(order.origin_cashier_id, self.seller_b)

        data["origin_cashier_id"] = self.seller_a.id
        data["origin_cashier_explicit_send"] = False
        self.env["pos.order"].create_from_ui([{"data": data}], draft=True)

        self.assertEqual(order.origin_cashier_id, self.seller_b)

    def test_payment_sync_cannot_replace_sender(self):
        order = self._create_order("Order ORIGIN-CENTRAL-001", self.seller_a)

        order.write({"origin_cashier_id": self.seller_b.id})

        self.assertEqual(order.origin_cashier_id, self.seller_a)

    def test_draft_without_sender_can_be_set_once(self):
        order = self._create_order("Order ORIGIN-DRAFT-EMPTY", False)

        order.write({"origin_cashier_id": self.seller_b.id})

        self.assertEqual(order.origin_cashier_id, self.seller_b)

    def test_closed_order_origin_cannot_be_replaced(self):
        order = self._create_order("Order ORIGIN-PAID-001", self.seller_a)
        order.write({"state": "paid"})

        order.with_context(origin_cashier_explicit_send=True).write(
            {"origin_cashier_id": self.seller_b.id}
        )

        self.assertEqual(order.origin_cashier_id, self.seller_a)

    def test_closed_order_without_origin_cannot_be_backfilled(self):
        order = self._create_order("Order ORIGIN-PAID-EMPTY", False)
        order.write({"state": "paid"})

        order.write({"origin_cashier_id": self.seller_b.id})

        self.assertFalse(order.origin_cashier_id)

    def test_origin_cashier_must_belong_to_order_company(self):
        other_company = self.env["res.company"].create({"name": "Origin Other Company"})
        other_seller = self.env["hr.employee"].create(
            {"name": "Other Company Seller", "company_id": other_company.id}
        )
        order = self._create_order("Order ORIGIN-COMPANY-001", self.seller_a)

        with self.assertRaises(ValidationError):
            order.write({"origin_cashier_id": other_seller.id})

    def test_export_for_ui_includes_origin_cashier_name(self):
        order = self._create_order("Order ORIGIN-UI-NAME-001", self.seller_a)

        payload = self.env["pos.order"]._export_for_ui(order)

        self.assertEqual(payload["origin_cashier_id"], self.seller_a.id)
        self.assertEqual(payload["origin_cashier_name"], self.seller_a.display_name)

    def test_mixed_batch_preserves_existing_origin(self):
        draft_order = self._create_order("Order ORIGIN-BATCH-DRAFT", self.seller_a)
        paid_order = self._create_order("Order ORIGIN-BATCH-PAID", self.seller_a)
        paid_order.write({"state": "paid"})

        (draft_order | paid_order).write({"origin_cashier_id": self.seller_b.id})

        self.assertEqual(draft_order.origin_cashier_id, self.seller_a)
        self.assertEqual(paid_order.origin_cashier_id, self.seller_a)
