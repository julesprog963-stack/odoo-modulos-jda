{
    'name': 'Purchase Supplier UoM',
    'version': '17.0.1.1.0',
    'summary': 'Vendor-specific purchase UoM per product',
    'category': 'Purchases',
    'author': "JDA SOLUTIONS",
    'license': 'LGPL-3',
    'depends': ['purchase_stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/product_views.xml',
        'views/purchase_views.xml',
        'views/stock_views.xml',
        'views/account_views.xml',
    ],
    'installable': True,
    'application': False,
}
