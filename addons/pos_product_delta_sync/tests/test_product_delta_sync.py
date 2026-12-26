from odoo import Command, fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProductDeltaSync(TransactionCase):
    def setUp(self):
        super().setUp()
        # El catálogo no requiere modificar la moneda ni las cuentas de la compañía.
        self.pricelist = self.env["product.pricelist"].create({
            "name": "QA Delta", "currency_id": self.env.company.currency_id.id,
        })
        self.config = self.env["pos.config"].create({
            "name": "QA Delta", "use_pricelist": True, "pricelist_id": self.pricelist.id,
            "available_pricelist_ids": [Command.set([self.pricelist.id])],
        })
        self.product = self.env["product.product"].create({
            "name": "Delta Sync Product", "list_price": 100.0,
            "standard_price": 50.0, "available_in_pos": True,
        })
        self.session = self.env["pos.session"].create({"config_id": self.config.id})
        self.rule = self.env["product.pricelist.item"].create(
            {
                "pricelist_id": self.pricelist.id,
                "applied_on": "1_product",
                "product_tmpl_id": self.product.product_tmpl_id.id,
                "compute_price": "fixed",
                "fixed_price": 80.0,
            }
        )

    def _snapshot_rule(self):
        snapshot = self.session._get_pos_pricelist_snapshot([self.product.id])
        pricelist = next(item for item in snapshot if item["id"] == self.pricelist.id)
        return next(
            (item for item in pricelist["items"] if item["id"] == self.rule.id),
            None,
        )

    def test_snapshot_reflects_pricelist_rule_lifecycle(self):
        self.assertEqual(self._snapshot_rule()["fixed_price"], 80.0)

        self.rule.fixed_price = 75.0
        self.assertEqual(self._snapshot_rule()["fixed_price"], 75.0)

        self.rule.unlink()
        self.assertFalse(self._snapshot_rule())

    def test_product_delta_contains_pricelist_snapshot(self):
        delta = self.session.get_pos_product_delta(fields.Datetime.now(), [self.product.id])

        self.assertIn("pricelists", delta)
        rule_ids = {
            item["id"]
            for pricelist in delta["pricelists"]
            for item in pricelist["items"]
        }
        self.assertIn(self.rule.id, rule_ids)
