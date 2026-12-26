import math
import re

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.osv import expression


class InventoryMap(models.Model):
    _name = "pos.inventory.map"
    _description = "Plano del almacén"

    name = fields.Char(string="Nombre", required=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    stock_location_id = fields.Many2one(
        "stock.location", string="Ubicación interna", required=True, ondelete="restrict",
        default=lambda self: self.env.company.sudo().inventory_default_stock_location_id,
        domain="[('usage', '=', 'internal'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )
    layout = fields.Json(default=lambda self: {"width": 1000, "height": 700, "background": "#f7faf9", "entry": {"x": 25, "y": 25}, "elements": []}, required=True)
    _sql_constraints = [("location_unique", "unique(company_id, stock_location_id)",
                         "Ya existe un plano para esta ubicación interna y compañía.")]

    @api.constrains("layout", "company_id", "stock_location_id")
    def _check_layout(self):
        def number(value):
            return type(value) in (int, float) and math.isfinite(value)

        for plan in self:
            location = plan.stock_location_id
            if location.usage != "internal" or (location.company_id and location.company_id != plan.company_id):
                raise ValidationError(_("El plano debe pertenecer a una ubicación interna de su compañía."))
            data = plan.layout
            if (not isinstance(data, dict) or not {"entry", "elements"} <= set(data)
                    or set(data) - {"entry", "elements", "width", "height", "background", "sections"}):
                raise ValidationError(_("El plano requiere una entrada y sus elementos."))
            width, height = data.get("width", 1000), data.get("height", 700)
            if (not all(number(v) and 250 <= v <= 3000 for v in (width, height))
                    or not isinstance(data.get("background", "#f7faf9"), str)
                    or not re.fullmatch(r"#[0-9a-fA-F]{6}", data.get("background", "#f7faf9"))):
                raise ValidationError(_("El plano admite dimensiones entre 250 y 3000 y un color hexadecimal válido."))
            sections = data.get("sections", [])
            if not isinstance(sections, list) or len(sections) > 30:
                raise ValidationError(_("Las secciones del plano no son válidas."))
            section_ids = set()
            for section in sections:
                if (not isinstance(section, dict) or set(section) != {"id", "name", "x", "y", "w", "h"}
                        or not isinstance(section["id"], str) or not 1 <= len(section["id"]) <= 80
                        or section["id"] in section_ids or not isinstance(section["name"], str)
                        or not 1 <= len(section["name"].strip()) <= 80
                        or not all(number(section[k]) for k in ("x", "y", "w", "h"))
                        or section["x"] < 0 or section["y"] < 0 or section["w"] < 25 or section["h"] < 25
                        or section["x"] + section["w"] > width or section["y"] + section["h"] > height):
                    raise ValidationError(_("Revisa el nombre y los límites de cada sección."))
                section_ids.add(section["id"])
            entry, elements = data["entry"], data["elements"]
            if (not isinstance(entry, dict) or set(entry) != {"x", "y"}
                    or not all(number(entry.get(k)) for k in ("x", "y"))
                    or not 0 <= entry["x"] <= width or not 0 <= entry["y"] <= height
                    or not isinstance(elements, list) or len(elements) > 200):
                raise ValidationError(_("La entrada o el número de elementos del plano no es válido."))
            ids, shelves = set(), set()
            for item in elements:
                required = {"id", "kind", "shelf_id", "label", "x", "y", "w", "h", "side"}
                if (not isinstance(item, dict) or not required <= set(item)
                        or set(item) - required - {"rotation", "color", "design"}):
                    raise ValidationError(_("El elemento del plano no es válido."))
                if (not isinstance(item["id"], str) or not 1 <= len(item["id"]) <= 80 or item["id"] in ids
                        or item["kind"] not in ("shelf", "obstacle", "label")
                        or not isinstance(item["label"], str) or len(item["label"]) > 80
                        or item["side"] not in ("top", "bottom", "left", "right")
                        or not all(number(item[k]) for k in ("x", "y", "w", "h"))
                        or not (0 <= item["x"] and 0 <= item["y"] and 25 <= item["w"] <= width and 25 <= item["h"] <= height)
                        or not number(item.get("rotation", 0)) or not 0 <= item.get("rotation", 0) < 360
                        or item.get("design", "boxes") not in ("boxes", "metal", "tires", "helmets")
                        or (item["kind"] != "shelf" and "design" in item)
                        or not isinstance(item.get("color", "#e2ece9"), str)
                        or not re.fullmatch(r"#[0-9a-fA-F]{6}", item.get("color", "#e2ece9"))):
                    raise ValidationError(_("Revisa las dimensiones, posición y acceso de los elementos."))
                angle = math.radians(item.get("rotation", 0))
                half_w = (abs(math.cos(angle)) * item["w"] + abs(math.sin(angle)) * item["h"]) / 2
                half_h = (abs(math.sin(angle)) * item["w"] + abs(math.cos(angle)) * item["h"]) / 2
                cx, cy = item["x"] + item["w"] / 2, item["y"] + item["h"] / 2
                if min(cx - half_w, cy - half_h) < -1e-7 or cx + half_w > width + 1e-7 or cy + half_h > height + 1e-7:
                    raise ValidationError(_("Los elementos girados deben quedar dentro del plano."))
                ids.add(item["id"])
                if item["kind"] == "shelf":
                    shelf_id = item["shelf_id"]
                    if type(shelf_id) is not int or shelf_id in shelves:
                        raise ValidationError(_("Cada anaquel solo puede aparecer una vez en el plano."))
                    shelf = self.env["pos.inventory.physical.location"].browse(shelf_id).exists()
                    if (not shelf or not shelf.active or shelf.company_id != plan.company_id
                            or shelf.stock_location_id != location):
                        raise ValidationError(_("Selecciona anaqueles activos de la misma compañía y ubicación interna."))
                    shelves.add(shelf_id)
                elif item["shelf_id"]:
                    raise ValidationError(_("Un obstáculo o texto no puede estar asociado a un anaquel."))

    def action_edit_map(self):
        self.ensure_one()
        self.check_access_rights("write")
        self.check_access_rule("write")
        return {"type": "ir.actions.client", "tag": "pos_inventory_map_editor", "name": self.name,
                "params": {"map_id": self.id}}

    def _virtual_store_restricted(self):
        user = self.env.user
        return (user.has_group("pos_inventario_inicial.group_inventory_dashboard_warehouse")
                and not user.has_group("pos_inventario_inicial.group_inventory_dashboard_admin")
                and not user.has_group("base.group_system"))

    def _can_access_virtual_store(self):
        user = self.env.user
        return (user.has_group("stock.group_stock_user")
                or user.has_group("pos_inventario_inicial.group_inventory_dashboard_warehouse")
                or user.has_group("base.group_system"))

    def shelf_details(self, shelf_id, session_id=False, token=False):
        """Return a completed shelf snapshot, never an in-progress blind count."""
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        user = self.env.user
        restricted = self._virtual_store_restricted()
        manager = not restricted and (user.has_group("stock.group_stock_manager") or user.has_group("pos_inventario_inicial.group_inventory_dashboard_admin") or user.has_group("base.group_system"))
        if not self._can_access_virtual_store():
            raise AccessError(_("Se requiere acceso a Inventario."))
        if type(shelf_id) is not int or shelf_id not in {
            e["shelf_id"] for e in self.layout["elements"] if e["kind"] == "shelf"
        }:
            raise AccessError(_("El anaquel no pertenece a este plano."))
        shelf = self.env["pos.inventory.physical.location"].browse(shelf_id).exists()
        if not shelf or not shelf.active or shelf.company_id != self.company_id or shelf.stock_location_id != self.stock_location_id:
            raise AccessError(_("El anaquel no está disponible en esta ubicación."))
        if session_id is not False and session_id is not None:
            if type(session_id) is not int:
                raise AccessError(_("La sesión no es válida."))
            session = self.env["pos.initial.inventory.session"].browse(session_id).exists()
            if not session:
                raise AccessError(_("La sesión ya no está disponible."))
            session._assert_token(token)
            if session.company_id != self.company_id or session.stock_location_id != self.stock_location_id:
                raise AccessError(_("La sesión no pertenece a este plano."))

        tasks = self.env["pos.initial.inventory.task"].sudo()
        domain = [("physical_location_id", "=", shelf.id),
                  ("session_id.company_id", "=", self.company_id.id),
                  ("session_id.stock_location_id", "=", self.stock_location_id.id)]
        result = {"shelf": shelf.name, "manager": manager, "restricted": restricted, "status": "empty", "items": [], "incidents": []}
        if not manager and tasks.search_count(domain + [("state", "in", ("pending", "active", "incomplete")),
                                                        ("session_id.state", "in", ("active", "paused"))], limit=1):
            result["status"] = "counting"
            return result
        task = tasks.search(domain + [("state", "=", "done"), ("ended_at", "!=", False)],
                            order="ended_at desc,id desc", limit=1)
        if not task:
            return result
        result.update(status="done", counted_at=fields.Datetime.to_string(task.ended_at),
                      counted_by=task.session_id.user_id.name, session=task.session_id.name)
        lines = self.env["pos.initial.inventory.line"].sudo().search([
            ("task_id", "=", task.id), ("active_revision", "=", True), ("state", "in", ("applied", "review"))
        ], order="id")
        visible_products = self.env["product.product"].search([("id", "in", lines.mapped("product_id").ids)])
        visible_ids = set(visible_products.ids)
        products = lines.mapped("product_id").with_context(
            allowed_company_ids=[self.company_id.id], location=self.stock_location_id.id)
        quantities = {p.id: p.qty_available for p in products} if manager else {}
        for line in lines:
            product = line.product_id
            if product.id not in visible_ids:
                continue
            item = {"id": line.id, "name": product.display_name, "sku": product.default_code or "",
                    "state": line.state,
                    "product_id": product.id, "has_image": bool(product.with_context(bin_size=True).image_128),
                    "date": fields.Datetime.to_string(line.final_confirmed_at or line.counted_at),
                    "user": (line.final_confirmed_by or line.first_counted_by).name or ""}
            if restricted:
                item["in_stock"] = line.final_quantity > 0
            else:
                item.update(quantity=line.final_quantity, unit=product.uom_id.name)
            if manager:
                item.update(current_stock=quantities.get(product.id, 0),
                            difference=line.difference_quantity if line.state == "applied" else None)
            result["items"].append(item)
        incident_model = self.env["pos.inventory.incident"]
        if user.has_group("pos_inventario_inicial.group_inventory_dashboard_warehouse"):
            incident_domain = expression.AND([[('company_id', '=', self.company_id.id)], expression.OR([
                [('line_id.task_id', '=', task.id)], [('missing_id.task_id', '=', task.id)],
                [('unregistered_id.task_id', '=', task.id)]])])
            if not user.has_group("pos_inventario_inicial.group_inventory_dashboard_admin"):
                incident_domain += [("type_id.visible_warehouse", "=", True)]
            result["incidents"] = [{"id": i.id, "name": i.name, "type": i.type_id.name,
                                    "state": i.state, "note": i.origin_note or ""}
                                   for i in incident_model.sudo().search(incident_domain)]
        return result

    def virtual_store_map(self):
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        if not self._can_access_virtual_store():
            raise AccessError(_("Se requiere acceso a Inventario."))
        return self._map_payload()

    def virtual_store_search(self, query):
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        user = self.env.user
        if not self._can_access_virtual_store():
            raise AccessError(_("Se requiere acceso a Inventario."))
        query = str(query or "").strip()[:120]
        if len(query) < 2:
            return {"items": [], "truncated": False}
        shelf_ids = [e["shelf_id"] for e in self.layout["elements"] if e["kind"] == "shelf"]
        shelves = self.env["pos.inventory.physical.location"].search([
            ("id", "in", shelf_ids), ("company_id", "=", self.company_id.id),
            ("stock_location_id", "=", self.stock_location_id.id)])
        domain = [("physical_location_id", "in", shelves.ids), ("session_id.company_id", "=", self.company_id.id),
                  ("session_id.stock_location_id", "=", self.stock_location_id.id)]
        task_model = self.env["pos.initial.inventory.task"].sudo()
        blocked = set()
        if self._virtual_store_restricted() or not (user.has_group("stock.group_stock_manager") or user.has_group("pos_inventario_inicial.group_inventory_dashboard_admin") or user.has_group("base.group_system")):
            active = task_model.search(domain + [("state", "in", ("pending", "active", "incomplete")),
                                                ("session_id.state", "in", ("active", "paused"))])
            blocked = set(active.mapped("physical_location_id").ids)
        latest = {}
        for task in task_model.search(domain + [("state", "=", "done"), ("ended_at", "!=", False)],
                                      order="ended_at desc,id desc"):
            if task.physical_location_id.id not in blocked:
                latest.setdefault(task.physical_location_id.id, task.id)
        if not latest:
            return {"items": [], "truncated": False}
        product_domain = expression.OR([[('product_id.name', 'ilike', query)],
                                        [('product_id.default_code', 'ilike', query)],
                                        [('product_id.barcode', 'ilike', query)]])
        line_domain = expression.AND([[('task_id', 'in', list(latest.values())), ('active_revision', '=', True),
                                       ('state', 'in', ('applied', 'review'))], product_domain])
        lines = self.env["pos.initial.inventory.line"].sudo().search(line_domain, order="id desc")
        visible = self.env["product.product"].search([("id", "in", lines.mapped("product_id").ids)])
        visible_ids = set(visible.ids)
        items = []
        for line in lines:
            product = line.product_id
            if product.id not in visible_ids:
                continue
            if len(items) == 50:
                return {"items": items, "truncated": True}
            item = {"product_id": product.id, "name": product.display_name,
                          "sku": product.default_code or "", "state": line.state,
                          "shelf_id": line.task_id.physical_location_id.id,
                          "shelf": line.task_id.physical_location_id.name,
                          "date": fields.Datetime.to_string(line.final_confirmed_at or line.counted_at),
                          "has_image": bool(product.with_context(bin_size=True).image_128)}
            if self._virtual_store_restricted():
                item["in_stock"] = line.final_quantity > 0
            else:
                item.update(quantity=line.final_quantity, unit=product.uom_id.name)
            items.append(item)
        return {"items": items, "truncated": False}

    def _map_payload(self):
        self.ensure_one()
        data = self.layout
        # Archived or moved shelves never leak labels or become targets on an old map.
        shelves = self.env["pos.inventory.physical.location"].search([
            ("company_id", "=", self.company_id.id), ("stock_location_id", "=", self.stock_location_id.id),
        ])
        names = {s.id: s.name for s in shelves}
        elements = [dict(item, rotation=item.get("rotation", 0), color=item.get("color", "#647c75" if item["kind"] == "obstacle" else "#e2ece9"), label=names[item["shelf_id"]] if item["kind"] == "shelf" else item["label"])
                    for item in data["elements"] if item["kind"] != "shelf" or item["shelf_id"] in names]
        return {"id": self.id, "name": self.name, "width": data.get("width", 1000), "height": data.get("height", 700),
                "background": data.get("background", "#f7faf9"), "entry": data["entry"], "elements": elements, "restricted": self._virtual_store_restricted(),
                "sections": data.get("sections", [])}


class InventorySessionMap(models.Model):
    _inherit = "pos.initial.inventory.session"

    def _payload(self, include_token=False):
        payload = super()._payload(include_token=include_token)
        plan = self.env["pos.inventory.map"].sudo().search([
            ("company_id", "=", self.company_id.id), ("stock_location_id", "=", self.stock_location_id.id),
        ], limit=1)
        payload["warehouse_map"] = plan._map_payload() if plan else False
        return payload
