from odoo import fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    reception_barcode_search = fields.Char(
        string="Buscar código de barras",
        compute="_compute_reception_barcode_search",
        inverse="_inverse_reception_barcode_search",
        help=(
            "Filtro temporal para localizar líneas de recepción por el código "
            "de barras principal del producto. No se guarda en la recepción."
        ),
    )

    def _compute_reception_barcode_search(self):
        """Start each form with an empty, non-persistent search filter."""
        for picking in self:
            picking.reception_barcode_search = False

    def _inverse_reception_barcode_search(self):
        """Keep the value in the form cache without persisting the filter."""
        return None
