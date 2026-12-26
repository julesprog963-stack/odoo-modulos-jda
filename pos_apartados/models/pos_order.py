import json
import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = "pos.order"

    pos_apartado_create_payload_json = fields.Text(
        string="Payload creacion apartado POS",
        copy=False,
    )
    pos_apartado_payment_payload_json = fields.Text(
        string="Payload abono apartado POS",
        copy=False,
    )

    def _loads_apartado_payload(self, value):
        if not value:
            return False
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return False

    def _dumps_apartado_payload(self, value):
        return json.dumps(value or {}, sort_keys=True) if value else False

    def _get_apartado_payment_method_names(self):
        self.ensure_one()
        return ", ".join(self.payment_ids.mapped("payment_method_id.name"))

    @api.model
    def _validate_apartado_deadline(self, value):
        """Reject malformed dates before they reach fields.Date conversion.

        POS orders can be retried from the browser cache, so validation must
        live on the server as well as in the popup.  In particular, values
        such as ``20206-12-2`` otherwise produce an opaque ValueError.
        """
        if not value:
            return False
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise UserError(
                _(
                    "La fecha limite del apartado debe tener el formato "
                    "AAAA-MM-DD (por ejemplo, 2026-12-02)."
                )
            )
        try:
            fields.Date.to_date(value)
        except (TypeError, ValueError):
            raise UserError(_("La fecha limite del apartado no es válida."))
        return value

    def _order_fields(self, ui_order):
        values = super()._order_fields(ui_order)
        if ui_order.get("pos_apartado_create_payload"):
            values["pos_apartado_create_payload_json"] = self._dumps_apartado_payload(
                ui_order.get("pos_apartado_create_payload")
            )
            values["pos_apartado_payment_payload_json"] = False
        if ui_order.get("pos_apartado_payment_payload"):
            values["pos_apartado_payment_payload_json"] = self._dumps_apartado_payload(
                ui_order.get("pos_apartado_payment_payload")
            )
            values["pos_apartado_create_payload_json"] = False
        return values

    def _create_apartado_from_paid_order(self, payload):
        self.ensure_one()
        operation_uid = payload.get("operation_uid")
        domain = [("final_pos_order_id", "=", self.id)]
        if operation_uid:
            domain = ["|", ("pos_operation_uid", "=", operation_uid)] + domain
        if self.env["pos.apartado"].search(domain, limit=1):
            return
        deadline_date = self._validate_apartado_deadline(payload.get("deadline_date"))
        lines = payload.get("lines") or []
        initial_payment = float(payload.get("initial_payment") or 0)
        if not lines:
            raise UserError(_("No hay productos para apartar."))
        if initial_payment <= 0:
            raise UserError(_("El anticipo inicial es obligatorio."))
        apartado = self.env["pos.apartado"].create(
            {
                "customer_name": payload.get("customer_name"),
                "customer_phone": payload.get("customer_phone"),
                "deadline_date": deadline_date,
                "pos_config_id": payload.get("pos_config_id") or self.config_id.id,
                "final_pos_order_id": self.id,
                "pos_operation_uid": operation_uid,
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": line["product_id"],
                            "qty": line.get("qty", 1),
                            "price_unit": line.get("price_unit", 0),
                            "discount": line.get("discount", 0),
                        },
                    )
                    for line in lines
                ],
            }
        )
        apartado.register_payment_from_pos(
            initial_payment,
            pos_order_id=self.id,
            payment_method_name=self._get_apartado_payment_method_names(),
            pos_operation_uid=operation_uid,
        )

    def _register_apartado_payment_from_paid_order(self, payload):
        self.ensure_one()
        apartado = self.env["pos.apartado"].browse(payload.get("apartado_id")).exists()
        if not apartado:
            raise UserError(_("No se encontro el apartado."))
        action = payload.get("action") or "payment"
        if action not in ("payment", "refund"):
            raise UserError(_("La operación de apartado no es válida."))
        operation_uid = payload.get("operation_uid")
        if apartado.payment_ids.filtered(
            lambda payment: payment.pos_order_id == self
            or (operation_uid and payment.pos_operation_uid == operation_uid)
        ):
            return
        apartado.register_pos_transaction(
            float(payload.get("amount") or 0),
            action,
            pos_order_id=self.id,
            payment_method_name=self._get_apartado_payment_method_names(),
            pos_operation_uid=operation_uid,
            cancel_on_refund=bool(payload.get("cancel_on_refund")),
            reason=payload.get("reason") or False,
        )
        if action == "payment" and payload.get("deliver_on_validate"):
            apartado.action_mark_delivered()

    def _process_order(self, order, draft, existing_order):
        ui_order = order.get("data", {})
        pos_order_id = super()._process_order(order, draft, existing_order)
        if draft:
            return pos_order_id

        pos_order = self.browse(pos_order_id).exists()
        if not pos_order:
            return pos_order_id

        create_payload = ui_order.get("pos_apartado_create_payload") or self._loads_apartado_payload(
            pos_order.pos_apartado_create_payload_json
        )
        if create_payload:
            pos_order._create_apartado_from_paid_order(create_payload)

        payment_payload = ui_order.get("pos_apartado_payment_payload") or self._loads_apartado_payload(
            pos_order.pos_apartado_payment_payload_json
        )
        if payment_payload:
            pos_order._register_apartado_payment_from_paid_order(payment_payload)

        return pos_order_id

    def _export_for_ui(self, order):
        result = super()._export_for_ui(order)
        create_payload = self._loads_apartado_payload(order.pos_apartado_create_payload_json)
        payment_payload = self._loads_apartado_payload(order.pos_apartado_payment_payload_json)
        if create_payload:
            result["pos_apartado_create_payload"] = create_payload
        if payment_payload:
            result["pos_apartado_payment_payload"] = payment_payload
        return result
