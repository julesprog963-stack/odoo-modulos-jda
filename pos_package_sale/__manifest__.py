{
    "name": "POS Package Sale",
    "summary": "Add package quantity helper to POS order lines",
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
}
