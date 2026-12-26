import logging

from lxml import html
from markupsafe import Markup

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import html2plaintext, plaintext2html

_logger = logging.getLogger(__name__)
_INTERNAL_POST = object()
_ATTENTION_EVENT = "pos_encargos/whatsapp_attention"
_ATTENTION_GROUPS = (
    "point_of_sale.group_pos_user",
    "stock.group_stock_user",
    "purchase.group_purchase_user",
    "base.group_system",
)


def _whatsapp_plaintext(body):
    """Keep web links inline without Odoo's numbered link and image references."""
    source = str(body or "").strip()
    if not source:
        return ""
    fragment = html.fragment_fromstring(source, create_parent="div")
    for link in fragment.iter("a"):
        url = link.attrib.pop("href", "").strip()
        if url.lower().startswith(("https://", "http://")) and url != link.text_content().strip():
            link.tail = " " + url + (link.tail or "")
    for image in fragment.iter("img"):
        image.drop_tree()
    return html2plaintext(html.tostring(fragment, encoding="unicode")).strip()


class PosEncargoWhatsappLog(models.Model):
    _inherit = "pos.encargo.whatsapp.log"

    wa_conversation_phone = fields.Char(compute="_compute_wa_conversation_phone", store=True, index=True)
    wa_discuss_message_id = fields.Many2one("mail.message", copy=False, readonly=True)

    @api.model
    def get_whatsapp_attention(self, include_previews=False):
        if not self.env.user._is_internal() or not any(self.env.user.has_group(group) for group in _ATTENTION_GROUPS):
            return False
        pending = self.search([("attention_state", "=", "pending"), ("direction", "=", "inbound")])
        by_conversation = {}
        for log in pending:
            by_conversation.setdefault(log._wa_preview_key(), log)
        count = len(by_conversation)
        if not include_previews:
            return count

        pending_previews = [log._wa_preview() for log in list(by_conversation.values())[:12]]
        return {"count": count, "pending": pending_previews, "recent": []}

    @api.model
    def _wa_pending_for_reply(self, line):
        """Snapshot this recipient's queue before contacting the bridge."""
        phone = self._wa_canonical_phone(line.customer_phone)
        if not phone:
            return self.browse()
        return self.search([
            ("encargo_id.company_id", "=", line.company_id.id),
            ("wa_conversation_phone", "=", phone),
            ("direction", "=", "inbound"),
            ("attention_state", "=", "pending"),
        ])

    def _wa_preview_key(self):
        self.ensure_one()
        return self.encargo_id.company_id.id, self.wa_conversation_phone or self.encargo_id.id

    def _wa_preview(self):
        self.ensure_one()
        message = " ".join(self.message.split())[:160]
        if self.outcome_context == "talk_sales":
            message = _("Solicitó hablar con un vendedor")
        elif self.direction == "outbound":
            message = _("Enviado: %s", message)
        return {
            "id": self.id,
            "customer": self.customer_name or _("Cliente"),
            "folio": self.encargo_id.name,
            "message": message,
            "date": fields.Datetime.to_string(self.create_date),
        }

    def _wa_notify_attention_changed(self):
        companies = self.sudo().encargo_id.company_id
        if companies:
            partners = self.env["discuss.channel"]._wa_company_team_partners(companies)
            self.env["bus.bus"]._sendmany((partner, _ATTENTION_EVENT, {}) for partner in partners)

    @api.model
    def _wa_canonical_phone(self, phone):
        digits = self.env["pos.encargo.line"]._normalize_phone_digits(phone)
        if len(digits) == 13 and digits.startswith("521"):
            digits = "52" + digits[3:]
        return digits if 11 <= len(digits) <= 15 else False

    @api.depends("phone_e164", "encargo_id.customer_phone")
    def _compute_wa_conversation_phone(self):
        for log in self:
            log.wa_conversation_phone = self._wa_canonical_phone(log.phone_e164 or log.customer_phone)

    def _wa_find_channel(self):
        self.ensure_one()
        return self.env["discuss.channel"].sudo().search([
            ("encargo_wa_company_id", "=", self.encargo_id.company_id.id),
            ("encargo_wa_phone", "=", self.wa_conversation_phone),
        ], limit=1)

    def _wa_open_channel(self, create=False):
        self.ensure_one()
        if not self.wa_conversation_phone:
            return self.env["discuss.channel"]
        channel = self._wa_find_channel()
        if not channel and create:
            channel = self.env["discuss.channel"].with_user(SUPERUSER_ID).create({
                "name": _("WhatsApp · %(customer)s · ••••%(last)s", customer=self.customer_name or _("Cliente"),
                          last=self.wa_conversation_phone[-4:]),
                "channel_type": "group",
                "description": _("Los mensajes de texto enviados en este chat llegan al cliente por WhatsApp."),
                "encargo_wa_company_id": self.encargo_id.company_id.id,
                "encargo_wa_phone": self.wa_conversation_phone,
            })
            channel._wa_subscribe_team()
        if channel:
            self.sudo().search(channel._wa_log_domain() + [
                ("status", "in", ("received", "sent")),
                ("wa_discuss_message_id", "=", False),
            ], order="create_date, id")._wa_publish_history(channel)
        return channel

    def _wa_publish_history(self, channel):
        for log in self:
            if log.direction == "inbound":
                label = _("Cliente · %s", log.customer_name or _("WhatsApp"))
                if log.outcome_context == "talk_sales":
                    label = _("%s · Solicitud de vendedor", label)
                body = Markup("<p><strong>%s</strong></p>%s") % (label, plaintext2html(log.message))
                author = self.env.ref("base.partner_root")
            else:
                body = plaintext2html(log.message)
                author = log.user_id.partner_id if log.outcome_context == "seller_reply" else self.env.ref("base.partner_root")
            message = channel.with_user(SUPERUSER_ID).with_context(
                encargo_wa_internal_post=_INTERNAL_POST,
            ).message_post(
                body=body, author_id=author.id, date=log.create_date,
                message_type="comment", subtype_xmlid="mail.mt_comment",
            )
            log.wa_discuss_message_id = message

    @api.model_create_multi
    def create(self, vals_list):
        logs = super().create(vals_list)
        if self.env.context.get("encargo_wa_internal_post") is _INTERNAL_POST:
            return logs
        for log in logs.filtered(lambda row: row.delivery_mode == "webhook_auto" and row.status in ("received", "sent")):
            # The incoming decision or delivery log remains valid if Discuss is temporarily unavailable.
            try:
                with self.env.cr.savepoint():
                    log._wa_open_channel(create=log.direction == "inbound" and log.attention_state == "pending")
            except Exception:
                _logger.exception("No se pudo publicar la bitácora WhatsApp %s en Conversaciones", log.id)
        logs.filtered(lambda log: log.direction == "inbound" and log.attention_state == "pending")._wa_notify_attention_changed()
        return logs

    def write(self, vals):
        changed = self.filtered(lambda log: log.attention_state != vals["attention_state"]) if "attention_state" in vals else self.browse()
        result = super().write(vals)
        changed._wa_notify_attention_changed()
        return result

    def unlink(self):
        self.filtered(lambda log: log.attention_state == "pending")._wa_notify_attention_changed()
        return super().unlink()

    def get_whatsapp_conversation_channel(self):
        self.ensure_one()
        self.check_access_rights("read")
        self.check_access_rule("read")
        if not self.env.user._is_internal() or not any(self.env.user.has_group(group) for group in _ATTENTION_GROUPS):
            raise AccessError(_("Esta conversación está reservada al equipo de atención."))
        channel = self._wa_open_channel(create=True)
        if not channel:
            raise UserError(_("El mensaje no tiene un número de WhatsApp válido."))
        channel._wa_subscribe_team()
        return channel.id

    def action_open_whatsapp_conversation(self):
        channel_id = self.get_whatsapp_conversation_channel()
        return {
            "type": "ir.actions.client",
            "tag": "mail.action_discuss",
            "context": {"active_id": f"discuss.channel_{channel_id}"},
            "params": {"active_id": f"discuss.channel_{channel_id}"},
        }


class DiscussChannel(models.Model):
    _inherit = "discuss.channel"

    encargo_wa_company_id = fields.Many2one("res.company", copy=False, index=True, groups="base.group_system")
    encargo_wa_phone = fields.Char(copy=False, index=True, groups="base.group_system")

    _sql_constraints = [
        ("encargo_wa_company_phone_uniq", "unique(encargo_wa_company_id, encargo_wa_phone)",
         "Solo puede haber una conversación de WhatsApp por número y compañía."),
    ]

    @api.model
    def _wa_company_team_partners(self, companies):
        groups = self.env["res.groups"].sudo()
        for xml_id in _ATTENTION_GROUPS:
            groups |= self.env.ref(xml_id).sudo()
        users = self.env["res.users"].sudo().search([
            ("share", "=", False),
            ("company_ids", "in", companies.ids),
            ("groups_id", "in", groups.ids),
        ])
        return users.partner_id | self.env.ref("base.partner_root").sudo()

    def _wa_team_partners(self):
        self.ensure_one()
        return self._wa_company_team_partners(self.sudo().encargo_wa_company_id)

    def _wa_subscribe_team(self):
        channel = self.with_user(SUPERUSER_ID)
        partners = channel._wa_team_partners() - channel.channel_partner_ids
        if partners:
            channel.add_members(partner_ids=partners.ids, post_joined_message=False)

    def _wa_log_domain(self):
        self.ensure_one()
        return [
            ("encargo_id.company_id", "=", self.sudo().encargo_wa_company_id.id),
            ("wa_conversation_phone", "=", self.sudo().encargo_wa_phone),
        ]

    @api.returns("mail.message", lambda message: message.id)
    def message_post(self, *, message_type="notification", **kwargs):
        self.ensure_one()
        if (not self.sudo().encargo_wa_company_id or message_type != "comment"
                or self.env.context.get("encargo_wa_internal_post") is _INTERNAL_POST):
            return super().message_post(message_type=message_type, **kwargs)

        self.check_access_rights("read")
        self.check_access_rule("read")
        if not self.is_member or not self.env.user._is_internal() or self.env.user.partner_id not in self._wa_team_partners():
            raise AccessError(_("Esta conversación está reservada al equipo de atención."))
        if kwargs.get("attachments") or kwargs.get("attachment_ids") or kwargs.get("partner_ids"):
            raise UserError(_("Las respuestas de WhatsApp admiten texto, sin adjuntos ni menciones a usuarios."))
        text = _whatsapp_plaintext(kwargs.get("body"))
        if not text:
            raise UserError(_("Escribe un mensaje de texto para el cliente."))
        if self.env["ir.config_parameter"].sudo().get_param("pos_encargos.whatsapp_mode") != "webhook_auto":
            raise UserError(_("Activa el puente de WhatsApp por QR para responder desde Conversaciones."))

        logs = self.env["pos.encargo.whatsapp.log"]
        matching = logs.search(self._wa_log_domain())
        phone = self.sudo().encargo_wa_phone
        source = matching.filtered(
            lambda log: log.line_id and logs._wa_canonical_phone(log.line_id.customer_phone) == phone
        )[:1]
        line = source.line_id
        if not line:
            raise UserError(_("No hay un folio de esta compañía asociado al número de esta conversación."))
        pending = matching.filtered(lambda log: log.direction == "inbound" and log.attention_state == "pending")
        message = super().message_post(
            message_type=message_type, body=plaintext2html(text),
            subtype_xmlid="mail.mt_comment", parent_id=kwargs.get("parent_id"),
        )
        result = line.with_context(encargo_wa_internal_post=_INTERNAL_POST)._dispatch_whatsapp_message(text, "seller_reply")
        if not result["sent_via_api"]:
            raise UserError(_("No se pudo enviar el mensaje por WhatsApp. Revisa que el puente siga conectado y vuelve a intentar."))
        result["log"].wa_discuss_message_id = message
        if pending:
            pending.action_mark_attended()
        return message

    def _check_can_update_message_content(self, message):
        if self.sudo().encargo_wa_company_id:
            raise UserError(_("Los mensajes enviados por WhatsApp quedan registrados tal como se enviaron."))
        return super()._check_can_update_message_content(message)


class DiscussChannelMember(models.Model):
    _inherit = "discuss.channel.member"

    @api.constrains("channel_id", "partner_id", "guest_id")
    def _check_whatsapp_team(self):
        for member in self.sudo().filtered(lambda row: row.channel_id.encargo_wa_company_id):
            if member.guest_id or member.partner_id not in member.channel_id._wa_team_partners():
                raise ValidationError(_("Solo puedes agregar al equipo de atención de la compañía."))
