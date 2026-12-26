# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = "pos.order"

    is_ticketless_exchange = fields.Boolean(
        string="Intercambio sin ticket",
        readonly=True,
        copy=False,
        index=True,
    )
    ticketless_exchange_reason = fields.Text(
        string="Motivo del intercambio",
        readonly=True,
        copy=False,
    )
    ticketless_exchange_amount_in = fields.Monetary(
        string="Importe entrada",
        currency_field="currency_id",
        compute="_compute_ticketless_exchange_amounts",
        store=True,
    )
    ticketless_exchange_amount_out = fields.Monetary(
        string="Importe salida",
        currency_field="currency_id",
        compute="_compute_ticketless_exchange_amounts",
        store=True,
    )
    ticketless_exchange_difference = fields.Monetary(
        string="Diferencia",
        currency_field="currency_id",
        compute="_compute_ticketless_exchange_amounts",
        store=True,
        help="Positivo cuando el cliente paga diferencia; negativo cuando queda saldo a favor.",
    )

    @api.depends(
        "lines.price_subtotal_incl",
        "lines.qty",
        "lines.ticketless_exchange_role",
        "is_ticketless_exchange",
    )
    def _compute_ticketless_exchange_amounts(self):
        for order in self:
            if not order.is_ticketless_exchange:
                order.ticketless_exchange_amount_in = 0.0
                order.ticketless_exchange_amount_out = 0.0
                order.ticketless_exchange_difference = 0.0
                continue
            incoming = order.lines.filtered(lambda line: line.ticketless_exchange_role == "in")
            outgoing = order.lines.filtered(lambda line: line.ticketless_exchange_role == "out")
            amount_in = abs(sum(incoming.mapped("price_subtotal_incl")))
            amount_out = sum(outgoing.mapped("price_subtotal_incl"))
            order.ticketless_exchange_amount_in = amount_in
            order.ticketless_exchange_amount_out = amount_out
            order.ticketless_exchange_difference = amount_out - amount_in

    def _order_fields(self, ui_order):
        vals = super()._order_fields(ui_order)
        if "is_ticketless_exchange" in ui_order:
            vals["is_ticketless_exchange"] = bool(ui_order.get("is_ticketless_exchange"))
        if "ticketless_exchange_reason" in ui_order:
            vals["ticketless_exchange_reason"] = (
                ui_order.get("ticketless_exchange_reason") or False
            )
        return vals

    def _process_order(self, order, draft, existing_order):
        order_data = order.get("data", {})
        if order_data.get("is_ticketless_exchange"):
            if (
                order_data.get("pos_refund_voucher_issue_requested")
                or order_data.get("pos_refund_voucher_id")
            ):
                raise UserError(
                    _(
                        "Un intercambio sin ticket no puede emitir ni canjear un vale de devolución."
                    )
                )
        if not draft and order_data.get("is_ticketless_exchange"):
            self._validate_ticketless_exchange_payload(order_data)
        return super()._process_order(order, draft, existing_order)

    @api.model
    def _validate_ticketless_exchange_payload(self, order_data):
        lines = [line[2] for line in order_data.get("lines", []) if len(line) > 2]
        incoming = [
            line for line in lines if line.get("ticketless_exchange_role") == "in"
        ]
        outgoing = [
            line for line in lines if line.get("ticketless_exchange_role") == "out"
        ]
        if not incoming or not outgoing:
            raise UserError(
                _("El intercambio sin ticket debe tener producto de entrada y de salida.")
            )
        if any(line.get("qty", 0.0) >= 0 for line in incoming):
            raise UserError(_("Las líneas de entrada del intercambio deben tener cantidad negativa."))
        if any(line.get("qty", 0.0) <= 0 for line in outgoing):
            raise UserError(_("Las líneas de salida del intercambio deben tener cantidad positiva."))

    def _export_for_ui(self, order):
        data = super()._export_for_ui(order)
        data.update(
            {
                "is_ticketless_exchange": order.is_ticketless_exchange,
                "ticketless_exchange_reason": order.ticketless_exchange_reason or "",
            }
        )
        return data


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    ticketless_exchange_role = fields.Selection(
        [
            ("in", "Entrada"),
            ("out", "Salida"),
        ],
        string="Rol intercambio sin ticket",
        readonly=True,
        copy=False,
        index=True,
    )

    def _order_line_fields(self, line, session_id=None):
        vals = super()._order_line_fields(line, session_id=session_id)
        line_data = line[2] if line and len(line) > 2 else {}
        role = line_data.get("ticketless_exchange_role")
        if role in ("in", "out"):
            vals[2]["ticketless_exchange_role"] = role
        return vals

    def _export_for_ui(self, orderline):
        data = super()._export_for_ui(orderline)
        data["ticketless_exchange_role"] = orderline.ticketless_exchange_role or False
        return data
