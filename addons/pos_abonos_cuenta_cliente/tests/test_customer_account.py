# -*- coding: utf-8 -*-

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged

TEST_SIGNATURE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4"
    "z8DwHwAFgAI/ScL9+QAAAABJRU5ErkJggg=="
)


@tagged("post_install", "-at_install")
class TestPosCustomerAccount(TransactionCase):
    def test_customer_account_charge_requires_customer_signature(self):
        session = self.env["pos.session"].search([], limit=1)
        order = self.env["pos.order"].create(
            {
                "session_id": session.id,
                "company_id": session.company_id.id,
                "amount_tax": 0.0,
                "amount_total": 0.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
            }
        )

        with self.assertRaises(UserError):
            order._require_customer_account_signature()

        order.pos_customer_signature = TEST_SIGNATURE
        order._require_customer_account_signature()

    def test_customer_account_payment_method_label_is_spanish(self):
        field = self.env["pos.payment.method"]._fields["is_customer_account_method"]
        self.assertEqual(field.string, "Método para abonos a cuenta de cliente")

    def test_partial_payment_field_is_not_part_of_pos_orders(self):
        self.assertNotIn(
            "customer_account_partial_payment",
            self.env["pos.order"]._fields,
        )

    def test_pos_account_domain_defaults_to_open_and_can_include_history(self):
        account_model = self.env["pos.customer.account"]

        pending_domain = account_model._get_pos_account_domain(42, search_term="Ana")
        history_domain = account_model._get_pos_account_domain(
            42,
            search_term="Ana",
            include_paid=True,
        )

        self.assertIn(("company_id", "=", 42), pending_domain)
        self.assertIn(("state", "=", "open"), pending_domain)
        self.assertNotIn(("state", "=", "open"), history_domain)
        self.assertIn(("partner_id.name", "ilike", "Ana"), history_domain)

    def test_account_export_separates_original_sale_from_the_balance(self):
        source_order = self.env["pos.order"].new({"amount_total": 1848.0})
        account = self.env["pos.customer.account"].new(
            {
                "source_order_id": source_order,
                "charge_amount": 1348.0,
            }
        )

        exported = account._export_for_pos()

        self.assertEqual(exported["sale_total"], 1848.0)
        self.assertEqual(exported["initial_paid_amount"], 0.0)
        self.assertEqual(exported["charge_amount"], 1348.0)

    def test_customer_account_link_is_exported_to_the_central_cashier(self):
        session = self.env["pos.session"].search([], limit=1)
        partner = self.env["res.partner"].search([], limit=1)
        self.assertTrue(session and partner, "La prueba necesita una sesión POS y un cliente")
        source_order = self.env["pos.order"].create(
            {
                "name": "TEST-ABONO-ENVIAR",
                "amount_tax": 0.0,
                "amount_total": 0.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "company_id": session.company_id.id,
                "session_id": session.id,
            }
        )
        account = self.env["pos.customer.account"].create(
            {
                "partner_id": partner.id,
                "source_order_id": source_order.id,
                "charge_amount": 1.0,
            }
        )
        source_order.customer_account_payment_account_id = account

        order_data = source_order._export_for_ui(source_order)

        self.assertEqual(order_data["customer_account_payment_account_id"], account.id)

    def test_mixed_ticket_only_applies_the_customer_account_service_amount(self):
        session = self.env["pos.session"].search([], limit=1)
        partner = self.env["res.partner"].search([], limit=1)
        payment_method = session.config_id.payment_method_ids.filtered(
            lambda method: not method.is_customer_account_method
        )[:1]
        service_product = self.env.ref(
            "pos_abonos_cuenta_cliente.product_template_customer_account_payment"
        ).product_variant_id
        regular_product = self.env["product.product"].search(
            [("available_in_pos", "=", True), ("id", "!=", service_product.id)],
            limit=1,
        )
        self.assertTrue(
            session and partner and payment_method and regular_product,
            "La prueba necesita datos básicos del POS",
        )
        session.config_id.is_customer_account_cashier = True

        source_order = self.env["pos.order"].create(
            {
                "name": "TEST-ABONO-MIXTO-ORIGEN",
                "amount_tax": 0.0,
                "amount_total": 0.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "company_id": session.company_id.id,
                "session_id": session.id,
                "partner_id": partner.id,
            }
        )
        account = self.env["pos.customer.account"].create(
            {
                "partner_id": partner.id,
                "source_order_id": source_order.id,
                "charge_amount": 1000.0,
            }
        )
        payment_order = self.env["pos.order"].create(
            {
                "name": "TEST-ABONO-MIXTO-PAGO",
                "amount_tax": 0.0,
                "amount_total": 700.0,
                "amount_paid": 700.0,
                "amount_return": 0.0,
                "company_id": session.company_id.id,
                "session_id": session.id,
                "partner_id": partner.id,
                "customer_account_payment_account_id": account.id,
            }
        )
        order_lines = self.env["pos.order.line"].create(
            [
                {
                    "name": service_product.display_name,
                    "product_id": service_product.id,
                    "order_id": payment_order.id,
                    "qty": 1.0,
                    "price_unit": 500.0,
                    "price_subtotal": 500.0,
                    "price_subtotal_incl": 500.0,
                },
                {
                    "name": regular_product.display_name,
                    "product_id": regular_product.id,
                    "order_id": payment_order.id,
                    "qty": 1.0,
                    "price_unit": 200.0,
                    "price_subtotal": 200.0,
                    "price_subtotal_incl": 200.0,
                },
            ]
        )
        self.env["pos.payment"].create(
            {
                "pos_order_id": payment_order.id,
                "payment_method_id": payment_method.id,
                "amount": 700.0,
                "payment_date": fields.Datetime.now(),
            }
        )

        payment_order._register_customer_account_payment(account)

        self.assertEqual(account.payment_ids.amount, 500.0)
        self.assertEqual(account.paid_amount, 500.0)
        self.assertTrue(order_lines[0].is_customer_account_payment_line)
        self.assertFalse(order_lines[1].is_customer_account_payment_line)

        accounting_values = session._prepare_line(order_lines[0])
        self.assertEqual(
            accounting_values["income_account_id"],
            session.company_id.account_default_pos_receivable_account_id.id,
        )

        order_lines.flush_model()
        sales_report_lines = self.env["report.pos.order"].search(
            [("order_id", "=", payment_order.id)]
        )
        self.assertEqual(sales_report_lines.product_id, regular_product)
        self.assertEqual(sales_report_lines.price_total, 200.0)

    def test_loan_account_and_agreed_installment_and_manual_payment(self):
        partner = self.env["res.partner"].create({"name": "QA Empleado Préstamo"})
        loan = self.env["pos.customer.account"].create(
            {
                "account_type": "loan",
                "partner_id": partner.id,
                "concept": "Préstamo personal QA",
                "charge_amount": 1000.0,
                "agreed_installment_amount": 250.0,
            }
        )
        self.assertTrue(loan.reference.startswith("PREST-"))
        self.assertEqual(loan.remaining_amount, 1000.0)
        exported = loan._export_for_pos()
        self.assertEqual(exported["account_type"], "loan")
        self.assertEqual(exported["suggested_payment_amount"], 250.0)
        self.assertEqual(exported["agreed_installment_amount"], 250.0)

        payment = self.env["pos.customer.account.payment"].create(
            {
                "account_id": loan.id,
                "amount": 250.0,
                "manual_reference": "QA-NOM-0001",
                "manual_date": fields.Datetime.now(),
                "manual_method_label": "Descuento en nómina (QA)",
            }
        )
        self.assertEqual(loan.paid_amount, 250.0)
        self.assertEqual(loan.remaining_amount, 750.0)
        self.assertEqual(loan.state, "open")
        self.assertEqual(payment.method_label, "Descuento en nómina (QA)")
        self.assertEqual(payment.reference_label, "QA-NOM-0001")

    def test_loan_account_forbids_source_order(self):
        session = self.env["pos.session"].search([], limit=1)
        partner = self.env["res.partner"].search([], limit=1)
        source_order = self.env["pos.order"].create(
            {
                "name": "TEST-LOAN-SOURCE-FORBIDDEN",
                "amount_tax": 0.0,
                "amount_total": 100.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "company_id": session.company_id.id,
                "session_id": session.id,
                "partner_id": partner.id,
            }
        )
        with self.assertRaises(ValidationError):
            self.env["pos.customer.account"].create(
                {
                    "account_type": "loan",
                    "partner_id": partner.id,
                    "source_order_id": source_order.id,
                    "charge_amount": 100.0,
                }
            )

    def test_account_immutability_after_payment(self):
        partner = self.env["res.partner"].create({"name": "QA Cliente Inmutable 1"})
        other_partner = self.env["res.partner"].create({"name": "QA Cliente Inmutable 2"})
        loan = self.env["pos.customer.account"].create(
            {
                "account_type": "loan",
                "partner_id": partner.id,
                "charge_amount": 500.0,
            }
        )
        self.env["pos.customer.account.payment"].create(
            {
                "account_id": loan.id,
                "amount": 200.0,
                "manual_reference": "QA-IMM-0001",
                "manual_date": fields.Datetime.now(),
            }
        )
        with self.assertRaises(UserError):
            loan.write({"partner_id": other_partner.id})
        with self.assertRaises(UserError):
            loan.write({"account_type": "pos"})
        with self.assertRaises(UserError):
            loan.write({"charge_amount": 150.0})
        loan.write({"charge_amount": 600.0})
        self.assertEqual(loan.charge_amount, 600.0)

    def test_payment_amount_rejects_non_positive_and_overpayment(self):
        partner = self.env["res.partner"].create({"name": "QA Cliente Pago Inválido"})
        loan = self.env["pos.customer.account"].create(
            {
                "account_type": "loan",
                "partner_id": partner.id,
                "charge_amount": 300.0,
            }
        )
        with self.assertRaises(ValidationError):
            self.env["pos.customer.account.payment"].create(
                {
                    "account_id": loan.id,
                    "amount": 0.0,
                    "manual_reference": "QA-PAY-ZERO",
                    "manual_date": fields.Datetime.now(),
                }
            )
        with self.assertRaises(ValidationError):
            self.env["pos.customer.account.payment"].create(
                {
                    "account_id": loan.id,
                    "amount": -50.0,
                    "manual_reference": "QA-PAY-NEG",
                    "manual_date": fields.Datetime.now(),
                }
            )
        with self.assertRaises(ValidationError):
            self.env["pos.customer.account.payment"].create(
                {
                    "account_id": loan.id,
                    "amount": 350.0,
                    "manual_reference": "QA-PAY-OVER",
                    "manual_date": fields.Datetime.now(),
                }
            )

    def test_pos_order_report_has_origin_cashier_and_excludes_payment_lines(self):
        session = self.env["pos.session"].search([], limit=1)
        partner = self.env["res.partner"].search([], limit=1)
        service_product = self.env.ref(
            "pos_abonos_cuenta_cliente.product_template_customer_account_payment"
        ).product_variant_id
        regular_product = self.env["product.product"].search(
            [("available_in_pos", "=", True), ("id", "!=", service_product.id)],
            limit=1,
        )
        order = self.env["pos.order"].create(
            {
                "name": "TEST-REPORT-ORIGIN-AND-ABONO",
                "amount_tax": 0.0,
                "amount_total": 150.0,
                "amount_paid": 150.0,
                "amount_return": 0.0,
                "company_id": session.company_id.id,
                "session_id": session.id,
                "partner_id": partner.id,
            }
        )
        lines = self.env["pos.order.line"].create(
            [
                {
                    "name": service_product.display_name,
                    "product_id": service_product.id,
                    "order_id": order.id,
                    "qty": 1.0,
                    "price_unit": 100.0,
                    "price_subtotal": 100.0,
                    "price_subtotal_incl": 100.0,
                    "is_customer_account_payment_line": True,
                },
                {
                    "name": regular_product.display_name,
                    "product_id": regular_product.id,
                    "order_id": order.id,
                    "qty": 1.0,
                    "price_unit": 50.0,
                    "price_subtotal": 50.0,
                    "price_subtotal_incl": 50.0,
                },
            ]
        )
        lines.flush_model()
        report_model = self.env["report.pos.order"]
        self.assertIn("origin_cashier_id", report_model._fields)
        report_rows = report_model.search_read(
            [("order_id", "=", order.id)],
            ["product_id", "price_total", "origin_cashier_id"],
        )
        self.assertEqual(len(report_rows), 1)
        self.assertEqual(report_rows[0]["product_id"][0], regular_product.id)
        self.assertEqual(report_rows[0]["price_total"], 50.0)
        self.assertIn("origin_cashier_id", report_rows[0])
