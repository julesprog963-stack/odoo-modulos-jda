{
    "name": "IoT Box Community",
    "summary": "Gestión de IoT Boxes y trabajos de impresión para Odoo 17 Community.",
    "version": "17.0.2.0.0",
    "category": "Technical/IoT",
    "license": "LGPL-3",
    "depends": ["base", "web"],
    "data": [
        "security/ir.model.access.csv",
        "views/iot_menu_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "community_iot_box/static/src/scss/community_iot_box.scss",
        ],
    },
    "application": True,
    "installable": True,
}
