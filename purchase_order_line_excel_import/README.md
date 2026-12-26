# Purchase Order Line Excel Import

Módulo para Odoo 17 que permite importar líneas de productos a un Pedido de Compra desde un archivo Excel usando el código de barras del producto.

## Objetivo

Agregar al formulario de Pedido de Compra el botón **Importar líneas desde Excel**. El asistente permite cargar un archivo `.xlsx`, busca productos por `barcode` y agrega o actualiza las líneas del pedido activo.

El módulo no modifica el core de Odoo y no crea productos automáticamente.

## Formato del Excel

El archivo debe ser `.xlsx` y debe contener estas columnas en la primera fila:

| barcode | quantity |
| --- | --- |
| 7501234567890 | 5 |
| 7509876543210 | 12 |

Reglas:

- `barcode` debe existir en `product.product` y debe venir como texto para conservar ceros iniciales.
- Si el módulo `product_multiple_barcodes` está instalado, `barcode` también puede ser un código alterno de `product.barcode.multi`.
- `quantity` debe ser numérica y mayor que cero.
- `quantity` se interpreta en la UdM de compra aplicable para el proveedor/producto.
- Si el mismo producto aparece varias veces, se consolidan las cantidades.
- Si el producto ya existe en el pedido, se suma la cantidad importada a la línea existente.
- Si un código de barras no existe, no se crea el producto y no se importa ninguna línea del archivo. Esto evita duplicar cantidades cuando se vuelva a importar después de dar de alta los productos faltantes.
- Si la línea existente usa una UdM distinta, la cantidad importada se convierte a la UdM actual de la línea antes de sumarse.

## Dependencia Python

Para leer archivos `.xlsx` se usa `openpyxl`.

En el contenedor validado, `openpyxl` no estaba instalado. Si falta, el asistente mostrará un mensaje claro. Instala la librería en el entorno Python de Odoo antes de usar la importación.

Ejemplo para una imagen personalizada:

```dockerfile
FROM odoo:17.0
USER root
RUN pip3 install openpyxl
USER odoo
```

Después reconstruye la imagen y reinicia el contenedor.

## Instalación

1. Copiar el módulo en `custom_addons` o en la carpeta montada como `/mnt/extra-addons/custom-addons`.
2. Actualizar la lista de aplicaciones.
3. Instalar `purchase_order_line_excel_import`.

## Uso

1. Abrir un Pedido de Compra existente.
2. Presionar **Importar líneas desde Excel**.
3. Cargar el archivo `.xlsx`.
4. Presionar **Importar**.
5. Revisar el resumen de importación.

## Upgrade si se modifican Python, modelos o wizards

```bash
docker compose exec odoo odoo \
--db_host=db --db_port=5432 --db_user=odoo --db_password=odoo \
-d odoo17_dev -u purchase_order_line_excel_import --stop-after-init

docker compose up -d
```

En este proyecto, la base configurada parece ser `<BASE_DATOS>`; ajusta `-d` al nombre real de la base si aplica.

## Upgrade si solo se modifican XML o vistas

1. Entrar a Odoo.
2. Ir a Apps.
3. Ejecutar **Update Apps List**.
4. Buscar `purchase_order_line_excel_import`.
5. Ejecutar **Upgrade**.

## Empaquetar ZIP

Desde la carpeta que contiene el módulo:

```bash
zip -r purchase_order_line_excel_import.zip purchase_order_line_excel_import \
  -x "*/__pycache__/*" "*.pyc"
```

## Validación esperada

- El módulo aparece en Apps.
- El módulo se instala sin errores.
- El botón aparece en el formulario de Pedido de Compra.
- El wizard permite subir un archivo Excel.
- Las columnas `barcode` y `quantity` se leen correctamente.
- Los productos encontrados se agregan o actualizan en el pedido.
- Los productos no encontrados se muestran en un resumen claro.
- Cantidades vacías, cero o texto inválido muestran un error amigable.
