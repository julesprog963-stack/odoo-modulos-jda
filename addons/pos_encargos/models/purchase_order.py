from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    encargo_supplier_has_multiple_locations = fields.Boolean(related="partner_id.pos_encargo_multi_location")
    encargo_supplier_location_id = fields.Many2one(
        "pos.encargo.supplier.location",
        string="Ubicación para encargos",
        domain="[('supplier_id', '=', partner_id), ('active', '=', True)]",
        help="Sucursal del proveedor a la que se enviará esta orden de encargos.",
    )
    encargo_line_ids = fields.One2many("pos.encargo.line", "purchase_order_id", string="Piezas de encargos")
    encargo_history_line_ids = fields.Many2many(
        "pos.encargo.line",
        "pos_encargo_line_purchase_history_rel",
        "purchase_order_id",
        "line_id",
        string="Historial de piezas de encargos",
    )
    encargo_all_line_ids = fields.Many2many("pos.encargo.line", compute="_compute_encargo_count")
    encargo_count = fields.Integer(compute="_compute_encargo_count")
    encargo_receipt_picking_ids = fields.One2many(
        "stock.picking",
        "encargo_purchase_order_id",
        string="Recepciones administrativas de encargos",
    )

    @api.onchange("partner_id")
    def _onchange_encargo_supplier(self):
        for order in self:
            if (
                order.encargo_supplier_location_id
                and order.encargo_supplier_location_id.supplier_id != order.partner_id
            ):
                order.encargo_supplier_location_id = False

    @api.constrains("partner_id", "encargo_supplier_location_id")
    def _check_encargo_supplier_location(self):
        for order in self:
            location = order.encargo_supplier_location_id
            if location and (
                not order.partner_id.pos_encargo_multi_location or location.supplier_id != order.partner_id
            ):
                raise ValidationError(_("La ubicación de encargos no corresponde al proveedor seleccionado."))

    @api.depends("order_line.move_ids.picking_id", "encargo_receipt_picking_ids")
    def _compute_picking_ids(self):
        """Include administrative encargo receipts in Odoo's regular receipt smart button."""
        super()._compute_picking_ids()
        for order in self:
            order.picking_ids |= order.encargo_receipt_picking_ids

    @api.depends("encargo_line_ids", "encargo_history_line_ids")
    def _compute_encargo_count(self):
        for order in self:
            lines = order.encargo_line_ids | order.encargo_history_line_ids
            order.encargo_all_line_ids = lines
            order.encargo_count = len(lines)

    def action_open_pending_encargos(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Piezas pendientes de encargo"),
            "res_model": "pos.encargo.purchase.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_purchase_order_id": self.id},
        }

    def _has_stockable_lines(self):
        self.ensure_one()
        return any(line.product_id.type in ("product", "consu") for line in self.order_line)

    def _ensure_encargo_receipt_picking(self):
        """Create a zero-inventory receipt when a PO contains only informational encargo lines."""
        Pickings = self.env["stock.picking"]
        for order in self:
            has_encargo_notes = bool(order.order_line.filtered("encargo_line_id"))
            active_receipt = order.encargo_receipt_picking_ids.filtered(
                lambda picking: picking.encargo_receipt_status != "cancelled"
            )[:1]
            if (
                order.state not in ("purchase", "done")
                or not has_encargo_notes
                or order._has_stockable_lines()
                or active_receipt
            ):
                continue
            values = order._prepare_picking()
            values.update({
                "encargo_purchase_order_id": order.id,
                "encargo_is_administrative_receipt": True,
            })
            picking = Pickings.create(values)
            picking.message_post(body=_("Recepción administrativa creada para registrar las piezas de encargo."))
        return True

    def button_confirm(self):
        result = super().button_confirm()
        self._ensure_encargo_receipt_picking()
        return result

    def button_cancel(self):
        result = super().button_cancel()
        for order in self:
            pending_pickings = order.encargo_receipt_picking_ids.filtered(
                lambda picking: picking.encargo_receipt_status == "pending"
            )
            if pending_pickings:
                pending_pickings.action_cancel()
            for line in order.encargo_line_ids.filtered(
                lambda item: item.state not in ("cancelled", "delivered")
            ):
                if line.state == "purchased" and line.quantity_received <= 0:
                    line.write({
                        "purchase_order_id": False,
                        "state": "pending",
                        "needs_reorder": False,
                    })
                elif line.quantity_remaining > 0:
                    line.write({
                        "purchase_order_id": False,
                        "needs_reorder": True,
                        "state": "partial" if line.quantity_received > 0 else "not_received",
                    })
        return result

    def action_open_encargo_receipt(self):
        self.ensure_one()
        self._ensure_encargo_receipt_picking()
        pickings = self.encargo_receipt_picking_ids.filtered(
            lambda picking: picking.encargo_receipt_status == "pending"
        )
        if not pickings:
            return False
        return {
            "type": "ir.actions.act_window",
            "name": _("Recepción de encargos"),
            "res_model": "stock.picking",
            "view_mode": "form",
            "res_id": pickings[0].id,
        }


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    encargo_line_id = fields.Many2one("pos.encargo.line", string="Pieza de encargo", copy=False, ondelete="set null")

    def unlink(self):
        detached = [
            (po_line.order_id, po_line.encargo_line_id)
            for po_line in self
            if po_line.encargo_line_id and po_line.order_id.state in ("draft", "sent")
        ]
        result = super().unlink()
        for order, encargo_line in detached:
            if not encargo_line.exists() or encargo_line.purchase_order_id != order:
                continue
            still_in_order = order.order_line.filtered(lambda line: line.encargo_line_id == encargo_line)
            if still_in_order:
                continue
            if encargo_line.state == "purchased" and encargo_line.quantity_received <= 0:
                encargo_line.write({
                    "purchase_order_id": False,
                    "state": "pending",
                    "needs_reorder": False,
                })
            elif encargo_line.quantity_remaining > 0 and encargo_line.state not in ("cancelled", "delivered"):
                encargo_line.write({
                    "purchase_order_id": False,
                    "needs_reorder": True,
                })
        return result
