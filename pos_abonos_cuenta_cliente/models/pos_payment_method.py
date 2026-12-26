# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    is_customer_account_method = fields.Boolean(
        string="Método para abonos a cuenta de cliente",
        help="Marca el método de pago del POS que se usará para dejar un saldo pendiente a un cliente.",
    )

    @api.constrains("is_customer_account_method", "company_id")
    def _check_single_customer_account_method_per_company(self):
        for method in self.filtered("is_customer_account_method"):
            duplicate = self.search(
                [
                    ("id", "!=", method.id),
                    ("company_id", "=", method.company_id.id),
                    ("is_customer_account_method", "=", True),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError(
                    _("Solo un método de pago del POS puede marcarse para abonos a cuenta de cliente por compañía.")
                )
