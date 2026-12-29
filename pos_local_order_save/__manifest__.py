# -*- coding: utf-8 -*-

{
    "name": "POS Local Order Save",
    "version": "17.0.1.6.0",
    "category": "Point of Sale",
    "summary": "Park pending POS orders in backend across sessions until explicitly sent by the cashier.",
    "description": """
Guarda órdenes pendientes en un registro backend asociado al PDV actual.
Las órdenes guardadas sobreviven al cierre de la sesión y sólo se convierten
en un borrador compartido únicamente al pulsar Enviar. El cobro se realiza en Caja Central.
    """,
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_send_confirm_receipt"],
    "data": [
        "security/ir.model.access.csv",
        "security/pos_local_order_rules.xml",
        "data/pos_local_order_cron.xml",
        "views/pos_local_order_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_local_order_save/static/src/js/local_order_save.js",
            "pos_local_order_save/static/src/xml/local_order_save.xml",
            "pos_local_order_save/static/src/scss/local_order_save.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_local_order_save",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
