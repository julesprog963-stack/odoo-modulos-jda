from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _get_pos_pricelist_ids(self, extra_pricelist_ids=None):
        """Return the pricelists that can affect the current POS session."""
        pricelist_ids = set(self.config_id.available_pricelist_ids.ids)
        if self.config_id.pricelist_id:
            pricelist_ids.add(self.config_id.pricelist_id.id)
        if extra_pricelist_ids:
            pricelist_ids.update(extra_pricelist_ids)
        return list(pricelist_ids)

    def _expand_brand_pricelist_items_for_pos(self, pricelist_items, products):
        """Convert brand rules into product-template-targeted items for the POS."""
        products_by_brand = {}
        for product in products:
            brand = product.get("brand_id")
            brand_id = brand[0] if isinstance(brand, (list, tuple)) and brand else False
            if brand_id:
                products_by_brand.setdefault(brand_id, []).append(product)

        expanded_items = []
        for item in pricelist_items:
            brand = item.get("brand_id")
            brand_id = brand[0] if isinstance(brand, (list, tuple)) and brand else False
            if not brand_id:
                expanded_items.append(item)
                continue

            for product in products_by_brand.get(brand_id, []):
                expanded_item = dict(item)
                expanded_item["id"] = f"brand-rule-{item['id']}-tmpl-{product['product_tmpl_id'][0]}"
                expanded_item["product_tmpl_id"] = product["product_tmpl_id"]
                expanded_item["product_id"] = False
                expanded_items.append(expanded_item)

        return expanded_items

    def _product_pricelist_item_fields(self):
        fields_list = super()._product_pricelist_item_fields()
        for field_name in ("applied_on", "brand_id"):
            if field_name not in fields_list:
                fields_list.append(field_name)
        return fields_list

    def _loader_params_product_product(self):
        params = super()._loader_params_product_product()
        product_fields = params["search_params"]["fields"]
        if "brand_id" not in product_fields:
            product_fields.append("brand_id")
        return params

    def _prepare_product_pricelists(self, pricelists):
        pricelists = super()._prepare_product_pricelists(pricelists)
        products = (self._context.get("loaded_data") or {}).get("product.product", [])
        if not products:
            return pricelists

        for pricelist in pricelists:
            pricelist["items"] = self._expand_brand_pricelist_items_for_pos(
                pricelist.get("items", []), products
            )
        return pricelists

    def get_pos_ui_product_pricelists_by_ids(self, pricelist_ids):
        params = self._loader_params_product_pricelist()
        params["search_params"]["domain"] = [("id", "in", pricelist_ids)]
        pricelists = self.env["product.pricelist"].search_read(**params["search_params"])
        for pricelist in pricelists:
            if not self.config_id.use_pricelist:
                self.config_id.use_pricelist = True
            self.config_id.available_pricelist_ids += self.env["product.pricelist"].browse(
                pricelist["id"]
            )
            pricelist["items"] = []

        # Pricelists loaded later in the POS do not come with `loaded_data` in the context.
        # Expand brand rules against the products available in this POS session so the frontend
        # never receives a raw brand rule that would be interpreted as global.
        products = self._get_pos_ui_product_product(self._loader_params_product_product())
        return self.with_context(loaded_data={"product.product": products})._prepare_product_pricelists(
            pricelists
        )

    def get_pos_ui_product_pricelist_item_by_product(
        self, product_tmpl_ids, product_ids, pricelist_ids=None
    ):
        pricelist_ids = pricelist_ids or self._get_pos_pricelist_ids()
        products = self.env["product.product"].browse(product_ids).read(
            ["id", "product_tmpl_id", "brand_id"]
        )
        pricelist_item_domain = self._product_pricelist_item_domain_by_product(
            product_tmpl_ids,
            product_ids,
            [{"id": pricelist_id} for pricelist_id in pricelist_ids],
        )
        pricelist_items = self.env["product.pricelist.item"].search_read(
            pricelist_item_domain, self._product_pricelist_item_fields()
        )
        return self._expand_brand_pricelist_items_for_pos(pricelist_items, products)
