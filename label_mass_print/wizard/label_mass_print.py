# -*- coding: utf-8 -*-
# Part of Custom. See LICENSE file for full copyright and licensing details.

from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class LabelMassPrintLine(models.TransientModel):
    """
    Línea del wizard de impresión masiva.
    Trabaja exclusivamente con product.product (variantes) para garantizar
    que cada cantidad quede asociada a un producto imprimible y barcode concreto.
    """
    _name = 'label.mass.print.line'
    _description = 'Línea de impresión masiva de etiquetas'
    _order = 'sequence, id'

    wizard_id = fields.Many2one(
        comodel_name='label.mass.print',
        string='Wizard',
        required=True,
        ondelete='cascade',
    )
    sequence = fields.Integer(default=10)

    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Variante de producto',
        required=True,
        domain=[('active', '=', True)],
        index=True,
    )
    product_name = fields.Char(
        string='Producto',
        related='product_id.display_name',
        store=False,
        readonly=True,
    )
    barcode = fields.Char(
        string='Código de barras',
        related='product_id.barcode',
        store=False,
        readonly=True,
    )
    quantity = fields.Integer(
        string='Cantidad',
        default=1,
        required=True,
    )

    # ------------------------------------------------------------------
    # Constrains
    # ------------------------------------------------------------------

    @api.constrains('quantity')
    def _check_quantity(self):
        """Garantiza que la cantidad a imprimir sea al menos 1."""
        for line in self:
            if line.quantity < 1:
                raise ValidationError(
                    _('La cantidad de etiquetas para "%s" debe ser mayor o igual a 1.')
                    % line.product_id.display_name
                )

    # ------------------------------------------------------------------
    # Onchange
    # ------------------------------------------------------------------

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Verifica que el producto seleccionado esté activo al editar inline."""
        if self.product_id and not self.product_id.active:
            return {
                'warning': {
                    'title': _('Producto archivado'),
                    'message': _(
                        'El producto "%s" está archivado. '
                        'Desarchívalo antes de imprimir su etiqueta.'
                    ) % self.product_id.display_name,
                }
            }

    def _get_product_catalog_lines_data(self, **kwargs):
        wizard = self[:1].wizard_id
        product = self[:1].product_id
        price = wizard._get_catalog_prices(product).get(product.id, 0.0) if wizard and product else 0.0
        return {
            'quantity': sum(self.mapped('quantity')),
            'price': price,
            'readOnly': False,
        }


class LabelMassPrint(models.TransientModel):
    """
    Wizard maestro de impresión masiva de etiquetas.

    Flujo de impresión:
    1.  El usuario selecciona variantes de producto y cantidades en las líneas.
    2.  action_print_labels() valida y construye un product.label.layout temporal
        únicamente para reutilizar su _prepare_report_data() (resolución de xml_id,
        pricelist, extra_html).
    3.  Se reemplaza data['quantity_by_product'] con las cantidades de las líneas.
    4.  Se llama directamente a env.ref(xml_id).report_action(None, data=data).
        No se llama a layout.process() para evitar que sobrescriba las cantidades.
    """
    _name = 'label.mass.print'
    _inherit = ['product.catalog.mixin']
    _description = 'Impresión masiva de etiquetas de productos'

    company_id = fields.Many2one(
        'res.company', default=lambda self: self.env.company,
        required=True, readonly=True,
    )
    state = fields.Selection(
        [('draft', 'Draft')], default='draft', required=True, readonly=True,
    )

    line_ids = fields.One2many(
        comodel_name='label.mass.print.line',
        inverse_name='wizard_id',
        string='Productos a imprimir',
    )
    print_format = fields.Selection(
        selection=[
            ('dymo', 'Dymo'),
            ('2x7xprice', '2 x 7 con precio'),
            ('4x7xprice', '4 x 7 con precio'),
            ('4x12', '4 x 12'),
            ('4x12xprice', '4 x 12 con precio'),
            ('zpl', 'Etiquetas ZPL'),
            ('zplxprice', 'Etiquetas ZPL con precio'),
        ],
        string='Formato',
        default='2x7xprice',
        required=True,
    )
    pricelist_id = fields.Many2one(
        comodel_name='product.pricelist',
        string='Lista de precios',
        check_company=True,
        domain="[('company_id', 'in', [False, company_id])]",
    )
    extra_html = fields.Html(
        string='Contenido adicional',
        default='',
    )

    @api.model_create_multi
    def create(self, vals_list):
        """El catálogo obliga a guardar un wizard nuevo antes de abrirse."""
        for vals in vals_list:
            vals.setdefault('company_id', self.env.company.id)
            vals.setdefault('state', 'draft')
        return super().create(vals_list)

    # Catálogo estándar de Odoo, igual que en Ventas y Compras.
    def _get_product_catalog_domain(self):
        self.ensure_one()
        return [('active', '=', True)]

    def _get_action_add_from_catalog_extra_context(self):
        """Campos que consume el cliente web del catálogo estándar."""
        currency = self.pricelist_id.currency_id if self.pricelist_id else self.company_id.currency_id
        return {
            **super()._get_action_add_from_catalog_extra_context(),
            'order_id': self.id,
            'product_catalog_currency_id': currency.id,
            'product_catalog_digits': [16, currency.decimal_places],
            'precision': currency.decimal_places,
        }

    def _default_order_line_values(self):
        return super()._default_order_line_values()

    def _get_product_catalog_order_data(self, products, **kwargs):
        data = super()._get_product_catalog_order_data(products, **kwargs)
        prices = self._get_catalog_prices(products)
        for product in products:
            data[product.id]['price'] = prices.get(product.id, product.lst_price)
        return data

    def _get_catalog_prices(self, products):
        """Return the unit prices displayed by the product catalog.

        The catalog is informational for this wizard: quantities are label
        quantities, not sale amounts.  Prices should nevertheless reflect the
        selected pricelist, or the product's Sales Price when no pricelist was
        selected.
        """
        self.ensure_one()
        products = products.with_company(self.company_id)
        if self.pricelist_id:
            return self.pricelist_id.with_company(self.company_id)._get_products_price(
                products,
                quantity=1.0,
                currency=self.pricelist_id.currency_id,
                date=fields.Date.context_today(self),
            )
        return {product.id: product.lst_price for product in products}

    def _get_product_catalog_record_lines(self, product_ids):
        self.ensure_one()
        grouped_lines = defaultdict(lambda: self.env['label.mass.print.line'])
        for line in self.line_ids.filtered(lambda line: line.product_id.id in product_ids):
            grouped_lines[line.product_id] |= line
        return grouped_lines

    def _update_order_line_info(self, product_id, quantity, **kwargs):
        """Sincroniza la cantidad del catálogo con las líneas del wizard."""
        self.ensure_one()
        try:
            quantity_float = float(quantity)
        except (TypeError, ValueError):
            raise ValidationError(_('La cantidad de etiquetas debe ser un número entero.'))
        if not quantity_float.is_integer():
            raise ValidationError(_('La cantidad de etiquetas debe ser un número entero.'))
        quantity = int(quantity_float)
        lines = self.line_ids.filtered(lambda line: line.product_id.id == product_id)
        if quantity <= 0:
            lines.unlink()
        elif lines:
            lines[0].quantity = quantity
            lines[1:].unlink()
        else:
            self.env['label.mass.print.line'].create({
                'wizard_id': self.id,
                'product_id': product_id,
                'quantity': quantity,
                'sequence': max(self.line_ids.mapped('sequence'), default=0) + 10,
            })
        return 0

    # ------------------------------------------------------------------
    # Computed / helpers
    # ------------------------------------------------------------------

    def _get_quantity_by_product(self):
        """
        Construye el diccionario {str(product_id): cantidad} desde las líneas
        del wizard. Las claves son STRING para que coincidan con la consulta
        str(product.id) que hacen las plantillas QWeb estándar de Odoo.
        Si un producto aparece más de una vez, acumula.
        """
        qty_map = {}
        for line in self.line_ids:
            pid = str(line.product_id.id)
            qty_map[pid] = qty_map.get(pid, 0) + line.quantity
        return qty_map

    def _validate_lines(self):
        """Validaciones previas a la impresión."""
        self.ensure_one()
        if not self.line_ids:
            raise UserError(
                _('Agrega al menos un producto antes de imprimir etiquetas.')
            )
        if not self.print_format:
            raise UserError(_('Selecciona un formato de etiqueta.'))

        # Verificar productos archivados que pudieran haberse colado
        archived = self.line_ids.filtered(
            lambda l: not l.product_id.active
        )
        if archived:
            names = ', '.join(archived.mapped('product_id.display_name'))
            raise UserError(
                _('Los siguientes productos están archivados y no se pueden imprimir: %s')
                % names
            )

    def _build_layout_wizard(self):
        """
        Crea un product.label.layout temporal para delegar la resolución
        del xml_id del reporte y la construcción del data dict base.
        Devuelve (xml_id, data) tras reemplazar quantity_by_product.
        """
        product_ids = self.line_ids.mapped('product_id').ids

        layout = self.env['product.label.layout'].create({
            'print_format': self.print_format,
            'custom_quantity': 1,          # valor dummy; se sustituye abajo
            'product_ids': [(6, 0, product_ids)],
            'pricelist_id': self.pricelist_id.id if self.pricelist_id else False,
            'extra_html': self.extra_html or '',
        })

        xml_id, data = layout._prepare_report_data()

        # ─── Punto crítico: reemplazar las cantidades ──────────────────
        # _prepare_report_data() genera {product_id: custom_quantity} (=1)
        # para todos los productos. Lo sustituimos por las cantidades reales
        # definidas línea a línea en este wizard.
        data['quantity_by_product'] = self._get_quantity_by_product()
        # ──────────────────────────────────────────────────────────────

        return xml_id, data

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_print_labels(self):
        """
        Punto de entrada del botón 'Imprimir etiquetas'.
        Valida, construye el data dict con cantidades individuales
        y lanza el report_action directamente (sin pasar por .process()).
        """
        self.ensure_one()
        self._validate_lines()

        xml_id, data = self._build_layout_wizard()

        if not xml_id:
            raise UserError(
                _('No se encontró plantilla de reporte para el formato "%s".')
                % self.print_format
            )

        report_action = self.env.ref(xml_id).report_action(
            None, data=data, config=False
        )
        report_action['close_on_report_download'] = True
        return report_action

    def action_clear_lines(self):
        """Elimina todas las líneas del wizard."""
        self.ensure_one()
        self.line_ids.unlink()
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
