{
    "name": "Recibo de pago tipo POS",
    "version": "17.0.1.1.0",
    "category": "Accounting/Accounting",
    "summary": "Imprime un ticket tipo POS al registrar pagos desde Facturación.",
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
}
