# -*- coding: utf-8 -*-
from odoo.addons.pos_return_barcode.models.pos_order import normalize_pos_order_barcode
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestQuotationBarcodeIntegration(TransactionCase):

    def _open_pos_session(self):
        """Return an open POS session, creating one in the test transaction."""
        session = self.env['pos.session'].search([('state', '=', 'opened')], limit=1)
        if session:
            return session

        config = self.env['pos.config'].search([], limit=1)
        self.assertTrue(config, "A POS configuration is required for barcode tests")
        config.open_ui()
        self.assertTrue(config.current_session_id, "The test could not open a POS session")
        return config.current_session_id

    def test_01_barcode_normalization_parity(self):
        """ Verify deterministic barcode normalization algorithm across test vectors """
        self.assertEqual(normalize_pos_order_barcode("Orden 00279-071-0028"), "002790710028")
        self.assertEqual(normalize_pos_order_barcode("Order 00001-001-0001"), "000010010001")
        self.assertEqual(normalize_pos_order_barcode("00001-001-0001"), "000010010001")
        self.assertEqual(normalize_pos_order_barcode("Orden002790710028"), "002790710028")
        self.assertEqual(normalize_pos_order_barcode(""), "")

    def test_02_unpaid_quotation_barcode_scan_returns_false(self):
        """ Test scanning a barcode for an unpaid quotation returns False without crashing """
        unpaid_barcode = "000990990999"
        res = self.env['pos.order'].action_barcode_return(unpaid_barcode)
        self.assertFalse(res)

    def test_03_paid_order_barcode_scan_returns_id(self):
        """ Test scanning barcode for a paid order locates the exact order ID """
        pos_session = self._open_pos_session()
        order = self.env['pos.order'].create({
            'company_id': self.env.company.id,
            'session_id': pos_session.id,
            'pos_reference': 'Orden 00888-888-0888',
            'amount_tax': 0.0,
            'amount_total': 0.0,
            'amount_paid': 0.0,
            'amount_return': 0.0,
            'lines': [],
        })
        self.assertEqual(order.barcode, "008888880888")

        found_id = self.env['pos.order'].action_barcode_return("008888880888")
        self.assertEqual(found_id, order.id)

        # Regression: orders created by version 17.0.1.0.1 stored the
        # translated prefix although the receipt printed only the digits.
        order.barcode = "Orden008888880888"
        found_legacy_id = self.env['pos.order'].action_barcode_return("008888880888")
        self.assertEqual(found_legacy_id, order.id)

    def test_04_non_existent_barcode_returns_false(self):
        """ Test scanning non-existent or altered barcode returns False """
        res = self.env['pos.order'].action_barcode_return("INVALID_BARCODE_999")
        self.assertFalse(res)

    def test_05_normal_sales_ticket_return_remains_functional(self):
        """ Test normal sales order return remains fully functional """
        pos_session = self._open_pos_session()
        normal_order = self.env['pos.order'].create({
            'company_id': self.env.company.id,
            'session_id': pos_session.id,
            'pos_reference': 'Orden 00777-777-0777',
            'amount_tax': 0.0,
            'amount_total': 0.0,
            'amount_paid': 0.0,
            'amount_return': 0.0,
            'lines': [],
        })
        found_id = self.env['pos.order'].action_barcode_return("007777770777")
        self.assertEqual(found_id, normal_order.id)
