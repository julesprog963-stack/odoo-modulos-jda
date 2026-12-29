{
    "name": "Sales Community IoT Bridge",
    "summary": "Send sales quotations directly to a standard printer managed by Community IoT Box.",
    "description": "Envia cotizaciones PDF de ventas a impresoras estandar configuradas en Community IoT.",
    "version": "17.0.1.0.2",
    "category": "Sales",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": [
        "community_iot_box",
        "sale",
        "sale_quotation_direct_pdf",
    ],
    "external_dependencies": {
        "python": [
            "pypdfium2",
        ],
    },
    "data": [
        "views/res_config_settings_views.xml",
        "views/sale_order_views.xml",
    ],
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/sale_community_iot_bridge",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
