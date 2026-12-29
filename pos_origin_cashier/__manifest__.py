{
    "name": "POS Origin Cashier",
    "summary": "Track the salesperson/employee who originated a POS order across views and reports.",
    "description": "Version corregida para persistir el cajero origen en ordenes de POS enviadas a caja, evitando cambios no deseados durante el flujo de guardado, envio y cobro.",
    "version": "17.0.1.0.8",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "website": "https://github.com/julesprog963-stack/pos_origin_cashier",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_hr", "pos_send_confirm_receipt"],
    "data": [
        "security/ir.model.access.csv",
        "views/pos_order_views.xml",
        "views/pos_order_report_search.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_origin_cashier/static/src/js/origin_cashier_utils.js",
            "pos_origin_cashier/static/src/js/origin_cashier.js",
        ],
        "web.qunit_suite_tests": [
            "pos_origin_cashier/static/src/js/origin_cashier_utils.js",
            "pos_origin_cashier/static/tests/origin_cashier_tests.js",
        ],
    },
    "images": [
        "static/description/banner.png",
    ],
    "installable": True,
    "application": False,
}
