import xml.etree.ElementTree as ET
from datetime import datetime

from odoo.tests.common import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestZkAdms(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.emp_a = cls.env["hr.employee"].create({
            "name": "Empleado Prueba ZK A",
            "zk_pin": "990101",
            "tz": "America/Mexico_City",
        })
        cls.emp_b = cls.env["hr.employee"].create({
            "name": "Empleado Prueba ZK B",
            "zk_pin": "990202",
            "tz": "America/Mexico_City",
        })

    def test_01_handshake_and_push_v4_endpoints(self):
        res = self.url_open("/iclock/cdata?SN=SENSEFACE01&options=all&pushver=2.4.1")
        self.assertEqual(res.status_code, 200)
        self.assertIn("GET OPTION FROM: SENSEFACE01", res.text)
        self.assertIn("Delay=15", res.text)

        device = self.env["zk.device"].search([("sn", "=", "SENSEFACE01")], limit=1)
        self.assertTrue(device)
        self.assertEqual(device.connection_state, "online")

        reg_res = self.url_open("/iclock/registry?SN=SENSEFACE01", data="DeviceType=att")
        self.assertEqual(reg_res.status_code, 200)
        self.assertIn(f"RegistryCode={device.registry_code}", reg_res.text)

        push_res = self.url_open("/iclock/push?SN=SENSEFACE01", data="")
        self.assertEqual(push_res.status_code, 200)
        self.assertIn("Realtime=1", push_res.text)

    def test_02_four_punches_and_idempotency(self):
        self.url_open("/iclock/cdata?SN=SENSEFACE02&options=all")
        payload = (
            "990101\t2026-12-10 09:00:00\t0\t15\t0\n"
            "990101\t2026-12-10 14:00:00\t0\t15\t0\n"
            "990101\t2026-12-10 15:00:00\t0\t1\t0\n"
            "990101\t2026-12-10 19:00:00\t0\t15\t0\n"
        )
        res = self.url_open(
            "/iclock/cdata?SN=SENSEFACE02&table=ATTLOG&Stamp=1001",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.text.strip(), "OK: 4")

        device = self.env["zk.device"].search([("sn", "=", "SENSEFACE02")], limit=1)
        self.assertEqual(device.attlog_stamp, "1001")

        logs = self.env["zk.attendance.log"].search([
            ("device_id", "=", device.id),
            ("employee_id", "=", self.emp_a.id),
        ], order="punch_time asc")
        self.assertEqual(len(logs), 4)
        self.assertEqual(logs[0].verify_method, "face")
        self.assertEqual(logs[2].verify_method, "fingerprint")
        # 09:00 America/Mexico_City == 15:00 UTC
        self.assertEqual(logs[0].punch_time, datetime(2026, 12, 10, 15, 0, 0))

        attendances = self.env["hr.attendance"].search([
            ("employee_id", "=", self.emp_a.id),
            ("zk_device_id", "=", device.id),
        ], order="check_in asc")
        self.assertEqual(len(attendances), 2)
        self.assertEqual(attendances[0].check_in, datetime(2026, 12, 10, 15, 0, 0))
        self.assertEqual(attendances[0].check_out, datetime(2026, 12, 10, 20, 0, 0))
        self.assertAlmostEqual(attendances[0].worked_hours, 5.0, places=2)
        self.assertEqual(attendances[1].check_in, datetime(2026, 12, 10, 21, 0, 0))
        self.assertEqual(attendances[1].check_out, datetime(2026, 12, 11, 1, 0, 0))
        self.assertAlmostEqual(attendances[1].worked_hours, 4.0, places=2)

        # Re-envío duplicado no crea registros extra
        res_dup = self.url_open(
            "/iclock/cdata?SN=SENSEFACE02&table=ATTLOG&Stamp=1001",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(res_dup.status_code, 200)
        self.assertEqual(
            self.env["zk.attendance.log"].search_count([("device_id", "=", device.id)]),
            4,
        )

    def test_03_debounce_variable_day_and_missing_checkout_recovery(self):
        self.url_open("/iclock/cdata?SN=SENSEFACE03&options=all")
        payload = (
            "990202\t2026-12-11 09:00:00\t0\t15\t0\n"
            "990202\t2026-12-11 09:00:25\t0\t15\t0\n"
            "990202\t2026-12-11 14:30:00\t0\t15\t0\n"
            "990202\t2026-12-12 09:05:00\t0\t15\t0\n"
            "990202\t2026-12-13 09:00:00\t0\t15\t0\n"
        )
        res = self.url_open(
            "/iclock/cdata?SN=SENSEFACE03&table=ATTLOG",
            data=payload.encode("utf-8"),
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.text.strip(), "OK: 5")

        logs = self.env["zk.attendance.log"].search([
            ("employee_id", "=", self.emp_b.id),
        ], order="punch_time asc")
        self.assertEqual(len(logs), 5)
        self.assertEqual(logs[1].state, "duplicate")

        attendances = self.env["hr.attendance"].search([
            ("employee_id", "=", self.emp_b.id),
        ], order="check_in asc")
        # 2026-12-11 (09:00-14:30), 2026-12-12 (olvidó salida -> cerrada en 0h), 2026-12-13 (abierta)
        self.assertEqual(len(attendances), 3)
        self.assertFalse(attendances[0].zk_incomplete_checkout)
        self.assertTrue(attendances[1].zk_incomplete_checkout)
        self.assertEqual(attendances[1].worked_hours, 0.0)
        self.assertFalse(attendances[2].check_out)

    def test_04_unmapped_pin_and_keyvalue_rtlog_and_commands(self):
        self.url_open("/iclock/cdata?SN=SENSEFACE04&options=all")
        rtlog = "time=2026-12-14 08:45:00\tpin=990999\tinoutstatus=0\tverifytype=15\n"
        res = self.url_open(
            "/iclock/cdata?SN=SENSEFACE04&table=rtlog",
            data=rtlog.encode("utf-8"),
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.text.strip(), "OK: 1")

        log = self.env["zk.attendance.log"].search([("pin", "=", "990999")], limit=1)
        self.assertTrue(log)
        self.assertEqual(log.state, "pending_employee")
        self.assertEqual(log.verify_method, "face")

        emp_c = self.env["hr.employee"].create({
            "name": "Empleado Prueba ZK C",
            "zk_pin": "990999",
            "tz": "America/Mexico_City",
        })
        device = self.env["zk.device"].search([("sn", "=", "SENSEFACE04")], limit=1)
        device.action_reprocess_pending_logs()

        self.assertEqual(log.state, "processed")
        self.assertEqual(log.employee_id, emp_c)
        self.assertTrue(log.attendance_id)

        # Cola de comandos ADMS
        device.action_queue_info_command()
        poll_res = self.url_open("/iclock/getrequest?SN=SENSEFACE04")
        self.assertEqual(poll_res.status_code, 200)
        self.assertIn(":INFO", poll_res.text)

        cmd = device.command_ids[:1]
        self.assertEqual(cmd.state, "sent")
        cmd_res = self.url_open(
            "/iclock/devicecmd?SN=SENSEFACE04",
            data=f"ID={cmd.id}&Return=0&FWVersion=Ver 8.0.4&DeviceName=SenseFace 2A".encode("utf-8"),
        )
        self.assertEqual(cmd_res.status_code, 200)
        self.assertEqual(cmd.state, "done")
        self.assertEqual(device.fw_version, "Ver 8.0.4")
        self.assertEqual(device.device_model, "SenseFace 2A")

        # Restricción IP opcional
        device.allowed_ip = "192.168.1.250"
        blocked = self.url_open("/iclock/getrequest?SN=SENSEFACE04")
        self.assertEqual(blocked.status_code, 403)

    def test_05_userinfo_sync_and_employee_link(self):
        self.url_open("/iclock/cdata?SN=SENSEFACE05&options=all")
        device = self.env["zk.device"].search([("sn", "=", "SENSEFACE05")], limit=1)
        device.action_queue_userinfo_command()

        poll_res = self.url_open("/iclock/getrequest?SN=SENSEFACE05&INFO=ZAM70-NF24HA-Ver3.3.12,1,0,0")
        self.assertEqual(poll_res.status_code, 200)
        self.assertIn("DATA QUERY USERINFO", poll_res.text)
        self.assertEqual(device.fw_version, "ZAM70-NF24HA-Ver3.3.12")

        operlog = (
            "USER PIN=990501\tName=Diego Villacres\tPri=0\tPasswd=\tCard=123456\tGrp=1\n"
            "USER PIN=990502\tName=Brenda Andrade\tPri=0\tPasswd=\tCard=\tGrp=1\n"
        )
        res = self.url_open(
            "/iclock/cdata?SN=SENSEFACE05&table=OPERLOG&Stamp=9999",
            data=operlog.encode("utf-8"),
        )
        self.assertEqual(res.status_code, 200)

        users = self.env["zk.device.user"].search([("device_id", "=", device.id)], order="pin asc")
        self.assertEqual(len(users), 2)
        self.assertEqual(users[0].name, "Diego Villacres")
        expected_label = "990501 - Diego Villacres"
        if self.env["zk.device"].sudo().search_count([]) > 1:
            expected_label = f"{expected_label} ({device.name})"
        self.assertEqual(users[0].display_name, expected_label)
        self.assertEqual(users[1].card_no, "")

        found = self.env["zk.device.user"].name_search("Villacres", args=[("employee_id", "=", False)])
        self.assertTrue(any(rec_id == users[0].id for rec_id, _label in found))

        # Checada previa sin vincular muestra el nombre del reloj y se vincula al seleccionar zk_device_user_id en el empleado
        self.url_open(
            "/iclock/cdata?SN=SENSEFACE05&table=ATTLOG",
            data=b"990501\t2026-12-16 09:00:00\t0\t15\t0\n",
        )
        log = self.env["zk.attendance.log"].search([("device_id", "=", device.id), ("pin", "=", "990501")], limit=1)
        self.assertEqual(log.device_user_name, "Diego Villacres")
        self.assertEqual(log.state, "pending_employee")

        emp_d = self.env["hr.employee"].create({"name": "Diego Villacres", "tz": "America/Mexico_City"})
        emp_d.zk_device_user_id = users[0]
        self.assertEqual(emp_d.zk_pin, "990501")
        self.assertEqual(users[0].employee_id, emp_d)
        self.assertEqual(log.state, "processed")
        self.assertTrue(log.attendance_id)

        # Ya no aparece como pendiente de asignar
        pending = self.env["zk.device.user"].search([("device_id", "=", device.id), ("employee_id", "=", False)])
        self.assertNotIn(users[0], pending)
        self.assertIn(users[1], pending)

        # Al limpiar zk_device_user_id se libera el PIN
        emp_d.zk_device_user_id = False
        self.assertFalse(emp_d.zk_pin)
        self.assertFalse(users[0].employee_id)

        # La ficha del empleado solo muestra Usuario en Checador (sin ID/PIN redundante)
        emp_views = self.env["hr.employee"].get_views([
            (self.env.ref("hr.view_employee_form").id, "form"),
        ])
        emp_root = ET.fromstring(emp_views["views"]["form"]["arch"])
        emp_fields = {el.attrib.get("name") for el in emp_root.findall(".//field")}
        self.assertIn("zk_device_user_id", emp_fields)
        self.assertNotIn("zk_pin", emp_fields)

    def test_06_attendance_tree_uses_readable_datetime_widget(self):
        views = self.env["hr.attendance"].get_views([
            (self.env.ref("hr_attendance.view_attendance_tree").id, "list"),
        ])
        arch = views["views"]["list"]["arch"]
        root = ET.fromstring(arch)
        fields_by_name = {el.attrib.get("name"): el.attrib for el in root.findall(".//field")}
        self.assertEqual(fields_by_name["check_in"].get("widget"), "zk_readable_datetime")
        self.assertEqual(fields_by_name["check_out"].get("widget"), "zk_readable_datetime")

        att_8_to_530 = self.env["hr.attendance"].create({
            "employee_id": self.emp_a.id,
            "check_in": datetime(2026, 12, 14, 14, 0, 0),   # 08:00 am Mexico City (lunes)
            "check_out": datetime(2026, 12, 14, 23, 30, 0), # 05:30 pm Mexico City (lunes)
        })
        self.assertAlmostEqual(att_8_to_530.worked_hours, 9.5, places=2)

    def test_07_attendance_dashboard_cards(self):
        self.url_open("/iclock/cdata?SN=SENSEFACE07&options=all")
        payload = (
            "990101\t2026-12-13 09:00:00\t0\t15\t0\n"
            "990101\t2026-12-13 13:00:00\t0\t15\t0\n"
            "990101\t2026-12-15 08:08:00\t0\t15\t0\n"
            "990101\t2026-12-15 14:03:00\t0\t15\t0\n"
            "990101\t2026-12-15 15:59:00\t0\t15\t0\n"
            "990101\t2026-12-15 19:31:00\t0\t15\t0\n"
        )
        self.url_open("/iclock/cdata?SN=SENSEFACE07&table=ATTLOG", data=payload.encode("utf-8"))

        data = self.env["hr.attendance"].attendance_dashboard_data(
            employee_id=self.emp_a.id,
            date_from="2026-12-14",
            date_to="2026-12-20",
        )
        self.assertEqual(data["total"], 1)
        card = data["items"][0]
        self.assertEqual(card["employee_name"], "Empleado Prueba ZK A")
        self.assertEqual(card["day_label"], "Martes 15 dic 2026")
        self.assertEqual(card["total_hhmm"], "09:27")
        self.assertEqual(card["total_human"], "9 h 27 min")
        self.assertEqual(card["shift_count"], 2)
        self.assertEqual(card["status"], "complete")
        self.assertEqual(card["shifts"][0]["check_in_label"], "Martes 15 dic 2026, 8:08 am")
        self.assertEqual(card["shifts"][0]["check_out_label"], "Martes 15 dic 2026, 2:03 pm")
        self.assertEqual(card["shifts"][1]["check_in_label"], "Martes 15 dic 2026, 3:59 pm")
        self.assertEqual(card["shifts"][1]["check_out_label"], "Martes 15 dic 2026, 7:31 pm")

        prev_week = self.env["hr.attendance"].attendance_dashboard_data(
            employee_id=self.emp_a.id,
            date_from="2026-12-07",
            date_to="2026-12-13",
        )
        self.assertEqual(prev_week["total"], 1)
        self.assertEqual(prev_week["items"][0]["work_date"], "2026-12-13")

        all_dates = self.env["hr.attendance"].attendance_dashboard_data(employee_id=self.emp_a.id)
        self.assertEqual(all_dates["total"], 2)

    def test_08_lunch_period_preserved_and_not_deducted(self):
        cal = self.env["resource.calendar"].create({
            "name": "Calendario Prueba Comida",
            "tz": "America/Mexico_City",
            "attendance_ids": [
                (0, 0, {"name": "Lunes AM", "dayofweek": "0", "hour_from": 8.0, "hour_to": 14.0, "day_period": "morning"}),
                (0, 0, {"name": "Comida", "dayofweek": "0", "hour_from": 14.0, "hour_to": 15.0, "day_period": "lunch"}),
                (0, 0, {"name": "Lunes PM", "dayofweek": "0", "hour_from": 15.0, "hour_to": 17.5, "day_period": "afternoon"}),
            ],
        })
        lunch_lines = cal.attendance_ids.filtered(lambda l: l.day_period == "lunch")
        self.assertEqual(len(lunch_lines), 1)
        emp = self.env["hr.employee"].create({
            "name": "Empleado Calendario Comida",
            "resource_calendar_id": cal.id,
            "tz": "America/Mexico_City",
        })
        att = self.env["hr.attendance"].create({
            "employee_id": emp.id,
            "check_in": datetime(2026, 12, 14, 14, 0, 0),   # 08:00 am MX (lunes)
            "check_out": datetime(2026, 12, 14, 23, 30, 0), # 05:30 pm MX (lunes)
        })
        self.assertAlmostEqual(att.worked_hours, 9.5, places=2)
        self.env["hr.attendance"]._recompute_worked_hours_without_lunch()
        self.assertTrue(lunch_lines.exists())
        self.assertAlmostEqual(att.worked_hours, 9.5, places=2)

    def test_09_security_hardening_ip_spoof_crlf_sn_and_multiline_cmd(self):
        self.url_open("/iclock/cdata?SN=SENSEFACE09&options=all")
        device = self.env["zk.device"].search([("sn", "=", "SENSEFACE09")], limit=1)
        device.allowed_ip = "192.168.1.250"
        orig_last_seen = device.last_seen
        orig_ip = device.ip_address
        orig_raw = device.last_raw_request

        spoofed = self.url_open(
            "/iclock/getrequest?SN=SENSEFACE09",
            headers={"X-Forwarded-For": "192.168.1.250"},
        )
        self.assertEqual(spoofed.status_code, 403)
        device.invalidate_recordset()
        self.assertEqual(device.last_seen, orig_last_seen)
        self.assertEqual(device.ip_address, orig_ip)
        self.assertEqual(device.last_raw_request, orig_raw)

        # CRLF / invalid SN rejected with 400
        bad_sn = self.url_open("/iclock/cdata?SN=BAD%0D%0ASN&options=all")
        self.assertEqual(bad_sn.status_code, 400)

        # Allow local test client again for multi-line devicecmd
        device.allowed_ip = False
        cmd_ok = self.env["zk.device.command"].create({"device_id": device.id, "command": "CHECK"})
        cmd_err = self.env["zk.device.command"].create({"device_id": device.id, "command": "INFO"})
        cmd_missing = self.env["zk.device.command"].create({"device_id": device.id, "command": "DATA QUERY USERINFO"})
        (cmd_ok | cmd_err | cmd_missing).write({"state": "sent"})

        body = (
            f"ID={cmd_ok.id}&Return=0\n"
            f"ID={cmd_err.id}&Return=-1\n"
            f"ID={cmd_missing.id}\n"
        )
        res = self.url_open("/iclock/devicecmd?SN=SENSEFACE09", data=body.encode("utf-8"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(cmd_ok.state, "done")
        self.assertEqual(cmd_err.state, "error")
        self.assertEqual(cmd_missing.state, "error")

    def test_10_big_pin_timestamp_fallback_and_hr_user_selector(self):
        device = self.env["zk.device"].create({"name": "Reloj PIN Largo", "sn": "SENSEFACE10"})
        big_user = self.env["zk.device.user"].create({
            "device_id": device.id,
            "pin": "9876543210",
            "name": "Usuario PIN 10 Digitos",
        })
        self.assertEqual(big_user.pin_int, 2147483647)

        unnamed_user = self.env["zk.device.user"].create({
            "device_id": device.id,
            "pin": "777001",
            "name": False,
        })
        # ATTLOG-like timestamp line must not be parsed as user name
        self.assertIsNone(
            self.env["zk.device.user"]._parse_user_line("777001\t2026-12-16 09:00:00\t0\t15")
        )

        # hr.group_hr_user without attendance officer can read/link zk.device.user and open employee form
        hr_user = self.env["res.users"].create({
            "name": "RRHH Basico ZK",
            "login": "rrhh_basico_zk_test",
            "groups_id": [(6, 0, [
                self.env.ref("base.group_user").id,
                self.env.ref("hr.group_hr_user").id,
            ])],
        })
        emp = self.env["hr.employee"].with_user(hr_user).create({
            "name": "Empleado Enlace RRHH",
            "company_id": device.company_id.id,
        })
        self.assertEqual(emp.zk_log_count, 0)
        emp.zk_device_user_id = big_user
        self.assertEqual(emp.zk_pin, "9876543210")
        self.assertEqual(big_user.employee_id, emp)

        # Check view domain excludes unnamed PIN
        emp_views = self.env["hr.employee"].with_user(hr_user).get_views([
            (self.env.ref("hr.view_employee_form").id, "form"),
        ])
        emp_root = ET.fromstring(emp_views["views"]["form"]["arch"])
        selector = emp_root.find(".//field[@name='zk_device_user_id']")
        self.assertIsNotNone(selector)
        domain_str = selector.attrib.get("domain", "")
        self.assertIn("('name', '!=', False)", domain_str)
        self.assertIn("('name', '!=', '')", domain_str)
        self.assertIn("('company_id', '=', company_id)", domain_str)
        self.assertTrue(unnamed_user.exists())

        # Manual check_out clears zk_incomplete_checkout
        att = self.env["hr.attendance"].create({
            "employee_id": self.emp_a.id,
            "check_in": datetime(2026, 12, 20, 14, 0, 0),
            "check_out": datetime(2026, 12, 20, 14, 0, 0),
            "zk_incomplete_checkout": True,
        })
        att.write({"check_out": datetime(2026, 12, 20, 22, 0, 0)})
        self.assertFalse(att.zk_incomplete_checkout)
        self.assertAlmostEqual(att.worked_hours, 8.0, places=2)


