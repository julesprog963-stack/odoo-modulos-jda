import secrets

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class InventoryExceptionSession(models.Model):
    _inherit = "pos.initial.inventory.session"

    exception_only = fields.Boolean(readonly=True, copy=False)

    @api.model
    def start_exception_session(self, pin, inventory_type="initial", stock_location_id=False,
                                cyclic_pin=False, initial_pin=False):
        if inventory_type not in ("initial", "cyclic"):
            raise ValidationError(_("Selecciona un tipo de inventario válido."))
        user = self.env["res.users"].verify_inventory_count_pin(pin)
        if not user:
            raise UserError(_("PIN individual inválido."))
        self.env.company._check_inventory_authorization_pin(
            inventory_type, cyclic_pin if inventory_type == "cyclic" else initial_pin)
        location = self.env["stock.location"].browse(int(stock_location_id or 0)).exists()
        if (not location or not location.active or location.usage != "internal"
                or (location.company_id and location.company_id != self.env.company)):
            raise ValidationError(_("Selecciona una ubicación interna de esta compañía."))
        location._lock_inventory_coordination()
        session = self.sudo().search([
            ("company_id", "=", self.env.company.id), ("user_id", "=", user.id),
            ("state", "in", ["active", "paused", "incomplete"]),
        ], limit=1)
        if session:
            if not session.exception_only or session.stock_location_id != location or session.inventory_type != inventory_type:
                raise UserError(_("Ya tienes una sesión pendiente. Reanúdala; puedes añadir una excepción desde ella."))
            session.write({"state": "active", "ended_at": False, "access_token": secrets.token_urlsafe(32),
                           "cyclic_pin_authorized": inventory_type == "cyclic", "initial_pin_authorized": inventory_type == "initial"})
            if session.current_task_id.state == "incomplete":
                session.current_task_id.write({"state": "active"})
        else:
            session = self.sudo().create({
                "company_id": self.env.company.id, "user_id": user.id, "stock_location_id": location.id,
                "inventory_type": inventory_type, "zone_name": _("Excepciones"), "exception_only": True,
                "cyclic_pin_authorized": inventory_type == "cyclic", "initial_pin_authorized": inventory_type == "initial",
            })
            session._log_event("session_start", payload={"mode": "exception"})
        return session._payload(include_token=True)

    exception_task_id = fields.Many2one(
        "pos.initial.inventory.task", readonly=True, copy=False, ondelete="set null",
        string="Excepción en curso",
    )

    @api.constrains("exception_task_id")
    def _check_exception_task(self):
        for session in self:
            if session.exception_task_id and (session.exception_task_id.session_id != session
                                             or session.exception_task_id.kind == "route"):
                raise ValidationError(_("La excepción debe pertenecer a esta sesión."))

    @api.depends("task_ids.state", "task_ids.sequence", "correction_task_id", "exception_task_id")
    def _compute_current_task(self):
        super()._compute_current_task()
        for session in self:
            if session.exception_task_id:
                session.current_task_id = session.exception_task_id

    def _previous_employee_task(self):
        if self.exception_task_id:
            return self.env["pos.initial.inventory.task"]
        return super()._previous_employee_task()

    def return_to_previous_task(self, token, expected_task_id=False, expected_previous_id=False):
        self._assert_token(token, allow_paused=False)
        if self.exception_task_id:
            raise UserError(_("Termina la excepción antes de volver a tu anaquel anterior."))
        return super().return_to_previous_task(token, expected_task_id, expected_previous_id)

    def start_exception(self, token, kind, physical_location_id=False, product_ids=None,
                        request_key=False, expected_task_id=False):
        self.ensure_one()
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token, allow_paused=False)
        if not isinstance(request_key, str) or not request_key.strip() or len(request_key) > 160:
            raise ValidationError(_("Falta el identificador de la excepción."))
        previous_event = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", self.id), ("request_key", "=", request_key),
        ], limit=1)
        if previous_event:
            if previous_event.event_type != "exception_start":
                raise UserError(_("El identificador pertenece a otra operación."))
            return self._payload(include_token=True)
        if self.exception_task_id or self.correction_task_id:
            raise UserError(_("Termina la excepción o corrección actual antes de añadir otra."))
        if self.current_task_id.id != int(expected_task_id or 0):
            raise UserError(_("La tarea activa cambió. Actualiza la pantalla."))
        values = {"session_id": self.id, "state": "active", "started_at": fields.Datetime.now(),
                  "sequence": max(self.task_ids.mapped("sequence") or [0]) + 1}
        task_model = self.env["pos.initial.inventory.task"].sudo()
        existing = task_model
        if kind == "shelf":
            location = self.env["pos.inventory.physical.location"].sudo().browse(int(physical_location_id or 0)).exists()
            if (not location or not location.active or location.company_id != self.company_id
                    or location.stock_location_id != self.stock_location_id):
                raise ValidationError(_("Selecciona un anaquel activo de esta ubicación interna y compañía."))
            if location in (self.run_id.stop_ids.mapped("physical_location_id") | self.route_id.line_ids.mapped("physical_location_id")):
                raise UserError(_("Este anaquel ya forma parte de tu ruta; usa el recorrido normal."))
            busy = task_model.search_count([
                ("physical_location_id", "=", location.id), ("state", "in", ["active", "incomplete"]),
            ]) or self.env["pos.inventory.route.stop"].sudo().search_count([
                ("physical_location_id", "=", location.id), ("state", "=", "active"),
            ])
            if busy:
                raise UserError(_("Este anaquel está reservado por otro conteo. No se puede tomar como excepción."))
            values.update({"kind": "shelf_exception", "physical_location_id": location.id})
            existing = task_model.search([("session_id", "=", self.id), ("physical_location_id", "=", location.id)], limit=1)
        elif kind == "products":
            if (not isinstance(product_ids, list) or not 1 <= len(product_ids) <= 200
                    or any(type(pid) is not int for pid in product_ids)):
                raise ValidationError(_("Selecciona entre 1 y 200 productos."))
            products = self.env["product.product"].sudo().browse(list(set(product_ids))).exists()
            if (len(products) != len(set(product_ids)) or any(
                    not p.active or p.type != "product" or p.tracking != "none"
                    or (p.company_id and p.company_id != self.company_id) for p in products)):
                raise ValidationError(_("Selecciona productos almacenables activos de esta compañía, sin lote o serie."))
            values.update({"kind": "products_exception", "physical_location_id": False,
                           "exception_product_ids": [(6, 0, products.ids)]})
        else:
            raise ValidationError(_("Selecciona una excepción de anaquel o de productos."))
        if existing:
            existing.write({**values, "ended_at": False})
            task = existing
        else:
            task = task_model.create(values)
        self.sudo().write({"exception_task_id": task.id})
        self._log_event("exception_start", task=task, request_key=request_key,
                        payload={"kind": kind, "product_ids": task.exception_product_ids.ids,
                                 "physical_location_id": task.physical_location_id.id or False})
        return self._payload(include_token=True)

    def _payload(self, include_token=False):
        payload = super()._payload(include_token=include_token)
        exception = self.exception_task_id
        payload["is_exception"] = bool(exception)
        payload["exception_only"] = self.exception_only
        payload["exception_kind"] = exception.kind if exception else False
        payload["stock_location_id"] = self.stock_location_id.id
        payload["company_id"] = self.company_id.id
        if self.exception_only and not exception:
            payload["allocation_notice"] = _("Selecciona un anaquel o productos específicos para iniciar otra excepción, o cierra la sesión.")
        if exception:
            reserved = self.task_ids.filtered(lambda t: t.kind == "route" and t.state in ("active", "incomplete"))[:1]
            payload["reserved_task"] = reserved._payload() if reserved else False
            payload["previous_employee_task"] = False
            payload["allocation_notice"] = (_("Excepción: estás contando el anaquel %s.", exception.physical_location_id.name)
                                              if exception.physical_location_id else _("Excepción: conteo de productos sin anaquel."))
        # Shelf exceptions reserve real shelves across routes, even while paused/closed.
        occupied = self.env["pos.initial.inventory.task"].sudo().search([
            ("kind", "=", "shelf_exception"), ("state", "in", ["active", "incomplete"]),
            ("session_id.company_id", "=", self.company_id.id),
            ("session_id.stock_location_id", "=", self.stock_location_id.id), ("session_id", "!=", self.id),
        ])
        known = {item["physical_location_id"] for item in payload["occupied_locations"]}
        for task in occupied:
            if task.physical_location_id.id not in known:
                payload["occupied_locations"].append({**task._payload(), "user_name": task.session_id.user_id.name, "is_reserved": True})
        if payload["next_task"] and payload["next_task"]["physical_location_id"] in occupied.physical_location_id.ids:
            candidates = self.run_id.stop_ids.sorted("sequence").filtered(
                lambda stop: stop.state == "pending" and stop.physical_location_id.id not in
                {item["physical_location_id"] for item in payload["occupied_locations"]})[:1]
            payload["next_task"] = candidates._payload() if candidates else False
        return payload


class InventoryExceptionTask(models.Model):
    _inherit = "pos.initial.inventory.task"

    physical_location_id = fields.Many2one(required=False)
    kind = fields.Selection([("route", "Ruta"), ("shelf_exception", "Excepción de anaquel"),
                             ("products_exception", "Excepción de productos")], default="route", required=True, readonly=True)
    exception_product_ids = fields.Many2many("product.product", string="Productos de la excepción", readonly=True)

    @api.constrains("kind", "physical_location_id", "exception_product_ids", "session_id")
    def _check_exception_scope(self):
        for task in self:
            if task.kind == "products_exception":
                if task.physical_location_id or not task.exception_product_ids:
                    raise ValidationError(_("La excepción de productos requiere productos y no lleva anaquel."))
            elif not task.physical_location_id:
                raise ValidationError(_("El conteo de anaquel requiere una ubicación física."))

    def _expected_products(self):
        self.ensure_one()
        if self.kind == "products_exception":
            return self.exception_product_ids
        return self.env["pos.inventory.product.location"].sudo().search([
            ("physical_location_id", "=", self.physical_location_id.id), ("active", "=", True),
        ]).mapped("product_id")

    def _payload(self):
        payload = super()._payload()
        payload.update({"kind": self.kind, "exception_product_ids": self.exception_product_ids.ids})
        if self.kind == "products_exception":
            payload.update({"name": _("Productos específicos (%s)", len(self.exception_product_ids)),
                            "stock_location_name": self.session_id.stock_location_id.complete_name})
        return payload
