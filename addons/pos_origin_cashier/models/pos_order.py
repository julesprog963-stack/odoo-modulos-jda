# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class PosOrder(models.Model):
    _inherit = "pos.order"

    origin_cashier_id = fields.Many2one(
        "hr.employee",
        string="Origin Cashier",
        help="Último empleado que pulsó Enviar en POS antes del cobro.",
        index=True,
        readonly=True,
        copy=False,
        check_company=True,
    )

    @staticmethod
    def _normalize_origin_cashier_id(value):
        """Normalize a POS many2one payload without accepting invalid IDs."""
        if isinstance(value, (list, tuple)):
            value = value[0] if value else False
        if value in (False, None, "", 0, "0"):
            return False
        if isinstance(value, bool):
            raise ValidationError(_("El cajero origen recibido no es válido."))
        try:
            origin_id = int(value)
        except (TypeError, ValueError):
            raise ValidationError(_("El cajero origen recibido no es válido."))
        if origin_id <= 0:
            raise ValidationError(_("El cajero origen recibido no es válido."))
        return origin_id

    @classmethod
    def _origin_cashier_val(cls, ui_order):
        """Safely extract and normalize the origin cashier from the UI payload."""
        origin_id = cls._normalize_origin_cashier_id(
            (ui_order or {}).get("origin_cashier_id")
        )
        return origin_id or False

    @api.model
    def _validate_origin_cashier_payload(self, ui_order, origin_id):
        """Validate the employee against the POS session company before create/write."""
        if not origin_id:
            return False
        employee = self.env["hr.employee"].browse(origin_id).exists()
        if not employee:
            raise ValidationError(_("El cajero origen seleccionado ya no existe."))

        session_id = (ui_order or {}).get("pos_session_id")
        session = self.env["pos.session"].browse(session_id).exists()
        if session and employee.company_id and employee.company_id != session.company_id:
            raise ValidationError(
                _("El cajero origen no pertenece a la compañía de la sesión POS.")
            )
        return origin_id

    def _validate_origin_cashier_write(self, origin_id):
        """Validate direct ORM writes for every order company in the recordset."""
        if not origin_id:
            return False
        employee = self.env["hr.employee"].browse(origin_id).exists()
        if not employee:
            raise ValidationError(_("El cajero origen seleccionado ya no existe."))
        invalid_orders = self.filtered(
            lambda order: employee.company_id and employee.company_id != order.company_id
        )
        if invalid_orders:
            raise ValidationError(
                _("El cajero origen no pertenece a la compañía de la orden POS.")
            )
        return origin_id

    @classmethod
    def _filter_originable(cls, records, origin_id):
        """Allow a new sender only on an explicit resend of an open draft."""
        return records.filtered(
            lambda order: (order.state == "draft" and not order.origin_cashier_id)
            or (order.state == "draft" and order.env.context.get("origin_cashier_explicit_send"))
            or order.origin_cashier_id.id == origin_id
        )

    def write(self, vals):
        """Preserve the sender except for an explicit resend of an open draft."""
        if "origin_cashier_id" in vals:
            vals = dict(vals)
            origin_id = self._normalize_origin_cashier_id(vals.get("origin_cashier_id"))
            self._validate_origin_cashier_write(origin_id)
            vals["origin_cashier_id"] = origin_id
            eligible_orders = self._filter_originable(self, origin_id)
            locked_orders = self - eligible_orders

            results = []
            if eligible_orders:
                results.append(super(PosOrder, eligible_orders).write(vals))
            if locked_orders:
                remaining_vals = {
                    key: value
                    for key, value in vals.items()
                    if key != "origin_cashier_id"
                }
                if remaining_vals:
                    results.append(super(PosOrder, locked_orders).write(remaining_vals))
            return all(results) if results else True

        return super().write(vals)

    @classmethod
    def _extend_order_payload(cls, values, ui_order):
        origin_id = cls._origin_cashier_val(ui_order)
        if origin_id:
            values["origin_cashier_id"] = origin_id
        return values

    @api.model
    def _order_fields(self, ui_order):
        order_fields = super()._order_fields(ui_order)
        origin_id = self._validate_origin_cashier_payload(
            ui_order, self._origin_cashier_val(ui_order)
        )
        return self._extend_order_payload(order_fields, {"origin_cashier_id": origin_id})

    @api.model
    def _process_order(self, order, draft, existing_order):
        data = order.get("data") or {}
        explicit_send = bool(draft and data.get("origin_cashier_explicit_send"))
        if existing_order:
            existing_order = existing_order.with_context(
                origin_cashier_explicit_send=explicit_send
            )
        return super(PosOrder, self.with_context(origin_cashier_explicit_send=explicit_send))._process_order(
            order, draft, existing_order
        )

    def _export_for_ui(self, order):
        result = super()._export_for_ui(order)
        result.update(
            {
                "origin_cashier_id": order.origin_cashier_id.id,
                "origin_cashier_name": order.origin_cashier_id.display_name or False,
            }
        )
        return result
