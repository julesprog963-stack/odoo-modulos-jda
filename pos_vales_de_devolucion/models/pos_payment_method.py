# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    is_pos_refund_voucher_method = fields.Boolean(
        string="Refund voucher method",
        help="Use this payment method to issue and redeem refund vouchers in POS.",
    )

    @api.constrains("is_pos_refund_voucher_method", "company_id")
    def _check_single_refund_voucher_method_per_company(self):
        for method in self.filtered("is_pos_refund_voucher_method"):
            duplicate = self.search(
                [
                    ("id", "!=", method.id),
                    ("company_id", "=", method.company_id.id),
                    ("is_pos_refund_voucher_method", "=", True),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError(
                    _(
                        "Only one POS payment method can be marked as the refund voucher method per company."
                    )
                )
