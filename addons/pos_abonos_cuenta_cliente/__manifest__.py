# -*- coding: utf-8 -*-
{
    "name": "Abonos a cuenta de cliente en POS",
    "version": "17.0.1.0.12",
    "summary": "Registra saldos y abonos de clientes desde Punto de Venta",
    "category": "Ventas/Punto de Venta",
    "author": "JDA SOLUTIONS",
    "license": "OPL-1",
    "depends": [
        "point_of_sale",
        "pos_vales_de_devolucion",
        "pos_customer_signature",
        "pos_origin_cashier",
    ],
    "data": [
        "security/pos_customer_account_security.xml",
        "security/ir.model.access.csv",
        "data/customer_account_product.xml",
        "views/pos_payment_method_views.xml",
        "views/pos_config_views.xml",
        "views/res_config_settings_views.xml",
        "views/pos_customer_account_views.xml",
        "views/pos_customer_account_menus.xml",
        "views/refund_credit_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_abonos_cuenta_cliente/static/src/js/customer_account.js",
            "pos_abonos_cuenta_cliente/static/src/js/refund_order_cleanup.js",
            "pos_abonos_cuenta_cliente/static/src/js/refund_credit.js",
            "pos_abonos_cuenta_cliente/static/src/js/refund_voucher.js",
            "pos_abonos_cuenta_cliente/static/src/xml/refund_credit.xml",
            "pos_abonos_cuenta_cliente/static/src/xml/customer_account.xml",
            "pos_abonos_cuenta_cliente/static/src/scss/customer_account.scss",
        ],
    },
    "installable": True,
    "application": False,
}
