from odoo import Command
from odoo.addons.point_of_sale.tests.common import TestPointOfSaleCommon
from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestPosPackageSale(TestPointOfSaleCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        warehouse_location = cls.company_data["default_warehouse"].lot_stock_id
        cls.package_location = cls.env["stock.location"].create(
            {
                "name": "Package QA",
                "location_id": warehouse_location.id,
            }
        )
        cls.other_location = cls.env["stock.location"].create(
            {
                "name": "Untrusted Payload Location",
                "location_id": warehouse_location.id,
            }
        )
        package_template = cls.env["product.template"].create(
            {
                "name": "Package QA Product",
                "type": "product",
                "available_in_pos": True,
                "list_price": 25.0,
                "x_allow_package_sale": True,
                "x_package_quantity": 12,
                "pos_package_location_id": cls.package_location.id,
                "pos_package_conversion_mode": "manual",
            }
        )
        cls.package_product = package_template.product_variant_id
        cls.env["stock.quant"]._update_available_quantity(
            cls.package_product, cls.package_location, 5.0
        )
        cls.env["stock.quant"]._update_available_quantity(
            cls.package_product, cls.other_location, 100.0
        )
        cls.env["stock.quant"]._update_available_quantity(
            cls.package_product, warehouse_location, 20.0
        )
        cls.pos_config.open_ui()
        cls.pos_session = cls.pos_config.current_session_id

    def _create_package_order(self, **line_values):
        values = {
            "name": "Package QA line",
            "product_id": self.package_product.id,
            "price_unit": 25.0,
            "discount": 0.0,
            "qty": 1.0,
            "is_package_line": True,
            "package_qty": 1.0,
            "pieces_per_package": 12.0,
            "stock_qty": 12.0,
            "package_source_location_id": self.package_location.id,
            "price_subtotal": 25.0,
            "price_subtotal_incl": 25.0,
        }
        values.update(line_values)
        return self.env["pos.order"].create(
            {
                "company_id": self.env.company.id,
                "session_id": self.pos_session.id,
                "partner_id": self.partner1.id,
                "pricelist_id": self.partner1.property_product_pricelist.id,
                "lines": [Command.create(values)],
                "amount_tax": 0.0,
                "amount_total": 25.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
            }
        )

    def test_stock_warning_uses_server_side_package_location(self):
        result = self.pos_session.check_pos_package_stock(
            [
                {
                    "product_id": self.package_product.id,
                    "product_name": self.package_product.display_name,
                    "qty": 1.0,
                    "is_package_line": True,
                    "stock_qty": 12.0,
                    # This location has enough stock, but must not be trusted.
                    "package_source_location_id": self.other_location.id,
                }
            ]
        )
        self.assertFalse(result["ok"])
        self.assertIn(self.package_location.display_name, result["message"])

    def test_stock_warning_ignores_malformed_payload(self):
        result = self.pos_session.check_pos_package_stock(
            [None, {"product_id": "invalid", "qty": "invalid"}]
        )
        self.assertTrue(result["ok"])

    def test_settings_warning_location_does_not_change_pos_operation_type(self):
        original_source = self.pos_config.picking_type_id.default_location_src_id
        settings = self.env["res.config.settings"].create(
            {"pos_config_id": self.pos_config.id}
        )
        settings.pos_stock_warning_location_id = self.package_location

        self.assertEqual(
            self.pos_config.picking_type_id.default_location_src_id,
            original_source,
        )
        result = self.pos_session.check_pos_package_stock(
            [
                {
                    "product_id": self.package_product.id,
                    "product_name": self.package_product.display_name,
                    "qty": 6.0,
                    "is_package_line": False,
                }
            ]
        )
        self.assertFalse(result["ok"])
        self.assertIn(self.package_location.display_name, result["message"])

    def test_refund_keeps_historical_package_configuration(self):
        original_line = self._create_package_order().lines
        self.package_product.product_tmpl_id.write({"x_allow_package_sale": False})

        normalized = self.env["pos.order.line"]._normalize_package_line_vals(
            {
                "product_id": self.package_product.id,
                "qty": -1.0,
                "is_package_line": True,
                "package_qty": -1.0,
                "pieces_per_package": original_line.pieces_per_package,
                "stock_qty": -original_line.pieces_per_package,
                "package_source_location_id": original_line.package_source_location_id.id,
                "package_display_name": original_line.package_display_name,
                "refunded_orderline_id": original_line.id,
                "price_unit": 25.0,
                "discount": 7.0,
            }
        )

        self.assertEqual(normalized["pieces_per_package"], 12.0)
        self.assertEqual(normalized["stock_qty"], -12.0)
        self.assertEqual(normalized["package_source_location_id"], self.package_location.id)
        self.assertEqual(normalized["price_unit"], 25.0)
        self.assertEqual(normalized["discount"], 7.0)

    def test_sale_order_reservation_is_released_before_pos_move(self):
        sale_order = self.env["sale.order"].create(
            {
                "partner_id": self.partner1.id,
                "warehouse_id": self.pos_config.warehouse_id.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.package_product.id,
                            "product_uom_qty": 1.0,
                            "price_unit": 25.0,
                        }
                    )
                ],
            }
        )
        sale_order.action_confirm()
        sale_move = sale_order.order_line.move_ids.filtered(
            lambda move: move.state not in ("cancel", "done")
        )
        sale_move._action_assign()
        self.assertTrue(sale_move.move_line_ids)

        order = self._create_package_order(sale_order_line_id=sale_order.order_line.id)
        picking_type = self.pos_config.picking_type_id
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": picking_type.id,
                "location_id": picking_type.default_location_src_id.id,
                "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            }
        )
        created_moves = picking._create_move_from_pos_order_lines(order.lines)

        self.assertFalse(sale_move.move_line_ids)
        self.assertEqual(created_moves.product_uom_qty, 12.0)
        self.assertEqual(created_moves.location_id, self.package_location)
