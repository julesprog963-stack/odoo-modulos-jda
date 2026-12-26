from odoo import fields, models


class ZkDeviceCommand(models.Model):
    _name = "zk.device.command"
    _description = "Cola de Comandos ADMS ZKTeco"
    _order = "id desc"

    device_id = fields.Many2one(
        "zk.device",
        string="Checador",
        required=True,
        ondelete="cascade",
        index=True,
    )
    command = fields.Selection(
        selection=[
            ("INFO", "INFO (Solicitar información del equipo)"),
            ("CHECK", "CHECK (Verificar/enviar registros nuevos)"),
            ("DATA QUERY USERINFO", "DATA QUERY USERINFO (Descargar lista de usuarios)"),
        ],
        string="Comando",
        required=True,
        default="INFO",
    )
    state = fields.Selection(
        selection=[
            ("pending", "Pendiente"),
            ("sent", "Enviado"),
            ("done", "Confirmado"),
            ("error", "Error"),
        ],
        string="Estado",
        default="pending",
        required=True,
        index=True,
    )
    sent_at = fields.Datetime(string="Enviado el", readonly=True)
    done_at = fields.Datetime(string="Confirmado el", readonly=True)
    response_raw = fields.Text(string="Respuesta del Reloj", readonly=True)
