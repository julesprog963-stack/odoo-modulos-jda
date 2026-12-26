# POS Apartados

Modulo Odoo para manejar apartados como documento propio, sin convertirlos en
ordenes POS parcialmente pagadas y sin crear contactos temporales.

## Flujo cubierto

- El cajero arma el carrito y crea un `pos.apartado`.
- El cliente se captura con nombre y telefono libres.
- El anticipo se registra como `pos.apartado.payment`.
- El POS puede cobrar el anticipo usando el producto tecnico
  `Anticipo de apartado`.
- El apartado mantiene total, abonado, saldo y estado propio.
- Puede reservar stock moviendo productos almacenables a la ubicacion interna
  `Apartados`.

## Pendiente de ajustar por version

El backend esta separado de la version del POS. La extension OWL incluida esta
pensada como base para Odoo 17; antes de llevarlo a produccion conviene probarla
en la instancia destino y ajustar los imports/metodos de POS si la version es
16, 18 o una rama Enterprise personalizada.
