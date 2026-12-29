{
    "name": "POS Quotation Receipt",
    "summary": "Print quotation sheets directly from the Point of Sale cart.",
    "version": "17.0.1.5.3",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "AGPL-3",
    "depends": ["point_of_sale", "pos_community_iot", "pos_return_barcode"],
    "external_dependencies": {
        "python": ["pypdfium2"],
    },
    "data": [
        "report/pos_quotation_report.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_quotation_receipt/static/src/js/quotation_pricing.js",
            "pos_quotation_receipt/static/src/js/quotation_receipt.js",
            "pos_quotation_receipt/static/src/xml/quotation_receipt.xml",
            "pos_quotation_receipt/static/src/css/quotation_receipt.css",
        ],
        "web.qunit_suite_tests": [
            "pos_quotation_receipt/static/tests/quotation_pricing_tests.js",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_quotation_receipt",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
