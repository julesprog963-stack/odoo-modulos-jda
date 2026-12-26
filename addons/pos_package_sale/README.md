# POS Package Sale

Odoo 17 Community module for selling products by package in the POS without
creating duplicate products or variants.

## What it does

- Adds a **Venta por paquete** section on products.
- Lets you enable package sale per product.
- Stores how many pieces are contained in one package.
- Optionally stores a fixed package price used only for package POS lines.
- Stores the package source as an internal stock location (`stock.location`).
- Keeps the real product (`product.product`) and real stock quantity in pieces.
- Adds a **Paquete** button on eligible POS order lines.
- Displays package lines in pieces in the POS and standard receipt: one package
  of 12 shows **12 piezas**, and two packages show **24 piezas**. The displayed
  unit price is the equivalent price per piece; the line total is preserved.
- Creates package POS lines with package metadata:
  `is_package_line`, `package_qty`, `pieces_per_package`, `stock_qty` and
  `package_source_location_id`.
- Splits direct quantity captures such as 22 pieces into 1 package x20 pieces
  plus 2 pieces when configured to suggest or require conversion.
- Preserves Sale Order links when a quotation/order is transferred to POS and
  a sale order line is converted to package format.
- Uses the real piece quantity (`stock_qty`) for delivered and invoiced
  quantities on linked Sale Order lines, so 1 package x20 pieces counts as 20
  delivered pieces.
- Creates POS stock moves from the package internal location for package lines
  and from the normal POS source internal location for normal lines.
- Warns the cashier before payment when available stock is insufficient, while
  allowing the sale to continue after the warning is acknowledged.

Package POS lines use the package count as the sale quantity and keep the real
piece quantity in `stock_qty` for inventory. This internal package count remains
the quantity used when editing packages, including through **Editar paquete**
or the quantity keypad; only the displayed quantity and unit prices use pieces.
The **Mostrar paquete en ticket** option no longer changes this presentation.
Package fields preserve the
operational traceability for tickets, stock and refunds. When **Usar precio por
paquete** is enabled, package lines use the configured package price while
normal piece lines keep the regular POS/list price.

## Product configuration

On the product form, go to **Ventas** and configure:

- **Permitir venta por paquete**
- **Piezas por paquete**
- **Usar precio por paquete**
- **Precio fijo del paquete**
- **Ubicación interna de salida por paquete**
- **Modo de conversión POS**
- **Mostrar paquete en ticket**

If package sale is enabled, pieces per package must be greater than one and the
package source location is required. The source must be an internal location,
for example `Refaccionaria/Almacén`.

If **Usar precio por paquete** is enabled, **Precio fijo del paquete** must be
greater than zero. For example, a product with 20 pieces per package and package
price 100 will sell package lines at 100 per package while individual pieces
keep their normal price.
The fixed package price is treated as a final manual POS price, so pricelists
and discounts do not override it on package lines.

Configure the POS operation type so its default source location is the normal
counter location, for example `Refaccionaria/Mostrador`. Package lines will use
the product package location instead, while normal piece lines keep using the
standard POS source.

## POS usage

1. Add the product normally to the order.
2. Click **Paquete** on the order line.
3. Enter how many packages are needed.
4. Confirm.

A package line is created with the same product and stock quantity in pieces.
Direct quantity entry also prompts for conversion when the quantity reaches at
least one package, depending on the conversion mode.

## Sales order compatibility

Version `17.0.1.2.2` adds explicit compatibility with Odoo's `pos_sale`
quotation/order transfer flow.

When a Sale Order line is loaded into POS and then converted to package format,
the generated package line keeps:

- `sale_order_origin_id`
- `sale_order_line_id`
- the quotation unit price before discount
- the quotation discount

For linked Sale Order lines, package POS lines are counted using the real stock
quantity in pieces. For example, a line sold as `1` package with `stock_qty = 20`
updates the Sale Order as 20 delivered/invoiced pieces, not as 1 piece.

The POS conversion step is idempotent for linked Sale Order lines: if payment
validation or a reload sees the same source line again, it reuses the already
created package/remainder line instead of creating duplicates.

## Installation

Place the module in:

`addons/custom-addons/pos_package_sale`

In this project, Docker mounts it inside the container as:

`/mnt/extra-addons/custom-addons/pos_package_sale`

Then:

1. Update Apps List in Odoo.
2. Search **POS Package Sale**.
3. Install the module.

## Upgrade

This version adds Python fields and POS assets, so upgrade the module in staging:

```bash
docker compose exec odoo odoo --db_host=db --db_port=5432 --db_user=odoo --db_password=odoo -d odoo17_dev -u pos_package_sale --stop-after-init
docker compose up -d
```

Then clear browser/POS cache and reload the POS session.

## Staging checklist

- Product without package: normal sale is unchanged.
- Package product x20, sell 2 pieces: one normal line, stock from POS source.
- Button **Paquete**, sell 1 package: package line, stock_qty 20, stock from package internal location.
- Sale quotation x20, transfer to POS, apply mandatory package conversion:
  package line keeps the Sale Order link, preserves the quotation unit price and
  discount, and the Sale Order counts 20 pieces.
- Reload/transfer the same quotation after package conversion: no duplicate
  zero-quantity POS order lines are created.
- Package product x20 with package price 100: one package totals 100; one individual piece keeps normal price.
- Mixed sale: package line and piece line remain separate.
- Direct Qty 22: popup, conversion to 1 package plus 2 pieces.
- Direct Qty 40: conversion to 2 packages, no remainder line.
- Payment validation: unresolved package-sized normal lines prompt or block by mode.
- Insufficient stock: warning shows the location, available pieces and required
  pieces; closing it continues to the payment screen.
- Ticket: package lines show package x pieces.
- Refund: package lines keep package metadata and return to package source.
- Odoo logs: no JS or Python errors.

## ZIP packaging

The module is self-contained and can be zipped without temporary files such as:

- `__pycache__`
- `.pyc`
- `.git`
