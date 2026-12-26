from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    receipt_public_price = fields.Monetary(
        string="Precio al público",
        currency_field="receipt_public_currency_id",
        compute="_compute_receipt_public_price",
        readonly=True,
        groups="stock.group_stock_user",
        help="Precio de venta del producto, incluidos los extras de su variante, "
             "por unidad del movimiento. No aplica listas de precios, descuentos "
             "ni ajustes de impuestos. Solo informativo.",
    )
    receipt_public_currency_id = fields.Many2one(
        "res.currency", compute="_compute_receipt_public_price",
        readonly=True, groups="stock.group_stock_user",
    )
    receipt_has_public_price = fields.Boolean(
        compute="_compute_receipt_public_price",
        readonly=True, groups="stock.group_stock_user",
    )

    @api.depends(
        "product_id.lst_price", "product_id.currency_id", "product_id.uom_id",
        "product_id.company_id", "product_uom", "company_id",
        "picking_id.picking_type_code",
    )
    def _compute_receipt_public_price(self):
        for move in self:
            product = move.product_id.with_context(uom=False)
            available = bool(
                move.picking_id.picking_type_code == "incoming"
                and product
                and (not product.company_id or product.company_id == move.company_id)
            )
            move.receipt_has_public_price = available
            move.receipt_public_currency_id = product.currency_id if available else False
            price = product.lst_price if available else 0.0
            if available and product.uom_id and move.product_uom:
                price = product.uom_id._compute_price(price, move.product_uom)
            move.receipt_public_price = price
