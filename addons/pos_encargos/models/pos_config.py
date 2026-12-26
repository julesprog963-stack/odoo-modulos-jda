from odoo import _, fields, models
from odoo.exceptions import UserError


class PosConfig(models.Model):
    _inherit = "pos.config"

    encargo_payment_product_id = fields.Many2one(
        "product.product",
        string="Producto técnico para cobros de encargos",
        default=lambda self: self.env.ref("pos_encargos.product_encargo_payment", raise_if_not_found=False),
        help="Producto de servicio usado para anticipos y abonos de encargos.",
    )
    encargo_pickup_alert_days = fields.Integer(
        string="Días para alertar retiro pendiente",
        default=90,
        help="Días después de quedar lista una pieza para mostrar la alerta de retiro.",
    )


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    encargo_pickup_alert_days = fields.Integer(
        string="Días para retiro vencido de encargos",
        config_parameter="pos_encargos.pickup_alert_days",
        default=90,
        help="Días después de recibirse la pieza para marcar el encargo como vencido por recoger.",
    )
    encargo_whatsapp_mode = fields.Selection(
        [
            ("manual_wa_me", "Manual (abrir enlace wa.me prellenado)"),
            ("meta_cloud_api", "Meta WhatsApp Cloud API (oficial con botones)"),
            ("webhook_auto", "Automático vía Webhook externo (n8n / proxy)"),
        ],
        string="Modo de envío WhatsApp",
        config_parameter="pos_encargos.whatsapp_mode",
        default="manual_wa_me",
        help="Define si el botón Mensaje abre WhatsApp Web manualmente, envía por Meta Cloud API oficial con botones o usa un Webhook externo.",
    )
    encargo_whatsapp_meta_phone_id = fields.Char(
        string="Phone Number ID (Meta)",
        config_parameter="pos_encargos.whatsapp_meta_phone_id",
        help="ID del número de teléfono en Meta for Developers (WhatsApp > API Setup).",
    )
    encargo_whatsapp_meta_token = fields.Char(
        string="Access Token (Meta)",
        config_parameter="pos_encargos.whatsapp_meta_token",
        help="Token Bearer temporal o permanente generado en Meta for Developers.",
    )
    encargo_whatsapp_meta_verify_token = fields.Char(
        string="Verify Token (Webhook)",
        config_parameter="pos_encargos.whatsapp_meta_verify_token",
        default="change_me_encargos_webhook",
        help="Token de verificación que debes capturar en Meta Webhooks al suscribir /pos_encargos/whatsapp/webhook.",
    )
    encargo_whatsapp_meta_app_secret = fields.Char(
        string="App Secret (opcional)",
        config_parameter="pos_encargos.whatsapp_meta_app_secret",
        help="Secreto de la app de Meta para validar la firma criptográfica X-Hub-Signature-256.",
    )
    encargo_whatsapp_meta_api_version = fields.Char(
        string="Versión Graph API",
        config_parameter="pos_encargos.whatsapp_meta_api_version",
        default="v21.0",
        help="Versión de Meta Graph API (ej. v21.0).",
    )
    encargo_whatsapp_meta_test_phone = fields.Char(
        string="Teléfono de prueba (WhatsApp)",
        config_parameter="pos_encargos.whatsapp_meta_test_phone",
        help="Tu número WhatsApp (ej. 3312345678 o 5213312345678) registrado como destinatario de prueba en Meta.",
    )
    encargo_whatsapp_webhook_url = fields.Char(
        string="URL Webhook / API WhatsApp",
        config_parameter="pos_encargos.whatsapp_webhook_url",
        help="Endpoint HTTP POST (ej. n8n, Evolution API, Meta Cloud proxy) para enviar avisos automáticos.",
    )
    encargo_whatsapp_api_token = fields.Char(
        string="Token API WhatsApp (opcional)",
        config_parameter="pos_encargos.whatsapp_api_token",
        help="Token Bearer enviado en la cabecera Authorization cuando se usa Webhook/API.",
    )

    def _sync_meta_whatsapp_params(self):
        self.ensure_one()
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("pos_encargos.whatsapp_mode", self.encargo_whatsapp_mode or "manual_wa_me")
        ICP.set_param("pos_encargos.whatsapp_meta_phone_id", (self.encargo_whatsapp_meta_phone_id or "").strip())
        ICP.set_param("pos_encargos.whatsapp_meta_token", (self.encargo_whatsapp_meta_token or "").strip())
        ICP.set_param(
            "pos_encargos.whatsapp_meta_verify_token",
            (self.encargo_whatsapp_meta_verify_token or "change_me_encargos_webhook").strip(),
        )
        ICP.set_param("pos_encargos.whatsapp_meta_app_secret", (self.encargo_whatsapp_meta_app_secret or "").strip())
        ICP.set_param(
            "pos_encargos.whatsapp_meta_api_version",
            (self.encargo_whatsapp_meta_api_version or "v21.0").strip(),
        )
        ICP.set_param("pos_encargos.whatsapp_meta_test_phone", (self.encargo_whatsapp_meta_test_phone or "").strip())

    def action_test_meta_whatsapp(self):
        self.ensure_one()
        self._sync_meta_whatsapp_params()
        phone_id = (self.encargo_whatsapp_meta_phone_id or "").strip()
        token = (self.encargo_whatsapp_meta_token or "").strip()
        api_version = (self.encargo_whatsapp_meta_api_version or "v21.0").strip()
        raw_test_phone = (self.encargo_whatsapp_meta_test_phone or "").strip()
        if not phone_id or not token:
            raise UserError(_("Captura el Phone Number ID y el Access Token de Meta antes de enviar la prueba."))
        digits = self.env["pos.encargo.line"]._normalize_phone_digits(raw_test_phone)
        if not digits:
            raise UserError(_("Captura un Teléfono de prueba válido (ej. 10 dígitos o 521...) para recibir el WhatsApp."))

        result = self.env["pos.encargo.line"].sudo()._send_meta_cloud_interactive_test(
            phone_id,
            token,
            api_version,
            digits,
        )
        if result["ok"]:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Prueba WhatsApp enviada"),
                    "message": _(
                        "Mensaje con botón enviado al número %s (ID Meta: %s). Revisa tu WhatsApp y presiona 'Confirmar prueba'."
                    )
                    % (result["used_phone"], result["wamid"] or "-"),
                    "type": "success",
                    "sticky": False,
                },
            }

        hint = ""
        if result.get("error_code") == 131030:
            hint = _(
                " Sugerencia: agrega tu número a la lista de destinatarios permitidos ('To' -> Manage phone number list) en Meta for Developers."
            )
        elif result.get("error_code") in (131047, 131026):
            hint = _(
                " Sugerencia: envía primero un mensaje 'Hola' desde tu WhatsApp al número de prueba de Meta para abrir la ventana de 24 horas."
            )
        elif result.get("error_code") == 190:
            hint = _(" Sugerencia: el Access Token de Meta expiró; genera uno nuevo en Meta for Developers.")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Error Meta WhatsApp API"),
                "message": f"{result.get('detail') or _('Error desconocido.')}{hint}",
                "type": "danger",
                "sticky": True,
            },
        }

    def set_values(self):
        super().set_values()
        self.env["pos.encargo"].cron_refresh_alerts()
