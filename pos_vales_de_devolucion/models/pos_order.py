# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = "pos.order"

    _sql_constraints = [
        (
            "issued_refund_voucher_unique",
            "unique(issued_refund_voucher_id)",
            "A refund voucher can only be linked to one issuing POS order.",
        ),
    ]

    pos_refund_voucher_issue_requested = fields.Boolean(
        string="Voucher issuance requested",
        readonly=True,
        copy=False,
    )
    pos_refund_voucher_identifier = fields.Char(
        string="Voucher identifier",
        readonly=True,
        copy=False,
    )
    pos_refund_voucher_id = fields.Many2one(
        "pos.refund.voucher",
        string="Voucher to redeem",
        readonly=True,
        copy=False,
        check_company=True,
    )
    pos_refund_voucher_sale_total_before_discount = fields.Monetary(
        string="Sale total before voucher",
        currency_field="currency_id",
        readonly=True,
        copy=False,
    )
    issued_refund_voucher_id = fields.Many2one(
        "pos.refund.voucher",
        string="Issued voucher",
        readonly=True,
        copy=False,
        check_company=True,
    )
    redeemed_refund_voucher_id = fields.Many2one(
        "pos.refund.voucher",
        string="Redeemed voucher",
        readonly=True,
        copy=False,
        check_company=True,
    )

    @api.model
    def _order_fields(self, ui_order):
        vals = super()._order_fields(ui_order)
        if "pos_refund_voucher_issue_requested" in ui_order:
            vals["pos_refund_voucher_issue_requested"] = bool(
                ui_order.get("pos_refund_voucher_issue_requested")
            )
        if "pos_refund_voucher_identifier" in ui_order:
            vals["pos_refund_voucher_identifier"] = ui_order.get("pos_refund_voucher_identifier") or False
        if "pos_refund_voucher_id" in ui_order:
            voucher_id = ui_order.get("pos_refund_voucher_id") or False
            if isinstance(voucher_id, (list, tuple)):
                voucher_id = voucher_id[0] if voucher_id else False
            vals["pos_refund_voucher_id"] = voucher_id
        if "pos_refund_voucher_sale_total_before_discount" in ui_order:
            vals["pos_refund_voucher_sale_total_before_discount"] = ui_order.get(
                "pos_refund_voucher_sale_total_before_discount"
            ) or 0.0
        return vals

    @api.model
    def _process_order(self, order, draft, existing_order):
        order_data = order.get("data", {})
        pos_order_id = super()._process_order(order, draft, existing_order)
        if not draft:
            self.browse(pos_order_id)._process_refund_voucher(order_data)
        return pos_order_id

    def _get_voucher_payment_amount(self):
        self.ensure_one()
        return sum(
            self._get_voucher_payment_lines().mapped("amount")
        )

    def _get_voucher_payment_lines(self):
        self.ensure_one()
        return self.payment_ids.filtered(
            lambda payment: payment.payment_method_id.is_pos_refund_voucher_method
        )

    def _get_voucher_discount_lines(self):
        self.ensure_one()
        voucher_product = self.env["pos.refund.voucher"]._get_redeem_discount_product()
        voucher_lines = self.lines.filtered("pos_refund_voucher_discount")
        if voucher_lines:
            return voucher_lines
        if not voucher_product:
            return self.env["pos.order.line"]
        return self.lines.filtered(lambda line: line.product_id == voucher_product)

    def _get_voucher_discount_amount(self):
        self.ensure_one()
        return -sum(self._get_voucher_discount_lines().mapped("price_subtotal_incl"))

    def _get_voucher_sale_total_before_discount(self):
        self.ensure_one()
        voucher_discount_lines = self._get_voucher_discount_lines()
        sale_lines = self.lines - voucher_discount_lines
        return sum(sale_lines.mapped("price_subtotal_incl"))

    def _process_refund_voucher(self, order_data):
        self.ensure_one()
        issue_requested = order_data.get(
            "pos_refund_voucher_issue_requested",
            self.pos_refund_voucher_issue_requested,
        )
        redeem_requested = order_data.get("pos_refund_voucher_id", self.pos_refund_voucher_id.id)
        if issue_requested and redeem_requested:
            raise UserError(_("A POS order cannot issue and redeem a voucher at the same time."))
        if issue_requested:
            self._issue_refund_voucher_from_pos_order()
        if redeem_requested:
            self._redeem_refund_voucher_from_pos_order()

    def _export_for_ui(self, order):
        data = super()._export_for_ui(order)
        data.update(
            {
                "pos_refund_voucher_issue_requested": order.pos_refund_voucher_issue_requested,
                "pos_refund_voucher_identifier": order.pos_refund_voucher_identifier or False,
                "pos_refund_voucher_id": order.pos_refund_voucher_id.id or False,
                "pos_refund_voucher": (
                    order.pos_refund_voucher_id._export_for_pos()
                    if order.pos_refund_voucher_id
                    else False
                ),
                "pos_refund_voucher_sale_total_before_discount": (
                    order.pos_refund_voucher_sale_total_before_discount or 0.0
                ),
            }
        )
        return data

    def _issue_refund_voucher_from_pos_order(self):
        self.ensure_one()
        if self.issued_refund_voucher_id:
            return self.issued_refund_voucher_id
        amount = abs(self.amount_total)
        voucher_payment_lines = self._get_voucher_payment_lines()
        if len(voucher_payment_lines) != 1:
            raise UserError(_("The refund must have exactly one voucher payment line."))
        voucher_payment_amount = self._get_voucher_payment_amount()
        if self.currency_id.compare_amounts(voucher_payment_amount, -amount) != 0:
            raise UserError(_("The voucher payment line must match the refund amount."))
        voucher = self.env["pos.refund.voucher"].create_from_refund_order(self)
        self.write({"issued_refund_voucher_id": voucher.id})
        return voucher

    def _redeem_refund_voucher_from_pos_order(self):
        self.ensure_one()
        voucher = self.pos_refund_voucher_id.exists()
        if not voucher:
            raise UserError(_("Voucher not found"))
        if self.redeemed_refund_voucher_id:
            if self.redeemed_refund_voucher_id == voucher:
                return voucher
            raise UserError(_("This order already has another redeemed voucher."))
        voucher_discount_lines = self._get_voucher_discount_lines()
        if len(voucher_discount_lines) != 1:
            raise UserError(_("The order must have exactly one voucher discount line."))
        voucher_discount_amount = self._get_voucher_discount_amount()
        sale_total = self._get_voucher_sale_total_before_discount()
        voucher._redeem_from_pos_order(self, sale_total, voucher_discount_amount)
        return voucher

    @api.model
    def create_from_ui(self, orders, draft=False):
        if not orders:
            return []
        result = super().create_from_ui(orders, draft=draft)
        if draft or not result:
            return result
        by_id = {item["id"]: item for item in result if item.get("id")}
        pos_orders = self.sudo().browse(by_id.keys())
        for pos_order in pos_orders:
            if pos_order.issued_refund_voucher_id:
                by_id[pos_order.id]["pos_refund_voucher"] = (
                    pos_order.issued_refund_voucher_id._export_for_pos_receipt()
                )
        return result


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    pos_refund_voucher_discount = fields.Boolean(
        string="Voucher discount line",
        readonly=True,
        copy=False,
    )

    def _order_line_fields(self, line, session_id=None):
        vals = super()._order_line_fields(line, session_id=session_id)
        line_data = line[2] if line and len(line) > 2 else {}
        if "pos_refund_voucher_discount" in line_data:
            vals[2]["pos_refund_voucher_discount"] = bool(
                line_data.get("pos_refund_voucher_discount")
            )
        return vals

    def _export_for_ui(self, orderline):
        data = super()._export_for_ui(orderline)
        data["pos_refund_voucher_discount"] = orderline.pos_refund_voucher_discount
        return data
