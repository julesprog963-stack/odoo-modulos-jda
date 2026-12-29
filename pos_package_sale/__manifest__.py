{
    "name": "POS Package Sale",
    "summary": "Sell products by package or individual piece from Point of Sale with dedicated stock location.",
    "version": "17.0.1.2.7",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["product", "point_of_sale", "pos_sale", "stock"],
    "data": [
        "views/product_template_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_package_sale/static/src/js/pos_package_sale.js",
            "pos_package_sale/static/src/xml/pos_package_sale_templates.xml",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_package_sale",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
        "static/description/screenshot_05.png",
    ],
}
