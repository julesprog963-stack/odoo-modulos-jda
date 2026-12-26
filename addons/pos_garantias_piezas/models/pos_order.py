import json
import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare


class _SafeOrderForUi:
    """Proxy an order with a core-compatible uid while preserving its display name."""

    def __init__(self, order):
        self._order = order
        self._safe_pos_reference = "POS-%014d" % order.id

    @property
    def pos_reference(self):
        return self._safe_pos_reference

    def __getattr__(self, name):
        return getattr(self._order, name)


class PosOrder(models.Model):
    _inherit = "pos.order"

    warranty_ids = fields.One2many(
        "pos.warranty",
        "pos_order_id",
        string="Garantías generadas",
        readonly=True,
    )
    warranty_count = fields.Integer(string="Garantías", compute="_compute_warranty_count")
    pos_warranty_replacement_payload_json = fields.Text(
        string="Payload de reemplazo de garantía POS",
        copy=False,
    )
    pos_warranty_claim_id = fields.Many2one(
        "pos.warranty.claim",
        string="Reclamación de garantía pendiente",
        copy=False,
        readonly=True,
        index=True,
        ondelete="set null",
        check_company=True,
    )

    @api.depends("warranty_ids")
    def _compute_warranty_count(self):
        for order in self:
            order.warranty_count = len(order.warranty_ids)

    def _create_warranties_from_order(self, replacement_claim=False):
        Warranty = self.env["pos.warranty"]
        created_warranties = Warranty.browse()
        for order in self:
            if order.state not in ("paid", "done", "invoiced"):
                continue
            for line in order.lines:
                created_warranties |= Warranty.create_from_pos_line(line)
            if replacement_claim and replacement_claim.replacement_pos_order_id == order:
                candidates = created_warranties.filtered(
                    lambda warranty: (
                        warranty.pos_order_id == order
                        and warranty.product_id == replacement_claim.replacement_product_id
                    )
                )
                replacement_warranty = candidates.sorted("id")[:1]
                if replacement_warranty:
                    origin = replacement_claim.warranty_id
                    replacement_warranty.write({
                        "replaced_from_warranty_id": origin.id,
                        "replacement_sequence": origin.replacement_sequence + 1,
                    })
        return created_warranties

    def action_view_warranties(self):
        action = self.env.ref("pos_garantias_piezas.action_pos_warranty").read()[0]
        action["domain"] = [("pos_order_id", "in", self.ids)]
        action["context"] = {"active_test": False}
        return action

    @staticmethod
    def _loads_warranty_payload(value):
        if not value:
            return False
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _warranty_claim_id(payload):
        if not isinstance(payload, dict):
            return 0
        try:
            claim_id = int(payload.get("claim_id") or 0)
        except (TypeError, ValueError):
            return 0
        return claim_id if claim_id > 0 else 0

    def _find_warranty_draft(self, claim_id, exclude_id=0):
        """Find the pending replacement order linked to a warranty claim."""
        try:
            claim_id = int(claim_id or 0)
        except (TypeError, ValueError):
            claim_id = 0
        if claim_id <= 0:
            return self.browse()

        domain = [
            ("state", "=", "draft"),
            ("id", "!=", exclude_id or 0),
            "|",
            ("pos_warranty_claim_id", "=", claim_id),
            ("pos_warranty_replacement_payload_json", "!=", False),
        ]
        candidates = self.search(domain, order="id")
        duplicate = candidates.filtered(
            lambda order: order.pos_warranty_claim_id.id == claim_id
        )[:1]
        if duplicate:
            return duplicate
        for candidate in candidates:
            payload = self._loads_warranty_payload(
                candidate.pos_warranty_replacement_payload_json
            )
            if self._warranty_claim_id(payload) == claim_id:
                return candidate
        return self.browse()

    @api.model
    def pos_find_warranty_draft(self, claim_id):
        draft = self._find_warranty_draft(claim_id)
        if not draft:
            return False
        return {
            "id": draft.id,
            "name": draft.pos_reference or draft.name or str(draft.id),
        }

    def _ensure_warranty_draft_available(self, claim_id, existing_order=False):
        """Allow only one pending replacement order for a warranty claim.

        The POS can send the same draft more than once when two requests arrive
        together.  A transaction advisory lock makes the check atomic without
        disabling the normal POS send button for unrelated sales.
        """
        try:
            claim_id = int(claim_id or 0)
        except (TypeError, ValueError):
            claim_id = 0
        if claim_id <= 0:
            return

        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            [f"pos_warranty_draft:{claim_id}"],
        )

        existing_id = existing_order.id if existing_order else 0
        duplicate = self._find_warranty_draft(claim_id, existing_id)
        if duplicate:
            order_label = duplicate.pos_reference or duplicate.name or duplicate.id
            raise UserError(
                _(
                    "Esta garantía ya fue enviada en la orden %s. "
                    "Cargue esa orden para continuar."
                )
                % order_label
            )

    def _order_fields(self, ui_order):
        values = super()._order_fields(ui_order)
        payload = self._loads_warranty_payload(
            ui_order.get("pos_warranty_replacement_payload")
        )
        if payload:
            values["pos_warranty_replacement_payload_json"] = json.dumps(payload, sort_keys=True)
            claim_id = self._warranty_claim_id(payload)
            if claim_id:
                values["pos_warranty_claim_id"] = claim_id
        return values

    def _apply_warranty_replacement_from_paid_order(self, payload):
        self.ensure_one()
        claim = self.env["pos.warranty.claim"].browse(payload.get("claim_id")).exists()
        replacement_product = self.env["product.product"].browse(
            payload.get("replacement_product_id")
        ).exists()
        if not claim or not replacement_product:
            raise UserError(_("No se encontró la reclamación o la pieza sustituta."))

        # Serialize validations for the same claim.  The second concurrent
        # validation will see the first one as replaced and will be rejected.
        self.env.cr.execute(
            "SELECT id FROM pos_warranty_claim WHERE id = %s FOR UPDATE",
            (claim.id,),
        )
        claim.invalidate_recordset()
        if claim.state in ("replaced", "closed") and claim.replacement_pos_order_id == self:
            return claim
        if claim.state != "approved":
            raise UserError(_("La reclamación debe estar aprobada antes de entregar el reemplazo."))
        if claim.resolution != "replacement":
            raise UserError(_("La reclamación no tiene resolución de reemplazo."))
        if not replacement_product.sale_ok:
            raise UserError(_("La pieza sustituta no está disponible para venta."))
        replacement_template = replacement_product.product_tmpl_id
        if (
            not replacement_template.warranty_enabled
            or replacement_template.warranty_duration_days <= 0
        ):
            raise UserError(
                _("La pieza sustituta debe tener una garantía configurada antes de entregarse.")
            )
        replacement_lines = self.lines.filtered(
            lambda line: line.product_id == replacement_product and line.qty > 0
        )
        if not replacement_lines:
            raise UserError(_("El ticket POS no contiene la pieza sustituta seleccionada."))
        if len(replacement_lines) != 1 or float_compare(
            sum(replacement_lines.mapped("qty")),
            claim.quantity,
            precision_rounding=replacement_product.uom_id.rounding,
        ) != 0:
            raise UserError(
                _(
                    "La cantidad de la pieza sustituta debe ser exactamente %s."
                ) % claim.quantity
            )
        claim.write({"replacement_product_id": replacement_product.id, "replacement_pos_order_id": self.id})
        claim.action_mark_replaced()
        return claim

    def _export_for_ui(self, order):
        original_reference = order.pos_reference or ""
        if re.search(r"([0-9-]){14,}", original_reference):
            result = super()._export_for_ui(order)
        else:
            result = super()._export_for_ui(_SafeOrderForUi(order))
            result["name"] = original_reference or order.name
        payload = self._loads_warranty_payload(order.pos_warranty_replacement_payload_json)
        if payload:
            result["pos_warranty_replacement_payload"] = payload
        return result

    @api.model
    def _process_order(self, order, draft, existing_order):
        ui_order = order.get("data", {})
        replacement_payload = self._loads_warranty_payload(
            ui_order.get("pos_warranty_replacement_payload")
        )
        if draft and replacement_payload:
            self._ensure_warranty_draft_available(
                self._warranty_claim_id(replacement_payload),
                existing_order,
            )
        pos_order_id = super()._process_order(order, draft, existing_order)
        if not draft:
            pos_order = self.browse(pos_order_id).exists()
            if pos_order:
                replacement_payload = replacement_payload or self._loads_warranty_payload(
                    pos_order.pos_warranty_replacement_payload_json
                )
                if replacement_payload:
                    replacement_claim = pos_order._apply_warranty_replacement_from_paid_order(
                        replacement_payload
                    )
                    # A replacement is a new sale event for warranty purposes:
                    # the delivered piece starts a fresh warranty period.
                    pos_order._create_warranties_from_order(replacement_claim)
                else:
                    pos_order._create_warranties_from_order()
        return pos_order_id
