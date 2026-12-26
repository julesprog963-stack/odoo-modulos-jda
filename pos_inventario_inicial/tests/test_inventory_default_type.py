# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryDefaultType(TransactionCase):
    personal_pin = "842691"
    cyclic_pin = "481206"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.stock_location = cls.env.ref("stock.stock_location_stock")
        cls.company.sudo().write({
            "inventory_default_type": "initial",
            "inventory_default_stock_location_id": cls.stock_location.id,
            "inventory_cyclic_pin_enabled": True,
            "inventory_cyclic_pin_hash": cls.env["res.users"]._crypt_context().hash(
                cls.cyclic_pin
            ),
        })

        suffix = uuid4().hex[:8]
        stock_user_group = cls.env.ref("stock.group_stock_user")
        manager_group = cls.env.ref("stock.group_stock_manager")
        cls.counter = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Inventariador tipo QA %s" % suffix,
            "login": "inventory-default-counter-%s" % suffix,
            "email": "inventory-default-counter@example.invalid",
            "groups_id": [(6, 0, [stock_user_group.id])],
            "inventory_count_pin": cls.personal_pin,
        })
        cls.manager = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Responsable tipo QA %s" % suffix,
            "login": "inventory-default-manager-%s" % suffix,
            "email": "inventory-default-manager@example.invalid",
            "groups_id": [(6, 0, [manager_group.id])],
        })
        cls.physical_location = cls.env["pos.inventory.physical.location"].create({
            "zone": "M",
            "aisle": "DEF%s" % suffix.upper(),
            "shelf": "A1",
            "stock_location_id": cls.stock_location.id,
            "route_sequence": 9999,
        })
        cls.route = cls.env["pos.inventory.route"].create({
            "name": "Ruta default type QA %s" % suffix,
            "company_id": cls.company.id,
            "stock_location_id": cls.stock_location.id,
            "line_ids": [(0, 0, {
                "sequence": 10,
                "physical_location_id": cls.physical_location.id,
            })],
        })

    def _settings(self, company=None, **values):
        company = company or self.company
        defaults = {
            "company_id": company.id,
            "default_inventory_type": company.sudo().inventory_default_type,
            "default_stock_location_id": company.sudo().inventory_default_stock_location_id.id,
            "cyclic_pin_enabled": company.sudo().inventory_cyclic_pin_enabled,
            "initial_pin_enabled": company.sudo().inventory_initial_pin_enabled,
        }
        defaults.update(values)
        return self.env["pos.inventory.settings"].with_user(self.manager).with_company(
            company
        ).create(defaults)

    def test_new_company_defaults_to_initial_count(self):
        company = self.env["res.company"].create({
            "name": "Compañía default inicial QA %s" % uuid4().hex[:8],
        })

        self.assertEqual(company.sudo().inventory_default_type, "initial")

    def test_saving_and_reopening_wizard_preserves_each_default(self):
        model = self.env["pos.inventory.settings"].with_user(self.manager).with_company(
            self.company
        )
        for inventory_type in ("initial", "cyclic"):
            settings = self._settings(default_inventory_type=inventory_type)
            settings.action_save()

            self.assertEqual(
                self.company.sudo().inventory_default_type, inventory_type
            )
            reopened_values = model.default_get(["default_inventory_type"])
            self.assertEqual(reopened_values["default_inventory_type"], inventory_type)

    def test_company_default_and_capture_configuration_are_isolated(self):
        other_company = self.env["res.company"].create({
            "name": "Compañía default aislada QA %s" % uuid4().hex[:8],
        })
        other_company.sudo().inventory_default_type = "cyclic"
        self.manager.sudo().write({"company_ids": [(4, other_company.id)]})

        session_model = self.env["pos.initial.inventory.session"].with_user(self.manager)
        base_config = session_model.with_company(self.company).get_capture_configuration()
        other_config = session_model.with_company(other_company).get_capture_configuration()
        other_settings = self.env["pos.inventory.settings"].with_user(
            self.manager
        ).with_company(other_company).default_get(["default_inventory_type"])

        self.assertEqual(base_config["default_inventory_type"], "initial")
        self.assertEqual(other_config["default_inventory_type"], "cyclic")
        self.assertEqual(other_settings["default_inventory_type"], "cyclic")

    def test_non_manager_cannot_save_the_default(self):
        settings = self._settings(default_inventory_type="cyclic")

        with self.assertRaises(AccessError):
            settings.with_user(self.counter).action_save()

        self.assertEqual(self.company.sudo().inventory_default_type, "initial")

    def test_cyclic_default_does_not_bypass_its_additional_pin(self):
        self.company.sudo().inventory_default_type = "cyclic"
        configuration = self.env["pos.initial.inventory.session"].with_user(
            self.counter
        ).get_capture_configuration()
        sessions = self.env["pos.initial.inventory.session"]
        start_args = (
            self.personal_pin,
            self.physical_location.name,
            "cyclic",
            self.stock_location.id,
            self.physical_location.id,
            False,
        )

        self.assertEqual(configuration["default_inventory_type"], "cyclic")
        self.assertTrue(configuration["cyclic_pin_required"])
        self.assertTrue(configuration["cyclic_pin_configured"])
        with self.assertRaises(AccessError):
            sessions.start_from_inventory(*start_args, route_id=self.route.id)
        with self.assertRaises(AccessError):
            sessions.start_from_inventory(
                *start_args, cyclic_pin="000000", route_id=self.route.id
            )

        payload = sessions.start_from_inventory(
            *start_args, cyclic_pin=self.cyclic_pin, route_id=self.route.id
        )
        session = sessions.browse(payload["id"])
        self.assertEqual(session.inventory_type, "cyclic")
        self.assertTrue(session._assert_token(payload["token"]))
