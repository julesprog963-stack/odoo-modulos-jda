import logging
import secrets
from datetime import timedelta

import psycopg2

from odoo import api, fields, models, _
from odoo.addons.base.models.res_partner import _tz_get

_logger = logging.getLogger(__name__)


class ZkDevice(models.Model):
    _name = "zk.device"
    _description = "Checador Biométrico ZKTeco (ADMS)"
    _order = "name, id"

    name = fields.Char(string="Nombre", required=True)
    sn = fields.Char(
        string="Número de Serie (SN)",
        required=True,
        index=True,
        copy=False,
        help="Número de serie exacto reportado por el dispositivo ZKTeco en el protocolo ADMS.",
    )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        string="Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    tz = fields.Selection(
        _tz_get,
        string="Zona Horaria del Reloj",
        required=True,
        default="America/Mexico_City",
        help="Zona horaria configurada en el reloj físico para convertir sus marcas locales a UTC.",
    )
    ip_address = fields.Char(string="Última IP", readonly=True)
    allowed_ip = fields.Char(
        string="IP Permitida (opcional)",
        help="Si se especifica (ej. 192.168.1.135 o varias separadas por coma), solo aceptará peticiones ADMS desde esas IPs.",
    )
    device_model = fields.Char(string="Modelo", default="ZKTeco SenseFace / ADMS")
    fw_version = fields.Char(string="Versión Firmware", readonly=True)
    push_version = fields.Char(string="Versión Push ADMS", readonly=True)
    registry_code = fields.Char(
        string="Código de Registro",
        copy=False,
        default=lambda self: secrets.token_hex(8),
        help="Código devuelto en handshake Push v4 (/iclock/registry) cuando el firmware lo solicita.",
    )

    attlog_stamp = fields.Char(string="ATTLOG Stamp", default="0")
    operlog_stamp = fields.Char(string="OPERLOG Stamp", default="0")
    attphoto_stamp = fields.Char(string="ATTPHOTO Stamp", default="0")

    heartbeat_delay = fields.Integer(
        string="Intervalo Heartbeat (seg)",
        default=15,
        help="Valor Delay enviado al dispositivo en el handshake ADMS.",
    )
    offline_threshold_minutes = fields.Integer(
        string="Umbral Desconexión (min)",
        default=5,
        help="Minutos sin recibir heartbeat antes de mostrar el dispositivo como Desconectado.",
    )
    connection_state = fields.Selection(
        selection=[
            ("never", "Sin conexión"),
            ("online", "En línea"),
            ("offline", "Desconectado"),
        ],
        string="Estado de Conexión",
        compute="_compute_connection_state",
    )
    last_seen = fields.Datetime(string="Último Contacto", readonly=True)
    last_attlog_at = fields.Datetime(string="Última Checada Recibida", readonly=True)

    auto_create_attendance = fields.Boolean(
        string="Generar Asistencias Automáticamente",
        default=True,
        help="Si está activo, cada checada de empleado vinculado crea o cierra un registro en hr.attendance.",
    )
    debounce_seconds = fields.Integer(
        string="Antirrebote (seg)",
        default=60,
        help="Checadas repetidas del mismo empleado dentro de este intervalo se guardan como 'Rebote ignorado' sin cerrar ni abrir asistencia.",
    )
    last_raw_request = fields.Text(string="Última Traza ADMS", readonly=True)

    log_ids = fields.One2many("zk.attendance.log", "device_id", string="Checadas")
    user_ids = fields.One2many("zk.device.user", "device_id", string="Usuarios del Reloj")
    command_ids = fields.One2many("zk.device.command", "device_id", string="Comandos")
    log_count = fields.Integer(string="Total Checadas", compute="_compute_counts")
    user_count = fields.Integer(string="Usuarios en Reloj", compute="_compute_counts")
    pending_log_count = fields.Integer(string="Pendientes de Procesar", compute="_compute_counts")

    _sql_constraints = [
        ("zk_device_sn_unique", "unique(sn)", "Ya existe un checador registrado con ese Número de Serie (SN)."),
    ]

    @api.depends("last_seen", "offline_threshold_minutes")
    def _compute_connection_state(self):
        now = fields.Datetime.now()
        for device in self:
            if not device.last_seen:
                device.connection_state = "never"
                continue
            threshold = max(device.offline_threshold_minutes or 5, 1)
            if now - device.last_seen <= timedelta(minutes=threshold):
                device.connection_state = "online"
            else:
                device.connection_state = "offline"

    def _compute_counts(self):
        Log = self.env["zk.attendance.log"]
        User = self.env["zk.device.user"]
        for device in self:
            device.log_count = Log.search_count([("device_id", "=", device.id)])
            device.user_count = User.search_count([("device_id", "=", device.id)])
            device.pending_log_count = Log.search_count([
                ("device_id", "=", device.id),
                ("state", "in", ("pending", "pending_employee", "error")),
            ])

    def is_ip_allowed(self, remote_ip):
        self.ensure_one()
        if not self.allowed_ip:
            return True
        allowed = {ip.strip() for ip in self.allowed_ip.split(",") if ip.strip()}
        return not allowed or (remote_ip in allowed)

    @api.model
    def get_or_register_by_sn(self, sn):
        """Busca un checador por SN o lo registra automáticamente si allow_auto_register != '0'."""
        clean_sn = (sn or "").strip()
        if not clean_sn:
            return self.browse()
        Device = self.sudo().with_context(active_test=False)
        device = Device.search([("sn", "=", clean_sn)], limit=1)
        if device:
            return device if device.active else self.browse()

        allow_auto = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("hr_zk_adms.allow_auto_register", "1")
        )
        if str(allow_auto).strip() == "0":
            return self.browse()

        company = self.env.company or self.env["res.company"].sudo().search([], limit=1)
        default_tz = company.partner_id.tz or "America/Mexico_City"
        vals = {
            "name": f"ZKTeco {clean_sn}",
            "sn": clean_sn,
            "company_id": company.id,
            "tz": default_tz,
            "active": True,
        }
        try:
            with self.env.cr.savepoint():
                device = self.sudo().create(vals)
        except psycopg2.IntegrityError:
            device = Device.search([("sn", "=", clean_sn)], limit=1)
            if not device or not device.active:
                return self.browse()
        return device

    def touch_telemetry(self, remote_ip=None, metadata=None):
        """Actualiza telemetría del reloj sin bloquear peticiones ADMS concurrentes."""
        self.ensure_one()
        vals = {"last_seen": fields.Datetime.now()}
        if remote_ip:
            vals["ip_address"] = remote_ip
        if metadata:
            if metadata.get("fw_version"):
                vals["fw_version"] = metadata["fw_version"]
            if metadata.get("push_version"):
                vals["push_version"] = metadata["push_version"]
            if metadata.get("raw_request"):
                vals["last_raw_request"] = metadata["raw_request"][:4000]
        try:
            with self.env.cr.savepoint():
                self.env.cr.execute(
                    "SELECT id FROM zk_device WHERE id = %s FOR UPDATE SKIP LOCKED",
                    (self.id,),
                    log_exceptions=False,
                )
                if not self.env.cr.fetchone():
                    return
                self.sudo().write(vals)
        except (psycopg2.errors.LockNotAvailable, psycopg2.OperationalError):
            _logger.debug(
                "ZKTeco ADMS (%s): omitiendo actualización de telemetría por bloqueo concurrente.",
                self.sn,
            )

    def action_open_logs(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Checadas - %s", self.name),
            "res_model": "zk.attendance.log",
            "view_mode": "tree,form",
            "domain": [("device_id", "=", self.id)],
            "context": {"default_device_id": self.id},
        }

    def action_open_pending_logs(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Checadas Pendientes - %s", self.name),
            "res_model": "zk.attendance.log",
            "view_mode": "tree,form",
            "domain": [
                ("device_id", "=", self.id),
                ("state", "in", ("pending", "pending_employee", "error")),
            ],
            "context": {"default_device_id": self.id},
        }

    def action_reprocess_pending_logs(self):
        logs = self.env["zk.attendance.log"].search([
            ("device_id", "in", self.ids),
            ("state", "in", ("pending", "pending_employee", "error")),
        ], order="punch_time asc, id asc")
        processed = logs.action_process_logs()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Reprocesamiento ZKTeco"),
                "message": _("Se procesaron %s registros de %s revisados.", processed, len(logs)),
                "type": "success",
                "sticky": False,
            },
        }

    def action_reset_stamp(self):
        self.write({"attlog_stamp": "0", "operlog_stamp": "0"})
        for device in self:
            self.env["zk.device.command"].create({
                "device_id": device.id,
                "command": "CHECK",
            })
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Resincronización solicitada"),
                "message": _("Se reinició el Stamp a 0 y se encoló comando CHECK para el reloj."),
                "type": "info",
                "sticky": False,
            },
        }

    def action_open_users(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Usuarios en Reloj - %s", self.name),
            "res_model": "zk.device.user",
            "view_mode": "tree,form",
            "domain": [("device_id", "=", self.id)],
            "context": {"default_device_id": self.id},
        }

    def action_queue_userinfo_command(self):
        for device in self:
            self.env["zk.device.command"].create({
                "device_id": device.id,
                "command": "DATA QUERY USERINFO",
            })
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Consulta de usuarios encolada"),
                "message": _("El reloj enviará su lista de usuarios en el siguiente ciclo."),
                "type": "info",
                "sticky": False,
            },
        }

    def action_queue_info_command(self):
        for device in self:
            self.env["zk.device.command"].create({
                "device_id": device.id,
                "command": "INFO",
            })
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Comando INFO encolado"),
                "message": _("El reloj recibirá el comando en el siguiente heartbeat."),
                "type": "info",
                "sticky": False,
            },
        }

    def action_queue_check_command(self):
        for device in self:
            self.env["zk.device.command"].create({
                "device_id": device.id,
                "command": "CHECK",
            })
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Comando CHECK encolado"),
                "message": _("El reloj recibirá el comando en el siguiente heartbeat."),
                "type": "info",
                "sticky": False,
            },
        }
