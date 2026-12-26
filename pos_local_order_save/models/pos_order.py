# -*- coding: utf-8 -*-

import copy

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class PosOrder(models.Model):
    _inherit = "pos.order"

    local_saved_order_id = fields.Many2one(
        "pos.local.order",
        string="Orden local de origen",
        readonly=True,
        copy=False,
        index=True,
        ondelete="set null",
    )
    local_explicit_send = fields.Boolean(
        string="Envío explícito desde PDV",
        readonly=True,
        copy=False,
        index=True,
    )
    _sql_constraints = [
        ("local_saved_order_unique", "unique(local_saved_order_id)",
         "Esta orden local ya tiene una orden de Caja Central."),
    ]

    local_draft_revision = fields.Integer(readonly=True, copy=False, default=0)

    def _lock_local_draft(self):
        self.ensure_one()
        self.env.cr.execute("SELECT id FROM pos_order WHERE id = %s FOR UPDATE", [self.id])
        self.invalidate_recordset()

    @api.model
    def create_from_ui(self, orders, draft=False):
        """Serialize changes to each saved folio before the native draft lookup."""
        orders = copy.deepcopy(orders)
        local_ids = set()
        for item in orders:
            local_id = item["data"].get("local_saved_order_id")
            if not local_id:
                continue
            try:
                local_ids.add(int(local_id))
            except (TypeError, ValueError):
                raise ValidationError(_("El identificador de la orden local no es válido."))
        local_ids = sorted(local_ids)
        locals_by_id = {}
        for local_id in local_ids:
            local = self.env["pos.local.order"].browse(local_id).exists()
            if not local:
                raise ValidationError(_("La orden guardada ya no existe."))
            local._lock_for_update()
            locals_by_id[local_id] = local

        pending, recovered = [], self.browse()
        snapshots = {}
        seen = set()
        for item in orders:
            data = item["data"]
            local_id = data.get("local_saved_order_id")
            try:
                local_id = int(local_id) if local_id else False
            except (TypeError, ValueError):
                raise ValidationError(_("El identificador de la orden local no es válido."))
            local = locals_by_id.get(local_id)
            if not local:
                linked = self.browse(data.get("server_id") or []).exists()
                if linked.local_saved_order_id:
                    raise UserError(_("Recarga Caja Central antes de cobrar esta orden guardada."))
                pending.append(item)
                continue
            if local.id in seen:
                raise ValidationError(_("El envío contiene dos copias de la misma orden guardada."))
            seen.add(local.id)
            session = self.env["pos.session"].browse(data["pos_session_id"]).exists()
            if not session or session.company_id != local.company_id or local.company_id not in self.env.companies:
                raise ValidationError(_("La sesión y la orden pertenecen a compañías diferentes."))
            session.check_access_rule("read")
            origin = session.config_id == local.config_id
            central = session.config_id in local.config_id.trusted_config_ids and not origin
            if not origin and not central:
                raise ValidationError(_("Este PDV no está autorizado para recibir la orden."))
            if data.get("uid") != local.source_uid or data.get("name") != local.name:
                raise ValidationError(_("El folio no coincide con la orden guardada."))
            if local.state == "cancelled":
                raise UserError(_("La orden guardada fue cancelada."))
            if not draft and (origin or local.state not in ("sent", "paid")):
                raise UserError(_("Primero envía la orden; el cobro debe realizarse en Caja Central."))
            if draft and (origin or local.state == "saved"):
                if session.state not in ("opened", "opening_control"):
                    raise UserError(_("Abre la sesión del PDV antes de enviar."))
                if not data.get("lines"):
                    raise UserError(_("La orden no contiene productos."))
                if not origin or not local.config_id.trusted_config_ids:
                    raise UserError(_("Envía la orden desde su PDV de origen hacia una Caja Central configurada."))
                if not data.get("local_explicit_send"):
                    raise UserError(_("Usa Enviar para mandar la orden guardada a Caja Central."))
                if data.get("statement_ids") or data.get("amount_paid") or data.get("amount_return"):
                    raise UserError(_("La orden debe enviarse sin pagos."))
            linked = local.pos_order_id
            if linked:
                if data.get("server_id") and data["server_id"] != linked.id:
                    raise ValidationError(_("La orden POS no corresponde al registro guardado."))
                linked._lock_local_draft()
                if local.state == "paid" and not draft and central:
                    recovered |= linked
                    continue
                if local.state != "sent" or linked.state != "draft" or linked.pos_reference != local.name:
                    raise UserError(_("La orden ya fue cobrada o cerrada en Caja Central."))
                if origin and (linked.payment_ids or linked.amount_paid):
                    raise UserError(_("Caja Central ya registró pagos en esta orden."))
                if data.get("local_draft_revision", 0) != linked.local_draft_revision:
                    # If the response was lost, acknowledge only an identical retry.
                    if draft and origin and self._same_local_send(local.order_data, data):
                        recovered |= linked
                        continue
                    raise UserError(_("La orden cambió en otra caja. Vuelve a cargar el folio antes de continuar."))
                data["server_id"] = linked.id
            elif local.state != "saved" or data.get("server_id"):
                raise UserError(_("La orden guardada ya no tiene un borrador disponible."))
            elif self.search_count([("pos_reference", "=", local.name), ("company_id", "=", local.company_id.id)]):
                raise UserError(_("Ya existe otra orden con este folio. Revisa Caja Central."))
            if draft:
                snapshots[local.id] = copy.deepcopy(data)
            pending.append(item)

        result = super().create_from_ui(pending, draft=draft) if pending else []
        result += recovered.read(["id", "pos_reference", "account_move"], load=False)
        for row in result:
            order = self.browse(row["id"])
            local = order.local_saved_order_id
            if not local:
                continue
            if local.id in snapshots:
                snapshot = snapshots[local.id]
                order.local_draft_revision += 1
                local.sudo().write({
                    "order_data": snapshot,
                    "amount_total": order.amount_total,
                    "amount_tax": order.amount_tax,
                    "line_count": len(order.lines),
                    "partner_id": order.partner_id.id,
                    "partner_name": order.partner_id.display_name or False,
                })
            row["local_draft_revision"] = order.local_draft_revision
        return result

    @api.model
    def _same_local_send(self, previous, data):
        ignored = {"server_id", "local_draft_revision"}
        return all(previous.get(key) == data.get(key) for key in (previous.keys() | data.keys()) - ignored)

    @api.model
    def _order_fields(self, ui_order):
        values = super()._order_fields(ui_order)
        if ui_order.get("local_saved_order_id"):
            values["local_saved_order_id"] = ui_order["local_saved_order_id"]
        if ui_order.get("local_explicit_send"):
            values["local_explicit_send"] = True
        return values

    def _export_for_ui(self, order):
        result = super()._export_for_ui(order)
        result["local_saved_order_id"] = order.local_saved_order_id.id or False
        result["local_saved_config_id"] = order.local_saved_order_id.config_id.id or False
        result["local_explicit_send"] = order.local_explicit_send
        result["local_draft_revision"] = order.local_draft_revision
        return result

    def _process_saved_order(self, draft):
        result = super()._process_saved_order(draft)
        self.ensure_one()
        local = self.local_saved_order_id
        if local:
            vals = {"pos_order_id": self.id}
            if draft and local.state == "saved":
                vals.update(state="sent", sent_at=fields.Datetime.now())
            elif not draft and self.state in ("paid", "done", "invoiced"):
                vals.update(state="paid", paid_at=fields.Datetime.now())
            local.sudo().write(vals)
        return result
