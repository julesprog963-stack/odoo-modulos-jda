# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockLocation(models.Model):
    _inherit = "stock.location"

    inventory_coordination_version = fields.Integer(default=0, copy=False, groups="base.group_system")

    def _lock_inventory_coordination(self):
        self.ensure_one()
        # An UPDATE, rather than an advisory/read lock, forces an Odoo request
        # retry when a concurrent transaction changed our REPEATABLE READ snapshot.
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE stock_location SET inventory_coordination_version = "
            "COALESCE(inventory_coordination_version, 0) + 1 WHERE id = %s", [self.id]
        )
        self.env.invalidate_all()


class InventoryRouteRun(models.Model):
    _name = "pos.inventory.route.run"
    _description = "Vuelta compartida de inventariado"
    _order = "id desc"

    name = fields.Char(compute="_compute_name")
    route_id = fields.Many2one("pos.inventory.route", required=True, ondelete="restrict")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, readonly=True, index=True)
    stock_location_id = fields.Many2one("stock.location", required=True, ondelete="restrict")
    inventory_type = fields.Selection([("initial", "Inicial"), ("cyclic", "Cíclico")], required=True)
    state = fields.Selection([("active", "En proceso"), ("done", "Terminada")], default="active", required=True)
    started_at = fields.Datetime(default=fields.Datetime.now, required=True)
    ended_at = fields.Datetime()
    stop_ids = fields.One2many("pos.inventory.route.stop", "run_id", string="Recorrido")

    @api.depends("route_id.name", "started_at")
    def _compute_name(self):
        for run in self:
            run.name = "%s · #%s" % (run.route_id.name, run.id)

    def init(self):
        self.env.cr.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS inventory_route_run_active_unique "
            "ON pos_inventory_route_run (route_id, company_id, inventory_type) WHERE state = 'active'"
        )


class InventoryRouteStop(models.Model):
    _name = "pos.inventory.route.stop"
    _description = "Anaquel de vuelta compartida"
    _order = "sequence, id"

    run_id = fields.Many2one("pos.inventory.route.run", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="run_id.company_id", store=True, index=True)
    physical_location_id = fields.Many2one("pos.inventory.physical.location", required=True, ondelete="restrict", index=True)
    sequence = fields.Integer(required=True)
    state = fields.Selection([("pending", "Disponible"), ("active", "Reservada"), ("done", "Terminada")], default="pending", required=True, index=True)
    task_id = fields.Many2one("pos.initial.inventory.task", ondelete="restrict")
    user_id = fields.Many2one(related="task_id.session_id.user_id", string="Inventarista")

    _sql_constraints = [("run_location_unique", "unique(run_id, physical_location_id)",
                         "El anaquel ya pertenece a esta vuelta.")]

    def init(self):
        self.env.cr.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS inventory_route_stop_reserved_unique "
            "ON pos_inventory_route_stop (physical_location_id) WHERE state = 'active'"
        )

    def _payload(self):
        self.ensure_one()
        task = self.task_id
        return {"id": task.id or False, "name": self.physical_location_id.name,
                "physical_location_id": self.physical_location_id.id, "sequence": self.sequence,
                "state": self.state, "user_name": task.session_id.user_id.name or False,
                "is_reserved": self.state == "active"}
