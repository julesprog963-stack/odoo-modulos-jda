# -*- coding: utf-8 -*-
# Part of Custom. See LICENSE file for full copyright and licensing details.
"""
Tests para el módulo label_mass_print.

Cubre:
- Creación del wizard
- Validación de cantidades (constraint)
- Validación de líneas vacías (UserError)
- Acumulación de cantidades cuando hay duplicados
- Validación de productos archivados
- Construcción correcta del quantity_by_product
- Retorno de un report_action válido (mock de env.ref)
- Control de acceso: usuario sin grupo stock no puede crear el wizard
"""

from unittest.mock import patch, MagicMock

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'label_mass_print')
class TestLabelMassPrint(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # ── Usuarios ──────────────────────────────────────────────────
        cls.stock_user = cls.env['res.users'].create({
            'name': 'Stock User Test',
            'login': 'stock_user_label_test',
            'groups_id': [(4, cls.env.ref('stock.group_stock_user').id)],
        })
        cls.no_stock_user = cls.env['res.users'].create({
            'name': 'No Stock User Test',
            'login': 'no_stock_user_label_test',
            'groups_id': [],
        })

        # ── Productos (variantes) ─────────────────────────────────────
        categ = cls.env.ref('product.product_category_all')

        cls.product_a = cls.env['product.product'].create({
            'name': 'Producto Test A',
            'type': 'consu',
            'categ_id': categ.id,
            'barcode': 'TEST-A-001',
        })
        cls.product_b = cls.env['product.product'].create({
            'name': 'Producto Test B',
            'type': 'consu',
            'categ_id': categ.id,
            'barcode': 'TEST-B-002',
        })
        cls.product_c = cls.env['product.product'].create({
            'name': 'Producto Test C',
            'type': 'consu',
            'categ_id': categ.id,
        })

        cls.product_a.product_tmpl_id.list_price = 125.0
        cls.product_b.product_tmpl_id.list_price = 80.0
        cls.product_c.product_tmpl_id.list_price = 45.0

        # Producto archivado para tests de validación
        cls.product_archived = cls.env['product.product'].create({
            'name': 'Producto Archivado',
            'type': 'consu',
            'categ_id': categ.id,
            'active': False,
        })

    # ── Helpers ────────────────────────────────────────────────────────

    def _create_wizard(self, lines=None, print_format='2x7xprice', env=None):
        """Crea un wizard label.mass.print con las líneas indicadas."""
        env = env or self.env
        line_vals = []
        for product, qty in (lines or []):
            line_vals.append((0, 0, {
                'product_id': product.id,
                'quantity': qty,
            }))
        return env['label.mass.print'].create({
            'print_format': print_format,
            'line_ids': line_vals,
        })

    # ──────────────────────────────────────────────────────────────────
    # T001 – Creación básica del wizard
    # ──────────────────────────────────────────────────────────────────

    def test_01_wizard_create(self):
        """El wizard se crea sin errores y con los defaults correctos."""
        wizard = self.env['label.mass.print'].create({'print_format': '4x12'})
        self.assertEqual(wizard.print_format, '4x12')
        self.assertFalse(wizard.line_ids)

    # ──────────────────────────────────────────────────────────────────
    # T002 – Agregar líneas genera el mapeo correcto
    # ──────────────────────────────────────────────────────────────────

    def test_02_quantity_by_product(self):
        """_get_quantity_by_product devuelve el dict con claves str correctas."""
        wizard = self._create_wizard([
            (self.product_a, 3),
            (self.product_b, 5),
            (self.product_c, 1),
        ])
        qty_map = wizard._get_quantity_by_product()
        # Las claves deben ser STRING — QWeb usa str(product.id) para consultarlas
        self.assertIsInstance(list(qty_map.keys())[0], str)
        self.assertEqual(qty_map[str(self.product_a.id)], 3)
        self.assertEqual(qty_map[str(self.product_b.id)], 5)
        self.assertEqual(qty_map[str(self.product_c.id)], 1)

    # ──────────────────────────────────────────────────────────────────
    # T003 – Duplicados se acumulan
    # ──────────────────────────────────────────────────────────────────

    def test_03_duplicate_products_accumulate(self):
        """Si el mismo producto aparece dos veces, las cantidades suman."""
        wizard = self._create_wizard([
            (self.product_a, 4),
            (self.product_a, 6),   # mismo producto
        ])
        qty_map = wizard._get_quantity_by_product()
        # Las claves deben ser STRING (str(product.id)) para coincidir con QWeb
        self.assertIn(str(self.product_a.id), qty_map)
        self.assertEqual(qty_map[str(self.product_a.id)], 10)

    # ──────────────────────────────────────────────────────────────────
    # T004 – Constraint: cantidad menor a 1
    # ──────────────────────────────────────────────────────────────────

    def test_04_quantity_constraint_zero(self):
        """qty=0 debe lanzar ValidationError."""
        with self.assertRaises(ValidationError):
            self._create_wizard([(self.product_a, 0)])

    def test_05_quantity_constraint_negative(self):
        """qty negativa debe lanzar ValidationError."""
        with self.assertRaises(ValidationError):
            self._create_wizard([(self.product_a, -5)])

    def test_06_quantity_constraint_positive_ok(self):
        """qty=1 es válido."""
        wizard = self._create_wizard([(self.product_a, 1)])
        self.assertEqual(wizard.line_ids[0].quantity, 1)

    # ──────────────────────────────────────────────────────────────────
    # T005 – Validación: sin líneas
    # ──────────────────────────────────────────────────────────────────

    def test_07_empty_lines_raises_user_error(self):
        """Imprimir sin líneas lanza UserError."""
        wizard = self.env['label.mass.print'].create({'print_format': '2x7xprice'})
        with self.assertRaises(UserError):
            wizard.action_print_labels()

    # ──────────────────────────────────────────────────────────────────
    # T006 – Validación: producto archivado en línea existente
    # ──────────────────────────────────────────────────────────────────

    def test_08_archived_product_raises_user_error(self):
        """Si una línea apunta a un producto archivado, lanza UserError."""
        wizard = self._create_wizard([(self.product_a, 2)])
        # Archivamos el producto después de crear la línea (simula el caso edge)
        self.product_a.write({'active': False})
        with self.assertRaises(UserError):
            wizard._validate_lines()
        # Restaurar para no afectar otros tests
        self.product_a.write({'active': True})

    # ──────────────────────────────────────────────────────────────────
    # T007 – action_print_labels retorna report_action válido
    # ──────────────────────────────────────────────────────────────────

    def test_09_print_labels_returns_report_action(self):
        """
        action_print_labels() debe retornar un dict con type='ir.actions.report'.
        Usamos mock para evitar la generación real del PDF en los tests.
        """
        wizard = self._create_wizard([
            (self.product_b, 2),
            (self.product_c, 3),
        ])

        # Mock de env.ref para no necesitar wkhtmltopdf en CI
        fake_report = MagicMock()
        fake_report.report_action.return_value = {
            'type': 'ir.actions.report',
            'report_name': 'product.report_producttemplatelabel2x7',
            'close_on_report_download': True,
        }

        with patch.object(
            type(self.env['ir.actions.report']),
            '__getitem__',
            return_value=fake_report,
        ):
            with patch.object(wizard.env, 'ref', return_value=fake_report):
                result = wizard.action_print_labels()

        self.assertEqual(result.get('type'), 'ir.actions.report')
        self.assertTrue(result.get('close_on_report_download'))

    # ──────────────────────────────────────────────────────────────────
    # T008 – _build_layout_wizard reemplaza quantity_by_product
    # ──────────────────────────────────────────────────────────────────

    def test_10_build_layout_wizard_replaces_quantities(self):
        """
        _build_layout_wizard() debe devolver un data dict cuyo
        'quantity_by_product' refleje las cantidades de las líneas,
        no custom_quantity=1 del layout temporal.
        """
        wizard = self._create_wizard([
            (self.product_b, 7),
            (self.product_c, 12),
        ])
        _, data = wizard._build_layout_wizard()
        qty_map = data.get('quantity_by_product', {})
        # Las claves deben ser STRING para coincidir con las plantillas QWeb
        self.assertIsInstance(list(qty_map.keys())[0], str)
        self.assertEqual(qty_map.get(str(self.product_b.id)), 7)
        self.assertEqual(qty_map.get(str(self.product_c.id)), 12)
        # Ningún valor debe ser 1 (el custom_quantity dummy del layout)
        self.assertNotIn(1, [v for v in qty_map.values()])

    # ──────────────────────────────────────────────────────────────────
    # T009 – Control de acceso: usuario sin grupo stock no puede crear
    # ──────────────────────────────────────────────────────────────────

    def test_11_no_stock_user_cannot_create_wizard(self):
        """Usuario sin stock.group_stock_user no puede crear el wizard."""
        env_no_stock = self.env['label.mass.print'].with_user(self.no_stock_user)
        with self.assertRaises(AccessError):
            env_no_stock.create({'print_format': '4x12'})

    # ──────────────────────────────────────────────────────────────────
    # T010 – Usuario con grupo stock puede crear el wizard
    # ──────────────────────────────────────────────────────────────────

    def test_12_stock_user_can_create_wizard(self):
        """Usuario con stock.group_stock_user puede crear el wizard."""
        env_stock = self.env['label.mass.print'].with_user(self.stock_user)
        wizard = env_stock.create({'print_format': '4x7xprice'})
        self.assertTrue(wizard.id)

    def test_12_catalog_rejects_fractional_quantity(self):
        """El catálogo no debe truncar cantidades fraccionarias de etiquetas."""
        wizard = self.env['label.mass.print'].create({'print_format': '4x12'})
        with self.assertRaises(ValidationError):
            wizard._update_order_line_info(self.product_a.id, 1.5)

    def test_12_catalog_wizard_sets_company_on_create(self):
        """El botón Catálogo puede guardar un wizard nuevo sin company_id en vals."""
        wizard = self.env['label.mass.print'].create({'print_format': '2x7xprice'})
        self.assertEqual(wizard.company_id, self.env.company)
        action = wizard.action_add_from_catalog()
        self.assertEqual(action['res_model'], 'product.product')
        self.assertEqual(action['context']['order_id'], wizard.id)
        self.assertEqual(action['context']['precision'], self.env.company.currency_id.decimal_places)
        data = wizard._get_product_catalog_order_data(self.product_a)
        self.assertEqual(data[self.product_a.id]['price'], 125.0)

    def test_13_catalog_uses_selected_pricelist_price(self):
        """The catalog uses the selected pricelist instead of showing zero."""
        pricelist = self.env['product.pricelist'].create({
            'name': 'Lista etiquetas de prueba',
            'currency_id': self.env.company.currency_id.id,
            'company_id': self.env.company.id,
        })
        self.env['product.pricelist.item'].create({
            'pricelist_id': pricelist.id,
            'applied_on': '0_product_variant',
            'product_id': self.product_a.id,
            'compute_price': 'fixed',
            'fixed_price': 99.0,
        })
        wizard = self.env['label.mass.print'].create({
            'print_format': '2x7xprice',
            'pricelist_id': pricelist.id,
        })

        data = wizard._get_product_catalog_order_data(self.product_a)
        self.assertEqual(data[self.product_a.id]['price'], 99.0)

    def test_14_existing_catalog_line_shows_price(self):
        """Products already selected keep their catalog price visible."""
        wizard = self._create_wizard([(self.product_a, 2)])
        data = wizard.line_ids._get_product_catalog_lines_data()
        self.assertEqual(data['price'], 125.0)

    # ──────────────────────────────────────────────────────────────────
    # T011 – action_clear_lines elimina todas las líneas
    # ──────────────────────────────────────────────────────────────────

    def test_13_clear_lines(self):
        """action_clear_lines debe dejar el wizard sin líneas."""
        wizard = self._create_wizard([
            (self.product_a, 2),
            (self.product_b, 3),
        ])
        self.assertEqual(len(wizard.line_ids), 2)
        wizard.action_clear_lines()
        self.assertFalse(wizard.line_ids)

    # ──────────────────────────────────────────────────────────────────
    # T012 – Campos computed en línea
    # ──────────────────────────────────────────────────────────────────

    def test_14_line_computed_fields(self):
        """product_name y barcode se propagan desde product_id."""
        wizard = self._create_wizard([(self.product_a, 1)])
        line = wizard.line_ids[0]
        self.assertEqual(line.product_name, self.product_a.display_name)
        self.assertEqual(line.barcode, 'TEST-A-001')

    # ──────────────────────────────────────────────────────────────────
    # T013 – Integración real con QWeb
    # ──────────────────────────────────────────────────────────────────

    def test_15_qweb_report_renders(self):
        """
        Renderiza el reporte QWeb con los datos reales del wizard. Bajo
        --test-enable Odoo devuelve HTML en lugar de ejecutar wkhtmltopdf,
        pero se ejercitan el modelo de reporte y la plantilla QWeb completos.
        """
        wizard = self._create_wizard(
            [(self.product_b, 3), (self.product_c, 2)],
            print_format='2x7xprice',
        )

        # Verificar que _build_layout_wizard resuelve el xml_id correcto
        xml_id, data = wizard._build_layout_wizard()
        self.assertEqual(xml_id, 'product.report_product_template_label_2x7')

        # Verificar claves str en quantity_by_product
        qty_map = data['quantity_by_product']
        self.assertEqual(qty_map[str(self.product_b.id)], 3)
        self.assertEqual(qty_map[str(self.product_c.id)], 2)

        # Verificar que env.ref resuelve el report sin excepción
        report = self.env.ref(xml_id)
        self.assertTrue(report)
        self.assertEqual(report.report_type, 'qweb-pdf')

        # Verificar que report_action retorna dict con type correcto
        action = report.report_action(None, data=data, config=False)
        self.assertEqual(action.get('type'), 'ir.actions.report')
        self.assertIn('report_name', action)
        self.assertIn('data', action)

        content, content_type = report._render_qweb_pdf(
            report.report_name, data=data,
        )
        self.assertEqual(content_type, 'html')
        self.assertTrue(content)
        self.assertIn(self.product_b.display_name.encode(), content)

    # ──────────────────────────────────────────────────────────────────
    # T014 – Integración real con ZPL
    # ──────────────────────────────────────────────────────────────────

    def test_16_zpl_report_renders(self):
        """
        Renderiza el texto ZPL producido por el reporte estándar de stock
        y verifica las marcas mínimas de una etiqueta ZPL válida.
        """
        wizard = self._create_wizard(
            [(self.product_b, 1)],
            print_format='zpl',
        )

        xml_id, data = wizard._build_layout_wizard()
        # stock extiende product.label.layout y resuelve el xml_id ZPL
        self.assertEqual(xml_id, 'stock.label_product_product')

        # Verificar clave str
        self.assertIn(str(self.product_b.id), data['quantity_by_product'])

        # Verificar que env.ref resuelve el report ZPL sin excepción
        report = self.env.ref(xml_id)
        self.assertTrue(report)

        # Verificar que report_action retorna dict correcto
        action = report.report_action(None, data=data, config=False)
        self.assertEqual(action.get('type'), 'ir.actions.report')
        self.assertIn('report_name', action)

        content, content_type = report._render_qweb_text(
            report.report_name, [], data=data,
        )
        self.assertEqual(content_type, 'text')
        self.assertIn(b'^XA', content)
        self.assertIn(b'^XZ', content)
        self.assertIn(self.product_b.display_name.encode(), content)
