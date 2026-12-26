# POS Refund Voucher

Issue and redeem secure bearer refund vouchers in Odoo 17 Point of Sale.

## Technical name

- Addon folder: `pos_vales_de_devolucion`
- Main model: `pos.refund.voucher`

The technical name is preserved to reuse existing voucher data when upgrading
from an earlier version of the addon.

## Installation

1. Copy `pos_vales_de_devolucion` to a custom addons path.
2. Update the Apps list.
3. Search for `POS Refund Voucher`.
4. Install or upgrade the addon.

## Configuration

- Set the default voucher validity period.
- Select a saleable technical discount product available in POS.
- Mark one POS payment method as the refund voucher method.
- Add that payment method to the required Point of Sale.

## Flow

- A cashier can generate a voucher while validating a POS order with a negative total and at least one negative line.
- A later sale validates the printed or scanned code before applying the discount.
- The voucher is marked as redeemed only when the final POS order is validated.
- Send/Later workflows preserve voucher data on draft orders.

## Voucher rules

- A unique code is printed as text and Code128.
- Partial redemptions keep the original voucher code.
- Each purchase can use up to its total. Any remaining balance stays on the same voucher.
- Vouchers cannot be exchanged for cash.
- Validation requires a connection to the Odoo server.

## Languages

- English: source language.
- Spanish: `es.po`.
- Latin American Spanish: `es_419.po`.

## License

Odoo Proprietary License v1.0 (OPL-1).

Copyright 2026 JDA SOLUTIONS.
