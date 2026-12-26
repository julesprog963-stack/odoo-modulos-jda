from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PurchaseEncargoWizard(models.TransientModel):
    _name = "pos.encargo.purchase.wizard"
    _description = "Insertar piezas de encargos en orden de compra"

    purchase_order_id = fields.Many2one("purchase.order", required=True, readonly=True)
    company_id = fields.Many2one(related="purchase_order_id.company_id", readonly=True)
    supplier_id = fields.Many2one(related="purchase_order_id.partner_id", readonly=True)
    supplier_has_multiple_locations = fields.Boolean(related="purchase_order_id.encargo_supplier_has_multiple_locations")
    supplier_location_id = fields.Many2one(related="purchase_order_id.encargo_supplier_location_id", readonly=True)
    include_other_suppliers = fields.Boolean(
        string="Incluir encargos de otros proveedores",
        default=False,
        help="Permite adjuntar piezas solicitadas originalmente a otro proveedor (ej. Italika en pedido de Refacom).",
    )
    available_line_ids = fields.Many2many(
        "pos.encargo.line",
        compute="_compute_available_line_ids",
        string="Piezas disponibles",
    )
    line_ids = fields.Many2many(
        "pos.encargo.line",
        string="Piezas pendientes",
        required=True,
        domain="[('id', 'in', available_line_ids)]",
    )

    @api.depends("purchase_order_id", "include_other_suppliers", "supplier_location_id")
    def _compute_available_line_ids(self):
        Line = self.env["pos.encargo.line"]
        for wizard in self:
            order = wizard.purchase_order_id
            if not order:
                wizard.available_line_ids = Line
                continue
            domain = [
                ("company_id", "=", order.company_id.id),
                "|",
                "&",
                ("state", "=", "pending"),
                ("purchase_order_id", "=", False),
                "&",
                ("needs_reorder", "=", True),
                ("quantity_remaining", ">", 0),
            ]
            if not wizard.include_other_suppliers:
                domain.append(("supplier_id", "=", order.partner_id.id))
                if order.partner_id.pos_encargo_multi_location and order.encargo_supplier_location_id:
                    domain.append(("supplier_location_id", "=", order.encargo_supplier_location_id.id))
            wizard.available_line_ids = Line.search(domain)

    @api.model
    def default_get(self, field_list):
        values = super().default_get(field_list)
        order = (
            self.env["purchase.order"]
            .browse(values.get("purchase_order_id") or self.env.context.get("default_purchase_order_id"))
            .exists()
        )
        if order and "line_ids" in field_list:
            domain = [
                ("company_id", "=", order.company_id.id),
                ("supplier_id", "=", order.partner_id.id),
                "|",
                "&",
                ("state", "=", "pending"),
                ("purchase_order_id", "=", False),
                "&",
                ("needs_reorder", "=", True),
                ("quantity_remaining", ">", 0),
            ]
            if order.partner_id.pos_encargo_multi_location:
                domain.append(("supplier_location_id", "=", order.encargo_supplier_location_id.id))
            pending = self.env["pos.encargo.line"].search(domain)
            values["line_ids"] = [(6, 0, pending.ids)]
        return values

    def action_insert(self):
        self.ensure_one()
        order = self.purchase_order_id
        if order.state not in ("draft", "sent"):
            raise UserError(_("Sólo se pueden insertar piezas en una orden sin confirmar."))
        if order.partner_id.pos_encargo_multi_location and not order.encargo_supplier_location_id:
            raise UserError(
                _("Seleccione la ubicación de %s antes de insertar encargos.") % order.partner_id.display_name
            )
        section = order.order_line.filtered(
            lambda line: line.display_type == "line_section" and line.name == _("Encargos")
        )[:1]
        if not section:
            max_seq = max(order.order_line.mapped("sequence") or [0])
            section = self.env["purchase.order.line"].create({
                "order_id": order.id,
                "display_type": "line_section",
                "name": _("Encargos"),
                "sequence": max_seq + 10,
                "product_qty": 0,
                "product_uom_qty": 0,
            })
        existing_notes = order.order_line.filtered(lambda line: line.encargo_line_id)
        next_sequence = max([section.sequence] + existing_notes.mapped("sequence")) + 1
        for line in self.line_ids.sorted(lambda item: (item.encargo_id.id, item.sequence, item.id)):
            is_reorder = line.needs_reorder and line.quantity_remaining > 0
            if not ((line.state == "pending" and not line.purchase_order_id) or is_reorder):
                raise UserError(_("La pieza %s no está disponible para compra.") % line.product_name)
            if (
                not is_reorder
                and line.supplier_id == order.partner_id
                and order.partner_id.pos_encargo_multi_location
                and line.supplier_location_id
                and line.supplier_location_id != order.encargo_supplier_location_id
            ):
                raise UserError(_("La pieza %s pertenece a otra ubicación del proveedor.") % line.product_name)
            previous_po = line.purchase_order_id if is_reorder else False
            previous_supplier = line.supplier_id
            qty = line.quantity_remaining or line.quantity
            target_location = order.encargo_supplier_location_id if order.partner_id.pos_encargo_multi_location else False
            label = _(
                "%(folio)s | Cant. %(qty)s | %(piece)s | Moto: %(model)s%(year)s%(barcode)s%(location)s | Cliente: %(customer)s (%(phone)s)",
                folio=line.encargo_id.name,
                qty=f"{qty:g}",
                piece=line.product_name,
                model=line.motorcycle_model,
                year=f" | Año: {line.motorcycle_year}" if line.motorcycle_year else "",
                barcode=f" | Código: {line.barcode}" if line.barcode else "",
                location=f" | Ubicación: {target_location.name}" if target_location else "",
                customer=line.customer_name,
                phone=line.customer_phone,
            )
            self.env["purchase.order.line"].create({
                "order_id": order.id,
                "display_type": "line_note",
                "name": label,
                "encargo_line_id": line.id,
                "sequence": next_sequence,
                "product_qty": 0,
                "product_uom_qty": 0,
            })
            next_sequence += 1
            history_commands = [(4, order.id)]
            if previous_po:
                history_commands.append((4, previous_po.id))
            line.write({
                "supplier_id": order.partner_id.id,
                "supplier_location_id": target_location.id if target_location else False,
                "purchase_order_id": order.id,
                "purchase_order_history_ids": history_commands,
                "needs_reorder": False,
                "receipt_outcome_context": False,
                "state": "partial" if line.quantity_received else "purchased",
            })
            if previous_po:
                line.encargo_id.message_post(
                    body=_(
                        "%(piece)s reencargada en %(po)s. Compra anterior: %(old)s; proveedor: %(vendor)s; pendiente: %(qty)s.",
                        piece=line.product_name,
                        po=order.name,
                        old=previous_po.display_name,
                        vendor=order.partner_id.display_name,
                        qty=f"{qty:g}",
                    )
                )
            elif previous_supplier != order.partner_id:
                line.encargo_id.message_post(
                    body=_(
                        "%(piece)s reasignada de %(old_vendor)s a %(vendor)s en %(po)s.",
                        piece=line.product_name,
                        old_vendor=previous_supplier.display_name,
                        vendor=order.partner_id.display_name,
                        po=order.name,
                    )
                )
        return {"type": "ir.actions.act_window_close"}


class BackendRefundWizard(models.TransientModel):
    _name = "pos.encargo.backend.refund.wizard"
    _description = "Registrar devolución administrativa de encargo"

    encargo_id = fields.Many2one("pos.encargo", required=True, readonly=True)
    line_id = fields.Many2one("pos.encargo.line", domain="[('encargo_id', '=', encargo_id)]")
    amount = fields.Monetary(required=True)
    currency_id = fields.Many2one(related="encargo_id.currency_id")
    note = fields.Char(string="Motivo y referencia", required=True)
    cancel_line = fields.Boolean(string="Cancelar la pieza", default=True)

    def action_refund(self):
        self.ensure_one()
        self.encargo_id.register_pos_transaction(
            self.amount,
            "refund",
            payment_method_name=self.note,
            cancel_on_refund=self.cancel_line,
            line_id=self.line_id.id,
            reason=self.note,
        )
        return {"type": "ir.actions.act_window_close"}
