from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    reception_reviewed = fields.Boolean(
        string="Revisado",
        copy=False,
        help=(
            "Marcado visual para indicar que el producto fue revisado durante la "
            "recepción. No modifica cantidades, reservas, inventario ni la validación."
        ),
    )
    reception_product_barcode = fields.Char(
        string="Código de barras",
        related="product_id.barcode",
        readonly=True,
    )
    reception_search_barcodes = fields.Char(
        compute="_compute_reception_search_barcodes",
        string="Códigos de búsqueda", readonly=True,
    )

    @api.depends(lambda self: ["product_id.barcode"] + (
        ["product_id.barcode_ids.name"]
        if "barcode_ids" in self.env["product.product"]._fields else []
    ))
    def _compute_reception_search_barcodes(self):
        for move in self:
            product = move.product_id
            codes = [product.barcode] if product.barcode else []
            if product and "barcode_ids" in product._fields:
                codes.extend(product.barcode_ids.mapped("name"))
            move.reception_search_barcodes = "\n".join(code for code in codes if code)
