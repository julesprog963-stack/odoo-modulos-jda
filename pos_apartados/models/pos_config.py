from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    apartado_generic_partner_id = fields.Many2one(
        "res.partner",
        string="Cliente genérico para apartados",
        help="Cliente usado en órdenes POS relacionadas con apartados.",
    )
    apartado_advance_product_id = fields.Many2one(
        "product.product",
        string="Producto anticipo de apartado",
        default=lambda self: self.env.ref("pos_apartados.product_apartado_advance", raise_if_not_found=False),
        help="Producto técnico positivo usado para cobrar abonos desde POS.",
    )
    apartado_apply_product_id = fields.Many2one(
        "product.product",
        string="Producto aplicación de anticipo",
        default=lambda self: self.env.ref("pos_apartados.product_apartado_apply", raise_if_not_found=False),
        help="Producto técnico negativo usado para descontar lo abonado en la venta final.",
    )
    apartado_reserve_stock = fields.Boolean(
        string="Reservar stock al crear apartado",
        default=True,
    )
    apartado_location_id = fields.Many2one(
        "stock.location",
        string="Ubicación de apartados",
        default=lambda self: self.env.ref("pos_apartados.stock_location_apartados", raise_if_not_found=False),
        domain=[("usage", "=", "internal")],
        help="Ubicación interna donde se separa físicamente la mercancía apartada.",
    )
    apartado_cancel_return_location_id = fields.Many2one(
        "stock.location",
        string="Ubicación devolución por cancelación",
        domain=[("usage", "=", "internal")],
        help=(
            "Ubicación interna a la que se regresa la mercancía al cancelar un apartado. "
            "Si se deja vacío, se regresa a la ubicación de origen del movimiento de reserva."
        ),
    )
