from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductSupplierinfo(models.Model):
    _inherit = 'product.supplierinfo'

    vendor_purchase_uom_category_id = fields.Many2one(
        'uom.category',
        string='Vendor Purchase UoM Category',
        compute='_compute_vendor_purchase_uom_category_id',
    )
    vendor_purchase_uom_id = fields.Many2one(
        'uom.uom',
        string='Vendor Purchase UoM',
        domain="[('category_id', '=', vendor_purchase_uom_category_id)]",
        help='Purchase UoM used only for this vendor. Leave empty to fall back to the product purchase UoM.',
    )
    round_to_vendor_pack = fields.Boolean(
        string='Require Pack Multiple',
        help='If enabled, purchase quantities must be a valid multiple of the vendor pack size.',
    )
    vendor_pack_qty = fields.Float(
        string='Vendor Pack Qty',
        digits='Product Unit of Measure',
        compute='_compute_vendor_uom_metrics',
        store=True,
        help='How many base units are contained in 1 vendor purchase UoM.',
    )
    vendor_uom_equivalence = fields.Char(
        string='Equivalence',
        compute='_compute_vendor_uom_metrics',
        store=True,
    )

    @api.depends('vendor_purchase_uom_id', 'product_tmpl_id.uom_id', 'product_id.uom_id')
    def _compute_vendor_uom_metrics(self):
        for supplierinfo in self:
            base_uom = supplierinfo._get_base_uom()
            vendor_uom = supplierinfo._get_purchase_uom()
            if not base_uom or not vendor_uom or vendor_uom.category_id != base_uom.category_id:
                supplierinfo.vendor_pack_qty = 0.0
                supplierinfo.vendor_uom_equivalence = False
                continue

            pack_qty = vendor_uom._compute_quantity(1.0, base_uom, round=False)
            supplierinfo.vendor_pack_qty = pack_qty
            supplierinfo.vendor_uom_equivalence = _(
                "1 %(vendor_uom)s = %(qty)s %(base_uom)s",
                vendor_uom=vendor_uom.display_name,
                qty=f'{pack_qty:g}',
                base_uom=base_uom.display_name,
            )

    @api.depends('product_tmpl_id.uom_id.category_id', 'product_id.uom_id.category_id')
    def _compute_vendor_purchase_uom_category_id(self):
        for supplierinfo in self:
            base_uom = supplierinfo._get_base_uom()
            supplierinfo.vendor_purchase_uom_category_id = base_uom.category_id if base_uom else False

    @api.constrains('vendor_purchase_uom_id', 'product_tmpl_id', 'product_id', 'vendor_pack_qty')
    def _check_vendor_purchase_uom_category(self):
        for supplierinfo in self:
            if not supplierinfo.vendor_purchase_uom_id:
                continue
            base_uom = supplierinfo._get_base_uom()
            if base_uom and supplierinfo.vendor_purchase_uom_id.category_id != base_uom.category_id:
                raise ValidationError(_(
                    "The vendor purchase UoM must belong to the same category as the product base UoM."
                ))
            if supplierinfo.vendor_pack_qty <= 0:
                raise ValidationError(_(
                    "The vendor pack quantity must be greater than zero."
                ))

    def _get_base_uom(self):
        self.ensure_one()
        return self.product_id.uom_id or self.product_tmpl_id.uom_id

    def _get_purchase_uom(self):
        self.ensure_one()
        return self.vendor_purchase_uom_id or self.product_tmpl_id.uom_po_id or self._get_base_uom()
