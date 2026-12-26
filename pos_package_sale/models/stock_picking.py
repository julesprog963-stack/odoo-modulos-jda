from itertools import groupby

from odoo import models
from odoo.tools import float_is_zero


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _unreserve_pos_sale_order_lines(self, lines):
        """Preserve the reservation cleanup normally provided by pos_sale.

        This addon must group moves by package source location, so it cannot
        delegate move creation to ``super()`` without creating duplicate moves.
        The pos_sale pre-processing therefore needs to be retained explicitly.
        """
        lines_to_unreserve = self.env["pos.order.line"]
        for line in lines:
            if line.order_id.shipping_date:
                continue
            sale_moves = line.sale_order_line_id.move_ids
            if any(
                warehouse != line.order_id.config_id.warehouse_id
                for warehouse in sale_moves.location_id.warehouse_id
            ):
                continue
            lines_to_unreserve |= line
        lines_to_unreserve.sale_order_line_id.move_ids.filtered(
            lambda move: move.state not in ["cancel", "done"]
        )._do_unreserve()

    def _get_pos_package_move_qty(self, order_lines):
        qty = 0.0
        for line in order_lines:
            qty += line.stock_qty if line.is_package_line and line.stock_qty else line.qty
        return abs(qty)

    def _get_pos_package_line_key(self, line):
        return (
            line.product_id.id,
            bool(line.is_package_line),
            line.package_source_location_id.id or 0,
            line.pieces_per_package or 0.0,
        )

    def _prepare_stock_move_vals(self, first_line, order_lines):
        vals = super()._prepare_stock_move_vals(first_line, order_lines)
        vals["product_uom_qty"] = self._get_pos_package_move_qty(order_lines)
        if first_line.is_package_line and first_line.package_source_location_id:
            # Odoo allows stock moves in one picking to carry their own source
            # and destination. Keeping the standard POS picking avoids breaking
            # session closing while still making package logistics real.
            if first_line.qty > 0:
                vals["location_id"] = first_line.package_source_location_id.id
            else:
                vals["location_dest_id"] = first_line.package_source_location_id.id
        return vals

    def _create_move_from_pos_order_lines(self, lines):
        self.ensure_one()
        self._unreserve_pos_sale_order_lines(lines)
        sortable_lines = sorted(lines, key=self._get_pos_package_line_key)
        grouped_lines = groupby(sortable_lines, key=self._get_pos_package_line_key)
        created_moves = self.env["stock.move"]
        for _key, olines in grouped_lines:
            order_lines = self.env["pos.order.line"].concat(*olines)
            if float_is_zero(
                self._get_pos_package_move_qty(order_lines),
                precision_rounding=order_lines[0].product_id.uom_id.rounding,
            ):
                continue
            move = self.env["stock.move"].create(
                self._prepare_stock_move_vals(order_lines[0], order_lines)
            )
            confirmed_move = move._action_confirm()
            confirmed_move._add_mls_related_to_order(order_lines, are_qties_done=True)
            confirmed_move.picked = True
            created_moves |= confirmed_move
        if lines:
            self._link_owner_on_return_picking(lines)
        return created_moves
