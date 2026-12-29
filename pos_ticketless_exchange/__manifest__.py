# -*- coding: utf-8 -*-
{
    "name": "POS Ticketless Exchange",
    "version": "17.0.1.1.5",
    "summary": "Register product exchanges without an original receipt while keeping full origin traceability.",
    "category": "Punto de Venta",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_origin_cashier"],
    "data": [
        "views/pos_order_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_ticketless_exchange/static/src/js/ticketless_exchange.js",
            "pos_ticketless_exchange/static/src/xml/ticketless_exchange_templates.xml",
            "pos_ticketless_exchange/static/src/scss/ticketless_exchange.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_ticketless_exchange",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
