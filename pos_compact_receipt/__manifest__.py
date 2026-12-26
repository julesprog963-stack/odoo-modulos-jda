# -*- coding: utf-8 -*-
{
    'name': 'POS Compact Receipt',
    'version': '17.0.1.0.0',
    'category': 'Point of Sale',
    'summary': 'Compact POS receipt layout reducing typography, line height, and line margins.',
    'description': """
POS Compact Receipt
===================
Reduces typography size, line-height, and padding/margins on POS receipts
to save thermal paper while maintaining full legal, fiscal, product, tax, and QR code visibility.
    """,
    'author': 'Custom Development',
    'license': 'LGPL-3',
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
}
