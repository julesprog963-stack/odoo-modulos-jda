# pos_origin_cashier

El vendedor de origen es el último cajero activo que pulsa **Enviar** antes
del cobro. Agregar productos, guardar localmente, recuperar o cobrar una orden
no cambian ese vendedor. Si otro cajero recupera un borrador y vuelve a pulsar
**Enviar**, pasa a ser el vendedor de origen. Una vez pagada o cerrada la orden,
el origen queda fijo.

Persistencia del cajero/empleado que envió por última vez una orden de POS a caja central.

## Instalacion
- Copiar el modulo en `custom_addons` (montado en `/mnt/extra-addons`).
- Actualizar la lista de aplicaciones y buscar **POS Origin Cashier**.
- Instalar; depende de `point_of_sale`, `pos_hr` y `pos_send_confirm_receipt`.

## Upgrade
- Via Apps: **Actualizar** el modulo.
- Via CLI dentro del contenedor Odoo: `./odoo-bin -c /etc/odoo/odoo.conf -d <db> -u pos_origin_cashier`

## Uso y validacion rapida
1. Abrir el POS con `pos_hr` activo (log in por PIN).
2. Crear una orden, pulsa **Enviar** (usa el boton existente). La orden queda en borrador en el backend.
3. En backend (`POS > Ordenes`) verificar que `Origen Cashier` muestra el empleado activo al momento de enviar.
4. Recuperar el borrador con otro cajero, añadir productos y volver a pulsar **Enviar**. Verificar que el origen cambia al segundo cajero.
5. Cobrar la orden en caja central y validar que el campo no cambia durante el cobro.
6. En `POS > Reportes > Analisis de ordenes`, usar el Group By **Cashier origen** para metricas.

## Corrección 17.0.1.0.7
- Solo **Enviar** asigna o reemplaza el vendedor de un borrador.
- La recuperación y la sincronización del cobro preservan el último vendedor que envió.
- Las ventas pagadas, finalizadas, facturadas o canceladas conservan el vendedor de origen.
- El nombre del vendedor se resuelve antes de mostrarlo en el recibo; un ID numérico no se imprime como nombre.

## Alcance
- Sin pantallas ni botones nuevos: reutiliza el flujo nativo de Enviar/Guardar.
- No modifica la logica de devoluciones; el origen se fija al momento de enviar la venta.
