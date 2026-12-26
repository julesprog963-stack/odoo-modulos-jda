from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    pos_customer_signature = fields.Image(
        string="Firma de conformidad POS",
        readonly=True,
        copy=False,
        max_width=1024,
        max_height=512,
    )
    pos_customer_signature_date = fields.Datetime(
        string="Fecha de firma POS",
        readonly=True,
        copy=False,
    )
    pos_customer_signature_name = fields.Char(
        string="Nombre de firmante POS",
        readonly=True,
        copy=False,
    )
