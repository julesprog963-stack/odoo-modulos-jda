from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    purchase_product_search = fields.Char(
        string="Buscar producto en esta orden",
        compute="_compute_purchase_product_search",
        inverse="_inverse_purchase_product_search",
        help="Filtro temporal por nombre, descripción, referencia interna o código de barras. No modifica la orden.",
    )

    def _compute_purchase_product_search(self):
        for order in self:
            order.purchase_product_search = False

    def _inverse_purchase_product_search(self):
        return None


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    purchase_search_text = fields.Char(compute="_compute_purchase_search_text")

    @api.depends(
        "name", "product_id", "product_id.name", "product_id.default_code", "product_id.barcode",
        "order_id.partner_id", "company_id", "product_id.seller_ids.product_code",
        "product_id.seller_ids.product_name", "product_id.seller_ids.partner_id",
    )
    def _compute_purchase_search_text(self):
        for line in self:
            product = line.product_id
            terms = [line.name, product.display_name, product.default_code, product.barcode]
            if product and "barcode_ids" in product._fields:
                terms.extend(product.barcode_ids.mapped("name"))
            partner = line.order_id.partner_id.commercial_partner_id
            if product and partner:
                sellers = product.seller_ids.filtered(lambda seller:
                    seller.partner_id.commercial_partner_id == partner
                    and (not seller.product_id or seller.product_id == product)
                    and (not seller.company_id or seller.company_id == line.company_id))
                terms.extend(sellers.mapped("product_code"))
                terms.extend(sellers.mapped("product_name"))
            line.purchase_search_text = " ".join(str(term) for term in terms if term)
