/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { onMounted, useRef, useState } from "@odoo/owl";

export class VoucherRedeemPopup extends AbstractAwaitablePopup {
    static template = "pos_vales_de_devolucion.VoucherRedeemPopup";
    static defaultProps = {
        title: _t("Redeem Voucher"),
        confirmText: _t("Apply"),
        cancelText: _t("Back"),
        placeholder: _t("Voucher code"),
        confirmKey: "Enter",
        cancelKey: "Escape",
    };

    setup() {
        super.setup();
        this.state = useState({
            inputValue: "",
            voucher: null,
            error: "",
            validating: false,
        });
        this.inputRef = useRef("voucher-input");
        onMounted(() => this.inputRef.el.focus());
    }

    get keypadButtons() {
        return ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "Backspace"];
    }

    onKeypad(value) {
        if (value === "Backspace") {
            this.state.inputValue = this.state.inputValue.slice(0, -1);
        } else {
            this.state.inputValue += value;
        }
        this.state.voucher = null;
        this.state.error = "";
        this.inputRef.el.focus();
    }

    onInput() {
        this.state.voucher = null;
        this.state.error = "";
    }

    async validateVoucher() {
        if (this.state.validating) {
            return;
        }
        const identifier = this.state.inputValue.trim().toUpperCase();
        if (!identifier) {
            this.state.error = _t("Enter the voucher code.");
            return;
        }
        this.state.inputValue = identifier;
        this.state.validating = true;
        this.state.error = "";
        this.state.voucher = null;
        try {
            const result = await this.props.validateVoucher(identifier);
            if (identifier !== this.state.inputValue.trim().toUpperCase()) {
                return;
            }
            if (result.valid) {
                this.state.voucher = result.voucher;
            } else {
                this.state.error = result.message || _t("Voucher unavailable");
            }
        } finally {
            this.state.validating = false;
        }
    }

    async confirm() {
        if (!this.state.voucher) {
            await this.validateVoucher();
        }
        if (this.state.voucher) {
            this.props.close({ confirmed: true, payload: this.state.voucher });
        }
    }

    getPayload() {
        return this.state.voucher;
    }
}
