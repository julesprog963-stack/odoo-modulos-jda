# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryConfiguration(TransactionCase):
    individual_pin = "7391"
    cyclic_pin = "481206"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.stock_location = cls.env.ref("stock.stock_location_stock")
        cls.company.sudo().write({
            "inventory_default_stock_location_id": cls.stock_location.id,
            "inventory_cyclic_pin_hash": cls.env["res.users"]._crypt_context().hash(
                cls.cyclic_pin
            ),
        })
        suffix = uuid4().hex[:8]
        stock_user_group = cls.env.ref("stock.group_stock_user")
        manager_group = cls.env.ref("stock.group_stock_manager")
        cls.counter = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Inventariador configuración %s" % suffix,
            "login": "inventory-config-counter-%s" % suffix,
            "email": "inventory-config-counter@example.invalid",
            "groups_id": [(6, 0, [stock_user_group.id])],
            "inventory_count_pin": cls.individual_pin,
        })
        cls.manager = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Responsable configuración %s" % suffix,
            "login": "inventory-config-manager-%s" % suffix,
            "email": "inventory-config-manager@example.invalid",
            "groups_id": [(6, 0, [manager_group.id])],
        })
        cls.physical_location = cls._make_physical_location(cls.stock_location)
        cls.route = cls._make_route(cls.stock_location, cls.physical_location)

    @classmethod
    def _make_physical_location(cls, stock_location):
        suffix = uuid4().hex[:8].upper()
        return cls.env["pos.inventory.physical.location"].create({
            "zone": "M",
            "aisle": "Q%s" % suffix,
            "shelf": "A1",
            "stock_location_id": stock_location.id,
            "route_sequence": 9999,
        })

    @classmethod
    def _make_route(cls, stock_location, physical_location):
        return cls.env["pos.inventory.route"].create({
            "name": "Ruta configuración QA %s" % uuid4().hex[:8],
            "company_id": cls.company.id,
            "stock_location_id": stock_location.id,
            "line_ids": [(0, 0, {
                "sequence": 10,
                "physical_location_id": physical_location.id,
            })],
        })

    def _settings(self, **values):
        return self.env["pos.inventory.settings"].with_user(self.manager).create({
            "company_id": self.company.id,
            **values,
        })

    def _make_stock_location(self, company=None):
        suffix = uuid4().hex[:8]
        return self.env["stock.location"].sudo().create({
            "name": "Ubicación QA %s" % suffix,
            "location_id": self.env.ref("stock.stock_location_locations").id,
            "usage": "internal",
            "company_id": (company or self.company).id,
        })

    def _start(self, inventory_type="initial", stock_location=None, cyclic_pin=None):
        location = stock_location or self.stock_location
        return self.env["pos.initial.inventory.session"].start_from_inventory(
            self.individual_pin,
            self.physical_location.name,
            inventory_type,
            location.id,
            self.physical_location.id,
            False,
            cyclic_pin=cyclic_pin,
            route_id=self.route.id,
        )

    def test_settings_are_manager_only_and_prefill_company_configuration(self):
        model = self.env["pos.inventory.settings"]
        with self.assertRaises(AccessError):
            model.with_user(self.counter).default_get([
                "company_id", "default_stock_location_id", "cyclic_pin_configured"
            ])

        settings = model.with_user(self.manager).create({})
        self.assertEqual(settings.company_id, self.company)
        self.assertEqual(settings.default_stock_location_id, self.stock_location)
        self.assertTrue(settings.cyclic_pin_configured)
        self.assertFalse(settings.cyclic_pin)
        self.assertFalse(settings.cyclic_pin_pending_hash)

    def test_capture_configuration_uses_company_default_and_pin_status(self):
        configuration = self.env["pos.initial.inventory.session"].with_user(
            self.counter
        ).get_capture_configuration()

        self.assertEqual(configuration["default_stock_location_id"], self.stock_location.id)
        self.assertTrue(configuration["cyclic_pin_required"])
        self.assertTrue(configuration["cyclic_pin_configured"])

    def test_company_default_location_is_isolated_by_company(self):
        other_company = self.env["res.company"].create({
            "name": "Compañía inventario QA %s" % uuid4().hex[:8],
        })
        other_location = self._make_stock_location(other_company)
        other_company.sudo().inventory_default_stock_location_id = other_location
        self.manager.sudo().write({"company_ids": [(4, other_company.id)]})

        other_configuration = self.env["pos.initial.inventory.session"].with_user(
            self.manager
        ).with_company(other_company).get_capture_configuration()
        base_configuration = self.env["pos.initial.inventory.session"].with_user(
            self.counter
        ).with_company(self.company).get_capture_configuration()

        self.assertEqual(other_configuration["default_stock_location_id"], other_location.id)
        self.assertEqual(base_configuration["default_stock_location_id"], self.stock_location.id)

    def test_start_requires_route_and_rejects_invalid_locations(self):
        sessions = self.env["pos.initial.inventory.session"]
        with self.assertRaises(ValidationError):
            sessions.start_from_inventory(
                self.individual_pin,
                "M-QA-Q9",
                "initial",
                self.stock_location.id,
                False,
                "M-QA-Q9",
            )
        self.assertFalse(self.env["pos.inventory.physical.location"].search([
            ("zone", "=", "M"), ("aisle", "=", "QA"), ("shelf", "=", "Q9"),
            ("stock_location_id", "=", self.stock_location.id),
        ]))

        other_company = self.env["res.company"].create({
            "name": "Compañía ajena QA %s" % uuid4().hex[:8],
        })
        other_location = self._make_stock_location(other_company)
        with self.assertRaises(AccessError):
            self._start(stock_location=other_location)

        sibling_location = self._make_stock_location()
        with self.assertRaises(ValidationError):
            self._start(stock_location=sibling_location)

        supplier_location = self.env.ref("stock.stock_location_suppliers")
        with self.assertRaises(ValidationError):
            self._start(stock_location=supplier_location)

    def test_settings_reject_location_from_another_company_or_non_internal_location(self):
        other_company = self.env["res.company"].create({
            "name": "Compañía ajustes QA %s" % uuid4().hex[:8],
        })
        other_location = self._make_stock_location(other_company)
        with self.assertRaises(ValidationError):
            self._settings(default_stock_location_id=other_location.id).action_save()

        supplier_location = self.env.ref("stock.stock_location_suppliers")
        with self.assertRaises(ValidationError):
            self._settings(default_stock_location_id=supplier_location.id).action_save()

    def test_route_payload_excludes_locations_for_other_stock_locations(self):
        other_location = self._make_stock_location()
        other_physical = self._make_physical_location(other_location)

        route = self.env["pos.inventory.physical.location"].route_payload(
            self.stock_location.id
        )

        route_ids = {item["id"] for item in route}
        self.assertIn(self.physical_location.id, route_ids)
        self.assertNotIn(other_physical.id, route_ids)
        self.assertTrue(all(
            item["stock_location_id"] == self.stock_location.id for item in route
        ))

    def test_generated_session_route_uses_only_the_selected_stock_location(self):
        other_location = self._make_stock_location()
        other_physical = self._make_physical_location(other_location)

        payload = self._start()
        session = self.env["pos.initial.inventory.session"].browse(payload["id"])
        task_locations = session.task_ids.mapped("physical_location_id")

        self.assertIn(self.physical_location, task_locations)
        self.assertNotIn(other_physical, task_locations)
        self.assertTrue(all(
            location.stock_location_id == self.stock_location for location in task_locations
        ))

    def test_initial_inventory_still_starts_without_cyclic_pin(self):
        payload = self._start()
        session = self.env["pos.initial.inventory.session"].browse(payload["id"])

        self.assertEqual(session.inventory_type, "initial")
        self.assertTrue(session._assert_token(payload["token"]))

    def test_cyclic_inventory_requires_the_additional_pin_on_start_and_resume(self):
        model = self.env["pos.initial.inventory.session"]
        with self.assertRaises(AccessError):
            self._start("cyclic")
        with self.assertRaises(AccessError):
            self._start("cyclic", cyclic_pin="000000")

        payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        session = model.browse(payload["id"])
        session.close_session(payload["token"])

        with self.assertRaises(AccessError):
            model.resume_with_pin(self.individual_pin)
        with self.assertRaises(AccessError):
            model.resume_with_pin(self.individual_pin, "000000")
        resumed = model.resume_with_pin(self.individual_pin, self.cyclic_pin)

        self.assertEqual(resumed["state"], "active")
        self.assertNotEqual(resumed["token"], payload["token"])

    def test_cyclic_session_lookup_requires_the_valid_session_token(self):
        payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        model = self.env["pos.initial.inventory.session"].with_user(self.counter)

        self.assertFalse(model.get_active_for_current_user())
        self.assertFalse(model.get_active_for_current_user("wrong-token"))
        self.assertEqual(
            model.get_active_for_current_user(payload["token"])["id"], payload["id"]
        )

    def test_unconfigured_cyclic_pin_fails_closed_for_start(self):
        self.company.sudo().inventory_cyclic_pin_hash = False
        with self.assertRaises(AccessError):
            self._start("cyclic", cyclic_pin=self.cyclic_pin)
        configuration = self.env["pos.initial.inventory.session"].with_user(
            self.counter
        ).get_capture_configuration()
        self.assertFalse(configuration["cyclic_pin_configured"])

    def test_new_pin_is_hashed_and_transient_input_is_cleared(self):
        new_pin = "731945"
        settings = self._settings(cyclic_pin=new_pin)
        pending_hash = settings.cyclic_pin_pending_hash

        self.assertFalse(settings.cyclic_pin)
        self.assertTrue(pending_hash)
        self.assertNotEqual(pending_hash, new_pin)
        settings.action_save()

        self.assertFalse(settings.cyclic_pin)
        self.assertFalse(settings.cyclic_pin_pending_hash)
        self.assertNotEqual(self.company.sudo().inventory_cyclic_pin_hash, new_pin)
        self.company._check_inventory_cyclic_pin(new_pin)
        with self.assertRaises(AccessError):
            self.company._check_inventory_cyclic_pin(self.cyclic_pin)

    def test_saving_only_location_preserves_cyclic_pin_and_session_authorization(self):
        payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        session = self.env["pos.initial.inventory.session"].browse(payload["id"])
        original_hash = self.company.sudo().inventory_cyclic_pin_hash
        other_location = self._make_stock_location()
        settings = self._settings(default_stock_location_id=other_location.id)

        settings.action_save()

        self.assertEqual(self.company.sudo().inventory_cyclic_pin_hash, original_hash)
        self.assertTrue(session.sudo().cyclic_pin_authorized)
        self.assertEqual(
            self.company.sudo().inventory_default_stock_location_id, other_location
        )

    def test_changing_or_clearing_pin_invalidates_open_cyclic_sessions(self):
        payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        session = self.env["pos.initial.inventory.session"].browse(payload["id"])
        self.assertTrue(session.sudo().cyclic_pin_authorized)

        new_pin = "394875"
        self._settings(cyclic_pin=new_pin).action_save()
        self.assertFalse(session.sudo().cyclic_pin_authorized)
        self.assertFalse(
            self.env["pos.initial.inventory.session"].with_user(
                self.counter
            ).get_active_for_current_user(payload["token"])
        )
        with self.assertRaises(AccessError):
            self.env["pos.initial.inventory.session"].resume_with_pin(
                self.individual_pin, self.cyclic_pin
            )

        resumed = self.env["pos.initial.inventory.session"].resume_with_pin(
            self.individual_pin, new_pin
        )
        self.assertTrue(session.sudo().cyclic_pin_authorized)
        self.assertNotEqual(resumed["token"], payload["token"])

        settings = self._settings(clear_cyclic_pin=True)
        settings.action_save()
        self.assertFalse(session.sudo().cyclic_pin_authorized)
        self.assertFalse(self.company.sudo().inventory_cyclic_pin_hash)
        with self.assertRaises(AccessError):
            self.env["pos.initial.inventory.session"].resume_with_pin(
                self.individual_pin, new_pin
            )

    def test_active_cyclic_session_can_be_reauthorized_after_pin_change(self):
        payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        session = self.env["pos.initial.inventory.session"].browse(payload["id"])
        new_pin = "394875"
        self._settings(cyclic_pin=new_pin).action_save()
        self.assertFalse(session.sudo().cyclic_pin_authorized)

        resumed = self._start("cyclic", cyclic_pin=new_pin)

        self.assertEqual(resumed["id"], payload["id"])
        self.assertNotEqual(resumed["token"], payload["token"])
        self.assertTrue(session.sudo().cyclic_pin_authorized)
