# -*- coding: utf-8 -*-

from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInventoryPinOptions(TransactionCase):
    initial_personal_pin = "7391"
    cyclic_personal_pin = "5814"
    cyclic_pin = "481206"
    initial_pin = "628413"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.stock_location = cls.env.ref("stock.stock_location_stock")
        cls.cyclic_hash = cls.env["res.users"]._crypt_context().hash(cls.cyclic_pin)
        cls.company.sudo().write({
            "inventory_default_stock_location_id": cls.stock_location.id,
            "inventory_cyclic_pin_enabled": True,
            "inventory_cyclic_pin_hash": cls.cyclic_hash,
            "inventory_initial_pin_enabled": False,
            "inventory_initial_pin_hash": False,
        })

        suffix = uuid4().hex[:8]
        stock_user_group = cls.env.ref("stock.group_stock_user")
        manager_group = cls.env.ref("stock.group_stock_manager")
        cls.initial_counter = cls._make_counter(
            "initial", cls.initial_personal_pin, stock_user_group, suffix
        )
        cls.cyclic_counter = cls._make_counter(
            "cyclic", cls.cyclic_personal_pin, stock_user_group, suffix
        )
        cls.manager = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Responsable PIN QA %s" % suffix,
            "login": "inventory-pin-manager-%s" % suffix,
            "email": "inventory-pin-manager@example.invalid",
            "groups_id": [(6, 0, [manager_group.id])],
        })
        cls.physical_location = cls.env["pos.inventory.physical.location"].create({
            "zone": "M",
            "aisle": "PIN%s" % suffix.upper(),
            "shelf": "QA",
            "stock_location_id": cls.stock_location.id,
            "route_sequence": 9999,
        })
        cls.route = cls.env["pos.inventory.route"].create({
            "name": "Ruta opciones PIN QA %s" % suffix,
            "company_id": cls.company.id,
            "stock_location_id": cls.stock_location.id,
            "line_ids": [(0, 0, {
                "sequence": 10,
                "physical_location_id": cls.physical_location.id,
            })],
        })

    @classmethod
    def _make_counter(cls, kind, pin, group, suffix):
        return cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Inventariador %s PIN QA %s" % (kind, suffix),
            "login": "inventory-pin-%s-%s" % (kind, suffix),
            "email": "inventory-pin-%s@example.invalid" % kind,
            "groups_id": [(6, 0, [group.id])],
            "inventory_count_pin": pin,
        })

    def _settings(self, **values):
        defaults = {
            "company_id": self.company.id,
            "default_stock_location_id": self.stock_location.id,
            "cyclic_pin_enabled": self.company.sudo().inventory_cyclic_pin_enabled,
            "initial_pin_enabled": self.company.sudo().inventory_initial_pin_enabled,
        }
        defaults.update(values)
        return self.env["pos.inventory.settings"].with_user(self.manager).create(defaults)

    def _start(self, inventory_type, cyclic_pin=False, initial_pin=False):
        personal_pin = (
            self.cyclic_personal_pin if inventory_type == "cyclic"
            else self.initial_personal_pin
        )
        return self.env["pos.initial.inventory.session"].start_from_inventory(
            personal_pin,
            self.physical_location.name,
            inventory_type,
            self.stock_location.id,
            self.physical_location.id,
            False,
            cyclic_pin=cyclic_pin,
            initial_pin=initial_pin,
            route_id=self.route.id,
        )

    def test_company_pin_options_have_independent_defaults_and_scope(self):
        fresh_company = self.env["res.company"].create({
            "name": "Compañía opciones PIN QA %s" % uuid4().hex[:8],
        })
        self.assertTrue(fresh_company.inventory_cyclic_pin_enabled)
        self.assertFalse(fresh_company.inventory_initial_pin_enabled)

        other_cyclic_pin = "246810"
        other_initial_pin = "135790"
        other_company = self.env["res.company"].create({
            "name": "Compañía aislamiento PIN QA %s" % uuid4().hex[:8],
        })
        base_initial_pin = "975310"
        self.company.sudo().write({
            "inventory_initial_pin_enabled": True,
            "inventory_initial_pin_hash": self.env["res.users"]._crypt_context().hash(base_initial_pin),
        })
        other_company.sudo().write({
            "inventory_cyclic_pin_enabled": True,
            "inventory_cyclic_pin_hash": self.env["res.users"]._crypt_context().hash(other_cyclic_pin),
            "inventory_initial_pin_enabled": True,
            "inventory_initial_pin_hash": self.env["res.users"]._crypt_context().hash(other_initial_pin),
        })
        self.manager.sudo().write({"company_ids": [(4, other_company.id)]})

        sessions = self.env["pos.initial.inventory.session"].with_user(self.manager)
        other_config = sessions.with_company(other_company).get_capture_configuration()
        base_config = sessions.with_company(self.company).get_capture_configuration()

        self.assertTrue(other_config["cyclic_pin_required"])
        self.assertTrue(other_config["cyclic_pin_configured"])
        self.assertTrue(other_config["initial_pin_required"])
        self.assertTrue(other_config["initial_pin_configured"])
        self.assertTrue(base_config["cyclic_pin_required"])
        self.assertTrue(base_config["cyclic_pin_configured"])
        self.assertTrue(base_config["initial_pin_required"])
        self.assertTrue(base_config["initial_pin_configured"])
        other_company._check_inventory_authorization_pin("initial", other_initial_pin)
        with self.assertRaises(AccessError):
            self.company._check_inventory_authorization_pin("initial", other_initial_pin)
        with self.assertRaises(AccessError):
            other_company._check_inventory_authorization_pin("initial", base_initial_pin)

    def test_initial_pin_is_hashed_separately_and_cleared_from_wizard(self):
        original_cyclic_hash = self.company.sudo().inventory_cyclic_pin_hash
        settings = self._settings(
            initial_pin_enabled=True,
            initial_pin=self.initial_pin,
        )
        pending_hash = settings.initial_pin_pending_hash

        self.assertFalse(settings.initial_pin)
        self.assertTrue(pending_hash)
        self.assertNotEqual(pending_hash, self.initial_pin)
        settings.action_save()

        company = self.company.sudo()
        self.assertFalse(settings.initial_pin)
        self.assertFalse(settings.initial_pin_pending_hash)
        self.assertEqual(company.inventory_cyclic_pin_hash, original_cyclic_hash)
        self.assertNotEqual(company.inventory_initial_pin_hash, self.initial_pin)
        company._check_inventory_authorization_pin("initial", self.initial_pin)
        with self.assertRaises(AccessError):
            company._check_inventory_authorization_pin("initial", "000000")

        configuration = self.env["pos.initial.inventory.session"].get_capture_configuration()
        self.assertTrue(configuration["initial_pin_required"])
        self.assertTrue(configuration["initial_pin_configured"])

    def test_disabled_pin_options_allow_start_and_recovery_without_extra_pins(self):
        self._settings(
            cyclic_pin_enabled=False,
            initial_pin_enabled=False,
            cyclic_pin=self.cyclic_pin,
            initial_pin=self.initial_pin,
        ).action_save()

        initial_payload = self._start("initial")
        cyclic_payload = self._start("cyclic")
        sessions = self.env["pos.initial.inventory.session"]
        initial_session = sessions.browse(initial_payload["id"])
        cyclic_session = sessions.browse(cyclic_payload["id"])

        self.assertTrue(initial_session._assert_token(initial_payload["token"]))
        self.assertTrue(cyclic_session._assert_token(cyclic_payload["token"]))
        self.assertEqual(
            sessions.with_user(self.initial_counter).get_active_for_current_user()["id"],
            initial_session.id,
        )
        initial_session.pause_session(initial_payload["token"])
        cyclic_session.pause_session(cyclic_payload["token"])

        resumed_initial = sessions.resume_with_pin(self.initial_personal_pin)
        resumed_cyclic = sessions.resume_with_pin(self.cyclic_personal_pin)
        self.assertEqual(resumed_initial["id"], initial_session.id)
        self.assertEqual(resumed_cyclic["id"], cyclic_session.id)
        self.assertNotEqual(resumed_initial["token"], initial_payload["token"])
        self.assertNotEqual(resumed_cyclic["token"], cyclic_payload["token"])

    def test_enabled_initial_pin_is_required_on_start_recovery_and_token_lookup(self):
        self._settings(
            initial_pin_enabled=True,
            initial_pin=self.initial_pin,
        ).action_save()
        sessions = self.env["pos.initial.inventory.session"]

        with self.assertRaises(AccessError):
            self._start("initial")
        with self.assertRaises(AccessError):
            self._start("initial", initial_pin="000000")

        payload = self._start("initial", initial_pin=self.initial_pin)
        session = sessions.browse(payload["id"])
        operator_sessions = sessions.with_user(self.initial_counter)
        self.assertTrue(session._assert_token(payload["token"]))
        self.assertFalse(operator_sessions.get_active_for_current_user())
        self.assertFalse(operator_sessions.get_active_for_current_user("wrong-token"))
        self.assertEqual(
            operator_sessions.get_active_for_current_user(payload["token"])["id"],
            session.id,
        )

        session.pause_session(payload["token"])
        with self.assertRaises(AccessError):
            sessions.resume_with_pin(self.initial_personal_pin)
        with self.assertRaises(AccessError):
            sessions.resume_with_pin(self.initial_personal_pin, initial_pin="000000")
        resumed = sessions.resume_with_pin(
            self.initial_personal_pin, initial_pin=self.initial_pin
        )

        self.assertEqual(resumed["state"], "active")
        self.assertNotEqual(resumed["token"], payload["token"])
        self.assertTrue(session.sudo().initial_pin_authorized)
        with self.assertRaises(AccessError):
            session._assert_token(payload["token"])

    def test_initial_enable_and_pin_change_revoke_only_initial_authorization(self):
        # Store an initial PIN while its requirement is disabled, then enable it
        # after both inventory types have active sessions.
        self._settings(initial_pin=self.initial_pin).action_save()
        initial_payload = self._start("initial")
        cyclic_payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        sessions = self.env["pos.initial.inventory.session"]
        initial_session = sessions.browse(initial_payload["id"])
        cyclic_session = sessions.browse(cyclic_payload["id"])

        self._settings(initial_pin_enabled=True).action_save()
        self.assertFalse(initial_session.sudo().initial_pin_authorized)
        self.assertTrue(cyclic_session.sudo().cyclic_pin_authorized)
        with self.assertRaises(AccessError):
            initial_session._assert_token(initial_payload["token"])
        self.assertTrue(cyclic_session._assert_token(cyclic_payload["token"]))
        self.assertFalse(
            sessions.with_user(self.initial_counter).get_active_for_current_user(
                initial_payload["token"]
            )
        )

        resumed = sessions.resume_with_pin(
            self.initial_personal_pin, initial_pin=self.initial_pin
        )
        self.assertEqual(resumed["id"], initial_session.id)
        self.assertNotEqual(resumed["token"], initial_payload["token"])
        self.assertTrue(initial_session.sudo().initial_pin_authorized)

        new_initial_pin = "524681"
        self._settings(initial_pin=new_initial_pin).action_save()
        self.assertFalse(initial_session.sudo().initial_pin_authorized)
        self.assertTrue(cyclic_session.sudo().cyclic_pin_authorized)
        with self.assertRaises(AccessError):
            initial_session._assert_token(resumed["token"])
        with self.assertRaises(AccessError):
            sessions.resume_with_pin(self.initial_personal_pin, initial_pin=self.initial_pin)

        reauthorized = sessions.resume_with_pin(
            self.initial_personal_pin, initial_pin=new_initial_pin
        )
        self.assertNotEqual(reauthorized["token"], resumed["token"])
        self.assertTrue(initial_session.sudo().initial_pin_authorized)
        self.assertTrue(cyclic_session._assert_token(cyclic_payload["token"]))

    def test_cyclic_toggle_disables_extra_pin_then_requires_reauthorization_when_enabled(self):
        initial_payload = self._start("initial")
        cyclic_payload = self._start("cyclic", cyclic_pin=self.cyclic_pin)
        sessions = self.env["pos.initial.inventory.session"]
        initial_session = sessions.browse(initial_payload["id"])
        cyclic_session = sessions.browse(cyclic_payload["id"])

        self._settings(cyclic_pin_enabled=False).action_save()
        self.assertFalse(cyclic_session.sudo().cyclic_pin_authorized)
        self.assertTrue(initial_session.sudo().initial_pin_authorized)
        # Once disabled, the extra PIN is no longer needed for the existing token.
        self.assertTrue(cyclic_session._assert_token(cyclic_payload["token"]))
        self.assertTrue(initial_session._assert_token(initial_payload["token"]))

        self._settings(cyclic_pin_enabled=True).action_save()
        with self.assertRaises(AccessError):
            cyclic_session._assert_token(cyclic_payload["token"])
        self.assertTrue(initial_session._assert_token(initial_payload["token"]))
        resumed = sessions.resume_with_pin(
            self.cyclic_personal_pin, cyclic_pin=self.cyclic_pin
        )

        self.assertEqual(resumed["id"], cyclic_session.id)
        self.assertNotEqual(resumed["token"], cyclic_payload["token"])
        self.assertTrue(cyclic_session.sudo().cyclic_pin_authorized)
