import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = "pos.order"

    pos_replacement_authorization_id = fields.Many2one("pos.replacement.authorization", readonly=True, copy=False, index=True)
    pos_replacement_payload_json = fields.Text(readonly=True, copy=False)

    @staticmethod
    def _replacement_payload(value):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                return {}
        return value if isinstance(value, dict) else {}

    def _order_fields(self, ui_order):
        vals = super()._order_fields(ui_order)
        payload = self._replacement_payload(ui_order.get("pos_replacement_payload"))
        if payload:
            try:
                authorization_id = int(payload.get("authorization_id") or 0)
            except (TypeError, ValueError):
                authorization_id = 0
            if not authorization_id:
                raise UserError(_("La autorización de reemplazo no es válida."))
            vals.update({"pos_replacement_authorization_id": authorization_id, "pos_replacement_payload_json": json.dumps(payload, sort_keys=True)})
        return vals

    @api.model
    def _process_order(self, order, draft, existing_order):
        ui_order = order.get("data", {})
        payload = self._replacement_payload(ui_order.get("pos_replacement_payload"))
        pos_order_id = super()._process_order(order, draft, existing_order)
        if payload and not draft:
            pos_order = self.browse(pos_order_id).exists()
            authorization = pos_order.pos_replacement_authorization_id
            if not authorization:
                raise UserError(_("No se encontró la autorización del reemplazo."))
            authorization.confirm_from_pos_order(pos_order, payload)
        return pos_order_id

    def _export_for_ui(self, order):
        result = super()._export_for_ui(order)
        payload = self._replacement_payload(order.pos_replacement_payload_json)
        if payload:
            result["pos_replacement_payload"] = payload
        return result
