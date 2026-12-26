from lxml import etree
from odoo.tests.common import TransactionCase


class TestStockReceiptReview(TransactionCase):

    def test_barcode_search_is_transient_and_editable(self):
        picking = self.env["stock.picking"].new()

        self.assertFalse(picking.reception_barcode_search)

        picking.reception_barcode_search = "750123"
        self.assertEqual(picking.reception_barcode_search, "750123")

        # The inverse intentionally does not write a value to the picking.
        picking._inverse_reception_barcode_search()

    def test_receipt_form_contains_barcode_search_widget(self):
        view = self.env.ref("stock_receipt_review.stock_picking_form_receipt_review")
        arch = view.with_context(lang="es_MX")._get_combined_arch()
        arch_text = etree.tostring(arch, encoding="unicode")

        self.assertIn("reception_barcode_search", arch_text)
        self.assertIn("stock_receipt_barcode_search", arch_text)

    def test_review_marker_and_product_barcode_are_independent(self):
        move = self.env["stock.move"].new()

        self.assertFalse(move.reception_reviewed)

        move.reception_reviewed = True
        self.assertTrue(move.reception_reviewed)

        product = self.env["product.product"].search([("barcode", "!=", False)], limit=1)
        if product:
            move_with_product = self.env["stock.move"].new({"product_id": product.id})
            self.assertEqual(move_with_product.reception_product_barcode, product.barcode)
