import logging
import re

from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)

_SN_PATTERN = re.compile(r"[A-Za-z0-9_.-]{1,64}")
_MAX_BODY_BYTES = 2 * 1024 * 1024  # 2 MB


class ZkIclockController(http.Controller):
    def _text_response(self, body, status=200):
        return request.make_response(
            body,
            headers=[("Content-Type", "text/plain; charset=utf-8")],
            status=status,
        )

    def _remote_ip(self):
        return request.httprequest.remote_addr or ""

    def _read_body_text(self):
        content_length = request.httprequest.content_length
        if content_length is not None and content_length > _MAX_BODY_BYTES:
            return None, self._text_response("ERROR: PAYLOAD TOO LARGE", status=413)
        raw_bytes = request.httprequest.get_data(cache=False) or b""
        if len(raw_bytes) > _MAX_BODY_BYTES:
            return None, self._text_response("ERROR: PAYLOAD TOO LARGE", status=413)
        if not raw_bytes:
            return "", None
        try:
            return raw_bytes.decode("utf-8"), None
        except UnicodeDecodeError:
            return raw_bytes.decode("latin-1", errors="replace"), None

    def _params_dict(self, kwargs):
        merged = {}
        for k, v in request.httprequest.args.items():
            merged[k] = v
        for k, v in (kwargs or {}).items():
            merged[k] = v
        return merged

    def _resolve_device(self, endpoint_label, params, body_preview=""):
        raw_sn = params.get("SN") if "SN" in params else params.get("sn")
        if not raw_sn:
            return None, self._text_response("ERROR: MISSING SN", status=400)
        if not _SN_PATTERN.fullmatch(raw_sn):
            return None, self._text_response("ERROR: INVALID SN", status=400)
        sn = raw_sn

        remote_ip = self._remote_ip()
        device = request.env["zk.device"].sudo().get_or_register_by_sn(sn)
        if not device:
            return None, self._text_response("ERROR: DEVICE DISABLED", status=403)
        if not device.is_ip_allowed(remote_ip):
            _logger.warning("ZKTeco ADMS (%s): IP no permitida %s", sn, remote_ip)
            return None, self._text_response("ERROR: IP NOT ALLOWED", status=403)

        raw_trace = (
            f"[{fields.Datetime.now()}] {request.httprequest.method} {endpoint_label}\n"
            f"IP: {remote_ip}\n"
            f"Params: {dict(params)}\n"
        )
        if body_preview:
            raw_trace += f"Body:\n{body_preview[:1500]}"

        fw_version = params.get("FWVersion")
        if not fw_version and params.get("INFO"):
            fw_version = params.get("INFO").split(",")[0].strip()

        metadata = {
            "push_version": params.get("pushver") or params.get("PushVersion"),
            "fw_version": fw_version,
            "raw_request": raw_trace,
        }
        device.touch_telemetry(remote_ip=remote_ip, metadata=metadata)
        return device, None

    @http.route("/iclock/cdata", type="http", auth="public", methods=["GET", "POST"], csrf=False)
    def iclock_cdata(self, **kwargs):
        params = self._params_dict(kwargs)
        if request.httprequest.method == "POST":
            body, body_err = self._read_body_text()
            if body_err:
                return body_err
        else:
            body = ""
        device, err = self._resolve_device("/iclock/cdata", params, body_preview=body)
        if err:
            return err

        if request.httprequest.method == "GET":
            delay = max(device.heartbeat_delay or 15, 5)
            lines = [
                f"GET OPTION FROM: {device.sn}",
                f"ATTLOGStamp={device.attlog_stamp or '0'}",
                f"OPERLOGStamp={device.operlog_stamp or '0'}",
                f"ATTPHOTOStamp={device.attphoto_stamp or '0'}",
                "ErrorDelay=30",
                f"Delay={delay}",
                "TransTimes=00:00;14:05",
                "TransInterval=1",
                "TransFlag=TransData AttLog\tOpLog\tAttPhoto\tEnrollUser\tChgUser\tEnrollFP\tChgFP\tFPImag\tFACE\tUserPic",
                "Realtime=1",
                "Encrypt=0",
            ]
            return self._text_response("\n".join(lines) + "\n")

        table = (params.get("table") or "").strip().upper()
        tablename = (params.get("tablename") or "").strip().lower()
        stamp = (params.get("Stamp") or params.get("stamp") or "").strip()

        is_attlog = (
            table in ("ATTLOG", "RTLOG")
            or (table == "TABLEDATA" and tablename in ("transaction", "attlog"))
            or (not table and body.strip())
        )
        if is_attlog:
            received, _created = request.env["zk.attendance.log"].sudo().ingest_adms_payload(device, body)
            if stamp and stamp != "0" and table in ("ATTLOG", "TABLEDATA"):
                device.sudo().write({"attlog_stamp": stamp})
            return self._text_response(f"OK: {received}" if received else "OK")

        if table in ("OPERLOG", "USERINFO") or (table == "TABLEDATA" and tablename == "user"):
            request.env["zk.device.user"].sudo().ingest_adms_users(device, body)
            if table == "OPERLOG" and stamp and stamp != "0":
                device.sudo().write({"operlog_stamp": stamp})
        elif table == "ATTPHOTO" and stamp and stamp != "0":
            device.sudo().write({"attphoto_stamp": stamp})

        line_count = len([ln for ln in body.splitlines() if ln.strip()])
        return self._text_response(f"OK: {line_count}" if line_count else "OK")

    @http.route("/iclock/getrequest", type="http", auth="public", methods=["GET", "POST"], csrf=False)
    def iclock_getrequest(self, **kwargs):
        params = self._params_dict(kwargs)
        device, err = self._resolve_device("/iclock/getrequest", params)
        if err:
            return err

        cmd = request.env["zk.device.command"].sudo().search(
            [("device_id", "=", device.id), ("state", "=", "pending")],
            order="id asc",
            limit=1,
        )
        if cmd:
            cmd.write({"state": "sent", "sent_at": fields.Datetime.now()})
            return self._text_response(f"C:{cmd.id}:{cmd.command}\n")
        return self._text_response("OK")

    @http.route("/iclock/devicecmd", type="http", auth="public", methods=["POST", "GET"], csrf=False)
    def iclock_devicecmd(self, **kwargs):
        params = self._params_dict(kwargs)
        body, body_err = self._read_body_text()
        if body_err:
            return body_err
        device, err = self._resolve_device("/iclock/devicecmd", params, body_preview=body)
        if err:
            return err

        Command = request.env["zk.device.command"].sudo()
        now = fields.Datetime.now()
        device_updates = {}
        handled_any = False

        for line in body.splitlines():
            clean_line = line.strip()
            if not clean_line:
                continue
            kv = {}
            for token in clean_line.replace("&", "\t").split("\t"):
                if "=" in token:
                    k, v = token.split("=", 1)
                    kv[k.strip()] = v.strip()

            cmd_id_raw = kv.get("ID")
            ret_code = kv.get("Return")
            if cmd_id_raw and cmd_id_raw.isdigit():
                handled_any = True
                cmd = Command.search(
                    [("id", "=", int(cmd_id_raw)), ("device_id", "=", device.id)],
                    limit=1,
                )
                if cmd:
                    cmd.write({
                        "state": "done" if ret_code == "0" else "error",
                        "done_at": now,
                        "response_raw": clean_line[:4000],
                    })

            if kv.get("FWVersion"):
                device_updates["fw_version"] = kv["FWVersion"]
            if kv.get("DeviceName"):
                device_updates["device_model"] = kv["DeviceName"]

        if not handled_any:
            cmd_id_raw = params.get("ID")
            ret_code = params.get("Return")
            if cmd_id_raw and cmd_id_raw.isdigit():
                cmd = Command.search(
                    [("id", "=", int(cmd_id_raw)), ("device_id", "=", device.id)],
                    limit=1,
                )
                if cmd:
                    cmd.write({
                        "state": "done" if ret_code == "0" else "error",
                        "done_at": now,
                        "response_raw": body[:4000],
                    })

        if device_updates:
            device.sudo().write(device_updates)

        return self._text_response("OK")

    @http.route("/iclock/registry", type="http", auth="public", methods=["POST", "GET"], csrf=False)
    def iclock_registry(self, **kwargs):
        params = self._params_dict(kwargs)
        body, body_err = self._read_body_text()
        if body_err:
            return body_err
        device, err = self._resolve_device("/iclock/registry", params, body_preview=body)
        if err:
            return err
        return self._text_response(f"RegistryCode={device.registry_code}\n")

    @http.route("/iclock/push", type="http", auth="public", methods=["POST", "GET"], csrf=False)
    def iclock_push(self, **kwargs):
        params = self._params_dict(kwargs)
        body, body_err = self._read_body_text()
        if body_err:
            return body_err
        device, err = self._resolve_device("/iclock/push", params, body_preview=body)
        if err:
            return err
        delay = max(device.heartbeat_delay or 15, 5)
        lines = [
            "ServerVersion=3.1.2",
            "ServerName=Odoo17-ADMS",
            "PushVersion=3.1.2",
            "ErrorDelay=30",
            f"RequestDelay={delay}",
            "TransTimes=00:00;14:05",
            "TransInterval=1",
            "TransTables=User\tTransaction",
            "Realtime=1",
            "SessionID=1",
            "Encrypt=0",
        ]
        return self._text_response("\n".join(lines) + "\n")

    @http.route("/iclock/ping", type="http", auth="public", methods=["GET", "POST"], csrf=False)
    def iclock_ping(self, **kwargs):
        params = self._params_dict(kwargs)
        if params.get("SN") or params.get("sn"):
            _device, err = self._resolve_device("/iclock/ping", params)
            if err:
                return err
        return self._text_response("OK")

    @http.route("/iclock/querydata", type="http", auth="public", methods=["GET", "POST"], csrf=False)
    def iclock_querydata(self, **kwargs):
        params = self._params_dict(kwargs)
        body, body_err = self._read_body_text()
        if body_err:
            return body_err
        if params.get("SN") or params.get("sn"):
            device, err = self._resolve_device("/iclock/querydata", params, body_preview=body)
            if err:
                return err
            tablename = (params.get("tablename") or "").strip().lower()
            is_user_payload = tablename == "user" or (
                not tablename
                and any(ln.strip().upper().startswith("USER ") for ln in body.splitlines())
            )
            if body.strip() and is_user_payload:
                request.env["zk.device.user"].sudo().ingest_adms_users(device, body)
        return self._text_response("OK")
