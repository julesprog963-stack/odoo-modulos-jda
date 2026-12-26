# -*- coding: utf-8 -*-

import copy
import math

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class PosLocalOrder(models.Model):
    _name = "pos.local.order"
    _description = "Orden local guardada por PDV"
    _order = "saved_at desc, id desc"

    name = fields.Char(string="Referencia", required=True, copy=False, index=True)
    source_uid = fields.Char(string="UID de origen", required=True, copy=False, index=True)
    config_id = fields.Many2one(
        "pos.config", string="Punto de venta", required=True, index=True, ondelete="cascade"
    )
    session_id = fields.Many2one(
        "pos.session", string="Sesión que la guardó", index=True, ondelete="set null"
    )
    company_id = fields.Many2one(
        "res.company", string="Compañía", related="config_id.company_id", store=True, readonly=True
    )
    currency_id = fields.Many2one(
        "res.currency", string="Moneda", related="config_id.currency_id", store=True, readonly=True
    )
    state = fields.Selection(
        [
            ("saved", "Guardada"),
            ("sent", "Enviada a Caja Central"),
            ("paid", "Cobrada"),
            ("cancelled", "Cancelada"),
        ],
        string="Estado",
        default="saved",
        required=True,
        index=True,
        copy=False,
    )
    order_data = fields.Json(string="Datos de la orden", required=True, copy=False)
    partner_id = fields.Many2one("res.partner", string="Cliente", index=True, ondelete="set null")
    partner_name = fields.Char(string="Nombre del cliente", copy=False)
    line_count = fields.Integer(string="Líneas", copy=False)
    amount_total = fields.Monetary(string="Total", currency_field="currency_id", copy=False)
    amount_tax = fields.Monetary(string="Impuestos", currency_field="currency_id", copy=False)
    amount_paid = fields.Monetary(string="Pagado al guardar", currency_field="currency_id", copy=False)
    saved_by = fields.Many2one(
        "res.users", string="Guardada por", default=lambda self: self.env.user, readonly=True, copy=False
    )
    saved_at = fields.Datetime(string="Fecha de guardado", default=fields.Datetime.now, required=True, copy=False)
    paid_at = fields.Datetime(string="Fecha de cobro", readonly=True, copy=False)
    sent_at = fields.Datetime(string="Fecha de envío", readonly=True, copy=False)
    pos_order_id = fields.Many2one(
        "pos.order", string="Orden POS cobrada", readonly=True, copy=False, ondelete="set null"
    )

    _sql_constraints = [
        (
            "pos_local_order_config_source_uid_uniq",
            "unique(config_id, source_uid)",
            "La orden local ya existe en este punto de venta.",
        ),
    ]

    @api.model
    def _get_pos_scope(self, config_id, session_id):
        """Validate the POS scope used by the frontend RPCs."""
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("Se requiere acceso al Punto de Venta."))
        try:
            config_id = int(config_id)
            session_id = int(session_id)
        except (TypeError, ValueError):
            raise AccessError(_("No se pudo validar el punto de venta actual."))

        config = self.env["pos.config"].browse(config_id).exists()
        session = self.env["pos.session"].browse(session_id).exists()
        if not config or not session or session.config_id != config:
            raise AccessError(_("La sesión no pertenece al punto de venta actual."))
        config.check_access_rights("read")
        config.check_access_rule("read")
        session.check_access_rights("read")
        session.check_access_rule("read")
        if config.company_id not in self.env.companies:
            raise AccessError(_("El punto de venta pertenece a otra compañía."))
        if session.state not in ("opened", "opening_control"):
            raise UserError(_("Abre una sesión del PDV para consultar o salvar órdenes."))
        return config, session

    @api.model
    def _normalise_payload(self, payload):
        if not isinstance(payload, dict):
            raise ValidationError(_("La orden local no tiene un formato válido."))

        data = copy.deepcopy(payload)
        lines = data.get("lines") or []
        if not lines:
            raise ValidationError(_("No se pueden guardar órdenes sin productos."))
        if data.get("statement_ids") or data.get("amount_paid") or data.get("amount_return"):
            raise UserError(_("Una orden local no puede tener pagos antes de enviarse a cobrar."))
        if data.get("server_id") or data.get("id") or data.get("state") in ("paid", "done", "invoiced"):
            raise UserError(_("La orden ya fue enviada; consúltala en Caja Central."))
        for field in ("amount_total", "amount_tax"):
            try:
                value = float(data.get(field) or 0)
            except (ValueError, TypeError):
                raise ValidationError(_("Los importes de la orden no son válidos."))
            if not math.isfinite(value):
                raise ValidationError(_("Los importes de la orden no son válidos."))

        source_uid = str(data.get("uid") or "").strip()
        if not source_uid:
            raise ValidationError(_("La orden local no tiene UID de origen."))

        # Never let a server-side POS order id leak into the local snapshot.
        # A POS draft is created only by the explicit Enviar operation.
        data["server_id"] = False
        data["statement_ids"] = []
        data.pop("id", None)
        data.pop("local_saved_order_id", None)

        partner_id = data.get("partner_id") or False
        if isinstance(partner_id, (list, tuple)):
            partner_id = partner_id[0] if partner_id else False
        partner = False
        if partner_id:
            try:
                partner = self.env["res.partner"].browse(int(partner_id)).exists()
            except (TypeError, ValueError):
                partner = False
            partner_id = partner.id if partner else False

        line_count = sum(
            1
            for command in lines
            if isinstance(command, (list, tuple))
            and len(command) >= 3
            and isinstance(command[2], dict)
            and command[2].get("product_id")
        )
        if not line_count or line_count != len(lines) or any(command[0] != 0 for command in lines):
            raise ValidationError(_("No se encontraron líneas de producto en la orden."))

        return {
            "data": data,
            "source_uid": source_uid,
            "name": str(data.get("name") or source_uid),
            "partner_id": partner_id,
            "partner_name": (data.get("partner_name") or (partner.display_name if partner else False)),
            "line_count": line_count,
            "amount_total": float(data.get("amount_total") or 0.0),
            "amount_tax": float(data.get("amount_tax") or 0.0),
            "amount_paid": float(data.get("amount_paid") or 0.0),
        }

    def _summary_for_pos(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "source_uid": self.source_uid,
            "config_id": self.config_id.id,
            "state": self.state,
            "partner_name": self.partner_name or "",
            "line_count": self.line_count,
            "amount_total": self.amount_total,
            "saved_at": fields.Datetime.to_string(self.saved_at) if self.saved_at else "",
        }

    @api.model
    def save_from_ui(self, config_id, session_id, payload, record_id=False):
        config, session = self._get_pos_scope(config_id, session_id)
        prepared = self._normalise_payload(payload)
        # Serialize first save/retries for this POS; no commits outside the RPC.
        self.env.cr.execute("SELECT id FROM pos_config WHERE id = %s FOR UPDATE", [config.id])

        record = self.browse()
        if record_id:
            try:
                record = self.browse(int(record_id)).exists()
            except (TypeError, ValueError):
                record = self.browse()
            if record and record.config_id != config:
                raise AccessError(_("La orden local pertenece a otro punto de venta."))
            if not record:
                raise UserError(_("La orden guardada ya no existe."))
            if record.source_uid != prepared["source_uid"]:
                raise ValidationError(_("El folio de la orden guardada no coincide."))

        if not record:
            record = self.search(
                [("config_id", "=", config.id), ("source_uid", "=", prepared["source_uid"])],
                limit=1,
            )

        if record:
            record._lock_for_update()
            if record.state != "saved":
                raise UserError(_("La orden local ya fue enviada, cobrada o cancelada."))

        vals = {
            "name": prepared["name"],
            "source_uid": prepared["source_uid"],
            "config_id": config.id,
            "session_id": session.id,
            "state": "saved",
            "order_data": prepared["data"],
            "partner_id": prepared["partner_id"],
            "partner_name": prepared["partner_name"],
            "line_count": prepared["line_count"],
            "amount_total": prepared["amount_total"],
            "amount_tax": prepared["amount_tax"],
            "amount_paid": prepared["amount_paid"],
            "saved_by": self.env.user.id,
            "saved_at": fields.Datetime.now(),
            "paid_at": False,
            "pos_order_id": False,
        }
        if record:
            record.sudo().write(vals)
        else:
            record = self.sudo().create(vals)
        return record._summary_for_pos()

    @api.model
    def list_for_pos(self, config_id, session_id):
        config, _session = self._get_pos_scope(config_id, session_id)
        records = self.search(
            [("config_id", "=", config.id), "|", ("state", "=", "saved"),
             "&", ("state", "=", "sent"), "&", ("pos_order_id.state", "=", "draft"),
             ("pos_order_id.payment_ids", "=", False)],
            order="saved_at desc, id desc",
        )
        return [record._summary_for_pos() for record in records]

    @api.model
    def get_for_pos(self, record_id, config_id, session_id):
        config, _session = self._get_pos_scope(config_id, session_id)
        try:
            record = self.browse(int(record_id)).exists()
        except (TypeError, ValueError):
            record = self.browse()
        if not record or record.config_id != config:
            raise AccessError(_("La orden local no pertenece a este punto de venta."))
        if record.state == "sent":
            order = record.pos_order_id
            if not order or order.state != "draft" or order.payment_ids or order.amount_paid:
                raise UserError(_("La orden ya tiene pagos o está cerrada."))
            data = order._export_for_ui(order)
            data["server_id"] = data.pop("id")
            data["uid"] = record.source_uid
            return {"id": record.id, "summary": record._summary_for_pos(), "order": data}
        if record.state != "saved":
            raise UserError(_("La orden local ya no está disponible para cobro."))

        data = copy.deepcopy(record.order_data or {})
        data["local_saved_order_id"] = record.id
        data["local_saved_config_id"] = record.config_id.id
        data["server_id"] = False
        data["statement_ids"] = []
        data.pop("id", None)
        return {"id": record.id, "summary": record._summary_for_pos(), "order": data}

    def _lock_for_update(self):
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        self.env.cr.execute("SELECT id FROM pos_local_order WHERE id = %s FOR UPDATE", [self.id])
        self.invalidate_recordset()

    def action_cancel(self):
        if not self.env.user.has_group("point_of_sale.group_pos_manager"):
            raise AccessError(_("Sólo un administrador de PDV puede cancelar órdenes guardadas."))
        for record in self.sorted("id"):
            record._lock_for_update()
            if record.state == "saved":
                record.sudo().write({"state": "cancelled"})
        return True

    @api.model
    def cron_purge_expired(self):
        """Delete terminal local snapshots after the 30-day retention period.

        The native ``pos.order`` is deliberately not deleted. Its relation to
        this auxiliary record uses ``ondelete='set null'`` so the native POS
        sale, payment, stock and accounting history remain available.
        """
        cutoff = fields.Datetime.subtract(fields.Datetime.now(), days=30)
        domain = [
            ("state", "in", ("paid", "cancelled")),
            ("write_date", "<", cutoff),
        ]
        total = 0
        while True:
            expired = self.sudo().search(domain, order="id", limit=500)
            if not expired:
                break
            count = len(expired)
            expired.unlink()
            total += count
        return total
