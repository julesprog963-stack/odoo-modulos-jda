from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_stock_warning_location_id = fields.Many2one(
        related="pos_config_id.pos_stock_warning_location_id",
        readonly=False,
        string="Ubicación para aviso de stock",
    )
