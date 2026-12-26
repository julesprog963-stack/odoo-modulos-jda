# -*- coding: utf-8 -*-

from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _prepare_stock_move_vals(self, first_line, order_lines):
        vals = super()._prepare_stock_move_vals(first_line, order_lines)
        order = first_line.order_id
        source_location = order.config_id.picking_type_id.default_location_src_id

        if not order.is_ticketless_exchange or not source_location:
            return vals

        if first_line.ticketless_exchange_role == "in":
            vals["location_dest_id"] = source_location.id
        elif first_line.ticketless_exchange_role == "out":
            vals["location_id"] = source_location.id
        return vals
