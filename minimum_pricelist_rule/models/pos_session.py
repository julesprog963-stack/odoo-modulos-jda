from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_product_pricelist(self):
        params = super()._loader_params_product_pricelist()
        fields = params["search_params"].setdefault("fields", [])
        for field_name in (
            "minimum_rule_active",
            "minimum_rule_amount",
            "minimum_rule_message",
        ):
            if field_name not in fields:
                fields.append(field_name)
        return params

    def _loader_params_res_partner(self):
        params = super()._loader_params_res_partner()
        fields = params["search_params"].setdefault("fields", [])
        if "property_product_pricelist" not in fields:
            fields.append("property_product_pricelist")
        return params
