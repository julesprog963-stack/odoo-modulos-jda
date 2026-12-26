from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    supplier_uom_trace_supplier_id = fields.Many2one(
        'res.partner',
        string='Trace Vendor',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_purchase_uom_id = fields.Many2one(
        'uom.uom',
        string='Trace Purchase UoM',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_pack_qty = fields.Float(
        string='Trace Pack Qty',
        digits='Product Unit of Measure',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_purchase_qty = fields.Float(
        string='Trace Purchase Qty',
        digits='Product Unit of Measure',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_base_uom_id = fields.Many2one(
        'uom.uom',
        string='Trace Base UoM',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_base_qty = fields.Float(
        string='Trace Base Qty',
        digits='Product Unit of Measure',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_price_unit_vendor_uom = fields.Float(
        string='Trace Price per Vendor UoM',
        digits='Product Price',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_price_unit_base_uom = fields.Float(
        string='Trace Price per Base UoM',
        digits='Product Price',
        readonly=True,
        copy=False,
    )
    supplier_uom_trace_label = fields.Char(
        string='Supplier UoM Trace',
        readonly=True,
        copy=False,
    )
