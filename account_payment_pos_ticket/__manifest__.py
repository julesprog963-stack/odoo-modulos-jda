{
    "name": "POS-Style Payment Receipt",
    "version": "17.0.1.1.0",
    "category": "Accounting/Accounting",
    "summary": "Print a POS-style thermal receipt when registering payments in Invoicing.",
    "description": """
Recibo de pago tipo POS
=======================
Genera automáticamente un recibo compacto de 80 mm al registrar un pago
desde una factura, nota de crédito o recibo en Facturación. También permite
reimprimir el ticket desde el formulario del pago.
    """,
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["account"],
    "assets": {
        "web.assets_backend": [
            "account_payment_pos_ticket/static/src/js/payment_ticket_print.js",
            "account_payment_pos_ticket/static/src/scss/payment_ticket_print.scss",
        ],
    },
    "data": [
        "report/payment_ticket_report.xml",
        "views/account_payment_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/account_payment_pos_ticket",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
