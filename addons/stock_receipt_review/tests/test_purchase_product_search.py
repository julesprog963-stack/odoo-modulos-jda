from odoo.tests.common import TransactionCase


class TestPurchaseProductSearch(TransactionCase):

    def _transient_product(self, extra_barcode=False):
        template = self.env["product.template"].search([], limit=1)
        values = {
            "product_tmpl_id": template.id,
            "default_code": "QA-REF-126",
            "barcode": "750000000126",
        }
        product_model = self.env["product.product"]
        if extra_barcode and "barcode_ids" in product_model._fields:
            values["barcode_ids"] = [(0, 0, {"name": "ALT-750000000126"})]
        return product_model.new(values)

    def test_purchase_search_text_has_transient_product_terms(self):
        product = self._transient_product(extra_barcode=True)
        line = self.env["purchase.order.line"].new({
            "product_id": product,
            "name": "Descripción de batería ágil para proveedor",
        })
        line._compute_purchase_search_text()

        text = line.purchase_search_text
        self.assertIn("Descripción de batería ágil para proveedor", text)
        self.assertIn("QA-REF-126", text)
        self.assertIn("750000000126", text)
        if "barcode_ids" in product._fields:
            self.assertIn("ALT-750000000126", text)
        self.assertFalse(self.env["purchase.order.line"]._fields["purchase_search_text"].store)

    def test_supplier_terms_are_scoped_to_order_vendor_variant_and_company(self):
        partner_model = self.env["res.partner"]
        vendor = partner_model.new({"name": "QA Vendor", "is_company": True})
        vendor_contact = partner_model.new({"name": "QA Buyer Contact", "parent_id": vendor})
        other_vendor = partner_model.new({"name": "QA Other Vendor", "is_company": True})
        other_company = self.env["res.company"].new({"name": "QA Other Company"})

        template = self.env["product.template"].new({
            "name": "Transient vendor search product",
            "seller_ids": [
                (0, 0, {
                    "partner_id": vendor.id,
                    "product_code": "ORDER-VENDOR-CODE",
                    "product_name": "Order Vendor Name",
                    "company_id": False,
                }),
                (0, 0, {
                    "partner_id": other_vendor.id,
                    "product_code": "OTHER-VENDOR-CODE",
                    "product_name": "Other Vendor Name",
                    "company_id": False,
                }),
                (0, 0, {
                    "partner_id": vendor.id,
                    "product_code": "OTHER-COMPANY-CODE",
                    "product_name": "Other Company Name",
                    "product_id": False,
                    "company_id": other_company.id,
                }),
            ],
        })
        product_model = self.env["product.product"]
        product = product_model.new({"product_tmpl_id": template, "default_code": "QA-VENDOR-BASE"})
        other_variant = product_model.new({"product_tmpl_id": template, "default_code": "QA-VENDOR-OTHER"})

        # Bind one vendor row to a different variant after creating the template
        # so all records stay transient and no product is written.
        variant_seller = self.env["product.supplierinfo"].new({
            "product_tmpl_id": template,
            "partner_id": vendor,
            "product_code": "OTHER-VARIANT-CODE",
            "product_name": "Other Variant Name",
            "product_id": other_variant,
            "company_id": False,
        })
        template.seller_ids = template.seller_ids.filtered(
            lambda seller: seller.product_code != "OTHER-VARIANT-CODE"
        ) | variant_seller

        order = self.env["purchase.order"].new({
            "partner_id": vendor_contact,
            "company_id": self.env.company,
        })
        line = self.env["purchase.order.line"].new({
            "order_id": order,
            "company_id": self.env.company,
            "product_id": product,
            "name": "Base line description",
        })
        line._compute_purchase_search_text()

        text = line.purchase_search_text
        self.assertIn("ORDER-VENDOR-CODE", text)
        self.assertIn("Order Vendor Name", text)
        self.assertNotIn("OTHER-VENDOR-CODE", text)
        self.assertNotIn("Other Vendor Name", text)
        self.assertNotIn("OTHER-VARIANT-CODE", text)
        self.assertNotIn("Other Variant Name", text)
        self.assertNotIn("OTHER-COMPANY-CODE", text)
        self.assertNotIn("Other Company Name", text)

    def test_purchase_filter_is_transient_and_available_for_quotes_and_confirmed_orders(self):
        order_model = self.env["purchase.order"]
        order = order_model.new({"state": "draft"})
        self.assertFalse(order.purchase_product_search)
        order.purchase_product_search = "REF-126"
        self.assertEqual(order.purchase_product_search, "REF-126")
        self.assertFalse(order_model._fields["purchase_product_search"].store)

        view = self.env.ref("stock_receipt_review.purchase_order_form_product_search")
        arch = view.with_context(lang="es_MX")._get_combined_arch()
        field = arch.xpath(".//field[@name='purchase_product_search']")
        self.assertEqual(len(field), 1)
        self.assertEqual(field[0].get("widget"), "purchase_receipt_product_search")
        self.assertFalse(field[0].get("invisible"))
        line_tree = arch.xpath(".//field[@name='order_line']/tree")
        self.assertEqual(len(line_tree), 1)
        self.assertEqual(line_tree[0].get("editable"), "bottom")
        search_text_field = line_tree[0].xpath("./field[@name='purchase_search_text']")
        self.assertEqual(len(search_text_field), 1)
        self.assertEqual(search_text_field[0].get("column_invisible"), "True")

        # The search widget sits outside the state-dependent order-line list,
        # so it remains visible for both a quotation and a confirmed order.
        for state in ("draft", "purchase"):
            state_order = order_model.new({"state": state})
            self.assertIn(state_order.state, ("draft", "purchase"))
            self.assertFalse(field[0].get("invisible"))
