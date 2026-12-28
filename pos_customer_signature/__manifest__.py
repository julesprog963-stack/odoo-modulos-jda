{
    "name": "POS Customer Signature",
    "version": "17.0.1.0.1",
    "category": "Sales/Point of Sale",
    "summary": "Capture customer signatures for pay-later POS orders and invoices.",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "account"],
    "data": [
        "views/pos_order_views.xml",
        "views/account_move_views.xml",
        "views/report_invoice_templates.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_customer_signature/static/src/js/customer_signature_popup.js",
            "pos_customer_signature/static/src/js/pos_customer_signature.js",
            "pos_customer_signature/static/src/xml/customer_signature_templates.xml",
            "pos_customer_signature/static/src/scss/pos_customer_signature.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_customer_signature",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
