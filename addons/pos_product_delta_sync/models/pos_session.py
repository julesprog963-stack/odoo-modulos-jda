from odoo import fields, models
from odoo.osv import expression


class PosSession(models.Model):
    _inherit = "pos.session"

    def _get_pos_pricelist_snapshot(self, product_ids):
        params = self._loader_params_product_pricelist()
        pricelists = self.env["product.pricelist"].search_read(
            **params["search_params"]
        )
        for pricelist in pricelists:
            pricelist["items"] = []
        if not pricelists:
            return pricelists

        products = self.env["product.product"].browse(product_ids).exists()
        item_domain = self._product_pricelist_item_domain_by_product(
            products.product_tmpl_id.ids,
            products.ids,
            pricelists,
        )
        pricelist_by_id = {pricelist["id"]: pricelist for pricelist in pricelists}
        items = self.env["product.pricelist.item"].search_read(
            item_domain,
            self._product_pricelist_item_fields(),
        )
        for item in items:
            pricelist_by_id[item["pricelist_id"][0]]["items"].append(item)
        return pricelists

    def _add_multi_barcodes_to_delta_products(self, products):
        if "product.barcode.multi" not in self.env.registry.models:
            return products

        product_ids = [product["id"] for product in products]
        barcode_rows = self.env["product.barcode.multi"].search_read(
            [("product_id", "in", product_ids)], ["name", "product_id"]
        )
        barcodes_by_product = {}
        for row in barcode_rows:
            product_id = row["product_id"][0]
            barcodes_by_product.setdefault(product_id, []).append(row["name"])
        for product in products:
            product["pos_multi_barcodes"] = barcodes_by_product.get(product["id"], [])
        return products

    def get_pos_product_delta(self, last_sync=None, known_product_ids=None):
        self.ensure_one()
        known_product_ids = known_product_ids or []
        sync_cutoff = fields.Datetime.now()
        product_model = self.env["product.product"].with_context(active_test=False)
        available_domain = self.config_id._get_available_product_domain()

        changed_domain = available_domain
        if last_sync:
            changed_domain = expression.AND(
                [
                    available_domain,
                    expression.OR(
                        [
                            [
                                ("write_date", ">", last_sync),
                                ("write_date", "<=", sync_cutoff),
                            ],
                            [
                                ("product_tmpl_id.write_date", ">", last_sync),
                                ("product_tmpl_id.write_date", "<=", sync_cutoff),
                            ],
                        ]
                    ),
                ]
            )

        changed_ids = product_model.search(changed_domain).ids
        products = []
        if changed_ids:
            products = self.get_pos_ui_product_product_by_params(
                {"domain": [("id", "in", changed_ids)]}
            )
            self._add_multi_barcodes_to_delta_products(products)

        removed_ids = []
        still_available_ids = set()
        if known_product_ids:
            still_available_ids = set(
                product_model.search(
                    expression.AND([available_domain, [("id", "in", known_product_ids)]])
                ).ids
            )
            removed_ids = [
                product_id
                for product_id in known_product_ids
                if product_id not in still_available_ids
            ]

        snapshot_product_ids = list(still_available_ids | set(changed_ids))

        return {
            "products": products,
            "removed_product_ids": removed_ids,
            "pricelists": self._get_pos_pricelist_snapshot(snapshot_product_ids),
            "server_time": sync_cutoff,
        }
