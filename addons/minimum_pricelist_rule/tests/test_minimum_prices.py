from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPosMinimumPrices(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.base, cls.special = cls.env["product.pricelist"].create([
            {"name": "QA pública", "currency_id": cls.env.company.currency_id.id},
            {"name": "QA mayorista", "minimum_rule_active": True, "minimum_rule_amount": 200,
             "currency_id": cls.env.company.currency_id.id,
             "item_ids": [Command.create({"applied_on": "3_global", "compute_price": "percentage",
                                          "percent_price": 9.09})]},
        ])
        config = cls.env["pos.config"].create({
            "name": "QA mínimo", "use_pricelist": True, "pricelist_id": cls.base.id,
            "available_pricelist_ids": [Command.set([cls.base.id, cls.special.id])],
        })
        cls.session = cls.env["pos.session"].create({"config_id": config.id})
        cls.products = cls.env["product.product"].create([
            {"name": "QA 280", "list_price": 280}, {"name": "QA 75", "list_price": 75},
            {"name": "QA umbral", "list_price": 200},
        ])

    def check(self, lines, public=False):
        return self.env["pos.order"].check_pos_minimum_prices({
            "pos_session_id": self.session.id, "minimum_candidate_id": self.special.id,
            "pricelist_id": self.base.id if public else self.special.id,
            "lines": [Command.create({"product_id": self.products[index].id, "qty": qty,
                                      "price_unit": price, "price_type": origin})
                      for index, qty, price, origin in lines],
        })

    def test_mixed_basket(self):
        basket = [(0, 1, 254.55, "original"), (1, 1, 75, "original")]
        for order in (basket, list(reversed(basket))):
            with self.assertRaises(ValidationError):
                self.check(order)
        self.assertTrue(self.check([basket[0], (1, 1, 68.18, "original")]))

    def test_threshold(self):
        product = self.products[2]
        for price, expected, public in [(199.99, 199.99, True), (200, 181.82, False), (200.01, 181.83, False)]:
            product.list_price = price
            self.assertTrue(self.check([(2, 1, expected, "original")], public))
            with self.assertRaises(ValidationError):
                self.check([(2, 1, expected, "original")], not public)

    def test_manual_and_returns(self):
        self.assertTrue(self.check([(0, 1, 254.55, "original"), (1, 1, 60, "manual")]))
        self.assertTrue(self.check([(0, -1, 280, "original")], public=True))
        self.assertTrue(self.check([(0, -1, 280, "original"), (1, 1, 75, "original")], public=True))
