import hashlib
import hmac
import json
import logging

from odoo import http
from odoo.http import Response, request

_logger = logging.getLogger(__name__)

DEFAULT_META_VERIFY_TOKEN = "change_me_encargos_webhook"


def _verify_meta_signature(raw_body, signature_header, app_secret):
    """Validate X-Hub-Signature-256 sent by Meta Webhooks."""
    if not app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"),
        raw_body or b"",
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def _verify_bearer_token(auth_header, expected_token):
    """Fail-closed Bearer token check for local QR bridge callbacks."""
    expected = (expected_token or "").strip()
    if not expected or not auth_header:
        return False
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False
    return hmac.compare_digest(parts[1].strip(), expected)


class PosEncargoWhatsappController(http.Controller):
    @http.route(
        "/pos_encargos/whatsapp/webhook",
        type="http",
        auth="public",
        methods=["GET", "POST"],
        csrf=False,
    )
    def whatsapp_webhook(self, **kwargs):
        ICP = request.env["ir.config_parameter"].sudo()
        if request.httprequest.method == "GET":
            mode = request.params.get("hub.mode") or kwargs.get("hub.mode")
            token = (request.params.get("hub.verify_token") or kwargs.get("hub.verify_token") or "").strip()
            challenge = request.params.get("hub.challenge") or kwargs.get("hub.challenge") or ""
            expected = (
                ICP.get_param("pos_encargos.whatsapp_meta_verify_token", default=DEFAULT_META_VERIFY_TOKEN)
                or DEFAULT_META_VERIFY_TOKEN
            ).strip()
            if mode == "subscribe" and token and hmac.compare_digest(token, expected):
                return Response(challenge, status=200, mimetype="text/plain")
            return Response("Forbidden", status=403, mimetype="text/plain")

        raw_body = request.httprequest.get_data()
        app_secret = (ICP.get_param("pos_encargos.whatsapp_meta_app_secret", default="") or "").strip()
        signature = request.httprequest.headers.get("X-Hub-Signature-256")
        if app_secret and not _verify_meta_signature(raw_body, signature, app_secret):
            _logger.warning("Firma X-Hub-Signature-256 inválida en webhook WhatsApp de pos_encargos.")
            return Response("Forbidden", status=403, mimetype="text/plain")

        try:
            payload = json.loads(raw_body.decode("utf-8") or "{}")
            request.env["pos.encargo.line"].sudo()._handle_meta_webhook_payload(payload)
        except Exception:
            _logger.exception("Error procesando webhook de Meta WhatsApp en pos_encargos")
        return Response(json.dumps({"status": "ok"}), status=200, mimetype="application/json")

    @http.route(
        "/pos_encargos/whatsapp/qr_reply",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
    )
    def whatsapp_qr_reply(self, **kwargs):
        ICP = request.env["ir.config_parameter"].sudo()
        expected_token = ICP.get_param("pos_encargos.whatsapp_api_token", default="")
        auth_header = request.httprequest.headers.get("Authorization")
        if not _verify_bearer_token(auth_header, expected_token):
            return Response(
                json.dumps({"ok": False, "error": "forbidden"}),
                status=403,
                mimetype="application/json",
            )

        raw_body = request.httprequest.get_data()
        try:
            payload = json.loads((raw_body or b"").decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return Response(
                json.dumps({"ok": False, "error": "invalid_json"}),
                status=400,
                mimetype="application/json",
            )

        try:
            result = request.env["pos.encargo.line"].sudo()._handle_qr_bridge_reply(payload)
        except Exception:
            _logger.exception("Error procesando respuesta del puente WhatsApp QR en pos_encargos")
            return Response(
                json.dumps({"ok": False, "error": "server_error"}),
                status=500,
                mimetype="application/json",
            )
        return Response(json.dumps(result), status=200, mimetype="application/json")
