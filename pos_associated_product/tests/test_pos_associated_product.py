from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestPosAssociatedProduct(TransactionCase):
    def setUp(self):
        super().setUp()
        self.product_template_model = self.env["product.template"]
        self.pos_session_model = self.env["pos.session"]

        self.main_template = self.product_template_model.create(
            {
                "name": "Producto principal POS",
                "type": "consu",
                "list_price": 100.0,
            }
        )
        self.associated_template = self.product_template_model.create(
            {
                "name": "Producto asociado POS",
                "type": "consu",
                "list_price": 20.0,
            }
        )
        self.service_template = self.product_template_model.create(
            {
                "name": "Servicio POS",
                "type": "service",
                "list_price": 15.0,
            }
        )

    def test_related_fields_follow_template_configuration(self):
        self.main_template.write(
            {
                "x_has_associated_product": True,
                "x_associated_product_id": self.associated_template.product_variant_id.id,
            }
        )

        variant = self.main_template.product_variant_id
        self.assertTrue(variant.x_has_associated_product)
        self.assertEqual(
            variant.x_associated_product_id,
            self.associated_template.product_variant_id,
        )

    def test_disabling_flag_clears_associated_product(self):
        self.main_template.write(
            {
                "x_has_associated_product": True,
                "x_associated_product_id": self.associated_template.product_variant_id.id,
            }
        )

        self.main_template.write({"x_has_associated_product": False})
        self.main_template._onchange_x_has_associated_product()

        self.assertFalse(self.main_template.x_associated_product_id)

    def test_service_product_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.main_template.write(
                {
                    "x_has_associated_product": True,
                    "x_associated_product_id": self.service_template.product_variant_id.id,
                }
            )

    def test_same_product_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.main_template.write(
                {
                    "x_has_associated_product": True,
                    "x_associated_product_id": self.main_template.product_variant_id.id,
                }
            )

    def test_loader_params_include_custom_fields(self):
        params = self.pos_session_model._loader_params_product_product()

        self.assertIn("x_has_associated_product", params["search_params"]["fields"])
        self.assertIn("x_associated_product_id", params["search_params"]["fields"])
