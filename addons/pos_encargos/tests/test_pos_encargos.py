import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import MagicMock, patch

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged
from odoo.addons.pos_encargos.controllers.whatsapp_webhook import _verify_meta_signature
from odoo.addons.pos_encargos.models.whatsapp_discuss import _whatsapp_plaintext


@tagged("post_install", "-at_install")
class TestPosEncargos(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor = cls.env["res.partner"].create({"name": "Proveedor A", "supplier_rank": 1})
        cls.vendor_b = cls.env["res.partner"].create({"name": "Proveedor B", "supplier_rank": 1})
        cls.encargo = cls.env["pos.encargo"].create({
            "customer_name": "Cliente Multi",
            "customer_phone": "3315724645",
            "initial_advance": 200,
            "line_ids": [
                (
                    0,
                    0,
                    {
                        "supplier_id": cls.vendor.id,
                        "expected_date": fields.Date.today() + timedelta(days=5),
                        "product_name": "Bomba",
                        "motorcycle_model": "FT125",
                        "motorcycle_year": "2020",
                        "barcode": "F052859668",
                        "quantity": 2,
                    },
                ),
                (
                    0,
                    0,
                    {
                        "supplier_id": cls.vendor.id,
                        "expected_date": fields.Date.today() + timedelta(days=8),
                        "product_name": "Filtro",
                        "motorcycle_model": "AT125",
                        "barcode": "F052859669",
                        "quantity": 1,
                    },
                ),
            ],
        })
        cls.line_a, cls.line_b = cls.encargo.line_ids
        cls.encargo.register_pos_transaction(200, "payment", operation_uid="initial-payment")
        cls.picking_type = cls.env["stock.picking.type"].search([("code", "=", "incoming")], limit=1)

    def test_receipt_onchange_virtual_balance(self):
        self.line_a.final_price = 250
        picking = self._picking()
        spec = {"origin": {}, "encargo_history_line_ids": {"fields": {"amount_due": {}}}}
        picking.onchange(
            {"origin": "QA", "encargo_history_line_ids": [(6, 0, [self.line_a.id])]},
            ["origin"], spec,
        )
        virtual = self.line_a.new({"encargo_id": self.encargo.id, "final_price": 280}, origin=self.line_a)
        virtual.invalidate_recordset(["amount_paid", "amount_due", "refundable_amount"])
        self.assertEqual(virtual.amount_due, 80)
        self.assertEqual(virtual.amount_paid, 200)
        self.assertEqual(virtual.refundable_amount, 200)
        self.assertEqual(self.line_a.amount_due, 50)

    def test_virtual_direct_payment(self):
        self.line_a.final_price = 250
        self.line_b.final_price = 100
        self.encargo.register_pos_transaction(30, "payment", line_id=self.line_b.id)
        virtual = self.line_b.new({"final_price": 110}, origin=self.line_b)
        self.assertEqual(virtual.amount_due, 80)
        self.assertEqual(virtual.amount_paid, 30)
        self.assertEqual(self.line_a.amount_due, 50)

    def _picking(self, vendor=None):
        return self.env["stock.picking"].create({
            "picking_type_id": self.picking_type.id,
            "location_id": self.env.ref("stock.stock_location_suppliers").id,
            "location_dest_id": (
                self.picking_type.default_location_dest_id or self.env.ref("stock.stock_location_stock")
            ).id,
            "partner_id": (vendor or self.vendor).id,
        })

    def test_whatsapp_plaintext_compatible_links(self):
        url = "https://example.org/pieza?a=1&b=2"
        escaped = url.replace("&", "&amp;")
        self.assertEqual(_whatsapp_plaintext(f'<p><a href="{escaped}">{escaped}</a></p>'), url)
        self.assertEqual(_whatsapp_plaintext(f'<a href="{escaped}">Ficha</a>'), f"Ficha {url}")
        self.assertEqual(_whatsapp_plaintext("<p>¡Sí!<br/>Está lista.</p>"), "¡Sí!\nEstá lista.")
        self.assertEqual(_whatsapp_plaintext('<img src="data:image/png;base64,AAAA"/>'), "")
        self.assertEqual(_whatsapp_plaintext("<p><br/></p>"), "")
        self.assertEqual(_whatsapp_plaintext(None), "")

    def test_whatsapp_discuss_reuses_chat_and_sends_reply(self):
        config = self.env["ir.config_parameter"].sudo()
        config.set_param("pos_encargos.whatsapp_mode", "webhook_auto")
        config.set_param("pos_encargos.whatsapp_webhook_url", "http://127.0.0.1:8078/send")
        config.set_param("pos_encargos.whatsapp_api_token", "test-token")
        line = self.line_a
        line._handle_qr_bridge_reply({
            "line_id": line.id, "action_key": "talk_sales", "sender": "5213315724645",
            "message_id": "discuss-request", "text_body": "0",
        })
        line._handle_qr_bridge_reply({
            "line_id": line.id, "sender": "523315724645",
            "message_id": "discuss-followup", "text_body": "¿A qué hora cierran?",
        })
        logs = line.whatsapp_log_ids.filtered(lambda log: log.direction == "inbound")
        self.assertEqual(len(logs), 2)
        channel = logs[0]._wa_find_channel()
        self.assertTrue(channel)
        self.assertEqual(logs[1]._wa_find_channel(), channel)
        self.assertEqual(logs[0].action_open_whatsapp_conversation()["params"]["active_id"],
                         f"discuss.channel_{channel.id}")
        self.assertEqual(set(logs.mapped("wa_discuss_message_id.res_id")), {channel.id})

        response = MagicMock(status_code=200, text='{"ok": true}')
        response.json.return_value = {"ok": True, "message": "Cerramos a las seis."}
        with patch("odoo.addons.pos_encargos.models.pos_encargo.requests.post", return_value=response) as post:
            message = channel.with_env(self.env).message_post(body="Cerramos a las seis.", message_type="comment")
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["json"]["outcome_context"], "seller_reply")
        self.assertEqual(post.call_args.kwargs["json"]["message"], "Cerramos a las seis.")
        self.assertEqual(set(logs.mapped("attention_state")), {"done"})
        self.assertEqual(line.whatsapp_log_ids.filtered(
            lambda log: log.outcome_context == "seller_reply").wa_discuss_message_id, message)

    def _receipt(self, line, outcome, quantity=0, price=0, note=False, uid=False):
        receipt = self.env["pos.encargo.receipt"].create({
            "encargo_id": self.encargo.id,
            "line_id": line.id,
            "picking_id": self._picking().id,
            "outcome": outcome,
            "quantity": quantity,
            "final_price": price,
            "note": note,
            "operation_uid": uid or f"receipt-{line.id}-{outcome}-{quantity}",
        })
        receipt.action_apply()
        return receipt

    def test_multiline_advance_allocation_and_cancel_credit_release(self):
        self.assertEqual(len(self.encargo.line_ids), 2)
        self.line_a.final_price = 300
        self.line_b.final_price = 100
        self.assertEqual(self.line_a.amount_paid, 200)
        self.assertEqual(self.line_a.amount_due, 100)
        self.assertEqual(self.line_b.amount_paid, 0)
        self.encargo.register_pos_transaction(100, "payment", line_id=self.line_a.id, operation_uid="line-payment")
        self.assertEqual(self.line_a.amount_due, 0)

        # Cancelling line_a without refund frees its paid credit toward line_b and available_credit.
        self.line_a.action_cancel()
        self.assertEqual(self.line_b.amount_paid, 100)
        self.assertEqual(self.line_b.amount_due, 0)
        self.assertEqual(self.encargo.available_credit, 200)

    def test_folio_payment_before_prices_and_refund_on_missing_line(self):
        pending = self.env["pos.encargo"].create({
            "customer_name": "Cliente anticipado",
            "customer_phone": "5550000000",
            "initial_advance": 500,
            "line_ids": [
                (
                    0,
                    0,
                    {
                        "supplier_id": self.vendor.id,
                        "expected_date": fields.Date.today() + timedelta(days=5),
                        "product_name": "Pieza sin precio",
                        "motorcycle_model": "Moto X",
                        "barcode": "COD-999",
                        "quantity": 1,
                    },
                )
            ],
        })
        payment = pending.register_pos_transaction(500, "payment", operation_uid="pending-folio-payment")
        self.assertFalse(payment.line_id)
        self.assertEqual(pending.amount_paid, 500)
        self.assertEqual(pending.available_credit, 500)
        line = pending.line_ids
        self.assertEqual(line.refundable_amount, 500)

        # Line did not arrive -> move to refund and refund against folio credit.
        line.write({"state": "not_received"})
        line.action_missing_mark_refund()
        self.assertEqual(line.state, "refund")
        pending.register_pos_transaction(
            500,
            "refund",
            line_id=line.id,
            reason="No llegó la pieza",
            cancel_on_refund=True,
            operation_uid="refund-missing-line",
        )
        self.assertEqual(pending.amount_paid, 0)
        self.assertEqual(line.state, "cancelled")

    def test_pos_create_requires_barcode_and_negative_order_compatible_with_voucher(self):
        pos_config = self.env["pos.config"].search([], limit=1)
        if not pos_config:
            self.skipTest("No pos.config available")
        product = pos_config.encargo_payment_product_id or self.env.ref("pos_encargos.product_encargo_payment")
        session = self.env["pos.session"].search([("config_id", "=", pos_config.id), ("state", "=", "opened")], limit=1)
        if not session:
            session = self.env["pos.session"].create({"config_id": pos_config.id, "user_id": self.env.uid})

        bad_order = self.env["pos.order"].create({
            "session_id": session.id,
            "config_id": pos_config.id,
            "amount_total": 100.0,
            "amount_paid": 100.0,
            "amount_return": 0.0,
            "amount_tax": 0.0,
            "lines": [(0, 0, {"product_id": product.id, "qty": 1, "price_unit": 100.0, "price_subtotal": 100.0, "price_subtotal_incl": 100.0})],
        })
        with self.assertRaises(UserError):
            bad_order._create_encargo_from_paid_order({
                "customer_name": "Sin Codigo",
                "customer_phone": "3311112222",
                "amount": 100.0,
                "lines": [{
                    "supplier_id": self.vendor.id,
                    "product_name": "Espejo",
                    "motorcycle_model": "FT125",
                    "barcode": "",
                    "quantity": 1,
                }],
            })

        refund_order = self.env["pos.order"].create({
            "session_id": session.id,
            "config_id": pos_config.id,
            "amount_total": -150.0,
            "amount_paid": -150.0,
            "amount_return": 0.0,
            "amount_tax": 0.0,
            "lines": [(0, 0, {"product_id": product.id, "qty": 1, "price_unit": -150.0, "price_subtotal": -150.0, "price_subtotal_incl": -150.0})],
        })
        if "pos.refund.voucher" in self.env:
            self.assertTrue(self.env["pos.refund.voucher"]._has_negative_line(refund_order))

    def test_purchase_cross_vendor_unlink_and_cancel_reverts_line(self):
        order = self.env["purchase.order"].create({"partner_id": self.vendor.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": order.id,
            "line_ids": [(6, 0, self.line_a.ids)],
        }).action_insert()
        self.assertEqual(self.line_a.state, "purchased")
        self.assertEqual(self.line_a.purchase_order_id, order)

        # Removing the note from draft PO reverts line to pending.
        note_line = order.order_line.filtered(lambda l: l.encargo_line_id == self.line_a)
        note_line.unlink()
        self.assertEqual(self.line_a.state, "pending")
        self.assertFalse(self.line_a.purchase_order_id)

        # Insert into vendor_b (cross-supplier scenario: e.g. Italika -> Refacom).
        order_b = self.env["purchase.order"].create({"partner_id": self.vendor_b.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": order_b.id,
            "include_other_suppliers": True,
            "line_ids": [(6, 0, self.line_a.ids)],
        }).action_insert()
        self.assertEqual(self.line_a.supplier_id, self.vendor_b)
        self.assertEqual(self.line_a.state, "purchased")
        order_b.button_confirm()
        picking = order_b.encargo_receipt_picking_ids
        self.assertEqual(picking.encargo_pending_receipt_count, 1)

        # Cancelling confirmed PO reverts line and cancels administrative receipt.
        order_b.button_cancel()
        self.assertEqual(picking.encargo_receipt_status, "cancelled")
        self.assertEqual(self.line_a.state, "pending")
        self.assertFalse(self.line_a.purchase_order_id)

    def test_receive_wizard_complete_partial_missing_and_followup_states(self):
        order = self.env["purchase.order"].create({"partner_id": self.vendor.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": order.id,
            "line_ids": [(6, 0, (self.line_a | self.line_b).ids)],
        }).action_insert()
        order.button_confirm()
        picking = order.encargo_receipt_picking_ids
        self.assertEqual(picking.encargo_pending_receipt_count, 2)

        wiz = self.env["pos.encargo.receive.wizard"].with_context(
            default_picking_id=picking.id
        ).create({})
        self.assertEqual(len(wiz.line_ids), 2)
        wiz_a = wiz.line_ids.filtered(lambda l: l.encargo_line_id == self.line_a)
        wiz_b = wiz.line_ids.filtered(lambda l: l.encargo_line_id == self.line_b)

        # Exceeding remaining quantity must fail validation.
        wiz_a.write({"quantity_received_now": 3, "unit_price": 150})
        with self.assertRaises(ValidationError):
            wiz.action_validate_receipt()

        # Verify automatic calculation of final_price and outcome from quantity_received_now + unit_price.
        wiz_a.write({"quantity_received_now": 1, "unit_price": 150})
        wiz_b.write({"quantity_received_now": 1, "unit_price": 50})
        self.assertEqual(wiz_a.outcome, "partial")
        self.assertEqual(wiz_a.final_price, 150)
        self.assertEqual(wiz_b.outcome, "complete")
        self.assertEqual(wiz_b.final_price, 50)
        wiz.action_validate_receipt()

        self.assertEqual(picking.encargo_receipt_status, "done")
        self.assertEqual(picking.encargo_pending_receipt_count, 0)
        self.assertEqual(self.line_a.state, "partial")
        self.assertEqual(self.line_b.state, "received")
        self.assertTrue(self.line_b.received_date)

        # Follow-up transitions: Llamado -> Mensaje -> Indefinido, and still deliverable in POS!
        self.line_b.action_mark_called()
        self.assertEqual(self.line_b.state, "called")
        self.line_b.action_mark_message()
        self.assertEqual(self.line_b.state, "message")
        self.line_b.action_mark_undefined()
        self.assertEqual(self.line_b.state, "undefined")

        self.env["pos.encargo"].pos_deliver_line(self.line_b.id, operation_uid="deliver-from-undefined")
        self.assertEqual(self.line_b.state, "delivered")

        # Partial decision: reorder remaining OR close with received.
        self.line_a.action_mark_called()
        self.line_a.action_partial_reorder_remaining()
        self.assertEqual(self.line_a.state, "partial_reorder")
        self.assertTrue(self.line_a.needs_reorder)

        self.line_a.action_partial_close_as_final()
        self.assertEqual(self.line_a.quantity, 1)
        self.assertEqual(self.line_a.state, "received")
        self.assertFalse(self.line_a.needs_reorder)

    def test_missing_flow_reorder_vs_refund(self):
        self._receipt(self.line_a, "missing", note="No vino en caja")
        self.assertEqual(self.line_a.state, "not_received")
        self.assertFalse(self.line_a.needs_reorder)
        self.line_a.action_mark_called()
        self.line_a.action_missing_reorder()
        self.assertEqual(self.line_a.state, "not_received_reorder")
        self.assertTrue(self.line_a.needs_reorder)

        self._receipt(self.line_b, "missing")
        self.line_b.action_mark_called()
        self.line_b.action_mark_message()
        self.line_b.action_missing_mark_refund()
        self.assertEqual(self.line_b.state, "refund")
        self.assertFalse(self.line_b.needs_reorder)

    def test_zpl_wizard_and_report_output(self):
        self._receipt(self.line_a, "accepted", quantity=2, price=200)
        wiz = self.env["pos.encargo.zpl.wizard"].with_context(
            default_line_ids=self.line_a.ids
        ).create({})
        self.assertEqual(len(wiz.line_ids), 1)
        self.assertEqual(wiz.line_ids.copies, 2)

        report = self.env.ref("pos_encargos.action_report_encargo_labels_zpl")
        zpl_bytes, _ext = report._render_qweb_text(report.report_name, wiz.ids)
        zpl_text = zpl_bytes.decode("utf-8")
        # 2 pairs = 4 ZPL labels (^XA ... ^XZ)
        self.assertEqual(zpl_text.count("^XA"), 4)
        self.assertEqual(zpl_text.count("^XZ"), 4)
        self.assertIn("^PW400", zpl_text)
        self.assertIn("^LL200", zpl_text)
        self.assertIn("Cliente Multi", zpl_text)
        self.assertIn("3315724645", zpl_text)
        self.assertIn(f"ID Pedido: {self.encargo.name}", zpl_text)
        self.assertIn("Recibido:", zpl_text)

    def test_delivery_and_refund_idempotency_and_overdue(self):
        self._receipt(self.line_a, "accepted", quantity=2, price=200)
        self.env["pos.encargo"].pos_deliver_all(self.encargo.id, operation_uid="deliver-all")
        self.env["pos.encargo"].pos_deliver_all(self.encargo.id, operation_uid="deliver-all")
        self.assertEqual(self.line_a.quantity_delivered, 2)
        self.assertEqual(len(self.line_a.delivery_ids), 1)

        with self.assertRaises(UserError):
            self.encargo.register_pos_transaction(50, "refund", operation_uid="refund-no-reason")
        first = self.encargo.register_pos_transaction(50, "refund", operation_uid="refund-ok", reason="Cliente")
        second = self.encargo.register_pos_transaction(50, "refund", operation_uid="refund-ok", reason="Cliente")
        self.assertEqual(first, second)

        self.line_b.expected_date = fields.Date.today() - timedelta(days=1)
        self.assertTrue(self.encargo.is_overdue)

    def test_multiple_supplier_locations_and_pos_list(self):
        self.vendor.pos_encargo_multi_location = True
        guadalajara = self.env["pos.encargo.supplier.location"].create({
            "supplier_id": self.vendor.id,
            "name": "Guadalajara",
        })
        cdmx = self.env["pos.encargo.supplier.location"].create({
            "supplier_id": self.vendor.id,
            "name": "CDMX",
        })
        with self.assertRaises(ValidationError):
            self.env["pos.encargo"].create({
                "customer_name": "Sin ubicación",
                "customer_phone": "5550000001",
                "line_ids": [(0, 0, {
                    "supplier_id": self.vendor.id,
                    "expected_date": fields.Date.today(),
                    "product_name": "Pieza sin ubicacion",
                    "motorcycle_model": "Moto",
                    "barcode": "C1",
                })],
            })

        located = self.env["pos.encargo"].create({
            "customer_name": "Con ubicación",
            "customer_phone": "5550000002",
            "line_ids": [(0, 0, {
                "supplier_id": self.vendor.id,
                "supplier_location_id": guadalajara.id,
                "expected_date": fields.Date.today(),
                "product_name": "Pieza GDL",
                "motorcycle_model": "Moto",
                "barcode": "C2",
            })],
        }).line_ids
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "encargo_supplier_location_id": guadalajara.id,
        })
        defaults = self.env["pos.encargo.purchase.wizard"].with_context(
            default_purchase_order_id=order.id
        ).default_get(["purchase_order_id", "line_ids"])
        self.assertIn(located.id, defaults["line_ids"][0][2])

        other_order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "encargo_supplier_location_id": cdmx.id,
        })
        other_defaults = self.env["pos.encargo.purchase.wizard"].with_context(
            default_purchase_order_id=other_order.id
        ).default_get(["purchase_order_id", "line_ids"])
        self.assertNotIn(located.id, other_defaults["line_ids"][0][2])
        suppliers = self.env["pos.encargo"].pos_list_suppliers()
        supplier_data = next(item for item in suppliers if item["id"] == self.vendor.id)
        self.assertTrue(supplier_data["multi_location"])
        self.assertEqual({item["name"] for item in supplier_data["locations"]}, {"Guadalajara", "CDMX"})

    def test_line_default_get_inherits_previous_line(self):
        defaults = self.env["pos.encargo.line"].with_context(
            default_encargo_id=self.encargo.id
        ).default_get(["supplier_id", "expected_date", "motorcycle_model", "motorcycle_year"])
        self.assertEqual(defaults["supplier_id"], self.line_b.supplier_id.id)
        self.assertEqual(defaults["expected_date"], self.line_b.expected_date)
        self.assertEqual(defaults["motorcycle_model"], self.line_b.motorcycle_model)

    def test_add_lines_to_open_folio_direct_and_with_pos_order(self):
        # 1. Direct addition without extra advance
        res = self.env["pos.encargo"].pos_add_lines(self.encargo.id, [{
            "supplier_id": self.vendor.id,
            "product_name": "Espejo retrovisor",
            "motorcycle_model": "FT125",
            "motorcycle_year": "2022",
            "barcode": "ESP-001",
            "quantity": 1,
        }])
        self.assertEqual(len(self.encargo.line_ids), 3)
        self.assertEqual(len(res["lines"]), 3)

        # 2. Addition via paid POS order (action="add_lines") with additional advance + idempotency
        pos_config = self.env["pos.config"].search([], limit=1)
        if not pos_config:
            self.skipTest("No pos.config available")
        product = pos_config.encargo_payment_product_id or self.env.ref("pos_encargos.product_encargo_payment")
        session = self.env["pos.session"].search([("config_id", "=", pos_config.id), ("state", "=", "opened")], limit=1)
        if not session:
            session = self.env["pos.session"].create({"config_id": pos_config.id, "user_id": self.env.uid})
        add_order = self.env["pos.order"].create({
            "session_id": session.id,
            "config_id": pos_config.id,
            "amount_total": 150.0,
            "amount_paid": 150.0,
            "amount_return": 0.0,
            "amount_tax": 0.0,
            "lines": [(0, 0, {"product_id": product.id, "qty": 1, "price_unit": 150.0, "price_subtotal": 150.0, "price_subtotal_incl": 150.0})],
        })
        payload = {
            "action": "add_lines",
            "encargo_id": self.encargo.id,
            "amount": 150.0,
            "operation_uid": "add-lines-op-1",
            "lines": [{
                "supplier_id": self.vendor.id,
                "product_name": "Chicote clutch",
                "motorcycle_model": "FT125",
                "barcode": "CHI-002",
                "quantity": 2,
            }],
        }
        add_order._apply_encargo_operation_from_paid_order(payload)
        add_order._apply_encargo_operation_from_paid_order(payload)
        self.assertEqual(len(self.encargo.line_ids), 4)
        self.assertEqual(self.encargo.amount_paid, 350.0)
        self.assertEqual(add_order.pos_encargo_id, self.encargo)

    def test_client_rejected_received_piece_refund_and_no_refund_even_for_pos_user(self):
        self._receipt(self.line_a, "accepted", quantity=2, price=180)
        self._receipt(self.line_b, "accepted", quantity=1, price=100)

        # Create regular POS user without manager group to verify cashier can finalize rejection/refund.
        internal_group = self.env.ref("base.group_user")
        pos_group = self.env.ref("point_of_sale.group_pos_user")
        cashier = self.env["res.users"].create({
            "name": "Cajero Encargos",
            "login": "cajero_encargos_test",
            "email": "cajero_encargos_test@example.com",
            "groups_id": [(6, 0, [internal_group.id, pos_group.id])],
        })

        # Option A: Retain advance (no refund)
        self.env["pos.encargo"].with_user(cashier).pos_reject_line_no_refund(
            self.line_b.id, note="Cliente ya no quiso filtro"
        )
        self.assertEqual(self.line_b.state, "cancelled")
        self.assertEqual(self.line_b.cancel_reason, "client_rejected")
        self.assertTrue(self.line_b.in_store_stock_flag)
        self.assertEqual(self.encargo.amount_paid, 200)

        # Option B: Mark for refund -> Cashier validates POS refund (cash/vale)
        self.line_a.with_user(cashier).action_mark_client_rejected_refund()
        self.assertEqual(self.line_a.state, "refund")
        self.assertTrue(self.line_a.in_store_stock_flag)
        self.encargo.with_user(cashier).register_pos_transaction(
            180,
            "refund",
            cancel_on_refund=True,
            line_id=self.line_a.id,
            reason="Cliente ya no la quiere",
            cancel_reason="client_rejected",
            in_store_stock=True,
            allow_received_cancel=True,
            operation_uid="cashier-reject-refund",
        )
        self.assertEqual(self.line_a.state, "cancelled")
        self.assertEqual(self.line_a.cancel_reason, "client_rejected")
        self.assertTrue(self.line_a.in_store_stock_flag)
        self.assertEqual(self.encargo.amount_paid, 20)

    def test_pickup_alert_days_90_settings_and_release_expired(self):
        self.assertEqual(self.env["pos.encargo"]._get_pickup_alert_days(), 90)
        self._receipt(self.line_a, "accepted", quantity=2, price=200)
        self.line_a.ready_since = fields.Datetime.now() - timedelta(days=95)
        self.env["pos.encargo"].cron_refresh_alerts()
        self.assertTrue(self.line_a.pickup_overdue)
        self.assertTrue(self.encargo.pickup_overdue)
        self.assertGreaterEqual(self.line_a.days_since_ready, 95)

        expired = self.env["pos.encargo"].pos_search_encargos("", "expired")
        self.assertIn(self.encargo.id, [item["id"] for item in expired])

        # Changing settings threshold recomputes immediately
        settings = self.env["res.config.settings"].create({"encargo_pickup_alert_days": 120})
        settings.set_values()
        self.assertFalse(self.line_a.pickup_overdue)

        # Lower threshold back and release expired item
        settings2 = self.env["res.config.settings"].create({"encargo_pickup_alert_days": 30})
        settings2.set_values()
        self.assertTrue(self.line_a.pickup_overdue)
        self.encargo.action_release_expired()
        self.assertEqual(self.line_a.state, "cancelled")
        self.assertEqual(self.line_a.cancel_reason, "pickup_expired")
        self.assertTrue(self.line_a.in_store_stock_flag)

    def test_receipt_barcode_and_scanner_search_normalization(self):
        # Verify create_from_ui @api.model contract preserved (required by pos_vales_de_devolucion)
        method = type(self.env["pos.order"]).create_from_ui
        self.assertEqual(getattr(method, "_api", None), "model")
        self.assertEqual(self.env["pos.order"].create_from_ui([], draft=True), [])

        pos_config = self.env["pos.config"].search([], limit=1)
        if not pos_config:
            self.skipTest("No pos.config available")
        product = pos_config.encargo_payment_product_id or self.env.ref("pos_encargos.product_encargo_payment")
        session = self.env["pos.session"].search([("config_id", "=", pos_config.id), ("state", "=", "opened")], limit=1)
        if not session:
            session = self.env["pos.session"].create({"config_id": pos_config.id, "user_id": self.env.uid})

        order = self.env["pos.order"].create({
            "pos_reference": "Order 00001-001-0001",
            "session_id": session.id,
            "config_id": pos_config.id,
            "pos_encargo_id": self.encargo.id,
            "amount_total": 100.0,
            "amount_paid": 100.0,
            "amount_return": 0.0,
            "amount_tax": 0.0,
            "lines": [(0, 0, {"product_id": product.id, "qty": 1, "price_unit": 100.0, "price_subtotal": 100.0, "price_subtotal_incl": 100.0})],
        })
        receipt = order._get_encargo_receipt_data()
        self.assertEqual(receipt["folio"], self.encargo.name)
        self.assertTrue(receipt["barcode_url"].startswith("data:image/svg+xml;base64,"))
        exported = order._export_for_ui(order)
        self.assertEqual(exported["pos_encargo_receipt"]["folio"], self.encargo.name)

        # Scanner may send hyphens or apostrophes on ES/LATAM keyboard layouts instead of '/'
        scanned_hyphen = self.encargo.name.replace("/", "-")
        scanned_apos = self.encargo.name.replace("/", "'")
        self.assertEqual(self.env["pos.encargo"].pos_search_encargos(scanned_hyphen)[0]["id"], self.encargo.id)
        self.assertEqual(self.env["pos.encargo"].pos_search_encargos(scanned_apos)[0]["id"], self.encargo.id)

    def test_third_party_pickup_and_phone_update(self):
        self._receipt(self.line_a, "accepted", quantity=2, price=200)
        self.env["pos.encargo"].pos_update_phone(self.encargo.id, "3319998877")
        self.assertEqual(self.encargo.customer_phone, "3319998877")
        self.env["pos.encargo"].pos_deliver_line(
            self.line_a.id,
            operation_uid="deliver-third-party",
            picked_up_by="Luis Mecánico",
            note="Mostró foto del ticket",
        )
        delivery = self.line_a.delivery_ids[:1]
        self.assertEqual(delivery.picked_up_by, "Luis Mecánico")
        self.assertEqual(delivery.note, "Mostró foto del ticket")

    def test_wrong_item_and_supplier_return_in_wizard_and_post_receipt(self):
        # Case 1: Marked Equiv./Dañada directly in ReceiveEncargoWizard
        order = self.env["purchase.order"].create({"partner_id": self.vendor.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": order.id,
            "line_ids": [(6, 0, self.line_a.ids)],
        }).action_insert()
        order.button_confirm()
        picking = order.encargo_receipt_picking_ids

        wiz = self.env["pos.encargo.receive.wizard"].with_context(
            default_picking_id=picking.id
        ).create({})
        wiz_line = wiz.line_ids
        wiz_line.is_wrong_item = True
        wiz_line._onchange_is_wrong_item()
        wiz_line.note = "Llegó medida incorrecta"
        self.assertEqual(wiz_line.outcome, "wrong_item")
        wiz.action_validate_receipt()

        self.assertEqual(self.line_a.state, "not_received")
        self.assertTrue(self.line_a.needs_reorder)
        self.assertTrue(self.line_a.supplier_return_pending)
        self.assertEqual(self.line_a.receipt_outcome_context, "wrong_item")
        self.assertEqual(self.line_a.supplier_issue_note, "Llegó medida incorrecta")

        self.line_a.action_resolve_supplier_return()
        self.assertFalse(self.line_a.supplier_return_pending)

        # Case 2: Marked post-receipt via wrong-item wizard
        self._receipt(self.line_b, "accepted", quantity=1, price=150)
        self.assertEqual(self.line_b.state, "received")
        wrong_wiz = self.env["pos.encargo.wrong.item.wizard"].create({
            "line_id": self.line_b.id,
            "note": "Carcasa fisurada al abrir bolsa",
        })
        wrong_wiz.action_confirm()
        self.assertEqual(self.line_b.quantity_received, 0.0)
        self.assertEqual(self.line_b.final_price, 0.0)
        self.assertEqual(self.line_b.state, "not_received")
        self.assertTrue(self.line_b.needs_reorder)
        self.assertTrue(self.line_b.supplier_return_pending)

    def test_shelf_location_and_whatsapp_prefilled_urls(self):
        # Missing state URL
        self.assertIn("https://wa.me/523315724645?text=", self.line_a.whatsapp_url)
        self.assertIn(self.encargo.name, self.line_a.whatsapp_url.replace("%2F", "/"))

        # Complete receipt with shelf_location via wizard
        order = self.env["purchase.order"].create({"partner_id": self.vendor.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": order.id,
            "line_ids": [(6, 0, self.line_a.ids)],
        }).action_insert()
        order.button_confirm()
        picking = order.encargo_receipt_picking_ids
        wiz = self.env["pos.encargo.receive.wizard"].with_context(
            default_picking_id=picking.id
        ).create({})
        wiz.line_ids.write({
            "quantity_received_now": 2,
            "unit_price": 150,
            "shelf_location": "Estante E-3",
        })
        wiz.action_validate_receipt()

        self.assertEqual(self.line_a.shelf_location, "Estante E-3")
        exported_line = self.line_a._export_for_pos()
        self.assertEqual(exported_line["shelf_location"], "Estante E-3")
        self.assertIn("listo%20para%20recoger", self.line_a.whatsapp_url)

        # Search by shelf location works in POS
        found = self.env["pos.encargo"].pos_search_encargos("Estante E-3")
        self.assertEqual(found[0]["id"], self.encargo.id)

    def _create_multi_unit_folio_and_picking(self, qty=5):
        encargo = self.env["pos.encargo"].create({
            "customer_name": "Cliente Guiado",
            "customer_phone": "3318887766",
            "initial_advance": 500,
            "line_ids": [
                (
                    0,
                    0,
                    {
                        "supplier_id": self.vendor.id,
                        "expected_date": fields.Date.today() + timedelta(days=5),
                        "product_name": "Balatas Delanteras",
                        "motorcycle_model": "FT150",
                        "barcode": "BAL-555",
                        "quantity": qty,
                    },
                )
            ],
        })
        encargo.register_pos_transaction(500, "payment", operation_uid=f"pay-{encargo.id}")
        line = encargo.line_ids
        po = self.env["purchase.order"].create({"partner_id": self.vendor.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": po.id,
            "line_ids": [(6, 0, line.ids)],
        }).action_insert()
        po.button_confirm()
        picking = po.encargo_receipt_picking_ids[:1]
        return encargo, line, po, picking

    def test_guided_kanban_complete_5_of_5_informed_and_whatsapp(self):
        encargo, line, _po, picking = self._create_multi_unit_folio_and_picking(qty=5)

        # 1. StockPicking button opens the Kanban reception view
        action = picking.action_open_encargo_receipt()
        self.assertEqual(action["res_model"], "pos.encargo.line")
        kanban_ref = self.env.ref("pos_encargos.view_pos_encargo_line_receipt_kanban").id
        self.assertIn((kanban_ref, "kanban"), action["views"])

        # 2. Clicking card opens single-piece capture wizard
        piece_action = line.with_context(encargo_receipt_picking_id=picking.id).action_open_receive_or_followup_wizard()
        self.assertEqual(piece_action["res_model"], "pos.encargo.receive.piece.wizard")
        piece_wiz = self.env["pos.encargo.receive.piece.wizard"].with_context(**piece_action["context"]).create({
            "quantity_received_now": 5,
            "unit_price": 100.0,
            "shelf_location": "Estante A-1",
        })
        contact_action = piece_wiz.action_validate_piece()
        self.assertEqual(line.state, "received")
        self.assertEqual(picking.encargo_receipt_status, "done")
        self.assertEqual(contact_action["res_model"], "pos.encargo.contact.wizard")
        self.assertEqual(contact_action["context"]["default_outcome_case"], "complete")

        # 3. Complete prompt mentions customer, phone, and 5 de 5; Contestó -> Recibido Enterado
        contact_wiz = self.env["pos.encargo.contact.wizard"].with_context(**contact_action["context"]).create({})
        self.assertIn("Cliente Guiado", contact_wiz.instruction_message)
        self.assertIn("3318887766", contact_wiz.instruction_message)
        self.assertIn("5 de 5", contact_wiz.instruction_message)
        self.assertIn("listo para recoger", contact_wiz.whatsapp_message)

        answered_act = contact_wiz.action_customer_answered()
        self.assertEqual(answered_act["tag"], "display_notification")
        self.assertEqual(line.state, "received_informed")
        self.assertEqual(encargo.state, "received_informed")
        self.assertTrue(line._export_for_pos()["can_deliver"])

        # 4. Mensaje in manual_wa_me logs fallback_manual, sets received_message, returns wa.me act_url with close=True
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", "manual_wa_me")
        encargo2, line2, _po2, picking2 = self._create_multi_unit_folio_and_picking(qty=5)
        piece_wiz2 = self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking2.id,
            "line_id": line2.id,
            "quantity_received_now": 5,
            "unit_price": 100.0,
        })
        c_act2 = piece_wiz2.action_validate_piece()
        c_wiz2 = self.env["pos.encargo.contact.wizard"].with_context(**c_act2["context"]).create({})
        self.assertEqual(c_wiz2.contact_step, "ask_call")
        no_ans_act = c_wiz2.action_customer_no_answer()
        self.assertEqual(c_wiz2.contact_step, "send_message")
        self.assertEqual(no_ans_act["res_id"], c_wiz2.id)
        c_wiz2.action_back_to_call_step()
        self.assertEqual(c_wiz2.contact_step, "ask_call")
        c_wiz2.action_customer_no_answer()
        wa_act = c_wiz2.action_send_whatsapp_message()
        self.assertEqual(wa_act["type"], "ir.actions.act_url")
        self.assertTrue(wa_act.get("close"))
        self.assertIn("https://wa.me/523318887766?text=", wa_act["url"])
        self.assertEqual(line2.state, "received_message")
        self.assertEqual(encargo2.state, "received_message")
        self.assertEqual(line2.whatsapp_log_ids[:1].status, "fallback_manual")

        # 5. Webhook auto success & failure fallback (mocked requests.post)
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", "webhook_auto")
        ICP.set_param("pos_encargos.whatsapp_webhook_url", "https://webhook.test.local/wa")
        ICP.set_param("pos_encargos.whatsapp_api_token", "secret-token")

        mock_ok = MagicMock(status_code=200, text='{"ok": true}')
        with patch("odoo.addons.pos_encargos.models.pos_encargo.requests.post", return_value=mock_ok) as post_mock:
            api_act = c_wiz2.action_send_whatsapp_message()
            self.assertEqual(post_mock.call_count, 1)
            self.assertEqual(api_act["type"], "ir.actions.client")
            self.assertEqual(api_act["tag"], "display_notification")
            latest_ok = line2.whatsapp_log_ids.sorted("id", reverse=True)[:1]
            self.assertEqual(latest_ok.status, "sent")
            self.assertEqual(latest_ok.response_code, 200)

        mock_fail = MagicMock(status_code=502, text="Bad Gateway")
        with patch("odoo.addons.pos_encargos.models.pos_encargo.requests.post", return_value=mock_fail):
            fallback_act = c_wiz2.action_send_whatsapp_message()
            self.assertEqual(fallback_act["type"], "ir.actions.act_url")
            self.assertTrue(fallback_act.get("close"))
            latest_fail = line2.whatsapp_log_ids.sorted("id", reverse=True)[:1]
            self.assertEqual(latest_fail.status, "failed")
            self.assertEqual(latest_fail.response_code, 502)

    def test_guided_partial_3_of_5_whatsapp_and_all_three_decisions(self):
        encargo, line, _po, picking = self._create_multi_unit_folio_and_picking(qty=5)
        piece_wiz = self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking.id,
            "line_id": line.id,
            "quantity_received_now": 3,
            "unit_price": 100.0,
            "shelf_location": "Estante B-2",
        })
        contact_act = piece_wiz.action_validate_piece()
        self.assertEqual(line.state, "partial")
        self.assertEqual(contact_act["context"]["default_outcome_case"], "partial")

        contact_wiz = self.env["pos.encargo.contact.wizard"].with_context(**contact_act["context"]).create({})
        self.assertIn("3 de 5", contact_wiz.instruction_message)
        self.assertIn("faltan 2", contact_wiz.instruction_message)
        self.assertIn("llegaron 3 de 5", contact_wiz.whatsapp_message)

        # Mensaje sets Parcial - Mensaje
        self.env["ir.config_parameter"].sudo().set_param("pos_encargos.whatsapp_mode", "manual_wa_me")
        contact_wiz.action_send_whatsapp_message()
        self.assertEqual(line.state, "partial_message")
        self.assertEqual(encargo.state, "partial_message")

        # Contestó opens second Decision pop-up
        decision_act = contact_wiz.action_customer_answered()
        self.assertEqual(decision_act["res_model"], "pos.encargo.decision.wizard")
        decision_wiz = self.env["pos.encargo.decision.wizard"].with_context(**decision_act["context"]).create({
            "decision_note": "Cliente confirma decisión",
        })

        # Option 1: Reencargar faltante
        decision_wiz.action_decision_reorder()
        self.assertEqual(line.state, "partial_reorder")
        self.assertTrue(line.needs_reorder)

        # Option 2: Cerrar con lo recibido -> Recibido - Enterado
        decision_wiz.action_decision_close_received()
        self.assertEqual(line.quantity, 3)
        self.assertEqual(line.state, "received_informed")
        self.assertFalse(line.needs_reorder)

        # Option 3: Pasar a devolución (on a second partial line)
        encargo2, line2, _po2, picking2 = self._create_multi_unit_folio_and_picking(qty=5)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking2.id,
            "line_id": line2.id,
            "quantity_received_now": 2,
            "unit_price": 100.0,
        }).action_validate_piece()
        d_wiz2 = self.env["pos.encargo.decision.wizard"].create({
            "line_id": line2.id,
            "picking_id": picking2.id,
            "outcome_case": "partial",
            "qty_expected": 5,
            "qty_arrived": 2,
            "qty_missing": 3,
            "decision_note": "No aceptó esperar faltante",
        })
        d_wiz2.action_decision_refund()
        self.assertEqual(line2.state, "refund")
        self.assertEqual(line2.cancel_reason, "client_rejected")
        self.assertTrue(line2.in_store_stock_flag)

    def test_guided_missing_and_wrong_item_flows(self):
        # Missing 0 of 5
        encargo, line, _po, picking = self._create_multi_unit_folio_and_picking(qty=5)
        piece_wiz = self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking.id,
            "line_id": line.id,
            "quantity_received_now": 0,
            "note": "No surtido por proveedor",
        })
        c_act = piece_wiz.action_validate_piece()
        self.assertEqual(line.state, "not_received")
        self.assertEqual(c_act["context"]["default_outcome_case"], "missing")

        c_wiz = self.env["pos.encargo.contact.wizard"].with_context(**c_act["context"]).create({})
        self.assertIn("0 de 5", c_wiz.instruction_message)
        self.assertIn("no llegó con el proveedor", c_wiz.whatsapp_message)

        self.env["ir.config_parameter"].sudo().set_param("pos_encargos.whatsapp_mode", "manual_wa_me")
        c_wiz.action_send_whatsapp_message()
        self.assertEqual(line.state, "not_received_message")

        d_act = c_wiz.action_customer_answered()
        self.assertEqual(d_act["res_model"], "pos.encargo.decision.wizard")
        d_wiz = self.env["pos.encargo.decision.wizard"].with_context(**d_act["context"]).create({})
        self.assertEqual(d_wiz.action_back_to_contact()["res_model"], "pos.encargo.contact.wizard")
        d_wiz.action_decision_reorder()
        self.assertEqual(line.state, "not_received_reorder")
        self.assertTrue(line.needs_reorder)

        # Wrong item -> contact wizard -> decision -> refund
        _encargo2, line2, _po2, picking2 = self._create_multi_unit_folio_and_picking(qty=2)
        pw2 = self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking2.id,
            "line_id": line2.id,
            "is_wrong_item": True,
            "note": "Pieza doblada",
        })
        c_act2 = pw2.action_validate_piece()
        self.assertEqual(c_act2["context"]["default_outcome_case"], "wrong_item")
        self.assertTrue(line2.supplier_return_pending)
        c_wiz2 = self.env["pos.encargo.contact.wizard"].with_context(**c_act2["context"]).create({})
        self.assertIn("equivocada o dañada", c_wiz2.whatsapp_message)
        d_act2 = c_wiz2.action_customer_answered()
        d_wiz2 = self.env["pos.encargo.decision.wizard"].with_context(**d_act2["context"]).create({})
        d_wiz2.action_decision_refund()
        self.assertEqual(line2.state, "refund")
        self.assertEqual(line2.cancel_reason, "missing_refund")

    def test_optional_wrong_item_note_and_pos_edit_before_purchase(self):
        # Optional observation in PosEncargoWrongItemWizard
        self._receipt(self.line_b, "accepted", quantity=1, price=100)
        wrong_wiz = self.env["pos.encargo.wrong.item.wizard"].create({
            "line_id": self.line_b.id,
            "note": False,
        })
        wrong_wiz.action_confirm()
        self.assertEqual(self.line_b.state, "not_received")
        self.assertTrue(self.line_b.supplier_return_pending)

        # Fresh pending folio with 2 lines: verify edit_mode == 'full', edit/remove/add before PO
        folio = self.env["pos.encargo"].create({
            "customer_name": "Pedro Perez",
            "customer_phone": "3311223344",
            "initial_advance": 300,
            "line_ids": [
                (0, 0, {
                    "supplier_id": self.vendor.id,
                    "expected_date": fields.Date.today() + timedelta(days=4),
                    "product_name": "Chicote Gas",
                    "motorcycle_model": "FT125",
                    "barcode": "CHG-1",
                    "quantity": 1,
                }),
                (0, 0, {
                    "supplier_id": self.vendor.id,
                    "expected_date": fields.Date.today() + timedelta(days=4),
                    "product_name": "Bujía",
                    "motorcycle_model": "FT125",
                    "barcode": "BUJ-1",
                    "quantity": 2,
                }),
            ],
        })
        l1, l2 = folio.line_ids
        self.assertEqual(l1._get_pos_edit_mode(), "full")
        self.assertEqual(l2._get_pos_edit_mode(), "full")

        new_exp = (fields.Date.today() + timedelta(days=6)).isoformat()
        res = self.env["pos.encargo"].pos_edit_encargo(folio.id, {
            "customer_name": "Pedro Actualizado",
            "customer_phone": "3399887766",
            "updates": [
                {
                    "line_id": l1.id,
                    "remove": False,
                    "supplier_id": self.vendor_b.id,
                    "expected_date": new_exp,
                    "product_name": "Chicote Reforzado",
                    "motorcycle_model": "FT150",
                    "motorcycle_year": "2024",
                    "barcode": "CHG-2",
                    "quantity": 3,
                },
                {
                    "line_id": l2.id,
                    "remove": True,
                },
            ],
            "new_lines": [
                {
                    "supplier_id": self.vendor_b.id,
                    "expected_date": new_exp,
                    "product_name": "Filtro Aire",
                    "motorcycle_model": "FT150",
                    "barcode": "FIL-9",
                    "quantity": 1,
                }
            ],
        })
        self.assertEqual(folio.customer_name, "Pedro Actualizado")
        self.assertEqual(folio.customer_phone, "3399887766")
        self.assertEqual(l1.product_name, "Chicote Reforzado")
        self.assertEqual(l1.supplier_id, self.vendor_b)
        self.assertEqual(l1.quantity, 3)
        self.assertEqual(l2.state, "cancelled")
        self.assertEqual(len(res["lines"]), 2)

        # Once inserted into PO (purchased), edit_mode becomes False and editing raises UserError
        po = self.env["purchase.order"].create({"partner_id": self.vendor_b.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": po.id,
            "line_ids": [(6, 0, l1.ids)],
        }).action_insert()
        self.assertFalse(l1._get_pos_edit_mode())
        with self.assertRaises(UserError):
            self.env["pos.encargo"].pos_edit_encargo(folio.id, {
                "updates": [{
                    "line_id": l1.id,
                    "supplier_id": self.vendor.id,
                    "product_name": "Intento Invalido",
                    "motorcycle_model": "FT150",
                    "barcode": "X1",
                    "quantity": 1,
                }]
            })

    def test_pos_edit_missing_and_partial_only_unreceived(self):
        # Case 1: Missing line -> edit_mode == 'full', edit resets cleanly to pending
        _enc_m, line_m, _po_m, pick_m = self._create_multi_unit_folio_and_picking(qty=3)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": pick_m.id,
            "line_id": line_m.id,
            "quantity_received_now": 0,
        }).action_validate_piece()
        self.assertEqual(line_m.state, "not_received")
        self.assertEqual(line_m._get_pos_edit_mode(), "full")

        self.env["pos.encargo"].pos_edit_encargo(_enc_m.id, {
            "updates": [{
                "line_id": line_m.id,
                "remove": False,
                "supplier_id": self.vendor_b.id,
                "product_name": "Balatas Cerámicas",
                "motorcycle_model": "FT150",
                "barcode": "BAL-CER",
                "quantity": 2,
            }]
        })
        self.assertEqual(line_m.state, "pending")
        self.assertFalse(line_m.purchase_order_id)
        self.assertEqual(line_m.supplier_id, self.vendor_b)
        self.assertEqual(line_m.quantity, 2)

        # Case 2A: Partial receipt (3 arrived of 5 at $300 in Estante E-3) -> modify ONLY missing 2
        enc_p, line_p, _po_p, pick_p = self._create_multi_unit_folio_and_picking(qty=5)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": pick_p.id,
            "line_id": line_p.id,
            "quantity_received_now": 3,
            "unit_price": 100.0,
            "shelf_location": "Estante E-3",
        }).action_validate_piece()
        self.assertEqual(line_p.state, "partial")
        self.assertEqual(line_p.quantity_received, 3)
        self.assertEqual(line_p.quantity_remaining, 2)
        self.assertEqual(line_p._get_pos_edit_mode(), "missing_only")

        self.env["pos.encargo"].pos_edit_encargo(enc_p.id, {
            "updates": [{
                "line_id": line_p.id,
                "remove": False,
                "supplier_id": self.vendor_b.id,
                "product_name": "Balatas Alternas",
                "motorcycle_model": "FT150",
                "barcode": "BAL-ALT",
                "quantity": 4,
            }]
        })
        # Arrived part preserved untouched; new pending line created for missing part
        self.assertEqual(line_p.quantity, 3)
        self.assertEqual(line_p.quantity_received, 3)
        self.assertEqual(line_p.final_price, 300)
        self.assertEqual(line_p.shelf_location, "Estante E-3")
        self.assertEqual(line_p.state, "received")
        new_lines = enc_p.line_ids - line_p
        self.assertEqual(len(new_lines), 1)
        self.assertEqual(new_lines.state, "pending")
        self.assertEqual(new_lines.supplier_id, self.vendor_b)
        self.assertEqual(new_lines.product_name, "Balatas Alternas")
        self.assertEqual(new_lines.quantity, 4)

        # Case 2B: Partial receipt -> remove missing portion only
        enc_r, line_r, _po_r, pick_r = self._create_multi_unit_folio_and_picking(qty=5)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": pick_r.id,
            "line_id": line_r.id,
            "quantity_received_now": 3,
            "unit_price": 100.0,
        }).action_validate_piece()
        self.env["pos.encargo"].pos_edit_encargo(enc_r.id, {
            "updates": [{"line_id": line_r.id, "remove": True}]
        })
        self.assertEqual(len(enc_r.line_ids), 1)
        self.assertEqual(line_r.quantity, 3)
        self.assertEqual(line_r.state, "received")
        self.assertFalse(line_r.needs_reorder)

        # Case 2C: Partial reordered into new PO (in purchase) locks editing
        enc_lock, line_lock, _po_l, pick_l = self._create_multi_unit_folio_and_picking(qty=4)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": pick_l.id,
            "line_id": line_lock.id,
            "quantity_received_now": 1,
            "unit_price": 100.0,
        }).action_validate_piece()
        line_lock.action_partial_reorder_remaining()
        po2 = self.env["purchase.order"].create({"partner_id": self.vendor.id})
        self.env["pos.encargo.purchase.wizard"].create({
            "purchase_order_id": po2.id,
            "line_ids": [(6, 0, line_lock.ids)],
        }).action_insert()
        self.assertFalse(line_lock._get_pos_edit_mode())

    def test_meta_cloud_api_outbound_buttons_and_mx_131030_retry(self):
        encargo, line, _po, picking = self._create_multi_unit_folio_and_picking(qty=5)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking.id,
            "line_id": line.id,
            "quantity_received_now": 5,
            "unit_price": 100.0,
        }).action_validate_piece()

        # Verify Meta interactive button lengths (strictly <= 20 chars) and counts per case.
        btns_complete = line._build_meta_interactive_buttons("complete")
        btns_partial = line._build_meta_interactive_buttons("partial")
        btns_missing = line._build_meta_interactive_buttons("missing")
        self.assertEqual(len(btns_complete), 2)
        self.assertEqual(len(btns_partial), 3)
        self.assertEqual(len(btns_missing), 3)
        for btn in btns_complete + btns_partial + btns_missing:
            self.assertLessEqual(len(btn["reply"]["title"]), 20)

        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", "meta_cloud_api")
        ICP.set_param("pos_encargos.whatsapp_meta_phone_id", "9988776655")
        ICP.set_param("pos_encargos.whatsapp_meta_token", "meta-test-token")
        ICP.set_param("pos_encargos.whatsapp_meta_api_version", "v21.0")

        mock_131030 = MagicMock(
            status_code=400,
            text='{"error":{"code":131030,"message":"Recipient phone number not in allowed list"}}',
        )
        mock_131030.json.return_value = {
            "error": {"code": 131030, "message": "Recipient phone number not in allowed list"}
        }
        mock_ok = MagicMock(
            status_code=200,
            text='{"messages":[{"id":"wamid.mxretry1"}]}',
        )
        mock_ok.json.return_value = {"messages": [{"id": "wamid.mxretry1"}]}

        with patch(
            "odoo.addons.pos_encargos.models.pos_encargo.requests.post",
            side_effect=[mock_131030, mock_ok],
        ) as post_mock:
            result = line.action_send_whatsapp_followup(outcome_context="complete")

        self.assertEqual(post_mock.call_count, 2)
        first_to = post_mock.call_args_list[0].kwargs["json"]["to"]
        second_to = post_mock.call_args_list[1].kwargs["json"]["to"]
        self.assertEqual(first_to, "523318887766")
        self.assertEqual(second_to, "5213318887766")
        self.assertTrue(result["sent_via_api"])
        self.assertEqual(result["delivery_mode"], "meta_cloud_api")
        self.assertEqual(line.state, "received_message")
        self.assertEqual(encargo.state, "received_message")
        log = result["log"]
        self.assertEqual(log.direction, "outbound")
        self.assertEqual(log.delivery_mode, "meta_cloud_api")
        self.assertEqual(log.status, "sent")
        self.assertEqual(log.external_message_id, "wamid.mxretry1")
        self.assertEqual(log.phone_e164, "5213318887766")

    def test_meta_webhook_inbound_buttons_idempotency_and_security(self):
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", "meta_cloud_api")
        ICP.set_param("pos_encargos.whatsapp_meta_phone_id", "9988776655")
        ICP.set_param("pos_encargos.whatsapp_meta_token", "meta-test-token")
        ICP.set_param("pos_encargos.whatsapp_meta_api_version", "v21.0")

        # Validate X-Hub-Signature-256 helper
        raw_sample = b'{"object":"whatsapp_business_account"}'
        valid_sig = "sha256=" + hmac.new(b"app-secret-123", raw_sample, hashlib.sha256).hexdigest()
        self.assertTrue(_verify_meta_signature(raw_sample, valid_sig, "app-secret-123"))
        self.assertFalse(_verify_meta_signature(raw_sample, "sha256=bad", "app-secret-123"))

        def _meta_msg_payload(sender, msg_id, msg_type, content):
            msg = {"from": sender, "id": msg_id, "timestamp": "1733420000", "type": msg_type}
            msg.update(content)
            return {
                "object": "whatsapp_business_account",
                "entry": [{"changes": [{"value": {"messages": [msg]}}]}],
            }

        Line = self.env["pos.encargo.line"]
        sent_texts = []

        def _fake_send(phone_id, token, api_version, to_digits, payload_builder):
            sent_texts.append((to_digits, payload_builder(to_digits)))
            return {
                "ok": True,
                "status_code": 200,
                "wamid": f"wamid.reply.{len(sent_texts)}",
                "detail": '{"ok":true}',
                "error_code": False,
                "used_phone": to_digits,
            }

        # 1. Complete -> Enterado, plus duplicate wamid idempotency and stale state guard
        _enc_c, line_c, _po_c, pick_c = self._create_multi_unit_folio_and_picking(qty=5)
        self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": pick_c.id,
            "line_id": line_c.id,
            "quantity_received_now": 5,
            "unit_price": 100.0,
        }).action_validate_piece()

        with patch.object(type(Line), "_send_meta_cloud_payload", side_effect=_fake_send):
            Line.action_mark_received_informed  # sanity symbol reference
            # Wrong sender must be ignored
            ignored = Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5219999999999",
                    "wamid.in.wrongsender",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_c.id}:informed", "title": "Enterado, paso"}}},
                )
            )
            self.assertEqual(ignored, 0)
            self.assertEqual(line_c.state, "received")

            # Valid sender confirms Enterado
            ok_cnt = Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.c1",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_c.id}:informed", "title": "Enterado, paso"}}},
                )
            )
            self.assertEqual(ok_cnt, 1)
            self.assertEqual(line_c.state, "received_informed")

            # Same wamid re-sent by Meta is idempotently skipped
            dup_cnt = Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.c1",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_c.id}:informed", "title": "Enterado, paso"}}},
                )
            )
            self.assertEqual(dup_cnt, 0)

            # New wamid on already-updated line sends informative message without mutating state
            stale_cnt = Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.c2",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_c.id}:informed", "title": "Enterado, paso"}}},
                )
            )
            self.assertEqual(stale_cnt, 1)
            self.assertEqual(line_c.state, "received_informed")
            self.assertIn("actualizado previamente", sent_texts[-1][1]["text"]["body"])

            # 2. Partial -> partial_reorder, partial_close, partial_refund
            _enc_p1, line_p1, _po_p1, pick_p1 = self._create_multi_unit_folio_and_picking(qty=5)
            self.env["pos.encargo.receive.piece.wizard"].create({
                "picking_id": pick_p1.id,
                "line_id": line_p1.id,
                "quantity_received_now": 3,
                "unit_price": 100.0,
            }).action_validate_piece()
            Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.p1",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_p1.id}:partial_reorder", "title": "Reencargar faltante"}}},
                )
            )
            self.assertEqual(line_p1.state, "partial_reorder")
            self.assertTrue(line_p1.needs_reorder)

            _enc_p2, line_p2, _po_p2, pick_p2 = self._create_multi_unit_folio_and_picking(qty=5)
            self.env["pos.encargo.receive.piece.wizard"].create({
                "picking_id": pick_p2.id,
                "line_id": line_p2.id,
                "quantity_received_now": 3,
                "unit_price": 100.0,
            }).action_validate_piece()
            Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.p2",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_p2.id}:partial_close", "title": "Solo lo recibido"}}},
                )
            )
            self.assertEqual(line_p2.state, "received_informed")
            self.assertEqual(line_p2.quantity, 3)

            _enc_p3, line_p3, _po_p3, pick_p3 = self._create_multi_unit_folio_and_picking(qty=5)
            self.env["pos.encargo.receive.piece.wizard"].create({
                "picking_id": pick_p3.id,
                "line_id": line_p3.id,
                "quantity_received_now": 3,
                "unit_price": 100.0,
            }).action_validate_piece()
            Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.p3",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_p3.id}:partial_refund", "title": "Devolución / Vale"}}},
                )
            )
            self.assertEqual(line_p3.state, "refund")
            self.assertTrue(line_p3.in_store_stock_flag)

            # 3. Missing -> missing_reorder and missing_refund
            _enc_m1, line_m1, _po_m1, pick_m1 = self._create_multi_unit_folio_and_picking(qty=2)
            self.env["pos.encargo.receive.piece.wizard"].create({
                "picking_id": pick_m1.id,
                "line_id": line_m1.id,
                "quantity_received_now": 0,
            }).action_validate_piece()
            Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.m1",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_m1.id}:missing_reorder", "title": "Reencargar pieza"}}},
                )
            )
            self.assertEqual(line_m1.state, "not_received_reorder")
            self.assertTrue(line_m1.needs_reorder)

            _enc_m2, line_m2, _po_m2, pick_m2 = self._create_multi_unit_folio_and_picking(qty=2)
            self.env["pos.encargo.receive.piece.wizard"].create({
                "picking_id": pick_m2.id,
                "line_id": line_m2.id,
                "quantity_received_now": 0,
            }).action_validate_piece()
            Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.m2",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": f"encargo:{line_m2.id}:missing_refund", "title": "Devolución / Vale"}}},
                )
            )
            self.assertEqual(line_m2.state, "refund")

            # 4. Free text message logs inbound without changing open line state
            Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.txt1",
                    "text",
                    {"text": {"body": "¿Hasta qué hora cierran hoy?"}},
                )
            )
            self.assertEqual(line_m1.state, "not_received_reorder")
            self.assertTrue(
                any(l.direction == "inbound" and l.status == "received" for l in line_m1.whatsapp_log_ids)
            )

            # 5. Test ping button triggers bidirectional confirmation
            ping_cnt = Line._handle_meta_webhook_payload(
                _meta_msg_payload(
                    "5213318887766",
                    "wamid.in.ping1",
                    "interactive",
                    {"interactive": {"type": "button_reply", "button_reply": {"id": "test:ping", "title": "Confirmar prueba"}}},
                )
            )
            self.assertEqual(ping_cnt, 1)
            self.assertIn("Conexión bidireccional confirmada", sent_texts[-1][1]["text"]["body"])

    def test_validate_piece_auto_prints_zpl_and_skips_missing(self):
        # A fresh database redirects administrators to the layout setup wizard.
        self.env.company.external_report_layout_id = self.env.ref("web.external_layout_standard")
        # 1. With qty=3 and no IoT label printer: returns client action triggering ZPL download + contact popup
        encargo, line, _po, picking = self._create_multi_unit_folio_and_picking(qty=3)
        act = self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": picking.id,
            "line_id": line.id,
            "quantity_received_now": 3,
            "unit_price": 120.0,
        }).action_validate_piece()
        self.assertEqual(act["type"], "ir.actions.client")
        self.assertEqual(act["tag"], "pos_encargos.auto_print_zpl_and_next")
        self.assertEqual(act["params"]["copies"], 3)
        self.assertEqual(act["params"]["report_action"]["report_name"], "pos_encargos.report_encargo_labels_zpl")
        self.assertEqual(act["params"]["next_action"]["res_model"], "pos.encargo.contact.wizard")
        self.assertEqual(act["params"]["next_action"].get("views"), [(False, "form")])

        # 2. Missing piece (qty=0): skips ZPL and returns contact popup directly
        _enc_m, line_m, _po_m, pick_m = self._create_multi_unit_folio_and_picking(qty=2)
        act_m = self.env["pos.encargo.receive.piece.wizard"].create({
            "picking_id": pick_m.id,
            "line_id": line_m.id,
            "quantity_received_now": 0,
        }).action_validate_piece()
        self.assertEqual(act_m["type"], "ir.actions.act_window")
        self.assertEqual(act_m["res_model"], "pos.encargo.contact.wizard")

        # 3. With active Community IoT Box ZPL printer: queues label_print_zpl job and returns contact popup directly
        if "community_iot_box.iot_device" in self.env:
            box = self.env["community_iot_box.iot_box"].create({
                "name": "Box Almacén Test",
                "company_id": self.env.company.id,
            })
            device = self.env["community_iot_box.iot_device"].create({
                "name": "Zebra Etiquetas Test",
                "box_id": box.id,
                "device_key": "zpl_test_1",
                "type": "label_printer",
                "backend": "zpl",
            })
            _enc_i, line_i, _po_i, pick_i = self._create_multi_unit_folio_and_picking(qty=2)
            act_iot = self.env["pos.encargo.receive.piece.wizard"].create({
                "picking_id": pick_i.id,
                "line_id": line_i.id,
                "quantity_received_now": 2,
                "unit_price": 150.0,
            }).action_validate_piece()
            self.assertEqual(act_iot["type"], "ir.actions.act_window")
            self.assertEqual(act_iot["res_model"], "pos.encargo.contact.wizard")
            job = self.env["community_iot_box.iot_job"].search([
                ("origin_model", "=", "pos.encargo.line"),
                ("origin_id", "=", line_i.id),
                ("device_id", "=", device.id),
            ], limit=1)
            self.assertTrue(job)
            self.assertEqual(job.job_type, "label_print_zpl")
            payload = json.loads(job.payload or "{}")
            self.assertIn("^XA", payload.get("raw_zpl", ""))
            self.assertIn("3318887766", payload.get("raw_zpl", ""))
            self.assertEqual(payload.get("raw_zpl", "").count("^XZ"), 4)  # 2 pairs = 4 labels

    def test_qr_bridge_reply_and_webhook_token_auth(self):
        """La respuesta del puente QR actualiza encargos idempotentemente y exige Bearer token."""
        from odoo.addons.pos_encargos.controllers.whatsapp_webhook import _verify_bearer_token

        self.assertFalse(_verify_bearer_token("Bearer ", ""))
        self.assertFalse(_verify_bearer_token("Bearer secret", ""))
        self.assertFalse(_verify_bearer_token("Basic c2VjcmV0", "secret"))
        self.assertFalse(_verify_bearer_token("Bearer wrong", "secret"))
        self.assertTrue(_verify_bearer_token("Bearer secret", "secret"))

        _enc1, line_partial, _po1, _pick1 = self._create_multi_unit_folio_and_picking(qty=3)
        line_partial.write({"quantity_received": 1.0, "state": "partial_message"})

        Line = self.env["pos.encargo.line"]
        res_partial = Line._handle_qr_bridge_reply({
            "line_id": line_partial.id,
            "action_key": "partial_reorder",
            "sender": "5213318887766",
            "message_id": "qr_msg_partial_1",
            "text_body": "1",
        })
        self.assertTrue(res_partial["ok"])
        self.assertEqual(line_partial.state, "partial_reorder")
        self.assertIn("reencargo", res_partial["reply_text"].lower())

        # Repetición del mismo message_id es idempotente
        res_dup = Line._handle_qr_bridge_reply({
            "line_id": line_partial.id,
            "action_key": "partial_close",
            "sender": "5213318887766",
            "message_id": "qr_msg_partial_1",
            "text_body": "2",
        })
        self.assertFalse(res_dup["ok"])
        self.assertTrue(res_dup.get("duplicate"))
        self.assertEqual(line_partial.state, "partial_reorder")

        # Segunda línea completa mediante formato button_id + texto libre entrante
        _enc2, line_full, _po2, _pick2 = self._create_multi_unit_folio_and_picking(qty=2)
        line_full.write({"quantity_received": 2.0, "state": "received_message"})
        res_full = Line._handle_qr_bridge_reply({
            "button_id": f"encargo:{line_full.id}:informed",
            "sender": "5213318887766",
            "message_id": "qr_msg_full_1",
            "text_body": "1",
        })
        self.assertTrue(res_full["ok"])
        self.assertEqual(line_full.state, "received_informed")

        res_text = Line._handle_qr_bridge_reply({
            "sender": "5213318887766",
            "text_body": "Gracias paso mañana por la tarde",
            "message_id": "qr_msg_text_1",
        })
        self.assertTrue(res_text["ok"])
        text_log = self.env["pos.encargo.whatsapp.log"].search([
            ("external_message_id", "=", "qr_msg_text_1"),
            ("direction", "=", "inbound"),
        ], limit=1)
        self.assertTrue(text_log)
        self.assertEqual(text_log.delivery_mode, "webhook_auto")
        self.assertEqual(text_log.message, "Gracias paso mañana por la tarde")

        # Verificar que webhook local (127.0.0.1) omite proxy y action_open_whatsapp envía en webhook_auto
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", "webhook_auto")
        ICP.set_param("pos_encargos.whatsapp_webhook_url", "http://127.0.0.1:8078/send")
        ICP.set_param("pos_encargos.whatsapp_api_token", "qr-local-token")
        mock_ok = MagicMock(status_code=200, text='{"ok": true}')
        with patch("odoo.addons.pos_encargos.models.pos_encargo.requests.post", return_value=mock_ok) as post_mock:
            open_act = line_full.action_open_whatsapp()
            self.assertEqual(open_act["type"], "ir.actions.client")
            self.assertEqual(open_act["tag"], "display_notification")
            self.assertEqual(open_act["params"]["type"], "success")
            self.assertEqual(post_mock.call_args.kwargs.get("proxies"), {"http": None, "https": None})

    def test_whatsapp_talk_sales_discuss_notification_and_reply_wizard(self):
        """Opción 0 (hablar con vendedor) y texto libre notifican canal Discuss y Centro WhatsApp."""
        encargo, line, _po, _pick = self._create_multi_unit_folio_and_picking(qty=2)
        line.write({"quantity_received": 2.0, "state": "received_message"})
        Line = self.env["pos.encargo.line"]

        # 1. Cliente presiona 0 (hablar con vendedor) -> no altera estado, log pending + mensaje en Discuss
        res_talk = Line._handle_qr_bridge_reply({
            "line_id": line.id,
            "action_key": "talk_sales",
            "sender": "5213318887766",
            "message_id": "qr_talk_1",
            "text_body": "0",
        })
        self.assertTrue(res_talk["ok"])
        self.assertEqual(line.state, "received_message")
        self.assertIn("vendedor", res_talk["reply_text"].lower())

        talk_log = self.env["pos.encargo.whatsapp.log"].search([
            ("external_message_id", "=", "qr_talk_1"),
        ], limit=1)
        self.assertTrue(talk_log)
        self.assertEqual(talk_log.outcome_context, "talk_sales")
        self.assertEqual(talk_log.attention_state, "pending")

        channel = self.env["discuss.channel"].sudo().search([("name", "=", "WhatsApp Encargos")], limit=1)
        self.assertTrue(channel)
        self.assertTrue(
            any("hablar con un vendedor" in (m.body or "").lower() for m in channel.message_ids),
            "Debe publicarse aviso en el canal Discuss WhatsApp Encargos",
        )

        # 2. Vendedor abre respuesta desde Centro WhatsApp y responde por API
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", "webhook_auto")
        ICP.set_param("pos_encargos.whatsapp_webhook_url", "http://127.0.0.1:8078/send")
        ICP.set_param("pos_encargos.whatsapp_api_token", "qr-local-token")

        wiz_action = talk_log.action_open_reply_wizard()
        self.assertEqual(wiz_action["res_model"], "pos.encargo.whatsapp.reply.wizard")
        reply_wiz = self.env["pos.encargo.whatsapp.reply.wizard"].with_context(**wiz_action["context"]).create({
            "reply_message": "Hola, ya te atiende Julio en mostrador.",
        })
        mock_ok = MagicMock(status_code=200, text='{"ok": true}')
        with patch("odoo.addons.pos_encargos.models.pos_encargo.requests.post", return_value=mock_ok) as post_mock:
            send_act = reply_wiz.action_send_reply()
            self.assertEqual(send_act["tag"], "display_notification")
            self.assertEqual(post_mock.call_args.kwargs["json"]["outcome_context"], "seller_reply")

        self.assertEqual(talk_log.attention_state, "done")
        self.assertTrue(talk_log.handled_by_id)

        out_reply = self.env["pos.encargo.whatsapp.log"].search([
            ("encargo_id", "=", encargo.id),
            ("direction", "=", "outbound"),
            ("outcome_context", "=", "seller_reply"),
        ], limit=1)
        self.assertTrue(out_reply)
        self.assertEqual(out_reply.status, "sent")
