/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { useRef, useState, onMounted } from "@odoo/owl";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";

export class CustomerSignaturePopup extends AbstractAwaitablePopup {
    static template = "pos_customer_signature.CustomerSignaturePopup";
    static defaultProps = {
        title: _t("Firma del cliente"),
        confirmText: _t("Insertar firma"),
        cancelText: _t("Cancelar"),
        signerName: "",
    };

    setup() {
        super.setup();
        this.canvas = useRef("canvas");
        this.state = useState({
            signerName: this.props.signerName || "",
            hasSignature: false,
        });
        this.isDrawing = false;
        this.lastPoint = null;

        onMounted(() => {
            this.resizeCanvas();
            this.clear();
        });
    }

    resizeCanvas() {
        const canvas = this.canvas.el;
        const rect = canvas.getBoundingClientRect();
        const ratio = window.devicePixelRatio || 1;
        canvas.width = Math.max(1, Math.floor(rect.width * ratio));
        canvas.height = Math.max(1, Math.floor(rect.height * ratio));
        const context = canvas.getContext("2d");
        context.scale(ratio, ratio);
        context.lineWidth = 3;
        context.lineCap = "round";
        context.lineJoin = "round";
        context.strokeStyle = "#111827";
    }

    clear() {
        const canvas = this.canvas.el;
        const context = canvas.getContext("2d");
        context.save();
        context.setTransform(1, 0, 0, 1, 0, 0);
        context.clearRect(0, 0, canvas.width, canvas.height);
        context.restore();
        this.state.hasSignature = false;
    }

    getPoint(event) {
        const canvas = this.canvas.el;
        const rect = canvas.getBoundingClientRect();
        const source = event.touches ? event.touches[0] : event;
        return {
            x: source.clientX - rect.left,
            y: source.clientY - rect.top,
        };
    }

    startDrawing(event) {
        event.preventDefault();
        this.isDrawing = true;
        this.lastPoint = this.getPoint(event);
    }

    draw(event) {
        if (!this.isDrawing || !this.lastPoint) {
            return;
        }
        event.preventDefault();
        const point = this.getPoint(event);
        const context = this.canvas.el.getContext("2d");
        context.beginPath();
        context.moveTo(this.lastPoint.x, this.lastPoint.y);
        context.lineTo(point.x, point.y);
        context.stroke();
        this.lastPoint = point;
        this.state.hasSignature = true;
    }

    stopDrawing(event) {
        if (event) {
            event.preventDefault();
        }
        this.isDrawing = false;
        this.lastPoint = null;
    }

    getPayload() {
        if (!this.state.hasSignature) {
            return false;
        }
        return {
            signature: this.canvas.el.toDataURL("image/png").split(",")[1],
            signerName: this.state.signerName.trim(),
        };
    }

    confirm() {
        if (!this.state.hasSignature) {
            return;
        }
        super.confirm();
    }
}
