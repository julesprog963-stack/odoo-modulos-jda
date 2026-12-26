# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class InventoryRoute(models.Model):
    _name = "pos.inventory.route"
    _description = "Ruta de inventariado"
    _order = "name, id"

    name = fields.Char(string="Nombre de la ruta", required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    stock_location_id = fields.Many2one(
        "stock.location", string="Ubicación interna", required=True, ondelete="restrict",
        default=lambda self: self.env.company.sudo().inventory_default_stock_location_id,
        domain="[('usage', '=', 'internal'), ('active', '=', True), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )
    line_ids = fields.One2many("pos.inventory.route.line", "route_id", string="Recorrido", copy=True)

    @api.constrains("stock_location_id", "company_id", "line_ids")
    def _check_route_scope(self):
        for route in self:
            location = route.stock_location_id
            if location.usage != "internal" or (location.company_id and location.company_id != route.company_id):
                raise ValidationError(_("La ruta debe usar una ubicación interna de su compañía."))
            route.line_ids._check_location_scope()

    @api.model
    def get_capture_routes(self):
        if not self.env.user.has_group("stock.group_stock_user"):
            raise AccessError(_("Necesitas acceso a Inventario."))
        routes = self.search([("active", "=", True), ("company_id", "=", self.env.company.id)])
        return [{"id": route.id, "name": route.name, "stock_location_id": route.stock_location_id.id,
                 "stops": [line.physical_location_id.name for line in route.line_ids.sorted(lambda line: (line.sequence, line.id))]}
                for route in routes if route.line_ids]

    def _capture_locations(self, stock_location):
        self.ensure_one()
        if not self.active or self.company_id != self.env.company or self.stock_location_id != stock_location:
            raise ValidationError(_("Selecciona una ruta activa de la compañía y ubicación interna seleccionadas."))
        if not stock_location.active or not self.line_ids:
            raise ValidationError(_("La ruta debe tener al menos un anaquel y una ubicación interna activa."))
        self.line_ids._check_location_scope()
        locations = self.env["pos.inventory.physical.location"].browse([
            line.physical_location_id.id for line in self.line_ids.sorted(lambda line: (line.sequence, line.id))
        ])
        if any(not location.active for location in locations):
            raise ValidationError(_("La ruta contiene anaqueles archivados. Corrige la ruta antes de iniciar."))
        return locations


class InventoryRouteLine(models.Model):
    _name = "pos.inventory.route.line"
    _description = "Parada de ruta de inventariado"
    _order = "sequence, id"

    route_id = fields.Many2one("pos.inventory.route", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(string="Orden", default=10)
    company_id = fields.Many2one(related="route_id.company_id", store=True, index=True)
    physical_location_id = fields.Many2one("pos.inventory.physical.location", string="Anaquel", required=True, ondelete="restrict")

    _sql_constraints = [("route_location_unique", "unique(route_id, physical_location_id)",
                         "Un anaquel sólo puede aparecer una vez en la misma ruta.")]

    @api.constrains("route_id", "physical_location_id")
    def _check_location_scope(self):
        for line in self:
            location = line.physical_location_id
            if location.company_id != line.route_id.company_id or location.stock_location_id != line.route_id.stock_location_id:
                raise ValidationError(_("Todos los anaqueles de la ruta deben pertenecer a su compañía y ubicación interna."))
