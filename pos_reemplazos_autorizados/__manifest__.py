{
    "name": "Reemplazos autorizados POS",
    "version": "17.0.1.4.2",
    "summary": "Entrega productos de reemplazo a precio cero con autorización por PIN.",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "security/pos_replacement_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "data/ir_cron_data.xml",
        "views/pos_replacement_views.xml",
        "wizard/pos_replacement_pin_wizard_views.xml",
        "views/pos_replacement_pin_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_reemplazos_autorizados/static/src/js/pos_replacements.js",
            "pos_reemplazos_autorizados/static/src/xml/pos_replacements.xml",
            "pos_reemplazos_autorizados/static/src/scss/pos_replacements.scss",
        ],
    },
    "installable": True,
    "application": False,
}
