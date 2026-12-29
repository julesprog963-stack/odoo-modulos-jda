# -*- coding: utf-8 -*-
{
    'name': "POS Compact Receipt",
    'version': '17.0.1.0.0',
    'category': 'Point of Sale',
    'summary': "Compact POS receipt layout reducing font size, line height, and margins to save thermal paper.",
    'description': """
POS Compact Receipt
===================
Reduces typography size, line-height, and padding/margins on POS receipts
to save thermal paper while maintaining full legal, fiscal, product, tax, and QR code visibility.
    """,
    'author': "JDA SOLUTIONS",
    'license': "LGPL-3",
    'depends': ['point_of_sale'],
    'data': [],
    'assets': {
        'point_of_sale._assets_pos': [
            'pos_compact_receipt/static/src/xml/order_receipt_compact.xml',
            'pos_compact_receipt/static/src/scss/pos_compact_receipt.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_compact_receipt",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
