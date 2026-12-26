from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PricelistItem(models.Model):
    _inherit = "product.pricelist.item"

    # Keep core ordering behavior and place brand rules between product and category.
    _order = "applied_on, min_quantity desc, brand_id desc, categ_id desc, id desc"

    applied_on = fields.Selection(
        selection_add=[("1_z_brand", "Marca")],
        ondelete={"1_z_brand": "set default"},
    )

    brand_id = fields.Many2one(
        comodel_name="product.brand",
        string="Marca",
        ondelete="cascade",
        help="Apply this rule only to products matching the selected brand.",
    )

    @api.model
    def _infer_applied_on(self, values, fallback_applied_on=None):
        """Mirror core inference while supporting brand rules on create/write."""
        return (
            values.get("applied_on")
            or ("0_product_variant" if values.get("product_id") else False)
            or ("1_product" if values.get("product_tmpl_id") else False)
            or ("1_z_brand" if values.get("brand_id") else False)
            or ("2_product_category" if values.get("categ_id") else False)
            or fallback_applied_on
            or "3_global"
        )

    @api.model
    def _normalize_scope_values(self, values, fallback_applied_on=None):
        """Keep scope fields consistent regardless of whether the caller sent applied_on."""
        values = dict(values)
        applied_on = self._infer_applied_on(values, fallback_applied_on=fallback_applied_on)
        values["applied_on"] = applied_on

        if applied_on == "3_global":
            values.update(dict(product_id=None, product_tmpl_id=None, categ_id=None, brand_id=None))
        elif applied_on == "2_product_category":
            values.update(dict(product_id=None, product_tmpl_id=None, brand_id=None))
        elif applied_on == "1_z_brand":
            values.update(dict(product_id=None, product_tmpl_id=None, categ_id=None))
        elif applied_on == "1_product":
            values.update(dict(product_id=None, categ_id=None, brand_id=None))
        elif applied_on == "0_product_variant":
            values.update(dict(categ_id=None, brand_id=None))

        return values

    @api.depends(
        "applied_on",
        "brand_id",
        "categ_id",
        "product_tmpl_id",
        "product_id",
        "compute_price",
        "fixed_price",
        "pricelist_id",
        "percent_price",
        "price_discount",
        "price_surcharge",
    )
    def _compute_name_and_price(self):
        super()._compute_name_and_price()
        for item in self:
            if item.applied_on == "1_z_brand" and item.brand_id:
                item.name = _("Brand: %s", item.brand_id.display_name)

    @api.constrains("product_id", "product_tmpl_id", "categ_id", "brand_id", "applied_on")
    def _check_product_consistency(self):
        super()._check_product_consistency()
        for item in self:
            if item.applied_on == "1_z_brand" and not item.brand_id:
                raise ValidationError(_("Please specify the brand for which this rule should be applied"))

    @api.onchange("product_id", "product_tmpl_id", "categ_id", "brand_id")
    def _onchange_rule_content(self):
        super()._onchange_rule_content()
        if not self.user_has_groups("product.group_sale_pricelist") and not self.env.context.get("default_applied_on", False):
            # Keep behavior of basic pricelists: only explicit template/variant rules, else global.
            brand_rules = self.filtered("brand_id")
            (self - brand_rules).filtered(lambda item: item.applied_on == "1_z_brand").update({"applied_on": "3_global"})

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._normalize_scope_values(values) for values in vals_list]
        return super().create(vals_list)

    def write(self, values):
        if not values:
            return super().write(values)

        if len(self) == 1:
            values = self._normalize_scope_values(values, fallback_applied_on=self.applied_on)
            return super().write(values)

        for item in self:
            item_values = item._normalize_scope_values(values, fallback_applied_on=item.applied_on)
            super(PricelistItem, item).write(item_values)
        return True

    def _is_applicable_for(self, product, qty_in_product_uom):
        self.ensure_one()
        product.ensure_one()
        if self.applied_on == "1_z_brand":
            if self.min_quantity and qty_in_product_uom < self.min_quantity:
                return False
            product_brand = product.brand_id if product._name == "product.template" else product.product_tmpl_id.brand_id
            return bool(self.brand_id and product_brand == self.brand_id)
        return super()._is_applicable_for(product, qty_in_product_uom)
