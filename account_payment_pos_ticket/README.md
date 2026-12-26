# Recibo de pago tipo POS

Addon para Odoo 17 que imprime por el navegador un ticket de 80 mm al registrar un pago desde una factura, nota de crédito o recibo en Facturación.

## Comportamiento

- Al confirmar `Registrar pago`, prepara el ticket HTML y abre el diálogo de impresión del navegador, igual que el recibo del POS.
- Cuando termina la impresión, cierra el asistente de pago porque el pago ya quedó registrado.
- El ticket incluye empresa, cliente, folio, fecha, diario, método, referencia, importe y documentos aplicados.
- En el formulario de `account.payment` publicado queda disponible `Imprimir ticket` para reimpresión.
- Los pagos creados desde asientos contables que no son facturas conservan el comportamiento estándar.

La impresión usa `window.print()` sobre una vista HTML temporal, no descarga un PDF. Para una impresora térmica física se debe seleccionar/configurar el papel de 80 mm y el comportamiento de impresión del navegador.
