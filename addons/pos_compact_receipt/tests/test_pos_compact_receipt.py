# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPosCompactReceipt(TransactionCase):

    def test_module_installed(self):
        """ Verify that pos_compact_receipt is installed properly. """
        module = self.env['ir.module.module'].search([('name', '=', 'pos_compact_receipt')])
        self.assertTrue(module, "Module pos_compact_receipt should exist")
        self.assertEqual(module.state, 'installed', "Module pos_compact_receipt should be installed")

    def test_module_manifest_assets(self):
        """ Verify that pos_compact_receipt is registered and has assets declared. """
        module = self.env['ir.module.module'].search([('name', '=', 'pos_compact_receipt')])
        self.assertTrue(module, "Module pos_compact_receipt should exist")
        self.assertEqual(module.state, 'installed', "Module pos_compact_receipt should be installed")
        
        # Check qweb template file in manifest assets
        info = module.get_module_info('pos_compact_receipt')
        assets = info.get('assets', {})
        self.assertIn('point_of_sale._assets_pos', assets)
        bundle_files = assets['point_of_sale._assets_pos']
        self.assertTrue(any('order_receipt_compact.xml' in f for f in bundle_files))
        self.assertTrue(any('pos_compact_receipt.scss' in f for f in bundle_files))

