# -*- coding: utf-8 -*-

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPosLocalOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.config = cls.env["pos.config"].search([], limit=1)
        if not cls.config:
            raise AssertionError("Se requiere una configuración POS para probar órdenes locales")
        cls.session = cls.config.current_session_id
        if not cls.session:
            cls.session = cls.env["pos.session"].create({
                "config_id": cls.config.id,
                "user_id": cls.env.uid,
            })
        cls.product = cls.env["product.product"].create({
            "name": "Producto QA orden local",
            "available_in_pos": True,
            "list_price": 125.0,
        })
        cls.model = cls.env["pos.local.order"]

    def _payload(self, uid="LOCAL-QA-001", total=125.0, statement_ids=None):
        return {
            "uid": uid,
            "name": "Order " + uid,
            "pos_session_id": self.session.id,
            "sequence_number": 1,
            "date_order": fields.Datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "user_id": self.env.uid,
            "fiscal_position_id": False,
            "pricelist_id": self.config.pricelist_id.id,
            "to_invoice": False,
            "shipping_date": False,
            "amount_total": total,
            "amount_tax": 0.0,
            "amount_paid": 0.0,
            "amount_return": 0.0,
            "partner_id": False,
            "statement_ids": statement_ids or [],
            "lines": [[0, 0, {
                "product_id": self.product.id,
                "qty": 1.0,
                "price_unit": total,
                "price_subtotal": total,
                "price_subtotal_incl": total,
            }]],
        }

    def test_explicit_send_creates_one_draft_and_is_idempotent(self):
        if not self.config.trusted_config_ids:
            self.skipTest("El PDV de pruebas no tiene una Caja Central de confianza")

        payload = self._payload("00472-035-1070")
        local = self.model.save_from_ui(
            self.config.id, self.session.id, payload, False
        )
        payload["local_saved_order_id"] = local["id"]
        payload["local_explicit_send"] = True

        result = self.env["pos.order"].create_from_ui(
            [{"data": payload}], draft=True
        )
        self.assertEqual(len(result), 1)
        pos_order = self.env["pos.order"].browse(result[0]["id"])
        local_record = self.model.browse(local["id"])
        self.assertEqual(pos_order.state, "draft")
        self.assertEqual(pos_order.local_saved_order_id, local_record)
        self.assertTrue(pos_order.local_explicit_send)
        exported = self.env["pos.order"]._export_for_ui(pos_order)
        self.assertTrue(exported["local_explicit_send"])
        self.assertEqual(local_record.state, "sent")
        self.assertEqual(local_record.pos_order_id, pos_order)

        retry = self.env["pos.order"].create_from_ui(
            [{"data": {**payload, "server_id": pos_order.id}}], draft=True
        )
        self.assertEqual(retry[0]["id"], pos_order.id)
        self.assertEqual(
            self.env["pos.order"].search_count([
                ("local_saved_order_id", "=", local_record.id),
            ]),
            1,
        )

    def test_central_checkout_marks_local_order_as_paid(self):
        central_config = self.config.trusted_config_ids[:1]
        central_session = self.env["pos.session"].search([
            ("config_id", "=", central_config.id),
            ("state", "in", ("opened", "opening_control")),
        ], limit=1)
        payment_method = central_config.payment_method_ids[:1]
        if not central_config or not central_session or not payment_method:
            self.skipTest("No hay Caja Central, sesión o método de pago configurado")

        payload = self._payload("00472-035-1071")
        local = self.model.save_from_ui(
            self.config.id, self.session.id, payload, False
        )
        payload["local_saved_order_id"] = local["id"]
        payload["local_explicit_send"] = True
        draft = self.env["pos.order"].create_from_ui(
            [{"data": payload}], draft=True
        )[0]

        central_payload = {
            **payload,
            "pos_session_id": central_session.id,
            "local_draft_revision": draft.get("local_draft_revision", 0),
            "amount_paid": payload["amount_total"],
            "statement_ids": [[0, 0, {
                "name": fields.Datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "amount": payload["amount_total"],
                "payment_method_id": payment_method.id,
            }]],
            "server_id": draft["id"],
        }
        result = self.env["pos.order"].create_from_ui(
            [{"data": central_payload}], draft=False
        )

        self.assertEqual(result[0]["id"], draft["id"])
        local_record = self.model.browse(local["id"])
        self.assertEqual(local_record.state, "paid")

        native_order = self.env["pos.order"].browse(result[0]["id"])
        old_date = fields.Datetime.subtract(fields.Datetime.now(), days=31)
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE pos_local_order SET write_date = %s WHERE id = %s",
            [old_date, local_record.id],
        )
        self.assertEqual(self.model.cron_purge_expired(), 1)
        self.assertFalse(local_record.exists())
        self.assertTrue(native_order.exists())
        self.assertFalse(native_order.local_saved_order_id)

    def test_resend_replaces_lines_and_rejects_stale_checkout(self):
        central = self.config.trusted_config_ids[:1]
        if not central.current_session_id:
            self.skipTest("Hace falta una caja de confianza abierta")
        Order = self.env["pos.order"]
        data = self._payload("00472-035-1072", 600.01)
        saved = self.model.save_from_ui(self.config.id, self.session.id, data)
        data.update(local_saved_order_id=saved["id"], local_explicit_send=True)
        first = Order.create_from_ui([{"data": data}], draft=True)[0]
        order = Order.browse(first["id"])
        stale = Order._export_for_ui(order)
        self.assertIn(saved["id"], [r["id"] for r in self.model.list_for_pos(self.config.id, self.session.id)])
        replacement = self.env["product.product"].create({"name": "Llanta 130/80-17", "available_in_pos": True})
        for product, price in [(replacement, 700.01), (self.product, 700.01)]:
            loaded = self.model.get_for_pos(saved["id"], self.config.id, self.session.id)["order"]
            self.assertEqual(loaded["server_id"], order.id)
            update = self._payload(data["uid"], price)
            update.update(local_saved_order_id=saved["id"], local_explicit_send=True,
                          server_id=order.id, local_draft_revision=loaded["local_draft_revision"])
            update["lines"][0][2]["product_id"] = product.id
            for attempt in range(2):
                result = Order.create_from_ui([{"data": update}], draft=True)
                self.assertEqual(result[0]["id"], order.id)
                self.assertEqual(order.lines.product_id, product)
                self.assertEqual(order.amount_total, price)
                self.assertEqual(order.state, "draft")
            self.assertEqual(Order.search_count([("pos_reference", "=", data["name"])]), 1)
        with self.assertRaises(UserError):
            Order.create_from_ui([{"data": data}], draft=True)
        stale.update(pos_session_id=central.current_session_id.id, server_id=order.id)
        with self.assertRaises(UserError):
            Order.create_from_ui([{"data": stale}], draft=False)
        fresh = Order._export_for_ui(order)
        payment = dict(update, pos_session_id=central.current_session_id.id,
                       local_draft_revision=fresh["local_draft_revision"], amount_paid=700.01,
                       statement_ids=[[0, 0, {"amount": 700.01, "name": fields.Datetime.to_string(fields.Datetime.now()),
                                             "payment_method_id": central.payment_method_ids[0].id}]])
        Order.create_from_ui([{"data": payment}], draft=False)
        self.assertEqual(order.state, "paid")
        with self.assertRaises(UserError):
            Order.create_from_ui([{"data": update}], draft=True)
        with self.assertRaises(UserError):
            self.model.get_for_pos(saved["id"], self.config.id, self.session.id)
        self.assertEqual(order.lines.product_id, self.product)
        self.assertEqual(len(order.payment_ids), 1)

    def test_automatic_sync_of_saved_order_requires_explicit_send(self):
        if not self.config.trusted_config_ids:
            self.skipTest("El PDV de pruebas no tiene una Caja Central de confianza")

        payload = self._payload("LOCAL-QA-AUTO-SYNC")
        local = self.model.save_from_ui(
            self.config.id, self.session.id, payload, False
        )
        payload["local_saved_order_id"] = local["id"]

        with self.assertRaises(UserError):
            self.env["pos.order"].create_from_ui(
                [{"data": payload}], draft=True
            )

        local_record = self.model.browse(local["id"])
        self.assertEqual(local_record.state, "saved")
        self.assertFalse(local_record.pos_order_id)

    def test_save_is_idempotent_and_load_is_scoped_to_config(self):
        first = self.model.save_from_ui(
            self.config.id, self.session.id, self._payload(), False
        )
        second = self.model.save_from_ui(
            self.config.id, self.session.id, self._payload(total=140.0), first["id"]
        )

        self.assertEqual(first["id"], second["id"])
        self.assertEqual(self.model.search_count([
            ("config_id", "=", self.config.id),
            ("source_uid", "=", "LOCAL-QA-001"),
        ]), 1)
        self.assertEqual(second["amount_total"], 140.0)

        loaded = self.model.get_for_pos(first["id"], self.config.id, self.session.id)
        self.assertEqual(loaded["order"]["local_saved_order_id"], first["id"])
        self.assertFalse(loaded["order"].get("server_id"))
        self.assertNotIn("id", loaded["order"])

    def test_save_rejects_payments_before_checkout(self):
        with self.assertRaises(UserError):
            self.model.save_from_ui(
                self.config.id,
                self.session.id,
                self._payload(statement_ids=[[0, 0, {"amount": 10.0}]]),
                False,
            )

    def test_scope_rejects_another_session_or_config(self):
        other_config = self.config.copy({"name": "QA otro PDV orden local"})
        other_session = self.env["pos.session"].create({
            "config_id": other_config.id,
            "user_id": self.env.uid,
        })
        record = self.model.save_from_ui(
            self.config.id, self.session.id, self._payload("LOCAL-QA-SCOPE"), False
        )

        with self.assertRaises(AccessError):
            self.model.get_for_pos(record["id"], other_config.id, other_session.id)
