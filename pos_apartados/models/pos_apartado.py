import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class PosApartado(models.Model):
    _name = "pos.apartado"
    _description = "Apartado POS"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(
        string="Folio",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("Nuevo"),
        tracking=True,
    )
    customer_name = fields.Char(string="Nombre del cliente", required=True, tracking=True)
    customer_phone = fields.Char(string="Telefono", required=True, tracking=True)
    deadline_date = fields.Date(string="Fecha limite", tracking=True)
    line_ids = fields.One2many("pos.apartado.line", "apartado_id", string="Productos")
    payment_ids = fields.One2many("pos.apartado.payment", "apartado_id", string="Abonos")
    stock_move_ids = fields.One2many("stock.move", "apartado_id", string="Movimientos de reserva")
    amount_total = fields.Monetary(string="Total", compute="_compute_amounts", store=True)
    amount_paid = fields.Monetary(string="Abonado", compute="_compute_amounts", store=True)
    amount_refunded = fields.Monetary(string="Devuelto", compute="_compute_amounts", store=True)
    amount_due = fields.Monetary(string="Saldo pendiente", compute="_compute_amounts", store=True)
    currency_id = fields.Many2one(
        "res.currency",
        string="Moneda",
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    state = fields.Selection(
        [
            ("open", "Abierto"),
            ("paid", "Pagado"),
            ("cancelled", "Cancelado"),
            ("expired", "Vencido"),
            ("delivered", "Entregado"),
        ],
        string="Estado",
        default="open",
        required=True,
        tracking=True,
    )
    pos_config_id = fields.Many2one("pos.config", string="Punto de venta")
    final_pos_order_id = fields.Many2one("pos.order", string="Orden POS final", copy=False)
    pos_operation_uid = fields.Char(string="UID operacion POS", copy=False, index=True)
    company_id = fields.Many2one(
        "res.company",
        string="Compania",
        required=True,
        default=lambda self: self.env.company,
    )
    note = fields.Text(string="Notas")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Nuevo")) == _("Nuevo"):
                vals["name"] = self.env["ir.sequence"].next_by_code("pos.apartado") or _("Nuevo")
        records = super().create(vals_list)
        for record in records:
            record._reserve_stock_if_needed()
        return records

    @api.depends(
        "line_ids.price_subtotal",
        "payment_ids.amount",
        "payment_ids.kind",
        "payment_ids.state",
    )
    def _compute_amounts(self):
        for apartado in self:
            total = sum(apartado.line_ids.mapped("price_subtotal"))
            posted_payments = apartado.payment_ids.filtered(lambda p: p.state == "posted")
            paid = sum(
                posted_payments.filtered(lambda p: p.kind == "payment").mapped("amount")
            )
            refunded = sum(
                posted_payments.filtered(lambda p: p.kind == "refund").mapped("amount")
            )
            apartado.amount_total = total
            apartado.amount_paid = max(paid - refunded, 0.0)
            apartado.amount_refunded = refunded
            apartado.amount_due = max(total - apartado.amount_paid, 0.0)

    @api.constrains("line_ids")
    def _check_lines(self):
        for apartado in self:
            if not apartado.line_ids:
                raise ValidationError(_("El apartado debe tener al menos un producto."))

    @api.constrains("customer_phone")
    def _check_customer_phone(self):
        for apartado in self:
            if not re.fullmatch(r"\d{10}", apartado.customer_phone or ""):
                raise ValidationError(_("El telefono del cliente debe tener exactamente 10 digitos."))

    def action_cancel(self):
        for apartado in self:
            if apartado.state in ("delivered", "cancelled"):
                continue
            apartado._return_reserved_stock()
            apartado.state = "cancelled"

    def register_pos_transaction(
        self,
        amount,
        kind,
        pos_order_id=False,
        payment_method_name=False,
        pos_operation_uid=False,
        cancel_on_refund=False,
        reason=False,
    ):
        self.ensure_one()
        amount = float(amount or 0)
        if kind not in ("payment", "refund") or amount <= 0:
            raise UserError(_("El movimiento debe tener un importe mayor a cero."))
        if pos_operation_uid:
            existing = self.payment_ids.filtered(
                lambda payment: payment.pos_operation_uid == pos_operation_uid
            )
            if existing:
                return existing[0]

        if kind == "payment":
            if self.state not in ("open", "expired"):
                raise UserError(_("Solo se pueden registrar abonos en apartados abiertos o vencidos."))
            if self.currency_id.compare_amounts(amount, self.amount_due) == 1:
                raise UserError(
                    _(
                        "El abono no puede ser mayor al saldo pendiente. "
                        "Saldo pendiente: %(saldo)s; abono recibido: %(abono)s."
                    )
                    % {
                        "saldo": self.currency_id.format(self.amount_due),
                        "abono": self.currency_id.format(amount),
                    }
                )
        else:
            if self.state in ("cancelled", "delivered"):
                raise UserError(_("Este apartado ya no admite devoluciones."))
            if self.currency_id.compare_amounts(amount, self.amount_paid) == 1:
                raise UserError(_("La devolución no puede superar el importe abonado."))

        payment = self.env["pos.apartado.payment"].create(
            {
                "apartado_id": self.id,
                "kind": kind,
                "amount": amount,
                "pos_order_id": pos_order_id,
                "payment_method_name": payment_method_name,
                "pos_operation_uid": pos_operation_uid,
                "reason": reason,
                "state": "posted",
            }
        )
        if kind == "payment" and self.amount_due <= 0:
            self.state = "paid"
        elif kind == "refund" and cancel_on_refund:
            self._return_reserved_stock()
            self.state = "cancelled"
        return payment

    def action_mark_expired(self):
        for apartado in self:
            if apartado.state == "open":
                apartado.state = "expired"

    def action_mark_delivered(self):
        for apartado in self:
            if apartado.state != "paid":
                raise UserError(_("Solo se puede entregar un apartado pagado."))
            apartado._deliver_reserved_stock()
            apartado.state = "delivered"

    def action_reopen(self):
        for apartado in self:
            if apartado.state not in ("cancelled", "expired"):
                continue
            if apartado.amount_refunded > 0:
                raise UserError(_("Un apartado con reembolso no puede reabrirse."))
            apartado.state = "open"
            apartado._reserve_stock_if_needed()

    def register_payment_from_pos(
        self,
        amount,
        pos_order_id=False,
        payment_method_name=False,
        pos_operation_uid=False,
    ):
        return self.register_pos_transaction(
            amount,
            "payment",
            pos_order_id=pos_order_id,
            payment_method_name=payment_method_name,
            pos_operation_uid=pos_operation_uid,
        )

    def set_final_pos_order(self, pos_order_id):
        self.ensure_one()
        self.final_pos_order_id = pos_order_id
        if self.amount_due <= 0 and self.state == "open":
            self.state = "paid"

    @api.model
    def pos_create_apartado(self, payload):
        raise UserError(
            _(
                "El apartado se crea hasta validar el pago del anticipo. "
                "Recarga el Punto de Venta para usar el flujo actualizado."
            )
        )

    @api.model
    def pos_search_apartados(self, term=False):
        domain = [("state", "in", ["open", "expired", "paid"])]
        if term:
            domain += [
                "|",
                "|",
                ("name", "ilike", term),
                ("customer_name", "ilike", term),
                ("customer_phone", "ilike", term),
            ]
        return self.search(domain, order="customer_name asc, name asc", limit=200)._export_list_for_pos()

    @api.model
    def pos_register_payment(self, apartado_id, amount, payment_method_name=False):
        raise UserError(
            _(
                "El abono se registra hasta validar el pago en Punto de Venta. "
                "Recarga el Punto de Venta para usar el flujo actualizado."
            )
        )

    @api.model
    def pos_cancel_apartado(self, apartado_id):
        apartado = self.browse(apartado_id).exists()
        if not apartado:
            raise UserError(_("No se encontro el apartado."))
        apartado.action_cancel()
        return apartado._export_for_pos()

    @api.model
    def pos_deliver_apartado(self, apartado_id):
        apartado = self.browse(apartado_id).exists()
        if not apartado:
            raise UserError(_("No se encontro el apartado."))
        apartado.action_mark_delivered()
        return apartado._export_for_pos()

    def _export_for_pos(self):
        result = self._export_list_for_pos()
        return result[0] if len(result) == 1 else result

    def _export_list_for_pos(self):
        result = []
        for apartado in self:
            result.append(
                {
                    "id": apartado.id,
                    "name": apartado.name,
                    "customer_name": apartado.customer_name,
                    "customer_phone": apartado.customer_phone,
                    "deadline_date": apartado.deadline_date.isoformat() if apartado.deadline_date else False,
                    "amount_total": apartado.amount_total,
                    "amount_paid": apartado.amount_paid,
                    "amount_refunded": apartado.amount_refunded,
                    "amount_due": apartado.amount_due,
                    "state": apartado.state,
                    "lines": [
                        {
                            "product_id": line.product_id.id,
                            "product_name": line.product_id.display_name,
                            "qty": line.qty,
                            "price_unit": line.price_unit,
                            "discount": line.discount,
                            "price_subtotal": line.price_subtotal,
                        }
                        for line in apartado.line_ids
                    ],
                    "payments": [
                        {
                            "id": payment.id,
                            "date": fields.Datetime.to_string(payment.create_date)
                            if payment.create_date
                            else False,
                            "amount": payment.amount,
                            "kind": payment.kind,
                            "payment_method_name": payment.payment_method_name or "",
                            "pos_order_name": payment.pos_order_id.name or "",
                            "reason": payment.reason or "",
                        }
                        for payment in apartado.payment_ids.filtered(
                            lambda item: item.state == "posted"
                        ).sorted(lambda item: (item.create_date, item.id))
                    ],
                }
            )
        return result

    def _get_available_stock_location(self, product, qty, config):
        self.ensure_one()
        Quant = self.env["stock.quant"].sudo()
        apartado_location = config.apartado_location_id
        candidate_locations = (
            config.picking_type_id.default_location_src_id
            | config.picking_type_id.warehouse_id.lot_stock_id
        ).filtered(lambda location: location and location.usage == "internal")

        for location in candidate_locations:
            available = Quant._get_available_quantity(product, location)
            if float_compare(available, qty, precision_rounding=product.uom_id.rounding) >= 0:
                return location

        quant_domain = [
            ("product_id", "=", product.id),
            ("location_id.usage", "=", "internal"),
            ("quantity", ">", 0),
        ]
        if self.company_id:
            quant_domain.append(("company_id", "in", [False, self.company_id.id]))
        for quant in Quant.search(quant_domain, order="quantity desc"):
            location = quant.location_id
            if apartado_location and (
                location == apartado_location or location.parent_path.startswith(apartado_location.parent_path)
            ):
                continue
            available = quant.quantity - quant.reserved_quantity
            if float_compare(available, qty, precision_rounding=product.uom_id.rounding) >= 0:
                return location
        return False

    def _reserve_stock_if_needed(self):
        StockMove = self.env["stock.move"]
        for apartado in self:
            config = apartado.pos_config_id
            if not config or not config.apartado_reserve_stock or not config.apartado_location_id:
                continue
            for line in apartado.line_ids.filtered(lambda l: l.product_id.type == "product"):
                if line.reserved_move_id and not line.release_move_id:
                    if line.reserved_move_id.state != "done":
                        line.reserved_move_id._action_assign()
                        line.reserved_move_id.quantity = line.qty
                        line.reserved_move_id.picked = True
                        line.reserved_move_id._action_done()
                    continue
                source = apartado._get_available_stock_location(line.product_id, line.qty, config)
                if not source:
                    raise UserError(
                        _(
                            "No hay stock suficiente de %(product)s para mover a Apartados. "
                            "Revisa la ubicacion de origen del Punto de Venta."
                        )
                        % {"product": line.product_id.display_name}
                    )
                move = StockMove.create(
                    {
                        "name": apartado.name,
                        "product_id": line.product_id.id,
                        "product_uom_qty": line.qty,
                        "product_uom": line.product_id.uom_id.id,
                        "location_id": source.id,
                        "location_dest_id": config.apartado_location_id.id,
                        "company_id": apartado.company_id.id,
                        "apartado_id": apartado.id,
                    }
                )
                move._action_confirm()
                move._action_assign()
                move.quantity = line.qty
                move.picked = True
                move._action_done()
                line.reserved_move_id = move.id
                line.release_move_id = False

    def _return_reserved_stock(self):
        StockMove = self.env["stock.move"]
        for apartado in self:
            config = apartado.pos_config_id
            apartado_location = config.apartado_location_id if config else False
            for line in apartado.line_ids.filtered(lambda l: l.product_id.type == "product"):
                move = line.reserved_move_id
                if not move or line.release_move_id:
                    continue
                if move.state != "done":
                    move._action_cancel()
                    continue
                destination = config.apartado_cancel_return_location_id or move.location_id
                if not destination or not apartado_location:
                    continue
                release_move = StockMove.create(
                    {
                        "name": _("%s - regreso apartado") % apartado.name,
                        "product_id": line.product_id.id,
                        "product_uom_qty": line.qty,
                        "product_uom": line.product_id.uom_id.id,
                        "location_id": apartado_location.id,
                        "location_dest_id": destination.id,
                        "company_id": apartado.company_id.id,
                        "apartado_id": apartado.id,
                    }
                )
                release_move._action_confirm()
                release_move._action_assign()
                release_move.quantity = line.qty
                release_move.picked = True
                release_move._action_done()
                line.release_move_id = release_move.id

    def _deliver_reserved_stock(self):
        customer_location = self.env.ref("stock.stock_location_customers", raise_if_not_found=False)
        if not customer_location:
            raise UserError(_("No se encontro la ubicacion de clientes."))
        StockMove = self.env["stock.move"]
        for apartado in self:
            config = apartado.pos_config_id
            apartado_location = config.apartado_location_id if config else False
            if not apartado_location:
                continue
            for line in apartado.line_ids.filtered(lambda l: l.product_id.type == "product"):
                move = line.reserved_move_id
                if not move or line.release_move_id:
                    continue
                if move.state != "done":
                    raise UserError(_("El producto apartado todavia no esta en la ubicacion Apartados."))
                release_move = StockMove.create(
                    {
                        "name": _("%s - entrega apartado") % apartado.name,
                        "product_id": line.product_id.id,
                        "product_uom_qty": line.qty,
                        "product_uom": line.product_id.uom_id.id,
                        "location_id": apartado_location.id,
                        "location_dest_id": customer_location.id,
                        "company_id": apartado.company_id.id,
                        "apartado_id": apartado.id,
                    }
                )
                release_move._action_confirm()
                release_move._action_assign()
                release_move.quantity = line.qty
                release_move.picked = True
                release_move._action_done()
                line.release_move_id = release_move.id


class PosApartadoLine(models.Model):
    _name = "pos.apartado.line"
    _description = "Linea de apartado POS"

    apartado_id = fields.Many2one("pos.apartado", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", string="Producto", required=True)
    qty = fields.Float(string="Cantidad", default=1.0, required=True)
    price_unit = fields.Monetary(string="Precio unitario", required=True)
    discount = fields.Float(string="Descuento (%)", default=0.0)
    price_subtotal = fields.Monetary(string="Subtotal", compute="_compute_subtotal", store=True)
    currency_id = fields.Many2one(related="apartado_id.currency_id", store=True)
    reserved_move_id = fields.Many2one("stock.move", string="Movimiento de reserva", copy=False)
    release_move_id = fields.Many2one("stock.move", string="Movimiento de salida", copy=False)

    @api.depends("qty", "price_unit", "discount")
    def _compute_subtotal(self):
        for line in self:
            line.price_subtotal = line.qty * line.price_unit * (1 - (line.discount or 0.0) / 100.0)

    @api.constrains("qty")
    def _check_qty(self):
        for line in self:
            if line.qty <= 0:
                raise ValidationError(_("La cantidad debe ser mayor a cero."))


class PosApartadoPayment(models.Model):
    _name = "pos.apartado.payment"
    _description = "Abono de apartado POS"
    _order = "create_date desc, id desc"

    apartado_id = fields.Many2one("pos.apartado", required=True, ondelete="cascade")
    kind = fields.Selection(
        [("payment", "Abono"), ("refund", "Devolución")],
        string="Tipo",
        required=True,
        default="payment",
    )
    amount = fields.Monetary(string="Importe", required=True)
    currency_id = fields.Many2one(related="apartado_id.currency_id", store=True)
    pos_order_id = fields.Many2one("pos.order", string="Orden POS relacionada", copy=False)
    payment_method_name = fields.Char(string="Metodo de pago")
    reason = fields.Char(string="Motivo / referencia")
    pos_operation_uid = fields.Char(string="UID operacion POS", copy=False, index=True)
    state = fields.Selection(
        [("draft", "Borrador"), ("posted", "Registrado"), ("cancelled", "Cancelado")],
        default="draft",
        required=True,
    )

    @api.constrains("amount")
    def _check_amount(self):
        for payment in self:
            if payment.amount <= 0:
                raise ValidationError(_("El abono debe ser mayor a cero."))

    @api.constrains("amount", "state", "apartado_id", "kind")
    def _check_apartado_not_overpaid(self):
        for payment in self.filtered(lambda item: item.state == "posted" and item.apartado_id):
            apartado = payment.apartado_id
            posted = apartado.payment_ids.filtered(lambda item: item.state == "posted")
            paid = sum(posted.filtered(lambda item: item.kind == "payment").mapped("amount"))
            refunded = sum(posted.filtered(lambda item: item.kind == "refund").mapped("amount"))
            total = sum(apartado.line_ids.mapped("price_subtotal"))
            if apartado.currency_id.compare_amounts(paid, total) == 1:
                raise ValidationError(
                    _(
                        "El total abonado no puede ser mayor al total del apartado. "
                        "Total: %(total)s; abonado: %(abonado)s."
                    )
                    % {
                        "total": apartado.currency_id.format(total),
                        "abonado": apartado.currency_id.format(paid),
                    }
                )
            if apartado.currency_id.compare_amounts(refunded, paid) == 1:
                raise ValidationError(
                    _(
                        "El total devuelto no puede ser mayor al total abonado. "
                        "Abonado: %(abonado)s; devuelto: %(devuelto)s."
                    )
                    % {
                        "abonado": apartado.currency_id.format(paid),
                        "devuelto": apartado.currency_id.format(refunded),
                    }
                )


class StockMove(models.Model):
    _inherit = "stock.move"

    apartado_id = fields.Many2one("pos.apartado", string="Apartado POS", copy=False)
