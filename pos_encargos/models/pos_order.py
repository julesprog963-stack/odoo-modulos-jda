import base64
import json
from datetime import timedelta

from reportlab.graphics import renderSVG
from reportlab.graphics.barcode import createBarcodeDrawing

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = "pos.order"

    pos_encargo_id = fields.Many2one("pos.encargo", string="Folio de encargo", copy=False, index=True)
    pos_encargo_payload_json = fields.Text(string="Payload operación de encargo POS", copy=False)

    def _loads_encargo_payload(self, value):
        if not value:
            return False
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return False

    def _order_fields(self, ui_order):
        values = super()._order_fields(ui_order)
        payload = ui_order.get("pos_encargo_payload")
        if payload:
            values["pos_encargo_payload_json"] = json.dumps(payload, sort_keys=True)
        return values

    def _encargo_payment_method_names(self):
        self.ensure_one()
        return ", ".join(self.payment_ids.mapped("payment_method_id.name"))

    def _create_encargo_from_paid_order(self, payload):
        self.ensure_one()
        operation_uid = payload.get("operation_uid")
        domain = [("initial_pos_order_id", "=", self.id)]
        if operation_uid:
            domain = ["|", ("pos_operation_uid", "=", operation_uid)] + domain
        existing = self.env["pos.encargo"].search(domain, limit=1)
        if existing:
            self.pos_encargo_id = existing.id
            return existing
        required = ["customer_name", "customer_phone", "lines"]
        if any(not payload.get(field) for field in required):
            raise UserError(_("Faltan datos obligatorios del encargo."))
        amount = float(payload.get("amount") or 0)
        if amount <= 0:
            raise UserError(_("El anticipo debe ser mayor a cero."))
        line_vals_list, expected_dates = self.env["pos.encargo"]._prepare_line_vals_from_pos_payload(
            payload.get("lines") or []
        )
        default_expected = (fields.Date.context_today(self) + timedelta(days=7)).isoformat()
        line_commands = [(0, 0, vals) for vals in line_vals_list]
        encargo = self.env["pos.encargo"].create({
            "customer_name": payload["customer_name"].strip(),
            "customer_phone": payload["customer_phone"].strip(),
            "expected_date": min(expected_dates) if expected_dates else default_expected,
            "initial_advance": amount,
            "line_ids": line_commands,
            "pos_config_id": payload.get("pos_config_id") or self.config_id.id,
            "initial_pos_order_id": self.id,
            "pos_operation_uid": operation_uid,
        })
        self.pos_encargo_id = encargo.id
        encargo.register_pos_transaction(
            amount,
            "payment",
            pos_order_id=self.id,
            operation_uid=operation_uid,
            payment_method_name=self._encargo_payment_method_names(),
        )
        return encargo

    def _apply_encargo_operation_from_paid_order(self, payload):
        self.ensure_one()
        action = payload.get("action")
        if action == "create":
            return self._create_encargo_from_paid_order(payload)
        encargo = self.env["pos.encargo"].browse(payload.get("encargo_id")).exists()
        if not encargo:
            raise UserError(_("No se encontró el encargo."))
        self.pos_encargo_id = encargo.id
        operation_uid = payload.get("operation_uid")
        if action == "add_lines":
            already_applied = operation_uid and encargo.payment_ids.filtered(
                lambda p: p.pos_operation_uid == operation_uid
            )
            if not already_applied:
                encargo.pos_add_lines(encargo.id, payload.get("lines") or [])
                amount = float(payload.get("amount") or 0)
                if amount > 0:
                    encargo.register_pos_transaction(
                        amount,
                        "payment",
                        pos_order_id=self.id,
                        operation_uid=operation_uid,
                        payment_method_name=self._encargo_payment_method_names(),
                    )
        elif action in ("payment", "refund"):
            encargo.register_pos_transaction(
                payload.get("amount"),
                action,
                pos_order_id=self.id,
                operation_uid=operation_uid,
                payment_method_name=self._encargo_payment_method_names(),
                cancel_on_refund=bool(payload.get("cancel_on_refund")),
                line_id=payload.get("encargo_line_id"),
                reason=payload.get("reason"),
                cancel_reason=payload.get("cancel_reason"),
                in_store_stock=bool(payload.get("in_store_stock_flag")),
                allow_received_cancel=True,
            )
            if action == "payment" and payload.get("deliver_on_validate"):
                line = encargo.line_ids.filtered(
                    lambda item: item.id == int(payload.get("encargo_line_id") or 0)
                )[:1]
                if not line:
                    raise UserError(_("Seleccione la pieza que se entregará."))
                line.action_deliver(
                    operation_uid=operation_uid,
                    picked_up_by=payload.get("picked_up_by"),
                    note=payload.get("delivery_note"),
                )
        else:
            raise UserError(_("La operación de encargo no es válida."))

    def _get_encargo_receipt_data(self):
        self.ensure_one()
        encargo = self.pos_encargo_id
        if not encargo:
            return False
        folio = encargo.name or ""
        barcode_url = False
        if folio:
            drawing = createBarcodeDrawing(
                "Code128",
                value=folio,
                width=360,
                height=72,
                humanReadable=False,
                quiet=True,
            )
            svg_bytes = renderSVG.drawToString(drawing).encode("utf-8")
            barcode_url = "data:image/svg+xml;base64," + base64.b64encode(svg_bytes).decode("ascii")
        return {
            "folio": folio,
            "customer_name": encargo.customer_name,
            "customer_phone": encargo.customer_phone,
            "barcode_url": barcode_url,
        }

    def _process_order(self, order, draft, existing_order):
        ui_order = order.get("data", {})
        pos_order_id = super()._process_order(order, draft, existing_order)
        if draft:
            return pos_order_id
        pos_order = self.browse(pos_order_id).exists()
        if pos_order and pos_order.state in ("paid", "done", "invoiced"):
            payload = ui_order.get("pos_encargo_payload") or self._loads_encargo_payload(
                pos_order.pos_encargo_payload_json
            )
            if payload:
                pos_order._apply_encargo_operation_from_paid_order(payload)
        return pos_order_id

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
            if pos_order.pos_encargo_id:
                by_id[pos_order.id]["pos_encargo_receipt"] = pos_order._get_encargo_receipt_data()
        return result

    def _export_for_ui(self, order):
        result = super()._export_for_ui(order)
        payload = self._loads_encargo_payload(order.pos_encargo_payload_json)
        if payload:
            result["pos_encargo_payload"] = payload
        if order.pos_encargo_id:
            result["pos_encargo_receipt"] = order._get_encargo_receipt_data()
        return result
