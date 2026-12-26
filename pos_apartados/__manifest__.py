{
    "name": "POS Apartados",
    "summary": "Gestiona apartados desde Punto de Venta sin crear clientes temporales.",
    "version": "17.0.1.4.2",
    "category": "Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": [
        "point_of_sale",
        "stock",
        "product",
        "account",
        "mail",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/pos_apartado_sequence.xml",
        "data/pos_apartado_products.xml",
        "views/pos_apartado_views.xml",
        "views/pos_config_views.xml",
        "views/menu_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_apartados/static/src/js/pos_apartados_utils.js",
            "pos_apartados/static/src/js/pos_apartados.js",
            "pos_apartados/static/src/xml/pos_apartados.xml",
            "pos_apartados/static/src/scss/pos_apartados.scss",
        ],
        "web.qunit_suite_tests": [
            "pos_apartados/static/src/js/pos_apartados_utils.js",
            "pos_apartados/static/tests/pos_apartados_tests.js",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
