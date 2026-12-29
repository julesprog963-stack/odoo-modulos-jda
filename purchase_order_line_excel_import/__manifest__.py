{
    "name": "Purchase Order Line Excel Import",
    "version": "17.0.1.0.0",
    "category": "Purchase",
    "summary": "Import purchase order lines from an Excel spreadsheet using product barcodes.",
    "description": """
Import purchase order lines from an XLSX file.

The file must include barcode and quantity columns. Products are searched by
barcode, quantities are consolidated, and existing purchase order lines are
updated without deleting standard lines.
""",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["purchase", "product"],
    "data": [
        "security/ir.model.access.csv",
        "views/purchase_order_import_wizard_views.xml",
        "views/purchase_order_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "purchase_order_line_excel_import/static/src/scss/import_wizard.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/purchase_order_line_excel_import",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
        "static/description/screenshot_04.png",
    ],
}
