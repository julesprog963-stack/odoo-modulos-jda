# -*- coding: utf-8 -*-

import json
import secrets
from datetime import datetime, timedelta

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.osv import expression
from odoo.tools.float_utils import float_compare


INCIDENT_TYPES = [
    ("none", "Sin incidencia"),
    ("missing_code", "Sin código o etiqueta"),
    ("wrong_price", "Precio observado diferente"),
    ("misplaced", "Producto mal ubicado"),
    ("duplicate", "Posible duplicado"),
    ("not_present", "No está físicamente"),
    ("unregistered", "Producto no dado de alta"),
    ("validated_new", "Producto nuevo validado"),
    ("other", "Otro"),
]

FINAL_LINE_STATES = ("applied", "review")


class PosInitialInventorySession(models.Model):
    _name = "pos.initial.inventory.session"
    _description = "Sesión de inventario físico"
    _order = "started_at desc, id desc"

    name = fields.Char(
        default=lambda self: self.env["ir.sequence"].next_by_code("pos.initial.inventory.session"),
        readonly=True,
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company, readonly=True
    )
    user_id = fields.Many2one(
        "res.users", string="Inventariador", required=True, readonly=True, ondelete="restrict"
    )
    zone_name = fields.Char(string="Ruta inicial", required=True, readonly=True)
    route_id = fields.Many2one("pos.inventory.route", string="Ruta planificada", readonly=True, ondelete="restrict", copy=False)
    run_id = fields.Many2one("pos.inventory.route.run", string="Vuelta compartida", readonly=True, ondelete="restrict", copy=False)
    inventory_type = fields.Selection(
        [("initial", "Inicial"), ("cyclic", "Cíclico")],
        default="initial",
        required=True,
        readonly=True,
    )
    stock_location_id = fields.Many2one(
        "stock.location", string="Ubicación Odoo", required=True, readonly=True, ondelete="restrict"
    )
    state = fields.Selection(
        [
            ("active", "Activa"),
            ("paused", "Pausada"),
            ("closed", "Cerrada"),
            ("incomplete", "Incompleta"),
        ],
        default="active",
        required=True,
        readonly=True,
    )
    started_at = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    ended_at = fields.Datetime(readonly=True)
    duration_minutes = fields.Integer(compute="_compute_duration", store=True)
    access_token = fields.Char(
        default=lambda self: secrets.token_urlsafe(32), copy=False, groups="base.group_system"
    )
    cyclic_pin_authorized = fields.Boolean(default=False, copy=False, groups="base.group_system")
    initial_pin_authorized = fields.Boolean(default=False, copy=False, groups="base.group_system")

    task_ids = fields.One2many("pos.initial.inventory.task", "session_id", readonly=True)
    correction_task_id = fields.Many2one(
        "pos.initial.inventory.task", readonly=True, copy=False, ondelete="set null",
        string="Anaquel en corrección",
    )
    current_task_id = fields.Many2one(
        "pos.initial.inventory.task", compute="_compute_current_task", string="Ubicación actual"
    )
    line_ids = fields.One2many("pos.initial.inventory.line", "session_id", readonly=True)
    unregistered_product_ids = fields.One2many(
        "pos.initial.inventory.unregistered", "session_id", readonly=True
    )
    event_ids = fields.One2many("pos.initial.inventory.event", "session_id", readonly=True)
    line_count = fields.Integer(compute="_compute_counts")
    confirmed_count = fields.Integer(compute="_compute_counts")
    task_count = fields.Integer(compute="_compute_counts")
    completed_task_count = fields.Integer(compute="_compute_counts")
    progress_percent = fields.Float(compute="_compute_counts")

    @api.depends("started_at", "ended_at")
    def _compute_duration(self):
        now = fields.Datetime.now()
        for record in self:
            end = record.ended_at or now
            record.duration_minutes = int((end - record.started_at).total_seconds() // 60) if record.started_at else 0

    @api.depends("task_ids.state", "line_ids.state", "line_ids.active_revision", "run_id.stop_ids.state")
    def _compute_counts(self):
        for record in self:
            current_lines = record.line_ids.filtered("active_revision")
            record.line_count = len(current_lines)
            record.confirmed_count = len(
                current_lines.filtered(lambda line: line.state in FINAL_LINE_STATES)
            )
            route_tasks = record.task_ids.filtered(lambda task: task.kind == "route")
            record.task_count = len(record.run_id.stop_ids) if record.run_id else len(route_tasks)
            record.completed_task_count = (len(record.run_id.stop_ids.filtered(lambda stop: stop.state == "done"))
                                           if record.run_id else len(route_tasks.filtered(lambda task: task.state == "done")))
            record.progress_percent = (
                100.0 * record.completed_task_count / record.task_count if record.task_count else 0.0
            )

    @api.depends("task_ids.state", "task_ids.sequence", "correction_task_id")
    def _compute_current_task(self):
        for record in self:
            record.current_task_id = record.correction_task_id or record.task_ids.filtered(
                lambda task: task.state in ("active", "incomplete")
            ).sorted("sequence")[:1]

    def _previous_employee_task(self):
        self.ensure_one()
        # IDs reflect assignment history, including shelves skipped because
        # somebody else reserved them. Route sequence is not employee history.
        current = self.current_task_id
        return self.task_ids.filtered(
            lambda task: task.kind == "route" and task.state == "done" and (not current or task.id < current.id)
        ).sorted("id", reverse=True)[:1]

    def return_to_previous_task(self, token, expected_task_id=False, expected_previous_id=False):
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token, allow_paused=False)
        if self.correction_task_id:
            # A retry cannot move backwards a second time.
            return self._payload(include_token=True)
        current = self.current_task_id
        if (current.id or False) != (int(expected_task_id) if expected_task_id else False):
            raise UserError(_("La ubicación activa cambió. Actualiza la pantalla antes de volver."))
        previous = self._previous_employee_task()
        if not previous or previous.id != int(expected_previous_id or 0):
            raise UserError(_("No hay un anaquel anterior propio disponible para corregir."))
        if not self.run_id or not previous.run_stop_id:
            raise UserError(_("El regreso requiere una vuelta compartida."))
        location = previous.physical_location_id
        if not location.active or location.stock_location_id != self.stock_location_id or location.company_id != self.company_id:
            raise UserError(_("El anaquel anterior ya no está disponible en esta ubicación."))
        newer_run = self.env["pos.inventory.route.run"].sudo().search_count([
            ("route_id", "=", self.route_id.id), ("company_id", "=", self.company_id.id),
            ("inventory_type", "=", self.inventory_type), ("id", ">", self.run_id.id),
        ])
        conflicting_stop = self.env["pos.inventory.route.stop"].sudo().search_count([
            ("physical_location_id", "=", location.id), ("id", "!=", previous.run_stop_id.id),
            "|", ("state", "=", "active"),
            "&", ("state", "=", "done"), ("task_id.ended_at", ">", previous.ended_at),
        ])
        conflicting_exception = self.env["pos.initial.inventory.task"].sudo().search_count([
            ("physical_location_id", "=", location.id), ("kind", "=", "shelf_exception"),
            ("state", "in", ["active", "incomplete"]),
        ])
        if newer_run or conflicting_stop or conflicting_exception:
            raise UserError(_("Este anaquel ya está reservado o fue contado en otra vuelta posterior. No se puede reabrir este conteo."))
        previous.sudo().write({"state": "active"})
        previous.run_stop_id.sudo().write({"state": "active"})
        self.run_id.sudo().write({"state": "active", "ended_at": False})
        self.sudo().write({"correction_task_id": previous.id})
        self._log_event("task_return", task=previous, payload={"reserved_task_id": current.id or False})
        return self._payload(include_token=True)

    @api.constrains("stock_location_id")
    def _check_internal_location(self):
        if any(record.stock_location_id.usage != "internal" for record in self):
            raise ValidationError(_("La ubicación de inventario debe ser interna."))

    def _requires_authorization_pin(self):
        self.ensure_one()
        return self.company_id.sudo()["inventory_%s_pin_enabled" % self.inventory_type]

    def _check_capture_access(self):
        if not self.with_user(self.env.uid).env.user.has_group("stock.group_stock_user"):
            raise AccessError(_("Necesitas el permiso Usuario de Inventario para capturar conteos."))

    def _assert_token(self, token, allow_paused=True):
        self._check_capture_access()
        self.ensure_one()
        # access_token is intentionally hidden from regular forms.  The
        # operator flow still has to validate it on every RPC, including for
        # users in the Inventory Manager group who are not system admins.
        access_token = self.sudo().access_token
        if not token or not access_token or not secrets.compare_digest(str(token), access_token):
            raise AccessError(_("La sesión de inventario no pertenece a este operador."))
        if self._requires_authorization_pin() and not self.sudo()["%s_pin_authorized" % self.inventory_type]:
            raise AccessError(_("Recarga la pantalla y recupera la sesión con el PIN de autorización de este tipo de inventario."))
        valid_states = ("active", "paused") if allow_paused else ("active",)
        if self.state not in valid_states:
            raise UserError(_("La sesión de inventario ya no está disponible."))
        return self

    def _assert_active(self, token=None):
        self.ensure_one()
        if token is not None:
            self._assert_token(token, allow_paused=False)
        elif self.state != "active":
            raise UserError(_("La sesión de inventario no está activa."))

    @api.model
    def get_capture_configuration(self):
        if not self.env.user.has_group("stock.group_stock_user"):
            raise AccessError(_("Necesitas acceso a Inventario para capturar conteos."))
        company = self.env.company.sudo()
        location = company.inventory_default_stock_location_id
        valid = location and location.active and location.usage == "internal" and (
            not location.company_id or location.company_id == company
        )
        return {
            "default_inventory_type": company.inventory_default_type,
            "default_stock_location_id": location.id if valid else False,
            "cyclic_pin_required": company.inventory_cyclic_pin_enabled,
            "cyclic_pin_configured": bool(company.inventory_cyclic_pin_hash),
            "initial_pin_required": company.inventory_initial_pin_enabled,
            "initial_pin_configured": bool(company.inventory_initial_pin_hash),
        }

    @api.model
    def start_from_inventory(
        self,
        pin,
        zone_name=False,
        inventory_type="initial",
        stock_location_id=False,
        physical_location_id=False,
        physical_location_code=False,
        cyclic_pin=False,
        route_id=False,
        initial_pin=False,
    ):
        self._check_capture_access()
        inventory_type = inventory_type if inventory_type in ("initial", "cyclic") else "initial"
        if not pin:
            raise ValidationError(_("Captura tu PIN individual para iniciar el conteo."))
        user = self.env["res.users"].verify_inventory_count_pin(pin)
        if not user:
            raise AccessError(_("El PIN de inventario no es válido."))
        self.env.company._check_inventory_authorization_pin(
            inventory_type, cyclic_pin if inventory_type == "cyclic" else initial_pin
        )
        if not route_id:
            raise ValidationError(_("Selecciona una ruta de inventariado definida por el administrador."))
        stock_location_id = stock_location_id or self.env.company.sudo().inventory_default_stock_location_id.id
        stock_location = self.env["stock.location"].sudo().browse(int(stock_location_id or 0)).exists()
        if not stock_location or not stock_location.active or stock_location.usage != "internal":
            raise ValidationError(_("Selecciona una ubicación interna válida."))
        if stock_location.company_id and stock_location.company_id != self.env.company:
            raise AccessError(_("La ubicación interna pertenece a otra compañía."))
        stock_location._lock_inventory_coordination()
        planned_route = self.env["pos.inventory.route"].sudo().browse(int(route_id or 0)).exists()
        if not planned_route:
            raise ValidationError(_("La ruta seleccionada ya no existe."))
        # Legacy location arguments are retained for RPC compatibility. Only the
        # administrator's route determines the first stop and complete order.
        physical_location = planned_route._capture_locations(stock_location)[0]
        active = self.sudo().search([
            ("company_id", "=", self.env.company.id),
            ("user_id", "=", user.id),
            ("state", "in", ["active", "paused", "incomplete"]),
        ], limit=1)
        if active:
            if active.user_id != user:
                raise AccessError(_("Ya hay una sesión abierta por otro inventariador."))
            if active.inventory_type != inventory_type:
                raise UserError(_("Cierra la sesión activa antes de cambiar el tipo de inventario."))
            if active.route_id != planned_route or active.stock_location_id != stock_location:
                raise UserError(_("Ya tienes una sesión abierta con otra ruta. Recupérala o ciérrala antes de iniciar otra."))
            if active.state == "incomplete":
                active.sudo().write({"state": "active", "ended_at": False})
                if active.current_task_id:
                    active.current_task_id.sudo().write({"state": "active"})
            if active._requires_authorization_pin():
                active.sudo().write({
                    "%s_pin_authorized" % inventory_type: True,
                    "access_token": secrets.token_urlsafe(32),
                })
            if active.run_id:
                active._claim_next_task()
            return active._payload(include_token=True)
        session = self.sudo().create({
            "company_id": self.env.company.id,
            "user_id": user.id,
            "zone_name": physical_location.name,
            "inventory_type": inventory_type,
            "stock_location_id": stock_location.id,
            "route_id": planned_route.id,
            "cyclic_pin_authorized": inventory_type == "cyclic",
            "initial_pin_authorized": inventory_type == "initial",
        })
        session._generate_route(physical_location)
        session._log_event("session_start", payload={"physical_location": session.current_task_id.physical_location_id.name or False,
                                                       "run_id": session.run_id.id})
        return session._payload(include_token=True)

    def _generate_route(self, first_location=None):
        self.ensure_one()
        if not self.route_id:
            raise ValidationError(_("La sesión requiere una ruta definida por el administrador."))
        runs = self.env["pos.inventory.route.run"].sudo()
        run = runs.search([("route_id", "=", self.route_id.id), ("company_id", "=", self.company_id.id),
                           ("inventory_type", "=", self.inventory_type), ("state", "=", "active")], limit=1)
        if not run:
            locations = self.route_id._capture_locations(self.stock_location_id)
            run = runs.create({"route_id": self.route_id.id, "company_id": self.company_id.id, "stock_location_id": self.stock_location_id.id,
                               "inventory_type": self.inventory_type,
                               "stop_ids": [(0, 0, {"physical_location_id": location.id, "sequence": sequence})
                                            for sequence, location in enumerate(locations, start=1)]})
        self.sudo().write({"run_id": run.id})
        task = self._claim_next_task()
        if task:
            self.sudo().write({"zone_name": task.physical_location_id.name})

    def _claim_next_task(self):
        """Caller holds the stock-location coordination lock for this transaction."""
        self.ensure_one()
        if not self.run_id or self.current_task_id:
            return self.current_task_id
        occupied = self.env["pos.inventory.route.stop"].sudo().search([
            ("state", "=", "active"), ("company_id", "=", self.company_id.id),
        ]).mapped("physical_location_id")
        occupied |= self.env["pos.initial.inventory.task"].sudo().search([
            ("session_id.company_id", "=", self.company_id.id),
            ("kind", "=", "shelf_exception"), ("state", "in", ["active", "incomplete"]),
        ]).mapped("physical_location_id")
        stop = self.run_id.stop_ids.filtered(
            lambda item: item.state == "pending" and item.physical_location_id not in occupied
        ).sorted("sequence")[:1]
        if not stop:
            return self.env["pos.initial.inventory.task"]
        location = stop.physical_location_id
        if not location.active or location.company_id != self.company_id or location.stock_location_id != self.stock_location_id:
            raise UserError(_("El siguiente anaquel ya no pertenece a esta ubicación interna o está archivado. Solicita al administrador revisar el recorrido."))
        task = self.env["pos.initial.inventory.task"].sudo().create({
            "session_id": self.id, "physical_location_id": stop.physical_location_id.id,
            "sequence": stop.sequence, "state": "active", "started_at": fields.Datetime.now(),
            "run_stop_id": stop.id,
        })
        stop.sudo().write({"state": "active", "task_id": task.id})
        self._log_event("task_assigned", task=task, payload={"location": stop.physical_location_id.name, "run_id": self.run_id.id})
        return task

    def claim_next_location(self, token):
        self.ensure_one()
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token, allow_paused=False)
        if self.run_id:
            self._claim_next_task()
        return self._payload(include_token=True)

    def get_shared_status(self, token):
        self.ensure_one()
        self._assert_token(token)
        return self._payload(include_token=True)

    @api.model
    def get_active_for_current_user(self, token=False):
        session = self.sudo().search([
            ("company_id", "=", self.env.company.id),
            ("user_id", "=", self.env.user.id),
            ("state", "in", ["active", "paused"]),
        ], limit=1)
        if session and session._requires_authorization_pin():
            if not token:
                return False
            try:
                session._assert_token(token)
            except AccessError:
                return False
        return session._payload(include_token=True) if session else False

    @api.model
    def resume_with_pin(self, pin, cyclic_pin=False, initial_pin=False):
        self._check_capture_access()
        user = self.env["res.users"].verify_inventory_count_pin(pin)
        if not user:
            raise AccessError(_("El PIN de inventario no es válido."))
        session = self.sudo().search([
            ("company_id", "=", self.env.company.id),
            ("user_id", "=", user.id),
            ("state", "in", ["active", "paused", "incomplete"]),
        ], limit=1)
        if not session:
            raise UserError(_("No hay una sesión abierta para ese PIN."))
        session.company_id._check_inventory_authorization_pin(
            session.inventory_type, cyclic_pin if session.inventory_type == "cyclic" else initial_pin
        )
        session.stock_location_id._lock_inventory_coordination()
        session.sudo().write({
            "access_token": secrets.token_urlsafe(32),
            "cyclic_pin_authorized": session.inventory_type == "cyclic",
            "initial_pin_authorized": session.inventory_type == "initial",
            "state": "active",
            "ended_at": False,
        })
        if session.current_task_id and session.current_task_id.state == "incomplete":
            session.current_task_id.sudo().write({"state": "active"})
        if session.run_id:
            session._claim_next_task()
        session._log_event("session_resume_access")
        return session._payload(include_token=True)

    def pause_session(self, token):
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token, allow_paused=False)
        self.sudo().write({"state": "paused"})
        self._log_event("session_pause")
        return self._payload(include_token=True)

    def resume_session(self, token):
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token)
        if self.state != "paused":
            raise UserError(_("Sólo se puede reanudar una sesión pausada."))
        self.sudo().write({"state": "active"})
        if self.run_id:
            self._claim_next_task()
        self._log_event("session_resume")
        return self._payload(include_token=True)

    def close_session(self, token):
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token)
        open_lines = self.line_ids.filtered(
            lambda line: line.active_revision and line.state not in FINAL_LINE_STATES
        )
        all_tasks_done = (not self.current_task_id if self.run_id else
                          (bool(self.task_ids) or self.exception_only) and all(task.state == "done" for task in self.task_ids))
        state = "closed" if all_tasks_done and not open_lines else "incomplete"
        if state == "incomplete" and self.current_task_id:
            self.current_task_id.sudo().write({"state": "incomplete"})
        self.sudo().write({"state": state, "ended_at": fields.Datetime.now()})
        self._log_event("session_close", payload={"result": state})
        return self._payload(include_token=False)

    def finish_current_task(self, token, expected_task_id=False):
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token, allow_paused=False)
        task = self.current_task_id
        if expected_task_id and task.id != int(expected_task_id):
            return {"needs_resolution": False, "already_finished": True, "session": self._payload(include_token=True)}
        if not task:
            raise UserError(_("No hay una ubicación activa."))
        if task.line_ids.filtered(lambda line: line.active_revision and line.state not in FINAL_LINE_STATES):
            raise UserError(_("Completa los conteos pendientes de este anaquel antes de terminar la ubicación."))
        task._sync_expected_products()
        pending = task.missing_product_ids.filtered(lambda item: item.state in ("pending", "waiting_count"))
        if pending:
            return {
                "needs_resolution": True,
                "missing": [item._payload() for item in pending],
                "session": self._payload(include_token=True),
            }
        was_correction = task == self.correction_task_id
        was_exception = task == self.exception_task_id
        task.sudo().write({"state": "done", "ended_at": fields.Datetime.now()})
        if was_correction:
            self.sudo().write({"correction_task_id": False})
        if was_exception:
            self.sudo().write({"exception_task_id": False})
        task.physical_location_id.sudo().write({"last_counted_at": fields.Datetime.now()})
        if task.run_stop_id:
            task.run_stop_id.sudo().write({"state": "done"})
            if all(stop.state == "done" for stop in self.run_id.stop_ids):
                self.run_id.sudo().write({"state": "done", "ended_at": fields.Datetime.now()})
            self._claim_next_task()
        elif not was_exception:
            next_task = self.task_ids.filtered(lambda item: item.state in ("pending", "incomplete")).sorted("sequence")[:1]
            if next_task:
                next_task.sudo().write({"state": "active", "started_at": next_task.started_at or fields.Datetime.now()})
        self._log_event("task_finish", task=task, payload={"location": task.physical_location_id.name})
        return {"needs_resolution": False, "session": self._payload(include_token=True)}

    def _payload(self, include_token=False):
        self.ensure_one()
        tasks = self.task_ids.sorted("sequence")
        current = self.current_task_id
        next_task = tasks.filtered(lambda task: task.state == "pending")[:1]
        occupied = []
        shared_tasks = False
        if self.run_id:
            stops = self.run_id.stop_ids.sorted("sequence")
            shared_tasks = [stop._payload() for stop in stops]
            other_reservations = self.env["pos.inventory.route.stop"].sudo().search([
                ("state", "=", "active"), ("company_id", "=", self.company_id.id),
                ("run_id.stock_location_id", "=", self.stock_location_id.id),
                ("task_id.session_id", "!=", self.id),
            ])
            occupied = [stop._payload() for stop in other_reservations]
            reserved_locations = other_reservations.mapped("physical_location_id")
            next_stop = stops.filtered(lambda stop: stop.state == "pending" and stop.physical_location_id not in reserved_locations)[:1]
            next_task_payload = next_stop._payload() if next_stop else False
            notice = (_("Estás en %s.", current.physical_location_id.name) if current else
                      (_("Ruta terminada entre todos los inventaristas.") if self.run_id.state == "done" else
                       (_("Hay anaqueles disponibles. Consulta disponibilidad para tomar el siguiente.") if next_stop else
                        _("No hay anaqueles disponibles. Otros inventaristas conservan ubicaciones reservadas."))))
        else:
            next_task_payload = next_task._payload() if next_task else False
            notice = _("Estás en %s.", current.physical_location_id.name) if current else _("Ruta terminada.")
        previous = self._previous_employee_task() if not self.correction_task_id else self.env["pos.initial.inventory.task"]
        reserved = self.task_ids.filtered(
            lambda task: task != current and task.state in ("active", "incomplete")
        )[:1] if self.correction_task_id else self.env["pos.initial.inventory.task"]
        payload = {
            "id": self.id,
            "name": self.name,
            "state": self.state,
            "zone_name": self.zone_name,
            "route_name": self.route_id.name or False,
            "run_id": self.run_id.id or False,
            "route_complete": self.run_id.state == "done" if self.run_id else not bool(current or next_task),
            "allocation_notice": notice,
            "occupied_locations": occupied,
            "inventory_type": self.inventory_type,
            "user_name": self.user_id.name,
            "started_at": fields.Datetime.to_string(self.started_at),
            "duration_minutes": self.duration_minutes,
            "line_count": self.line_count,
            "confirmed_count": self.confirmed_count,
            "task_count": self.task_count,
            "completed_task_count": self.completed_task_count,
            "progress_percent": self.progress_percent,
            "current_task": current._payload() if current else False,
            "is_correcting": bool(self.correction_task_id),
            "previous_employee_task": previous._payload() if previous else False,
            "reserved_task": reserved._payload() if reserved else False,
            "next_task": next_task_payload,
            "tasks": shared_tasks if shared_tasks is not False else [task._payload() for task in tasks],
        }
        if include_token:
            # El token sólo se devuelve al operador que ya superó la validación
            # del PIN.  El campo está protegido para evitar que aparezca en
            # vistas administrativas, por lo que esta lectura debe ejecutarse
            # con sudo cuando el flujo se usa desde un responsable de Inventario.
            payload["token"] = self.sudo().access_token
        return payload

    def _log_event(
        self, event_type, task=False, line=False, product=False, request_key=False, payload=None
    ):
        self.ensure_one()
        return self.env["pos.initial.inventory.event"].sudo().create({
            "session_id": self.id,
            "task_id": task.id if task else False,
            "line_id": line.id if line else False,
            "product_id": product.id if product else (line.product_id.id if line else False),
            "user_id": self.user_id.id,
            "event_type": event_type,
            "request_key": request_key or False,
            "payload_json": json.dumps(payload or {}, ensure_ascii=False, sort_keys=True),
        })

    def relocate_products(
        self,
        token,
        product_ids,
        physical_location_id,
        request_key,
        replace_existing=False,
        category_id=False,
    ):
        self.stock_location_id._lock_inventory_coordination()
        self._assert_token(token, allow_paused=False)
        duplicate = self.env["pos.initial.inventory.event"].sudo().search([
            ("request_key", "=", request_key), ("session_id", "=", self.id)
        ], limit=1)
        if duplicate:
            return json.loads(duplicate.payload_json or "{}")
        location = self.env["pos.inventory.physical.location"].sudo().browse(
            int(physical_location_id or 0)
        ).exists()
        if (not location or not location.active or location.company_id != self.company_id
                or location.stock_location_id != self.stock_location_id):
            raise ValidationError(_("Selecciona una ubicación física válida."))
        products = self.env["product.product"].sudo().browse(product_ids).exists()
        if any(product.company_id and product.company_id != self.company_id for product in products):
            raise ValidationError(_("Los productos deben ser compartidos o pertenecer a la compañía de la sesión."))
        if category_id:
            products |= self.env["product.product"].sudo().search([
                ("active", "=", True), ("categ_id", "child_of", int(category_id)),
                ("company_id", "in", [False, self.company_id.id]),
            ])
        if not products:
            raise ValidationError(_("Agrega al menos un producto para reubicar."))
        location_model = self.env["pos.inventory.product.location"].sudo()
        for product in products:
            existing = location_model.search([
                ("product_id", "=", product.id), ("active", "=", True)
            ])
            target = existing.filtered(lambda item: item.physical_location_id == location)
            if replace_existing:
                existing.filtered(lambda item: item.physical_location_id != location).write({"active": False})
            if target:
                target[:1].write({"active": True, "is_primary": True})
            else:
                location_model.create({
                    "product_id": product.id,
                    "physical_location_id": location.id,
                    "is_primary": True,
                })
        result = {"count": len(products), "location": location.name}
        self._log_event(
            "relocation",
            task=self.current_task_id,
            request_key=request_key,
            payload={**result, "product_ids": products.ids, "replace_existing": bool(replace_existing)},
        )
        return result


class PosInitialInventoryTask(models.Model):
    _name = "pos.initial.inventory.task"
    _description = "Tarea de ubicación de inventario"
    _order = "session_id, sequence, id"

    session_id = fields.Many2one(
        "pos.initial.inventory.session", required=True, readonly=True, ondelete="cascade", index=True
    )
    physical_location_id = fields.Many2one(
        "pos.inventory.physical.location", required=True, readonly=True, ondelete="restrict", index=True
    )
    sequence = fields.Integer(required=True, default=10, readonly=True)
    run_stop_id = fields.Many2one("pos.inventory.route.stop", readonly=True, ondelete="restrict", index=True)
    state = fields.Selection(
        [
            ("pending", "Pendiente"),
            ("active", "En proceso"),
            ("incomplete", "Incompleta"),
            ("done", "Terminada"),
        ],
        default="pending",
        required=True,
        readonly=True,
    )
    started_at = fields.Datetime(readonly=True)
    ended_at = fields.Datetime(readonly=True)
    line_ids = fields.One2many("pos.initial.inventory.line", "task_id", readonly=True)
    missing_product_ids = fields.One2many("pos.initial.inventory.missing", "task_id", readonly=True)
    expected_count = fields.Integer(compute="_compute_progress")
    scanned_count = fields.Integer(compute="_compute_progress")
    pending_resolution_count = fields.Integer(compute="_compute_progress")
    progress_percent = fields.Float(compute="_compute_progress")
    risk_score = fields.Float(related="physical_location_id.risk_score", readonly=True)

    _sql_constraints = [
        ("task_location_unique", "unique(session_id, physical_location_id)", "La ubicación ya está en la ruta."),
        ("task_run_stop_unique", "unique(run_stop_id)", "El anaquel de esta vuelta ya tiene una tarea asignada."),
    ]

    @api.depends(
        "line_ids.state", "missing_product_ids.state", "physical_location_id.product_location_ids.active",
        "kind", "exception_product_ids"
    )
    def _compute_progress(self):
        location_model = self.env["pos.inventory.product.location"].sudo()
        for task in self:
            expected_products = task._expected_products()
            scanned_products = task.line_ids.filtered(
                lambda line: line.state in FINAL_LINE_STATES
            ).mapped("product_id")
            task.expected_count = len(expected_products)
            task.scanned_count = len(expected_products & scanned_products)
            task.pending_resolution_count = len(
                task.missing_product_ids.filtered(lambda item: item.state in ("pending", "waiting_count"))
            )
            task.progress_percent = (
                100.0 * task.scanned_count / task.expected_count if task.expected_count else 100.0
            )

    def _sync_expected_products(self):
        self.ensure_one()
        expected_products = self._expected_products()
        current_products = self.line_ids.filtered(
            lambda line: line.state in FINAL_LINE_STATES
        ).mapped("product_id")
        missing_model = self.env["pos.initial.inventory.missing"].sudo()
        for product in expected_products:
            missing = missing_model.search([
                ("task_id", "=", self.id), ("product_id", "=", product.id)
            ], limit=1)
            if product in current_products:
                if missing and missing.state != "resolved":
                    missing.write({
                        "state": "resolved",
                        "resolution": "counted_elsewhere",
                        "resolved_at": fields.Datetime.now(),
                        "resolved_by": self.session_id.user_id.id,
                    })
                continue
            if missing and missing.resolution == "counted_elsewhere":
                missing.write({"state": "pending", "resolution": False, "resolved_at": False, "resolved_by": False})
            if not missing:
                missing_model.create({"task_id": self.id, "product_id": product.id})

    def _payload(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.physical_location_id.name,
            "physical_location_id": self.physical_location_id.id,
            "stock_location_name": self.physical_location_id.stock_location_id.complete_name,
            "sequence": self.sequence,
            "state": self.state,
            "expected_count": self.expected_count,
            "scanned_count": self.scanned_count,
            "pending_resolution_count": self.pending_resolution_count,
            "progress_percent": self.progress_percent,
        }


class PosInitialInventoryLine(models.Model):
    _name = "pos.initial.inventory.line"
    _description = "Conteo de producto en inventario"
    _order = "write_date desc, id desc"

    session_id = fields.Many2one(
        "pos.initial.inventory.session", required=True, readonly=True, ondelete="cascade", index=True
    )
    task_id = fields.Many2one(
        "pos.initial.inventory.task", readonly=True, ondelete="restrict", index=True
    )
    physical_location_id = fields.Many2one(related="task_id.physical_location_id", store=True, readonly=True)
    product_id = fields.Many2one(
        "product.product", required=True, readonly=True, ondelete="restrict", index=True
    )
    product_name = fields.Char(string="Producto", related="product_id.display_name", readonly=True)
    default_code = fields.Char(related="product_id.default_code", readonly=True)
    barcode = fields.Char(related="product_id.barcode", readonly=True)
    revision = fields.Integer(default=1, required=True, readonly=True)
    active_revision = fields.Boolean(default=True, readonly=True, index=True)
    correction_of_id = fields.Many2one("pos.initial.inventory.line", readonly=True, ondelete="restrict")
    correction_mode = fields.Selection(
        [("original", "Conteo original"), ("replace", "Reconteo total"), ("add", "Suma por hallazgo")],
        default="original",
        required=True,
        readonly=True,
    )
    count_method = fields.Selection(
        [("direct", "Directo"), ("package", "Presentación o caja"), ("scale", "Báscula")],
        default="direct",
        readonly=True,
    )
    package_equivalence = fields.Float(readonly=True)
    bodega_packages = fields.Float(readonly=True)
    bodega_loose = fields.Float(readonly=True)
    mostrador_packages = fields.Float(readonly=True)
    mostrador_loose = fields.Float(readonly=True)
    bodega_quantity = fields.Float(string="Cantidad Bodega", readonly=True)
    mostrador_quantity = fields.Float(string="Cantidad Mostrador", readonly=True)
    physical_quantity = fields.Float(string="Total físico capturado", readonly=True)
    expected_quantity = fields.Float(string="Existencia al contar", readonly=True, groups="stock.group_stock_manager")
    movement_delta = fields.Float(string="Movimientos posteriores", readonly=True, groups="stock.group_stock_manager")
    adjusted_expected_quantity = fields.Float(
        string="Existencia esperada al confirmar", readonly=True, groups="stock.group_stock_manager"
    )
    applied_quantity = fields.Float(string="Cantidad aplicada", readonly=True, groups="stock.group_stock_manager")
    difference_quantity = fields.Float(string="Diferencia", readonly=True, groups="stock.group_stock_manager")
    movement_line_ids = fields.Many2many(
        "stock.move.line",
        "pos_initial_inventory_line_move_rel",
        "inventory_line_id",
        "move_line_id",
        string="Movimientos entre conteo y confirmación",
        readonly=True,
        groups="stock.group_stock_manager",
    )
    movement_summary = fields.Text(readonly=True, groups="stock.group_stock_manager")
    post_inventory_movement_count = fields.Integer(
        compute="_compute_post_inventory_movement_count", groups="stock.group_stock_manager"
    )
    first_count = fields.Float(readonly=True)
    first_bodega_quantity = fields.Float(readonly=True)
    first_mostrador_quantity = fields.Float(readonly=True)
    recount_quantity = fields.Float(readonly=True)
    recount_bodega_quantity = fields.Float(readonly=True)
    recount_mostrador_quantity = fields.Float(readonly=True)
    final_quantity = fields.Float(readonly=True)
    first_counted_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    recounted_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    final_confirmed_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    incidence_type = fields.Selection(INCIDENT_TYPES, default="none", readonly=True)
    comments = fields.Text(readonly=True)
    observed_price = fields.Float(string="Precio observado", readonly=True)
    official_price = fields.Float(string="Precio Odoo al contar", readonly=True)
    price_difference = fields.Float(string="Diferencia de precio", readonly=True)
    was_recounted = fields.Boolean(readonly=True)
    was_inconsistent = fields.Boolean(readonly=True)
    review_required = fields.Boolean(readonly=True, index=True)
    review_reason = fields.Text(readonly=True)
    state = fields.Selection(
        [
            ("draft", "Pendiente"),
            ("recount", "Reconteo requerido"),
            ("final", "Cantidad final requerida"),
            ("confirmed", "Confirmado"),
            ("applied", "Aplicado"),
            ("review", "Revisión"),
        ],
        default="draft",
        readonly=True,
        index=True,
    )
    counted_at = fields.Datetime(readonly=True)
    recounted_at = fields.Datetime(readonly=True)
    final_confirmed_at = fields.Datetime(readonly=True)
    applied_at = fields.Datetime(readonly=True)
    applied_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    first_movement_cutoff_id = fields.Integer(readonly=True)
    movement_cutoff_id = fields.Integer(readonly=True)
    movement_cutoff_timestamp = fields.Float(readonly=True, digits=(20, 6))

    _sql_constraints = [
        (
            "inventory_line_revision_unique",
            "unique(session_id, product_id, revision)",
            "La revisión del conteo ya existe.",
        ),
    ]

    def init(self):
        # La versión anterior impedía revisiones porque sólo admitía un conteo por
        # producto y sesión. Se retira de forma explícita durante la actualización.
        self.env.cr.execute(
            "ALTER TABLE pos_initial_inventory_line "
            "DROP CONSTRAINT IF EXISTS initial_inventory_line_unique"
        )

    @api.depends("product_id", "applied_at", "session_id.stock_location_id")
    def _compute_post_inventory_movement_count(self):
        move_line_model = self.env["stock.move.line"].sudo()
        for line in self:
            if not line.applied_at:
                line.post_inventory_movement_count = 0
                continue
            location_ids = self.env["stock.location"].sudo().search([
                ("id", "child_of", line.session_id.stock_location_id.id)
            ]).ids
            line.post_inventory_movement_count = move_line_model.search_count([
                ("product_id", "=", line.product_id.id),
                ("state", "=", "done"),
                ("move_id.is_inventory", "=", False),
                ("date", ">", line.applied_at),
                "|",
                ("location_id", "in", location_ids),
                ("location_dest_id", "in", location_ids),
            ])

    @api.model
    def get_inventory_lines(self, session_id, token, query="", limit=200):
        session = self.env["pos.initial.inventory.session"].sudo().browse(session_id).exists()
        if not session:
            return []
        session._assert_token(token)
        domain = [("session_id", "=", session.id), ("active_revision", "=", True)]
        if query:
            domain = expression.AND([
                domain,
                expression.OR([
                    [("product_name", "ilike", query)],
                    [("default_code", "ilike", query)],
                    [("barcode", "ilike", query)],
                ]),
            ])
        return [record._payload() for record in self.sudo().search(
            domain, limit=limit, order="write_date desc"
        )]

    @api.model
    def _inventory_kit_exclusion_domain(self, company):
        if "mrp.bom" not in self.env:
            return []
        kit_boms = self.env["mrp.bom"].sudo().search([
            ("type", "=", "phantom"),
            ("active", "=", True),
            ("company_id", "in", [False, company.id]),
        ])
        template_ids = kit_boms.filtered(lambda bom: not bom.product_id).product_tmpl_id.ids
        return [
            ("id", "not in", kit_boms.product_id.ids),
            ("product_tmpl_id", "not in", template_ids),
        ]

    @api.model
    def _assert_inventory_product_is_not_kit(self, product, company):
        if "mrp.bom" not in self.env:
            return
        kit = self.env["mrp.bom"].sudo().search_count([
            ("type", "=", "phantom"),
            ("active", "=", True),
            ("company_id", "in", [False, company.id]),
            ("product_tmpl_id", "=", product.product_tmpl_id.id),
            "|", ("product_id", "=", False), ("product_id", "=", product.id),
        ])
        if kit:
            raise UserError(_(
                "Los kits no se cuentan directamente. Cuenta sus componentes "
                "por separado desde este inventario."
            ))

    @api.model
    def search_products_for_inventory(self, session_id, token, query="", limit=80, exception_picker=False):
        session = self.env["pos.initial.inventory.session"].sudo().browse(session_id).exists()
        if not session:
            return []
        session._assert_token(token)
        limit = max(1, min(int(limit), 200))
        domain = [("active", "=", True), ("type", "=", "product"),
                  ("company_id", "in", [False, session.company_id.id])]
        domain += self._inventory_kit_exclusion_domain(session.company_id)
        task = session.current_task_id
        if exception_picker:
            domain.append(("tracking", "=", "none"))
        if task.kind == "products_exception" and not exception_picker:
            domain.append(("id", "in", task.exception_product_ids.ids))
        product_model = self.env["product.product"].sudo()
        if query:
            search_parts = [
                [("name", "ilike", query)],
                [("default_code", "ilike", query)],
                [("barcode", "ilike", query)],
            ]
            if "barcode_ids" in product_model._fields:
                search_parts.append([("barcode_ids.name", "ilike", query)])
            domain = expression.AND([domain, expression.OR(search_parts)])
        products = product_model
        if query:
            exact = [[("barcode", "=", query)], [("default_code", "=", query)]]
            if "barcode_ids" in product_model._fields:
                exact.append([("barcode_ids.name", "=", query)])
            products = product_model.search(expression.AND([domain, expression.OR(exact)]), limit=limit, order="name,id")
        current_location = task.physical_location_id
        if current_location and len(products) < limit:
            habitual_ids = self.env["pos.inventory.product.location"].sudo().search([
                ("physical_location_id", "=", current_location.id), ("active", "=", True),
            ]).product_id.ids
            products |= product_model.search(domain + [("id", "in", habitual_ids), ("id", "not in", products.ids)],
                                             limit=limit - len(products), order="name,id")
        if len(products) < limit:
            products |= product_model.search(domain + [("id", "not in", products.ids)], limit=limit - len(products), order="name,id")
        count_states = {}
        if not exception_picker and products:
            active_lines = self.sudo().search([
                ("session_id", "=", session.id),
                ("product_id", "in", products.ids),
                ("active_revision", "=", True),
            ])
            count_states = {line.product_id.id: line.state for line in active_lines}
        result = []
        for product in products:
            location_links = product.inventory_physical_location_ids.filtered(
                lambda link: link.active and link.physical_location_id.active
                and link.physical_location_id.company_id == session.company_id
                and link.physical_location_id.stock_location_id == session.stock_location_id
            )
            barcodes = [product.barcode] if product.barcode else []
            if "barcode_ids" in product._fields:
                barcodes += product.barcode_ids.mapped("name")
            result.append({
                "id": product.id,
                "inventory_count_state": count_states.get(product.id, False),
                "name": product.display_name,
                "default_code": product.default_code or "",
                "barcode": product.barcode or "",
                "barcodes": list(dict.fromkeys(filter(None, barcodes))),
                "list_price": product.lst_price,
                "count_method": product.inventory_count_method,
                "package_equivalence": product.inventory_package_equivalence,
                "location_names": location_links.mapped("physical_location_id.name"),
                "expected_here": bool(
                    current_location and current_location in location_links.mapped("physical_location_id")
                ),
                "has_location": bool(location_links),
            })
        return result

    @api.model
    def capture_from_inventory(self, session_id, token, payload):
        session = self.env["pos.initial.inventory.session"].sudo().browse(session_id).exists()
        if not session:
            raise UserError(_("La sesión de inventario ya no existe."))
        session.stock_location_id._lock_inventory_coordination()
        session._assert_token(token, allow_paused=False)
        # Serialize confirmations so concurrent retries observe the committed event.
        self.env.cr.execute("SELECT id FROM pos_initial_inventory_session WHERE id = %s FOR UPDATE", [session.id])
        session.invalidate_recordset()
        request_key = (payload.get("request_key") or "").strip()
        if not request_key:
            raise ValidationError(_("No se recibió el identificador de la confirmación."))
        duplicate = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", session.id), ("request_key", "=", request_key)
        ], limit=1)
        if duplicate:
            if duplicate.line_id:
                return duplicate.line_id._payload()
            raise UserError(_("La confirmación ya fue procesada."))
        task = session.current_task_id
        if not task or task.id != int(payload.get("task_id") or 0):
            raise UserError(_("La ubicación activa cambió. Actualiza la pantalla antes de continuar."))
        product = self.env["product.product"].sudo().browse(
            int(payload.get("product_id") or 0)
        ).exists()
        if not product:
            raise ValidationError(_("El producto seleccionado ya no existe."))
        if not product.active or product.type != "product" or (product.company_id and product.company_id != session.company_id):
            raise ValidationError(_("El producto no está disponible para esta compañía."))
        self._assert_inventory_product_is_not_kit(product, session.company_id)
        if task.kind == "products_exception" and product not in task.exception_product_ids:
            raise ValidationError(_("Este producto no pertenece a la excepción seleccionada."))
        if product.tracking != "none":
            raise UserError(_("Los productos con lote o serie deben contarse desde su flujo especializado."))
        quantities = self._capture_quantities(product, payload)
        now = fields.Datetime.now()
        expected = self._expected_quantity(session, product)
        incident = payload.get("incidence_type") or "none"
        if incident not in dict(INCIDENT_TYPES):
            incident = "other"
        current_location = task.physical_location_id
        habitual_links = product.inventory_physical_location_ids.filtered(
            lambda link: link.active and link.physical_location_id.active
            and link.physical_location_id.company_id == session.company_id
            and link.physical_location_id.stock_location_id == session.stock_location_id
        )
        habitual_locations = habitual_links.mapped("physical_location_id")
        location_decision = payload.get("location_decision")
        if location_decision and location_decision not in ("keep", "relocate"):
            raise ValidationError(_("Selecciona conservar la ubicación habitual o reubicar al estante actual."))
        location_conflict = current_location and habitual_locations and current_location not in habitual_locations
        if location_conflict and not location_decision:
            raise ValidationError(_("El producto tiene otra ubicación habitual. Selecciónalo de nuevo y elige conservarla o reubicarlo."))
        if location_conflict and location_decision != "relocate" and incident == "none":
            incident = "misplaced"
        observed_price = float(payload.get("observed_price") or 0.0)
        common_values = {
            "bodega_packages": quantities["bodega_packages"],
            "bodega_loose": quantities["bodega_loose"],
            "mostrador_packages": quantities["mostrador_packages"],
            "mostrador_loose": quantities["mostrador_loose"],
            "bodega_quantity": quantities["bodega"],
            "mostrador_quantity": quantities["mostrador"],
            "physical_quantity": quantities["physical"],
            "incidence_type": incident,
            "comments": payload.get("comments") or "",
            "observed_price": observed_price,
            "official_price": product.lst_price,
            "price_difference": observed_price - product.lst_price if observed_price else 0.0,
            "count_method": product.inventory_count_method,
            "package_equivalence": product.inventory_package_equivalence,
        }
        line = self.sudo().search([
            ("session_id", "=", session.id),
            ("product_id", "=", product.id),
            ("active_revision", "=", True),
        ], limit=1, order="revision desc")
        correction_mode = payload.get("correction_mode")
        if line and line.state in FINAL_LINE_STATES:
            if correction_mode not in ("replace", "add"):
                raise UserError(_("El producto ya fue confirmado. Elige recontar el total o sumar el hallazgo."))
            line.sudo().write({"active_revision": False})
            target = quantities["physical"]
            if correction_mode == "add":
                target = expected + quantities["physical"]
            line = self.sudo().create({
                **common_values,
                "session_id": session.id,
                "task_id": task.id,
                "product_id": product.id,
                "revision": line.revision + 1,
                "correction_of_id": line.id,
                "correction_mode": correction_mode,
                "expected_quantity": expected,
                "first_count": quantities["physical"],
                "first_bodega_quantity": quantities["bodega"],
                "first_mostrador_quantity": quantities["mostrador"],
                "first_counted_by": session.user_id.id,
                "counted_at": now,
                "first_movement_cutoff_id": self._latest_move_line_id(product),
                "final_quantity": target,
                "final_confirmed_by": session.user_id.id,
                "final_confirmed_at": now,
                "state": "confirmed",
                "movement_cutoff_id": self._latest_move_line_id(product),
                "movement_cutoff_timestamp": (datetime.utcnow() - datetime(1970, 1, 1)).total_seconds(),
            })
            line._apply_confirmed_quantity()
            event_type = "count_correction_add" if correction_mode == "add" else "count_correction_replace"
        elif not line:
            values = {
                **common_values,
                "session_id": session.id,
                "task_id": task.id,
                "product_id": product.id,
                "revision": 1,
                "expected_quantity": expected,
                "first_count": quantities["physical"],
                "first_bodega_quantity": quantities["bodega"],
                "first_mostrador_quantity": quantities["mostrador"],
                "first_counted_by": session.user_id.id,
                "counted_at": now,
                "first_movement_cutoff_id": self._latest_move_line_id(product),
                "movement_cutoff_id": self._latest_move_line_id(product),
                "movement_cutoff_timestamp": (datetime.utcnow() - datetime(1970, 1, 1)).total_seconds(),
            }
            if session.inventory_type == "cyclic" and float_compare(
                quantities["physical"], expected, precision_rounding=product.uom_id.rounding
            ):
                values["state"] = "recount"
            else:
                values.update({
                    "state": "confirmed",
                    "final_quantity": quantities["physical"],
                    "final_confirmed_by": session.user_id.id,
                    "final_confirmed_at": now,
                })
            line = self.sudo().create(values)
            if line.state == "confirmed":
                line._apply_confirmed_quantity()
            event_type = "first_count"
        elif line.state == "recount":
            values = {
                **common_values,
                "recount_quantity": quantities["physical"],
                "recount_bodega_quantity": quantities["bodega"],
                "recount_mostrador_quantity": quantities["mostrador"],
                "recounted_by": session.user_id.id,
                "recounted_at": now,
                "movement_cutoff_id": self._latest_move_line_id(product),
                "movement_cutoff_timestamp": (datetime.utcnow() - datetime(1970, 1, 1)).total_seconds(),
                "was_recounted": True,
            }
            if not float_compare(
                quantities["physical"], line.first_count, precision_rounding=product.uom_id.rounding
            ):
                values.update({
                    "state": "confirmed",
                    "final_quantity": quantities["physical"],
                    "final_confirmed_by": session.user_id.id,
                    "final_confirmed_at": now,
                })
            else:
                values.update({"state": "final", "was_inconsistent": True})
            line.sudo().write(values)
            if line.state == "confirmed":
                line._apply_confirmed_quantity()
            event_type = "recount"
        elif line.state == "final":
            line.sudo().write({
                **common_values,
                "movement_cutoff_id": self._latest_move_line_id(product),
                "movement_cutoff_timestamp": (datetime.utcnow() - datetime(1970, 1, 1)).total_seconds(),
                "final_quantity": quantities["physical"],
                "final_confirmed_by": session.user_id.id,
                "final_confirmed_at": now,
                "state": "confirmed",
                "was_inconsistent": True,
            })
            line._apply_confirmed_quantity()
            event_type = "final_confirmation"
        else:
            raise UserError(_("El conteo no admite otra captura en su estado actual."))
        if current_location and location_decision != "keep":
            if location_decision == "relocate":
                habitual_links.filtered(lambda link: link.physical_location_id != current_location).write({"active": False})
            self._assign_habitual_location(product, current_location)
        session._log_event(
            event_type,
            task=task,
            line=line,
            request_key=request_key,
            payload={"state": line.state, "physical_quantity": quantities["physical"],
                     "location_decision": location_decision or False,
                     "previous_location_ids": habitual_locations.ids,
                     "counted_location_id": current_location.id or False},
        )
        task._sync_expected_products()
        return line._payload()

    @api.model
    def _assign_habitual_location(self, product, physical_location):
        if not physical_location:
            return
        links = product.inventory_physical_location_ids.filtered("active")
        if physical_location in links.mapped("physical_location_id"):
            return
        archived = self.env["pos.inventory.product.location"].sudo().with_context(active_test=False).search([
            ("product_id", "=", product.id), ("physical_location_id", "=", physical_location.id),
        ], limit=1)
        if archived:
            archived.write({"active": True, "is_primary": not bool(links)})
            return
        self.env["pos.inventory.product.location"].sudo().create({
            "product_id": product.id,
            "physical_location_id": physical_location.id,
            "is_primary": not bool(links),
        })

    @api.model
    def _capture_quantities(self, product, payload):
        def number(name):
            try:
                value = float(payload.get(name) or 0.0)
            except (TypeError, ValueError):
                raise ValidationError(_("Las cantidades deben ser numéricas."))
            if value < 0:
                raise ValidationError(_("Las cantidades no pueden ser negativas."))
            return value

        if product.inventory_count_method == "package":
            equivalence = product.inventory_package_equivalence
            if equivalence <= 0:
                raise ValidationError(_("Configura una equivalencia válida para el producto."))
            bodega_packages = number("bodega_packages")
            bodega_loose = number("bodega_loose")
            mostrador_packages = number("mostrador_packages")
            mostrador_loose = number("mostrador_loose")
            bodega = bodega_packages * equivalence + bodega_loose
            mostrador = mostrador_packages * equivalence + mostrador_loose
        else:
            bodega_packages = bodega_loose = mostrador_packages = mostrador_loose = 0.0
            bodega = number("bodega")
            mostrador = number("mostrador")
        return {
            "bodega_packages": bodega_packages,
            "bodega_loose": bodega_loose,
            "mostrador_packages": mostrador_packages,
            "mostrador_loose": mostrador_loose,
            "bodega": bodega,
            "mostrador": mostrador,
            "physical": bodega + mostrador,
        }

    @api.model
    def _latest_move_line_id(self, product):
        line = self.env["stock.move.line"].sudo().search(
            [("product_id", "=", product.id)], order="id desc", limit=1
        )
        return line.id or 0

    @api.model
    def _expected_quantity(self, session, product):
        quants = self.env["stock.quant"].sudo().search([
            ("product_id", "=", product.id),
            ("location_id", "child_of", session.stock_location_id.id),
        ])
        return sum(quants.mapped("quantity"))

    def _movement_delta_since_count(self):
        self.ensure_one()
        location_ids = self.env["stock.location"].sudo().search([
            ("id", "child_of", self.session_id.stock_location_id.id)
        ]).ids
        cutoff_at = (
            datetime(1970, 1, 1) + timedelta(seconds=self.movement_cutoff_timestamp)
            if self.movement_cutoff_timestamp
            else (self.final_confirmed_at or self.recounted_at or self.counted_at)
        )
        # ORM datetime formatting drops microseconds. Compare in SQL to avoid
        # counting a move completed just before this capture in the same second.
        self.env["stock.move.line"].flush_model(["product_id", "write_date"])
        self.env.cr.execute(
            "SELECT id FROM stock_move_line WHERE product_id = %s AND write_date > %s",
            [self.product_id.id, cutoff_at],
        )
        changed_ids = [row[0] for row in self.env.cr.fetchall()]
        move_lines = self.env["stock.move.line"].sudo().search([
            ("product_id", "=", self.product_id.id),
            ("state", "=", "done"),
            ("move_id.is_inventory", "=", False),
            "|",
            ("id", ">", self.movement_cutoff_id),
            ("id", "in", changed_ids),
            "|",
            ("location_id", "in", location_ids),
            ("location_dest_id", "in", location_ids),
        ])
        reconciliation_ids = set(move_lines.ids)
        # Retain the full first-count-to-confirmation history even when a later
        # physical capture already includes earlier sales or receipts.
        history_lines = self.env["stock.move.line"].sudo().search([
            ("product_id", "=", self.product_id.id),
            ("state", "=", "done"),
            ("move_id.is_inventory", "=", False),
            "|", ("id", ">", self.first_movement_cutoff_id if self.movement_cutoff_timestamp else self.movement_cutoff_id),
            ("write_date", ">", self.counted_at),
            "|", ("location_id", "in", location_ids),
            ("location_dest_id", "in", location_ids),
        ])
        move_lines |= history_lines
        delta = 0.0
        summaries = []
        for move_line in move_lines:
            source_inside = move_line.location_id.id in location_ids
            destination_inside = move_line.location_dest_id.id in location_ids
            if source_inside == destination_inside:
                continue
            quantity = move_line.product_uom_id._compute_quantity(
                move_line.quantity, self.product_id.uom_id
            )
            signed_quantity = quantity if destination_inside else -quantity
            if move_line.id in reconciliation_ids:
                delta += signed_quantity
            summaries.append(
                "%s | %s | %s%g"
                % (
                    fields.Datetime.to_string(move_line.date),
                    move_line.reference or move_line.move_id.reference or _("Movimiento"),
                    "+" if signed_quantity >= 0 else "",
                    signed_quantity,
                )
            )
        return delta, move_lines, "\n".join(summaries)

    def _apply_confirmed_quantity(self):
        self.ensure_one()
        if self.state != "confirmed":
            raise UserError(_("Sólo puede aplicarse un conteo confirmado."))
        self.session_id._check_capture_access()
        product = self.product_id
        location = self.session_id.stock_location_id
        if (self.session_id.company_id not in self.with_user(self.env.uid).env.companies or
                (location.company_id and location.company_id != self.session_id.company_id) or
                (product.company_id and product.company_id != self.session_id.company_id)):
            raise AccessError(_("El conteo debe pertenecer a una compañía autorizada."))
        self._assert_inventory_product_is_not_kit(product, self.session_id.company_id)
        self.env.cr.execute("SELECT pg_advisory_xact_lock(%s, %s)", [product.id, location.id])
        movement_delta, move_lines, summary = self._movement_delta_since_count()
        target = self.final_quantity + movement_delta
        if float_compare(target, 0.0, precision_rounding=product.uom_id.rounding) < 0:
            self.sudo().write({
                "state": "review",
                "review_required": True,
                "review_reason": _("Los movimientos posteriores producirían una existencia negativa."),
                "movement_delta": movement_delta,
                "movement_line_ids": [(6, 0, move_lines.ids)],
                "movement_summary": summary,
            })
            return
        current = self._expected_quantity(self.session_id, product)
        delta = target - current
        root_quant = self.env["stock.quant"].with_context(inventory_mode=True).sudo().search([
            ("product_id", "=", product.id),
            ("location_id", "=", location.id),
            ("lot_id", "=", False),
            ("package_id", "=", False),
            ("owner_id", "=", False),
        ], limit=1)
        if not root_quant:
            root_quant = self.env["stock.quant"].with_context(inventory_mode=True).sudo().create({
                "product_id": product.id,
                "location_id": location.id,
            })
        root_quant.inventory_quantity = root_quant.quantity + delta
        # Only this validated product/location quant is elevated. The caller
        # keeps the Inventory User role and cannot access manager records.
        root_quant.with_user(SUPERUSER_ID).action_apply_inventory()
        expected_at_confirmation = current
        self.sudo().write({
            "state": "applied",
            "movement_delta": movement_delta,
            "adjusted_expected_quantity": expected_at_confirmation,
            "applied_quantity": target,
            "difference_quantity": target - expected_at_confirmation,
            "movement_line_ids": [(6, 0, move_lines.ids)],
            "movement_summary": summary,
            "applied_at": fields.Datetime.now(),
            "applied_by": self.session_id.user_id.id,
        })

    def _payload(self):
        self.ensure_one()
        return {
            "id": self.id,
            "product_id": self.product_id.id,
            "task_id": self.task_id.id,
            "name": self.product_name,
            "default_code": self.default_code or "",
            "barcode": self.barcode or "",
            "revision": self.revision,
            "correction_mode": self.correction_mode,
            "bodega_quantity": self.bodega_quantity,
            "mostrador_quantity": self.mostrador_quantity,
            "physical_quantity": self.physical_quantity,
            "applied_quantity": self.applied_quantity,
            "incidence_type": self.incidence_type,
            "comments": self.comments or "",
            "observed_price": self.observed_price,
            "state": self.state,
            "was_recounted": self.was_recounted,
            "was_inconsistent": self.was_inconsistent,
            "review_reason": self.review_reason or "",
            "first_counted_by": self.first_counted_by.name or "",
            "counted_at": fields.Datetime.to_string(self.counted_at) if self.counted_at else "",
            "physical_location": self.physical_location_id.name,
        }


class PosInitialInventoryMissing(models.Model):
    _name = "pos.initial.inventory.missing"
    _description = "Producto esperado no escaneado"
    _order = "task_id, product_id"

    task_id = fields.Many2one("pos.initial.inventory.task", required=True, readonly=True, ondelete="cascade")
    session_id = fields.Many2one(related="task_id.session_id", store=True, readonly=True, index=True)
    product_id = fields.Many2one("product.product", required=True, readonly=True, ondelete="restrict")
    state = fields.Selection(
        [("pending", "Pendiente"), ("waiting_count", "Volver a contar"), ("resolved", "Resuelto")],
        default="pending",
        required=True,
        readonly=True,
    )
    resolution = fields.Selection(
        [
            ("missing_count", "Faltó contar"),
            ("not_present", "No está físicamente"),
            ("relocated", "Fue reubicado"),
            ("review", "No localizado o revisar"),
            ("counted_elsewhere", "Contado en otra ubicación"),
        ],
        readonly=True,
    )
    comments = fields.Text(readonly=True)
    new_physical_location_id = fields.Many2one("pos.inventory.physical.location", readonly=True)
    resolved_by = fields.Many2one("res.users", readonly=True)
    resolved_at = fields.Datetime(readonly=True)
    review_required = fields.Boolean(readonly=True, index=True)

    _sql_constraints = [
        ("missing_task_product_unique", "unique(task_id, product_id)", "El producto pendiente ya está registrado."),
    ]

    @api.model
    def resolve_missing(
        self, session_id, token, missing_id, resolution, request_key, comments="", new_location_id=False
    ):
        session = self.env["pos.initial.inventory.session"].sudo().browse(session_id).exists()
        if not session:
            raise UserError(_("La sesión ya no existe."))
        session.stock_location_id._lock_inventory_coordination()
        self.env.cr.execute("SELECT id FROM pos_initial_inventory_session WHERE id = %s FOR UPDATE", [session.id])
        session.invalidate_recordset()
        session._assert_token(token, allow_paused=False)
        missing = self.sudo().browse(int(missing_id or 0)).exists()
        if not missing or missing.session_id != session or missing.task_id != session.current_task_id:
            raise AccessError(_("El producto pendiente no pertenece a esta sesión."))
        duplicate = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", session.id), ("request_key", "=", request_key)
        ], limit=1)
        if duplicate:
            return missing._payload()
        if resolution not in ("missing_count", "not_present", "relocated", "review"):
            raise ValidationError(_("Selecciona una resolución válida."))
        values = {
            "resolution": resolution,
            "comments": comments or "",
            "resolved_by": session.user_id.id,
            "resolved_at": fields.Datetime.now(),
        }
        if resolution == "missing_count":
            values.update({"state": "waiting_count", "resolved_at": False})
        elif resolution == "relocated":
            location = self.env["pos.inventory.physical.location"].sudo().browse(
                int(new_location_id or 0)
            ).exists()
            if (not location or not location.active or location.company_id != session.company_id
                    or location.stock_location_id != session.stock_location_id):
                raise ValidationError(_("Indica la nueva ubicación del producto."))
            self.env["pos.initial.inventory.line"]._assign_habitual_location(
                missing.product_id, location
            )
            values.update({
                "state": "resolved",
                "new_physical_location_id": location.id,
                "review_required": True,
            })
        elif resolution == "review":
            values.update({"state": "resolved", "review_required": True})
        else:
            values.update({"state": "resolved"})
            current_line = session.line_ids.filtered(
                lambda line: line.product_id == missing.product_id and line.active_revision
            )[:1]
            if not current_line or current_line.task_id != missing.task_id:
                self.env["pos.initial.inventory.line"].capture_from_inventory(
                    session.id,
                    token,
                    {
                        "task_id": session.current_task_id.id,
                        "product_id": missing.product_id.id,
                        "request_key": "%s-zero" % request_key,
                        "correction_mode": "add" if current_line else False,
                        "bodega": 0,
                        "mostrador": 0,
                        "incidence_type": "not_present",
                        "comments": comments,
                    },
                )
        missing.write(values)
        session._log_event(
            "missing_resolution",
            task=missing.task_id,
            product=missing.product_id,
            request_key=request_key,
            payload={"resolution": resolution, "comments": comments or ""},
        )
        return missing._payload()

    def _payload(self):
        self.ensure_one()
        return {
            "id": self.id,
            "product_id": self.product_id.id,
            "name": self.product_id.display_name,
            "default_code": self.product_id.default_code or "",
            "barcode": self.product_id.barcode or "",
            "state": self.state,
            "resolution": self.resolution or "",
            "comments": self.comments or "",
        }


class PosInitialInventoryEvent(models.Model):
    _name = "pos.initial.inventory.event"
    _description = "Evento inmutable de inventario"
    _order = "occurred_at desc, id desc"

    session_id = fields.Many2one("pos.initial.inventory.session", required=True, readonly=True, ondelete="cascade")
    task_id = fields.Many2one("pos.initial.inventory.task", readonly=True, ondelete="set null")
    line_id = fields.Many2one("pos.initial.inventory.line", readonly=True, ondelete="set null")
    product_id = fields.Many2one("product.product", readonly=True, ondelete="restrict")
    user_id = fields.Many2one("res.users", required=True, readonly=True, ondelete="restrict")
    event_type = fields.Selection(
        [
            ("session_start", "Inicio de sesión"),
            ("task_assigned", "Anaquel asignado"),
            ("exception_start", "Excepción iniciada"),
            ("session_pause", "Pausa"),
            ("session_resume", "Reanudación"),
            ("session_resume_access", "Acceso por PIN"),
            ("session_close", "Cierre de sesión"),
            ("task_finish", "Ubicación terminada"),
            ("task_return", "Regreso a anaquel propio para corregir"),
            ("first_count", "Primer conteo"),
            ("recount", "Segundo conteo"),
            ("final_confirmation", "Cantidad final"),
            ("count_correction_add", "Corrección por suma"),
            ("count_correction_replace", "Corrección por reconteo"),
            ("missing_resolution", "Resolución de faltante"),
            ("unregistered", "Producto no dado de alta"),
            ("relocation", "Reubicación"),
        ],
        required=True,
        readonly=True,
    )
    request_key = fields.Char(readonly=True, copy=False, index=True)
    occurred_at = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    payload_json = fields.Text(readonly=True)

    _sql_constraints = [
        ("event_request_key_unique", "unique(request_key)", "La operación ya fue procesada."),
    ]

    def write(self, vals):
        raise AccessError(_("La bitácora de inventario es inmutable."))

    def unlink(self):
        raise AccessError(_("La bitácora de inventario es inmutable."))


class PosInitialInventoryUnregistered(models.Model):
    _name = "pos.initial.inventory.unregistered"
    _description = "Producto no dado de alta durante inventario"
    _order = "reported_at desc, id desc"

    session_id = fields.Many2one(
        "pos.initial.inventory.session", required=True, readonly=True, ondelete="cascade"
    )
    task_id = fields.Many2one("pos.initial.inventory.task", readonly=True, ondelete="restrict")
    physical_location_id = fields.Many2one(related="task_id.physical_location_id", store=True, readonly=True)
    description = fields.Char(required=True, readonly=True)
    barcode = fields.Char(readonly=True)
    quantity = fields.Float(required=True, readonly=True)
    comments = fields.Text(readonly=True)
    reported_by = fields.Many2one("res.users", required=True, readonly=True, ondelete="restrict")
    reported_at = fields.Datetime(default=fields.Datetime.now, readonly=True)
    state = fields.Selection(
        [("reported", "Reportado"), ("validated", "Producto nuevo validado")],
        default="reported",
        readonly=True,
    )
    validated_product_id = fields.Many2one("product.product", ondelete="restrict")
    validated_by = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    validated_at = fields.Datetime(readonly=True)

    @api.model
    def report_from_inventory(
        self, session_id, token, description, barcode, quantity, comments, request_key
    ):
        session = self.env["pos.initial.inventory.session"].sudo().browse(session_id).exists()
        if not session:
            raise UserError(_("La sesión de inventario ya no existe."))
        session.stock_location_id._lock_inventory_coordination()
        session._assert_token(token, allow_paused=False)
        if not session.current_task_id:
            raise UserError(_("No tienes un anaquel asignado para registrar productos sin alta."))
        duplicate = self.env["pos.initial.inventory.event"].sudo().search([
            ("session_id", "=", session.id), ("request_key", "=", request_key)
        ], limit=1)
        if duplicate:
            return json.loads(duplicate.payload_json or "{}")
        try:
            quantity = float(quantity)
        except (TypeError, ValueError):
            raise ValidationError(_("La cantidad debe ser numérica."))
        if not description or quantity <= 0:
            raise ValidationError(_("Indica una descripción y una cantidad mayor a cero."))
        record = self.sudo().create({
            "session_id": session.id,
            "task_id": session.current_task_id.id,
            "description": description.strip(),
            "barcode": (barcode or "").strip(),
            "quantity": quantity,
            "comments": comments or "",
            "reported_by": session.user_id.id,
        })
        result = {"id": record.id, "description": record.description}
        session._log_event(
            "unregistered",
            task=session.current_task_id,
            request_key=request_key,
            payload=result,
        )
        return result

    def action_validate_product(self):
        if not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError(_("Sólo un responsable de Inventario puede validar productos nuevos."))
        for record in self:
            if not record.validated_product_id:
                raise ValidationError(_("Selecciona el producto creado antes de validarlo."))
            record.sudo().write({
                "state": "validated",
                "validated_by": self.env.user.id,
                "validated_at": fields.Datetime.now(),
            })
