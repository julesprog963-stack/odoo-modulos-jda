Purchase Supplier UoM
=====================

This module allows a vendor-specific purchase unit of measure on
``product.supplierinfo`` without modifying Odoo core.

What It Solves
--------------

- Different purchase UoM per vendor on the same product.
- Correct vendor price based on that vendor purchase UoM.
- Correct conversion back to the product base UoM on receipts.
- Traceability of how the product was purchased on:

  - purchase order lines,
  - stock moves created from the purchase order,
  - vendor bill lines created from the purchase order.

Traceability Data
-----------------

When a vendor-specific purchase UoM is configured, the module stores a snapshot
with:

- vendor used,
- vendor purchase UoM,
- pack quantity / equivalence,
- purchase quantity in vendor UoM,
- equivalent quantity in the base UoM,
- price per vendor UoM,
- equivalent unit cost in the base UoM,
- a readable trace label.

Example
-------

Base product:

- Product: ANILLOS STD EX200
- Base UoM: Unidad
- Purchase UoM: Unidad

Vendors:

- Refacom buys in Unidad
- Mazuda buys in Paquete x5

Example trace:

- 1 Paquete x5 = 5 Unidades
- $250.00 per package
- $50.00 per base unit

How To Verify
-------------

1. Configure a product with base UoM ``Unidad``.
2. Create a compatible UoM such as ``Paquete x5``.
3. Add vendor lines:

   - Refacom -> Unidad
   - Mazuda -> Paquete x5

4. Create purchase orders for each vendor.
5. Check:

   - the purchase line trace fields,
   - the stock move trace after confirming the PO,
   - the vendor bill trace after creating the bill from the PO.

Known Limitations
-----------------

- Traceability is stored only when a vendor-specific purchase UoM is explicitly
  configured on ``product.supplierinfo``.
- No extra log model is created in this phase; traceability lives directly on
  ``purchase.order.line``, ``stock.move`` and ``account.move.line``.
- Search filters and grouped analytics were intentionally left out in this
  phase to keep the implementation small and safe.

Strong Upgrade
--------------

::

   docker compose exec odoo odoo \
     --db_host=db --db_port=5432 --db_user=odoo --db_password=odoo \
     -d odoo17_dev -u purchase_supplier_uom --stop-after-init

   docker compose up -d

ZIP
---

::

   zip -r purchase_supplier_uom.zip purchase_supplier_uom
