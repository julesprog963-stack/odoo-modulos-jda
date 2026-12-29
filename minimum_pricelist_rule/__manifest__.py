{
    "name": "Minimum Pricelist Rule",
    "summary": "Apply customer pricelists only after reaching a configured minimum POS order amount.",
    "version": "17.0.1.0.4",
    "category": "Sales/Point of Sale",
    "author": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "product"],
    "data": [
        "views/product_pricelist_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "minimum_pricelist_rule/static/src/js/minimum_pricelist_rule.js",
            "minimum_pricelist_rule/static/src/xml/minimum_pricelist_rule_templates.xml",
            "minimum_pricelist_rule/static/src/scss/minimum_pricelist_rule.scss",
        ],
    },
    "installable": True,
    "application": False,
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/minimum_pricelist_rule",
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_01.png",
        "static/description/screenshot_02.png",
        "static/description/screenshot_03.png",
    ],
}
