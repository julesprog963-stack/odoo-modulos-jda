from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    x_has_associated_product = fields.Boolean(string="Tiene producto asociado")
    x_associated_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Producto asociado",
        domain="[('type', '!=', 'service'), ('product_tmpl_id', '!=', id)]",
    )

    @api.onchange("x_has_associated_product")
    def _onchange_x_has_associated_product(self):
        if not self.x_has_associated_product:
            self.x_associated_product_id = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("x_has_associated_product") is False:
                vals["x_associated_product_id"] = False
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("x_has_associated_product") is False and "x_associated_product_id" not in vals:
            vals = dict(vals, x_associated_product_id=False)
        return super().write(vals)

    @api.constrains("x_has_associated_product", "x_associated_product_id")
    def _check_x_associated_product_consistency(self):
        for template in self:
            if not template.x_has_associated_product and template.x_associated_product_id:
                raise ValidationError(
                    "No puede definir un producto asociado si 'Tiene producto asociado' no está marcado."
                )
            if (
                template.x_associated_product_id
                and template.x_associated_product_id.type == "service"
            ):
                raise ValidationError("El producto asociado no puede ser de tipo Servicio.")
            if (
                template.x_associated_product_id
                and template.x_associated_product_id.product_tmpl_id == template
            ):
                raise ValidationError("El producto asociado no puede ser el mismo producto.")


class ProductProduct(models.Model):
    _inherit = "product.product"

    x_has_associated_product = fields.Boolean(
        related="product_tmpl_id.x_has_associated_product",
        readonly=True,
    )
    x_associated_product_id = fields.Many2one(
        comodel_name="product.product",
        related="product_tmpl_id.x_associated_product_id",
        readonly=True,
    )
