from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPosApartados(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {
                "name": "Producto de prueba para apartados",
                "list_price": 100.0,
            }
        )

    @classmethod
    def _apartado_values(cls, customer_phone):
        return {
            "customer_name": "Cliente de prueba",
            "customer_phone": customer_phone,
            "line_ids": [
                (
                    0,
                    0,
                    {
                        "product_id": cls.product.id,
                        "qty": 1.0,
                        "price_unit": 100.0,
                    },
                )
            ],
        }

    def test_customer_phone_accepts_ten_digits(self):
        apartado = self.env["pos.apartado"].create(self._apartado_values("3312345678"))
        self.assertEqual(apartado.customer_phone, "3312345678")

    def test_customer_phone_requires_exactly_ten_digits(self):
        with self.assertRaises(ValidationError):
            self.env["pos.apartado"].create(self._apartado_values("331234567"))

    def test_invalid_deadline_date_is_rejected_before_creation(self):
        pos_order_model = self.env["pos.order"]
        with self.assertRaises(UserError):
            pos_order_model._validate_apartado_deadline("20206-12-2")
        with self.assertRaises(UserError):
            pos_order_model._validate_apartado_deadline("2026-02-30")
        self.assertEqual(pos_order_model._validate_apartado_deadline("2026-12-02"), "2026-12-02")

    def test_cancel_without_refund_keeps_posted_payments(self):
        apartado = self.env["pos.apartado"].create(self._apartado_values("3312345678"))
        apartado.register_payment_from_pos(40, pos_operation_uid="payment-cancel-only")

        apartado.action_cancel()

        self.assertEqual(apartado.state, "cancelled")
        self.assertEqual(apartado.amount_paid, 40)
        self.assertEqual(apartado.amount_refunded, 0)
        self.assertFalse(apartado.payment_ids.filtered(lambda payment: payment.kind == "refund"))

    def test_cancel_and_refund_registers_refund_and_cancels(self):
        apartado = self.env["pos.apartado"].create(self._apartado_values("3312345678"))
        apartado.register_payment_from_pos(40, pos_operation_uid="payment-to-refund")

        refund = apartado.register_pos_transaction(
            40,
            "refund",
            pos_operation_uid="refund-apartado",
            cancel_on_refund=True,
            reason="Cancelación solicitada por el cliente",
        )

        self.assertEqual(refund.kind, "refund")
        self.assertEqual(apartado.state, "cancelled")
        self.assertEqual(apartado.amount_paid, 0)
        self.assertEqual(apartado.amount_refunded, 40)

    def test_refund_cannot_exceed_net_amount_paid(self):
        apartado = self.env["pos.apartado"].create(self._apartado_values("3312345678"))
        apartado.register_payment_from_pos(40, pos_operation_uid="payment-limit")

        with self.assertRaises(UserError):
            apartado.register_pos_transaction(
                40.01,
                "refund",
                pos_operation_uid="refund-over-limit",
            )
