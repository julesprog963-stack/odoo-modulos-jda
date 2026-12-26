# POS Encargos (`17.0.9.0.0`)

Gestiona en Odoo 17 encargos de piezas no catalogadas sin crear productos ni movimientos de inventario, bajo el flujo **Vendedor → Enviar → Cajero en Caja Central**. Un folio (`pos.encargo`) puede incluir varias piezas (`pos.encargo.line`), proveedores, ubicaciones y fechas esperadas.

## Flujo resumido

1. **Mostrador POS, Edición y Ticket Code128:** captura el encargo multi-línea (heredando Proveedor, Ubicación de proveedor obligatoria si aplica, Fecha, Modelo y Año), permite anexar piezas a folios abiertos (`+ Agregar pieza`), editar teléfono (`Tel.`), editar pedidos sin compra / `No llegó` o únicamente el faltante de parciales (`Editar pedido` / `Editar faltante`), e imprime en el ticket el **código de barras Code128** del folio para escaneo directo en **Buscar encargo**.
2. **Tablero Informativo vs. Operativo:** **Punto de Venta → Encargos** es **solo informativo**; la operación diaria de compras y recepción se concentra en **Compras → Órdenes → Encargos / Encargos por reencargar** e **Inventario → Operaciones → Encargos**, con alertas de **Retiro vencido** (90 días por defecto) y **Dev. proveedor**.
3. **Almacén guiado y Captura por pieza:** **Registrar llegada de encargos** abre el **Kanban de recepción** con captura individual por pieza (**Llegaron**, **Precio c/u**, **Ubicación física opcional**, **Observación opcional** y **Equiv./Dañada**).
4. **Seguimiento obligatorio en 2 pasos y Meta WhatsApp Cloud API:** al validar una llegada se abre el pop-up obligatorio **Seguimiento con el cliente** (**Contestó** / **No contestó**, sin *Más tarde*), pop-up de decisión (**Parcial - Reencargo**, **No llegó - Reencargo**, **Recibido - Enterado** o **Devolución**) y envío por **`wa.me`**, **Webhook externo** o **Meta WhatsApp Cloud API** oficial con botones interactivos, webhook bidireccional (`/pos_encargos/whatsapp/webhook`), botón de prueba en Ajustes y bitácora completa de mensajes salientes/entrantes.
5. **ZPL, Entregas a terceros y Devoluciones:** descarga de etiquetas térmicas ZPL (51×25 mm) por pares, liberación de encargos vencidos a inventario de tienda, registro de **Recogido por** + **Nota de entrega**, flujo **Ya no la quiere**, cobro de saldos y devoluciones en **Efectivo** o mediante **Vale de devolución** (`pos_vales_de_devolucion`).

Consulta el manual ilustrado completo en [`docs/Manual_Uso_POS_Encargos.md`](docs/Manual_Uso_POS_Encargos.md) o su versión PDF en [`docs/Manual_Uso_POS_Encargos.pdf`](docs/Manual_Uso_POS_Encargos.pdf).
