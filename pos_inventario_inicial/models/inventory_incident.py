"""Shared incident work queue. Count results remain owned by the count engine."""
import json
import uuid
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.osv import expression

from .pos_initial_inventory import INCIDENT_TYPES

ADMIN = "pos_inventario_inicial.group_inventory_dashboard_admin"
WAREHOUSE = "pos_inventario_inicial.group_inventory_dashboard_warehouse"
CHANNEL = "pos.inventory.incidents"
COUNT_EVENTS = ("first_count", "recount", "final_confirmation",
                "count_correction_add", "count_correction_replace")


class InventoryIncidentCompany(models.Model):
    _inherit = "res.company"

    inventory_dashboard_started_at = fields.Datetime(
        default=fields.Datetime.now, readonly=True, groups=ADMIN,
        string="Inicio del seguimiento de incidencias",
    )


class InventoryIncidentType(models.Model):
    _name = "pos.inventory.incident.type"
    _description = "Tipo de incidencia de inventario"
    _order = "sequence, id"

    name = fields.Char(string="Tipo de incidencia", required=True, translate=True)
    code = fields.Char(required=True, readonly=True, copy=False)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    visible_warehouse = fields.Boolean(string="Visible para almacén", default=False)
    capture_allowed = fields.Boolean(string="Disponible al capturar", default=True,
        help="Aparece en el selector de incidencias del conteo. Los productos sin alta se registran desde el botón Sin alta.")

    _sql_constraints = [("incident_type_code_unique", "unique(code)", "La clave del tipo debe ser única.")]

    @api.constrains("code", "capture_allowed")
    def _check_capture_allowed(self):
        for record in self:
            if record.code in ("none", "validated_new") or (record.code == "unregistered" and record.capture_allowed):
                raise ValidationError(_("Los estados de validación y los productos sin alta usan su propio flujo."))

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals, code=vals.get("code") or "custom_" + uuid.uuid4().hex) for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if "code" in vals and any(record.code != vals["code"] for record in self):
            raise ValidationError(_("La clave de un tipo es permanente. Puedes cambiar su nombre o archivarlo."))
        result = super().write(vals)
        self.env["bus.bus"]._sendone(CHANNEL, "inventory_incidents_changed", {})
        return result

    @api.model
    def capture_options(self):
        if not self.env.user.has_group("stock.group_stock_user"):
            raise AccessError(_("Se requiere acceso a captura de inventario."))
        return [{"code": item.code, "name": item.name} for item in self.sudo().search(
            [("capture_allowed", "=", True)])]


class InventoryIncident(models.Model):
    _name = "pos.inventory.incident"
    _description = "Incidencia de inventario por atender"
    _order = "reported_at desc, id desc"

    name = fields.Char(string="Producto / descripción", required=True, readonly=True)
    type_id = fields.Many2one("pos.inventory.incident.type", required=True, readonly=True, ondelete="restrict", index=True)
    company_id = fields.Many2one("res.company", required=True, readonly=True, index=True)
    product_id = fields.Many2one("product.product", readonly=True, ondelete="restrict")
    sku = fields.Char(readonly=True)
    barcode = fields.Char(readonly=True)
    location_name = fields.Char(string="Anaquel", readonly=True)
    reported_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    reported_at = fields.Datetime(default=fields.Datetime.now, readonly=True, index=True)
    origin_note = fields.Text(string="Comentario de origen", readonly=True)
    observed_price = fields.Float(string="Precio observado", readonly=True)
    state = fields.Selection([("pending", "Pendiente"), ("done", "Atendida")], default="pending", readonly=True, index=True)
    attended_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    attended_at = fields.Datetime(readonly=True)
    attention_note = fields.Text(string="Nota de atención", readonly=True)
    source_key = fields.Char(required=True, readonly=True, index=True, groups=ADMIN)
    session_id = fields.Many2one("pos.initial.inventory.session", readonly=True, ondelete="restrict", groups=ADMIN)
    line_id = fields.Many2one("pos.initial.inventory.line", readonly=True, ondelete="restrict", groups=ADMIN)
    missing_id = fields.Many2one("pos.initial.inventory.missing", readonly=True, ondelete="restrict", groups=ADMIN)
    unregistered_id = fields.Many2one("pos.initial.inventory.unregistered", readonly=True, ondelete="restrict", groups=ADMIN)
    event_ids = fields.One2many("pos.inventory.incident.event", "incident_id", readonly=True)

    _sql_constraints = [("incident_source_unique", "unique(source_key)", "Este hallazgo ya está registrado.")]

    @api.model
    def _assert_dashboard(self, mode="warehouse"):
        if mode not in ("warehouse", "admin"):
            raise ValidationError(_("Panel inválido."))
        if not self.env.user.has_group(ADMIN if mode == "admin" else WAREHOUSE):
            raise AccessError(_("Tu usuario no tiene acceso a este dashboard."))

    @api.model
    def _dashboard_domain(self, mode):
        self._assert_dashboard(mode)
        domain = [("company_id", "in", self.env.companies.ids)]
        if mode == "warehouse":
            domain += [("type_id.visible_warehouse", "=", True)]
        return domain

    @api.model
    def dashboard_data(self, mode="warehouse", query="", type_id=False, state="pending",
                       offset=0, limit=36, date_from=False, date_to=False):
        base = self._dashboard_domain(mode)
        domain = list(base)
        if state not in ("pending", "done", "all"):
            raise ValidationError(_("Estado inválido."))
        if state != "all":
            domain.append(("state", "=", state))
        if type_id:
            domain.append(("type_id", "=", int(type_id)))
        if query:
            term = str(query).strip()[:160]
            clauses = [[(name, "ilike", term)] for name in ("name", "sku", "barcode", "location_name")]
            if mode == "admin":
                clauses += [[("reported_by.name", "ilike", term)], [("session_id.name", "ilike", term)]]
            domain = expression.AND([domain, expression.OR(clauses)])
        domain += self._date_domain("reported_at", date_from, date_to)
        limit, offset = max(1, min(int(limit), 100)), max(0, int(offset))
        rows = self.search(domain, limit=limit, offset=offset)
        types = self.env["pos.inventory.incident.type"].with_context(active_test=False).search(
            [] if mode == "admin" else [("visible_warehouse", "=", True)])
        return {
            "items": [item._card_payload() for item in rows], "total": self.search_count(domain),
            "pending": self.search_count(base + [("state", "=", "pending")]),
            "done": self.search_count(base + [("state", "=", "done")]),
            "types": [{"id": item.id, "name": item.name, "active": item.active} for item in types],
            "is_admin": mode == "admin", "updated_at": fields.Datetime.to_string(fields.Datetime.now()),
        }

    @api.model
    def _date_domain(self, field, date_from, date_to):
        result = []
        try:
            zone = pytz.timezone(self.env.context.get("tz") or self.env.user.tz or "UTC")
            def midnight(value):
                return zone.localize(datetime.combine(value, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
            if date_from:
                result.append((field, ">=", midnight(fields.Date.to_date(date_from))))
            if date_to:
                result.append((field, "<", midnight(fields.Date.to_date(date_to) + timedelta(days=1))))
        except (ValueError, TypeError, pytz.UnknownTimeZoneError):
            raise ValidationError(_("Selecciona fechas válidas."))
        return result

    def _card_payload(self):
        self.ensure_one()
        # Only these operational snapshots are released to the warehouse role.
        record = self.sudo()
        return {"id": record.id, "name": record.name, "type": record.type_id.name,
                "code": record.type_id.code, "sku": record.sku or "", "barcode": record.barcode or "",
                "location": record.location_name or _("Sin anaquel"), "state": record.state,
                "note": record.origin_note or "", "reported_by": record.reported_by.name or "",
                "reported_at": fields.Datetime.to_string(record.reported_at),
                "attended_by": record.attended_by.name or "",
                "attended_at": fields.Datetime.to_string(record.attended_at) if record.attended_at else False,
                "attention_note": record.attention_note or "", "observed_price": record.observed_price}

    def incident_details(self):
        self._assert_dashboard()
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        result = self._card_payload()
        result["history"] = [{"action": event.action, "note": event.note, "user": event.user_id.name,
                               "date": fields.Datetime.to_string(event.occurred_at)}
                              for event in self.sudo().event_ids.sorted("id")]
        return result

    def action_attend(self, note):
        return self._transition("done", note)

    def action_reopen(self, note):
        self._assert_dashboard("admin")
        return self._transition("pending", note)

    def _transition(self, state, note):
        self._assert_dashboard()
        self.check_access_rights("read")
        self.check_access_rule("read")
        if not self or len(self) > 200:
            raise ValidationError(_("Selecciona entre 1 y 200 fichas."))
        if not isinstance(note, str) or not note.strip() or len(note) > 4000:
            raise ValidationError(_("Escribe una nota de atención de hasta 4000 caracteres."))
        self.env.cr.execute("SELECT id FROM pos_inventory_incident WHERE id IN %s ORDER BY id FOR UPDATE", [tuple(self.ids)])
        self.invalidate_recordset()
        # Recheck after locking: the type visibility may have changed meanwhile.
        self.check_access_rule("read")
        actor, now, changed = self.env.uid, fields.Datetime.now(), 0
        for record in self:
            if record.state == state:
                continue
            values = {"state": state, "attention_note": note.strip()}
            if state == "done":
                values.update(attended_by=actor, attended_at=now)
            else:
                values.update(attended_by=False, attended_at=False)
            record.sudo().write(values)
            self.env["pos.inventory.incident.event"].sudo().create({
                "incident_id": record.id, "action": "attend" if state == "done" else "reopen",
                "note": note.strip(), "user_id": actor, "occurred_at": now,
            })
            changed += 1
        if changed:
            self.env["bus.bus"]._sendone(CHANNEL, "inventory_incidents_changed", {})
        return {"changed": changed}

    @api.model
    def _from_source(self, source, type_record, event_key, line=False, missing=False):
        """Private entry point, called only after the count engine authorized a capture."""
        if not type_record or not type_record.active:
            return self.browse()
        session = source.session_id
        domain = [("type_id", "=", type_record.id), ("state", "=", "pending")]
        if line:
            domain += [("line_id", "=", line.id)]
        else:
            domain += [("unregistered_id", "=", source.id)]
        existing = self.sudo().search(domain, limit=1)
        if existing:
            if missing and not existing.missing_id:
                existing.write({"missing_id": missing.id})
            return existing
        source_key = "%s:%s" % (event_key, type_record.id)
        existing = self.sudo().search([("source_key", "=", source_key)], limit=1)
        if existing:
            return existing
        product = line.product_id if line else False
        item = self.sudo().create({
            "source_key": source_key, "company_id": session.company_id.id,
            "type_id": type_record.id, "session_id": session.id,
            "line_id": line.id if line else False, "missing_id": missing.id if missing else False,
            "unregistered_id": False if line else source.id,
            "product_id": product.id if product else False,
            "name": product.display_name if product else source.description,
            "sku": product.default_code if product else False,
            "barcode": product.barcode if product else source.barcode,
            "location_name": source.physical_location_id.name,
            "reported_by": session.user_id.id,
            "origin_note": missing.comments if missing else source.comments,
            "observed_price": line.observed_price if line else 0,
        })
        self.env["bus.bus"]._sendone(CHANNEL, "inventory_incidents_changed", {})
        return item

    @api.model
    def dashboard_counts(self, query="", offset=0, limit=36, date_from=False, date_to=False):
        self._assert_dashboard("admin")
        companies = self.env.companies.sudo()
        domains = [[("session_id.company_id", "=", company.id),
                    ("counted_at", ">=", company.inventory_dashboard_started_at or fields.Datetime.now())]
                   for company in companies]
        domain = expression.AND([expression.OR(domains), expression.OR([
            [("was_recounted", "=", True)], [("was_inconsistent", "=", True)],
            [("difference_quantity", "!=", 0)], [("state", "in", ["recount", "final", "review"])],
            [("revision", ">", 1)],
        ])])
        if query:
            term = str(query).strip()[:160]
            domain = expression.AND([domain, expression.OR([[(field, "ilike", term)] for field in (
                "product_id.display_name", "product_id.default_code", "product_id.barcode",
                "physical_location_id.name", "session_id.name", "session_id.user_id.name")])])
        domain += self._date_domain("counted_at", date_from, date_to)
        model = self.env["pos.initial.inventory.line"].sudo()
        lines = model.search(domain, offset=max(0, int(offset)), limit=max(1, min(int(limit), 100)), order="counted_at desc,id desc")
        events = self.env["pos.initial.inventory.event"].sudo().search(
            [("line_id", "in", lines.ids), ("event_type", "in", COUNT_EVENTS)], order="id")
        attempts = {line.id: [] for line in lines}
        for event in events:
            try:
                payload = json.loads(event.payload_json or "{}")
            except (ValueError, TypeError):
                payload = {}
            attempts[event.line_id.id].append({"id": event.id, "kind": event.event_type,
                "quantity": payload.get("physical_quantity"), "user": event.user_id.name,
                "date": fields.Datetime.to_string(event.occurred_at)})
        return {"total": model.search_count(domain), "items": [{
            "id": line.id, "name": line.product_id.display_name,
            "sku": line.product_id.default_code or "", "session": line.session_id.name,
            "location": line.physical_location_id.name or _("Sin anaquel"),
            "user": line.session_id.user_id.name, "inventory_type": line.session_id.inventory_type,
            "revision": line.revision, "correction_mode": line.correction_mode,
            "state": line.state, "expected": line.expected_quantity, "first": line.first_count,
            "recount": line.recount_quantity if line.was_recounted else None,
            "final": line.final_quantity if line.state in ("applied", "review", "confirmed") else None,
            "movement_delta": line.movement_delta, "adjusted_expected": line.adjusted_expected_quantity,
            "applied": line.applied_quantity, "difference": line.difference_quantity,
            "attempts": attempts[line.id], "was_inconsistent": line.was_inconsistent,
        } for line in lines]}


class InventoryIncidentEvent(models.Model):
    _name = "pos.inventory.incident.event"
    _description = "Historial de atención de incidencias"
    _order = "id"

    incident_id = fields.Many2one("pos.inventory.incident", required=True, readonly=True, ondelete="restrict")
    company_id = fields.Many2one(related="incident_id.company_id", store=True, readonly=True)
    action = fields.Selection([("attend", "Atendida"), ("reopen", "Reabierta")], required=True, readonly=True)
    note = fields.Text(required=True, readonly=True)
    user_id = fields.Many2one("res.users", required=True, readonly=True, ondelete="restrict")
    occurred_at = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)

    def write(self, vals):
        raise AccessError(_("El historial de atención es inmutable."))

    def unlink(self):
        raise AccessError(_("El historial de atención es inmutable."))


class InventoryIncidentCountLine(models.Model):
    _inherit = "pos.initial.inventory.line"

    incident_type_id = fields.Many2one("pos.inventory.incident.type", readonly=True, ondelete="restrict")
    incident_label = fields.Char(string="Incidencia", compute="_compute_incident_label")

    @api.depends("incident_type_id.name", "incidence_type")
    def _compute_incident_label(self):
        legacy = dict(self._fields["incidence_type"]._description_selection(self.env))
        for line in self:
            line.incident_label = line.incident_type_id.name or legacy.get(line.incidence_type, "")

    def _payload(self):
        result = super()._payload()
        if self.incident_type_id:
            result["incidence_type"] = self.incident_type_id.code
        return result

    @api.model
    def capture_from_inventory(self, session_id, token, payload):
        if not isinstance(payload, dict):
            raise ValidationError(_("Captura inválida."))
        types = self.env["pos.inventory.incident.type"].sudo()
        requested = payload.get("incidence_type") or "none"
        if not isinstance(requested, str):
            raise ValidationError(_("Tipo de incidencia inválido."))
        # Retries retain the existing engine's idempotency, including old requests.
        prior = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", session_id), ("request_key", "=", payload.get("request_key"))], limit=1)
        generated_absence = requested == "not_present" and self.env.context.get("inventory_resolving_missing")
        lookup_types = types.with_context(active_test=False) if generated_absence else types
        type_record = lookup_types.search([("code", "=", requested)], limit=1) if requested != "none" else types.browse()
        if not prior and requested != "none" and not generated_absence and (not type_record or not type_record.capture_allowed):
            raise ValidationError(_("Este tipo de incidencia ya no está disponible. Actualiza la pantalla."))
        legacy_payload = dict(payload, incidence_type=requested if requested in dict(INCIDENT_TYPES) else "other")
        result = super().capture_from_inventory(session_id, token, legacy_payload)
        if prior:
            return result
        line = self.sudo().browse(result["id"])
        if requested == "none":
            type_record = types.search([("code", "=", line.incidence_type)], limit=1)
        line.write({"incident_type_id": type_record.id or False})
        if type_record:
            event = self.env["pos.initial.inventory.event"].sudo().search([
                ("session_id", "=", session_id), ("request_key", "=", payload.get("request_key"))], limit=1)
            self.env["pos.inventory.incident"]._from_source(line, type_record, "count:%s" % event.id, line=line)
        self.env["bus.bus"]._sendone(CHANNEL, "inventory_incidents_changed", {})
        return line._payload()


class InventoryIncidentUnregistered(models.Model):
    _inherit = "pos.initial.inventory.unregistered"

    @api.model
    def report_from_inventory(self, session_id, token, description, barcode, quantity, comments, request_key):
        prior = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", session_id), ("request_key", "=", request_key)], limit=1)
        result = super().report_from_inventory(session_id, token, description, barcode, quantity, comments, request_key)
        if not prior:
            source = self.sudo().browse(result["id"])
            type_record = self.env["pos.inventory.incident.type"].sudo().search([("code", "=", "unregistered")], limit=1)
            self.env["pos.inventory.incident"]._from_source(source, type_record, "unregistered:%s" % source.id)
        return result


class InventoryIncidentMissing(models.Model):
    _inherit = "pos.initial.inventory.missing"

    @api.model
    def resolve_missing(self, session_id, token, missing_id, resolution, request_key, comments="", new_location_id=False):
        prior = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", session_id), ("request_key", "=", request_key)], limit=1)
        # Catalogue availability must not disable the engine's zero-count resolution.
        # This flag changes catalogue handling only; the engine still validates token and task.
        result = super(InventoryIncidentMissing, self.with_context(inventory_resolving_missing=True)).resolve_missing(
            session_id, token, missing_id, resolution, request_key, comments, new_location_id)
        if not prior and resolution == "not_present":
            missing = self.sudo().browse(missing_id)
            line = self.env["pos.initial.inventory.line"].sudo().search([
                ("session_id", "=", session_id), ("task_id", "=", missing.task_id.id),
                ("product_id", "=", missing.product_id.id), ("active_revision", "=", True)], limit=1)
            if line:
                type_record = self.env["pos.inventory.incident.type"].sudo().search([("code", "=", "not_present")], limit=1)
                self.env["pos.inventory.incident"]._from_source(line, type_record,
                    "missing:%s:%s" % (missing.id, request_key), line=line, missing=missing)
        return result
