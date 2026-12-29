{
    "name": "POS Product Delta Sync",
    "summary": "Synchronize updated products and pricelists in Point of Sale without full session reload.",
    "description": "Adds a POS button to fetch new, updated, or removed products and current pricelist rules from the backend.",
    "version": "17.0.1.1.2",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_product_delta_sync/static/src/js/product_delta_sync.js",
            "pos_product_delta_sync/static/src/scss/product_delta_sync.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/pos_product_delta_sync",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
