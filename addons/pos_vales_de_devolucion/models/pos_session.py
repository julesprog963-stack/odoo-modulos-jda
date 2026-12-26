# -*- coding: utf-8 -*-

from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_pos_payment_method(self):
        params = super()._loader_params_pos_payment_method()
        fields = params["search_params"].setdefault("fields", [])
        if "is_pos_refund_voucher_method" not in fields:
            fields.append("is_pos_refund_voucher_method")
        return params
