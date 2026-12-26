from datetime import timedelta

from odoo import Command, fields
from odoo.addons.pos_vales_de_devolucion.models.pos_order import PosOrder as RefundVoucherPosOrder
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestRefundVoucherSecurity(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pos_config = cls.env["pos.config"].search([], limit=1)
        if not cls.pos_config.current_session_id:
            cls.pos_config.open_ui()
        cls.pos_session = cls.pos_config.current_session_id
        cls.partner1 = cls.env["res.partner"].search([], limit=1)
        cls.discount_product = cls.env["product.product"].create(
            {
                "name": "Refund Voucher (test)",
                "available_in_pos": True,
                "sale_ok": True,
                "list_price": 0.0,
            }
        )
        cls.sale_product = cls.env["product.product"].create(
            {
                "name": "Redemption Product (test)",
                "available_in_pos": True,
                "sale_ok": True,
                "list_price": 250.0,
            }
        )
        cls.env["ir.config_parameter"].sudo().set_param(
            "pos_vales_de_devolucion.discount_product_id",
            cls.discount_product.id,
        )
        cls.pos_user = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Voucher Cashier",
                "login": "refund-voucher-cashier-test",
                "company_id": cls.env.company.id,
                "company_ids": [Command.set([cls.env.company.id])],
                "groups_id": [
                    Command.set(
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("point_of_sale.group_pos_user").id,
                        ]
                    )
                ],
            }
        )
        cls._voucher_counter = 0

    @classmethod
    def _create_order(cls, lines, amount_total, **extra_values):
        cls._voucher_counter += 1
        values = {
            "company_id": cls.env.company.id,
            "session_id": cls.pos_session.id,
            "partner_id": cls.partner1.id,
            "pricelist_id": cls.partner1.property_product_pricelist.id if cls.partner1.property_product_pricelist else False,
            "pos_reference": f"Order TEST/{cls._voucher_counter}",
            "lines": [Command.create(line) for line in lines],
            "amount_tax": 0.0,
            "amount_total": amount_total,
            "amount_paid": amount_total,
            "amount_return": 0.0,
        }
        values.update(extra_values)
        return cls.env["pos.order"].create(values)

    @classmethod
    def _create_voucher(cls, amount):
        origin_order = cls._create_order([], -amount)
        today = fields.Date.today()
        return cls.env["pos.refund.voucher"].with_context(
            pos_refund_voucher_internal_create=True
        ).create(
            {
                "name": "TEST/RV/%s" % cls._voucher_counter,
                "code": "RV-SECURITY-%s" % cls._voucher_counter,
                "amount": amount,
                "currency_id": cls.env.company.currency_id.id,
                "issue_date": fields.Datetime.now(),
                "expiration_date": today + timedelta(days=30),
                "origin_pos_order_id": origin_order.id,
                "company_id": cls.env.company.id,
            }
        )

    @classmethod
    def _sale_line(cls, amount):
        return {
            "product_id": cls.sale_product.id,
            "qty": 1.0,
            "price_unit": amount,
            "price_subtotal": amount,
            "price_subtotal_incl": amount,
        }

    @classmethod
    def _voucher_line(cls, amount):
        return {
            "product_id": cls.discount_product.id,
            "qty": 1.0,
            "price_unit": -amount,
            "price_subtotal": -amount,
            "price_subtotal_incl": -amount,
            "pos_refund_voucher_discount": True,
        }

    def test_cashier_cannot_read_voucher_credentials(self):
        voucher = self._create_voucher(200.0)
        with self.assertRaises(AccessError):
            voucher.with_user(self.pos_user).read(["code"])

    def test_validate_rejects_company_outside_user_context(self):
        other_company = self.env["res.company"].create({"name": "Unrelated Test Company"})
        voucher = self._create_voucher(200.0)
        Voucher = self.env["pos.refund.voucher"].with_user(self.pos_user).with_context(
            allowed_company_ids=[self.env.company.id]
        )
        with self.assertRaises(AccessError):
            Voucher.validate_from_pos(
                voucher.code,
                250.0,
                self.env.company.currency_id.id,
                other_company.id,
            )

    def test_cashier_can_validate_known_code_in_own_company(self):
        voucher = self._create_voucher(200.0)
        result = self.env["pos.refund.voucher"].with_user(self.pos_user).with_context(
            allowed_company_ids=[self.env.company.id]
        ).validate_from_pos(
            voucher.code,
            250.0,
            self.env.company.currency_id.id,
            self.env.company.id,
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["voucher"]["id"], voucher.id)

    def test_cashier_can_validate_lowercase_code_in_own_company(self):
        voucher = self._create_voucher(200.0)
        result = self.env["pos.refund.voucher"].with_user(self.pos_user).with_context(
            allowed_company_ids=[self.env.company.id]
        ).validate_from_pos(
            voucher.code.lower(),
            250.0,
            self.env.company.currency_id.id,
            self.env.company.id,
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["voucher"]["id"], voucher.id)

    def test_server_rejects_forged_sale_total(self):
        voucher = self._create_voucher(200.0)
        order = self._create_order(
            [self._sale_line(100.0), self._voucher_line(200.0)],
            -100.0,
            pos_refund_voucher_id=voucher.id,
            pos_refund_voucher_sale_total_before_discount=1000.0,
        )
        with self.assertRaises(UserError):
            order._redeem_refund_voucher_from_pos_order()
        self.assertEqual(voucher.state, "active")

    def test_server_accepts_legitimate_sale_total(self):
        voucher = self._create_voucher(200.0)
        order = self._create_order(
            [self._sale_line(250.0), self._voucher_line(200.0)],
            50.0,
            pos_refund_voucher_id=voucher.id,
            pos_refund_voucher_sale_total_before_discount=1.0,
        )
        order._redeem_refund_voucher_from_pos_order()
        self.assertEqual(voucher.state, "redeemed")
        self.assertEqual(voucher.redeemed_pos_order_id, order)

    def test_partial_redemption_reuses_same_code_and_order_retry_is_idempotent(self):
        voucher = self._create_voucher(500.0)
        first = self._create_order(
            [self._sale_line(300.0), self._voucher_line(300.0)],
            0.0,
            pos_refund_voucher_id=voucher.id,
        )
        first._redeem_refund_voucher_from_pos_order()
        first._redeem_refund_voucher_from_pos_order()
        self.assertEqual(voucher.state, "active")
        self.assertEqual(voucher.available_amount, 200.0)
        validation = self.env["pos.refund.voucher"].with_user(self.pos_user).validate_from_pos(
            voucher.code, 250.0, voucher.currency_id.id, voucher.company_id.id,
        )
        self.assertTrue(validation["valid"])
        self.assertEqual(validation["voucher"]["id"], voucher.id)
        self.assertEqual(validation["voucher"]["applicable_amount"], 200.0)
        second = self._create_order(
            [self._sale_line(250.0), self._voucher_line(200.0)],
            50.0,
            pos_refund_voucher_id=voucher.id,
        )
        second._redeem_refund_voucher_from_pos_order()
        self.assertEqual(voucher.state, "redeemed")
        self.assertEqual(voucher.available_amount, 0.0)
        self.assertEqual(set(voucher.redemption_order_ids.ids), {first.id, second.id})

    def test_partial_redemption_stale_amount_and_cents(self):
        voucher = self._create_voucher(100.01)
        def sale(total, applied):
            return self._create_order(
                [self._sale_line(total), self._voucher_line(applied)],
                total - applied, pos_refund_voucher_id=voucher.id,
            )

        first = sale(99.99, 99.99)
        stale = sale(50.0, 50.0)
        first._redeem_refund_voucher_from_pos_order()
        with self.assertRaises(UserError):
            stale._redeem_refund_voucher_from_pos_order()
        self.assertEqual(voucher.available_amount, 0.02)
        self.assertFalse(stale.redeemed_refund_voucher_id)
        sale(0.02, 0.02)._redeem_refund_voucher_from_pos_order()
        first._redeem_refund_voucher_from_pos_order()
        self.assertEqual(voucher.amount_used, 100.01)
        self.assertEqual(voucher.state, "redeemed")
        with self.assertRaises(UserError):
            sale(0.02, 0.02)._redeem_refund_voucher_from_pos_order()

    def test_issue_accepts_negative_line_without_refund_link(self):
        order = self._create_order([self._sale_line(-200.0)], -200.0)

        voucher = self.env["pos.refund.voucher"].create_from_refund_order(order)

        self.assertEqual(voucher.amount, 200.0)
        self.assertEqual(voucher.origin_pos_order_id, order)

    def test_issue_rejects_negative_line_when_order_total_is_positive(self):
        order = self._create_order(
            [self._sale_line(300.0), self._sale_line(-200.0)],
            100.0,
        )

        with self.assertRaises(UserError):
            self.env["pos.refund.voucher"].create_from_refund_order(order)

    def test_discount_product_must_be_configured(self):
        parameter = self.env["ir.config_parameter"].sudo()
        parameter.set_param("pos_vales_de_devolucion.discount_product_id", False)
        self.env["product.product"].create(
            {
                "name": "Descuento no configurado",
                "available_in_pos": True,
                "sale_ok": True,
            }
        )
        self.assertFalse(self.env["pos.refund.voucher"]._get_redeem_discount_product())

    def test_create_from_ui_keeps_model_api_contract(self):
        method = type(self.env["pos.order"]).create_from_ui
        self.assertEqual(
            getattr(method, "_api", None),
            "model",
            "create_from_ui must preserve @api.model for POS RPC dispatch",
        )
        self.assertEqual(
            self.env["pos.order"].create_from_ui([], draft=True),
            [],
        )

    def test_order_fields_keeps_model_api_contract(self):
        method = RefundVoucherPosOrder._order_fields
        self.assertEqual(
            getattr(method, "_api", None),
            "model",
            "_order_fields must preserve @api.model for POS payload dispatch",
        )

    def test_process_order_keeps_model_api_contract(self):
        method = RefundVoucherPosOrder._process_order
        self.assertEqual(
            getattr(method, "_api", None),
            "model",
            "_process_order must preserve @api.model for POS dispatch",
        )

    def test_order_fields_keeps_voucher_payload_through_effective_mro(self):
        voucher = self._create_voucher(200.0)
        values = self.env["pos.order"]._order_fields(
            {
                "user_id": self.env.user.id,
                "pos_session_id": self.pos_session.id,
                "lines": [],
                "name": "TEST/API/ORDER-FIELDS",
                "sequence_number": 1,
                "partner_id": self.partner1.id,
                "date_order": fields.Datetime.now().isoformat(),
                "fiscal_position_id": False,
                "pricelist_id": self.partner1.property_product_pricelist.id
                if self.partner1.property_product_pricelist
                else False,
                "amount_paid": 0.0,
                "amount_total": 0.0,
                "amount_tax": 0.0,
                "amount_return": 0.0,
                "to_invoice": False,
                "pos_refund_voucher_issue_requested": True,
                "pos_refund_voucher_identifier": voucher.code,
                "pos_refund_voucher_id": [voucher.id, voucher.name],
                "pos_refund_voucher_sale_total_before_discount": 250.0,
            }
        )
        self.assertTrue(values["pos_refund_voucher_issue_requested"])
        self.assertEqual(values["pos_refund_voucher_identifier"], voucher.code)
        self.assertEqual(values["pos_refund_voucher_id"], voucher.id)
        self.assertEqual(values["pos_refund_voucher_sale_total_before_discount"], 250.0)
