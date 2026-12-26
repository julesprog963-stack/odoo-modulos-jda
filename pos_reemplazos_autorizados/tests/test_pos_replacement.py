import copy
import uuid

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


class TestPosReplacementPin(TransactionCase):
    def _new_pos_manager(self):
        group = self.env.ref("point_of_sale.group_pos_manager")
        login = "qa_replacement_%s@example.invalid" % uuid.uuid4().hex
        return self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "QA replacement manager",
            "login": login,
            "email": login,
            "groups_id": [(6, 0, [group.id])],
        })

    def test_pin_is_hashed_and_verified(self):
        manager = self._new_pos_manager()
        pin = self.env["pos.replacement.pin"].create({
            "user_id": manager.id,
            "company_id": self.env.company.id,
            "pin_hash": self.env["pos.replacement.pin"]._hash_pin("1234"),
        })
        self.assertNotIn("1234", pin.pin_hash)
        self.assertTrue(pin._matches("1234"))
        self.assertFalse(pin._matches("4321"))

    def test_pin_requires_four_to_eight_digits(self):
        with self.assertRaises(ValidationError):
            self.env["pos.replacement.pin"]._hash_pin("123")
        with self.assertRaises(ValidationError):
            self.env["pos.replacement.pin"]._hash_pin("abcd")

    def test_pin_record_can_be_created_before_its_pin_is_set(self):
        manager = self._new_pos_manager()
        pin = self.env["pos.replacement.pin"].create({
            "user_id": manager.id,
            "company_id": self.env.company.id,
        })
        self.assertTrue(pin.pin_hash)
        self.assertFalse(pin._matches("00000000"))

    def test_pending_authorization_is_cancelled_after_timeout(self):
        config = self.env["pos.config"].search([
            ("company_id", "=", self.env.company.id),
        ], limit=1)
        product = self.env["product.product"].search([
            ("sale_ok", "=", True),
            ("available_in_pos", "=", True),
        ], limit=1)
        if not config or not product:
            self.skipTest("La base no tiene configuración POS y producto de venta disponibles.")

        authorization = self.env["pos.replacement.authorization"].create({
            "company_id": self.env.company.id,
            "pos_config_id": config.id,
            "cashier_user_id": self.env.user.id,
            "authorizer_user_id": self.env.ref("base.user_admin").id,
            "replacement_product_id": product.id,
            "quantity": 1,
            "operation_uid": "qa-expired-%s" % uuid.uuid4().hex,
            "authorization_date": fields.Datetime.subtract(fields.Datetime.now(), minutes=31),
        })

        self.assertEqual(self.env["pos.replacement.authorization"]._cancel_expired_pending(), 1)
        self.assertEqual(authorization.state, "cancelled")

    def test_authorization_response_uses_the_record(self):
        authorization = self.env["pos.replacement.authorization"].new({"name": "REPL/TEST"})
        self.assertEqual(authorization._pos_authorization_data()["name"], "REPL/TEST")


@tagged("post_install", "-at_install")
class TestPosReplacementCentralCheckout(TestPoSCommon):
    """Regression coverage for the shared-POS draft-to-payment flow."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.replacement_product = cls.create_product(
            "Replacement product",
            cls.categ_basic,
            0.0,
        )

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.open_new_session()

    def _create_authorization(self, operation_uid):
        return self.env["pos.replacement.authorization"].create({
            "company_id": self.company.id,
            "pos_config_id": self.config.id,
            "cashier_user_id": self.env.user.id,
            "authorizer_user_id": self.env.ref("base.user_admin").id,
            "replacement_product_id": self.replacement_product.id,
            "quantity": 1,
            "operation_uid": operation_uid,
        })

    def test_replacement_can_be_sent_as_draft_and_confirmed_in_central_checkout(self):
        operation_uid = "qa-replacement-central-%s" % uuid.uuid4().hex
        authorization = self._create_authorization(operation_uid)
        ui_order = self.create_ui_order_data(
            [(self.replacement_product, 1)],
            payments=[],
            uid=operation_uid,
        )
        ui_order["data"]["pos_replacement_payload"] = {
            "authorization_id": authorization.id,
            "operation_uid": operation_uid,
        }

        sent = self.env["pos.order"].create_from_ui([ui_order], draft=True)
        self.assertEqual(len(sent), 1)
        draft_order = self.env["pos.order"].browse(sent[0]["id"])
        self.assertEqual(draft_order.state, "draft")
        self.assertEqual(draft_order.pos_replacement_authorization_id, authorization)
        self.assertEqual(authorization.state, "pending")

        central_checkout_order = copy.deepcopy(ui_order)
        central_checkout_order["data"]["server_id"] = draft_order.id
        finalized = self.env["pos.order"].create_from_ui([central_checkout_order], draft=False)

        self.assertEqual(finalized[0]["id"], draft_order.id)
        self.assertEqual(draft_order.state, "paid")
        self.assertEqual(authorization.state, "confirmed")
        self.assertEqual(authorization.replacement_pos_order_id, draft_order)
