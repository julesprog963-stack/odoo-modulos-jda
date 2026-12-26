# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_is_customer_account_cashier = fields.Boolean(
        related="pos_config_id.is_customer_account_cashier",
        readonly=False,
        string="Habilitar abonos a cuenta de cliente",
    )
