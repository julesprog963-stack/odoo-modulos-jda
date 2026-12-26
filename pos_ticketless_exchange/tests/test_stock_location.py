from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestTicketlessExchangeStockLocation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1
        )
        warehouse_location = warehouse.lot_stock_id
        cls.pos_location = cls.env["stock.location"].create(
            {
                "name": "Ticketless Exchange POS",
                "location_id": warehouse_location.id,
            }
        )
        warehouse.pos_type_id.default_location_src_id = cls.pos_location
        cls.pos_config = cls.env["pos.config"].create(
            {
                "name": "Ticketless Exchange POS",
                "picking_type_id": warehouse.pos_type_id.id,
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Ticketless Exchange Product",
                "type": "product",
                "available_in_pos": True,
                "list_price": 50.0,
            }
        )
        cls.pos_session = cls.env["pos.session"].create(
            {"config_id": cls.pos_config.id}
        )

    def _create_order_line(self, qty, role=False):
        order = self.env["pos.order"].create(
            {
                "company_id": self.env.company.id,
                "session_id": self.pos_session.id,
                "config_id": self.pos_config.id,
                "pricelist_id": self.pos_config.pricelist_id.id,
                "pos_reference": "Order TEST-EXCHANGE",
                "is_ticketless_exchange": bool(role),
                "amount_tax": 0.0,
                "amount_total": 0.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "lines": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "qty": qty,
                            "price_unit": 50.0,
                            "price_subtotal": 50.0 * qty,
                            "price_subtotal_incl": 50.0 * qty,
                            "ticketless_exchange_role": role,
                        }
                    )
                ],
            }
        )
        return order.lines

    def test_exchange_move_uses_pos_source_location(self):
        customer_location = self.env.ref("stock.stock_location_customers")
        warehouse_location = self.env["stock.warehouse"].search(
            [("company_id", "=", self.env.company.id)], limit=1
        ).lot_stock_id
        picking_type = self.pos_config.picking_type_id

        outgoing_picking = self.env["stock.picking"].create(
            {
                "picking_type_id": picking_type.id,
                "location_id": warehouse_location.id,
                "location_dest_id": customer_location.id,
            }
        )
        outgoing_lines = self._create_order_line(1.0, role="out")
        outgoing_vals = outgoing_picking._prepare_stock_move_vals(
            outgoing_lines[0], outgoing_lines
        )
        self.assertEqual(outgoing_vals["location_id"], self.pos_location.id)

        incoming_lines = self._create_order_line(-1.0, role="in")
        incoming_picking = self.env["stock.picking"].create(
            {
                "picking_type_id": picking_type.id,
                "location_id": customer_location.id,
                "location_dest_id": warehouse_location.id,
            }
        )
        incoming_vals = incoming_picking._prepare_stock_move_vals(
            incoming_lines[0], incoming_lines
        )
        self.assertEqual(incoming_vals["location_dest_id"], self.pos_location.id)

    def test_regular_sale_keeps_standard_move_locations(self):
        customer_location = self.env.ref("stock.stock_location_customers")
        warehouse_location = self.env["stock.warehouse"].search(
            [("company_id", "=", self.env.company.id)], limit=1
        ).lot_stock_id
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.pos_config.picking_type_id.id,
                "location_id": warehouse_location.id,
                "location_dest_id": customer_location.id,
            }
        )
        regular_lines = self._create_order_line(1.0)
        vals = picking._prepare_stock_move_vals(regular_lines[0], regular_lines)

        self.assertEqual(vals["location_id"], warehouse_location.id)
        self.assertEqual(vals["location_dest_id"], customer_location.id)
