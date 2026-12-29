{
    "name": "POS Origin Cashier Dashboard",
    "summary": "Sales and productivity dashboard grouped by originating salesperson.",
    "version": "17.0.1.1.0",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_hr", "pos_origin_cashier"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/pos_cashier_daily_hours_views.xml",
        "views/pos_origin_cashier_dashboard_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "pos_origin_cashier_dashboard/static/src/js/dashboard.js",
            "pos_origin_cashier_dashboard/static/src/xml/dashboard.xml",
            "pos_origin_cashier_dashboard/static/src/scss/dashboard.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_origin_cashier_dashboard",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
