from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT, get_lang
from odoo.tools.float_utils import float_compare, float_is_zero, float_round

LINE_QTY = object()


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        result = super().onchange_partner_id()
        for order in self:
            order.order_line.filtered(lambda line: line.product_id and not line.display_type)._onchange_vendor_context()
        return result

    def write(self, vals):
        partner_changed = 'partner_id' in vals
        result = super().write(vals)
        if partner_changed:
            lines = self.mapped('order_line').filtered(
                lambda line: line.product_id
                and not line.display_type
                and not line.invoice_lines
                and line.state not in ('purchase', 'done', 'cancel')
            )
            for line in lines:
                seller = line._select_vendor_supplierinfo(quantity=None)
                line.vendor_supplierinfo_id = seller
                line._sync_uom_with_supplier(seller)
            lines._compute_tax_id()
            lines._compute_price_unit_and_date_planned_and_name()
        return result


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    vendor_supplierinfo_id = fields.Many2one(
        'product.supplierinfo',
        string='Vendor Pricelist',
        compute='_compute_vendor_supplierinfo_id',
        store=True,
        copy=False,
    )
    vendor_purchase_uom_id = fields.Many2one(
        'uom.uom',
        string='Vendor Purchase UoM',
        compute='_compute_vendor_purchase_info',
        store=True,
    )
    vendor_pack_qty = fields.Float(
        string='Vendor Pack Qty',
        digits='Product Unit of Measure',
        compute='_compute_vendor_purchase_info',
        store=True,
    )
    round_to_vendor_pack = fields.Boolean(
        string='Require Pack Multiple',
        compute='_compute_vendor_purchase_info',
        store=True,
    )
    vendor_uom_equivalence_label = fields.Char(
        string='Equivalence',
        compute='_compute_vendor_purchase_info',
        store=True,
    )
    supplier_uom_trace_supplier_id = fields.Many2one(
        'res.partner',
        string='Trace Vendor',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_purchase_uom_id = fields.Many2one(
        'uom.uom',
        string='Trace Purchase UoM',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_pack_qty = fields.Float(
        string='Trace Pack Qty',
        digits='Product Unit of Measure',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_purchase_qty = fields.Float(
        string='Trace Purchase Qty',
        digits='Product Unit of Measure',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_base_uom_id = fields.Many2one(
        'uom.uom',
        string='Trace Base UoM',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_base_qty = fields.Float(
        string='Trace Base Qty',
        digits='Product Unit of Measure',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_price_unit_vendor_uom = fields.Float(
        string='Trace Price per Vendor UoM',
        digits='Product Price',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_price_unit_base_uom = fields.Float(
        string='Trace Price per Base UoM',
        digits='Product Price',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )
    supplier_uom_trace_label = fields.Char(
        string='Supplier UoM Trace',
        compute='_compute_supplier_uom_trace',
        store=True,
        copy=False,
    )

    @api.depends('product_id', 'product_qty', 'product_uom', 'company_id', 'order_id.partner_id', 'order_id.date_order')
    def _compute_vendor_supplierinfo_id(self):
        for line in self:
            if not line.product_id or not line.company_id or line.display_type:
                line.vendor_supplierinfo_id = False
                continue
            line.vendor_supplierinfo_id = line._select_vendor_supplierinfo()

    @api.depends('vendor_supplierinfo_id', 'product_id', 'product_uom')
    def _compute_vendor_purchase_info(self):
        for line in self:
            if line.display_type or not line.product_id:
                line.vendor_purchase_uom_id = False
                line.vendor_pack_qty = 0.0
                line.round_to_vendor_pack = False
                line.vendor_uom_equivalence_label = False
                continue

            seller = line.vendor_supplierinfo_id
            info = line._get_vendor_purchase_info_dict(seller)
            line.vendor_purchase_uom_id = info['vendor_purchase_uom_id']
            line.vendor_pack_qty = info['vendor_pack_qty']
            line.round_to_vendor_pack = info['round_to_vendor_pack']
            line.vendor_uom_equivalence_label = info['vendor_uom_equivalence_label']

    @api.depends(
        'vendor_supplierinfo_id',
        'product_id',
        'product_qty',
        'product_uom',
        'price_unit',
        'currency_id',
    )
    def _compute_supplier_uom_trace(self):
        trace_fields = [
            'supplier_uom_trace_supplier_id',
            'supplier_uom_trace_purchase_uom_id',
            'supplier_uom_trace_pack_qty',
            'supplier_uom_trace_purchase_qty',
            'supplier_uom_trace_base_uom_id',
            'supplier_uom_trace_base_qty',
            'supplier_uom_trace_price_unit_vendor_uom',
            'supplier_uom_trace_price_unit_base_uom',
            'supplier_uom_trace_label',
        ]
        for line in self:
            if line.display_type or not line.product_id:
                line.update(dict.fromkeys(trace_fields, False))
                line.supplier_uom_trace_pack_qty = 0.0
                line.supplier_uom_trace_purchase_qty = 0.0
                line.supplier_uom_trace_base_qty = 0.0
                line.supplier_uom_trace_price_unit_vendor_uom = 0.0
                line.supplier_uom_trace_price_unit_base_uom = 0.0
                continue

            line.update(line._get_supplier_uom_trace_values())

    def _get_vendor_purchase_info_dict(self, seller=False):
        self.ensure_one()
        line_uom = self.product_uom or self.product_id.uom_po_id or self.product_id.uom_id
        base_uom = self.product_id.uom_id

        if seller:
            vendor_uom = seller._get_purchase_uom()
            pack_qty = seller.vendor_pack_qty or vendor_uom._compute_quantity(1.0, base_uom, round=False)
            label = seller.vendor_uom_equivalence or _(
                "1 %(vendor_uom)s = %(qty)s %(base_uom)s",
                vendor_uom=vendor_uom.display_name,
                qty=f'{pack_qty:g}',
                base_uom=base_uom.display_name,
            )
            return {
                'vendor_purchase_uom_id': vendor_uom,
                'vendor_pack_qty': pack_qty,
                'round_to_vendor_pack': seller.round_to_vendor_pack,
                'vendor_uom_equivalence_label': label,
            }

        if not line_uom or line_uom.category_id != base_uom.category_id:
            return {
                'vendor_purchase_uom_id': False,
                'vendor_pack_qty': 0.0,
                'round_to_vendor_pack': False,
                'vendor_uom_equivalence_label': False,
            }

        pack_qty = line_uom._compute_quantity(1.0, base_uom, round=False)
        return {
            'vendor_purchase_uom_id': line_uom,
            'vendor_pack_qty': pack_qty,
            'round_to_vendor_pack': False,
            'vendor_uom_equivalence_label': _(
                "1 %(vendor_uom)s = %(qty)s %(base_uom)s",
                vendor_uom=line_uom.display_name,
                qty=f'{pack_qty:g}',
                base_uom=base_uom.display_name,
            ),
        }

    def _get_empty_supplier_uom_trace_values(self):
        self.ensure_one()
        return {
            'supplier_uom_trace_supplier_id': False,
            'supplier_uom_trace_purchase_uom_id': False,
            'supplier_uom_trace_pack_qty': 0.0,
            'supplier_uom_trace_purchase_qty': 0.0,
            'supplier_uom_trace_base_uom_id': False,
            'supplier_uom_trace_base_qty': 0.0,
            'supplier_uom_trace_price_unit_vendor_uom': 0.0,
            'supplier_uom_trace_price_unit_base_uom': 0.0,
            'supplier_uom_trace_label': False,
        }

    def _should_store_supplier_uom_trace(self, seller=False):
        self.ensure_one()
        seller = seller or self.vendor_supplierinfo_id
        return bool(seller and seller.vendor_purchase_uom_id)

    def _format_trace_price(self, amount):
        self.ensure_one()
        currency = self.currency_id or self.company_id.currency_id
        formatted = f'{amount:,.2f}'
        if not currency:
            return formatted
        if currency.position == 'after':
            return f'{formatted}{currency.symbol}'
        return f'{currency.symbol}{formatted}'

    def _build_supplier_uom_trace_label(self, purchase_uom, pack_qty, base_uom, price_vendor, price_base):
        self.ensure_one()
        equivalence = _(
            "1 %(purchase_uom)s = %(qty)s %(base_uom)s",
            purchase_uom=purchase_uom.display_name,
            qty=f'{pack_qty:g}',
            base_uom=base_uom.display_name,
        )
        return _(
            "%(equivalence)s | %(vendor_price)s per %(purchase_uom)s | %(base_price)s per %(base_uom)s base",
            equivalence=equivalence,
            vendor_price=self._format_trace_price(price_vendor),
            purchase_uom=purchase_uom.display_name,
            base_price=self._format_trace_price(price_base),
            base_uom=base_uom.display_name,
        )

    def _get_supplier_uom_trace_values(self, seller=False):
        self.ensure_one()
        seller = seller or self.vendor_supplierinfo_id
        if not self.product_id or not self._should_store_supplier_uom_trace(seller):
            return self._get_empty_supplier_uom_trace_values()

        purchase_uom = seller._get_purchase_uom()
        base_uom = self.product_id.uom_id
        line_uom = self.product_uom or purchase_uom
        if not purchase_uom or not base_uom or not line_uom:
            return self._get_empty_supplier_uom_trace_values()
        if purchase_uom.category_id != base_uom.category_id or line_uom.category_id != base_uom.category_id:
            return self._get_empty_supplier_uom_trace_values()

        purchase_qty = line_uom._compute_quantity(self.product_qty, purchase_uom, round=False)
        base_qty = line_uom._compute_quantity(self.product_qty, base_uom, round=False)
        price_vendor = line_uom._compute_price(self.price_unit, purchase_uom)
        price_base = purchase_uom._compute_price(price_vendor, base_uom)
        pack_qty = seller.vendor_pack_qty or purchase_uom._compute_quantity(1.0, base_uom, round=False)

        return {
            'supplier_uom_trace_supplier_id': seller.partner_id.id,
            'supplier_uom_trace_purchase_uom_id': purchase_uom.id,
            'supplier_uom_trace_pack_qty': pack_qty,
            'supplier_uom_trace_purchase_qty': purchase_qty,
            'supplier_uom_trace_base_uom_id': base_uom.id,
            'supplier_uom_trace_base_qty': base_qty,
            'supplier_uom_trace_price_unit_vendor_uom': price_vendor,
            'supplier_uom_trace_price_unit_base_uom': price_base,
            'supplier_uom_trace_label': self._build_supplier_uom_trace_label(
                purchase_uom,
                pack_qty,
                base_uom,
                price_vendor,
                price_base,
            ),
        }

    def _get_stock_move_supplier_uom_trace_values(self, product_uom_qty, product_uom):
        self.ensure_one()
        if not self.supplier_uom_trace_purchase_uom_id:
            return {}

        base_uom = self.supplier_uom_trace_base_uom_id or self.product_id.uom_id
        move_base_qty = product_uom._compute_quantity(product_uom_qty, base_uom, round=False)
        move_purchase_qty = base_uom._compute_quantity(
            move_base_qty,
            self.supplier_uom_trace_purchase_uom_id,
            round=False,
        )
        return {
            'supplier_uom_trace_supplier_id': self.supplier_uom_trace_supplier_id.id,
            'supplier_uom_trace_purchase_uom_id': self.supplier_uom_trace_purchase_uom_id.id,
            'supplier_uom_trace_pack_qty': self.supplier_uom_trace_pack_qty,
            'supplier_uom_trace_purchase_qty': move_purchase_qty,
            'supplier_uom_trace_base_uom_id': base_uom.id,
            'supplier_uom_trace_base_qty': move_base_qty,
            'supplier_uom_trace_price_unit_vendor_uom': self.supplier_uom_trace_price_unit_vendor_uom,
            'supplier_uom_trace_price_unit_base_uom': self.supplier_uom_trace_price_unit_base_uom,
            'supplier_uom_trace_label': self.supplier_uom_trace_label,
        }

    def _get_account_move_line_supplier_uom_trace_values(self, values):
        self.ensure_one()
        if not self.supplier_uom_trace_purchase_uom_id:
            return {}

        base_uom = self.supplier_uom_trace_base_uom_id or self.product_id.uom_id
        invoice_uom = self.env['uom.uom'].browse(values['product_uom_id']) if values.get('product_uom_id') else self.product_uom
        invoice_uom = invoice_uom or self.supplier_uom_trace_purchase_uom_id
        purchase_qty = invoice_uom._compute_quantity(
            values.get('quantity', 0.0),
            self.supplier_uom_trace_purchase_uom_id,
            round=False,
        )
        base_qty = invoice_uom._compute_quantity(
            values.get('quantity', 0.0),
            base_uom,
            round=False,
        )
        price_vendor = invoice_uom._compute_price(
            values.get('price_unit', 0.0),
            self.supplier_uom_trace_purchase_uom_id,
        )
        price_base = self.supplier_uom_trace_purchase_uom_id._compute_price(price_vendor, base_uom)
        return {
            'supplier_uom_trace_supplier_id': self.supplier_uom_trace_supplier_id.id,
            'supplier_uom_trace_purchase_uom_id': self.supplier_uom_trace_purchase_uom_id.id,
            'supplier_uom_trace_pack_qty': self.supplier_uom_trace_pack_qty,
            'supplier_uom_trace_purchase_qty': purchase_qty,
            'supplier_uom_trace_base_uom_id': base_uom.id,
            'supplier_uom_trace_base_qty': base_qty,
            'supplier_uom_trace_price_unit_vendor_uom': price_vendor,
            'supplier_uom_trace_price_unit_base_uom': price_base,
            'supplier_uom_trace_label': self.supplier_uom_trace_label,
        }

    def _get_supplier_purchase_uom(self, seller):
        self.ensure_one()
        if seller:
            return seller._get_purchase_uom()
        return self.product_id.uom_po_id or self.product_id.uom_id

    def _select_vendor_supplierinfo(self, quantity=LINE_QTY, uom=None, ordered_by='price_discounted', params=None):
        self.ensure_one()
        if not self.product_id or not self.company_id:
            return self.env['product.supplierinfo']

        partner = self.partner_id
        base_uom = self.product_id.uom_id
        order_date = self.order_id.date_order and self.order_id.date_order.date() or fields.Date.context_today(self)
        quantity = self.product_qty if quantity is LINE_QTY else quantity
        uom = uom or self.product_uom or self.product_id.uom_po_id or self.product_id.uom_id
        params = params or self._get_select_sellers_params()
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')

        sellers = self.product_id.with_company(self.company_id)._prepare_sellers(params=params)
        matched_sellers = self.env['product.supplierinfo']
        for seller in sellers:
            seller_uom = seller._get_purchase_uom()
            if base_uom and seller_uom and seller_uom.category_id != base_uom.category_id:
                continue
            quantity_in_seller_uom = quantity
            if quantity_in_seller_uom and uom and seller_uom and uom != seller_uom:
                if uom.category_id != seller_uom.category_id:
                    continue
                quantity_in_seller_uom = uom._compute_quantity(quantity_in_seller_uom, seller_uom)

            if seller.date_start and seller.date_start > order_date:
                continue
            if seller.date_end and seller.date_end < order_date:
                continue
            if partner and seller.partner_id not in [partner, partner.parent_id]:
                continue
            if quantity is not None and float_compare(quantity_in_seller_uom, seller.min_qty, precision_digits=precision) == -1:
                continue
            if seller.product_id and seller.product_id != self.product_id:
                continue
            matched_sellers |= seller

        if not matched_sellers:
            return self.env['product.supplierinfo']

        sort_key = ('price_discounted', 'sequence', 'id')
        if ordered_by != 'price_discounted':
            sort_key = (ordered_by, 'price_discounted', 'sequence', 'id')

        def sort_function(record):
            values = {
                'price_discounted': record.currency_id._convert(
                    record.price_discounted,
                    record.env.company.currency_id,
                    record.env.company,
                    order_date,
                    round=False,
                ),
            }
            return [values.get(key, record[key]) for key in sort_key]

        result = self.env['product.supplierinfo']
        for seller in matched_sellers:
            if not result or result.partner_id == seller.partner_id:
                result |= seller
        return result.sorted(sort_function)[:1]

    def _sync_uom_with_supplier(self, seller, preserve_quantity=True):
        self.ensure_one()
        target_uom = self._get_supplier_purchase_uom(seller)
        if not target_uom:
            return

        if preserve_quantity and self.product_uom and self.product_uom != target_uom and self.product_qty:
            self.product_qty = self.product_uom._compute_quantity(self.product_qty, target_uom, round=False)
        self.product_uom = target_uom

    def _onchange_vendor_context(self):
        for line in self:
            if not line.product_id or line.display_type:
                continue
            seller = line._select_vendor_supplierinfo(quantity=None)
            line.vendor_supplierinfo_id = seller
            line._sync_uom_with_supplier(seller)
            line._compute_tax_id()
            line._compute_price_unit_and_date_planned_and_name()

    def _get_pack_multiple_error_message(self):
        self.ensure_one()
        return _(
            "The quantity for %(product)s must be a multiple of %(pack_qty)s %(base_uom)s (%(equivalence)s).",
            product=self.product_id.display_name,
            pack_qty=f'{self.vendor_pack_qty:g}',
            base_uom=self.product_id.uom_id.display_name,
            equivalence=self.vendor_uom_equivalence_label,
        )

    def _is_valid_vendor_pack_multiple(self):
        self.ensure_one()
        if not self.round_to_vendor_pack or not self.vendor_pack_qty or not self.product_uom or not self.product_id:
            return True

        base_qty = self.product_uom._compute_quantity(self.product_qty, self.product_id.uom_id, round=False)
        multiple = base_qty / self.vendor_pack_qty
        precision_rounding = max(self.product_id.uom_id.rounding / self.vendor_pack_qty, 1e-9)
        return float_is_zero(multiple - round(multiple), precision_rounding=precision_rounding)

    @api.onchange('product_id')
    def onchange_product_id(self):
        result = super().onchange_product_id()
        for line in self.filtered('product_id'):
            line.vendor_supplierinfo_id = line._select_vendor_supplierinfo(quantity=None)
        return result

    @api.onchange('partner_id')
    def _onchange_partner_id_vendor_supplierinfo(self):
        self._onchange_vendor_context()

    @api.onchange('product_qty', 'product_uom')
    def _onchange_vendor_pack_multiple(self):
        for line in self.filtered(lambda current: current.product_id and current.round_to_vendor_pack):
            if not line._is_valid_vendor_pack_multiple():
                return {
                    'warning': {
                        'title': _('Invalid vendor quantity'),
                        'message': line._get_pack_multiple_error_message(),
                    },
                }
        return {}

    def _product_id_change(self):
        super()._product_id_change()
        for line in self.filtered('product_id'):
            seller = line._select_vendor_supplierinfo(quantity=None)
            line.vendor_supplierinfo_id = seller
            line._sync_uom_with_supplier(seller, preserve_quantity=False)

    def _suggest_quantity(self):
        for line in self:
            if not line.product_id:
                continue

            seller = line._select_vendor_supplierinfo(quantity=None, ordered_by='min_qty')
            line.vendor_supplierinfo_id = seller
            if seller:
                line.product_uom = line._get_supplier_purchase_uom(seller)
                line.product_qty = seller.min_qty or 1.0
            else:
                line.product_uom = line.product_id.uom_po_id or line.product_id.uom_id
                line.product_qty = 1.0

    @api.depends('product_id', 'product_qty', 'product_uom', 'company_id', 'order_id.partner_id', 'order_id.date_order')
    def _compute_price_unit_and_date_planned_and_name(self):
        for line in self:
            if not line.product_id or line.invoice_lines or not line.company_id:
                continue

            params = line._get_select_sellers_params()
            seller = line._select_vendor_supplierinfo(params=params)
            line.vendor_supplierinfo_id = seller
            seller_uom = line._get_supplier_purchase_uom(seller)

            if not line.product_uom:
                line.product_uom = seller_uom

            if seller or not line.date_planned:
                line.date_planned = line._get_date_planned(seller).strftime(DEFAULT_SERVER_DATETIME_FORMAT)

            if not seller:
                line.discount = 0
                unavailable_seller = line.product_id.seller_ids.filtered(
                    lambda supplier: supplier.partner_id == line.order_id.partner_id
                )
                if not unavailable_seller and line.price_unit and line.product_uom == line._origin.product_uom:
                    continue
                po_line_uom = line.product_uom or line.product_id.uom_po_id or line.product_id.uom_id
                price_unit = line.env['account.tax']._fix_tax_included_price_company(
                    line.product_id.uom_id._compute_price(line.product_id.standard_price, po_line_uom),
                    line.product_id.supplier_taxes_id,
                    line.taxes_id,
                    line.company_id,
                )
                price_unit = line.product_id.cost_currency_id._convert(
                    price_unit,
                    line.currency_id,
                    line.company_id,
                    line.date_order or fields.Date.context_today(line),
                    False,
                )
                line.price_unit = float_round(
                    price_unit,
                    precision_digits=max(
                        line.currency_id.decimal_places,
                        self.env['decimal.precision'].precision_get('Product Price'),
                    ),
                )
            else:
                price_unit = line.env['account.tax']._fix_tax_included_price_company(
                    seller.price,
                    line.product_id.supplier_taxes_id,
                    line.taxes_id,
                    line.company_id,
                )
                price_unit = seller.currency_id._convert(
                    price_unit,
                    line.currency_id,
                    line.company_id,
                    line.date_order or fields.Date.context_today(line),
                    False,
                )
                price_unit = float_round(
                    price_unit,
                    precision_digits=max(
                        line.currency_id.decimal_places,
                        self.env['decimal.precision'].precision_get('Product Price'),
                    ),
                )
                line.price_unit = seller_uom._compute_price(price_unit, line.product_uom)
                line.discount = seller.discount or 0.0

            default_names = []
            vendors = line.product_id._prepare_sellers(params=params)
            product_ctx = {'seller_id': None, 'partner_id': None, 'lang': get_lang(line.env, line.partner_id.lang).code}
            default_names.append(line._get_product_purchase_description(line.product_id.with_context(product_ctx)))
            for vendor in vendors:
                product_ctx = {'seller_id': vendor.id, 'lang': get_lang(line.env, line.partner_id.lang).code}
                default_names.append(line._get_product_purchase_description(line.product_id.with_context(product_ctx)))
            if not line.name or line.name in default_names:
                product_ctx = {'seller_id': seller.id, 'lang': get_lang(line.env, line.partner_id.lang).code} if seller else {'seller_id': None, 'lang': get_lang(line.env, line.partner_id.lang).code}
                line.name = line._get_product_purchase_description(line.product_id.with_context(product_ctx))

    @api.constrains('product_qty', 'product_uom', 'vendor_supplierinfo_id', 'round_to_vendor_pack')
    def _check_vendor_pack_multiple(self):
        for line in self.filtered(lambda current: current.product_id and not current.display_type and current.round_to_vendor_pack):
            if not line._is_valid_vendor_pack_multiple():
                raise ValidationError(line._get_pack_multiple_error_message())

    @api.model
    def _prepare_purchase_order_line(self, product_id, product_qty, product_uom, company_id, supplier, po):
        values = super()._prepare_purchase_order_line(product_id, product_qty, product_uom, company_id, supplier, po)
        if not supplier:
            return values

        supplier_uom = supplier._get_purchase_uom()
        if not supplier_uom:
            return values

        supplier_qty = product_uom._compute_quantity(product_qty, supplier_uom, rounding_method='HALF-UP')
        product_taxes = product_id.supplier_taxes_id.filtered(lambda tax: tax.company_id in company_id.parent_ids)
        taxes = po.fiscal_position_id.map_tax(product_taxes)
        price_unit = self.env['account.tax']._fix_tax_included_price_company(
            supplier.price,
            product_taxes,
            taxes,
            company_id,
        ) if supplier else 0.0
        if price_unit and supplier.currency_id != po.currency_id:
            price_unit = supplier.currency_id._convert(
                price_unit,
                po.currency_id,
                po.company_id,
                po.date_order or fields.Date.today(),
            )

        values.update({
            'product_qty': supplier_qty,
            'product_uom': supplier_uom.id,
            'price_unit': price_unit,
            'discount': supplier.discount or 0.0,
        })
        return values

    def _prepare_stock_move_vals(self, picking, price_unit, product_uom_qty, product_uom):
        values = super()._prepare_stock_move_vals(picking, price_unit, product_uom_qty, product_uom)
        values.update(self._get_stock_move_supplier_uom_trace_values(product_uom_qty, product_uom))
        return values

    def _prepare_account_move_line(self, move=False):
        values = super()._prepare_account_move_line(move=move)
        values.update(self._get_account_move_line_supplier_uom_trace_values(values))
        return values
