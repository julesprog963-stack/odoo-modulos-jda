from odoo import models


class AccountPayment(models.Model):
    _inherit = "account.payment"

    def _get_browser_ticket_action(self):
        report = self.env.ref(
            "account_payment_pos_ticket.action_report_payment_ticket"
        )
        html = report._render_qweb_html(report.report_name, self.ids)[0]
        if isinstance(html, bytes):
            html = html.decode("utf-8")
        return {
            "type": "ir.actions.client",
            "tag": "account_payment_pos_ticket.print",
            "name": "Ticket de pago",
            "params": {
                "html": html,
                "payment_ids": self.ids,
            },
        }

    def action_print_payment_ticket(self):
        self.ensure_one()
        return self._get_browser_ticket_action()
