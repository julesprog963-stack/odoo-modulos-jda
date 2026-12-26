import logging
import re
from datetime import timedelta
from urllib.parse import quote, urlparse

import requests
from markupsafe import Markup, escape

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare

_logger = logging.getLogger(__name__)


ENCARGO_STATES = [
    ("pending", "Encargo"),
    ("purchased", "En compra"),
    ("received", "Recibido"),
    ("received_informed", "Recibido - Enterado"),
    ("received_message", "Recibido - Mensaje"),
    ("partial", "Recibido parcial"),
    ("partial_message", "Parcial - Mensaje"),
    ("partial_reorder", "Parcial - Reencargo"),
    ("not_received", "No llegó"),
    ("not_received_message", "No llegó - Mensaje"),
    ("not_received_reorder", "No llegó - Reencargo"),
    ("called", "Llamado"),
    ("message", "Mensaje"),
    ("undefined", "Indefinido"),
    ("refund", "Devolución"),
    ("delivered", "Entregado"),
    ("cancelled", "Cancelado"),
]

LINE_OPEN_STATES = (
    "pending",
    "purchased",
    "received",
    "received_informed",
    "received_message",
    "partial",
    "partial_message",
    "partial_reorder",
    "not_received",
    "not_received_message",
    "not_received_reorder",
    "called",
    "message",
    "undefined",
    "refund",
)

DELIVERABLE_STATES = (
    "received",
    "received_informed",
    "received_message",
    "partial",
    "partial_message",
    "partial_reorder",
    "called",
    "message",
    "undefined",
)
FOLLOWUP_STATES = (
    "received",
    "received_informed",
    "received_message",
    "partial",
    "partial_message",
    "partial_reorder",
    "not_received",
    "not_received_message",
    "not_received_reorder",
    "called",
    "message",
    "undefined",
)

CANCEL_REASON_SELECTION = [
    ("missing_refund", "No llegó / Reembolso"),
    ("client_rejected", "Rechazada por cliente (pieza en tienda)"),
    ("pickup_expired", "Abandonada / Retiro vencido"),
    ("other", "Otra cancelación"),
]


class PosEncargo(models.Model):
    _name = "pos.encargo"
    _description = "Folio de encargo POS"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(
        string="Folio",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: _("Nuevo"),
        tracking=True,
    )
    active = fields.Boolean(default=True, tracking=True)
    customer_name = fields.Char(string="Cliente", required=True, tracking=True)
    customer_phone = fields.Char(string="Teléfono", required=True, tracking=True)
    line_ids = fields.One2many("pos.encargo.line", "encargo_id", string="Piezas solicitadas", copy=True)
    expected_date = fields.Date(string="Fecha esperada general", tracking=True)
    initial_advance = fields.Monetary(string="Anticipo inicial", default=0.0, tracking=True)
    payment_ids = fields.One2many("pos.encargo.payment", "encargo_id", string="Movimientos de pago")
    delivery_ids = fields.One2many("pos.encargo.delivery", "encargo_id", string="Entregas")
    whatsapp_log_ids = fields.One2many("pos.encargo.whatsapp.log", "encargo_id", string="Mensajes WhatsApp")
    amount_paid = fields.Monetary(string="Abonado neto", compute="_compute_amounts", store=True)
    amount_refunded = fields.Monetary(string="Devuelto", compute="_compute_amounts", store=True)
    final_price = fields.Monetary(string="Valor recibido", compute="_compute_amounts", store=True)
    amount_due = fields.Monetary(string="Saldo recibido pendiente", compute="_compute_amounts", store=True)
    available_credit = fields.Monetary(string="Crédito aún no aplicado", compute="_compute_amounts", store=True)
    currency_id = fields.Many2one(
        "res.currency",
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    state = fields.Selection(
        ENCARGO_STATES,
        compute="_compute_state",
        store=True,
        tracking=True,
    )
    pos_config_id = fields.Many2one("pos.config", string="Punto de venta")
    initial_pos_order_id = fields.Many2one("pos.order", string="Orden POS inicial", copy=False)
    pos_operation_uid = fields.Char(string="UID de creación POS", copy=False, index=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    note = fields.Text(string="Notas")
    ready_since = fields.Datetime(string="Listo desde", compute="_compute_alerts", store=True)
    is_overdue = fields.Boolean(string="Llegada vencida", compute="_compute_alerts", store=True)
    pickup_overdue = fields.Boolean(string="Retiro vencido", compute="_compute_alerts", store=True)

    _sql_constraints = [
        ("nonnegative_advance", "CHECK(initial_advance >= 0)", "El anticipo no puede ser negativo."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if values.get("name", _("Nuevo")) == _("Nuevo"):
                values["name"] = self.env["ir.sequence"].next_by_code("pos.encargo") or _("Nuevo")
        return super().create(vals_list)

    @api.model
    def _get_pickup_alert_days(self):
        raw_value = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("pos_encargos.pickup_alert_days", default="90")
        )
        try:
            days = int(raw_value)
        except (TypeError, ValueError):
            days = 90
        return max(days, 1)

    @api.depends("line_ids.state")
    def _compute_state(self):
        for encargo in self:
            states = set(encargo.line_ids.mapped("state"))
            if not states:
                encargo.state = "pending"
            elif states <= {"cancelled"}:
                encargo.state = "cancelled"
            elif states <= {"delivered", "cancelled"}:
                encargo.state = "delivered"
            elif "refund" in states:
                encargo.state = "refund"
            elif "undefined" in states:
                encargo.state = "undefined"
            elif "not_received_message" in states:
                encargo.state = "not_received_message"
            elif "partial_message" in states:
                encargo.state = "partial_message"
            elif "not_received_reorder" in states:
                encargo.state = "not_received_reorder"
            elif "partial_reorder" in states:
                encargo.state = "partial_reorder"
            elif "message" in states:
                encargo.state = "message"
            elif "received_message" in states:
                encargo.state = "received_message"
            elif "called" in states:
                encargo.state = "called"
            elif "received_informed" in states:
                encargo.state = "received_informed"
            elif states <= {"received", "delivered", "cancelled"}:
                encargo.state = "received"
            elif "partial" in states or len(states) > 1:
                encargo.state = "partial"
            elif "not_received" in states:
                encargo.state = "not_received"
            elif "purchased" in states:
                encargo.state = "purchased"
            else:
                encargo.state = "pending"

    @api.depends(
        "payment_ids.amount",
        "payment_ids.kind",
        "payment_ids.state",
        "line_ids.final_price",
        "line_ids.state",
    )
    def _compute_amounts(self):
        for encargo in self:
            posted = encargo.payment_ids.filtered(lambda p: p.state == "posted")
            paid = sum(posted.filtered(lambda p: p.kind == "payment").mapped("amount"))
            refunded = sum(posted.filtered(lambda p: p.kind == "refund").mapped("amount"))
            encargo.amount_paid = max(paid - refunded, 0.0)
            encargo.amount_refunded = refunded
            active_lines = encargo.line_ids.filtered(lambda line: line.state != "cancelled")
            encargo.final_price = sum(active_lines.mapped("final_price"))
            encargo.amount_due = max(encargo.final_price - encargo.amount_paid, 0.0)
            encargo.available_credit = max(encargo.amount_paid - encargo.final_price, 0.0)

    @api.depends("line_ids.expected_date", "line_ids.state", "line_ids.ready_since", "line_ids.quantity_ready")
    def _compute_alerts(self):
        today = fields.Date.context_today(self)
        alert_days = self._get_pickup_alert_days()
        pickup_limit = fields.Datetime.now() - timedelta(days=alert_days)
        for encargo in self:
            open_lines = encargo.line_ids.filtered(lambda line: line.state in LINE_OPEN_STATES)
            encargo.is_overdue = any(
                line.expected_date and line.expected_date < today and line.quantity_remaining > 0
                for line in open_lines
            )
            ready_dates = encargo.line_ids.filtered(
                lambda line: line.state in DELIVERABLE_STATES and line.quantity_ready > 0 and line.ready_since
            ).mapped("ready_since")
            encargo.ready_since = min(ready_dates) if ready_dates else False
            encargo.pickup_overdue = bool(encargo.ready_since and encargo.ready_since <= pickup_limit)

    @api.model
    def cron_refresh_alerts(self):
        self.search([("active", "=", True)])._compute_alerts()
        self.env["pos.encargo.line"].search([("encargo_id.active", "=", True)])._compute_pickup_overdue()
        return True

    def action_cancel(self):
        for encargo in self:
            encargo.line_ids.filtered(lambda line: line.state not in ("delivered", "cancelled")).action_cancel()

    def action_release_expired(self):
        for encargo in self:
            expired_lines = encargo.line_ids.filtered(
                lambda line: line.pickup_overdue and line.quantity_ready > 0 and line.state in DELIVERABLE_STATES
            )
            if not expired_lines:
                raise UserError(_("No hay piezas vencidas por recoger en este folio."))
            expired_lines.action_release_expired()

    def action_open_refund_wizard(self):
        self.ensure_one()
        if self.amount_paid <= 0 or self.state in ("cancelled", "delivered"):
            raise UserError(_("Este folio no admite una devolución."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Registrar devolución"),
            "res_model": "pos.encargo.backend.refund.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_encargo_id": self.id, "default_amount": self.amount_paid},
        }

    def action_open_zpl_wizard(self):
        self.ensure_one()
        lines = self.line_ids.filtered(lambda line: line.state != "cancelled" and line.quantity_received > 0)
        if not lines:
            lines = self.line_ids.filtered(lambda line: line.state != "cancelled")
        if not lines:
            raise UserError(_("No hay piezas activas para generar etiquetas ZPL."))
        return lines.action_open_zpl_wizard()

    def register_pos_transaction(
        self,
        amount,
        kind,
        pos_order_id=False,
        operation_uid=False,
        payment_method_name=False,
        cancel_on_refund=False,
        line_id=False,
        reason=False,
        cancel_reason=False,
        in_store_stock=False,
        allow_received_cancel=False,
    ):
        self.ensure_one()
        amount = float(amount or 0)
        if kind not in ("payment", "refund") or amount <= 0:
            raise UserError(_("El movimiento debe tener un importe mayor a cero."))
        if operation_uid:
            existing = self.payment_ids.filtered(lambda p: p.pos_operation_uid == operation_uid)
            if existing:
                return existing[0]
        line = self.line_ids.filtered(lambda record: record.id == int(line_id or 0))[:1]
        if kind == "payment":
            if self.state in ("cancelled", "delivered"):
                raise UserError(_("El folio ya está cerrado."))
            if line and self.currency_id.compare_amounts(amount, line.amount_due) == 1:
                raise UserError(_("El abono no puede superar el saldo pendiente."))
        else:
            if self.state == "cancelled":
                raise UserError(_("Un folio cancelado sin reembolso ya no admite devoluciones."))
            if not reason:
                raise UserError(_("Capture el motivo de la devolución."))
            if self.currency_id.compare_amounts(amount, self.amount_paid) == 1:
                raise UserError(_("La devolución no puede superar el importe abonado neto."))
            if line and self.currency_id.compare_amounts(amount, line.refundable_amount) == 1:
                raise UserError(_("La devolución no puede superar el importe reembolsable de la pieza."))
        payment = self.env["pos.encargo.payment"].create({
            "encargo_id": self.id,
            "line_id": line.id,
            "kind": kind,
            "amount": amount,
            "pos_order_id": pos_order_id,
            "pos_operation_uid": operation_uid,
            "payment_method_name": payment_method_name,
            "reason": reason,
            "state": "posted",
        })
        if kind == "refund" and (cancel_on_refund or (line and line.state == "refund")):
            target_lines = line or self.line_ids.filtered(lambda item: item.state not in ("delivered", "cancelled"))
            resolved_reason = cancel_reason or (
                "missing_refund" if line and line.quantity_received <= 0 else "client_rejected"
            )
            resolved_stock = bool(in_store_stock or (line and line.quantity_received > 0))
            target_lines.action_cancel(
                cancel_reason=resolved_reason,
                in_store_stock=resolved_stock,
                note=reason,
                allow_received_cancel=True or allow_received_cancel,
            )
        return payment

    @api.model
    def _prepare_line_vals_from_pos_payload(self, lines_payload):
        if not lines_payload:
            raise UserError(_("Agregue al menos una pieza."))
        default_expected = fields.Date.context_today(self) + timedelta(days=7)
        line_vals_list = []
        expected_dates = []
        for item in lines_payload:
            supplier = self.env["res.partner"].browse(item.get("supplier_id")).exists()
            product_name = (item.get("product_name") or "").strip()
            motorcycle_model = (item.get("motorcycle_model") or "").strip()
            barcode = (item.get("barcode") or "").strip()
            if not supplier or not product_name or not motorcycle_model or not barcode:
                raise UserError(
                    _("Complete proveedor, pieza, modelo de moto y código de producto en todas las líneas.")
                )
            expected_date = item.get("expected_date") or default_expected.isoformat()
            expected_dates.append(expected_date)
            quantity = float(item.get("quantity") or 0)
            if quantity <= 0:
                raise UserError(_("La cantidad de cada pieza debe ser mayor a cero."))
            location = self.env["pos.encargo.supplier.location"].browse(item.get("supplier_location_id")).exists()
            if supplier.pos_encargo_multi_location and not location:
                raise UserError(
                    _("Seleccione la ubicación de %s en todas las piezas correspondientes.") % supplier.display_name
                )
            if location and (
                not supplier.pos_encargo_multi_location or location.supplier_id != supplier or not location.active
            ):
                raise UserError(_("La ubicación indicada no es válida para %s.") % supplier.display_name)
            line_vals_list.append({
                "supplier_id": supplier.id,
                "expected_date": expected_date,
                "supplier_location_id": location.id,
                "product_name": product_name,
                "motorcycle_model": motorcycle_model,
                "motorcycle_year": (item.get("motorcycle_year") or "").strip() or False,
                "barcode": barcode,
                "quantity": quantity,
            })
        return line_vals_list, expected_dates

    @api.model
    def pos_add_lines(self, encargo_id, lines):
        encargo = self.browse(encargo_id).exists()
        if not encargo:
            raise UserError(_("No se encontró el encargo."))
        if encargo.state == "cancelled":
            raise UserError(_("No se pueden agregar piezas a un folio cancelado."))
        line_vals_list, expected_dates = self._prepare_line_vals_from_pos_payload(lines)
        max_seq = max(encargo.line_ids.mapped("sequence") or [0])
        for offset, line_vals in enumerate(line_vals_list, start=1):
            line_vals["encargo_id"] = encargo.id
            line_vals["sequence"] = max_seq + offset * 10
        created_lines = self.env["pos.encargo.line"].create(line_vals_list)
        if expected_dates:
            min_new = min(expected_dates)
            if not encargo.expected_date or min_new < encargo.expected_date.isoformat():
                encargo.expected_date = min_new
        summary = ", ".join(f"{line.quantity:g} x {line.product_name}" for line in created_lines)
        encargo.message_post(body=_("Pieza(s) agregada(s) desde POS al folio: %s") % summary)
        return encargo._export_for_pos()

    @api.model
    def pos_update_phone(self, encargo_id, phone):
        encargo = self.browse(encargo_id).exists()
        if not encargo:
            raise UserError(_("No se encontró el encargo."))
        clean_phone = (phone or "").strip()
        digits = re.sub(r"\D+", "", clean_phone)
        if not digits:
            raise UserError(_("Capture un número de teléfono válido."))
        old_phone = encargo.customer_phone
        if old_phone != clean_phone:
            encargo.write({"customer_phone": clean_phone})
            encargo.message_post(
                body=_("Teléfono actualizado desde POS: %s → %s") % (old_phone or "-", clean_phone)
            )
        return encargo._export_for_pos()

    @api.model
    def pos_reject_line_no_refund(self, line_id, note=False):
        line = self.env["pos.encargo.line"].browse(line_id).exists()
        if not line:
            raise UserError(_("No se encontró la pieza del encargo."))
        if line.state in ("delivered", "cancelled"):
            raise UserError(_("La pieza %s ya está cerrada.") % line.product_name)
        line.action_cancel(
            cancel_reason="client_rejected",
            in_store_stock=line.quantity_received > 0,
            note=(note or "").strip() or _("Cliente ya no quiere la pieza (anticipo retenido en folio)"),
            allow_received_cancel=True,
        )
        return line.encargo_id._export_for_pos()

    @api.model
    def pos_list_suppliers(self):
        company_id = self.env.company.id
        purchase_partner_ids = (
            self.env["purchase.order"]
            .sudo()
            .search([("company_id", "=", company_id)])
            .mapped("partner_id")
            .ids
        )
        suppliers = self.env["res.partner"].sudo().search(
            [
                ("active", "=", True),
                ("company_id", "in", [False, company_id]),
                "|",
                ("supplier_rank", ">", 0),
                ("id", "in", purchase_partner_ids),
            ],
            order="name asc",
            limit=300,
        )
        return [
            {
                "id": supplier.id,
                "display_name": supplier.display_name,
                "multi_location": supplier.pos_encargo_multi_location,
                "locations": [
                    {"id": location.id, "name": location.name}
                    for location in supplier.pos_encargo_location_ids.filtered("active")
                ],
            }
            for supplier in suppliers
        ]

    @api.model
    def pos_find_existing_products(self, term):
        if not term:
            return []
        company_id = self.env.company.id
        products = self.env["product.product"].sudo().search(
            [
                ("available_in_pos", "=", True),
                ("barcode", "=", term),
                ("company_id", "in", [False, company_id]),
            ],
            limit=8,
        )
        return [
            {
                "id": p.id,
                "name": p.display_name,
                "barcode": p.barcode,
                "qty_available": p.qty_available,
            }
            for p in products
        ]

    @api.model
    def pos_search_encargos(self, term=False, state_filter=False):
        domain = [
            ("active", "=", True),
            ("company_id", "=", self.env.company.id),
            ("state", "not in", ("cancelled", "delivered")),
        ]
        if state_filter == "ready":
            ready_encargo_ids = self.env["pos.encargo.line"].search([
                ("state", "in", list(DELIVERABLE_STATES)),
                ("quantity_ready", ">", 0),
                ("company_id", "=", self.env.company.id),
            ]).mapped("encargo_id").ids
            domain.append(("id", "in", ready_encargo_ids))
        elif state_filter == "refund":
            refund_encargo_ids = self.env["pos.encargo.line"].search([
                ("state", "=", "refund"),
                ("company_id", "=", self.env.company.id),
            ]).mapped("encargo_id").ids
            domain.append(("id", "in", refund_encargo_ids))
        elif state_filter == "followup":
            followup_encargo_ids = self.env["pos.encargo.line"].search([
                (
                    "state",
                    "in",
                    [
                        "called",
                        "message",
                        "received_message",
                        "partial_message",
                        "partial_reorder",
                        "not_received_message",
                        "not_received_reorder",
                        "undefined",
                        "not_received",
                        "partial",
                    ],
                ),
                ("company_id", "=", self.env.company.id),
            ]).mapped("encargo_id").ids
            domain.append(("id", "in", followup_encargo_ids))
        elif state_filter == "in_progress":
            progress_encargo_ids = self.env["pos.encargo.line"].search([
                ("state", "in", ["pending", "purchased"]),
                ("company_id", "=", self.env.company.id),
            ]).mapped("encargo_id").ids
            domain.append(("id", "in", progress_encargo_ids))
        elif state_filter == "expired":
            expired_encargo_ids = self.env["pos.encargo.line"].search([
                ("pickup_overdue", "=", True),
                ("quantity_ready", ">", 0),
                ("company_id", "=", self.env.company.id),
            ]).mapped("encargo_id").ids
            domain.append(("id", "in", expired_encargo_ids))

        if term:
            clean_term = term.strip()
            normalized_folio = re.sub(r"[-'’_\\]+", "/", clean_term).upper()
            matching_lines = self.env["pos.encargo.line"].search([
                "|",
                "|",
                ("product_name", "ilike", clean_term),
                ("barcode", "ilike", clean_term),
                ("shelf_location", "ilike", clean_term),
            ]).mapped("encargo_id").ids
            domain += [
                "|",
                "|",
                "|",
                "|",
                ("name", "ilike", clean_term),
                ("name", "ilike", normalized_folio),
                ("customer_name", "ilike", clean_term),
                ("customer_phone", "ilike", clean_term),
                ("id", "in", matching_lines),
            ]
        return self.search(domain, order="create_date desc, id desc", limit=200)._export_list_for_pos()

    @api.model
    def pos_cancel_line(self, line_id):
        line = self.env["pos.encargo.line"].browse(line_id).exists()
        if not line:
            raise UserError(_("No se encontró la pieza del encargo."))
        line.action_cancel()
        return line.encargo_id._export_for_pos()

    @api.model
    def pos_deliver_line(self, line_id, operation_uid=False, picked_up_by=False, note=False):
        line = self.env["pos.encargo.line"].browse(line_id).exists()
        if not line:
            raise UserError(_("No se encontró la pieza del encargo."))
        line.action_deliver(operation_uid=operation_uid, picked_up_by=picked_up_by, note=note)
        return line.encargo_id._export_for_pos()

    @api.model
    def pos_deliver_all(self, encargo_id, operation_uid=False, picked_up_by=False, note=False):
        """Deliver every ready and fully paid line in one audited operation."""
        encargo = self.browse(encargo_id).exists()
        if not encargo:
            raise UserError(_("No se encontró el encargo."))
        deliverable = encargo.line_ids.filtered(
            lambda line: line.state in DELIVERABLE_STATES
            and line.quantity_ready > 0
            and line.currency_id.compare_amounts(line.amount_due, 0) <= 0
        )
        if not deliverable:
            already_delivered = operation_uid and encargo.line_ids.delivery_ids.filtered(
                lambda delivery: delivery.operation_uid and delivery.operation_uid.startswith(f"{operation_uid}:")
            )
            if already_delivered:
                return encargo._export_for_pos()
            raise UserError(_("No hay piezas listas y liquidadas para entregar en este folio."))
        for line in deliverable:
            line_uid = f"{operation_uid}:{line.id}" if operation_uid else False
            line.action_deliver(operation_uid=line_uid, picked_up_by=picked_up_by, note=note)
        return encargo._export_for_pos()

    def _export_for_pos(self):
        values = self._export_list_for_pos()
        return values[0] if len(values) == 1 else values

    def _export_list_for_pos(self):
        result = []
        for encargo in self:
            open_lines = encargo.line_ids.filtered(
                lambda item: item.state not in ("cancelled", "delivered")
            )
            exported_lines = [line._export_for_pos() for line in open_lines]
            result.append({
                "id": encargo.id,
                "name": encargo.name,
                "customer_name": encargo.customer_name,
                "customer_phone": encargo.customer_phone,
                "amount_paid": encargo.amount_paid,
                "amount_refunded": encargo.amount_refunded,
                "amount_due": encargo.amount_due,
                "available_credit": encargo.available_credit,
                "state": encargo.state,
                "pickup_overdue": encargo.pickup_overdue,
                "can_edit": encargo.state not in ("delivered", "cancelled"),
                "can_edit_lines": any(item.get("edit_mode") for item in exported_lines),
                "lines": exported_lines,
            })
        return result

    @api.model
    def pos_edit_encargo(self, encargo_id, payload):
        encargo = self.browse(encargo_id).exists()
        if not encargo:
            raise UserError(_("No se encontró el encargo."))
        if encargo.state in ("delivered", "cancelled"):
            raise UserError(_("Un folio cerrado (%s) ya no puede editarse.") % encargo.name)

        payload = payload or {}
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        changes = []

        if "customer_name" in payload:
            new_name = (payload.get("customer_name") or "").strip()
            if not new_name:
                raise UserError(_("Capture el nombre del cliente."))
            if new_name != encargo.customer_name:
                changes.append(_("Cliente: %s → %s") % (encargo.customer_name, new_name))
                encargo.customer_name = new_name

        if "customer_phone" in payload:
            new_phone = (payload.get("customer_phone") or "").strip()
            if not re.sub(r"\D+", "", new_phone):
                raise UserError(_("Capture un número de teléfono válido."))
            if new_phone != encargo.customer_phone:
                changes.append(_("Teléfono: %s → %s") % (encargo.customer_phone, new_phone))
                encargo.customer_phone = new_phone

        for item in payload.get("updates") or []:
            line = encargo.line_ids.filtered(lambda record: record.id == int(item.get("line_id") or 0))[:1]
            if not line:
                raise UserError(_("No se encontró la pieza a editar."))
            edit_mode = line._get_pos_edit_mode()
            if not edit_mode:
                raise UserError(
                    _("La pieza %s ya está en compra o recibida y no puede editarse.") % line.product_name
                )

            if edit_mode == "full":
                if item.get("remove"):
                    line.action_cancel(
                        cancel_reason="other",
                        note=_("Quitada al editar pedido desde POS"),
                    )
                    changes.append(_("Pieza quitada: %s") % line.product_name)
                    continue
                line_vals = self._prepare_line_vals_from_pos_payload([item])[0][0]
                is_changed = any([
                    line_vals["supplier_id"] != line.supplier_id.id,
                    (line_vals["supplier_location_id"] or False) != (line.supplier_location_id.id or False),
                    line_vals["expected_date"] != (line.expected_date.isoformat() if line.expected_date else False),
                    line_vals["product_name"] != (line.product_name or ""),
                    line_vals["motorcycle_model"] != (line.motorcycle_model or ""),
                    (line_vals["motorcycle_year"] or False) != (line.motorcycle_year or False),
                    line_vals["barcode"] != (line.barcode or ""),
                    float_compare(line_vals["quantity"], line.quantity, precision_digits=precision) != 0,
                ])
                if is_changed:
                    if line.state != "pending" or line.purchase_order_id or line.needs_reorder:
                        line_vals.update({
                            "state": "pending",
                            "purchase_order_id": False,
                            "needs_reorder": False,
                            "receipt_outcome_context": False,
                        })
                    old_label = f"{line.quantity:g} x {line.product_name}"
                    line.write(line_vals)
                    changes.append(
                        _("Pieza editada: %s → %g x %s") % (old_label, line.quantity, line.product_name)
                    )
                continue

            # edit_mode == "missing_only": keep arrived units untouched; split/remove missing portion only
            arrived = line.quantity_received
            old_missing = line.quantity_remaining
            kept_state = "received_message" if line.state == "partial_message" else "received"
            if item.get("remove"):
                kept_vals = {
                    "quantity": arrived,
                    "needs_reorder": False,
                    "receipt_outcome_context": "complete",
                    "state": kept_state,
                }
                if not line.ready_since:
                    kept_vals["ready_since"] = fields.Datetime.now()
                line.write(kept_vals)
                changes.append(
                    _("Faltante quitado (%s): se conservan %g unidad(es) recibida(s)") % (line.product_name, arrived)
                )
                continue

            line_vals = self._prepare_line_vals_from_pos_payload([item])[0][0]
            is_changed = any([
                line_vals["supplier_id"] != line.supplier_id.id,
                (line_vals["supplier_location_id"] or False) != (line.supplier_location_id.id or False),
                line_vals["expected_date"] != (line.expected_date.isoformat() if line.expected_date else False),
                line_vals["product_name"] != (line.product_name or ""),
                line_vals["motorcycle_model"] != (line.motorcycle_model or ""),
                (line_vals["motorcycle_year"] or False) != (line.motorcycle_year or False),
                line_vals["barcode"] != (line.barcode or ""),
                float_compare(line_vals["quantity"], old_missing, precision_digits=precision) != 0,
            ])
            if is_changed:
                kept_vals = {
                    "quantity": arrived,
                    "needs_reorder": False,
                    "receipt_outcome_context": "complete",
                    "state": kept_state,
                }
                if not line.ready_since:
                    kept_vals["ready_since"] = fields.Datetime.now()
                line.write(kept_vals)
                max_seq = max(encargo.line_ids.mapped("sequence") or [0])
                line_vals.update({
                    "encargo_id": encargo.id,
                    "sequence": max_seq + 10,
                    "state": "pending",
                })
                new_line = self.env["pos.encargo.line"].create(line_vals)
                changes.append(
                    _("Faltante de %s (%g) separado a nueva pieza pendiente %g x %s (se conservan %g recibida(s))")
                    % (line.product_name, old_missing, new_line.quantity, new_line.product_name, arrived)
                )

        new_lines_payload = payload.get("new_lines") or []
        if new_lines_payload:
            new_vals_list, _new_dates = self._prepare_line_vals_from_pos_payload(new_lines_payload)
            max_seq = max(encargo.line_ids.mapped("sequence") or [0])
            for offset, line_vals in enumerate(new_vals_list, start=1):
                line_vals["encargo_id"] = encargo.id
                line_vals["sequence"] = max_seq + offset * 10
            created = self.env["pos.encargo.line"].create(new_vals_list)
            added_summary = ", ".join(f"{item.quantity:g} x {item.product_name}" for item in created)
            changes.append(_("Pieza(s) agregada(s): %s") % added_summary)

        active_lines = encargo.line_ids.filtered(lambda item: item.state != "cancelled")
        if not active_lines:
            raise UserError(
                _("El folio debe conservar al menos una pieza activa. Si desea cancelarlo completo, use Cancelar o Devolver.")
            )
        open_dates = active_lines.filtered(lambda item: item.expected_date).mapped("expected_date")
        if open_dates:
            encargo.expected_date = min(open_dates)
        if changes:
            encargo.message_post(body=_("Pedido editado desde POS:<br/>%s") % "<br/>".join(changes))
        return encargo._export_for_pos()


class PosEncargoLine(models.Model):
    _name = "pos.encargo.line"
    _description = "Pieza de folio de encargo"
    _inherit = ["mail.thread"]
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    encargo_id = fields.Many2one("pos.encargo", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="encargo_id.company_id", store=True, index=True)
    currency_id = fields.Many2one(related="encargo_id.currency_id", store=True)
    customer_name = fields.Char(related="encargo_id.customer_name", store=True)
    customer_phone = fields.Char(related="encargo_id.customer_phone", store=True)
    folio_initial_advance = fields.Monetary(related="encargo_id.initial_advance", string="Anticipo del folio")
    supplier_id = fields.Many2one("res.partner", string="Proveedor", required=True, tracking=True)
    supplier_has_multiple_locations = fields.Boolean(related="supplier_id.pos_encargo_multi_location")
    supplier_location_id = fields.Many2one(
        "pos.encargo.supplier.location",
        string="Ubicación del proveedor",
        tracking=True,
        domain="[('supplier_id', '=', supplier_id), ('active', '=', True)]",
    )
    expected_date = fields.Date(string="Fecha esperada", required=True, tracking=True)
    product_name = fields.Char(string="Pieza solicitada", required=True, tracking=True)
    motorcycle_model = fields.Char(string="Modelo de la moto", required=True, tracking=True)
    motorcycle_year = fields.Char(string="Año")
    barcode = fields.Char(string="Código de producto")
    shelf_location = fields.Char(string="Ubicación / Gaveta", tracking=True, copy=False)
    quantity = fields.Float(
        string="Cantidad",
        required=True,
        default=1.0,
        digits="Product Unit of Measure",
        tracking=True,
    )
    quantity_received = fields.Float(
        string="Recibida",
        default=0.0,
        copy=False,
        digits="Product Unit of Measure",
        tracking=True,
    )
    quantity_remaining = fields.Float(
        string="Pendiente",
        compute="_compute_quantities",
        store=True,
        digits="Product Unit of Measure",
    )
    quantity_delivered = fields.Float(
        string="Entregada",
        default=0.0,
        copy=False,
        digits="Product Unit of Measure",
        tracking=True,
    )
    quantity_ready = fields.Float(
        string="Lista",
        compute="_compute_quantities",
        store=True,
        digits="Product Unit of Measure",
    )
    quantity_nonconforming = fields.Float(
        string="No conforme",
        default=0.0,
        copy=False,
        digits="Product Unit of Measure",
    )
    final_price = fields.Monetary(string="Valor recibido", default=0.0, tracking=True)
    amount_paid = fields.Monetary(string="Pago aplicado", compute="_compute_financials")
    amount_due = fields.Monetary(string="Saldo de la línea", compute="_compute_financials")
    refundable_amount = fields.Monetary(string="Máximo reembolsable", compute="_compute_financials")
    state = fields.Selection(ENCARGO_STATES, default="pending", required=True, tracking=True)
    needs_reorder = fields.Boolean(string="Pendiente de reencargo", default=False, tracking=True)
    purchase_order_id = fields.Many2one("purchase.order", string="Orden actual", copy=False, tracking=True)
    purchase_order_history_ids = fields.Many2many(
        "purchase.order",
        "pos_encargo_line_purchase_history_rel",
        "line_id",
        "purchase_order_id",
        string="Historial de compras",
        copy=False,
    )
    purchase_note_line_ids = fields.One2many("purchase.order.line", "encargo_line_id", string="Líneas informativas")
    receipt_line_ids = fields.One2many("pos.encargo.receipt", "line_id", string="Recepciones")
    delivery_ids = fields.One2many("pos.encargo.delivery", "line_id", string="Entregas")
    whatsapp_log_ids = fields.One2many("pos.encargo.whatsapp.log", "line_id", string="Mensajes WhatsApp")
    ready_since = fields.Datetime(string="Lista desde", copy=False)
    received_date = fields.Date(string="Fecha de recepción", copy=False, tracking=True)
    days_since_ready = fields.Integer(string="Días en tienda", compute="_compute_days_since_ready")
    pickup_overdue = fields.Boolean(string="Retiro vencido", compute="_compute_pickup_overdue", store=True)
    receipt_outcome_context = fields.Selection(
        [
            ("complete", "Recibo completo"),
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada"),
        ],
        string="Contexto de recepción",
        copy=False,
        tracking=True,
    )
    cancel_reason = fields.Selection(
        CANCEL_REASON_SELECTION,
        string="Motivo de cancelación",
        tracking=True,
        copy=False,
    )
    in_store_stock_flag = fields.Boolean(
        string="Pieza quedó en tienda",
        default=False,
        tracking=True,
        copy=False,
    )
    cancel_note = fields.Char(string="Detalle de cancelación", tracking=True, copy=False)
    supplier_return_pending = fields.Boolean(
        string="Devolución / NC proveedor pendiente",
        default=False,
        tracking=True,
        copy=False,
    )
    supplier_issue_note = fields.Char(string="Incidencia proveedor", tracking=True, copy=False)
    substitute_name = fields.Char(string="Pieza sustituta aceptada", tracking=True)
    substitution_reason = fields.Char(string="Motivo de sustitución", tracking=True)
    review_note = fields.Text(string="Revisión / incidencia")
    whatsapp_url = fields.Char(string="Enlace WhatsApp", compute="_compute_whatsapp_url")

    _sql_constraints = [
        ("positive_quantity", "CHECK(quantity > 0)", "La cantidad debe ser mayor a cero."),
        ("nonnegative_price", "CHECK(final_price >= 0)", "El precio no puede ser negativo."),
    ]

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        encargo_id = values.get("encargo_id") or self.env.context.get("default_encargo_id")
        if encargo_id:
            encargo = self.env["pos.encargo"].browse(encargo_id).exists()
            last_line = encargo.line_ids.sorted(lambda item: (item.sequence, item.id))[-1:] if encargo else False
            if last_line:
                if "supplier_id" in fields_list and not values.get("supplier_id"):
                    values["supplier_id"] = last_line.supplier_id.id
                if (
                    "supplier_location_id" in fields_list
                    and not values.get("supplier_location_id")
                    and last_line.supplier_location_id
                ):
                    values["supplier_location_id"] = last_line.supplier_location_id.id
                if "expected_date" in fields_list and not values.get("expected_date") and last_line.expected_date:
                    values["expected_date"] = last_line.expected_date
                if (
                    "motorcycle_model" in fields_list
                    and not values.get("motorcycle_model")
                    and last_line.motorcycle_model
                ):
                    values["motorcycle_model"] = last_line.motorcycle_model
                if (
                    "motorcycle_year" in fields_list
                    and not values.get("motorcycle_year")
                    and last_line.motorcycle_year
                ):
                    values["motorcycle_year"] = last_line.motorcycle_year
        return values

    @api.constrains("supplier_id", "supplier_location_id")
    def _check_supplier_location(self):
        for line in self:
            multi_location = line.supplier_id.pos_encargo_multi_location
            if multi_location and not line.supplier_location_id:
                raise ValidationError(
                    _("Seleccione la ubicación de %s para la pieza %s.")
                    % (line.supplier_id.display_name, line.product_name or _("del encargo"))
                )
            if line.supplier_location_id and (
                not multi_location or line.supplier_location_id.supplier_id != line.supplier_id
            ):
                raise ValidationError(_("La ubicación seleccionada no pertenece al proveedor de la pieza."))

    @api.depends("ready_since", "state", "quantity_ready")
    def _compute_days_since_ready(self):
        now = fields.Datetime.now()
        for line in self:
            if line.state in DELIVERABLE_STATES and line.quantity_ready > 0 and line.ready_since:
                line.days_since_ready = max((now - line.ready_since).days, 0)
            else:
                line.days_since_ready = 0

    @api.depends("ready_since", "state", "quantity_ready")
    def _compute_pickup_overdue(self):
        alert_days = self.env["pos.encargo"]._get_pickup_alert_days()
        now = fields.Datetime.now()
        for line in self:
            if line.state in DELIVERABLE_STATES and line.quantity_ready > 0 and line.ready_since:
                days = max((now - line.ready_since).days, 0)
                line.pickup_overdue = days >= alert_days
            else:
                line.pickup_overdue = False

    def _format_whatsapp_phone(self):
        self.ensure_one()
        return self._normalize_phone_digits(self.customer_phone)

    @api.model
    def _normalize_phone_digits(self, phone):
        digits = re.sub(r"\D+", "", phone or "")
        if len(digits) == 10:
            digits = f"52{digits}"
        return digits

    @api.model
    def _phones_match_last10(self, phone_a, phone_b):
        da = re.sub(r"\D+", "", phone_a or "")
        db = re.sub(r"\D+", "", phone_b or "")
        if not da or not db:
            return False
        if len(da) >= 10 and len(db) >= 10:
            return da[-10:] == db[-10:]
        return da == db

    def _infer_outcome_context(self):
        self.ensure_one()
        if self.quantity_received > 0 and self.quantity_remaining <= 0:
            return "complete"
        if self.quantity_received > 0 and self.quantity_remaining > 0:
            return "partial"
        if self.receipt_outcome_context == "wrong_item":
            return "wrong_item"
        return "missing"

    def _build_whatsapp_message(self, outcome_context=False):
        self.ensure_one()
        context_key = outcome_context or self._infer_outcome_context()
        company = self.company_id.name or _("Refacciones Arsenio")
        customer = self.customer_name or _("cliente")
        folio = self.encargo_id.name or ""
        piece = f"{self.product_name or ''} ({self.motorcycle_model or ''})".strip()
        balance_text = (
            _("Saldo pendiente: $%s.") % f"{self.amount_due:,.2f}"
            if self.amount_due > 0
            else _("Ya se encuentra liquidado.")
        )
        if context_key == "complete":
            return _(
                "Hola %s, te saludamos de %s. Tu encargo %s (%s) ya llegó completo (%g de %g pieza(s)) y está listo para recoger en tienda. %s"
            ) % (customer, company, folio, piece, self.quantity_received or self.quantity, self.quantity, balance_text)
        if context_key == "partial":
            return _(
                "Hola %s, te saludamos de %s. De tu encargo %s (%s) llegaron %g de %g pieza(s) (faltan %g). ¿Deseas que reencarguemos el faltante, cerramos con lo recibido o pasamos a devolución? %s"
            ) % (
                customer,
                company,
                folio,
                piece,
                self.quantity_received,
                self.quantity,
                self.quantity_remaining,
                balance_text,
            )
        if context_key == "wrong_item":
            return _(
                "Hola %s, te saludamos de %s. Sobre tu encargo %s (%s): la pieza llegó equivocada o dañada del proveedor. ¿Prefieres que la reencarguemos o pasamos a devolución / vale en caja?"
            ) % (customer, company, folio, piece)
        return _(
            "Hola %s, te saludamos de %s. Sobre tu encargo %s (%s): lamentablemente no llegó con el proveedor en este envío (0 de %g). ¿Prefieres que lo reencarguemos o pasamos a devolución / vale en caja?"
        ) % (customer, company, folio, piece, self.quantity)

    @api.depends(
        "customer_phone",
        "customer_name",
        "encargo_id.name",
        "product_name",
        "motorcycle_model",
        "quantity",
        "quantity_received",
        "quantity_remaining",
        "receipt_outcome_context",
        "state",
        "amount_due",
        "company_id.name",
    )
    def _compute_whatsapp_url(self):
        for line in self:
            digits = line._format_whatsapp_phone()
            if not digits:
                line.whatsapp_url = False
                continue
            message = line._build_whatsapp_message()
            line.whatsapp_url = f"https://wa.me/{digits}?text={quote(message)}"

    def _build_meta_interactive_buttons(self, outcome_context):
        self.ensure_one()
        context_key = outcome_context or self._infer_outcome_context()
        if context_key == "complete":
            return [
                {
                    "type": "reply",
                    "reply": {"id": f"encargo:{self.id}:informed", "title": "Enterado, paso"},
                },
                {
                    "type": "reply",
                    "reply": {"id": f"encargo:{self.id}:talk_sales", "title": "Hablar con vendedor"},
                },
            ]
        if context_key == "partial":
            return [
                {
                    "type": "reply",
                    "reply": {"id": f"encargo:{self.id}:partial_reorder", "title": "Reencargar faltante"},
                },
                {
                    "type": "reply",
                    "reply": {"id": f"encargo:{self.id}:partial_close", "title": "Solo lo recibido"},
                },
                {
                    "type": "reply",
                    "reply": {"id": f"encargo:{self.id}:partial_refund", "title": "Devolución / Vale"},
                },
            ]
        return [
            {
                "type": "reply",
                "reply": {"id": f"encargo:{self.id}:missing_reorder", "title": "Reencargar pieza"},
            },
            {
                "type": "reply",
                "reply": {"id": f"encargo:{self.id}:missing_refund", "title": "Devolución / Vale"},
            },
            {
                "type": "reply",
                "reply": {"id": f"encargo:{self.id}:talk_sales", "title": "Hablar con vendedor"},
            },
        ]

    @api.model
    def _send_meta_cloud_payload(self, phone_id, token, api_version, to_digits, payload_builder):
        version = (api_version or "v21.0").strip("/") or "v21.0"
        url = f"https://graph.facebook.com/{version}/{phone_id}/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        def _post_once(target_digits):
            try:
                response = requests.post(url, json=payload_builder(target_digits), headers=headers, timeout=15)
            except Exception as exc:
                _logger.warning("Fallo HTTP Meta Cloud API hacia %s: %s", target_digits, exc)
                return {
                    "ok": False,
                    "status_code": 0,
                    "wamid": False,
                    "detail": str(exc)[:1000],
                    "error_code": False,
                    "used_phone": target_digits,
                }
            data = {}
            try:
                data = response.json() or {}
            except ValueError:
                data = {}
            if 200 <= response.status_code < 300:
                messages = data.get("messages") or []
                wamid = messages[0].get("id") if messages and isinstance(messages[0], dict) else False
                return {
                    "ok": True,
                    "status_code": response.status_code,
                    "wamid": wamid,
                    "detail": (response.text or "")[:1000],
                    "error_code": False,
                    "used_phone": target_digits,
                }
            err = data.get("error") or {}
            err_code = err.get("code")
            err_msg = err.get("message") or (response.text or "")[:400]
            detail = f"HTTP {response.status_code}"
            if err_code:
                detail += f" (#{err_code})"
            if err_msg:
                detail += f": {err_msg}"
            return {
                "ok": False,
                "status_code": response.status_code,
                "wamid": False,
                "detail": detail[:1000],
                "error_code": err_code or False,
                "used_phone": target_digits,
            }

        res = _post_once(to_digits)
        if not res["ok"] and res.get("error_code") == 131030:
            alt_digits = False
            if len(to_digits) == 12 and to_digits.startswith("52"):
                alt_digits = f"521{to_digits[2:]}"
            elif len(to_digits) == 13 and to_digits.startswith("521"):
                alt_digits = f"52{to_digits[3:]}"
            if alt_digits:
                res = _post_once(alt_digits)
        return res

    @api.model
    def _send_meta_cloud_text(self, to_digits, text_body):
        params = self.env["ir.config_parameter"].sudo()
        phone_id = (params.get_param("pos_encargos.whatsapp_meta_phone_id", default="") or "").strip()
        token = (params.get_param("pos_encargos.whatsapp_meta_token", default="") or "").strip()
        api_version = (params.get_param("pos_encargos.whatsapp_meta_api_version", default="v21.0") or "v21.0").strip()
        digits = self._normalize_phone_digits(to_digits)
        if not phone_id or not token or not digits:
            return {
                "ok": False,
                "status_code": 0,
                "wamid": False,
                "detail": _("Credenciales Meta Cloud API o teléfono faltantes."),
                "error_code": False,
                "used_phone": digits or "",
            }
        return self._send_meta_cloud_payload(
            phone_id,
            token,
            api_version,
            digits,
            lambda target: {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": target,
                "type": "text",
                "text": {"body": text_body},
            },
        )

    @api.model
    def _send_meta_cloud_interactive_test(self, phone_id, token, api_version, to_digits):
        return self._send_meta_cloud_payload(
            phone_id,
            token,
            api_version,
            to_digits,
            lambda target: {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": target,
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {
                        "text": "Prueba de conexión desde Odoo Refacciones Arsenio. Toca el botón para verificar respuesta automática."
                    },
                    "footer": {"text": "Prueba Meta Cloud API"},
                    "action": {
                        "buttons": [
                            {
                                "type": "reply",
                                "reply": {"id": "test:ping", "title": "Confirmar prueba"},
                            }
                        ]
                    },
                },
            },
        )

    def _dispatch_whatsapp_message(self, message, outcome_context):
        self.ensure_one()
        params = self.env["ir.config_parameter"].sudo()
        mode = params.get_param("pos_encargos.whatsapp_mode", default="manual_wa_me") or "manual_wa_me"
        webhook_url = (params.get_param("pos_encargos.whatsapp_webhook_url", default="") or "").strip()
        api_token = (params.get_param("pos_encargos.whatsapp_api_token", default="") or "").strip()

        digits = self._format_whatsapp_phone()
        wa_url = f"https://wa.me/{digits}?text={quote(message)}" if digits else False
        Log = self.env["pos.encargo.whatsapp.log"].sudo()

        if mode == "meta_cloud_api":
            phone_id = (params.get_param("pos_encargos.whatsapp_meta_phone_id", default="") or "").strip()
            meta_token = (params.get_param("pos_encargos.whatsapp_meta_token", default="") or "").strip()
            api_version = (params.get_param("pos_encargos.whatsapp_meta_api_version", default="v21.0") or "v21.0").strip()
            if phone_id and meta_token and digits:
                if outcome_context == "seller_reply":
                    res = self._send_meta_cloud_payload(
                        phone_id,
                        meta_token,
                        api_version,
                        digits,
                        lambda target: {
                            "messaging_product": "whatsapp",
                            "recipient_type": "individual",
                            "to": target,
                            "type": "text",
                            "text": {"preview_url": False, "body": (message or "")[:4096]},
                        },
                    )
                else:
                    buttons = self._build_meta_interactive_buttons(outcome_context)
                    res = self._send_meta_cloud_payload(
                        phone_id,
                        meta_token,
                        api_version,
                        digits,
                        lambda target: {
                            "messaging_product": "whatsapp",
                            "recipient_type": "individual",
                            "to": target,
                            "type": "interactive",
                            "interactive": {
                                "type": "button",
                                "body": {"text": (message or "")[:1024]},
                                "footer": {"text": "Responde tocando un botón"},
                                "action": {"buttons": buttons},
                            },
                        },
                    )
                if res["ok"]:
                    log = Log.create({
                        "encargo_id": self.encargo_id.id,
                        "line_id": self.id,
                        "direction": "outbound",
                        "phone_e164": res["used_phone"] or digits,
                        "outcome_context": outcome_context,
                        "message": message,
                        "delivery_mode": "meta_cloud_api",
                        "status": "sent",
                        "external_message_id": res["wamid"] or False,
                        "response_code": res["status_code"],
                        "response_detail": res["detail"],
                    })
                    return {
                        "sent_via_api": True,
                        "fallback": False,
                        "delivery_mode": "meta_cloud_api",
                        "whatsapp_url": wa_url,
                        "log": log,
                        "error": False,
                    }
                log = Log.create({
                    "encargo_id": self.encargo_id.id,
                    "line_id": self.id,
                    "direction": "outbound",
                    "phone_e164": res["used_phone"] or digits,
                    "outcome_context": outcome_context,
                    "message": message,
                    "delivery_mode": "meta_cloud_api",
                    "status": "failed",
                    "response_code": res["status_code"],
                    "response_detail": res["detail"],
                })
                return {
                    "sent_via_api": False,
                    "fallback": True,
                    "delivery_mode": "meta_cloud_api",
                    "whatsapp_url": wa_url,
                    "log": log,
                    "error": res["detail"],
                }
            log = Log.create({
                "encargo_id": self.encargo_id.id,
                "line_id": self.id,
                "direction": "outbound",
                "phone_e164": digits or False,
                "outcome_context": outcome_context,
                "message": message,
                "delivery_mode": "meta_cloud_api",
                "status": "fallback_manual",
                "response_detail": _("Credenciales Meta Cloud API o teléfono incompletos; se preparó enlace manual wa.me."),
            })
            return {
                "sent_via_api": False,
                "fallback": True,
                "delivery_mode": "meta_cloud_api",
                "whatsapp_url": wa_url,
                "log": log,
                "error": False,
            }

        if mode == "webhook_auto" and webhook_url:
            headers = {"Content-Type": "application/json"}
            if api_token:
                headers["Authorization"] = f"Bearer {api_token}"
            payload = {
                "folio": self.encargo_id.name,
                "encargo_id": self.encargo_id.id,
                "line_id": self.id,
                "customer_name": self.customer_name,
                "customer_phone": self.customer_phone,
                "phone_e164": digits,
                "outcome_context": outcome_context,
                "product_name": self.product_name,
                "motorcycle_model": self.motorcycle_model,
                "quantity_ordered": self.quantity,
                "quantity_received": self.quantity_received,
                "quantity_remaining": self.quantity_remaining,
                "amount_due": self.amount_due,
                "message": message,
            }
            try:
                host = (urlparse(webhook_url).hostname or "").lower()
                post_kwargs = {"json": payload, "headers": headers, "timeout": 10}
                if host in ("127.0.0.1", "localhost", "::1"):
                    post_kwargs["proxies"] = {"http": None, "https": None}
                response = requests.post(webhook_url, **post_kwargs)
                if 200 <= response.status_code < 300:
                    try:
                        delivered = response.json()
                    except ValueError:
                        delivered = None
                    delivered_text = delivered.get("message") if isinstance(delivered, dict) else None
                    log = Log.create({
                        "encargo_id": self.encargo_id.id,
                        "line_id": self.id,
                        "direction": "outbound",
                        "phone_e164": digits or False,
                        "outcome_context": outcome_context,
                        "message": delivered_text if isinstance(delivered_text, str) and delivered_text else message,
                        "delivery_mode": "webhook_auto",
                        "status": "sent",
                        "response_code": response.status_code,
                        "response_detail": (response.text or "")[:1000],
                    })
                    return {
                        "sent_via_api": True,
                        "fallback": False,
                        "delivery_mode": "webhook_auto",
                        "whatsapp_url": wa_url,
                        "log": log,
                        "error": False,
                    }
                error_detail = f"HTTP {response.status_code}: {(response.text or '')[:300]}"
                log = Log.create({
                    "encargo_id": self.encargo_id.id,
                    "line_id": self.id,
                    "direction": "outbound",
                    "phone_e164": digits or False,
                    "outcome_context": outcome_context,
                    "message": message,
                    "delivery_mode": "webhook_auto",
                    "status": "failed",
                    "response_code": response.status_code,
                    "response_detail": error_detail,
                })
                return {
                    "sent_via_api": False,
                    "fallback": True,
                    "delivery_mode": "webhook_auto",
                    "whatsapp_url": wa_url,
                    "log": log,
                    "error": error_detail,
                }
            except Exception as exc:
                _logger.warning("Fallo envío WhatsApp webhook para línea %s: %s", self.id, exc)
                log = Log.create({
                    "encargo_id": self.encargo_id.id,
                    "line_id": self.id,
                    "direction": "outbound",
                    "phone_e164": digits or False,
                    "outcome_context": outcome_context,
                    "message": message,
                    "delivery_mode": "webhook_auto",
                    "status": "failed",
                    "response_code": 0,
                    "response_detail": str(exc)[:1000],
                })
                return {
                    "sent_via_api": False,
                    "fallback": True,
                    "delivery_mode": "webhook_auto",
                    "whatsapp_url": wa_url,
                    "log": log,
                    "error": str(exc),
                }

        log = Log.create({
            "encargo_id": self.encargo_id.id,
            "line_id": self.id,
            "direction": "outbound",
            "phone_e164": digits or False,
            "outcome_context": outcome_context,
            "message": message,
            "delivery_mode": "manual_wa_me" if mode != "webhook_auto" else "webhook_auto",
            "status": "fallback_manual",
            "response_detail": (
                _("Envío preparado por enlace manual wa.me.")
                if mode == "manual_wa_me"
                else _("URL de Webhook WhatsApp vacía; se usó enlace manual wa.me.")
            ),
        })
        return {
            "sent_via_api": False,
            "fallback": True,
            "delivery_mode": log.delivery_mode,
            "whatsapp_url": wa_url,
            "log": log,
            "error": False,
        }

    @api.model
    def _get_or_create_whatsapp_discuss_channel(self):
        """Obtiene o crea el canal de Discuss para avisos WhatsApp de encargos."""
        Channel = self.env["discuss.channel"].sudo()
        channel = Channel.search(
            [("name", "=", "WhatsApp Encargos"), ("channel_type", "=", "channel")],
            limit=1,
        )
        group_xmlids = [
            "point_of_sale.group_pos_user",
            "stock.group_stock_user",
            "purchase.group_purchase_user",
        ]
        groups = self.env["res.groups"]
        for xmlid in group_xmlids:
            grp = self.env.ref(xmlid, raise_if_not_found=False)
            if grp:
                groups |= grp
        if not channel:
            channel = Channel.create({
                "name": "WhatsApp Encargos",
                "description": _("Avisos de clientes por WhatsApp y solicitudes de hablar con un vendedor."),
                "channel_type": "channel",
                "group_ids": [(6, 0, groups.ids)],
            })
        elif groups - channel.group_ids:
            channel.write({"group_ids": [(4, g.id) for g in (groups - channel.group_ids)]})
        channel._subscribe_users_automatically()
        return channel

    @api.model
    def _notify_whatsapp_discuss_channel(self, title, body_text, line=False, encargo=False, phone=""):
        """Publica una notificación en el canal Discuss WhatsApp para encender el globo 💬."""
        try:
            channel = self._get_or_create_whatsapp_discuss_channel()
            bot_partner = self.env.ref("base.partner_root", raise_if_not_found=False)
            enc = encargo or (line.encargo_id if line else False)
            folio_label = enc.name if enc else _("Sin folio")
            customer_label = (enc.customer_name if enc else False) or _("Cliente")
            piece_label = line.product_name if line else ""
            phone_label = phone or (enc.customer_phone if enc else "") or ""

            enc_link = (
                Markup('<a href="/web#id=%s&amp;model=pos.encargo&amp;view_type=form">%s</a>')
                % (enc.id, escape(folio_label))
                if enc
                else escape(folio_label)
            )
            wa_center_action = self.env.ref(
                "pos_encargos.action_pos_encargo_whatsapp_center", raise_if_not_found=False
            )
            center_link = (
                Markup(' · <a href="/web#action=%s">Abrir Centro WhatsApp</a>') % wa_center_action.id
                if wa_center_action
                else Markup("")
            )
            if line and phone_label:
                normalized = self.env["pos.encargo.whatsapp.log"]._wa_canonical_phone(phone_label)
                if normalized:
                    conversation = self.env["discuss.channel"].sudo().search([
                        ("encargo_wa_company_id", "=", enc.company_id.id),
                        ("encargo_wa_phone", "=", normalized),
                    ], limit=1)
                    if conversation:
                        center_link = (
                            Markup(' · <a href="/web#action=mail.action_discuss&amp;active_id=discuss.channel_%s">Abrir conversación</a>')
                            % conversation.id
                        )
            piece_part = Markup(" · Pieza: <b>%s</b>") % escape(piece_label) if piece_label else Markup("")
            phone_part = Markup(" (%s)") % escape(phone_label) if phone_label else Markup("")
            html_body = Markup(
                "<p><b>%s</b></p>"
                "<p>Folio: %s · Cliente: <b>%s</b>%s%s</p>"
                "<p>%s%s</p>"
            ) % (
                escape(title),
                enc_link,
                escape(customer_label),
                phone_part,
                piece_part,
                escape(body_text),
                center_link,
            )
            post_kwargs = {
                "body": html_body,
                "message_type": "comment",
                "subtype_xmlid": "mail.mt_comment",
            }
            if bot_partner:
                post_kwargs["author_id"] = bot_partner.id
            channel.sudo().message_post(**post_kwargs)
        except Exception as exc:
            _logger.warning("No se pudo publicar aviso en canal Discuss WhatsApp: %s", exc)

    @api.model
    def _execute_whatsapp_decision(
        self,
        line,
        action_key,
        sender="",
        wamid="",
        button_title="",
        delivery_mode="meta_cloud_api",
    ):
        """Aplica una decisión de encargo recibida por WhatsApp y registra su log."""
        if not line or not line.exists():
            return {"ok": False, "error": "not_found", "reply_text": "", "line_id": False}

        Log = self.env["pos.encargo.whatsapp.log"].sudo()
        if wamid and Log.search_count([("external_message_id", "=", wamid), ("direction", "=", "inbound")]):
            return {"ok": False, "duplicate": True, "reply_text": "", "line_id": line.id}

        if sender and line.customer_phone and not self._phones_match_last10(sender, line.customer_phone):
            _logger.warning(
                "Webhook WhatsApp (%s) ignorado para línea %s: remitente %s no coincide con teléfono %s.",
                delivery_mode,
                line.id,
                sender,
                line.customer_phone,
            )
            return {"ok": False, "error": "phone_mismatch", "reply_text": "", "line_id": False}

        folio = line.encargo_id.name or ""
        if action_key == "talk_sales":
            button_id = f"encargo:{line.id}:talk_sales"
            Log.create({
                "encargo_id": line.encargo_id.id,
                "line_id": line.id,
                "direction": "inbound",
                "phone_e164": sender or False,
                "outcome_context": "talk_sales",
                "attention_state": "pending",
                "message": button_title or _("0 - Hablar con un vendedor"),
                "delivery_mode": delivery_mode,
                "status": "received",
                "external_message_id": wamid or False,
                "button_payload": button_id,
                "response_code": 200,
                "response_detail": _("Cliente solicitó hablar con un vendedor vía WhatsApp"),
            })
            line._post_status_note(_("📞 Cliente solicitó hablar con un vendedor vía WhatsApp."))
            self._notify_whatsapp_discuss_channel(
                _("📞 Solicitud de hablar con un vendedor"),
                _("El cliente eligió hablar con un vendedor (opción %s).") % (button_title or "0"),
                line=line,
                phone=sender,
            )
            return {
                "ok": True,
                "reply_text": _(
                    "📞 Recibimos tu solicitud sobre el encargo %s. En un momento un vendedor se pondrá en contacto contigo por aquí."
                ) % folio,
                "line_id": line.id,
            }

        button_id = f"encargo:{line.id}:{action_key}"
        Log.create({
            "encargo_id": line.encargo_id.id,
            "line_id": line.id,
            "direction": "inbound",
            "phone_e164": sender or False,
            "outcome_context": line._infer_outcome_context(),
            "attention_state": "none",
            "message": button_title or button_id,
            "delivery_mode": delivery_mode,
            "status": "received",
            "external_message_id": wamid or False,
            "button_payload": button_id,
            "response_code": 200,
            "response_detail": f"Acción WhatsApp ({delivery_mode}): {action_key}",
        })

        state_labels = dict(ENCARGO_STATES)
        actions = {
            "informed": (
                line.quantity_received > 0
                and line.state in ("received", "received_message", "called", "message", "undefined"),
                lambda: line.action_mark_received_informed(),
                _("✅ Listo, confirmamos tu encargo %s como Enterado. ¡Te esperamos en tienda!") % folio,
            ),
            "partial_reorder": (
                line.quantity_received > 0
                and line.quantity_remaining > 0
                and line.state in ("partial", "partial_message", "called", "message", "undefined"),
                lambda: line.action_partial_reorder_remaining(),
                _("✅ Listo, registramos el reencargo del faltante para tu encargo %s.") % folio,
            ),
            "partial_close": (
                line.quantity_received > 0
                and line.quantity_remaining > 0
                and line.state in ("partial", "partial_message", "partial_reorder", "called", "message", "undefined"),
                lambda: line.action_partial_close_as_final(informed=True),
                _("✅ Listo, cerramos tu encargo %s con la cantidad recibida.") % folio,
            ),
            "partial_refund": (
                line.quantity_received > 0 and line.state in FOLLOWUP_STATES,
                lambda: line.action_partial_mark_refund(note=_("Solicitado por cliente vía WhatsApp")),
                _("✅ Listo, pasamos tu encargo %s a Devolución / Vale en caja.") % folio,
            ),
            "missing_reorder": (
                line.quantity_remaining > 0
                and line.state in ("not_received", "not_received_message", "called", "message", "undefined"),
                lambda: line.action_missing_reorder(),
                _("✅ Listo, registramos el reencargo de la pieza para tu folio %s.") % folio,
            ),
            "missing_refund": (
                line.state in ("not_received", "not_received_message", "not_received_reorder", "called", "message", "undefined"),
                lambda: line.action_missing_mark_refund(),
                _("✅ Listo, pasamos tu encargo %s a Devolución / Vale en caja.") % folio,
            ),
        }

        spec = actions.get(action_key)
        if spec and spec[0]:
            spec[1]()
            reply_text = spec[2]
        else:
            current_label = state_labels.get(line.state, line.state)
            reply_text = _(
                "ℹ️ Tu encargo %s ya fue actualizado previamente (estado actual: %s)."
            ) % (folio, current_label)

        return {"ok": True, "reply_text": reply_text, "line_id": line.id}

    @api.model
    def _find_line_by_phone(self, sender):
        """Busca primero una línea abierta coincidente con el teléfono; si no, la más reciente."""
        if not sender:
            return False
        for domain in (
            [("state", "in", LINE_OPEN_STATES), ("customer_phone", "!=", False)],
            [("customer_phone", "!=", False)],
        ):
            candidates = self.search(domain, order="write_date desc, id desc")
            matched = next(
                (cand for cand in candidates if self._phones_match_last10(sender, cand.customer_phone)),
                False,
            )
            if matched:
                return matched
        return False

    @api.model
    def _log_inbound_whatsapp_text(
        self, sender, text_body, wamid="", delivery_mode="meta_cloud_api", line=False
    ):
        """Registra un mensaje de texto libre entrante y notifica al canal Discuss."""
        if not text_body or not sender:
            return {"ok": False, "reply_text": "", "line_id": False}

        Log = self.env["pos.encargo.whatsapp.log"].sudo()
        if wamid and Log.search_count([("external_message_id", "=", wamid), ("direction", "=", "inbound")]):
            return {"ok": False, "duplicate": True, "reply_text": "", "line_id": False}

        matched_line = line.exists() if line else line
        if not matched_line or not self._phones_match_last10(sender, matched_line.customer_phone):
            matched_line = self._find_line_by_phone(sender)
        if not matched_line:
            self._notify_whatsapp_discuss_channel(
                _("💬 Mensaje WhatsApp de número no vinculado"),
                text_body,
                phone=sender,
            )
            return {"ok": False, "reply_text": "", "line_id": False}

        Log.create({
            "encargo_id": matched_line.encargo_id.id,
            "line_id": matched_line.id,
            "direction": "inbound",
            "phone_e164": sender,
            "outcome_context": matched_line._infer_outcome_context(),
            "attention_state": "pending",
            "message": text_body,
            "delivery_mode": delivery_mode,
            "status": "received",
            "external_message_id": wamid or False,
            "response_code": 200,
            "response_detail": _("Mensaje de texto entrante del cliente"),
        })
        matched_line._post_status_note(
            _("Mensaje de WhatsApp recibido del cliente: %s") % text_body
        )
        self._notify_whatsapp_discuss_channel(
            _("💬 Mensaje WhatsApp del cliente"),
            text_body,
            line=matched_line,
            phone=sender,
        )
        return {"ok": True, "reply_text": "", "line_id": matched_line.id}

    @api.model
    def _handle_qr_bridge_reply(self, data):
        """Procesa respuestas entrantes enviadas por el puente local WhatsApp QR."""
        if not isinstance(data, dict):
            return {"ok": False, "error": "invalid_payload", "reply_text": "", "line_id": False}

        sender = str(data.get("sender") or "").strip()
        wamid = str(data.get("message_id") or "").strip()
        button_id = str(data.get("button_id") or "").strip()
        button_title = str(data.get("button_title") or data.get("text_body") or "").strip()
        line_id = data.get("line_id")
        action_key = str(data.get("action_key") or "").strip()

        if button_id and not (line_id and action_key):
            match = re.match(r"^encargo:(\d+):([a-z_]+)$", button_id)
            if match:
                line_id = int(match.group(1))
                action_key = match.group(2)

        line = False
        if line_id:
            try:
                line = self.browse(int(line_id)).exists()
            except (TypeError, ValueError):
                return {"ok": False, "error": "invalid_line_id", "reply_text": "", "line_id": False}

        if action_key == "talk_sales":
            if not line:
                line = self._find_line_by_phone(sender)
            if line:
                return self._execute_whatsapp_decision(
                    line,
                    "talk_sales",
                    sender=sender,
                    wamid=wamid,
                    button_title=button_title,
                    delivery_mode="webhook_auto",
                )
            self._notify_whatsapp_discuss_channel(
                _("📞 Solicitud de hablar con un vendedor"),
                button_title or _("El cliente solicitó atención de un vendedor."),
                phone=sender,
            )
            return {
                "ok": True,
                "reply_text": _("📞 Recibimos tu solicitud. En un momento un vendedor te atenderá por aquí."),
                "line_id": False,
            }

        if line and action_key:
            return self._execute_whatsapp_decision(
                line,
                action_key,
                sender=sender,
                wamid=wamid,
                button_title=button_title,
                delivery_mode="webhook_auto",
            )

        text_body = str(data.get("text_body") or "").strip()
        if text_body and sender:
            return self._log_inbound_whatsapp_text(
                sender,
                text_body,
                wamid=wamid,
                delivery_mode="webhook_auto",
                line=line,
            )

        return {"ok": False, "error": "missing_action_or_text", "reply_text": "", "line_id": False}

    @api.model
    def _handle_meta_webhook_payload(self, data):
        if not isinstance(data, dict):
            return 0
        Log = self.env["pos.encargo.whatsapp.log"].sudo()
        processed = 0

        for entry in data.get("entry") or []:
            if not isinstance(entry, dict):
                continue
            for change in entry.get("changes") or []:
                if not isinstance(change, dict):
                    continue
                value = change.get("value") or {}
                for st in value.get("statuses") or []:
                    if not isinstance(st, dict):
                        continue
                    st_status = st.get("status")
                    st_id = (st.get("id") or "").strip()
                    st_recipient = st.get("recipient_id")
                    st_errors = st.get("errors") or []
                    if st_status == "failed" or st_errors:
                        _logger.warning(
                            "Meta WhatsApp entrega FALLIDA wamid=%s to=%s errors=%s",
                            st_id,
                            st_recipient,
                            st_errors,
                        )
                        if st_id:
                            out_log = Log.search(
                                [("external_message_id", "=", st_id), ("direction", "=", "outbound")],
                                limit=1,
                            )
                            if out_log:
                                out_log.write({
                                    "status": "failed",
                                    "response_detail": f"Meta delivery failed: {st_errors}"[:1000],
                                })
                    else:
                        _logger.info("Meta WhatsApp status=%s wamid=%s to=%s", st_status, st_id, st_recipient)

                for msg in value.get("messages") or []:
                    if not isinstance(msg, dict):
                        continue
                    wamid = (msg.get("id") or "").strip()
                    sender = (msg.get("from") or "").strip()
                    msg_type = msg.get("type") or ""
                    if wamid and Log.search_count([("external_message_id", "=", wamid), ("direction", "=", "inbound")]):
                        continue

                    button_id = ""
                    button_title = ""
                    text_body = ""
                    if msg_type == "interactive":
                        interactive = msg.get("interactive") or {}
                        btn_reply = interactive.get("button_reply") or {}
                        button_id = (btn_reply.get("id") or "").strip()
                        button_title = (btn_reply.get("title") or "").strip()
                    elif msg_type == "button":
                        btn = msg.get("button") or {}
                        button_id = (btn.get("payload") or "").strip()
                        button_title = (btn.get("text") or "").strip()
                    elif msg_type == "text":
                        text_body = ((msg.get("text") or {}).get("body") or "").strip()

                    if button_id == "test:ping":
                        self._send_meta_cloud_text(
                            sender,
                            "✅ Conexión bidireccional confirmada con Odoo Refacciones Arsenio.",
                        )
                        processed += 1
                        continue

                    match = re.match(r"^encargo:(\d+):([a-z_]+)$", button_id) if button_id else None
                    if match:
                        line = self.browse(int(match.group(1))).exists()
                        action_key = match.group(2)
                        res = self._execute_whatsapp_decision(
                            line,
                            action_key,
                            sender=sender,
                            wamid=wamid,
                            button_title=button_title,
                            delivery_mode="meta_cloud_api",
                        )
                        if res.get("ok"):
                            if res.get("reply_text"):
                                self._send_meta_cloud_text(sender, res["reply_text"])
                            processed += 1
                        continue

                    if text_body and sender:
                        res = self._log_inbound_whatsapp_text(
                            sender,
                            text_body,
                            wamid=wamid,
                            delivery_mode="meta_cloud_api",
                        )
                        if res.get("ok"):
                            processed += 1

        return processed

    @api.depends("quantity", "quantity_received", "quantity_delivered")
    def _compute_quantities(self):
        for line in self:
            line.quantity_remaining = max(line.quantity - line.quantity_received, 0.0)
            line.quantity_ready = max(line.quantity_received - line.quantity_delivered, 0.0)

    @api.depends(
        "final_price",
        "state",
        "encargo_id.amount_paid",
        "encargo_id.payment_ids.amount",
        "encargo_id.payment_ids.kind",
        "encargo_id.payment_ids.state",
        "encargo_id.payment_ids.line_id",
    )
    def _compute_financials(self):
        def line_key(line):
            return line._origin.id or line.id

        groups = {}
        for line in self:
            if not line.encargo_id:
                line.amount_paid = line.refundable_amount = 0.0
                line.amount_due = 0.0 if line.state == "cancelled" else max(line.final_price, 0.0)
                continue
            groups.setdefault(line.encargo_id, []).append(line)

        for encargo, requested in groups.items():
            posted = encargo.payment_ids.filtered(lambda p: p.state == "posted")
            general = sum(posted.filtered(lambda p: not p.line_id and p.kind == "payment").mapped("amount"))
            general -= sum(posted.filtered(lambda p: not p.line_id and p.kind == "refund").mapped("amount"))
            # Substitute the onchange copy for its origin before distributing the advance.
            lines = {line_key(line): line for line in encargo.line_ids}
            lines.update((line_key(line), line) for line in requested)
            ordered_lines = sorted(
                lines.values(), key=lambda item: (item.sequence, item._origin.id or float("inf"))
            )
            direct_by_line = {}
            for line in ordered_lines:
                raw_direct = sum(
                    posted.filtered(lambda p: p.line_id and line_key(p.line_id) == line_key(line) and p.kind == "payment").mapped("amount")
                )
                raw_direct -= sum(
                    posted.filtered(lambda p: p.line_id and line_key(p.line_id) == line_key(line) and p.kind == "refund").mapped("amount")
                )
                if line.state == "cancelled" or raw_direct < 0:
                    general += raw_direct
                    direct_by_line[line.id] = 0.0
                else:
                    direct_by_line[line.id] = raw_direct

            # Keep simulated allocations out of the cache of persisted siblings.
            paid = {}
            for line in ordered_lines:
                if line.state == "cancelled":
                    paid[line_key(line)] = 0.0
                    continue
                direct = direct_by_line[line.id]
                allocation = min(max(general, 0.0), max(line.final_price - direct, 0.0))
                paid[line_key(line)] = max(direct + allocation, 0.0)
                general -= allocation

            unallocated = max(general, 0.0)
            folio_paid = encargo.amount_paid
            for line in requested:
                line.amount_paid = paid[line_key(line)]
                line.amount_due = 0.0 if line.state == "cancelled" else max(line.final_price - line.amount_paid, 0.0)
                if line.state in ("delivered", "cancelled"):
                    line.refundable_amount = 0.0
                else:
                    line.refundable_amount = min(folio_paid, line.amount_paid + unallocated)

    def _post_status_note(self, message):
        author_id = self.env.user.partner_id.id
        for line in self:
            line.encargo_id.sudo().message_post(
                body=f"{line.product_name}: {message}",
                author_id=author_id,
            )

    def action_mark_received_informed(self):
        for line in self:
            if line.quantity_received <= 0 or line.state not in FOLLOWUP_STATES:
                raise UserError(
                    _("La pieza %s debe estar recibida para pasar a Recibido - Enterado.") % line.product_name
                )
            line.write({"state": "received_informed"})
            line._post_status_note(_("Cliente contactado y enterado de la llegada (Recibido - Enterado)."))

    def action_send_whatsapp_followup(self, outcome_context=False, custom_message=False):
        self.ensure_one()
        context_key = outcome_context or self._infer_outcome_context()
        message = (custom_message or "").strip() or self._build_whatsapp_message(outcome_context=context_key)
        result = self._dispatch_whatsapp_message(message, context_key)
        if context_key == "complete":
            new_state = "received_message"
        elif context_key == "partial":
            new_state = "partial_message"
        else:
            new_state = "not_received_message"
        self.write({"state": new_state})
        if result["sent_via_api"]:
            via = _("Meta Cloud API") if result.get("delivery_mode") == "meta_cloud_api" else _("Webhook/API")
        else:
            via = _("WhatsApp (wa.me)")
        self._post_status_note(_("Aviso preparado por %s: %s") % (via, message))
        return result

    def action_mark_called(self):
        for line in self:
            if line.state not in FOLLOWUP_STATES:
                raise UserError(_("La pieza %s no puede pasar a estado Llamado desde su estado actual.") % line.product_name)
            line.write({"state": "called"})
            line._post_status_note(_("Cliente marcado como Llamado."))

    def action_mark_message(self):
        for line in self:
            if line.state not in FOLLOWUP_STATES:
                raise UserError(_("La pieza %s no puede pasar a estado Mensaje desde su estado actual.") % line.product_name)
            line.write({"state": "message"})
            line._post_status_note(_("Aviso marcado como Mensaje (WhatsApp)."))

    def action_mark_undefined(self):
        for line in self:
            if line.state not in FOLLOWUP_STATES:
                raise UserError(_("La pieza %s no puede pasar a estado Indefinido desde su estado actual.") % line.product_name)
            line.write({"state": "undefined"})
            line._post_status_note(_("Sin respuesta del cliente; marcado como Indefinido."))

    def action_partial_reorder_remaining(self):
        for line in self:
            if line.quantity_received <= 0 or line.quantity_remaining <= 0:
                raise UserError(_("La pieza %s no tiene cantidad recibida y faltante para reencargar.") % line.product_name)
            if line.state not in ("partial", "partial_message", "partial_reorder", "called", "message", "undefined"):
                raise UserError(_("Estado inválido para reencargar faltante de %s.") % line.product_name)
            line.write({
                "state": "partial_reorder",
                "needs_reorder": True,
                "receipt_outcome_context": "partial",
            })
            line._post_status_note(_("Cliente eligió reencargar el faltante (%g unidad(es)).") % line.quantity_remaining)

    def action_partial_close_as_final(self, informed=False):
        for line in self:
            if line.quantity_received <= 0 or line.quantity_remaining <= 0:
                raise UserError(_("La pieza %s no tiene cantidad parcial para cerrar.") % line.product_name)
            if line.state not in ("partial", "partial_message", "partial_reorder", "called", "message", "undefined"):
                raise UserError(_("Estado inválido para cerrar cantidad recibida de %s.") % line.product_name)
            target_state = "received_informed" if informed else "received"
            vals = {
                "quantity": line.quantity_received,
                "needs_reorder": False,
                "receipt_outcome_context": "complete",
                "state": target_state,
            }
            if not line.ready_since:
                vals["ready_since"] = fields.Datetime.now()
            line.write(vals)
            line._post_status_note(_("Cliente no reencarga faltante; cantidad final ajustada a %g.") % line.quantity_received)

    def action_partial_mark_refund(self, note=False):
        for line in self:
            if line.quantity_received <= 0 or line.state not in FOLLOWUP_STATES:
                raise UserError(
                    _("La pieza %s no admite devolución por recepción parcial en su estado actual.") % line.product_name
                )
            detail = (note or "").strip()
            line.write({
                "state": "refund",
                "needs_reorder": False,
                "cancel_reason": "client_rejected",
                "in_store_stock_flag": True,
                "cancel_note": detail or line.cancel_note,
            })
            line._post_status_note(
                _("Cliente no aceptó entrega parcial; pieza enviada a Reembolso / devolución en caja (lo recibido quedó en tienda).%s")
                % (f" {detail}" if detail else "")
            )

    def action_missing_reorder(self):
        for line in self:
            if line.state not in ("not_received", "not_received_message", "not_received_reorder", "called", "message", "undefined") or line.quantity_remaining <= 0:
                raise UserError(_("La pieza %s no admite reencargo de faltante en su estado actual.") % line.product_name)
            line.write({
                "state": "not_received_reorder",
                "needs_reorder": True,
                "receipt_outcome_context": False,
            })
            line._post_status_note(_("Cliente eligió reencargar la pieza no llegada."))

    def action_missing_mark_refund(self):
        for line in self:
            if line.state not in ("not_received", "not_received_message", "not_received_reorder", "called", "message", "undefined"):
                raise UserError(_("La pieza %s no puede pasar a Devolución desde su estado actual.") % line.product_name)
            line.write({
                "state": "refund",
                "needs_reorder": False,
                "cancel_reason": "missing_refund",
            })
            line._post_status_note(_("Cliente no reencarga; pieza enviada a Devolución / saldo a favor."))

    def action_mark_client_rejected_refund(self):
        for line in self:
            if line.quantity_ready <= 0 or line.state not in DELIVERABLE_STATES:
                raise UserError(_("La pieza %s no tiene unidades recibidas pendientes para marcar como rechazada.") % line.product_name)
            line.write({
                "state": "refund",
                "needs_reorder": False,
                "cancel_reason": "client_rejected",
                "in_store_stock_flag": True,
            })
            line._post_status_note(_("Pieza recibida rechazada por el cliente; enviada a Reembolso / Vale en POS (pieza quedó en tienda)."))

    def action_release_expired(self):
        for line in self:
            if line.quantity_ready <= 0 or line.state not in DELIVERABLE_STATES:
                raise UserError(_("La pieza %s no tiene mercancía pendiente de recoger.") % line.product_name)
            days = line.days_since_ready
            detail = _("Retiro vencido (%s días en tienda)") % days
            line.write({
                "state": "cancelled",
                "needs_reorder": False,
                "cancel_reason": "pickup_expired",
                "in_store_stock_flag": True,
                "cancel_note": detail,
            })
            line._post_status_note(_("Encargo vencido liberado a tienda tras %s día(s) sin recoger.") % days)

    def action_open_wrong_item_wizard(self):
        self.ensure_one()
        if self.quantity_delivered > 0 or self.state in ("delivered", "cancelled"):
            raise UserError(_("No es posible reportar como equivocada/dañada una pieza ya entregada o cancelada."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Reportar pieza equivocada / dañada"),
            "res_model": "pos.encargo.wrong.item.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_line_id": self.id},
        }

    def action_mark_wrong_item(self, note=False):
        for line in self:
            if line.quantity_delivered > 0 or line.state in ("delivered", "cancelled"):
                raise UserError(_("No se puede devolver al proveedor una pieza ya entregada o cancelada."))
            reason_text = (note or "").strip() or _("Pieza equivocada o dañada")
            line.write({
                "quantity_received": 0.0,
                "final_price": 0.0,
                "ready_since": False,
                "received_date": False,
                "shelf_location": False,
                "state": "not_received",
                "needs_reorder": True,
                "receipt_outcome_context": "wrong_item",
                "supplier_return_pending": True,
                "supplier_issue_note": reason_text,
                "review_note": reason_text,
            })
            line._post_status_note(
                _("Pieza marcada como Equivocada / Dañada (regresada a Por reencargar, devolución a proveedor pendiente): %s")
                % reason_text
            )

    def action_resolve_supplier_return(self):
        for line in self:
            line.write({"supplier_return_pending": False})
            line._post_status_note(_("Devolución / nota de crédito con proveedor cerrada."))

    def action_open_zpl_wizard(self):
        lines = self.filtered(lambda line: line.state != "cancelled")
        if not lines:
            raise UserError(_("Seleccione al menos una pieza activa para imprimir etiquetas ZPL."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Imprimir etiquetas ZPL"),
            "res_model": "pos.encargo.zpl.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_line_ids": lines.ids},
        }

    def _resolve_receipt_picking(self):
        self.ensure_one()
        Picking = self.env["stock.picking"]
        picking_id = (
            self.env.context.get("encargo_receipt_picking_id")
            or self.env.context.get("default_picking_id")
        )
        if picking_id:
            picking = Picking.browse(picking_id).exists()
            if picking:
                return picking
        if self.receipt_line_ids:
            return self.receipt_line_ids[:1].picking_id
        po = self.purchase_order_id
        if po:
            if po.state in ("purchase", "done") and not po._has_stockable_lines():
                po._ensure_encargo_receipt_picking()
            admin = po.encargo_receipt_picking_ids.filtered(lambda p: p.encargo_receipt_status != "cancelled")[:1]
            if admin:
                return admin
            incoming = po.picking_ids.filtered(
                lambda p: p.picking_type_id.code == "incoming" and p.state != "cancel"
            )[:1]
            if incoming:
                return incoming
        hist_incoming = self.purchase_order_history_ids.mapped("picking_ids").filtered(
            lambda p: p.picking_type_id.code == "incoming" and p.state != "cancel"
        )[:1]
        return hist_incoming or Picking

    def action_open_receive_piece_wizard(self):
        self.ensure_one()
        picking = self._resolve_receipt_picking()
        if not picking:
            raise UserError(_("No se encontró una recepción de inventario asociada a esta pieza."))
        if self.state in ("delivered", "cancelled"):
            raise UserError(_("La pieza %s ya está cerrada.") % self.product_name)
        return {
            "type": "ir.actions.act_window",
            "name": _("Capturar llegada de pieza"),
            "res_model": "pos.encargo.receive.piece.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_line_id": self.id,
                "default_picking_id": picking.id,
            },
        }

    def action_open_contact_followup_wizard(self, outcome_case=False):
        self.ensure_one()
        picking = self._resolve_receipt_picking()
        case_val = outcome_case or self._infer_outcome_context()
        return {
            "type": "ir.actions.act_window",
            "name": _("Contacto y seguimiento con cliente"),
            "res_model": "pos.encargo.contact.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_line_id": self.id,
                "default_picking_id": picking.id if picking else False,
                "default_outcome_case": case_val,
                "default_qty_expected": self.quantity,
                "default_qty_arrived": self.quantity_received,
                "default_qty_missing": self.quantity_remaining,
            },
        }

    def action_open_receive_or_followup_wizard(self):
        self.ensure_one()
        picking = self._resolve_receipt_picking()
        can_capture_pending = bool(
            picking and self in picking._get_pending_receipt_encargo_lines()
        ) or (
            self.quantity_remaining > 0
            and not self.needs_reorder
            and self.state in ("pending", "purchased", "partial", "partial_message", "partial_reorder")
        )
        if can_capture_pending and picking:
            return self.action_open_receive_piece_wizard()
        if self.state in FOLLOWUP_STATES:
            return self.action_open_contact_followup_wizard()
        return {
            "type": "ir.actions.act_window",
            "name": self.product_name or _("Pieza de encargo"),
            "res_model": "pos.encargo.line",
            "view_mode": "form",
            "res_id": self.id,
            "target": "current",
        }

    def action_open_whatsapp(self):
        self.ensure_one()
        if not self.whatsapp_url:
            raise UserError(_("El teléfono del cliente no es válido para abrir WhatsApp."))
        mode = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("pos_encargos.whatsapp_mode", default="manual_wa_me")
            or "manual_wa_me"
        ).strip()
        if mode in ("webhook_auto", "meta_cloud_api"):
            result = self.action_send_whatsapp_followup()
            if result.get("sent_via_api"):
                return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "title": _("WhatsApp enviado"),
                        "message": _("Mensaje enviado automáticamente para %s.") % (self.customer_name or self.customer_phone),
                        "type": "success",
                        "sticky": False,
                    },
                }
            if result.get("error"):
                return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "title": _("Error al enviar WhatsApp"),
                        "message": result["error"],
                        "type": "danger",
                        "sticky": True,
                    },
                }
        return {
            "type": "ir.actions.act_url",
            "url": self.whatsapp_url,
            "target": "new",
        }

    def action_cancel(self, cancel_reason=False, in_store_stock=False, note=False, allow_received_cancel=False):
        for line in self:
            if line.state == "delivered":
                raise UserError(_("La pieza %s ya fue entregada.") % line.product_name)
            if (
                line.quantity_received
                and not allow_received_cancel
                and not self.env.user.has_group("point_of_sale.group_pos_manager")
            ):
                raise UserError(_("Sólo un gerente puede cancelar una pieza ya recibida."))
            vals = {"state": "cancelled", "needs_reorder": False}
            if cancel_reason:
                vals["cancel_reason"] = cancel_reason
            if in_store_stock:
                vals["in_store_stock_flag"] = True
            if note:
                vals["cancel_note"] = note
            line.write(vals)
            if cancel_reason or note:
                line._post_status_note(
                    _("Pieza cancelada (%s)%s")
                    % (
                        dict(CANCEL_REASON_SELECTION).get(cancel_reason, _("Cancelación")),
                        f": {note}" if note else "",
                    )
                )

    def action_deliver(self, operation_uid=False, picked_up_by=False, note=False):
        for line in self:
            existing = operation_uid and line.delivery_ids.filtered(
                lambda delivery: delivery.operation_uid == operation_uid
            )
            if existing:
                continue
            if line.state not in DELIVERABLE_STATES or line.quantity_ready <= 0:
                raise UserError(_("No hay unidades listas para entregar de %s.") % line.product_name)
            if line.currency_id.compare_amounts(line.amount_due, 0) == 1:
                raise UserError(_("La pieza debe estar liquidada antes de entregarse."))
            quantity = line.quantity_ready
            self.env["pos.encargo.delivery"].create({
                "encargo_id": line.encargo_id.id,
                "line_id": line.id,
                "quantity": quantity,
                "picked_up_by": (picked_up_by or "").strip() or False,
                "note": (note or "").strip() or False,
                "operation_uid": operation_uid,
            })
            line.quantity_delivered += quantity
            line.state = "delivered" if line.quantity_remaining <= 0 else "partial"
            if picked_up_by or note:
                parts = []
                if picked_up_by:
                    parts.append(_("Recogido por: %s") % picked_up_by.strip())
                if note:
                    parts.append(note.strip())
                line._post_status_note(_("Entrega registrada (%s).") % " · ".join(parts))

    def _get_pos_edit_mode(self):
        self.ensure_one()
        if self.state in ("delivered", "cancelled"):
            return False
        if self.state == "pending" and not self.purchase_order_id and self.quantity_received <= 0:
            return "full"
        if (
            self.quantity_received <= 0
            and self.quantity_remaining > 0
            and self.state in ("not_received", "not_received_message", "not_received_reorder", "called", "message", "undefined")
        ):
            return "full"
        if (
            self.quantity_received > 0
            and self.quantity_remaining > 0
            and self.state in ("partial", "partial_message", "partial_reorder", "called", "message", "undefined")
            and (self.needs_reorder or self.receipt_outcome_context == "partial" or not self.purchase_order_id)
        ):
            return "missing_only"
        return False

    def _export_for_pos(self):
        self.ensure_one()
        return {
            "id": self.id,
            "supplier_id": self.supplier_id.id,
            "supplier_name": self.supplier_id.display_name,
            "supplier_location_id": self.supplier_location_id.id,
            "supplier_location_name": self.supplier_location_id.name,
            "expected_date": self.expected_date.isoformat() if self.expected_date else False,
            "received_date": self.received_date.isoformat() if self.received_date else False,
            "product_name": self.product_name,
            "motorcycle_model": self.motorcycle_model,
            "motorcycle_year": self.motorcycle_year,
            "barcode": self.barcode,
            "shelf_location": self.shelf_location or False,
            "quantity": self.quantity,
            "quantity_received": self.quantity_received,
            "quantity_remaining": self.quantity_remaining,
            "quantity_delivered": self.quantity_delivered,
            "quantity_ready": self.quantity_ready,
            "final_price": self.final_price,
            "amount_paid": self.amount_paid,
            "amount_due": self.amount_due,
            "refundable_amount": self.refundable_amount,
            "state": self.state,
            "needs_reorder": self.needs_reorder,
            "receipt_outcome_context": self.receipt_outcome_context,
            "pickup_overdue": self.pickup_overdue,
            "days_since_ready": self.days_since_ready,
            "supplier_return_pending": self.supplier_return_pending,
            "supplier_issue_note": self.supplier_issue_note or False,
            "cancel_reason": self.cancel_reason or False,
            "in_store_stock_flag": self.in_store_stock_flag,
            "edit_mode": self._get_pos_edit_mode(),
            "can_deliver": bool(
                self.state in DELIVERABLE_STATES
                and self.quantity_ready > 0
                and self.currency_id.compare_amounts(self.amount_due, 0) <= 0
            ),
            "purchase_order": self.purchase_order_id.name or False,
        }


class PosEncargoReceipt(models.Model):
    _name = "pos.encargo.receipt"
    _description = "Recepción de línea de encargo"
    _order = "create_date desc, id desc"

    encargo_id = fields.Many2one("pos.encargo", required=True, ondelete="cascade", index=True)
    line_id = fields.Many2one("pos.encargo.line", required=True, ondelete="cascade", index=True)
    picking_id = fields.Many2one("stock.picking", required=True, ondelete="cascade", index=True)
    outcome = fields.Selection(
        [
            ("accepted", "Recibo completo"),
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada (devolver a proveedor)"),
        ],
        required=True,
        default="accepted",
    )
    quantity = fields.Float(required=True, default=0.0, digits="Product Unit of Measure")
    accepted_quantity = fields.Float(string="Cantidad aceptada", default=0.0, digits="Product Unit of Measure")
    excess_quantity = fields.Float(string="Excedente", default=0.0, digits="Product Unit of Measure")
    final_price = fields.Monetary(string="Precio del lote aceptado")
    currency_id = fields.Many2one(related="encargo_id.currency_id", store=True)
    shelf_location = fields.Char(string="Ubicación / Gaveta")
    note = fields.Char(string="Motivo / observación")
    substitute_name = fields.Char(string="Pieza sustituta")
    applied = fields.Boolean(default=False, copy=False, index=True)
    operation_uid = fields.Char(copy=False, index=True)

    _sql_constraints = [
        ("nonnegative_quantity", "CHECK(quantity >= 0)", "La cantidad no puede ser negativa."),
        ("operation_uid_unique", "UNIQUE(operation_uid)", "Esta recepción ya fue registrada."),
    ]

    def action_apply(self):
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        today = fields.Date.context_today(self)
        for receipt in self:
            if receipt.applied:
                continue
            line = receipt.line_id
            if line.state == "cancelled":
                raise ValidationError(_("La línea cancelada no admite recepción."))
            remaining = line.quantity_remaining
            if receipt.outcome == "wrong_item":
                issue_note = (receipt.note or "").strip() or _("Pieza equivocada o dañada")
                line.write({
                    "state": "not_received",
                    "needs_reorder": True,
                    "receipt_outcome_context": "wrong_item",
                    "supplier_return_pending": True,
                    "supplier_issue_note": issue_note,
                    "review_note": issue_note,
                })
                line._post_status_note(
                    _("En recepción se marcó Equivocada / Dañada (por reencargar, devolución a proveedor pendiente): %s")
                    % issue_note
                )
            elif receipt.outcome == "missing":
                line.write({
                    "state": "not_received",
                    "needs_reorder": False,
                    "receipt_outcome_context": "missing",
                    "review_note": receipt.note,
                })
            else:
                if receipt.quantity <= 0:
                    raise ValidationError(
                        _("Capture una cantidad mayor a cero para %s. Si no llegó, coloque 0 en Llegaron.")
                        % line.product_name
                    )
                accepted = min(receipt.quantity, remaining)
                excess = max(receipt.quantity - accepted, 0.0)
                if accepted > 0 and receipt.final_price <= 0:
                    raise ValidationError(_("Capture el precio del lote aceptado."))
                receipt.write({"accepted_quantity": accepted, "excess_quantity": excess})
                if accepted:
                    line.quantity_received += accepted
                    line.final_price += receipt.final_price
                    complete = float_compare(line.quantity_received, line.quantity, precision_digits=precision) >= 0
                    vals = {
                        "state": "received" if complete else "partial",
                        "needs_reorder": False,
                        "receipt_outcome_context": "complete" if complete else "partial",
                        "received_date": today,
                    }
                    if receipt.shelf_location:
                        vals["shelf_location"] = receipt.shelf_location.strip()
                    if not line.ready_since:
                        vals["ready_since"] = fields.Datetime.now()
                    line.write(vals)
            receipt.applied = True
        return True


class PosEncargoDelivery(models.Model):
    _name = "pos.encargo.delivery"
    _description = "Entrega parcial de línea de encargo"
    _order = "create_date desc, id desc"

    encargo_id = fields.Many2one("pos.encargo", required=True, ondelete="cascade", index=True)
    line_id = fields.Many2one("pos.encargo.line", required=True, ondelete="cascade", index=True)
    quantity = fields.Float(required=True, digits="Product Unit of Measure")
    picked_up_by = fields.Char(string="Recogido por")
    note = fields.Char(string="Nota de entrega")
    user_id = fields.Many2one("res.users", required=True, default=lambda self: self.env.user)
    operation_uid = fields.Char(copy=False, index=True)

    _sql_constraints = [
        ("positive_quantity", "CHECK(quantity > 0)", "La cantidad debe ser mayor a cero."),
        ("operation_uid_unique", "UNIQUE(operation_uid)", "Esta entrega ya fue registrada."),
    ]


class PosEncargoWhatsappLog(models.Model):
    _name = "pos.encargo.whatsapp.log"
    _description = "Bitácora de mensajes WhatsApp de encargos"
    _order = "create_date desc, id desc"

    encargo_id = fields.Many2one("pos.encargo", required=True, ondelete="cascade", index=True)
    line_id = fields.Many2one("pos.encargo.line", string="Pieza", ondelete="cascade", index=True)
    customer_name = fields.Char(related="encargo_id.customer_name", string="Cliente")
    customer_phone = fields.Char(related="encargo_id.customer_phone", string="Teléfono")
    phone_e164 = fields.Char(string="Teléfono E.164")
    outcome_context = fields.Selection(
        [
            ("complete", "Recibo completo"),
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada"),
            ("talk_sales", "Solicitud de vendedor"),
            ("seller_reply", "Respuesta de vendedor"),
        ],
        string="Caso",
    )
    attention_state = fields.Selection(
        [
            ("none", "No requiere"),
            ("pending", "Por atender"),
            ("done", "Atendido"),
        ],
        string="Atención",
        required=True,
        default="none",
        index=True,
    )
    handled_by_id = fields.Many2one("res.users", string="Atendido por", copy=False)
    handled_at = fields.Datetime(string="Atendido el", copy=False)
    message = fields.Text(string="Mensaje", required=True)
    delivery_mode = fields.Selection(
        [
            ("manual_wa_me", "Manual (wa.me)"),
            ("meta_cloud_api", "Meta Cloud API"),
            ("webhook_auto", "Webhook / API"),
        ],
        string="Modo de envío",
        required=True,
        default="manual_wa_me",
    )
    direction = fields.Selection(
        [
            ("outbound", "Saliente"),
            ("inbound", "Entrante"),
        ],
        string="Dirección",
        required=True,
        default="outbound",
    )
    status = fields.Selection(
        [
            ("sent", "Enviado por API"),
            ("received", "Recibido del cliente"),
            ("fallback_manual", "Enlace manual wa.me"),
            ("failed", "Error en API"),
        ],
        string="Estado",
        required=True,
        default="fallback_manual",
    )
    external_message_id = fields.Char(string="ID mensaje Meta", index=True)
    button_payload = fields.Char(string="Botón / Payload")
    response_code = fields.Integer(string="Código HTTP")
    response_detail = fields.Text(string="Detalle / respuesta")
    user_id = fields.Many2one("res.users", string="Usuario", required=True, default=lambda self: self.env.user)

    def action_mark_attended(self):
        now = fields.Datetime.now()
        self.write({
            "attention_state": "done",
            "handled_by_id": self.env.user.id,
            "handled_at": now,
        })
        return True

    def action_open_encargo(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.encargo_id.name or _("Folio de encargo"),
            "res_model": "pos.encargo",
            "view_mode": "form",
            "res_id": self.encargo_id.id,
            "target": "current",
        }

    def action_open_reply_wizard(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Responder WhatsApp a %s") % (self.customer_name or self.customer_phone or ""),
            "res_model": "pos.encargo.whatsapp.reply.wizard",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {
                "default_encargo_id": self.encargo_id.id,
                "default_line_id": self.line_id.id if self.line_id else False,
                "default_log_id": self.id,
                "default_incoming_message": self.message,
            },
        }


class PosEncargoPayment(models.Model):
    _name = "pos.encargo.payment"
    _description = "Movimiento de pago de encargo"
    _order = "create_date desc, id desc"

    encargo_id = fields.Many2one("pos.encargo", required=True, ondelete="cascade")
    line_id = fields.Many2one("pos.encargo.line", string="Pieza", ondelete="set null")
    kind = fields.Selection([("payment", "Abono"), ("refund", "Devolución")], required=True)
    amount = fields.Monetary(required=True)
    currency_id = fields.Many2one(related="encargo_id.currency_id", store=True)
    pos_order_id = fields.Many2one("pos.order", string="Orden POS", copy=False)
    payment_method_name = fields.Char(string="Método de pago")
    reason = fields.Char(string="Motivo / referencia")
    pos_operation_uid = fields.Char(string="UID operación POS", copy=False, index=True)
    state = fields.Selection([("posted", "Registrado"), ("cancelled", "Cancelado")], default="posted", required=True)

    _sql_constraints = [
        ("positive_amount", "CHECK(amount > 0)", "El importe debe ser mayor a cero."),
        ("operation_uid_unique", "UNIQUE(pos_operation_uid)", "La operación POS ya fue registrada."),
    ]
