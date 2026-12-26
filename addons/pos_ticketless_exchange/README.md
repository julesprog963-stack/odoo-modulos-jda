# Intercambios sin ticket POS

Registra intercambios sin ticket en Punto de Venta sin buscar una venta original.

## Flujo operativo

1. En POS, presionar `Intercambio`.
2. Capturar un motivo si aplica; se puede dejar vacío.
3. En `La tienda recibe`, buscar y agregar el producto que entrega el cliente.
4. En `El cliente se lleva`, buscar y agregar el producto que entrega la tienda.
5. Revisar cantidades y diferencia, y presionar `Listo, continuar al cobro`.
6. Cobrar o validar la orden.

La ventana permite agregar varios productos por lado, ajustar cantidades y quitar líneas sin usar botones separados de entrada y salida.

El inventario se mueve solo al validar/cobrar la orden POS. Si la orden se abandona antes de pagar, no se genera movimiento de stock.

## Trazabilidad

- La orden queda marcada como `Intercambio sin ticket`.
- Se conserva `origin_cashier_id` desde el módulo `pos_origin_cashier`.
- El motivo es opcional.
- Las líneas de entrada viajan con cantidad negativa y rol `Entrada`.
- Las líneas de salida viajan con cantidad positiva y rol `Salida`.
- Backend calcula importe de entrada, importe de salida y diferencia.

## Instalación local

```bash
docker exec <CONTENEDOR_ODOO> odoo -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_ticketless_exchange --stop-after-init --no-http
docker restart <CONTENEDOR_ODOO>
```
