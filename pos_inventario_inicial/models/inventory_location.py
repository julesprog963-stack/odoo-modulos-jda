# -*- coding: utf-8 -*-

import re

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


ZONE_SELECTION = [
    ("M", "Mostrador"),
    ("B", "Bodega"),
    ("A", "Arriba"),
]


class PosInventoryPhysicalLocation(models.Model):
    _name = "pos.inventory.physical.location"
    _description = "Ubicación física habitual de inventario"
    _order = "route_sequence, name, id"

    name = fields.Char(compute="_compute_name", store=True, readonly=True)
    code = fields.Char(string="Código de anaquel", index=True, help="Identificador del mapa físico, por ejemplo A1, P1-M3 o P2-B3.")
    zone = fields.Selection(ZONE_SELECTION, string="Zona")
    aisle = fields.Char(string="Pasillo")
    shelf = fields.Char(string="Anaquel")
    route_sequence = fields.Integer(string="Orden de ruta", default=10, required=True)
    risk_score = fields.Float(
        string="Prioridad de riesgo",
        default=0.0,
        help="Valor libre para priorizar ubicaciones en futuras rutas basadas en riesgo.",
    )
    last_counted_at = fields.Datetime(string="Último conteo", readonly=True)
    stock_location_id = fields.Many2one(
        "stock.location",
        string="Ubicación de existencias Odoo",
        required=True,
        ondelete="restrict",
        domain="[('usage', '=', 'internal')]",
        help="Ubicación interna cuya existencia se ajustará al confirmar el conteo.",
        default=lambda self: self.env.company.sudo().inventory_default_stock_location_id,
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company, index=True
    )
    active = fields.Boolean(default=True)
    product_location_ids = fields.One2many(
        "pos.inventory.product.location", "physical_location_id", readonly=True
    )
    product_count = fields.Integer(compute="_compute_product_count")

    _sql_constraints = [
        ("shelf_code_unique", "unique(company_id, stock_location_id, code)",
         "El código de anaquel ya existe en esta ubicación interna."),
        (
            "physical_location_unique",
            "unique(company_id, zone, aisle, shelf)",
            "La ubicación física ya existe.",
        ),
    ]

    @api.depends("code", "zone", "aisle", "shelf")
    def _compute_name(self):
        for record in self:
            parts = [record.zone, record.aisle, record.shelf]
            record.name = record.code or "-".join(part for part in parts if part) or _("Nueva ubicación")

    @api.depends("product_location_ids.active")
    def _compute_product_count(self):
        for record in self:
            record.product_count = len(record.product_location_ids.filtered("active"))

    @api.constrains("code", "zone", "aisle", "shelf")
    def _check_location_parts(self):
        pattern = re.compile(r"^[A-Z0-9]+$")
        for record in self:
            if record.code:
                if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", record.code):
                    raise ValidationError(_("El código de anaquel admite letras, números y guiones entre segmentos, por ejemplo P1-M3."))
                continue
            aisle = (record.aisle or "").strip().upper()
            shelf = (record.shelf or "").strip().upper()
            if not record.zone or not pattern.fullmatch(aisle) or not pattern.fullmatch(shelf):
                raise ValidationError(
                    _("Pasillo y anaquel sólo pueden contener letras y números, sin nivel o repisa.")
                )

    @api.constrains("stock_location_id", "company_id")
    def _check_internal_stock_location(self):
        if any(location.stock_location_id.usage != "internal" for location in self):
            raise ValidationError(_("La ubicación de existencias debe ser interna."))
        if any(location.stock_location_id.company_id and location.stock_location_id.company_id != location.company_id for location in self):
            raise ValidationError(_("El anaquel y la ubicación interna deben pertenecer a la misma compañía."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "code" in vals:
                vals["code"] = (vals["code"] or "").strip().upper() or False
            if vals.get("aisle"):
                vals["aisle"] = vals["aisle"].strip().upper()
            if vals.get("shelf"):
                vals["shelf"] = vals["shelf"].strip().upper()
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if "code" in vals:
            vals["code"] = (vals["code"] or "").strip().upper() or False
        if vals.get("aisle"):
            vals["aisle"] = vals["aisle"].strip().upper()
        if vals.get("shelf"):
            vals["shelf"] = vals["shelf"].strip().upper()
        return super().write(vals)

    @api.model
    def parse_code(self, code):
        normalized = (code or "").strip().upper()
        if re.fullmatch(r"[A-Z0-9]+", normalized):
            return {"code": normalized}
        match = re.fullmatch(r"\s*([MBA])-([A-Z0-9]+)-([A-Z0-9]+)\s*", (code or "").upper())
        if not match:
            if re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", normalized):
                return {"code": normalized}
            raise ValidationError(_("Usa un código de anaquel como P1-M3 o el formato Zona-Pasillo-Anaquel, por ejemplo M-P2-B3."))
        return {"zone": match.group(1), "aisle": match.group(2), "shelf": match.group(3)}

    @api.model
    def get_or_create_from_code(self, code, stock_location_id):
        if not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError(_("Sólo un responsable de Inventario puede registrar ubicaciones físicas."))
        parts = self.parse_code(code)
        domain = [("company_id", "=", self.env.company.id)]
        if "code" in parts:
            domain += [("code", "=", parts["code"]), ("stock_location_id", "=", int(stock_location_id or 0))]
        else:
            domain += [(key, "=", value) for key, value in parts.items()]
        location = self.sudo().search(
            domain,
            limit=1,
        )
        if location:
            return location
        stock_location = self.env["stock.location"].sudo().browse(int(stock_location_id or 0)).exists()
        if not stock_location or stock_location.usage != "internal":
            raise ValidationError(_("Selecciona una ubicación interna de Odoo válida."))
        return self.sudo().create({
            **parts,
            "stock_location_id": stock_location.id,
            "company_id": self.env.company.id,
            "route_sequence": 999,
        })

    @api.model
    def route_payload(self, stock_location_id=False):
        domain = [("company_id", "=", self.env.company.id), ("active", "=", True)]
        if stock_location_id:
            domain.append(("stock_location_id", "=", int(stock_location_id)))
        records = self.sudo().search(domain)
        zone_order = {"M": 10, "B": 20, "A": 30}

        def natural(value):
            return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", value or "")]

        records = records.sorted(
            key=lambda item: (
                item.route_sequence,
                zone_order.get(item.zone, 99),
                natural(item.aisle),
                natural(item.shelf),
                item.id,
            )
        )
        return [
            {
                "id": item.id,
                "name": item.name,
                "zone": item.zone,
                "aisle": item.aisle,
                "shelf": item.shelf,
                "stock_location_id": item.stock_location_id.id,
                "stock_location_name": item.stock_location_id.complete_name,
                "product_count": item.product_count,
            }
            for item in records
        ]


class PosInventoryProductLocation(models.Model):
    _name = "pos.inventory.product.location"
    _description = "Ubicación habitual de producto"
    _order = "is_primary desc, sequence, id"

    product_id = fields.Many2one(
        "product.product", required=True, ondelete="cascade", index=True
    )
    physical_location_id = fields.Many2one(
        "pos.inventory.physical.location", required=True, ondelete="restrict", index=True
    )
    company_id = fields.Many2one(
        related="physical_location_id.company_id", store=True, readonly=True, index=True
    )
    is_primary = fields.Boolean(string="Ubicación principal", default=False)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            "product_physical_location_unique",
            "unique(product_id, physical_location_id)",
            "El producto ya tiene registrada esa ubicación habitual.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            siblings = self.search([
                ("product_id", "=", record.product_id.id),
                ("active", "=", True),
                ("id", "!=", record.id),
            ])
            if record.is_primary:
                siblings.filtered("is_primary").write({"is_primary": False})
            elif not siblings.filtered("is_primary"):
                record.is_primary = True
        return records

    def write(self, vals):
        result = super().write(vals)
        if vals.get("is_primary"):
            for record in self:
                self.search([
                    ("product_id", "=", record.product_id.id),
                    ("id", "!=", record.id),
                    ("is_primary", "=", True),
                ]).write({"is_primary": False})
        return result


class ProductProduct(models.Model):
    _inherit = "product.product"

    inventory_physical_location_ids = fields.One2many(
        "pos.inventory.product.location", "product_id", string="Ubicaciones habituales"
    )
    inventory_count_method = fields.Selection(
        [
            ("direct", "Directo"),
            ("package", "Presentación o caja"),
            ("scale", "Báscula"),
        ],
        string="Método de conteo",
        default="direct",
        required=True,
    )
    inventory_package_equivalence = fields.Float(
        string="Piezas por presentación",
        default=1.0,
        help="Cantidad de piezas contenidas en una caja, bolsa o paquete estándar.",
    )

    @api.constrains("inventory_count_method", "inventory_package_equivalence")
    def _check_inventory_package_equivalence(self):
        for product in self:
            if product.inventory_count_method == "package" and product.inventory_package_equivalence <= 0:
                raise ValidationError(_("La equivalencia por presentación debe ser mayor a cero."))
