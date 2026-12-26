from odoo import Command, fields, models


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    payment_ticket_payment_ids = fields.Many2many(
        comodel_name="account.payment",
        string="Payments created for ticket",
        readonly=True,
        copy=False,
    )

    def _create_payments(self):
        payments = super()._create_payments()
        self.payment_ticket_payment_ids = [Command.set(payments.ids)]
        return payments

    def action_create_payments(self):
        action = super().action_create_payments()

        source_moves = self.line_ids.mapped("move_id").filtered(
            lambda move: move.is_invoice(include_receipts=True)
        )
        if not source_moves or not self.payment_ticket_payment_ids:
            return action

        return self.payment_ticket_payment_ids._get_browser_ticket_action()
