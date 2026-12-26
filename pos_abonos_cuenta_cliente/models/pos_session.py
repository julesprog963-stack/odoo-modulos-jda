# -*- coding: utf-8 -*-

from odoo import _, models
from odoo.exceptions import UserError


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_pos_payment_method(self):
        params = super()._loader_params_pos_payment_method()
        fields = params["search_params"].setdefault("fields", [])
        if "is_customer_account_method" not in fields:
            fields.append("is_customer_account_method")
        return params

    def _prepare_line(self, order_line):
        """Contabiliza el abono contra la cuenta por cobrar, no contra ventas."""
        values = super()._prepare_line(order_line)
        if not order_line.is_customer_account_payment_line:
            return values
        receivable_account = self.company_id.account_default_pos_receivable_account_id
        credit = order_line.order_id.customer_refund_credit_id
        if credit:
            method = credit.source_order_id.payment_ids.payment_method_id
            if method.split_transactions:
                partner = self.env["res.partner"]._find_accounting_partner(credit.partner_id)
                receivable_account = partner.with_company(self.company_id).property_account_receivable_id
            else:
                receivable_account = self._get_receivable_account(method)
        if not receivable_account:
            raise UserError(
                _(
                    "Configura la cuenta por cobrar predeterminada del POS antes de cerrar una sesión con abonos a cuenta de cliente."
                )
            )
        values["income_account_id"] = receivable_account.id
        return values
