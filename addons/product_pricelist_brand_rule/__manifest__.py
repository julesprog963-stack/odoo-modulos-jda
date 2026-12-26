{
    "name": "Product Pricelist Brand Rule",
    "summary": "Adds a brand condition to pricelist rules",
    "description": "Extends pricelist rules to support Apply On = Brand.",
    "version": "17.0.1.0.5",
    "category": "Sales/Sales",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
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
}
