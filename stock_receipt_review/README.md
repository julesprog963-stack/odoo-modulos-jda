# Revisión visual de recepciones

Agrega dos columnas a la tabla **Operaciones** de las recepciones entrantes:

- **Revisado**: casilla visual persistente por producto.
- **Código de barras**: código de barras principal del producto.
- **Buscar código de barras**: filtro temporal para localizar líneas por una
  coincidencia parcial del código principal; también acepta la entrada de un
  lector que escriba como teclado.

La casilla no modifica cantidades, reservas, movimientos de inventario ni la
validación de la recepción. El módulo sólo extiende `stock.move` y la vista
`stock.view_picking_form`; no agrega menús, permisos ni procesos automáticos.

La columna se muestra únicamente cuando la recepción es de tipo entrante. El
buscador incluye los códigos adicionales de `product_multiple_barcodes` cuando
ese módulo está instalado; no es una dependencia obligatoria. La columna
«Código de barras» sigue mostrando únicamente el código principal. El texto de
búsqueda no se guarda en la recepción. El filtro recorre las páginas de líneas
y no modifica ni valida movimientos de inventario.


## Búsqueda en órdenes de compra (17.0.1.3.0)

En la pestaña Productos de las solicitudes de cotización y órdenes de compra se
incluye «Buscar producto en esta orden». Permite escribir o escanear un nombre,
descripción, referencia interna, referencia del proveedor de la orden o código de barras; también incluye los códigos
adicionales si está instalado `product_multiple_barcodes`. Acepta búsquedas por
varias palabras y sin distinguir mayúsculas ni acentos.

La búsqueda revisa las páginas de líneas y sitúa la lista en la primera página
con coincidencias. El filtro se mantiene al cambiar de página. Al vaciarlo se
restaura la página original. Es temporal: no cambia productos, cantidades,
precios ni el estado de la orden. En borradores, termina primero la edición de
la línea antes de buscar entre páginas.

Actualización: reemplazar la carpeta completa, reiniciar Odoo y actualizar
`stock_receipt_review` desde Aplicaciones. La dependencia `purchase` debe estar
instalada. Recargar el navegador con Ctrl + Shift + R después de actualizar.
