from odoo import api, fields, models, _
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    encargo_purchase_order_id = fields.Many2one(
        "purchase.order",
        string="Compra administrativa de encargos",
        copy=False,
        ondelete="cascade",
        index=True,
    )
    encargo_is_administrative_receipt = fields.Boolean(copy=False, readonly=True)
    encargo_receipt_status = fields.Selection(
        [("pending", "Pendiente"), ("done", "Hecha"), ("cancelled", "Cancelada")],
        default="pending",
        copy=False,
        readonly=True,
    )
    encargo_line_ids = fields.Many2many("pos.encargo.line", compute="_compute_encargo_lines")
    encargo_history_line_ids = fields.Many2many("pos.encargo.line", compute="_compute_encargo_lines")
    encargo_count = fields.Integer(compute="_compute_encargo_lines")
    encargo_pending_count = fields.Integer(compute="_compute_encargo_lines")
    encargo_pending_receipt_count = fields.Integer(compute="_compute_encargo_lines")
    encargo_receipt_line_ids = fields.One2many("pos.encargo.receipt", "picking_id", string="Recepciones de encargos")

    def _get_pending_receipt_encargo_lines(self):
        self.ensure_one()
        purchase = self.purchase_id or self.encargo_purchase_order_id
        if not purchase:
            return self.env["pos.encargo.line"]
        already_applied = self.encargo_receipt_line_ids.filtered("applied").mapped("line_id")
        return purchase.encargo_line_ids.filtered(
            lambda line: (
                line.state in ("pending", "purchased")
                or (line.state in ("partial", "partial_message", "partial_reorder") and not line.needs_reorder)
            )
            and line.quantity_remaining > 0
            and line not in already_applied
        )

    @api.depends(
        "purchase_id",
        "encargo_purchase_order_id",
        "encargo_purchase_order_id.encargo_line_ids.state",
        "encargo_purchase_order_id.encargo_line_ids.quantity_remaining",
        "encargo_purchase_order_id.encargo_line_ids.needs_reorder",
        "encargo_purchase_order_id.encargo_history_line_ids.state",
        "encargo_purchase_order_id.encargo_history_line_ids.quantity_remaining",
        "encargo_purchase_order_id.encargo_history_line_ids.needs_reorder",
        "purchase_id.encargo_line_ids.state",
        "purchase_id.encargo_line_ids.quantity_remaining",
        "purchase_id.encargo_line_ids.needs_reorder",
        "purchase_id.encargo_history_line_ids.state",
        "purchase_id.encargo_history_line_ids.quantity_remaining",
        "purchase_id.encargo_history_line_ids.needs_reorder",
        "encargo_receipt_line_ids.applied",
    )
    def _compute_encargo_lines(self):
        for picking in self:
            empty_lines = self.env["pos.encargo.line"]
            purchase = picking.purchase_id or picking.encargo_purchase_order_id
            current = purchase.encargo_line_ids if purchase else empty_lines
            history = purchase.encargo_all_line_ids if purchase else empty_lines
            picking.encargo_line_ids = current
            picking.encargo_history_line_ids = history
            picking.encargo_count = len(history)
            picking.encargo_pending_count = len(
                history.filtered(
                    lambda line: line.state not in ("cancelled", "delivered")
                    and (line.quantity_remaining > 0 or line.needs_reorder)
                )
            )
            picking.encargo_pending_receipt_count = len(picking._get_pending_receipt_encargo_lines())

    def action_open_encargo_receipt(self):
        self.ensure_one()
        if not self.encargo_count:
            return False
        kanban_view = self.env.ref("pos_encargos.view_pos_encargo_line_receipt_kanban")
        tree_view = self.env.ref("pos_encargos.view_pos_encargo_line_tree")
        form_view = self.env.ref("pos_encargos.view_pos_encargo_line_form")
        return {
            "type": "ir.actions.act_window",
            "name": _("Recepción de encargos · %s") % self.name,
            "res_model": "pos.encargo.line",
            "view_mode": "kanban,tree,form",
            "views": [
                (kanban_view.id, "kanban"),
                (tree_view.id, "tree"),
                (form_view.id, "form"),
            ],
            "target": "current",
            "domain": [("id", "in", self.encargo_history_line_ids.ids)],
            "context": {
                "encargo_receipt_picking_id": self.id,
                "default_picking_id": self.id,
                "create": False,
            },
        }

    def action_open_encargo_zpl_wizard(self):
        self.ensure_one()
        lines = self.encargo_history_line_ids.filtered(
            lambda line: line.state != "cancelled" and line.quantity_received > 0
        )
        if not lines:
            lines = self.encargo_history_line_ids.filtered(lambda line: line.state != "cancelled")
        if not lines:
            raise UserError(_("No hay piezas activas de encargos en esta recepción para generar etiquetas ZPL."))
        return lines.action_open_zpl_wizard()

    @api.depends(
        "move_type",
        "move_ids.state",
        "move_ids.picking_id",
        "encargo_is_administrative_receipt",
        "encargo_receipt_status",
    )
    def _compute_state(self):
        super()._compute_state()
        for picking in self.filtered("encargo_is_administrative_receipt"):
            picking.state = (
                "done"
                if picking.encargo_receipt_status == "done"
                else ("cancel" if picking.encargo_receipt_status == "cancelled" else "assigned")
            )

    def button_validate(self):
        administrative_receipts = self.filtered(
            lambda picking: picking.encargo_is_administrative_receipt
            and picking.encargo_receipt_status == "pending"
        )
        if not self.env.context.get("skip_encargo_price_wizard"):
            for picking in self:
                if picking.picking_type_id.code == "incoming" and picking.encargo_pending_receipt_count > 0:
                    return picking.action_open_encargo_receipt()
        if administrative_receipts:
            administrative_receipts.encargo_receipt_line_ids.filtered(
                lambda line: not line.applied
            ).action_apply()
            administrative_receipts.write({"encargo_receipt_status": "done"})
            remaining = self - administrative_receipts
            if not remaining:
                return True
            return super(StockPicking, remaining).button_validate()
        return super().button_validate()

    def action_cancel(self):
        administrative_receipts = self.filtered("encargo_is_administrative_receipt")
        administrative_receipts.write({"encargo_receipt_status": "cancelled"})
        return super(StockPicking, self - administrative_receipts).action_cancel()

    def _action_done(self):
        result = super()._action_done()
        for picking in self.filtered(lambda record: record.picking_type_id.code == "incoming"):
            picking.encargo_receipt_line_ids.filtered(lambda line: not line.applied).action_apply()
        return result
