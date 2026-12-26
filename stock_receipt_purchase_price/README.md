# Precio al público en recepciones — Odoo 17

Muestra «Precio al público» en las líneas de recepción, como dato de solo lectura
para usuarios de Inventario y administradores.

Toma el precio de venta del producto (`lst_price`), incluidos extras de variante,
en la moneda del producto. Convierte la unidad del producto a la del movimiento
cuando corresponde. Funciona también en recepciones sin orden de compra.

No aplica listas de precios de clientes/PdV, descuentos ni ajustes de impuestos:
muestra el precio configurado en la ficha del producto. No modifica precios,
cantidades, valoración ni órdenes de compra. Solo aparece en recepciones.

## Instalación o actualización

Mantener el nombre técnico `stock_receipt_purchase_price` para actualizar la
versión anterior. Reemplazar la carpeta completa, reiniciar Odoo y actualizar
«Precio al público en recepciones» desde Aplicaciones. Versión 17.0.1.0.1.
La columna de precio de compra anterior se sustituye por precio al público.
