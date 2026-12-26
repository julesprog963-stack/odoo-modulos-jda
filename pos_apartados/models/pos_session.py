from itertools import groupby
import os

from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _loader_params_product_product(self):
        params = super()._loader_params_product_product()
        params.setdefault("context", {})
        params["context"]["bin_size"] = True
        return params

    def _records_with_existing_image(self, model, field, res_ids):
        if not res_ids:
            return set()
        attachments = self.env["ir.attachment"].sudo().search(
            [
                ("res_model", "=", model),
                ("res_field", "=", field),
                ("res_id", "in", list(res_ids)),
            ]
        )
        result = set()
        for attachment in attachments:
            if not attachment.store_fname or os.path.isfile(
                attachment._full_path(attachment.store_fname)
            ):
                result.add(attachment.res_id)
        return result

    def _get_pos_ui_product_product(self, params):
        search_params = dict(params["search_params"])
        search_params["fields"] = [
            field for field in search_params.get("fields", []) if field != "image_128"
        ]
        pos_session = self.with_context(**params.get("context", {}))
        products = pos_session.config_id.get_limited_products_loading(search_params["fields"])
        template_ids = {
            product["product_tmpl_id"][0]
            for product in products
            if product.get("product_tmpl_id")
        }
        product_ids = {product["id"] for product in products}
        templates_with_image = self._records_with_existing_image(
            "product.template", "image_128", template_ids
        )
        variants_with_image = self._records_with_existing_image(
            "product.product", "image_variant_128", product_ids
        )
        for product in products:
            template_id = product["product_tmpl_id"][0] if product.get("product_tmpl_id") else False
            product["image_128"] = (
                template_id in templates_with_image or product["id"] in variants_with_image
            )
        pos_session._process_pos_ui_product_product(products)
        return products

    def _get_pos_ui_pos_category(self, params):
        search_params = dict(params["search_params"])
        search_params["fields"] = [
            field for field in search_params.get("fields", []) if field != "has_image"
        ]
        categories = self.env["pos.category"].search_read(**search_params)
        categories_with_image = self._records_with_existing_image(
            "pos.category", "image_128", {category["id"] for category in categories}
        )
        for category in categories:
            category["has_image"] = category["id"] in categories_with_image
        return categories

    def _get_attributes_by_ptal_id(self):
        product_attributes = self.env["product.attribute"].search_fetch(
            [("create_variant", "=", "no_variant")],
            ["name", "display_type"],
        )
        product_template_attribute_values = self.env["product.template.attribute.value"].search_fetch(
            [("attribute_id", "in", product_attributes.ids)],
            ["attribute_id", "attribute_line_id", "product_attribute_value_id", "price_extra"],
        )
        product_template_attribute_values.product_attribute_value_id.fetch(
            ["name", "is_custom", "html_color"]
        )

        key1 = lambda ptav: (ptav.attribute_line_id.id, ptav.attribute_id.id)
        key2 = lambda ptav: (ptav.attribute_line_id.id, ptav.attribute_id)
        result = {}
        for key, group in groupby(sorted(product_template_attribute_values, key=key1), key=key2):
            attribute_line_id, attribute = key
            values = []
            for ptav in list(group):
                if not ptav.ptav_active:
                    continue
                value = ptav.product_attribute_value_id.read(
                    ["name", "is_custom", "html_color"]
                )[0]
                value.update(
                    {
                        "image": False,
                        "price_extra": ptav.price_extra,
                        "id": ptav.id,
                    }
                )
                values.append(value)
            result[attribute_line_id] = {
                "id": attribute_line_id,
                "name": attribute.name,
                "display_type": attribute.display_type,
                "values": values,
                "sequence": attribute.sequence,
            }

        return result
