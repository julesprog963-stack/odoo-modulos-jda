import json
from datetime import timedelta
from unittest import SkipTest

from dateutil.relativedelta import relativedelta
from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestPosWarranty(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Cliente garantía"})
        cls.product = cls.env["product.product"].create({
            "name": "Pieza con garantía",
            "sale_ok": True,
            "available_in_pos": True,
            "warranty_enabled": True,
            "warranty_duration_days": 30,
        })
        cls.session = cls.env["pos.session"].search([], limit=1)
        if not cls.session:
            raise SkipTest("La base no tiene una sesión POS reutilizable para la fixture.")
        cls.config = cls.session.config_id
        cls.today = fields.Date.to_date(fields.Date.today())
        cls.order = cls.env["pos.order"].create({
            "session_id": cls.session.id,
            "user_id": cls.env.user.id,
            "partner_id": cls.partner.id,
            "pos_reference": "GAR-TEST-001",
            "amount_paid": 200.0,
            "amount_total": 200.0,
            "amount_tax": 0.0,
            "amount_return": 0.0,
        })
        cls.line = cls.env["pos.order.line"].create({
            "name": "Línea garantía",
            "order_id": cls.order.id,
            "product_id": cls.product.id,
            "qty": 2.0,
            "price_unit": 100.0,
            "price_subtotal": 200.0,
            "price_subtotal_incl": 200.0,
        })

    def test_create_from_pos_line_is_idempotent(self):
        warranty_model = self.env["pos.warranty"]
        first = warranty_model.create_from_pos_line(self.line)
        second = warranty_model.create_from_pos_line(self.line)

        self.assertEqual(first, second)
        self.assertEqual(first.quantity, 2.0)
        self.assertEqual(
            first.expiration_date,
            fields.Date.to_date(first.sale_date) + timedelta(days=30),
        )

    def test_ticket_barcode_finds_warranty_from_scanned_receipt(self):
        self.order.pos_reference = "Orden 00307-002-0001"
        warranty = self.env["pos.warranty"].create_from_pos_line(self.line)

        self.assertEqual(warranty.ticket_barcode, "003070020001")
        result_ids = {
            item["id"]
            for item in self.env["pos.warranty"].pos_search_warranties("003070020001")
        }
        self.assertIn(warranty.id, result_ids)

    def test_export_for_ui_handles_nonstandard_pos_reference(self):
        self.order.pos_reference = "QA/VALE/F18B80AB"

        result = self.env["pos.order"]._export_for_ui(self.order)

        self.assertEqual(result["name"], "QA/VALE/F18B80AB")
        self.assertRegex(result["uid"], r"([0-9-]){14,}")

    def test_pos_claim_allows_empty_issue_description(self):
        warranty = self.env["pos.warranty"].create_from_pos_line(self.line)

        warranty_export, claim_id = self.env["pos.warranty.claim"].pos_register_claim(
            warranty.id,
            {"quantity": 1, "resolution": "replacement"},
        )

        claim = self.env["pos.warranty.claim"].browse(claim_id)
        self.assertEqual(claim.issue_description, False)
        self.assertEqual(warranty_export["id"], warranty.id)

    def test_replacement_search_prioritizes_original_product(self):
        other_product = self.env["product.product"].create({
            "name": "A Producto alternativo",
            "sale_ok": True,
            "available_in_pos": True,
        })

        products = self.env["pos.warranty"].pos_search_replacement_products(
            "",
            self.product.id,
        )

        self.assertEqual(products[0]["id"], self.product.id)
        self.assertIn(other_product.id, {product["id"] for product in products})

    def test_pos_no_longer_accepts_credit_resolution(self):
        warranty = self.env["pos.warranty"].create_from_pos_line(self.line)

        with self.assertRaises(ValidationError):
            self.env["pos.warranty.claim"].pos_register_claim(
                warranty.id,
                {
                    "quantity": 1,
                    "issue_description": "Falla de prueba",
                    "resolution": "credit",
                },
            )

    def test_claim_approval_respects_quantity(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "manual-test",
            "sale_date": self.today,
            "start_date": self.today,
            "expiration_date": self.today,
            "warranty_duration_days": 1,
            "quantity": 1.0,
        })
        with self.assertRaises(ValidationError):
            self.env["pos.warranty.claim"].create({
                "warranty_id": warranty.id,
                "quantity": 2.0,
                "issue_description": "Falla de prueba",
            })

    def test_replacement_requires_replacement_ticket(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "replacement-test",
            "sale_date": self.today,
            "start_date": self.today,
            "expiration_date": self.today + timedelta(days=2),
            "warranty_duration_days": 2,
            "quantity": 1.0,
        })
        claim = self.env["pos.warranty.claim"].create({
            "warranty_id": warranty.id,
            "quantity": 1.0,
            "issue_description": "Falla de reemplazo",
        })
        claim.action_approve()

        with self.assertRaises(UserError):
            claim.action_mark_replaced()

    def test_pos_replacement_payload_links_paid_ticket(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "pos-replacement-payload-test",
            "sale_date": self.today,
            "start_date": self.today,
            "expiration_date": self.today + timedelta(days=2),
            "warranty_duration_days": 2,
            "quantity": 1.0,
        })
        claim = self.env["pos.warranty.claim"].create({
            "warranty_id": warranty.id,
            "quantity": 1.0,
            "issue_description": "Falla desde POS",
            "resolution": "replacement",
        })
        claim.action_approve()
        replacement_order = self.env["pos.order"].create({
            "session_id": self.session.id,
            "user_id": self.env.user.id,
            "pos_reference": "GAR-TEST-REPLACEMENT-001",
            "amount_paid": 0.0,
            "amount_total": 0.0,
            "amount_tax": 0.0,
            "amount_return": 0.0,
        })
        self.env["pos.order.line"].create({
            "name": "Pieza sustituta POS",
            "order_id": replacement_order.id,
            "product_id": self.product.id,
            "qty": 1.0,
            "price_unit": 0.0,
            "price_subtotal": 0.0,
            "price_subtotal_incl": 0.0,
        })
        replacement_order.state = "paid"

        replacement_claim = replacement_order._apply_warranty_replacement_from_paid_order({
            "claim_id": claim.id,
            "replacement_product_id": self.product.id,
            "operation_uid": "pos-replacement-payload-test",
        })
        replacement_order._create_warranties_from_order(replacement_claim)

        self.assertEqual(claim.state, "replaced")
        self.assertEqual(claim.replacement_pos_order_id, replacement_order)
        self.assertFalse(warranty.active)
        self.assertEqual(warranty.state, "replaced")
        replacement_warranties = self.env["pos.warranty"].search([
            ("pos_order_id", "=", replacement_order.id),
        ])
        self.assertEqual(len(replacement_warranties), 1)
        self.assertEqual(replacement_warranties.product_id, self.product)
        self.assertEqual(replacement_warranties.replaced_from_warranty_id, warranty)
        self.assertEqual(replacement_warranties.replacement_sequence, 1)
        self.assertEqual(replacement_warranties._pos_export()["replacement_badge"], "Reemplazo 1")
        self.assertEqual(
            replacement_warranties.expiration_date,
            fields.Date.to_date(replacement_order.date_order)
            + timedelta(days=self.product.warranty_duration_days),
        )
        self.assertNotIn(
            warranty,
            self.env["pos.warranty"].search([("active", "=", True)]),
        )

    def test_pos_replacement_rejects_modified_quantity(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "pos-replacement-quantity-test",
            "sale_date": self.today,
            "start_date": self.today,
            "expiration_date": self.today + timedelta(days=2),
            "warranty_duration_days": 2,
            "quantity": 1.0,
        })
        claim = self.env["pos.warranty.claim"].create({
            "warranty_id": warranty.id,
            "quantity": 1.0,
            "resolution": "replacement",
        })
        claim.action_approve()
        replacement_order = self.env["pos.order"].create({
            "session_id": self.session.id,
            "user_id": self.env.user.id,
            "pos_reference": "GAR-TEST-REPLACEMENT-QUANTITY-001",
            "amount_paid": 0.0,
            "amount_total": 0.0,
            "amount_tax": 0.0,
            "amount_return": 0.0,
        })
        self.env["pos.order.line"].create({
            "name": "Pieza sustituta POS cantidad modificada",
            "order_id": replacement_order.id,
            "product_id": self.product.id,
            "qty": 2.0,
            "price_unit": 0.0,
            "price_subtotal": 0.0,
            "price_subtotal_incl": 0.0,
        })
        replacement_order.state = "paid"

        with self.assertRaises(UserError):
            replacement_order._apply_warranty_replacement_from_paid_order({
                "claim_id": claim.id,
                "replacement_product_id": self.product.id,
                "operation_uid": "pos-replacement-quantity-test",
            })

        self.assertEqual(claim.state, "approved")

    def test_only_one_warranty_replacement_draft_is_allowed(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "duplicate-draft-guard-test",
            "sale_date": self.today,
            "start_date": self.today,
            "expiration_date": self.today + timedelta(days=2),
            "warranty_duration_days": 2,
            "quantity": 1.0,
        })
        claim = self.env["pos.warranty.claim"].create({
            "warranty_id": warranty.id,
            "quantity": 1.0,
            "resolution": "replacement",
        })
        claim.action_approve()
        payload = {
            "claim_id": claim.id,
            "replacement_product_id": self.product.id,
        }
        duplicate_order = self.env["pos.order"].create({
            "session_id": self.session.id,
            "user_id": self.env.user.id,
            "pos_reference": "GAR-TEST-DUPLICATE-DRAFT-001",
            "amount_paid": 0.0,
            "amount_total": 0.0,
            "amount_tax": 0.0,
            "amount_return": 0.0,
            "pos_warranty_replacement_payload_json": json.dumps(payload),
        })

        draft_info = self.env["pos.order"].pos_find_warranty_draft(claim.id)
        self.assertEqual(draft_info["id"], duplicate_order.id)
        self.assertEqual(draft_info["name"], duplicate_order.pos_reference)

        with self.assertRaisesRegex(UserError, duplicate_order.pos_reference):
            self.env["pos.order"]._ensure_warranty_draft_available(claim.id)

        # Updating the same draft is valid; only a second draft is rejected.
        self.env["pos.order"]._ensure_warranty_draft_available(
            claim.id,
            duplicate_order,
        )

    def test_warranty_draft_guard_does_not_affect_normal_sales(self):
        self.env["pos.order"]._ensure_warranty_draft_available(0)

    def test_backend_action_can_show_replaced_warranties(self):
        action = self.env.ref("pos_garantias_piezas.action_pos_warranty")

        self.assertIn("'active_test': False", action.context)
        self.assertIn("'search_default_active': 1", action.context)

    def test_expired_warranty_is_removed_after_one_month(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "expired-retention-test",
            "sale_date": self.today - relativedelta(months=3),
            "start_date": self.today - relativedelta(months=3),
            "expiration_date": self.today - relativedelta(months=2),
            "warranty_duration_days": 30,
            "quantity": 1.0,
        })

        self.env["pos.warranty"]._cron_cleanup_retention()

        self.assertFalse(warranty.exists())

    def test_replaced_claim_is_removed_after_one_year(self):
        warranty = self.env["pos.warranty"].create({
            "product_id": self.product.id,
            "pos_order_id": self.order.id,
            "pos_order_line_id": self.line.id,
            "source_line_uuid": "claim-retention-test",
            "sale_date": self.today - relativedelta(years=2),
            "start_date": self.today - relativedelta(years=2),
            "expiration_date": self.today + timedelta(days=10),
            "warranty_duration_days": 30,
            "quantity": 1.0,
            "active": False,
            "state": "replaced",
            "retention_until": self.today - timedelta(days=1),
        })
        claim = self.env["pos.warranty.claim"].create({
            "warranty_id": warranty.id,
            "claim_date": self.today - relativedelta(years=2),
            "quantity": 1.0,
            "issue_description": "Reclamación antigua",
            "resolution": "replacement",
            "state": "replaced",
            "replacement_product_id": self.product.id,
            "replacement_pos_order_id": self.order.id,
        })

        self.env["pos.warranty"]._cron_cleanup_retention()

        self.assertFalse(claim.exists())
        self.assertFalse(warranty.exists())
