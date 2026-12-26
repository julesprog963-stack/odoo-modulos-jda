from odoo import Command, fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPaymentPosTicket(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({
            "name": "Cliente prueba ticket de pago",
        })
        cls.sale_journal = cls.env["account.journal"].search([
            ("company_id", "=", cls.company.id),
            ("type", "=", "sale"),
        ], limit=1)
        cls.bank_journal = cls.env["account.journal"].search([
            ("company_id", "=", cls.company.id),
            ("type", "in", ("bank", "cash")),
            ("inbound_payment_method_line_ids", "!=", False),
        ], limit=1)
        cls.receivable = cls.env["account.account"].search([
            ("company_id", "=", cls.company.id),
            ("account_type", "=", "asset_receivable"),
            ("deprecated", "=", False),
        ], limit=1)
        cls.income = cls.env["account.account"].search([
            ("company_id", "=", cls.company.id),
            ("account_type", "=", "income"),
            ("deprecated", "=", False),
        ], limit=1)

    def test_register_payment_returns_payment_ticket_report(self):
        invoice = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.partner.id,
            "journal_id": self.sale_journal.id,
            "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "name": "Servicio de prueba",
                "quantity": 1.0,
                "price_unit": 125.0,
                "account_id": self.income.id,
            })],
        })
        invoice.action_post()
        wizard = self.env["account.payment.register"].with_context(
            active_model="account.move",
            active_ids=invoice.ids,
        ).create({
            "journal_id": self.bank_journal.id,
            "payment_method_line_id": self.bank_journal.inbound_payment_method_line_ids[0].id,
        })

        action = wizard.action_create_payments()

        self.assertEqual(action.get("type"), "ir.actions.client")
        self.assertEqual(action.get("tag"), "account_payment_pos_ticket.print")
        self.assertIn("RECIBO DE PAGO", action["params"]["html"])
        self.assertIn('class="pos-receipt"', action["params"]["html"])
        self.assertIn("Cliente prueba ticket de pago", action["params"]["html"])
        self.assertEqual(action["params"]["payment_ids"], wizard.payment_ticket_payment_ids.ids)
        self.assertTrue(wizard.payment_ticket_payment_ids)
        self.assertEqual(
            wizard.payment_ticket_payment_ids.reconciled_invoice_ids,
            invoice,
        )
        report = self.env.ref(
            "account_payment_pos_ticket.action_report_payment_ticket"
        )
        self.assertEqual(report.report_type, "qweb-pdf")
        self.assertEqual(
            wizard.payment_ticket_payment_ids.action_print_payment_ticket()["tag"],
            "account_payment_pos_ticket.print",
        )

    def test_journal_entry_payment_keeps_standard_action(self):
        move = self.env["account.move"].create({
            "move_type": "entry",
            "date": fields.Date.today(),
            "line_ids": [
                Command.create({
                    "account_id": self.receivable.id,
                    "partner_id": self.partner.id,
                    "debit": 10.0,
                }),
                Command.create({
                    "account_id": self.income.id,
                    "credit": 10.0,
                }),
            ],
        })
        move.action_post()
        wizard = self.env["account.payment.register"].with_context(
            active_model="account.move",
            active_ids=move.ids,
        ).create({
            "journal_id": self.bank_journal.id,
            "payment_method_line_id": self.bank_journal.inbound_payment_method_line_ids[0].id,
        })

        action = wizard.action_create_payments()

        self.assertNotEqual(action.get("type"), "ir.actions.report")
