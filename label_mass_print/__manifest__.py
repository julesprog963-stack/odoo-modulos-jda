# -*- coding: utf-8 -*-
{
    'name': 'Impresión Masiva de Etiquetas',
    'version': '17.0.1.1.0',
    'summary': 'Menú dedicado para imprimir etiquetas de múltiples productos con cantidades individuales',
    'description': """
        Permite seleccionar múltiples variantes de producto y asignar
        cantidades individuales para la impresión masiva de etiquetas,
        reutilizando todos los formatos estándar de Odoo (QWeb y ZPL).
    """,
    'category': 'Inventory/Reporting',
    'author': "JDA SOLUTIONS",
    'depends': ['product', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        'wizard/label_mass_print_views.xml',
        'views/label_mass_print_menu.xml',
    ],
    'installable': True,
    'application': False,
    'license': "LGPL-3",
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/label_mass_print",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
