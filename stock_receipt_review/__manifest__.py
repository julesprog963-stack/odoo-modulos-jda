{
    "name": "Revisión visual de recepciones",
    "version": "17.0.1.3.1",
    "category": "Inventory/Inventory",
    "summary": "Revisión de recepciones y búsqueda de productos en órdenes de compra.",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["stock", "purchase"],
    "data": [
        "views/stock_picking_views.xml",
        "views/purchase_order_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "stock_receipt_review/static/src/js/receipt_barcode_search.js",
            "stock_receipt_review/static/src/xml/receipt_barcode_search.xml",
            "stock_receipt_review/static/src/js/purchase_product_search.js",
            "stock_receipt_review/static/src/xml/purchase_product_search.xml",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/stock_receipt_review",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
