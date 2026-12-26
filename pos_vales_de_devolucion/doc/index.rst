POS Refund Voucher
==================

POS Refund Voucher lets a cashier issue a secure, printable voucher from a
validated Odoo Point of Sale return and redeem it in a later sale.

Configuration
-------------

#. Install the module.
#. Open Point of Sale settings.
#. Select the voucher validity period.
#. Select a saleable product available in POS as the technical discount product.
#. Mark one POS payment method as the refund voucher method.
#. Add that payment method to the required POS configuration.

Issuing a voucher
-----------------

#. Start a normal refund from a paid POS order.
#. Open the payment screen.
#. Select **Generate Voucher**.
#. Validate the refund.

The receipt prints the folio, secure code, amount, issue date, expiry date and
a Code128 barcode.

Redeeming a voucher
-------------------

#. Add products to a new order.
#. Select **Redeem Voucher**.
#. Scan or type the printed code.
#. Validate and apply the voucher.
#. Complete the remaining payment, if any.

Rules
-----

* One voucher can be issued per refund order.
* Partial redemptions keep the original voucher code.
* Each purchase can use up to its total. Any remaining balance stays on the same voucher.
* Vouchers cannot be exchanged for cash.
* Validation requires a connection to the Odoo server.
* Voucher access and redemption are restricted by company and POS permissions.

Compatibility
-------------

* Odoo 17.0 Community and Enterprise
* Odoo.sh and on-premise installations
* Dependency: ``point_of_sale``
* No external API

License
-------

Odoo Proprietary License v1.0 (OPL-1).

Copyright 2026 JDA SOLUTIONS.
