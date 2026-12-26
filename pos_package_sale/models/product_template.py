from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    x_allow_package_sale = fields.Boolean(string="Permitir venta por paquete")
    x_package_quantity = fields.Integer(string="Piezas por paquete")
    x_use_package_price = fields.Boolean(string="Usar precio por paquete")
    x_package_price = fields.Float(string="Precio fijo del paquete")
    pos_package_location_id = fields.Many2one(
        "stock.location",
        string="Ubicación interna de salida por paquete",
        domain=[("usage", "=", "internal")],
        help="Ubicación interna desde la que saldrán las ventas POS marcadas como paquete.",
    )
    pos_package_conversion_mode = fields.Selection(
        [
            ("suggest", "Sugerir conversión"),
            ("mandatory", "Conversión obligatoria"),
            ("manual", "Solo manual"),
        ],
        string="Modo de conversión POS",
        default="suggest",
        required=True,
    )
    pos_package_show_on_receipt = fields.Boolean(
        string="Mostrar paquete en ticket",
        default=True,
    )

    @api.onchange("x_allow_package_sale")
    def _onchange_x_allow_package_sale(self):
        if not self.x_allow_package_sale:
            self.x_package_quantity = 0
            self.x_use_package_price = False
            self.x_package_price = 0.0
            self.pos_package_location_id = False

    @api.onchange("x_use_package_price")
    def _onchange_x_use_package_price(self):
        if not self.x_use_package_price:
            self.x_package_price = 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("x_allow_package_sale") is False:
                vals["x_package_quantity"] = 0
                vals["x_use_package_price"] = False
                vals["x_package_price"] = 0.0
                vals["pos_package_location_id"] = False
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("x_allow_package_sale") is False and "x_package_quantity" not in vals:
            vals = dict(
                vals,
                x_package_quantity=0,
                x_use_package_price=False,
                x_package_price=0.0,
                pos_package_location_id=False,
            )
        if vals.get("x_use_package_price") is False and "x_package_price" not in vals:
            vals = dict(vals, x_package_price=0.0)
        return super().write(vals)

    @api.constrains(
        "x_allow_package_sale",
        "x_package_quantity",
        "x_use_package_price",
        "x_package_price",
        "pos_package_location_id",
    )
    def _check_package_sale_configuration(self):
        for template in self:
            if not template.x_allow_package_sale:
                continue
            if template.x_package_quantity <= 1:
                raise ValidationError(
                    _(
                        "Si 'Permitir venta por paquete' está activado, 'Piezas por paquete' debe ser mayor que uno."
                    )
                )
            if not template.pos_package_location_id:
                raise ValidationError(
                    _(
                        "Si 'Permitir venta por paquete' está activado, debes definir la ubicación interna de salida por paquete."
                    )
                )
            if template.pos_package_location_id.usage != "internal":
                raise ValidationError(
                    _(
                        "La ubicación de salida por paquete debe ser una ubicación interna, por ejemplo 'Refaccionaria/Almacén'."
                    )
                )
            if template.x_use_package_price and template.x_package_price <= 0.0:
                raise ValidationError(
                    _("Si 'Usar precio por paquete' está activado, 'Precio fijo del paquete' debe ser mayor que cero.")
                )


class ProductProduct(models.Model):
    _inherit = "product.product"

    x_allow_package_sale = fields.Boolean(
        related="product_tmpl_id.x_allow_package_sale",
        readonly=True,
    )
    x_package_quantity = fields.Integer(
        related="product_tmpl_id.x_package_quantity",
        readonly=True,
    )
    x_use_package_price = fields.Boolean(
        related="product_tmpl_id.x_use_package_price",
        readonly=True,
    )
    x_package_price = fields.Float(
        related="product_tmpl_id.x_package_price",
        readonly=True,
    )
    pos_package_location_id = fields.Many2one(
        related="product_tmpl_id.pos_package_location_id",
        readonly=True,
    )
    pos_package_conversion_mode = fields.Selection(
        related="product_tmpl_id.pos_package_conversion_mode",
        readonly=True,
    )
    pos_package_show_on_receipt = fields.Boolean(
        related="product_tmpl_id.pos_package_show_on_receipt",
        readonly=True,
    )
