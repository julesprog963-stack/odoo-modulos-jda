# -*- coding: utf-8 -*-

from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    is_customer_account_cashier = fields.Boolean(
        string="Habilitar abonos a cuenta de cliente",
        help="Muestra el botón de abonos pendientes y permite cargar importes a cuenta de clientes en este Punto de Venta.",
    )
