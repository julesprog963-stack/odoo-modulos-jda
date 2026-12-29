{
    "name": "Product Pricelist Brand Rule",
    "summary": "Add a product brand condition to Odoo pricelist rules.",
    "description": "Extends pricelist rules to support Apply On = Brand.",
    "version": "17.0.1.0.5",
    "category": "Sales/Sales",
    "author": "JDA SOLUTIONS",
    "license": "AGPL-3",
    "depends": ["product", "product_brand_inventory", "point_of_sale"],
    "data": [
        "views/product_pricelist_item_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "product_pricelist_brand_rule/static/src/js/product_pricelist_brand_rule.js",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/product_pricelist_brand_rule",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
