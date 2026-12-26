from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    pos_stock_warning_location_id = fields.Many2one(
        "stock.location",
        string="Ubicación para aviso de stock",
        domain="[('usage', '=', 'internal'), '|', ('company_id', '=', company_id), ('company_id', '=', False)]",
        help="Ubicación consultada por el aviso antes del pago. No cambia la ubicación de salida de los movimientos de inventario.",
        check_company=True,
    )
