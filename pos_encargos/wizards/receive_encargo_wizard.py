from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare


class ReceiveEncargoWizard(models.TransientModel):
    _name = "pos.encargo.receive.wizard"
    _description = "Capturar recepción de piezas de encargos"

    picking_id = fields.Many2one("stock.picking", required=True, readonly=True)
    line_ids = fields.One2many("pos.encargo.receive.wizard.line", "wizard_id", string="Piezas")

    @api.model
    def default_get(self, field_list):
        values = super().default_get(field_list)
        picking = self.env["stock.picking"].browse(self.env.context.get("default_picking_id")).exists()
        if picking and "line_ids" in field_list:
            pending_lines = picking._get_pending_receipt_encargo_lines()
            if not pending_lines:
                pending_lines = picking.encargo_history_line_ids.filtered(
                    lambda line: line.state not in ("cancelled", "delivered") and line.quantity_remaining > 0
                )
            values["line_ids"] = [
                (
                    0,
                    0,
                    {
                        "encargo_line_id": line.id,
                        "quantity_received_now": line.quantity_remaining,
                        "unit_price": 0.0,
                        "shelf_location": line.shelf_location or False,
                    },
                )
                for line in pending_lines
            ]
        return values

    def action_validate_receipt(self):
        self.ensure_one()
        if not self.line_ids:
            raise ValidationError(_("No hay piezas de encargos asociadas a esta recepción."))
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        for wizard_line in self.line_ids:
            if wizard_line.is_wrong_item:
                outcome_val = "wrong_item"
                qty = 0.0
                total_price = 0.0
                note_val = (wizard_line.note or "").strip() or _("Pieza equivocada o dañada")
                shelf_val = False
            else:
                qty = wizard_line.quantity_received_now
                if float_compare(qty, 0.0, precision_digits=precision) < 0:
                    raise ValidationError(_("La cantidad que llegó no puede ser negativa."))
                if float_compare(qty, wizard_line.remaining_quantity, precision_digits=precision) > 0:
                    raise ValidationError(
                        _("No puede recibir más piezas (%g) de las que debían llegar (%g) para %s.")
                        % (qty, wizard_line.remaining_quantity, wizard_line.product_name)
                    )
                if float_compare(qty, 0.0, precision_digits=precision) == 0:
                    outcome_val = "missing"
                    total_price = 0.0
                    shelf_val = False
                else:
                    if wizard_line.unit_price <= 0 or wizard_line.final_price <= 0:
                        raise ValidationError(
                            _("Capture el precio por unidad (a cómo) de %s.") % wizard_line.product_name
                        )
                    total_price = wizard_line.final_price
                    is_complete = float_compare(qty, wizard_line.remaining_quantity, precision_digits=precision) >= 0
                    outcome_val = "accepted" if is_complete else "partial"
                    shelf_val = (wizard_line.shelf_location or "").strip() or False
                note_val = wizard_line.note

            self.env["pos.encargo.receipt"].create({
                "encargo_id": wizard_line.encargo_line_id.encargo_id.id,
                "line_id": wizard_line.encargo_line_id.id,
                "picking_id": self.picking_id.id,
                "outcome": outcome_val,
                "quantity": qty,
                "final_price": total_price,
                "shelf_location": shelf_val,
                "note": note_val,
                "operation_uid": "encargo-receipt-%s-%s" % (self.id, wizard_line.encargo_line_id.id),
            })
        if self.picking_id.state == "done":
            self.picking_id.encargo_receipt_line_ids.filtered(lambda receipt: not receipt.applied).action_apply()
            return {"type": "ir.actions.act_window_close"}
        return self.picking_id.with_context(skip_encargo_price_wizard=True).button_validate()


class ReceiveEncargoWizardLine(models.TransientModel):
    _name = "pos.encargo.receive.wizard.line"
    _description = "Resultado de recepción de pieza de encargo"

    wizard_id = fields.Many2one("pos.encargo.receive.wizard", required=True, ondelete="cascade")
    encargo_line_id = fields.Many2one("pos.encargo.line", required=True, readonly=True)
    folio = fields.Char(related="encargo_line_id.encargo_id.name")
    customer_name = fields.Char(related="encargo_line_id.customer_name")
    customer_phone = fields.Char(related="encargo_line_id.customer_phone", string="Teléfono")
    product_name = fields.Char(related="encargo_line_id.product_name")
    barcode = fields.Char(related="encargo_line_id.barcode")
    remaining_quantity = fields.Float(related="encargo_line_id.quantity_remaining", string="Debían llegar")
    is_wrong_item = fields.Boolean(string="Equiv./Dañada", default=False)
    quantity_received_now = fields.Float(string="Llegaron", required=True, default=0.0)
    unit_price = fields.Monetary(string="Precio c/u", default=0.0)
    final_price = fields.Monetary(
        string="Total",
        compute="_compute_final_price",
        inverse="_inverse_final_price",
        store=True,
    )
    shelf_location = fields.Char(string="Ubicación / Gaveta")
    outcome = fields.Selection(
        [
            ("complete", "Recibo completo"),
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada"),
        ],
        compute="_compute_outcome",
        store=True,
        readonly=True,
        string="Estado",
    )
    note = fields.Char(string="Observación")
    currency_id = fields.Many2one(related="encargo_line_id.currency_id")

    @api.depends("is_wrong_item", "quantity_received_now", "remaining_quantity")
    def _compute_outcome(self):
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        for line in self:
            if line.is_wrong_item:
                line.outcome = "wrong_item"
            elif float_compare(line.quantity_received_now, 0.0, precision_digits=precision) <= 0:
                line.outcome = "missing"
            elif float_compare(line.quantity_received_now, line.remaining_quantity, precision_digits=precision) < 0:
                line.outcome = "partial"
            else:
                line.outcome = "complete"

    @api.depends("quantity_received_now", "unit_price")
    def _compute_final_price(self):
        for line in self:
            if line.quantity_received_now > 0 and not line.is_wrong_item:
                line.final_price = line.quantity_received_now * (line.unit_price or 0.0)
            else:
                line.final_price = 0.0

    def _inverse_final_price(self):
        for line in self:
            if line.quantity_received_now > 0 and not line.is_wrong_item:
                line.unit_price = (line.final_price or 0.0) / line.quantity_received_now
            else:
                line.unit_price = 0.0

    @api.onchange("is_wrong_item")
    def _onchange_is_wrong_item(self):
        for line in self:
            if line.is_wrong_item:
                line.quantity_received_now = 0.0
                line.unit_price = 0.0
                line.final_price = 0.0
                line.shelf_location = False

    @api.onchange("quantity_received_now")
    def _onchange_quantity_received_now(self):
        for line in self:
            if line.quantity_received_now <= 0:
                line.unit_price = 0.0
                line.final_price = 0.0
                line.shelf_location = False


class PosEncargoWrongItemWizard(models.TransientModel):
    _name = "pos.encargo.wrong.item.wizard"
    _description = "Reportar pieza equivocada o dañada para devolver a proveedor"

    line_id = fields.Many2one("pos.encargo.line", required=True, readonly=True)
    folio = fields.Char(related="line_id.encargo_id.name", string="Folio")
    product_name = fields.Char(related="line_id.product_name", string="Pieza")
    supplier_id = fields.Many2one(related="line_id.supplier_id", string="Proveedor")
    note = fields.Char(string="Motivo / observación (opcional)", required=False)

    def action_confirm(self):
        self.ensure_one()
        self.line_id.action_mark_wrong_item(note=self.note)
        return {"type": "ir.actions.act_window_close"}


class PosEncargoReceivePieceWizard(models.TransientModel):
    _name = "pos.encargo.receive.piece.wizard"
    _description = "Capturar llegada individual de pieza de encargo"

    picking_id = fields.Many2one("stock.picking", required=True, readonly=True)
    line_id = fields.Many2one("pos.encargo.line", required=True, readonly=True)
    folio = fields.Char(related="line_id.encargo_id.name", string="Folio")
    customer_name = fields.Char(related="line_id.customer_name", string="Cliente")
    customer_phone = fields.Char(related="line_id.customer_phone", string="Teléfono")
    product_name = fields.Char(related="line_id.product_name", string="Pieza solicitada")
    motorcycle_model = fields.Char(related="line_id.motorcycle_model", string="Modelo de moto")
    motorcycle_year = fields.Char(related="line_id.motorcycle_year", string="Año")
    barcode = fields.Char(related="line_id.barcode", string="Código")
    supplier_id = fields.Many2one(related="line_id.supplier_id", string="Proveedor")
    quantity_ordered = fields.Float(related="line_id.quantity", string="Pedido original")
    quantity_already_received = fields.Float(related="line_id.quantity_received", string="Ya recibido")
    remaining_quantity = fields.Float(related="line_id.quantity_remaining", string="Debían llegar")
    folio_initial_advance = fields.Monetary(related="line_id.folio_initial_advance", string="Anticipo folio")
    currency_id = fields.Many2one(related="line_id.currency_id")
    is_wrong_item = fields.Boolean(string="Equivocada / Dañada (devolver a proveedor)", default=False)
    quantity_received_now = fields.Float(string="Llegaron", required=True, default=0.0)
    unit_price = fields.Monetary(string="Precio c/u (venta)", default=0.0)
    final_price = fields.Monetary(
        string="Total de esta llegada",
        compute="_compute_final_price",
        inverse="_inverse_final_price",
        store=True,
    )
    shelf_location = fields.Char(string="Ubicación / Gaveta (opcional)")
    outcome = fields.Selection(
        [
            ("complete", "Recibo completo"),
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada"),
        ],
        compute="_compute_outcome",
        store=True,
        readonly=True,
        string="Resultado",
    )
    note = fields.Char(string="Observación (opcional)")

    @api.model
    def default_get(self, field_list):
        values = super().default_get(field_list)
        line = self.env["pos.encargo.line"].browse(
            values.get("line_id") or self.env.context.get("default_line_id")
        ).exists()
        if line:
            if "quantity_received_now" in field_list and not values.get("quantity_received_now"):
                values["quantity_received_now"] = line.quantity_remaining
            if "shelf_location" in field_list and not values.get("shelf_location") and line.shelf_location:
                values["shelf_location"] = line.shelf_location
        return values

    @api.depends("is_wrong_item", "quantity_received_now", "remaining_quantity")
    def _compute_outcome(self):
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        for wiz in self:
            if wiz.is_wrong_item:
                wiz.outcome = "wrong_item"
            elif float_compare(wiz.quantity_received_now, 0.0, precision_digits=precision) <= 0:
                wiz.outcome = "missing"
            elif float_compare(wiz.quantity_received_now, wiz.remaining_quantity, precision_digits=precision) < 0:
                wiz.outcome = "partial"
            else:
                wiz.outcome = "complete"

    @api.depends("quantity_received_now", "unit_price", "is_wrong_item")
    def _compute_final_price(self):
        for wiz in self:
            if wiz.quantity_received_now > 0 and not wiz.is_wrong_item:
                wiz.final_price = wiz.quantity_received_now * (wiz.unit_price or 0.0)
            else:
                wiz.final_price = 0.0

    def _inverse_final_price(self):
        for wiz in self:
            if wiz.quantity_received_now > 0 and not wiz.is_wrong_item:
                wiz.unit_price = (wiz.final_price or 0.0) / wiz.quantity_received_now
            else:
                wiz.unit_price = 0.0

    @api.onchange("is_wrong_item")
    def _onchange_is_wrong_item(self):
        for wiz in self:
            if wiz.is_wrong_item:
                wiz.quantity_received_now = 0.0
                wiz.unit_price = 0.0
                wiz.final_price = 0.0
                wiz.shelf_location = False

    @api.onchange("quantity_received_now")
    def _onchange_quantity_received_now(self):
        for wiz in self:
            if wiz.quantity_received_now <= 0:
                wiz.unit_price = 0.0
                wiz.final_price = 0.0
                wiz.shelf_location = False

    def action_validate_piece(self):
        self.ensure_one()
        line = self.line_id
        if not line:
            raise ValidationError(_("No se encontró la pieza del encargo."))
        if not self.picking_id:
            raise ValidationError(_("No se encontró la recepción asociada a esta pieza."))
        precision = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        if self.is_wrong_item:
            outcome_val = "wrong_item"
            outcome_case = "wrong_item"
            qty = 0.0
            total_price = 0.0
            note_val = (self.note or "").strip() or _("Pieza equivocada o dañada")
            shelf_val = False
        else:
            qty = self.quantity_received_now
            if float_compare(qty, 0.0, precision_digits=precision) < 0:
                raise ValidationError(_("La cantidad que llegó no puede ser negativa."))
            if float_compare(qty, self.remaining_quantity, precision_digits=precision) > 0:
                raise ValidationError(
                    _("No puede recibir más piezas (%g) de las que debían llegar (%g) para %s.")
                    % (qty, self.remaining_quantity, line.product_name)
                )
            if float_compare(qty, 0.0, precision_digits=precision) == 0:
                outcome_val = "missing"
                outcome_case = "missing"
                total_price = 0.0
                shelf_val = False
            else:
                if self.unit_price <= 0 or self.final_price <= 0:
                    raise ValidationError(
                        _("Capture el precio por unidad (a cómo) de %s.") % line.product_name
                    )
                total_price = self.final_price
                is_complete = float_compare(qty, self.remaining_quantity, precision_digits=precision) >= 0
                outcome_val = "accepted" if is_complete else "partial"
                outcome_case = "complete" if is_complete else "partial"
                shelf_val = (self.shelf_location or "").strip() or False
            note_val = self.note

        receipt = self.env["pos.encargo.receipt"].create({
            "encargo_id": line.encargo_id.id,
            "line_id": line.id,
            "picking_id": self.picking_id.id,
            "outcome": outcome_val,
            "quantity": qty,
            "final_price": total_price,
            "shelf_location": shelf_val,
            "note": note_val,
            "operation_uid": f"encargo-piece-{self.id}-{line.id}",
        })
        receipt.action_apply()
        if (
            self.picking_id.encargo_is_administrative_receipt
            and self.picking_id.encargo_receipt_status == "pending"
            and self.picking_id.encargo_pending_receipt_count == 0
        ):
            self.picking_id.encargo_receipt_status = "done"

        contact_action = {
            "type": "ir.actions.act_window",
            "name": _("Seguimiento con el cliente"),
            "res_model": "pos.encargo.contact.wizard",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {
                "default_line_id": line.id,
                "default_picking_id": self.picking_id.id,
                "default_outcome_case": outcome_case,
                "default_qty_expected": line.quantity,
                "default_qty_arrived": line.quantity_received,
                "default_qty_missing": line.quantity_remaining,
            },
        }

        if not self.is_wrong_item and float_compare(qty, 0.0, precision_digits=precision) > 0:
            copies = max(1, int(round(qty)))
            zpl_wizard = self.env["pos.encargo.zpl.wizard"].create({
                "line_ids": [(0, 0, {"encargo_line_id": line.id, "copies": copies})],
            })
            iot_job = zpl_wizard._try_enqueue_community_iot_zpl(origin_line=line)
            if iot_job:
                line._post_status_note(
                    _("Etiquetas ZPL (%s par(es)) enviadas automáticamente a impresora IoT (%s).")
                    % (copies, iot_job.device_id.name or iot_job.device_key)
                )
                return contact_action
            return {
                "type": "ir.actions.client",
                "tag": "pos_encargos.auto_print_zpl_and_next",
                "res_model": "pos.encargo.contact.wizard",
                "context": contact_action["context"],
                "params": {
                    "report_action": zpl_wizard.action_download_zpl(),
                    "next_action": contact_action,
                    "copies": copies,
                    "folio": line.encargo_id.name,
                },
            }

        return contact_action


class PosEncargoContactWizard(models.TransientModel):
    _name = "pos.encargo.contact.wizard"
    _description = "Notificar y registrar respuesta del cliente tras recepción"

    line_id = fields.Many2one("pos.encargo.line", required=True, readonly=True)
    picking_id = fields.Many2one("stock.picking", readonly=True)
    folio = fields.Char(related="line_id.encargo_id.name", string="Folio")
    customer_name = fields.Char(related="line_id.customer_name", string="Cliente")
    customer_phone = fields.Char(related="line_id.customer_phone", string="Teléfono")
    product_name = fields.Char(related="line_id.product_name", string="Pieza")
    motorcycle_model = fields.Char(related="line_id.motorcycle_model", string="Moto")
    shelf_location = fields.Char(related="line_id.shelf_location", string="Ubicación")
    outcome_case = fields.Selection(
        [
            ("complete", "Recibo completo"),
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada"),
        ],
        required=True,
        default="complete",
        string="Resultado",
    )
    qty_expected = fields.Float(string="Debían llegar", readonly=True)
    qty_arrived = fields.Float(string="Llegaron", readonly=True)
    qty_missing = fields.Float(string="Faltantes", readonly=True)
    amount_due = fields.Monetary(related="line_id.amount_due", string="Saldo pendiente")
    currency_id = fields.Many2one(related="line_id.currency_id")
    contact_step = fields.Selection(
        [("ask_call", "Llamada al cliente"), ("send_message", "Enviar WhatsApp")],
        default="ask_call",
        required=True,
    )
    instruction_title = fields.Char(compute="_compute_prompt_texts")
    instruction_message = fields.Text(compute="_compute_prompt_texts")
    whatsapp_message = fields.Text(string="Mensaje de WhatsApp a enviar")

    @api.model
    def default_get(self, field_list):
        values = super().default_get(field_list)
        line = self.env["pos.encargo.line"].browse(
            values.get("line_id") or self.env.context.get("default_line_id")
        ).exists()
        if line:
            outcome_case = (
                values.get("outcome_case")
                or self.env.context.get("default_outcome_case")
                or line._infer_outcome_context()
            )
            values.setdefault("outcome_case", outcome_case)
            if "qty_expected" in field_list and not values.get("qty_expected"):
                values["qty_expected"] = line.quantity
            if "qty_arrived" in field_list and not values.get("qty_arrived"):
                values["qty_arrived"] = line.quantity_received
            if "qty_missing" in field_list and not values.get("qty_missing"):
                values["qty_missing"] = line.quantity_remaining
            if "whatsapp_message" in field_list and not values.get("whatsapp_message"):
                values["whatsapp_message"] = line._build_whatsapp_message(outcome_context=outcome_case)
        return values

    @api.depends(
        "outcome_case",
        "customer_name",
        "customer_phone",
        "folio",
        "product_name",
        "shelf_location",
        "qty_expected",
        "qty_arrived",
        "qty_missing",
    )
    def _compute_prompt_texts(self):
        for wiz in self:
            customer = wiz.customer_name or _("el cliente")
            phone = wiz.customer_phone or _("sin teléfono")
            folio = wiz.folio or ""
            piece = wiz.product_name or ""
            expected = wiz.qty_expected or 0.0
            arrived = wiz.qty_arrived or 0.0
            missing = wiz.qty_missing or 0.0
            ubic_txt = _(" (Ubicación: %s)") % wiz.shelf_location if wiz.shelf_location else ""
            if wiz.outcome_case == "complete":
                wiz.instruction_title = _("¡Pieza completa recibida! Contactar al cliente")
                wiz.instruction_message = _(
                    "Contactar con %(customer)s al número %(phone)s para avisarle que su pieza \"%(piece)s\" "
                    "del folio %(folio)s ya llegó completa (%(arrived)g de %(expected)g)%(ubic)s. ¿Qué respondió?",
                    customer=customer,
                    phone=phone,
                    piece=piece,
                    folio=folio,
                    arrived=arrived,
                    expected=expected,
                    ubic=ubic_txt,
                )
            elif wiz.outcome_case == "partial":
                wiz.instruction_title = _("Recepción parcial: contactar al cliente")
                wiz.instruction_message = _(
                    "Llegaron %(arrived)g de %(expected)g pieza(s) de \"%(piece)s\" (faltan %(missing)g) del folio %(folio)s. "
                    "Contactar con %(customer)s al número %(phone)s para confirmar si desea reencargar el faltante, "
                    "cerrar con lo recibido o pasar a devolución.",
                    arrived=arrived,
                    expected=expected,
                    piece=piece,
                    missing=missing,
                    folio=folio,
                    customer=customer,
                    phone=phone,
                )
            elif wiz.outcome_case == "wrong_item":
                wiz.instruction_title = _("Pieza equivocada o dañada: contactar al cliente")
                wiz.instruction_message = _(
                    "La pieza \"%(piece)s\" del folio %(folio)s llegó equivocada o dañada del proveedor. "
                    "Contactar con %(customer)s al número %(phone)s para definir si se reencarga o pasa a devolución / vale en caja.",
                    piece=piece,
                    folio=folio,
                    customer=customer,
                    phone=phone,
                )
            else:
                wiz.instruction_title = _("Pieza no llegó: contactar al cliente")
                wiz.instruction_message = _(
                    "No llegó la pieza \"%(piece)s\" (0 de %(expected)g) del folio %(folio)s. "
                    "Contactar con %(customer)s al número %(phone)s para definir si desea reencargarla o pasar a devolución / vale en caja.",
                    piece=piece,
                    expected=expected,
                    folio=folio,
                    customer=customer,
                    phone=phone,
                )

    def action_customer_answered(self):
        self.ensure_one()
        if self.outcome_case == "complete":
            self.line_id.action_mark_received_informed()
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Cliente enterado"),
                    "message": _("%s pasó a estado Recibido - Enterado.") % self.line_id.product_name,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.act_window_close"},
                },
            }
        return {
            "type": "ir.actions.act_window",
            "name": _("¿Qué decidió el cliente?"),
            "res_model": "pos.encargo.decision.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_line_id": self.line_id.id,
                "default_picking_id": self.picking_id.id if self.picking_id else False,
                "default_outcome_case": self.outcome_case,
                "default_qty_expected": self.qty_expected,
                "default_qty_arrived": self.qty_arrived,
                "default_qty_missing": self.qty_missing,
            },
        }

    def action_customer_no_answer(self):
        self.ensure_one()
        self.contact_step = "send_message"
        return {
            "type": "ir.actions.act_window",
            "name": _("Enviar mensaje por WhatsApp"),
            "res_model": "pos.encargo.contact.wizard",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
        }

    def action_back_to_call_step(self):
        self.ensure_one()
        self.contact_step = "ask_call"
        return {
            "type": "ir.actions.act_window",
            "name": _("Seguimiento con el cliente"),
            "res_model": "pos.encargo.contact.wizard",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
        }

    def action_send_whatsapp_message(self):
        self.ensure_one()
        result = self.line_id.action_send_whatsapp_followup(
            outcome_context=self.outcome_case,
            custom_message=self.whatsapp_message,
        )
        if result["sent_via_api"]:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("WhatsApp enviado"),
                    "message": _("Mensaje enviado por API y estado actualizado para %s.") % self.customer_name,
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.act_window_close"},
                },
            }
        if result.get("delivery_mode") == "meta_cloud_api" and result.get("error"):
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Error al enviar por Meta WhatsApp API"),
                    "message": _(
                        "%s. Se guardó el registro en la bitácora; puedes reintentar o usar el botón WhatsApp manual en la tarjeta."
                    )
                    % result["error"],
                    "type": "danger",
                    "sticky": True,
                },
            }
        if result["whatsapp_url"]:
            return {
                "type": "ir.actions.act_url",
                "url": result["whatsapp_url"],
                "target": "new",
                "close": True,
            }
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Estado actualizado"),
                "message": _("El estado pasó a Mensaje, pero el teléfono del cliente no es válido para abrir wa.me."),
                "type": "warning",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }


class PosEncargoDecisionWizard(models.TransientModel):
    _name = "pos.encargo.decision.wizard"
    _description = "Registrar decisión del cliente en recepción parcial o faltante"

    line_id = fields.Many2one("pos.encargo.line", required=True, readonly=True)
    picking_id = fields.Many2one("stock.picking", readonly=True)
    folio = fields.Char(related="line_id.encargo_id.name", string="Folio")
    customer_name = fields.Char(related="line_id.customer_name", string="Cliente")
    customer_phone = fields.Char(related="line_id.customer_phone", string="Teléfono")
    product_name = fields.Char(related="line_id.product_name", string="Pieza")
    outcome_case = fields.Selection(
        [
            ("partial", "Recibo parcial"),
            ("missing", "No llegó"),
            ("wrong_item", "Equivocada / Dañada"),
        ],
        required=True,
        default="partial",
    )
    qty_expected = fields.Float(string="Debían llegar", readonly=True)
    qty_arrived = fields.Float(string="Llegaron", readonly=True)
    qty_missing = fields.Float(string="Faltantes", readonly=True)
    decision_prompt = fields.Text(compute="_compute_decision_prompt")
    decision_note = fields.Char(string="Observación / acuerdo (opcional)")

    @api.depends("outcome_case", "customer_name", "product_name", "qty_expected", "qty_arrived", "qty_missing")
    def _compute_decision_prompt(self):
        for wiz in self:
            customer = wiz.customer_name or _("El cliente")
            piece = wiz.product_name or ""
            if wiz.outcome_case == "partial":
                wiz.decision_prompt = _(
                    "%(customer)s contestó sobre la recepción parcial de \"%(piece)s\" (llegaron %(arrived)g de %(expected)g, faltan %(missing)g). "
                    "Seleccione si decidió reencargar el faltante, cerrar con lo recibido o pasar a devolución / reembolso en caja.",
                    customer=customer,
                    piece=piece,
                    arrived=wiz.qty_arrived,
                    expected=wiz.qty_expected,
                    missing=wiz.qty_missing,
                )
            elif wiz.outcome_case == "wrong_item":
                wiz.decision_prompt = _(
                    "%(customer)s contestó sobre \"%(piece)s\" (llegó equivocada o dañada). "
                    "Seleccione si decidió reencargarla o pasar a devolución / reembolso en caja.",
                    customer=customer,
                    piece=piece,
                )
            else:
                wiz.decision_prompt = _(
                    "%(customer)s contestó sobre \"%(piece)s\" (no llegó: 0 de %(expected)g). "
                    "Seleccione si decidió reencargarla o pasar a devolución / reembolso en caja.",
                    customer=customer,
                    piece=piece,
                    expected=wiz.qty_expected,
                )

    def action_decision_reorder(self):
        self.ensure_one()
        if self.outcome_case == "partial":
            self.line_id.action_partial_reorder_remaining()
        else:
            self.line_id.action_missing_reorder()
        if (self.decision_note or "").strip():
            self.line_id._post_status_note(_("Nota de seguimiento: %s") % self.decision_note.strip())
        return {"type": "ir.actions.act_window_close"}

    def action_decision_close_received(self):
        self.ensure_one()
        self.line_id.action_partial_close_as_final(informed=True)
        if (self.decision_note or "").strip():
            self.line_id._post_status_note(_("Nota de seguimiento: %s") % self.decision_note.strip())
        return {"type": "ir.actions.act_window_close"}

    def action_decision_refund(self):
        self.ensure_one()
        if self.outcome_case == "partial":
            self.line_id.action_partial_mark_refund(note=self.decision_note)
        else:
            self.line_id.action_missing_mark_refund()
            if (self.decision_note or "").strip():
                self.line_id._post_status_note(_("Nota de devolución: %s") % self.decision_note.strip())
        return {"type": "ir.actions.act_window_close"}

    def action_back_to_contact(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Seguimiento con el cliente"),
            "res_model": "pos.encargo.contact.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_line_id": self.line_id.id,
                "default_picking_id": self.picking_id.id if self.picking_id else False,
                "default_outcome_case": self.outcome_case,
                "default_qty_expected": self.qty_expected,
                "default_qty_arrived": self.qty_arrived,
                "default_qty_missing": self.qty_missing,
            },
        }


class PosEncargoWhatsappReplyWizard(models.TransientModel):
    _name = "pos.encargo.whatsapp.reply.wizard"
    _description = "Responder a cliente por WhatsApp desde Centro WhatsApp"

    encargo_id = fields.Many2one("pos.encargo", required=True, readonly=True)
    line_id = fields.Many2one("pos.encargo.line", readonly=True)
    log_id = fields.Many2one("pos.encargo.whatsapp.log", readonly=True)
    folio = fields.Char(related="encargo_id.name", string="Folio")
    customer_name = fields.Char(related="encargo_id.customer_name", string="Cliente")
    customer_phone = fields.Char(related="encargo_id.customer_phone", string="Teléfono")
    product_name = fields.Char(related="line_id.product_name", string="Pieza")
    incoming_message = fields.Text(string="Mensaje del cliente", readonly=True)
    reply_message = fields.Text(string="Respuesta por WhatsApp", required=True)

    def action_send_reply(self):
        self.ensure_one()
        text = (self.reply_message or "").strip()
        if not text:
            raise UserError(_("Escribe una respuesta antes de enviar."))
        target_line = self.line_id or self.encargo_id.line_ids[:1]
        if not target_line:
            raise UserError(_("El folio no tiene piezas registradas para asociar el envío."))

        pending_logs = self.env["pos.encargo.whatsapp.log"]._wa_pending_for_reply(target_line)
        res = target_line._dispatch_whatsapp_message(text, "seller_reply")
        if res.get("sent_via_api"):
            if pending_logs:
                pending_logs.action_mark_attended()
            self.encargo_id.sudo().message_post(
                body=_("Respuesta WhatsApp enviada por %s: %s") % (self.env.user.name, text),
                author_id=self.env.user.partner_id.id,
            )
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("WhatsApp enviado"),
                    "message": _("Se envió tu respuesta a %s.") % (self.customer_name or self.customer_phone),
                    "type": "success",
                    "sticky": False,
                    "next": {"type": "ir.actions.act_window_close"},
                },
            }
        if res.get("error"):
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Error al enviar respuesta"),
                    "message": res["error"],
                    "type": "danger",
                    "sticky": True,
                },
            }
        if res.get("whatsapp_url"):
            return {
                "type": "ir.actions.act_url",
                "url": res["whatsapp_url"],
                "target": "new",
                "close": True,
            }
        return {"type": "ir.actions.act_window_close"}
