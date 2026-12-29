const bridgeGuides = {
  pos_community_iot: {
    scope: "Configura tickets, folios y comandas para un punto de venta y comprueba qué recibe la cola de impresión.",
    lab: "Usamos el servidor del POS con datos de ejemplo, sin cobrar una venta. Las acciones de recibo, folio y preparación crearon cuatro trabajos. La página de prueba se envió desde el formulario.",
    steps: [
      ["Dispositivo","thermal","Localiza la impresora del mostrador",
       "Abre IoT → IoT Devices. Selecciona una impresora activa de la caja que vas a usar. En este ejemplo, Tickets Centro pertenece a Mostrador Centro y usa ESC/POS por red.",
       "Verifica el tipo, la interfaz y la dirección de tu propio dispositivo. La IP de la captura es ficticia."],
      ["Tickets y folios","point_of_sale-settings","Asigna los destinos del punto de venta",
       "En Punto de Venta → Configuración → Ajustes, elige el punto de venta. Activa Community IoT Printing, selecciona la caja y configura Receipt Printer y Folio Printer. Marca Auto print ticket para que el servicio de recibos use el puente. Guarda y recarga el POS.",
       "En el ejemplo pedimos dos copias del ticket y una del folio. Cada contador debe ser de al menos uno. Al cambiar de caja revisa ambos destinos."],
      ["Comandas","printer","Configura la impresora de preparación",
       "En los ajustes activa Preparation Printers, abre Printers y elige la impresora de preparación. Activa Use Community IoT. Selecciona la caja y el dispositivo, indica las copias y guarda. Asocia la impresora al punto de venta y revisa las categorías que debe atender.",
       "Las comandas tienen su propia configuración. Si solo necesitas recibos, puedes saltarte esta prueba y pasar a la cola."],
      ["Prueba","test","Envía una sola página de prueba",
       "Con la estación en línea, pulsa Imprimir pagina de prueba en el formulario de la impresora de preparación. Espera el aviso antes de volver a pulsar.",
       "El aviso indica que se creó el trabajo. Si falta el botón, revisa Use Community IoT y el dispositivo seleccionado."],
      ["Cola","pos-queue","Distingue las copias de un envío repetido",
       "Abre IoT → IoT Jobs. Busca DEMO-001 en la captura. POS Receipt identifica los dos tickets, POS Folio el folio y POS Preparation la comanda. Test Ticket corresponde al botón de prueba.",
       "Las marcas 1/2 y 2/2 corresponden a las dos copias solicitadas. Pending significa que falta el procesamiento del agente."]
    ],
    help: [
      ["No aparece la impresora", "El selector requiere un dispositivo activo de tipo Ticket Printer o Standard Printer en la caja elegida. Si cambias de caja, vuelve a seleccionar el destino."],
      ["No permite guardar las copias", "En la prueba, Odoo rechazó cero copias del ticket. Indica al menos una copia tanto para el ticket como para el folio."],
      ["El navegador abre la impresión habitual", "Comprueba que Community IoT Printing y Auto print ticket estén activos y que exista una impresora de recibos. Si el envío falla, el POS puede volver a su servicio habitual."]
    ]
  },
  sale_community_iot_bridge: {
    scope: "Prepara una impresora estándar y envía una cotización desde Ventas. El botón de impresión sustituye al de descarga directa.",
    lab: "Usamos una cotización ficticia con tres cuadernos. El servidor generó el reporte, convirtió la página en imagen y creó el trabajo desde el botón de Ventas.",
    steps: [
      ["Impresora","office","Comprueba la cola CUPS",
       "En IoT → IoT Devices abre la impresora de la oficina. Selecciona Standard Printer y escribe en CUPS Printer Name el nombre exacto de la cola instalada en el equipo del agente.",
       "Oficina A4 es el nombre visible en Odoo. Oficina_A4 es el nombre de la cola del ejemplo. La impresora y su caja deben estar activas."],
      ["Ajustes","sale-settings","Elige la impresora de la compañía",
       "En la compañía que emitirá la cotización abre Ventas → Configuración → Ajustes. Activa Community IoT Direct Print, selecciona la caja y la impresora de cotizaciones, define las copias y guarda.",
       "Si seleccionas otra caja, confirma de nuevo la impresora. El dispositivo debe pertenecer a esa caja y el número de copias debe ser positivo."],
      ["Cotización","quote","Revisa la cotización antes de imprimir",
       "En Ventas → Cotizaciones abre un documento guardado. Revisa el cliente, las cantidades y el total. Localiza Imprimir cotización PDF en la parte superior del formulario.",
       "El botón se oculta si el documento aún no se ha guardado o está cancelado. No hace falta confirmar la venta para imprimir la cotización."],
      ["Envío","sent","Envía una copia a la oficina",
       "Pulsa Imprimir cotización PDF una sola vez. Odoo genera el reporte y prepara cada página como imagen. Lee el mensaje antes de repetir el envío.",
       "Comprueba el nombre de la impresora y las copias en el aviso. En el ejemplo el destino es Oficina A4."],
      ["Cola","sale-queue","Verifica el trabajo de Ventas",
       "Abre IoT → IoT Jobs y localiza la fila de Oficina A4. Cada combinación de página y copia crea un trabajo. Por ejemplo, un documento de dos páginas con dos copias genera cuatro.",
       "El tipo Ticket Print también se usa para imágenes de cotización. Identifica el envío por su nombre y su dispositivo. Pending indica que el agente aún debe procesarlo."]
    ],
    help: [
      ["No veo los ajustes de Ventas", "En el laboratorio, con sale solo, el área de ajustes aparecía vacía. Tras instalar la aplicación Ventas (sale_management) pudimos abrir Configuración → Ajustes y elegir la impresora."],
      ["La impresora térmica no aparece", "En la prueba, Ventas rechazó una Ticket Printer. Selecciona una Standard Printer activa de la misma caja con una cola CUPS configurada."],
      ["El botón de descarga cambió", "El puente reutiliza el botón de sale_quotation_direct_pdf y cambia su acción. Si desactivas la impresión en Ajustes, la acción muestra un aviso."],
      ["El reporte no llega a la cola", "Revisa la conexión del agente y el nombre CUPS. Si falla la conversión, comprueba que pypdfium2 y Pillow estén disponibles en el entorno Python de Odoo."]
    ]
  },
  sale_report_compact: {
    scope: "Comparativa real antes y después sobre la misma cotización S00001 en Odoo 17 Community (A4, 90 DPI, wkhtmltopdf con estilos completos).",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con sale_management en es_MX y una cotización ficticia de 12 partidas, 2 secciones, 1 nota intermedia y nota final. Se generó el PDF real antes de instalar el módulo y después de activar sale_report_compact 17.0.1.0.1.",
    labExtra: "Con la corrección de v17.0.1.0.1 (sin font-size: 18px, padding 3 px/4 px y line-height 1.15), la cotización baja de 2 páginas A4 a 1 sola página.",
    relatedTitle: "Otros módulos de Ventas",
    related: [
      ["sale_quotation_direct_pdf", "Descarga directa PDF"],
      ["sale_community_iot_bridge", "Impresión IoT Ventas"]
    ],
    steps: [
      ["Antes", "sale_report_compact-antes", "Reporte estándar de Odoo 17 (2 páginas)",
       "Cotización S00001 generada únicamente con sale_management antes de instalar sale_report_compact. Las 12 partidas y el Total caben en la hoja 1, pero por el relleno estándar la nota final se desborda.",
       "Comprueba en el pie que marca Página: 1 / 2: una sola línea de nota queda aislada en la segunda página."],
      ["Después", "sale_report_compact-despues", "Con sale_report_compact v17.0.1.0.1 (1 página)",
       "Misma cotización S00001 tras activar el módulo corregido. Mantiene la tipografía nativa de Odoo 17, reduce el padding vertical a 3 px en filas (4 px en encabezado, secciones, notas y subtotales) y fija line-height: 1.15.",
       "Todas las columnas siguen en una sola línea, el bloque Total sube claramente y la nota final entra en la primera hoja (Página: 1 / 1)."],
      ["Comparativa", "sale_report_compact-comparativa", "Antes vs Después a la misma escala",
       "Recorte paralelo de la tabla .o_main_table y la zona inferior extraído de ambos PDFs reales generados por wkhtmltopdf.",
       "A igual escala se aprecia cómo cada fila ahorra altura vertical sin perder legibilidad, eliminando la segunda página casi vacía."]
    ],
    help: [
      ["Actualicé desde 17.0.1.0.0 y sigue grande", "La versión 17.0.1.0.0 incluía font-size: 18px en .o_main_table. Asegúrate de actualizar el módulo con -u sale_report_compact para aplicar la plantilla QWeb de 17.0.1.0.1."],
      ["No veo cambios al descargar el PDF", "Comprueba que sale_report_compact esté instalado y que el reporte use la plantilla estándar sale.report_saleorder_document. Otros módulos que reemplacen esa tabla o definan estilos inline más específicos pueden sobrescribir las reglas."],
      ["No encuentro vistas ni ajustes en el menú", "Es esperado: este módulo no crea modelos, menús, grupos, ACL ni configuraciones en el backend. Solo inyecta una etiqueta <style> mediante herencia QWeb."],
      ["¿Qué afecta además del PDF?", "Nada más. No modifica precios, impuestos, cantidades, pedidos de venta, inventario, facturación ni el flujo de trabajo de los usuarios."]
    ]
  },
  sale_quotation_direct_pdf: {
    scope: "Agrega un acceso directo en el formulario de cotizaciones para ejecutar el reporte PDF estándar de Odoo en un clic, sin cambiar datos ni permisos.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con sale_management en es_MX y cotización S00001 (3 partidas). Se capturó el formulario antes de instalar el módulo, después de instalar sale_quotation_direct_pdf 17.0.1.0.0, el PDF generado y el estado confirmado.",
    labExtra: "En una base nueva sin diseño de documento guardado, el primer clic abre el asistente estándar de Odoo Configura el diseño de tu documento.",
    relatedTitle: "Otros módulos de Ventas",
    related: [
      ["sale_report_compact", "Reporte de Ventas Compacto"],
      ["sale_community_iot_bridge", "Impresión IoT Ventas"]
    ],
    steps: [
      ["Antes", "sale_quotation_direct_pdf-antes", "Formulario estándar sin acceso directo",
       "Cotización S00001 en Odoo 17 antes de instalar el módulo. El encabezado muestra Enviar por correo electrónico, Confirmar, Vista previa y Cancelar.",
       "Para descargar el PDF normalmente hay que abrir el menú de acciones o impresión."],
      ["Botón PDF", "sale_quotation_direct_pdf-despues", "Botón Descargar cotización PDF visible",
       "Misma cotización S00001 tras instalar sale_quotation_direct_pdf. Aparece el botón secundario Descargar cotización PDF inmediatamente después de Vista previa.",
       "Solo se muestra en cotizaciones guardadas en estado Cotización (draft) o Cotización enviada (sent)."],
      ["PDF generado", "sale_quotation_direct_pdf-pdf", "Salida real de sale.action_report_saleorder",
       "El método action_download_quotation_pdf invoca la acción oficial de reporte de Ventas, respetando el formato de papel, diseño y plantillas heredadas (como sale_report_compact).",
       "Documento A4 de 1 página generado por wkhtmltopdf (28,411 bytes) con los datos ficticios de S00001."],
      ["Confirmado", "sale_quotation_direct_pdf-confirmado", "Se oculta al confirmar la orden",
       "Tras pulsar Confirmar, S00001 cambia a Orden de venta (state = sale). El botón Descargar cotización PDF desaparece automáticamente.",
       "Verifica la cabecera: solo quedan Crear factura, Enviar por correo electrónico, Vista previa y Cancelar."]
    ],
    help: [
      ["No aparece el botón Descargar cotización PDF", "Revisa que la cotización esté guardada (no nueva sin id) y en estado Cotización (draft) o Cotización enviada (sent). En órdenes confirmadas o canceladas el botón se oculta por diseño."],
      ["Al pulsar se abre un asistente de diseño", "Ocurre una sola vez en bases nuevas donde la compañía aún no ha guardado su diseño de documento (Configura el diseño de tu documento). Tras guardar el diseño, los siguientes clics descargan el PDF directamente."],
      ["El botón imprime en lugar de descargar", "Si tienes instalado sale_community_iot_bridge, ese puente reutiliza este mismo botón para enviar la cotización a una impresora estándar de Community IoT."],
      ["¿Agrega permisos o modelos nuevos?", "No. Solo hereda sale.order y sale.view_order_form, sin tablas nuevas ni registros ACL."]
    ]
  },
  product_pricelist_brand_rule: {
    scope: "Permite crear reglas de lista de precios con Aplicar en = Marca en Odoo 17 (Ventas y Punto de Venta), evitando mantener reglas individuales por SKU.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con sale_management, point_of_sale y product_brand_inventory en es_MX. Se crearon dos marcas (Acme Tools y Otra Marca), dos productos de $100.00 y la regla de 15% de descuento solo para Acme Tools.",
    labExtra: "La integración con POS expande la regla por plantilla de producto en pos.session y parcha PosStore/Product en JS; en este laboratorio se verificó visualmente el flujo de configuración y el cálculo en Ventas.",
    relatedTitle: "Otros módulos de Ventas",
    related: [
      ["minimum_pricelist_rule", "Monto mínimo en POS"],
      ["sale_quotation_direct_pdf", "Descarga directa PDF"]
    ],
    steps: [
      ["Antes", "product_pricelist_brand_rule-antes", "Regla estándar sin opción Marca",
       "Al crear una regla de lista de precios antes de instalar el módulo, el selector Aplicar en ofrece únicamente Todos los productos, Categoría del producto, Producto y Variante del producto.",
       "Todavía no existe la opción Marca ni el campo para elegir el fabricante."],
      ["Regla por marca", "product_pricelist_brand_rule-regla", "Opción Aplicar en = Marca y campo obligatorio",
       "Con el módulo instalado aparece Marca (1_z_brand) en Aplicar en y se muestra el campo Marca (brand_id, obligatorio y con no_create).",
       "Aquí se configuró 15.00 % de descuento exclusivamente para Acme Tools."],
      ["Lista de precios", "product_pricelist_brand_rule-lista", "Regla nombrada automáticamente en la tarifa",
       "Al guardar, _compute_name_and_price nombra la línea como Brand: Acme Tools dentro de la pestaña Reglas de precio.",
       "Comprueba la columna Aplicable en (Brand: Acme Tools) y el cálculo (15.0 % de descuento)."],
      ["Cotización real", "product_pricelist_brand_rule-venta", "Descuento aplicado solo a la marca elegida",
       "En la cotización con Tarifa Descuento Marca se agregaron dos productos con precio base de $100.00: uno de Acme Tools y otro de Otra Marca.",
       "[ACM-01] Taladro compacto 12V bajó a $85.00 (−15 %) mientras [OTR-01] Llave ajustable 10 in permaneció en $100.00."]
    ],
    help: [
      ["No aparece la opción Marca en Aplicar en", "Comprueba que product_pricelist_brand_rule esté instalado y que las listas de precios avanzadas estén activadas en Configuración para ver el selector completo de reglas."],
      ["Error al guardar: falta la marca", "El constraint _check_product_consistency exige elegir un valor en brand_id siempre que Aplicar en sea Marca (1_z_brand)."],
      ["La marca que busco no se puede crear desde la regla", "Es intencional: la vista declara options=\"{'no_create': 1}\" en brand_id. Da de alta la marca primero en el catálogo de marcas (product_brand_inventory)."],
      ["¿Cómo evita afectar todos los productos en POS?", "Tanto pos.session como product_pricelist_brand_rule.js expanden cada regla de marca en reglas virtuales por plantilla de producto (brand-rule-<id>-tmpl-<tmpl_id>), evitando que el POS la trate como regla global."]
    ]
  },
  minimum_pricelist_rule: {
    scope: "Controla en tiempo real y en servidor que una tarifa especial en Punto de Venta solo se aplique cuando el subtotal base alcanza el mínimo configurado.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con point_of_sale en es_MX. Tarifa Pública ($100.00) y Mayoreo (-20%, compra mínima $500.00) asignada a Cliente Mayoreo S.A. Además pasaron las 3 pruebas automatizadas del módulo (0 failed, 0 errors).",
    labExtra: "La comparación se calcula sobre el subtotal en tarifa pública base antes de aplicar el descuento, excluyendo devoluciones y vales.",
    relatedTitle: "Otros módulos de Ventas",
    related: [
      ["product_pricelist_brand_rule", "Regla de precios por marca"],
      ["sale_quotation_direct_pdf", "Descarga directa PDF"]
    ],
    steps: [
      ["Configuración", "minimum_pricelist_rule-config", "Sección Compra minima POS en la lista de precios",
       "En la tarifa Mayoreo (-20%) se activa Activar compra minima, se define Compra minima requerida = 500.00 y se personaliza Mensaje informativo usando el marcador %(amount)s.",
       "El sistema impide guardar montos negativos o dejar 0.00 si la regla está activa."],
      ["Bajo el mínimo", "minimum_pricelist_rule-bloqueado", "Mantiene tarifa pública y avisa cuánto falta",
       "Con Cliente Mayoreo S.A. y 3 unidades × $100.00 ($300.00 < $500.00), el POS mantiene Tarifa Pública (USD) y muestra el aviso bajo el total.",
       "El mensaje indica exactamente: Esta lista requiere una compra minima de $ 500.00 · Faltan $ 200.00 para aplicar la lista especial."],
      ["Mínimo alcanzado", "minimum_pricelist_rule-aplicado", "Aplica Mayoreo (-20%) automáticamente",
       "Al subir a 5 unidades ($500.00 base ≥ $500.00), el aviso desaparece, la tarifa activa cambia a Mayoreo (-20%) (USD) y cada unidad baja a $80.00.",
       "Comprueba el total actualizado ($400.00) y el precio en la tarjeta del producto ($80.00)."]
    ],
    help: [
      ["No se activa el aviso ni el cambio de tarifa en POS", "Verifica que la tarifa pública y la tarifa especial estén en las listas disponibles del Punto de Venta y que use_pricelist esté activo en la configuración de la caja."],
      ["Al cobrar muestra error de tarifa", "check_pos_minimum_prices valida en servidor el mismo carrito antes de guardar o pagar. Si el pedido cambió de total o trae precios desactualizados, actualiza la tarifa antes de continuar."],
      ["¿Las devoluciones o vales restan para el mínimo?", "No. El cálculo ignora líneas con cantidad <= 0, refunded_orderline_id y descuentos de vales de reembolso (pos_refund_voucher_discount)."],
      ["¿Aplica también a Ventas (sale.order) o solo POS?", "Solo a Punto de Venta (POS). En backend de Ventas las listas se comportan de forma estándar."]
    ]
  },
  account_payment_pos_ticket: {
    scope: "Genera e imprime un ticket térmico de 80 mm al registrar pagos desde facturas en Facturación y habilita reimpresión con Imprimir ticket (Shift+P).",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con account en es_MX, factura de cliente INV/2026/00001 ($ 1,250.00) pagada en Efectivo y segunda factura INV/2026/00002 ($ 850.00) para capturar el asistente. Además pasaron las 2 pruebas automatizadas del módulo (0 failed, 0 errors).",
    labExtra: "La impresión automática abre HTML mediante window.print(); la captura del ticket muestra el PDF real de 80 × 150 mm generado por wkhtmltopdf (2 páginas por el alto fijo del formato PDF).",
    relatedTitle: "Otros módulos de Ventas y Facturación",
    related: [
      ["sale_quotation_direct_pdf", "Descarga directa PDF"],
      ["sale_report_compact", "Reporte de Ventas Compacto"]
    ],
    steps: [
      ["Registrar pago", "account_payment_pos_ticket-asistente", "Asistente Registrar pago desde una factura",
       "Al abrir una factura publicada y pulsar Registrar pago, se muestran diario, método de pago, importe, fecha y memo. Al confirmar Crear pago, se dispara la acción account_payment_pos_ticket.print.",
       "Solo se activa en facturas, notas de crédito o recibos; los asientos contables normales conservan el comportamiento estándar."],
      ["Reimpresión", "account_payment_pos_ticket-pago", "Botón Imprimir ticket en el pago publicado",
       "En el formulario del pago PCSH1/2026/00001 ($ 1,250.00, estado Registrado), aparece Imprimir ticket (atajo Shift+P) en la cabecera.",
       "El botón se oculta mientras el pago no esté publicado (state != 'posted')."],
      ["Ticket 80 mm", "account_payment_pos_ticket-ticket", "Comprobante real RECIBO DE PAGO (80 mm)",
       "Renderizado real de report_payment_ticket con datos fiscales de la empresa, folio, fecha, cliente, RFC, total, método, diario, referencia y documentos aplicados.",
       "En el reporte PDF de 80 × 150 mm el bloque final salta a la página 2 por alto fijo; en el navegador se imprime como ticket continuo vía window.print()."]
    ],
    help: [
      ["¿Por qué no descarga un PDF automáticamente?", "Por diseño la acción tras Crear pago e Imprimir ticket usa window.print() sobre HTML temporal en el navegador para imprimir más rápido en impresoras térmicas. Si deseas el PDF, usa el menú Imprimir → Ticket de pago."],
      ["El botón Imprimir ticket no aparece", "Comprueba que el pago esté publicado (Registrado). En estado Borrador el botón se mantiene oculto."],
      ["El ticket se corta o sale en dos hojas en PDF", "El formato de papel Recibo de pago 80 mm tiene page_height = 150 mm. Ajusta esa altura en Ajustes técnicos → Formatos de papel si tus recibos incluyen logotipo y varias facturas aplicadas."],
      ["¿Cambia pagos de pólizas o asientos manuales?", "No. El método action_create_payments comprueba move.is_invoice(include_receipts=True); cualquier otro asiento conserva la respuesta estándar de Odoo."]
    ]
  },
  stock_receipt_review: {
    scope: "Agrega búsqueda instantánea multipalabra en órdenes de compra y control visual de Revisado, código de barras y filtro por código en recepciones entrantes sin alterar stock ni validaciones.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con stock, purchase y stock_receipt_review en es_MX. Orden P00001 para Distribuidora Norte S.A. con 3 partidas ([FIL-001], [BUJ-002], [ACE-003]) y recepción entrante WH/IN/00001. Además pasaron las 6 pruebas automatizadas del módulo (0 failed, 0 errors).",
    labExtra: "Las búsquedas son transitorias (no se guardan en la base de datos) y la casilla Revisado es estrictamente visual. Si product_multiple_barcodes está instalado, los códigos adicionales (barcode_ids) se indexan automáticamente.",
    relatedTitle: "Otros módulos de Inventario y Compras",
    related: [
      ["stock_receipt_purchase_price", "Precio público en recepciones"],
      ["pos_inventario_inicial", "Inventario inicial ciego"]
    ],
    steps: [
      ["Orden de compra", "stock_receipt_review-compra", "Campo Buscar producto en esta orden",
       "Dentro de la pestaña Productos de la orden de compra P00001 aparece el campo transitorio Buscar producto en esta orden (widget OWL purchase_receipt_product_search), listo para filtrar partidas sin recargar la página.",
       "El texto de búsqueda no se persiste al guardar la orden ni afecta las líneas de compra."],
      ["Filtro compra", "stock_receipt_review-compra-filtro", "Búsqueda multipalabra sin acentos ni mayúsculas",
       "Al escribir \"bujia\" (sin tilde), el filtro aísla al instante la partida [BUJ-002] Bujía de encendido cobre. También busca en descripción, referencia interna, código de barras y claves o nombres del proveedor en seller_ids.",
       "Borra el texto o pulsa la × para volver a mostrar las 3 partidas; el subtotal y total de la orden permanecen intactos."],
      ["Recepción", "stock_receipt_review-recepcion", "Columnas Revisado y Código de barras en WH/IN/00001",
       "En la pestaña Operaciones de recepciones entrantes (picking_type_code = 'incoming') se añaden Buscar código de barras, la casilla persistente Revisado (copy=False) y la columna de solo lectura Código de barras.",
       "Marcar Revisado en [FIL-001] solo apoya la verificación visual; no cambia demanda, cantidad hecha, reservas ni validación."],
      ["Filtro código", "stock_receipt_review-recepcion-filtro", "Filtro instantáneo por código de barras parcial",
       "Al escanear o escribir \"7501002\" en Buscar código de barras, la tabla muestra únicamente la partida 7501002000022 ([BUJ-002]).",
       "Si tienes product_multiple_barcodes instalado, también localiza automáticamente los códigos adicionales en barcode_ids."]
    ],
    help: [
      ["No veo las columnas en una entrega o transferencia interna", "Es comportamiento esperado: la vista heredada solo muestra el filtro, Revisado y Código de barras cuando picking_type_code == 'incoming' (recepciones entrantes)."],
      ["El filtro no aparece tras instalar o actualizar", "Recarga el navegador con Ctrl+Shift+R (o limpia caché de assets) para cargar los 2 widgets OWL y sus plantillas XML."],
      ["¿Marcar Revisado bloquea validar la recepción?", "No. El campo reception_reviewed es estrictamente visual y persistente por movimiento (copy=False); no interfiere con cantidades, reservas ni el botón Validar."],
      ["¿Necesito instalar product_multiple_barcodes?", "No es obligatorio. El módulo solo depende de stock y purchase, y detecta automáticamente barcode_ids si product_multiple_barcodes está instalado."]
    ]
  },
  stock_receipt_purchase_price: {
    scope: "Agrega la columna informativa y de solo lectura Precio al público (lst_price con extras de variante y conversión de UdM) en recepciones entrantes, incluso sin orden de compra.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con purchase_stock y stock_receipt_purchase_price 17.0.1.0.1 en es_MX (grupo UdM activo). Productos: [FIL-001] (venta $ 145.00, costo $ 85.00), [BUJ-002] (venta $ 68.00/unidad, costo $ 42.00) y [ACE-003] (venta $ 245.00, costo $ 165.00).",
    labExtra: "Además se validó por ORM un extra de variante (+ $ 25.00 sobre $ 100.00 → $ 125.00) y que en salidas el indicador receipt_has_public_price es False. Este módulo no incluye suite de pruebas automatizadas.",
    relatedTitle: "Otros módulos de Inventario y Compras",
    related: [
      ["stock_receipt_review", "Revisión visual de recepciones"],
      ["label_mass_print", "Impresión masiva de etiquetas"]
    ],
    steps: [
      ["Recepción OC", "stock_receipt_purchase_price-recepcion", "Precio al público en recepción desde orden de compra",
       "En WH/IN/00003 (origen P00002) aparece la columna de solo lectura Precio al público junto a Producto con $ 145.00, $ 68.00 y $ 245.00: toma lst_price de la ficha del producto, no el costo de compra.",
       "La columna es opcional (visible por defecto) y solo accesible para usuarios de Inventario (stock.group_stock_user)."],
      ["Sin OC + UdM", "stock_receipt_purchase_price-manual", "Recepción manual sin orden de compra y conversión a Docenas",
       "En WH/IN/00004 (sin Documento origen) la columna sigue disponible. Al registrar [BUJ-002] en Docenas, _compute_price convierte automáticamente $ 68.00 × 12 = $ 816.00.",
       "No aplica listas de precios de cliente/POS, descuentos ni ajustes de impuestos; solo muestra el precio base más extras de variante."],
      ["Entrega oculta", "stock_receipt_purchase_price-entrega", "Columna oculta automáticamente en órdenes de entrega",
       "En WH/OUT/00002 (picking_type_code = 'outgoing'), la columna Precio al público no se muestra gracias a column_invisible=\"parent.picking_type_code != 'incoming'\".",
       "Tampoco aparece en transferencias internas ni modifica valoración, cantidades o documentos de venta/compra."]
    ],
    help: [
      ["¿Por qué el módulo se llama stock_receipt_purchase_price si muestra precio al público?", "Se mantuvo el nombre técnico original para permitir actualizar instalaciones existentes sin reinstalar. Desde la versión 17.0.1.0.1 sustituyó la columna de precio de compra por Precio al público."],
      ["No veo la columna en una recepción", "Verifica que sea una transferencia de tipo Recepción (picking_type_code = 'incoming'), que el usuario pertenezca al grupo stock.group_stock_user y que la columna no esté desmarcada en el selector de columnas opcionales."],
      ["Una línea aparece vacía o en blanco", "Ocurre cuando no hay producto seleccionado o cuando el producto pertenece a una compañía distinta a la del movimiento (product.company_id != move.company_id)."],
      ["¿Por qué no coincide con el precio en Punto de Venta?", "Por diseño muestra lst_price (más extras de variante) convertido a la UdM del movimiento, en la moneda del producto, sin aplicar listas de precios, descuentos ni impuestos."]
    ]
  },
  purchase_supplier_uom: {
    scope: "Configura una unidad de compra y múltiplos de empaque por proveedor en product.supplierinfo y conserva la trazabilidad completa en la orden de compra, recepción y factura de proveedor.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con purchase_stock y purchase_supplier_uom 17.0.1.1.0 en es_MX (grupo UdM activo). Producto [ANI-200] Juego de anillos STD (base: Unidades) con Distribuidora Norte S.A. (Unidades, $ 55.00) y Mayorista del Centro S.A. (Paquete x5, $ 250.00, Pack Only activo).",
    labExtra: "Validaciones comprobadas por ORM: rechazo de categoría UdM incompatible (kg), rechazo de 7 Unidades cuando Pack Only exige múltiplos de 5, sincronización automática de UdM/cantidad/precio al cambiar de proveedor en borrador y propagación exacta de Purchase Trace. Sin suite de pruebas automatizadas en el addon.",
    relatedTitle: "Otros módulos de Inventario y Compras",
    related: [
      ["stock_receipt_review", "Revisión visual de recepciones"],
      ["stock_receipt_purchase_price", "Precio público en recepciones"]
    ],
    steps: [
      ["Proveedores", "purchase_supplier_uom-producto", "Distinta UdM por proveedor en el mismo producto",
       "En la pestaña Compras de [ANI-200] Juego de anillos STD se configuran dos tarifas: Distribuidora Norte S.A. compra en Unidades ($ 55.00, Pack Qty 1.00) y Mayorista del Centro S.A. en Paquete x5 ($ 250.00, Pack Qty 5.00, Pack Only activo).",
       "El módulo calcula automáticamente Pack Qty y Equivalence (1 Paquete x5 = 5 Unidades) e impide asignar una UdM de otra categoría."],
      ["Orden compra", "purchase_supplier_uom-compra", "Equivalencia, Pack Only y Trace en P00006",
       "En la orden P00006 para Mayorista del Centro S.A. (2 Paquete x5 @ $ 250.00 = $ 500.00) se muestran las columnas Equivalence, Pack Only y Trace en la línea de compra.",
       "Si cambias el proveedor en borrador, la UdM, cantidad y precio se resincronizan. Con Pack Only activo, las cantidades no múltiplo de 5 se bloquean."],
      ["Recepción", "purchase_supplier_uom-recepcion", "Conversión a unidad base con Purchase Trace en WH/IN/00002",
       "Al confirmar P00006, la recepción WH/IN/00002 ingresa 10.00 Unidades (UDM base) pero conserva intacta la trazabilidad: 1 Paquete x5 = 5 Unidades | $250.00 per Paquete x5 | $50.00 per Unidades base.",
       "El inventario se almacena en la unidad base sin perder cómo se negoció la compra con el proveedor."],
      ["Factura", "purchase_supplier_uom-factura", "Purchase Trace propagado a la factura de proveedor",
       "En FACTU/2026/12/0001 (creada desde P00006), la línea mantiene 2.00 Paquete x5 @ $ 250.00 y hereda la columna Purchase Trace en account.move.line.",
       "Abre el formulario de la línea de factura (o la ficha del movimiento de stock) para consultar los campos individuales de trazabilidad."]
    ],
    help: [
      ["No aparece el selector Purchase UoM en el proveedor", "Activa la característica Unidades de medida (grupo uom.group_uom) en Ajustes o en el perfil de tu usuario."],
      ["La columna Trace / Purchase Trace sale vacía", "La instantánea supplier_uom_trace_* solo se genera cuando la línea product.supplierinfo del proveedor tiene configurada explícitamente una Purchase UoM (vendor_purchase_uom_id)."],
      ["Error al guardar una cantidad en la orden de compra", "Si el proveedor tiene activo Pack Only (round_to_vendor_pack), la cantidad total convertida a la UdM base debe ser múltiplo exacto del tamaño de empaque."],
      ["En la tabla de orden de compra las columnas extra aparecen recortadas", "Odoo compacta columnas de texto largo en tablas anchas; abre el detalle de la línea (o usa el tooltip / campos opcionales) para leer el texto completo de Equivalence y Trace."]
    ]
  },
  purchase_order_line_excel_import: {
    scope: "Carga masiva de líneas en pedidos de compra editables desde archivos .xlsx por código de barras, con validación todo-o-nada, consolidación de cantidades e integración opcional con códigos múltiples y UdM por proveedor.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con purchase, purchase_order_line_excel_import 17.0.1.0.0 y openpyxl 3.1.5 en es_MX. Orden P00001 (Distribuidora Norte S.A.) iniciada con 2 unidades de [FIL-001] (7501001000011) y producto [BUJ-002] (7501002000022).",
    labExtra: "Además se comprobaron por ORM el rechazo de quantity = 0 y de productos con purchase_ok = False. Este módulo no incluye suite de pruebas automatizadas.",
    relatedTitle: "Otros módulos de Inventario y Compras",
    related: [
      ["purchase_supplier_uom", "UdM de compra por proveedor"],
      ["stock_receipt_review", "Revisión visual de recepciones"]
    ],
    steps: [
      ["Asistente", "purchase_order_line_excel_import-asistente", "Botón Importar líneas desde Excel y formato esperado",
       "Al pulsar Importar líneas desde Excel en la cabecera de P00001 se abre el asistente modal mostrando el formato requerido (columnas barcode y quantity en .xlsx) y el botón Sube tu archivo.",
       "El botón solo aparece para usuarios de Compras en pedidos editables (oculto en done y cancel)."],
      ["Todo o nada", "purchase_order_line_excel_import-faltante", "Importación detenida cuando falta un código de barras",
       "Al subir pedido_faltante.xlsx con 3 filas (2 válidas + 7509999999999 inexistente), el asistente muestra Importación detenida, las tarjetas 3 / 2 / 1 y la lista de códigos pendientes.",
       "No modifica ni agrega ninguna línea en P00001 para que puedas dar de alta el producto y reimportar el mismo archivo sin duplicar cantidades."],
      ["Completado", "purchase_order_line_excel_import-completado", "Consolidación de filas repetidas en pedido_ok.xlsx",
       "Al subir pedido_ok.xlsx con 3 filas ([FIL-001] × 4, [BUJ-002] × 5 y [FIL-001] × 2), el asistente confirma Importación completada con 3 líneas leídas, 2 productos encontrados y 0 faltantes.",
       "Las dos filas del mismo código se consolidan automáticamente (4 + 2 = 6) antes de aplicarse al pedido."],
      ["Pedido", "purchase_order_line_excel_import-pedido", "Resultado final en la orden de compra P00001",
       "Tras cerrar el asistente, [FIL-001] suma las 2 unidades existentes más las 6 importadas (8.00, $ 680.00) y se agrega [BUJ-002] con 5.00 ($ 210.00), dejando el total en $ 1,023.50.",
       "Si tienes instalado purchase_supplier_uom, la cantidad se convierte automáticamente a la UdM de la línea existente antes de sumarse."]
    ],
    help: [
      ["Error: falta la librería openpyxl en el contenedor de Odoo", "La imagen base de Odoo 17 no trae openpyxl. Instálala en el entorno Python de Odoo (pip3 install openpyxl o en tu Dockerfile) y reinicia el servicio."],
      ["El archivo debe tener formato .xlsx o está vacío", "Guarda la hoja como libro .xlsx (no .xls ni .csv) y verifica que la primera fila contenga exactamente los encabezados barcode y quantity."],
      ["Se perdió un cero inicial en el código de barras", "Formatea la columna barcode como Texto en Excel antes de pegar los códigos para evitar que Excel los convierta en número."],
      ["Error por códigos repetidos o producto no comprable", "El asistente se detiene si un código existe en más de un producto en Odoo (incluidos alternos de product.barcode.multi) o si el producto tiene desmarcada la opción Se puede comprar (purchase_ok)."]
    ]
  },
  label_mass_print: {
    scope: "Permite armar lotes de etiquetas desde un menú dedicado en Inventario (inline o mediante el Catálogo Kanban) y generar PDF QWeb o ZPL respetando cantidades individuales por variante.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con product, stock y label_mass_print 17.0.1.1.0 en es_MX. Lote de prueba: 4 × [FIL-001] ($ 145.00), 6 × [BUJ-002] ($ 68.00) y 2 × [ACE-003] ($ 245.00) con formato 2 x 7 con precio y texto «Garantía 30 días». Pasaron las 20 pruebas automatizadas del módulo (0 failed, 0 errors).",
    labExtra: "También se verificó la salida real de ZPL (^XA ... ^XZ, 414 bytes) para impresión térmica. Las etiquetas del paso 3 corresponden al PDF real A4 generado por wkhtmltopdf.",
    relatedTitle: "Otros módulos de Inventario y Compras",
    related: [
      ["stock_receipt_review", "Revisión visual de recepciones"],
      ["stock_receipt_purchase_price", "Precio público en recepciones"]
    ],
    steps: [
      ["Asistente", "label_mass_print-asistente", "Configuración de formato, texto extra y cantidades por variante",
       "En Inventario › Productos › Impresión Masiva de Etiquetas se eligen uno de los 7 formatos (aquí 2 x 7 con precio), el texto en Contenido adicional y las cantidades exactas por producto (4, 6 y 2) junto a su código de barras.",
       "Si el mismo producto se agrega dos veces, sus cantidades se acumulan automáticamente en quantity_by_product antes de renderizar."],
      ["Catálogo", "label_mass_print-catalogo", "Selección visual desde el Catálogo de productos",
       "Al pulsar Catálogo de productos se abre el Kanban estándar de Odoo mostrando el precio unitario (de la lista de precios elegida o lst_price) y los botones - / + para ajustar la cantidad de etiquetas de cada variante.",
       "El asistente solo acepta enteros >= 1 (rechaza cantidades fraccionarias como 1.5) y actualiza las líneas en vivo."],
      ["PDF real", "label_mass_print-etiquetas", "Hoja A4 2 × 7 generada por wkhtmltopdf (12 etiquetas exactas)",
       "Al pulsar Imprimir Etiquetas se llama a report_action() sustituyendo quantity_by_product: el PDF contiene exactamente 2 × [ACE-003], 6 × [BUJ-002] y 4 × [FIL-001] con sus códigos de barras y «Garantía 30 días».",
       "También soporta salida directa a ZPL (Etiquetas ZPL y Etiquetas ZPL con precio) usando las plantillas nativas de stock."]
    ],
    help: [
      ["No veo el menú Impresión Masiva de Etiquetas", "El menú vive bajo Inventario › Productos y requiere pertenecer al grupo Usuario de Inventario (stock.group_stock_user)."],
      ["No aparece el campo Contenido adicional", "Por diseño solo es visible y se consume al elegir el formato 2 x 7 con precio (2x7xprice)."],
      ["No veo el selector Lista de precios", "El campo pricelist_id requiere tener activo el grupo Listas de precios (product.group_product_pricelist) en Ajustes."],
      ["Error al imprimir por producto archivado o cantidad inválida", "El asistente bloquea la impresión si no hay líneas, si la cantidad es menor a 1 o fraccionaria, o si algún producto se archivó después de añadirse."]
    ]
  },
  pos_inventario_inicial: {
    scope: "Suite integral de inventario físico ciego en Odoo 17: configuración con PIN hash por tipo, rutas obligatorias compartidas, captura OWL guiada en plano, auditoría inmutable, tienda virtual y dashboards separados de incidencias.",
    labTitle: "Entorno de prueba · Odoo 17 · 107 tests Python + 3 suites Node",
    lab: "Base limpia con stock, barcodes, bus y pos_inventario_inicial 17.0.2.0.44 en es_MX. Escenario ficticio sobre WH/Existencias con 5 anaqueles (A1, A2, L1, C1, M1), 6 productos automotrices, Ruta Pasillo A, Plano Principal (2 secciones, 4 diseños de anaquel, obstáculo y texto), sesión cerrada INV-2026-00133 (con diferencias reales +2, -1 y +1), 4 incidencias (3 pendientes / 1 atendida) y sesión activa INV-2026-00134.",
    labExtra: "Pruebas verificadas: 107/107 tests Python (0 failed, 0 errors; 3 omitidas por falta de mrp) más test_inventory_barcode.cjs (PASS), test_inventory_retry.cjs (PASS) y test_warehouse_map_path.cjs (11/11 pass).",
    relatedTitle: "Otros módulos de Inventario y Compras",
    related: [
      ["stock_receipt_review", "Revisión visual de recepciones"],
      ["label_mass_print", "Impresión masiva de etiquetas"]
    ],
    steps: [
      ["Ajustes y PIN", "pos_inventario_inicial-ajustes", "Ajustes de conteo por compañía y PIN adicionales",
       "En Inventario físico › Configuración › Ajustes de conteo se fijan la ubicación interna predeterminada (WH/Existencias), el tipo por defecto (Inicial o Cíclico), la opción de ocultar el inventario físico estándar de Odoo y los PIN adicionales de compañía (4–12 dígitos, guardados como hash).",
       "Cada tipo (Cíclico e Inicial) tiene su propia protección independiente del PIN individual del inventariador."],
      ["Rutas", "pos_inventario_inicial-rutas", "Ruta Pasillo A con paradas ordenadas",
       "En Configuración › Rutas de inventariado se definen las rutas obligatorias (aquí A1 → A2 → L1 → C1 → M1). Editar una ruta maestra solo afecta a nuevas sesiones; las iniciadas conservan su recorrido original.",
       "El servidor impide iniciar conteos sin ruta, con rutas vacías, con anaqueles archivados o de otra ubicación interna."],
      ["Editor plano", "pos_inventario_inicial-editor-mapa", "Diseñador interactivo con 4 diseños de anaquel y secciones",
       "Desde Planos del almacén › Editar plano se abre el editor OWL (250–3000 px) con deshacer/rehacer, zoom, secciones, entrada, obstáculos, textos y los 4 diseños reales: cajas (A1/A2), llantas (L1), cascos (C1) y mostrador metálico (M1).",
       "Los obstáculos bloquean el cálculo de rutas peatonales; los textos libres no interfieren con el recorrido."],
      ["Inicio PIN", "pos_inventario_inicial-captura", "Identificación ciega por PIN individual y selección de ruta",
       "Al abrir Capturar conteo aparece la pantalla 01 · IDENTIFICACIÓN: PIN individual del inventariador, selector Inicial / Cíclico, ubicación interna, ruta obligatoria y acceso para reanudar una sesión pausada.",
       "El conteo permanece ciego: nunca expone existencias teóricas al capturista durante la captura."],
      ["Ruta activa", "pos_inventario_inicial-escaneo", "Sesión activa INV-2026-00134 con ruta ortogonal guiada",
       "Al iniciar Ruta Pasillo A, el plano resalta el anaquel asignado (1 · A1) y traza automáticamente el recorrido ortogonal desde Entrada rodeando la Columna central hasta 5 · M1.",
       "En vueltas compartidas, cada inventariador recibe el siguiente anaquel libre con reserva exclusiva para evitar duplicar trabajo."],
      ["Sesión", "pos_inventario_inicial-sesiones", "Control de sesión INV-2026-00133 y vuelta compartida",
       "El formulario de sesión reúne estado (Cerrada), progreso (100 %), enlace a la vuelta compartida (#67), ruta planificada y las pestañas Ruta, Conteos, Sin alta y Bitácora.",
       "Las correcciones posteriores crean revisiones versionadas sin sobrescribir el historial original."],
      ["Diferencias", "pos_inventario_inicial-conteos", "Conteos y ajustes con diferencias reales conciliadas",
       "En Conteos y ajustes se auditan cada revisión y su impacto: [FIL-001] 12.00 vs 10.00 (+2.00, Sin código o etiqueta), [ACE-003] 14.00 vs 15.00 (-1.00, Precio diferente) y [CAS-205] 6.00 vs 5.00 (+1.00, Mal ubicado), todos Aplicados.",
       "La conciliación contempla movimientos intermedios ocurridos entre un reconteo y la confirmación final."],
      ["Tienda virtual", "pos_inventario_inicial-tienda", "Ver tienda virtual: búsqueda, marcador y último conteo",
       "Al buscar «filtro» en Ver tienda virtual, el sistema coloca el marcador sobre el anaquel exacto (A1) y muestra en el panel derecho [FIL-001] Filtro de aire estándar, Contado: 12 Unidades y el acceso Ver anaquel.",
       "Las cantidades corresponden a la instantánea del último conteo terminado (no exponen conteos aún en curso ni stock en tiempo real)."],
      ["Incidencias", "pos_inventario_inicial-incidencias", "Dashboard de Administración de inventario e incidencias",
       "La app independiente Incidencias de inventario (también bajo Inventario físico › Incidencias) separa Encargado de almacén y Administración. Aquí se ven 3 pendientes / 1 atendidas (Producto sin alta, Precio diferente: 269, Sin código o etiqueta) y la pestaña Reconteos y diferencias.",
       "Atender casos requiere nota obligatoria y conserva autor, fecha e historial sin alterar precios, códigos ni existencias."]
    ],
    help: [
      ["No puedo iniciar una ruta porque pide un PIN adicional", "El tipo Cíclico exige PIN adicional de compañía por defecto (y el Inicial puede activarlo por separado). Configura o desactiva ese PIN en Inventario físico › Configuración › Ajustes de conteo."],
      ["La pantalla de captura no muestra rutas disponibles", "Crea anaqueles en Configuración › Anaqueles y al menos una ruta activa de la misma compañía y ubicación interna en Configuración › Rutas de inventariado."],
      ["Un anaquel no muestra productos en Ver tienda virtual", "Por diseño, los anaqueles con tareas pendientes, activas o incompletas permanecen ocultos hasta terminar y cerrar su conteo."],
      ["El Encargado de almacén no ve ciertos tipos de incidencia", "En Incidencias de inventario › Tipos de incidencia, solo los tipos con Visible para almacén activo (por defecto los 4 iniciales) aparecen en el dashboard de almacén; Administración ve todos y puede reabrir casos con motivo."]
    ]
  },
  pos_multiple_barcodes_search: {
    scope: "Permite que el buscador de texto, el índice de escáner local y la búsqueda en servidor del Punto de Venta reconozcan códigos de barras adicionales definidos en product_multiple_barcodes (VentorTech, LGPL-3).",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con point_of_sale, product_multiple_barcodes 17.0.1.0.0 y pos_multiple_barcodes_search 17.0.1.0.1 en es_MX. Producto [FIL-001] Filtro de aire estándar con código principal 7501001000011 y 2 alternos: 7501001000999 y ALT-FIL-2026.",
    labExtra: "Además se validaron por ORM pos.session.find_product_by_barcode (ambos códigos alternos resuelven al producto id=9; código inexistente devuelve {}) y _get_pos_ui_product_product (pos_multi_barcodes). Sin suite de pruebas automatizadas en el addon.",
    relatedTitle: "Otros módulos de Punto de Venta",
    related: [
      ["pos_abonos_cuenta_cliente", "Abonos y préstamos en cuenta"],
      ["pos_encargos", "POS Encargos de productos"]
    ],
    steps: [
      ["Códigos extra", "pos_multiple_barcodes_search-producto", "Códigos de barras adicionales en la ficha del producto",
       "En [FIL-001] Filtro de aire estándar se conserva el código principal 7501001000011 y se agregan dos alternos en Additional Barcodes: 7501001000999 y ALT-FIL-2026.",
       "Estos campos provienen de la dependencia externa product_multiple_barcodes (VentorTech, LGPL-3), que debe instalarse primero."],
      ["Buscar alterno", "pos_multiple_barcodes_search-busqueda", "Coincidencia inmediata por texto en la caja POS",
       "Al escribir ALT-FIL-2026 en la barra del Punto de Venta, PosDB._product_search_string filtra al instante y muestra únicamente Filtro de aire estándar ($ 166.75 con impuestos).",
       "La carga usa un solo search_read al iniciar la sesión POS; no genera peticiones extra por tecla."],
      ["En carrito", "pos_multiple_barcodes_search-agregado", "Segundo código alterno localizado y agregado al pedido",
       "Al buscar o escanear el segundo alterno (7501001000999), el producto se agrega limpiamente al ticket (1.00 Unidades × $ 166.75) gracias al registro en PosDB.product_by_barcode.",
       "Si se descarga o archiva el producto, remove_products limpia sus claves de product_by_barcode."]
    ],
    help: [
      ["El POS no encuentra el código adicional que acabo de guardar", "La sesión POS guarda los códigos en memoria al abrirse. Recarga la caja con Ctrl+Shift+R para que pos.session._get_pos_ui_product_product envíe los nuevos pos_multi_barcodes."],
      ["Error de dependencia al instalar el módulo", "Asegúrate de descargar e instalar previamente el módulo externo product_multiple_barcodes (VentorTech, LGPL-3); los enlaces están en la caja superior de esta página."],
      ["El código adicional existe pero no se devuelve en find_product_by_barcode", "La búsqueda en servidor solo devuelve productos activos con Se puede vender (sale_ok) y Disponible en TPV (available_in_pos) marcados."],
      ["¿Agrega botones o pantallas nuevas en el POS?", "No. Es un complemento silencioso que extiende únicamente el loader de pos.session y el índice PosDB."]
    ]
  },
  pos_associated_service: {
    scope: "Vincula un producto de tipo Servicio a un producto principal en la pestaña Ventas y abre un popup en POS para confirmar la cantidad y si se agrega el servicio con la misma cantidad.",
    labTitle: "Entorno de prueba · Odoo 17 · Datos ficticios",
    lab: "Base limpia con product, point_of_sale y pos_associated_service 17.0.1.0.0 en es_MX. Producto principal [LLA-101] Llanta todo terreno 205/55R16 ($ 1,897.50 c/imp.) asociado al servicio [SRV-001] Montaje y balanceo de llanta ($ 207.00 c/imp.).",
    labExtra: "Validaciones comprobadas por ORM: rechazo de productos que no son de tipo Servicio, rechazo de servicio asignado con la casilla desmarcada y presencia de x_has_associated_service y x_associated_service_id en _loader_params_product_product. Sin suite de pruebas automatizadas en el addon.",
    relatedTitle: "Otros módulos de Punto de Venta",
    related: [
      ["pos_multiple_barcodes_search", "Búsqueda por códigos múltiples"],
      ["pos_package_sale", "Venta por paquete en POS"]
    ],
    steps: [
      ["Configurar", "pos_associated_service-producto", "Grupo Servicio asociado para POS en la ficha del producto",
       "En la pestaña Ventas de [LLA-101] Llanta todo terreno 205/55R16 se marca Tiene servicio asociado (x_has_associated_service) y se selecciona [SRV-001] Montaje y balanceo de llanta (solo productos de tipo Servicio).",
       "Al desmarcar la casilla se limpia automáticamente x_associated_service_id; el servidor impide guardar combinaciones inconsistentes."],
      ["Popup POS", "pos_associated_service-popup", "Confirmación de cantidad e inclusión del servicio en caja",
       "Al pulsar la llanta en el Punto de Venta se abre el popup OWL Configurar servicio asociado. El cajero elige la cantidad (aquí 2) y decide si marca Incluir servicio: Montaje y balanceo de llanta.",
       "Si pulsa Cancelar no se agrega ninguna línea al pedido."],
      ["En carrito", "pos_associated_service-carrito", "Producto principal y servicio agregados en líneas separadas",
       "Al confirmar se insertan dos líneas independientes con la misma cantidad: Llanta todo terreno 205/55R16 (2.00 × $ 1,897.50 = $ 3,795.00) y Montaje y balanceo de llanta (2.00 × $ 207.00 = $ 414.00), total $ 4,209.00.",
       "Cada línea mantiene su propio impuesto, precio y reporte contable dentro del ticket POS."]
    ],
    help: [
      ["No aparece el popup al agregar el producto en POS", "Comprueba tres cosas: que el producto tenga marcado Tiene servicio asociado y un servicio asignado, que el servicio esté marcado Disponible en PdV (available_in_pos), y recarga la caja con Ctrl+Shift+R."],
      ["No encuentro mi servicio en el selector Servicio asociado", "El dominio del campo filtra estrictamente productos de tipo Servicio (type = 'service')."],
      ["Error: El producto asociado debe ser de tipo Servicio", "La validación del servidor bloquea vincular consumibles o almacenables como servicio asociado."],
      ["¿Qué ocurre si el cajero desmarca Incluir servicio?", "Se agrega únicamente la cantidad indicada del producto principal, sin añadir la línea de servicio."]
    ]
  },
  pos_associated_product: {
    scope: "Vincula un producto físico complementario (no servicio ni autorreferencia) en la pestaña Ventas y abre un popup OWL en POS para confirmar cantidad e inclusión en el pedido.",
    labTitle: "Entorno de prueba · Odoo 17 · 5 pruebas automatizadas",
    lab: "Base limpia con product, point_of_sale y pos_associated_product 17.0.1.0.0 en es_MX. Producto principal [ACE-003] Aceite sintético 5W-30 1 L ($ 281.75 c/imp.) asociado a [FIL-001] Filtro de aceite estándar ($ 138.00 c/imp.).",
    labExtra: "Suite tests/test_pos_associated_product.py ejecutada con resultado: 0 failed, 0 error(s) of 5 tests (7 con subtests en 1.71s).",
    relatedTitle: "Otros módulos de Punto de Venta",
    related: [
      ["pos_associated_service", "Servicios asociados en POS"],
      ["pos_package_sale", "Venta por paquete en POS"]
    ],
    steps: [
      ["Configurar", "pos_associated_product-producto", "Grupo Producto asociado para POS en la ficha",
       "En la pestaña Ventas de [ACE-003] Aceite sintético 5W-30 1 L se marca Tiene producto asociado (x_has_associated_product) y se elige [FIL-001] Filtro de aceite estándar.",
       "El dominio y las validaciones del servidor impiden vincular servicios o el mismo producto, y desmarcar la casilla limpia automáticamente el complemento."],
      ["Popup POS", "pos_associated_product-popup", "Confirmación de cantidad e inclusión del complemento",
       "Al pulsar el aceite en la caja POS se abre el popup OWL Configurar producto asociado. El cajero elige la cantidad (aquí 3) y si desea Incluir producto: Filtro de aceite estándar.",
       "Si pulsa Cancelar no se agrega ninguna línea al pedido."],
      ["En carrito", "pos_associated_product-carrito", "Principal y complemento agregados en líneas separadas",
       "Al confirmar se insertan dos líneas independientes con la misma cantidad: Aceite sintético 5W-30 1 L (3.00 × $ 281.75 = $ 845.25) y Filtro de aceite estándar (3.00 × $ 138.00 = $ 414.00), total $ 1,259.25.",
       "Cada línea conserva su propio precio, impuesto y movimiento de inventario."]
    ],
    help: [
      ["No aparece el popup al agregar el producto en POS", "Comprueba que el producto tenga marcado Tiene producto asociado y un complemento asignado, que el complemento esté Disponible en PdV (available_in_pos), y recarga la caja con Ctrl+Shift+R."],
      ["Error: El producto asociado no puede ser de tipo Servicio", "Para vincular servicios (mano de obra, instalación) usa el módulo hermano pos_associated_service."],
      ["Error: El producto asociado no puede ser el mismo producto", "Por integridad el servidor impide que una plantilla se asocie a sí misma o a una de sus variantes."],
      ["¿Qué pasa si se desmarca Incluir producto?", "Se agrega únicamente la cantidad elegida del producto principal sin añadir el complemento."]
    ]
  },
  pos_send_confirm_receipt: {
    scope: "Añade el botón ↑ Enviar en la barra superior del POS cuando hay cajas de confianza configuradas (trusted_config_ids), valida pedido vacío, pide confirmación, verifica guardado en servidor e imprime 2 copias del folio en ticket de 58 mm con código de barras Code128.",
    labTitle: "Entorno de prueba · Odoo 17 · Cajas vinculadas",
    lab: "Base limpia con point_of_sale y pos_send_confirm_receipt 17.0.1.1.12 en es_MX. Dos cajas: Caja Central y Mostrador Ventas (con trusted_config_ids apuntando a Caja Central). Orden de prueba con Filtro de aire estándar + Aceite sintético 5W-30 1 L ($ 448.50).",
    labExtra: "Confirmado en navegador con window.print instrumentado: PRINT_COUNT = 2, estado guardado en servidor (draft) y código de barras Code128 real obtenido de /report/barcode/ para Orden 00001-001-0001. Sin suite de pruebas automatizadas en el addon.",
    relatedTitle: "Otros módulos de Punto de Venta",
    related: [
      ["pos_compact_receipt", "Ticket POS compacto"],
      ["pos_origin_cashier", "POS Cajero / Vendedor de origen"]
    ],
    steps: [
      ["Botón Enviar", "pos_send_confirm_receipt-boton", "Acceso ↑ Enviar en la barra superior de Mostrador Ventas",
       "Al configurar Caja Central dentro de trusted_config_ids, aparece el botón ↑ Enviar junto al indicador de red. Aquí la orden acumula $ 448.50.",
       "Si el pedido está vacío, pulsar Enviar muestra el aviso Pedido vacío en lugar de enviar una orden sin líneas."],
      ["Confirmar", "pos_send_confirm_receipt-confirmar", "Popup de confirmación explícita y bloqueo de doble clic",
       "Al pulsar ↑ Enviar se abre ¿Seguro de enviar la orden? con los botones Enviar y Cancelar. El método onClick usa useAsyncLockedMethod para evitar envíos duplicados.",
       "Antes de guardar también valida que el folio siga abierto en servidor (ensureOpenPosIdentity) y respeta validateMinimumPrices si está instalado."],
      ["Enviada", "pos_send_confirm_receipt-enviada", "Verificación en servidor y aviso Orden enviada",
       "Tras guardar en servidor (sendDraftToServer) y comprobar estado draft, referencia y total exacto, el POS retira la copia local, abre un carrito limpio y muestra Orden 00001-001-0001 enviada con éxito.",
       "Si falla la impresora después de guardar, muestra Pedido enviado. Falló la impresión para evitar reenviar un folio ya creado."],
      ["Ticket 58 mm", "pos_send_confirm_receipt-ticket", "Comprobante de folio con Code128 (2 copias automáticas)",
       "La plantilla OWL SendReceipt58mm imprime 2 copias del folio (empresa, FOLIO, código de barras Code128 de /report/barcode/, Fecha y Total) con respaldo webPrintFallback.",
       "Caja Central puede escanear el código de barras para recuperar inmediatamente la orden enviada."]
    ],
    help: [
      ["No veo el botón ↑ Enviar en la barra superior del POS", "Por diseño solo se muestra cuando pos.config.trusted_config_ids tiene al menos una caja vinculada (flujo enviar-a-caja central)."],
      ["Aparece «El folio anterior está cerrado»", "Ocurre cuando la copia local apunta a una orden que ya se cobró, canceló o facturó en Caja Central; el popup permite clonarla como venta nueva sin reutilizar el folio cerrado."],
      ["Aparece «Pedido enviado. Falló la impresión»", "La orden sí quedó guardada en el servidor en estado draft. No la reenvíes: revisa la impresora o busca el folio directamente en Caja Central."],
      ["¿Qué ocurre si el total guardado difiere del local?", "El módulo detiene la impresión y muestra el error «El total guardado en caja es distinto» para que se revise la orden antes de emitir el ticket."]
    ]
  },
  pos_compact_receipt: {
    scope: "Extiende point_of_sale.OrderReceipt mediante herencia XML mínima y SCSS dedicado para reducir tipografía, interlineado, márgenes y tamaño de logo/QR en el recibo del POS, ahorrando papel térmico sin alterar cálculos ni omitir datos fiscales.",
    labTitle: "Entorno de prueba · Odoo 17 · 2 pruebas automatizadas",
    lab: "Base limpia con point_of_sale y pos_compact_receipt 17.0.1.0.0 en es_MX. Orden ficticia Orden 00001-003-0001 con 5 productos (Filtro de aire estándar, Bujía, Aceite 5W-30, Balata delantera y Limpia inyectores; Total $ 1,210.95 con IVA 15 %).",
    labExtra: "Medición real en el mismo DOM de recibo (334 px de ancho) con y sin la clase pos-compact-receipt: pasa de 749 px a 504 px (−245 px, −32.7 %). Pruebas unitarias del módulo: 2/2 aprobadas (0 fallos, 0 errores).",
    relatedTitle: "Otros módulos de recibos e impresión en POS",
    related: [
      ["pos_send_confirm_receipt", "Botón Enviar con confirmación"],
      ["pos_quotation_receipt", "Ticket de cotización desde POS"]
    ],
    steps: [
      ["Antes", "pos_compact_receipt-antes", "Ticket estándar de Odoo 17 (334 × 749 px)",
       "Misma orden 00001-003-0001 sin la clase pos-compact-receipt. La tipografía y el espaciado amplios llevan el recibo a 749 px de altura.",
       "Incluye logo, datos de la empresa, folio 101, 5 productos, total, pago en efectivo, cambio, tabla de impuestos y pie de orden."],
      ["Después", "pos_compact_receipt-despues", "Con pos_compact_receipt v17.0.1.0.0 (334 × 504 px)",
       "Al aplicar pos-compact-receipt se ajusta la tipografía a 11 px, line-height a 1.15, líneas a 2 px con separador punteado #e8e8e8 y relleno a 8×10 px.",
       "Toda la información sigue legible en 504 px de altura, liberando 245 px respecto al recibo estándar."],
      ["Comparativa", "pos_compact_receipt-comparativa", "Antes vs Después a igual escala (−32.7 %)",
       "Ambos tickets se muestran a la misma escala y alineados arriba. La línea discontinua muestra que todo el bloque de efectivo, cambio, impuestos y pie cabe dentro del ahorro.",
       "En impresora térmica offscreen (.pos-receipt-print) se usa 512 px / 19 px, y en @media print del navegador 266 px / 11 px."]
    ],
    help: [
      ["No veo el ticket más compacto después de instalar", "Recarga el Punto de Venta con Ctrl+Shift+R para refrescar el paquete point_of_sale._assets_pos o verifica que pos_compact_receipt esté en estado instalado."],
      ["¿Se modifica algún dato fiscal, precio o código QR?", "No. Solo se añade la clase pos-compact-receipt mediante herencia XML y reglas SCSS; logo (máx. 40 %), folio (42 px), impuestos, QR (máx. 100 px) y pie permanecen visibles."],
      ["La impresión térmica se ve demasiado pequeña o cortada", "El módulo ya incluye reglas separadas para canvas térmico offscreen (width: 512px, font-size: 19px) y @media print (width: 266px, font-size: 11px). Si tu impresora es de 58 mm con márgenes distintos, ajusta esas dos reglas en pos_compact_receipt.scss."],
      ["¿Es compatible con otros módulos de recibo?", "Sí, siempre que conserven el contenedor .pos-receipt en point_of_sale.OrderReceipt. Reglas CSS inline más específicas de terceros podrían prevalecer sobre el SCSS."]
    ]
  },
  pos_quotation_receipt: {
    scope: "Añade el botón Cotizacion en la barra superior del POS para emitir hojas tamaño Carta con precios públicos tachados, % de descuento calculado, código de barras Code128 y doble salida (cola Community IoT en PNG 192 DPI o impresión web).",
    labTitle: "Entorno de prueba · Odoo 17 · 5/5 pruebas + cola IoT real",
    lab: "Base limpia con point_of_sale, community_iot_box, pos_community_iot, pos_return_barcode, pos_quotation_receipt 17.0.1.5.3 y pypdfium2 en es_MX. Cliente Taller Demo Norte con lista Precio Mayoreo 10% y 4 productos ($ 1,407.60).",
    labExtra: "Suite tests/test_quotation_barcode.py: 5/5 aprobadas (0 fallos, 0 errores; 7 con subpruebas) más 4 pruebas QUnit JS en static/tests/quotation_pricing_tests.js. Se generó el trabajo real community_iot_box.iot_job #1 (PNG 1632×2112 px, 192 DPI, 1 página).",
    relatedTitle: "Dependencias y módulos relacionados",
    related: [
      ["pos_community_iot", "Impresión POS en Community IoT"],
      ["pos_compact_receipt", "Ticket POS compacto"]
    ],
    steps: [
      ["Ajustes IoT", "pos_quotation_receipt-ajustes", "Configuración de Cotizaciones POS por IoT",
       "En Ajustes › Punto de Venta › Dispositivos conectados activa Cotizaciones POS por IoT y asigna una IoT Box, una impresora de tipo Standard Printer y el número de copias.",
       "Si no se activa o la impresora no está en línea, el POS usará automáticamente la impresión web del navegador."],
      ["Botón en POS", "pos_quotation_receipt-boton", "Acceso Cotizacion en la barra superior del carrito",
       "Carga productos al carrito (opcionalmente elige cliente y lista de precios). Aquí Taller Demo Norte activa Precio Mayoreo 10% con total de $ 1,407.60.",
       "El botón naranja Cotizacion aparece en la barra superior. Si el carrito está vacío muestra el aviso Cotizacion vacia."],
      ["Hoja Carta", "pos_quotation_receipt-hoja", "Cotización real generada a 192 DPI",
       "Hoja tamaño Carta (1632×2112 px) extraída directamente de iot_job #1: incluye logo, RFC, cliente, precio público tachado, columna DESC.% (10 %), impuestos «Sin imp.», totales y código Code128 000030010001.",
       "La leyenda inferior aclara que no es comprobante fiscal ni reserva inventario."],
      ["Cola IoT", "pos_quotation_receipt-cola-iot", "Trabajo encolado en IoT › IoT Jobs",
       "Al pulsar Cotizacion con IoT activo se crea el registro POS Quotation - Orden 00003-001-0001 en estado Pending hacia Mostrador Centro / Impresora Carta Oficina.",
       "El payload JSON incluye document_format: image, render_dpi: 192 y la imagen PNG codificada en base64."]
    ],
    help: [
      ["Error: Faltan pypdfium2 o Pillow para preparar la cotizacion IoT", "Instala el paquete Python pypdfium2 (y Pillow) en el entorno de Odoo y reinicia el servicio antes de usar la salida IoT."],
      ["La impresora no aparece en el selector Impresora de cotizaciones", "El dominio exige que el dispositivo pertenezca a la IoT Box elegida, esté activo y sea de tipo standard_printer (no ticket_printer)."],
      ["Aparece «No se pudo imprimir por IoT. Usando impresion web.»", "Ocurre cuando la IoT Box está fuera de línea o la llamada RPC falla; el módulo conserva la operación y cae automáticamente al diálogo de impresión del navegador."],
      ["¿Un cliente puede usar el código de barras de la cotización para una devolución?", "No. La prueba test_02_unpaid_quotation_barcode_scan_returns_false confirma que escanear el código de una cotización no pagada devuelve False sin afectar devoluciones de tickets cobrados."]
    ]
  },
  pos_package_sale: {
    scope: "Permite vender por paquete o caja en el POS sin duplicar productos ni variantes: mantiene el stock real en piezas, separa origen interno de paquetes y líneas sueltas, soporta precio fijo opcional, conversión automática y aviso de stock validado en servidor.",
    labTitle: "Entorno de prueba · Odoo 17 · 5/5 pruebas automatizadas",
    lab: "Base limpia con product, point_of_sale, pos_sale, stock y pos_package_sale 17.0.1.2.7 en es_MX. Producto Tornillo hexagonal M8 (12 pzs/paquete, precio fijo $ 96.00 vs $ 10.00 suelto, WH/Existencias/Bodega Paquetes con 5 pzs y WH/Existencias/Mostrador con 20 pzs).",
    labExtra: "Suite tests/test_pos_package_sale.py: 5/5 aprobadas (0 fallos, 0 errores; 7 con subpruebas) cubriendo ubicación de paquete validada en servidor, payload malformado, ajuste de ubicación sin alterar tipo de operación, devoluciones históricas y liberación de reservas de pos_sale.",
    relatedTitle: "Otros módulos de Punto de Venta",
    related: [
      ["pos_quotation_receipt", "Ticket de cotización desde POS"],
      ["pos_associated_product", "Productos asociados en POS"]
    ],
    steps: [
      ["Producto", "pos_package_sale-producto", "Configuración de Venta por paquete en la pestaña Ventas",
       "Activa Permitir venta por paquete, define Piezas por paquete (12), precio fijo opcional ($ 96.00), Ubicación interna de salida por paquete (WH/Existencias/Bodega Paquetes) y Modo de conversión POS (Sugerir conversión).",
       "Si no se define una ubicación de tipo internal o piezas ≤ 1, el servidor rechaza guardar el producto."],
      ["Ajustes", "pos_package_sale-ajustes", "Ubicación para aviso de stock en POS",
       "En Ajustes › Punto de Venta › Inventario puedes indicar la ubicación consultada para líneas normales antes del pago (aquí WH/Existencias/Mostrador).",
       "Este ajuste solo alimenta el popup de aviso; no cambia la ubicación de salida del tipo de operación POS."],
      ["Conversión", "pos_package_sale-conversion", "Detección automática al capturar 14 piezas",
       "Al teclear 14 unidades de Tornillo hexagonal M8 (12 pzs/paquete), se abre Conversion por paquete detectada proponiendo 1 paquete desde la bodega interna y 2 piezas sueltas desde mostrador.",
       "Según el modo configurado en el producto puede sugerirse, exigirse (mandatory) o dejarse solo manual."],
      ["Carrito", "pos_package_sale-carrito", "Líneas de paquete y piezas separadas",
       "Tras confirmar, la línea de paquete se muestra como 12 piezas x $ 8.00 = $ 96.00 (botón Editar paquete) y las 2 sueltas quedan aparte a $ 10.00 = $ 20.00 (botón Paquete). Rondana plana M8 no muestra botón.",
       "Las líneas de paquete nunca se fusionan con líneas normales; Total $ 119.00."],
      ["Aviso stock", "pos_package_sale-aviso-stock", "Validación de existencias en servidor previo al pago",
       "Al pulsar Pago, check_pos_package_stock consulta el stock real de WH/Existencias/Bodega Paquetes (5.0 disponibles frente a 12.0 necesarios) y muestra el aviso permitiendo continuar tras confirmarlo.",
       "La ubicación se deriva siempre en el servidor a partir del producto para impedir consultas a ubicaciones no autorizadas."]
    ],
    help: [
      ["No aparece el botón Paquete en la línea del carrito", "Comprueba que Permitir venta por paquete esté activo, que Piezas por paquete sea mayor a 1 y que exista una ubicación interna asignada. Tras cambiar estos datos recarga la sesión POS."],
      ["Error al guardar: debe definir la ubicación interna de salida", "El constraint _check_package_sale_configuration exige una stock.location con usage = 'internal' siempre que x_allow_package_sale esté marcado."],
      ["El descuento o lista de precios no afecta la línea de paquete", "Cuando Usar precio por paquete está activo, el precio fijo se trata como precio manual final (price_type = 'manual', discount = 0) para proteger el precio de caja frente a listas."],
      ["¿Qué ocurre si desactivo venta por paquete después de vender?", "Las devoluciones de órdenes históricas conservan sus metadatos (pieces_per_package, stock_qty, package_source_location_id), tal como valida test_refund_keeps_historical_package_configuration."]
    ]
  },
  pos_product_delta_sync: {
    scope: "Añade el botón Sincronizar en la barra superior del POS (más refresco automático al abrir la caja) para traer altas, modificaciones, archivados y reglas de listas de precios sin recargar ni perder el carrito.",
    labTitle: "Entorno de prueba · Odoo 17 · 2/2 pruebas + sync en vivo",
    lab: "Base limpia con point_of_sale y pos_product_delta_sync 17.0.1.1.2 en es_MX. Catálogo inicial: Balata delantera cerámica ($ 480), Bujía de encendido cobre ($ 68) y Filtro de aire estándar ($ 145) en Lista Mostrador.",
    labExtra: "Suite tests/test_product_delta_sync.py: 2/2 aprobadas (0 fallos, 0 errores; 4 con subpruebas) verificando el ciclo de vida de reglas de precio y el snapshot incluido en el delta. En navegador se aplicaron 4 cambios en backend sin recargar la pestaña POS.",
    relatedTitle: "Otros módulos de Punto de Venta",
    related: [
      ["pos_multiple_barcodes_search", "Múltiples códigos de barras en POS"],
      ["minimum_pricelist_rule", "Regla de precio mínimo"]
    ],
    steps: [
      ["Catálogo inicial", "pos_product_delta_sync-boton", "Botón Sincronizar en la barra superior del POS",
       "El POS abre con Balata ($ 480.00), Bujía ($ 68.00) y Filtro ($ 145.00), una línea de Filtro ya en el carrito y el botón Sincronizar en la esquina superior derecha.",
       "Al cargar la sesión se ejecuta una sincronización automática inicial para asegurar que las reglas de precios estén al día."],
      ["Sync en caliente", "pos_product_delta_sync-actualizado", "4 cambios de backend aplicados sin recargar",
       "Tras editar Filtro ($ 145 → $ 165), crear Aceite sintético ($ 245), quitar Bujía del POS y añadir 10 % a Balata ($ 480 → $ 432), pulsar Sincronizar actualiza el catálogo y muestra «2 productos actualizados, 1 removidos, 1 reglas de precio».",
       "La línea de Filtro ya agregada al carrito del cliente en curso conserva su precio original ($ 145.00)."],
      ["Sin cambios", "pos_product_delta_sync-sin-cambios", "Cursor incremental last_sync en localStorage",
       "Al pulsar Sincronizar una segunda vez sin modificaciones nuevas, la respuesta inmediata es «No hay cambios de productos», evitando descargas repetidas.",
       "El cursor se almacena por caja bajo la clave pos_product_delta_sync.last_sync.<configId>."]
    ],
    help: [
      ["No aparecen cambios al pulsar Sincronizar", "Comprueba que la modificación haya actualizado write_date en product.product o product.template y que el producto siga cumpliendo _get_available_product_domain() del POS."],
      ["La línea que ya estaba en el carrito conservó el precio anterior", "Es intencional para no alterar la cotización en curso del cliente; si el cambio proviene de una regla de lista de precios y se usa refreshMinimumPrices, solo se recalculan las órdenes abiertas no finalizadas."],
      ["¿Se pierden los códigos de barras múltiples al sincronizar?", "No. Cuando product.barcode.multi está instalado, _add_multi_barcodes_to_delta_products recarga automáticamente pos_multi_barcodes en cada producto actualizado."],
      ["Aparece «No se pudieron sincronizar los productos»", "Revisa conectividad con el servidor o que la sesión del POS siga abierta. La consola del navegador registra el error detallado de la llamada RPC."]
    ]
  },
  pos_local_order_save: {
    scope: "Guarda órdenes pendientes por punto de venta en pos.local.order para que sobrevivan al cierre de sesión, impidiendo cobro en origen o sincronización automática hasta pulsar explícitamente ↑ Enviar hacia Caja Central.",
    labTitle: "Entorno de prueba · Odoo 17 · 7/7 Python + 10/10 Node",
    lab: "Base limpia con point_of_sale, pos_send_confirm_receipt y pos_local_order_save 17.0.1.6.0 en es_MX. Dos cajas: Mostrador Ventas (con trusted_config_ids apuntando a Caja Central) y Caja Central. Cliente Taller Demo Norte con 2 productos ($ 425.00).",
    labExtra: "Suite Python tests/test_pos_local_order.py: 7/7 aprobadas sin saltos (0 fallos, 0 errores; 9 con subpruebas) + suite Node local_order_save_regressions.test.mjs: 10/10 aprobadas (0 fallos, 268 ms).",
    relatedTitle: "Módulos integrados",
    related: [
      ["pos_send_confirm_receipt", "Botón Enviar con confirmación en POS"],
      ["pos_origin_cashier", "POS Cajero / Vendedor de origen"]
    ],
    steps: [
      ["Botones POS", "pos_local_order_save-botones", "Controles Salvar orden y Órdenes guardadas en Navbar",
       "En Mostrador Ventas aparecen Salvar orden y Órdenes guardadas junto a ↑ Enviar. Con Taller Demo Norte y 2 productos ($ 425.00), pulsa Salvar orden y confirma.",
       "Las órdenes guardadas no admiten pagos capturados y nunca se sincronizan automáticamente."],
      ["Popup", "pos_local_order_save-popup", "Recuperación y búsqueda en Órdenes guardadas",
       "Tras guardar, la notificación confirma «Orden salvada en este punto de venta.». Al abrir Órdenes guardadas aparece Orden 00002-001-0001 con cliente, número de líneas, total y botón Cargar.",
       "El buscador filtra al instante por folio, UID o nombre del cliente."],
      ["Bloqueo origen", "pos_local_order_save-bloqueo", "Protección de cobro en el PDV de origen",
       "Al cargar la orden y pulsar Pago en Mostrador Ventas, el sistema bloquea el cobro mostrando «Cobro en Caja Central · Usa Enviar para mandar esta orden a Caja Central.».",
       "Solo tras pulsar ↑ Enviar se crea el borrador compartido (sent) y se habilita el cobro en Caja Central."],
      ["Backend", "pos_local_order_save-backend", "Vista de gestión Punto de venta › Órdenes locales",
       "Los gerentes POS pueden auditar los registros pos.local.order en modo solo lectura (Referencia, PDV, Cliente, Líneas, Total, Estado, fechas de envío/cobro y orden POS vinculada).",
       "Incluye acción Cancelar para registros en estado Guardada y un cron diario que purga estados terminales tras 30 días sin borrar pos.order."]
    ],
    help: [
      ["Aparece «Cobro en Caja Central» al intentar pagar", "Es el flujo esperado para órdenes locales guardadas: pulsa ↑ Enviar en la barra superior para mandar el borrador a Caja Central y cobrarlo allí."],
      ["Aparece «La orden cambió o ya fue cobrada»", "El control optimista local_draft_revision detectó que otra caja reenvió o cobró la orden. Vuelve a abrir el folio desde Órdenes para cargar la versión vigente."],
      ["¿Qué ocurre al cerrar la sesión POS con órdenes guardadas?", "No se pierden: pos.local.order persiste en backend y vuelve a listarse en Órdenes guardadas al abrir la siguiente sesión del mismo punto de venta."],
      ["¿El cron de 30 días borra mis ventas cobradas?", "No. cron_purge_expired() solo elimina los registros auxiliares pos.local.order en estado paid o cancelled; el pos.order nativo se conserva íntegro (ondelete='set null')."]
    ]
  },
  pos_ticketless_exchange: {
    scope: "Permite registrar intercambios de mercancía sin ticket original desde un modal de dos columnas en el POS (entrada negativa vs salida positiva), con cálculo automático de diferencia, resumen en ticket, trazabilidad en pos.order y movimientos de stock en la ubicación del PDV.",
    labTitle: "Entorno de prueba · Odoo 17 · 2/2 pruebas + cobro real",
    lab: "Base limpia con point_of_sale, pos_hr, pos_send_confirm_receipt, pos_origin_cashier y pos_ticketless_exchange 17.0.1.1.5 en es_MX. Cajero Carlos Demo; intercambio de Filtro estándar ($ 145.00) por Filtro alto flujo ($ 230.00) con diferencia cobrada de $ 85.00.",
    labExtra: "Suite tests/test_stock_location.py: 2/2 aprobadas (0 fallos, 0 errores; 4 con subpruebas) comprobando que las entradas/salidas de intercambio usan default_location_src_id del PDV sin alterar ventas normales.",
    relatedTitle: "Módulos relacionados",
    related: [
      ["pos_origin_cashier", "POS Cajero / Vendedor de origen"],
      ["pos_vales_de_devolucion", "POS Vales de devolución"]
    ],
    steps: [
      ["Botón en POS", "pos_ticketless_exchange-boton", "Acceso Intercambio en la barra de controles",
       "Con la sesión abierta (cajero Carlos Demo), aparece el botón ⇄ Intercambio junto a Reembolso y Nota para el cliente.",
       "Mientras exista un intercambio activo en el carrito, la etiqueta cambia automáticamente a Ver intercambio."],
      ["Modal", "pos_ticketless_exchange-modal", "Asistente de dos columnas con diferencia en vivo",
       "Captura el Motivo (opcional), agrega en 1 · La tienda recibe el Filtro estándar ($ 145.00) y en 2 · El cliente se lleva el Filtro alto flujo ($ 230.00). El pie muestra El cliente paga la diferencia · $ 85.00.",
       "El inventario no se mueve hasta validar el cobro; si se abandona la orden, no queda picking."],
      ["Ticket", "pos_ticketless_exchange-ticket", "Resumen de intercambio impreso en el recibo",
       "Tras cobrar $ 85.00 en efectivo, el ticket incluye la línea negativa de entrada, la positiva de salida y el bloque Intercambio sin ticket con Entrada, Salida, Diferencia y Motivo.",
       "Orden 00002-004-0001 lista para entrega o reimpresión."],
      ["Backend", "pos_ticketless_exchange-backend", "Auditoría completa en Punto de venta › Órdenes",
       "En la orden Shop/0001 se marca Intercambio sin ticket y en Información adicional se guardan Motivo, Importe entrada ($ 145.00), Importe salida ($ 230.00) y Diferencia ($ 85.00).",
       "La lista de órdenes incluye el filtro rápido Intercambios sin ticket para supervisión."]
    ],
    help: [
      ["Error: El intercambio sin ticket debe tener producto de entrada y de salida", "Debes agregar al menos una línea en La tienda recibe (cantidad negativa) y otra en El cliente se lleva (cantidad positiva) antes de cobrar."],
      ["No me deja emitir ni canjear un vale de devolución", "Por diseño del módulo está bloqueado mezclar intercambios sin ticket con vales de devolución tanto en el POS como en el servidor."],
      ["¿Qué pasa si cancelo el intercambio dentro del modal?", "El botón Cancelar intercambio solicita confirmación (No, conservar / Si, cancelar intercambio) y retira únicamente las líneas del intercambio sin afectar el resto de la operación."],
      ["¿A qué ubicación de inventario entra la pieza recibida?", "stock.picking._prepare_stock_move_vals enruta tanto la entrada (role = 'in') como la salida (role = 'out') a default_location_src_id del tipo de operación del PDV."]
    ]
  },
  pos_reemplazos_autorizados: {
    scope: "Permite entregar productos de reemplazo a $0.00 sin ticket original únicamente con PIN de administrador (scrypt, 4–8 dígitos), folio secuencial con expiración de 30 minutos, validación en servidor al cobrar y bitácora auditable.",
    labTitle: "Entorno de prueba · Odoo 17 · 6/6 pruebas + cobro real",
    lab: "Base limpia con point_of_sale y pos_reemplazos_autorizados 17.0.1.4.2 en es_MX. PIN configurado vía set_pin() para Administrator, reemplazo de Filtro de aire estándar (1 unidad) para Taller Demo Norte por pieza defectuosa.",
    labExtra: "Suite tests/test_pos_replacement.py: 6/6 aprobadas (0 fallos, 0 errores; 10 con subpruebas) cubriendo hash scrypt, validación 4–8 dígitos, hash temporal al crear, cancelación por vencimiento de 30 min y cobro compartido en Caja Central.",
    relatedTitle: "Otros módulos de control en POS",
    related: [
      ["pos_ticketless_exchange", "Intercambios sin ticket POS"],
      ["pos_garantias_piezas", "POS Garantías de productos"]
    ],
    steps: [
      ["PINes", "pos_reemplazos_autorizados-pines", "Gestión de PINes exclusiva para administradores POS",
       "En Reemplazos › Gestión de PINes crea el registro para un usuario con permiso de Administrador de Punto de Venta y pulsa Definir / cambiar PIN (4 a 8 dígitos).",
       "El PIN se guarda como hash scrypt con sal aleatoria; un registro recién creado no puede autorizar hasta definir su PIN."],
      ["Autorizar", "pos_reemplazos_autorizados-modal", "Modal Autorizar reemplazo con PIN enmascarado",
       "En el POS pulsa Reemplazo, busca el producto (Filtro de aire estándar), captura cantidad, cliente, motivo y el PIN de 4–8 dígitos. El pie fija el precio en Reemplazo a $0.00.",
       "El icono de ojo exige la contraseña de un administrador del sistema Odoo antes de mostrar los dígitos."],
      ["Ticket", "pos_reemplazos_autorizados-ticket", "Comprobante validado a $ 0.00 con folio",
       "Al cobrar a $ 0.00, el ticket imprime el folio REPL/2026/00003 junto al autorizador en la línea y el bloque inferior REEMPLAZO AUTORIZADO con cliente y precio $0.00.",
       "Si alguien intenta alterar el precio o la cantidad, el servidor rechaza la confirmación."],
      ["Bitácora", "pos_reemplazos_autorizados-bitacora", "Auditoría en Reemplazos › Bitácora de reemplazos",
       "La vista lista registra cada operación (folio, fecha, producto, cantidad, cajero, autorizador y badge verde Confirmado).",
       "Las autorizaciones pendientes abandonadas más de 30 minutos se cancelan automáticamente mediante cron."]
    ],
    help: [
      ["Error: El PIN solo puede asignarse a un administrador de Punto de Venta", "Verifica que el usuario tenga el grupo point_of_sale.group_pos_manager antes de guardarlo en Gestión de PINes."],
      ["Error: El producto de reemplazo debe entregarse con precio $0.00", "El servidor exige que tanto price_unit como price_subtotal_incl sean 0.00 para la línea autorizada antes de confirmar el folio."],
      ["Error: La autorización de reemplazo venció", "Las autorizaciones en estado Pendiente de cobro caducan a los 30 minutos (_PENDING_TIMEOUT_MINUTES). Genera una autorización nueva desde el botón Reemplazo."],
      ["El icono de ojo para mostrar el PIN pide contraseña", "Es una medida de seguridad intencional: solo la contraseña de un administrador de sistema (base.group_system) permite revelar los dígitos capturados."]
    ]
  },
  pos_customer_signature: {
    scope: "Captura la firma digital del cliente en un canvas táctil/mouse al validar ventas con métodos de tipo pay_later o «Cuenta de cliente», imprimiéndola en el ticket POS y copiándola a pos.order, account.move y el PDF de factura.",
    labTitle: "Entorno de prueba · Odoo 17 · Flujo completo facturado",
    lab: "Base limpia con point_of_sale, account y pos_customer_signature 17.0.1.0.1 en es_MX. Venta de $ 425.00 a Taller Demo Norte con método Cuenta de cliente (pay_later) y facturación automática (INV/2026/00001).",
    labExtra: "Firma real trazada sobre el <canvas> HTML5 y verificada en los 4 destinos: modal de captura, ticket POS, pestaña Firma de Shop/0001 y factura INV/2026/00001. El addon no incluye pruebas automatizadas.",
    relatedTitle: "Módulos complementarios",
    related: [
      ["pos_abonos_cuenta_cliente", "Abonos y préstamos en cuenta de cliente"],
      ["pos_compact_receipt", "Ticket POS compacto"]
    ],
    steps: [
      ["Pad de firma", "pos_customer_signature-pad", "Captura automática en Cuenta de cliente",
       "Al pulsar Validar con un método pay_later (o llamado «Cuenta de cliente»), se abre el modal Firma para cuenta de cliente con el nombre precargado y un lienzo HTML5 para mouse o pantalla táctil.",
       "Insertar firma permanece deshabilitado hasta trazar una firma; Reintentar limpia el lienzo."],
      ["Ticket", "pos_customer_signature-ticket", "Firma impresa en el comprobante POS",
       "Una vez validado el cobro ($ 425.00 en Cuenta de cliente), el ticket imprime la imagen PNG, la línea de firma, «Firma de conformidad del cliente» y el nombre Taller Demo Norte.",
       "Orden 00001-001-0001 lista para entrega o respaldo físico."],
      ["Orden POS", "pos_customer_signature-orden", "Pestaña Firma en backend (solo lectura)",
       "En Punto de venta › Órdenes (Shop/0001, estado Facturado), la pestaña Firma conserva el nombre del firmante, la fecha/hora exacta y la imagen de conformidad en solo lectura.",
       "El módulo almacena la firma como Image (máx. 1024×512 px)."],
      ["Factura", "pos_customer_signature-factura", "Propagación automática a account.move y PDF",
       "_prepare_invoice_vals() copia automáticamente la firma, firmante y fecha hacia INV/2026/00001 (visible en la factura y en el PDF oficial account.report_invoice_document).",
       "La evidencia fiscal y comercial queda vinculada sin recapturar nada."]
    ],
    help: [
      ["No se abre el pad de firma al validar", "El disparador es automático para métodos con type === 'pay_later' (sin diario contable) o cuyo nombre contenga «cuenta de cliente». Verifica el tipo del método de pago en Configuración."],
      ["Aparece «Firma requerida» al cancelar", "Por integridad el módulo impide validar una orden a crédito sin firma de conformidad. Vuelve a pulsar Validar y traza la firma o cambia el método de pago."],
      ["La firma no aparece en la factura", "La copia ocurre al crear la factura desde POS (_prepare_invoice_vals). Si la factura ya existía antes de instalar el módulo o la orden se cobró sin firma, no tendrá imagen asociada."],
      ["¿Funciona en tablets o pantallas táctiles?", "Sí. El componente escucha eventos táctiles (touchstart, touchmove, touchend) además de ratón, ajustando la resolución con devicePixelRatio."]
    ]
  },
  pos_origin_cashier_dashboard: {
    scope: "Tablero OWL de productividad comercial en POS que atribuye ventas, tickets, devoluciones y horas trabajadas (declaradas o estimadas por intervalos de actividad) al vendedor de origen.",
    labTitle: "Entorno de prueba · Odoo 17 · 6/6 pruebas + datos demo",
    lab: "Base limpia con point_of_sale, pos_hr, pos_origin_cashier y pos_origin_cashier_dashboard 17.0.1.1.0 en es_MX. Se cargaron 17 órdenes entre noviembre y diciembre de 2026 para tres vendedores (Ana Demo, Carlos Demo y Luis Demo), horas declaradas para Ana (8:00 h) y Carlos (7:30 h) sin captura para Luis (respaldo automático de 4 bloques POS = 01:00 h), y 1 devolución ($ 420.00) procesada por Carlos pero atribuida a Ana.",
    labExtra: "Suite tests/test_dashboard.py: 6/6 aprobadas (0 fallos, 0 errores; 8 con subpruebas) validando intervalos con pausas largas, unicidad y rango 0–24 h, zona horaria, periodo vacío, horas declaradas vs. estimadas y atribución de devoluciones al vendedor original.",
    relatedTitle: "Módulos relacionados",
    related: [
      ["pos_origin_cashier", "POS Cajero / Vendedor de origen"],
      ["pos_abonos_cuenta_cliente", "Abonos y préstamos en cuenta de cliente"]
    ],
    steps: [
      ["Tablero", "pos_origin_cashier_dashboard-tablero", "KPIs, filtros y gráfica horaria en tiempo real",
       "En Punto de venta › Reportes › Rendimiento de ventas los filtros (Desde, Hasta, Sucursal, Vendedor) se conservan en sessionStorage. Las 6 tarjetas KPI muestran el comparativo porcentual contra el periodo anterior equivalente junto a la gráfica SVG Ventas netas por hora (00–23 h) y el ranking Vendedores.",
       "El indicador Horas declaradas con respaldo estimado refleja la mezcla automática cuando algún vendedor aún no tiene turnos capturados."],
      ["Tablas", "pos_origin_cashier_dashboard-tablas", "Productividad por hora y devoluciones al vendedor original",
       "Debajo de la gráfica se comparan Venta neta por hora y Clientes atendidos por hora detallando la fuente de las horas (Horas declaradas vs. Actividad POS por intervalos · 4 bloques para Luis Demo). Al pie, Devoluciones por vendedor original descuenta los $ 420.00 a Ana Demo aunque otro cajero procesó el reembolso.",
       "Los reembolsos nunca se contabilizan como clientes atendidos ni se restan al cajero de caja."],
      ["Horas", "pos_origin_cashier_dashboard-horas", "Captura editable de horas declaradas y vista pivot",
       "El botón Capturar horas (o Punto de venta › Reportes › Horas declaradas, exclusivo para Administrador de Punto de Venta) abre la lista editable con fecha, sucursal POS, vendedor, horas en formato float_time, nota y sumatoria al pie (31:30). Incluye cambio a vista Tabla dinámica (pivot).",
       "El modelo restringe el rango a 0–24 h e impide duplicados por empleado, sucursal y fecha."]
    ],
    help: [
      ["No aparece el menú Horas declaradas ni el botón Capturar horas", "La captura y edición de pos.cashier.daily.hours está restringida al grupo Administrador de Punto de Venta (point_of_sale.group_pos_manager). Los usuarios estándar solo ven el tablero."],
      ["Un vendedor muestra «Actividad POS por intervalos» en lugar de horas reales", "Cuando no existe registro en Horas declaradas para ese día y sucursal, el motor estima el tiempo activo agrupando ventas con pausas de hasta 30 min (+5 min antes, +10 min después y mínimo 15 min por bloque)."],
      ["Una devolución no se restó al cajero que la cobró", "Es el comportamiento esperado: la deducción se atribuye mediante refunded_orderline_id.order_id.origin_cashier_id al vendedor que originó la venta, nunca a quien procesó el reembolso."],
      ["Al capturar horas obtengo un error de duplicado o rango", "Solo se permite un registro por combinación de empleado, sucursal POS y fecha, con un valor entre 0 y 24 horas."]
    ]
  },
  pos_origin_cashier: {
    scope: "Conserva al empleado que pulsó Enviar en POS (origin_cashier_id) sin sobrescribirlo cuando otro cajero cobra la orden, y añade columnas y agrupación en Órdenes y Análisis de órdenes.",
    labTitle: "Entorno de prueba · Odoo 17 · 9/10 pruebas + flujo backend",
    lab: "Base limpia con point_of_sale, pos_hr, pos_send_confirm_receipt y pos_origin_cashier 17.0.1.0.8 en es_MX. Se crearon 5 órdenes ficticias (Shop/0001–Shop/0005, $ 4,420.00) para Taller Demo Norte separando Cajero que cobró (Carlos Demo) de Origin Cashier (Ana Demo y Luis Demo), verificando además el bloqueo de write() sobre órdenes pagadas y _export_for_ui() con referencia numérica real.",
    labExtra: "Suite tests/test_origin_cashier.py: 9/10 aprobadas y 1 error de fixture en test_export_for_ui_includes_origin_cashier_name (pos_reference sin dígitos en el test choca con el regex nativo de point_of_sale). Incluye 7 pruebas QUnit JS en static/tests/origin_cashier_tests.js.",
    relatedTitle: "Módulos que dependen de este addon",
    related: [
      ["pos_origin_cashier_dashboard", "Dashboard de Productividad POS"],
      ["pos_send_confirm_receipt", "Botón Enviar con confirmación en POS"]
    ],
    steps: [
      ["Lista", "pos_origin_cashier-lista", "Columnas Empleado y Origin Cashier en Órdenes",
       "En Punto de venta › Órdenes aparece la columna Origin Cashier (solo lectura, con avatar de empleado) inmediatamente después de Empleado. En Shop/0001–Shop/0003 y Shop/0005 cobró Carlos Demo mientras el origen se conserva en Ana Demo y Luis Demo.",
       "Las órdenes pagadas no permiten modificar Origin Cashier ni siquiera mediante escritura directa en ORM."],
      ["Orden", "pos_origin_cashier-orden", "Separación explícita en el formulario de la orden",
       "Al abrir Shop/0001 se muestran lado a lado Cajero (Carlos Demo) y Origin Cashier (Ana Demo) con tooltip de ayuda («Último empleado que pulsó Enviar en POS antes del cobro»).",
       "El campo tiene readonly=\"1\" y copy=False para evitar heredar atribuciones al duplicar registros."],
      ["Reporte", "pos_origin_cashier-reporte", "Agrupación Cashier origen en Análisis de órdenes",
       "En Punto de venta › Reportes › Órdenes (report.pos.order) el filtro de agrupación Cashier origen separa el volumen vendido entre Ana Demo y Luis Demo aunque otro cajero haya procesado el cobro.",
       "La vista lista del reporte también incorpora la columna Origin Cashier."]
    ],
    help: [
      ["Al pulsar Enviar sale «Selecciona un cajero antes de enviar la orden.»", "Verifica que el Punto de venta tenga habilitado module_pos_hr (Varias sesiones / empleados) y que el vendedor haya seleccionado su perfil antes de enviar."],
      ["No puedo cambiar Origin Cashier en una orden pagada", "Es una protección intencional: solo un reenvío explícito (origin_cashier_explicit_send) sobre un borrador abierto puede reemplazar al remitente original."],
      ["Error: El cajero origen no pertenece a la compañía", "El campo exige check_company=True. Selecciona un empleado asignado a la misma compañía de la sesión u orden POS."],
      ["¿Qué debo considerar al actualizar pos_abonos_cuenta_cliente?", "Cuando ambos módulos estén instalados en la misma base, actualízalos siempre juntos (-u pos_origin_cashier,pos_abonos_cuenta_cliente)."]
    ]
  },
  pos_vales_de_devolucion: {
    scope: "Emite vales de devolución con folio RV/YY/NNNNN, código criptográfico RV-XXXXXXXXXXXX y código de barras imprimible, permitiendo canjes parciales reutilizables con bloqueo transaccional en servidor.",
    labTitle: "Entorno de prueba · Odoo 17 · 15/15 pruebas + POS en vivo",
    lab: "Base limpia con point_of_sale y pos_vales_de_devolucion 17.0.1.0.16 en es_MX. Se configuraron 30 días de vigencia, el producto técnico Descuento vale de devolución y el método Vale de devolución. Se emitieron los vales reales RV/26/00002 ($ 800.00), RV/26/00003 ($ 950.00 con canje parcial previo de $ 350.00 → $ 600.00 disponibles) y RV/26/00004 ($ 520.00) directamente desde la interfaz del POS.",
    labExtra: "Suite tests/test_refund_voucher_security.py: 15/15 aprobadas (0 fallos, 0 errores; 17 con subpruebas) validando ACLs, aislamiento multi-compañía, códigos en minúsculas, rechazo de totales manipulados, idempotencia de reintentos y canjes parciales con redondeo de centavos.",
    relatedTitle: "Otros módulos de devolución y crédito en POS",
    related: [
      ["pos_ticketless_exchange", "Intercambios sin ticket POS"],
      ["pos_reemplazos_autorizados", "Reemplazos autorizados POS"]
    ],
    steps: [
      ["Ajustes", "pos_vales_de_devolucion-ajustes", "Vigencia, método de pago y producto de descuento",
       "En Punto de venta › Configuración › Ajustes se define el periodo de vigencia (30 días) y el producto técnico usado como línea negativa al canjear (Descuento vale de devolución). Además, debe marcarse un único método de pago por compañía como método de vale.",
       "El producto de descuento debe estar marcado como vendible y disponible en POS."],
      ["Canje", "pos_vales_de_devolucion-canje", "Validación y vista previa de saldo en POS",
       "Al pulsar Canjear vale se abre el modal con entrada manual/escáner y teclado numérico. Al validar RV-3CNETWAIAJ81 sobre una compra de $ 520.00, el servidor muestra Saldo disponible $ 800.00, Aplicar a esta compra $ 520.00 y Saldo después del canje $ 280.00 antes de pulsar Aplicar.",
       "Los cajeros no tienen acceso de lectura directa a la tabla de vales: solo validan códigos conocidos dentro de su compañía."],
      ["Ticket", "pos_vales_de_devolucion-ticket", "Emisión real con código de barras imprimible",
       "En una orden de devolución ($ -520.00), al pulsar Generar vale y validar se imprime el bloque VALE DE DEVOLUCIÓN con folio (RV/26/00004), código único (RV-9PJ56JH440B7), código de barras escaneable, monto, fechas y condiciones de uso.",
       "Cada orden de reembolso solo puede emitir un vale (restricción SQL y bloqueo advisory)."],
      ["Backend", "pos_vales_de_devolucion-backend", "Trazabilidad de origen y canjes parciales",
       "En Punto de venta › Órdenes › Vales de devolución el formulario de RV/26/00003 conserva estado Activo, Monto ($ 950.00), Saldo disponible ($ 600.00), Orden POS de origen (Shop/0002 REEMBOLSO), Orden POS de canje (Shop/0003) y la pestaña Canjes.",
       "Solo un Administrador de Punto de Venta puede usar Cancelar vale y únicamente si no ha sido canjeado."]
    ],
    help: [
      ["No permite guardar más de un método de vale de devolución", "Es una restricción por compañía (_check_single_refund_voucher_method_per_company). Debe existir exactamente un método marcado con is_pos_refund_voucher_method por empresa."],
      ["El canje falla pidiendo configurar un producto de descuento", "Ve a Punto de venta › Configuración › Ajustes › Producto de descuento para vales y elige un producto vendible y disponible en POS."],
      ["Un cajero intenta listar todos los vales en el backend", "Por seguridad ACL, los cajeros (group_pos_user) tienen acceso restringido de lectura a credenciales y únicamente pueden validar un código exacto desde el popup de POS."],
      ["¿Se puede canjear un vale en varias compras?", "Sí. El saldo se guarda en amount_used y available_amount, reutilizando el mismo código hasta llegar a $ 0.00 o vencer."]
    ]
  },
  pos_garantias_piezas: {
    scope: "Automatiza la emisión de garantías GAR/YYYY/NNNNN desde ventas POS, permite buscar por ticket/código de barras y gestionar reclamaciones REC/YYYY/NNNNN y reemplazos con nueva cobertura.",
    labTitle: "Entorno de prueba · Odoo 17 · 15/15 pruebas + POS en vivo",
    lab: "Base limpia con point_of_sale, product, mail y pos_garantias_piezas 17.0.3.2.6 en es_MX. Se configuraron Alternador reforzado 12V (90 días) y Batería AGM 650 CCA (180 días), generando GAR/2026/00001 (Vigente) y GAR/2026/00002 (Agotada) desde Shop/0001, más la reclamación REC/2026/00001 aprobada para reemplazo.",
    labExtra: "Suite tests/test_pos_warranty.py: 15/15 aprobadas (0 fallos, 0 errores; 17 con subpruebas) una vez creada una sesión POS reutilizable en la base. Cubre idempotencia, escaneo de ticket, bloqueo de borradores duplicados, validación de cantidad en reemplazo y limpieza por cron.",
    relatedTitle: "Otros módulos de postventa y control en POS",
    related: [
      ["pos_reemplazos_autorizados", "Reemplazos autorizados POS"],
      ["pos_vales_de_devolucion", "POS Vales de devolución"]
    ],
    steps: [
      ["Producto", "pos_garantias_piezas-producto", "Configuración de garantía por producto",
       "En la pestaña Información general del producto (Alternador reforzado 12V) activa Ofrece garantía y define Duración de garantía (días) (90 por defecto, siempre mayor que cero).",
       "El campo de días solo se muestra cuando Ofrece garantía está marcado."],
      ["Garantías", "pos_garantias_piezas-lista", "Lista de coberturas vigentes y agotadas",
       "Al validar la venta POS (Shop/0001), el módulo emite en Garantías de piezas › Garantías los folios GAR/2026/00001 (Vigente, 1.00 disponible) y GAR/2026/00002 (Agotada tras reclamar la única unidad).",
       "Cada fila muestra cliente, pieza, ticket original, fecha de venta, vencimiento y cantidad disponible."],
      ["Reclamación", "pos_garantias_piezas-reclamacion", "Seguimiento de estados en backend",
       "En Garantías de piezas › Reclamaciones el formulario REC/2026/00001 concentra el flujo Recibida → Aprobada → Reemplazada → Cerrada, con la falla reportada, pestañas Diagnóstico y Resolución y el botón Marcar reemplazada.",
       "El campo Ticket de reemplazo se vincula automáticamente al cobrar la orden de sustitución en POS."],
      ["POS", "pos_garantias_piezas-pos", "Búsqueda y preparación de reemplazo en vivo",
       "Desde el botón Garantías del POS, el modal Garantías en Punto de Venta encuentra los folios por código, ticket o cliente. Muestra GAR/2026/00002 con la alerta amarilla REC/2026/00001 · Aprobada y el botón verde Preparar reemplazo.",
       "Sobre GAR/2026/00001 (Vigente) ofrece el botón Registrar reclamación para abrir una nueva incidencia."]
    ],
    help: [
      ["No se crean garantías al vender un producto", "Verifica que la plantilla del producto tenga activada la casilla Ofrece garantía (warranty_enabled) y una duración mayor que cero."],
      ["Error al crear un segundo reemplazo desde el POS", "El servidor permite únicamente un borrador de reemplazo activo por reclamación (_ensure_warranty_draft_available) para evitar entregas duplicadas."],
      ["La suite de pruebas se salta al correrla en una base vacía", "tests/test_pos_warranty.py exige una sesión POS reutilizable en la base. Crea y abre una caja/sesión antes de ejecutar --test-tags=/pos_garantias_piezas."],
      ["¿Qué hace la acción planificada Garantías: limpieza por retención?", "Ejecuta _cron_cleanup_retention() diariamente: depura garantías vencidas después de un mes y reclamaciones reemplazadas después de un año."]
    ]
  },
  pos_apartados: {
    scope: "Administra apartados AP/YY/NNNNN en Punto de Venta sin crear clientes temporales en res.partner, con reserva automática de stock hacia Apartados, abonos parciales, entrega y cancelación con o sin reembolso.",
    labTitle: "Entorno de prueba · Odoo 17 · 6/6 pruebas + stock real",
    lab: "Base limpia con point_of_sale, stock, product, account, mail y pos_apartados 17.0.1.4.2 en es_MX. Se cargó inventario real (Existencias) y se crearon 3 apartados sin dar de alta clientes en res.partner: AP/26/00006 (Carlos Méndez Demo, $ 3,400 / $ 1,200 abonado, reserva Existencias→Apartados), AP/26/00007 (Luis Herrera Demo, pagado pendiente de entrega) y AP/26/00008 (Marta Ruiz Demo, $ 3,600 / $ 800 abonado).",
    labExtra: "Suite tests/test_pos_apartados.py: 6/6 aprobadas (0 fallos, 0 errores; 8 con subpruebas) validando teléfono de 10 dígitos, fecha límite, cancelación con y sin reembolso y límite de reembolso contra el neto pagado. Incluye además 3 pruebas QUnit JS.",
    relatedTitle: "Otros módulos de operación en POS",
    related: [
      ["pos_abonos_cuenta_cliente", "Abonos y préstamos en cuenta de cliente"],
      ["pos_encargos", "POS Encargos y pedidos"]
    ],
    steps: [
      ["Configuración", "pos_apartados-ajustes", "Ajustes por Punto de venta",
       "En Punto de venta › Configuración › Punto de venta (Mostrador Principal) activa Apartados y define Cliente genérico para apartados, Producto anticipo de apartado, Producto aplicación de anticipo, Ubicación de apartados y, opcionalmente, Ubicación devolución por cancelación.",
       "Los productos técnicos y la ubicación interna Apartados se crean automáticamente al instalar el módulo."],
      ["Crear", "pos_apartados-crear", "Modal Crear apartado en el POS",
       "Agrega los productos al carrito y pulsa Apartado. Captura Nombre del cliente (Ana López Demo), Telefono de 10 dígitos exactos (5551234567), Anticipo inicial (500) y Fecha limite (15/01/2027) sin crear un contacto nuevo en res.partner.",
       "El servidor y el JS normalizan y exigen exactamente 10 dígitos en el teléfono."],
      ["Buscar", "pos_apartados-buscar", "Directorio A–Z Apartados activos en POS",
       "Pulsa Buscar apartado para filtrar por folio, nombre, teléfono o letra inicial. Desde cada tarjeta puedes Abonar (AP/26/00006, open), Entregar (AP/26/00007, paid), Cancelar apartado o Cancelar y reembolsar.",
       "Al liquidar el saldo en POS aparece el popup para elegir entre entregar la mercancía o conservarla apartada."],
      ["Lista", "pos_apartados-lista", "Seguimiento en Punto de venta › Apartados",
       "La vista lista muestra el filtro Abiertos con folio, cliente, teléfono, fecha límite, Total, Abonado, Devuelto, Saldo pendiente y estado.",
       "Los cajeros (group_pos_user) pueden operar apartados; solo Administradores POS pueden eliminarlos."],
      ["Reserva", "pos_apartados-orden", "Formulario con movimiento real de inventario",
       "En AP/26/00006 se resumen los importes ($ 3,400.00 / $ 1,200.00 / $ 2,200.00) y las pestañas Productos, Abonos, Stock y Notas. La columna Movimiento de reserva confirma el traslado Existencias>Apartados.",
       "Al cancelar un apartado con reserva activa, el movimiento regresa el stock automáticamente a la ubicación configurada."],
      ["Existencias", "pos_apartados-existencias", "Stock descontado en Existencias y apartado aparte",
       "En Inventario › Operaciones › Ajustes de inventario (agrupado por Ubicación), Kit de suspensión reforzada bajó de 6.00 a 5.00 en WH/Existencias y refleja 1.00 en Apartados. Estéreo pantalla 7 pulgadas quedó en 4.00 tras la entrega, y Juego de faros LED H4 volvió completo a 10.00 tras la cancelación.",
       "La mercancía reservada deja de estar disponible en el mostrador principal sin perderse del inventario total."],
      ["Movimientos", "pos_apartados-movimientos", "Historial completo: reserva, entrega y cancelación",
       "En Inventario › Reportes › Historial de movimientos quedan trazados los tres escenarios reales en estado Hecho: reserva (WH/Existencias → Apartados), entrega al cliente (AP/26/00002 - entrega apartado: Apartados → Partners/Customers) y devolución por cancelación (AP/26/00003 - regreso apartado: Apartados → WH/Existencias).",
       "Cada movimiento queda ligado al folio del apartado (apartado_id) para auditoría."],
      ["Entrega", "pos_apartados-stock-tab", "Pestaña Stock del apartado entregado",
       "Al abrir un apartado en estado Entregado (AP/26/00002), la pestaña Stock muestra los dos movimientos encadenados: la entrada a Apartados al crear el apartado y la salida hacia Partners/Customers al entregarlo.",
       "Si el apartado se cancela, el segundo movimiento sustituye Partners/Customers por la ubicación de devolución configurada."]
    ],
    help: [
      ["Error al crear: el teléfono no es válido", "Tanto el backend (_check_customer_phone) como el POS exigen exactamente 10 dígitos numéricos."],
      ["¿Qué diferencia hay entre Cancelar apartado y Cancelar y reembolsar?", "Cancelar apartado cambia el estado a cancelado y libera el stock conservando los pagos registrados; Cancelar y reembolsar registra además la devolución (nunca mayor al neto abonado)."],
      ["No se reservó inventario al crear el apartado", "Comprueba que Reservar stock al crear apartado esté activo en pos.config, que exista stock disponible en la ubicación de origen y que el producto sea almacenable (type='product')."],
      ["No encuentro el menú de configuración en Ajustes generales", "Las opciones de pos_apartados viven dentro de la ficha de cada caja: Punto de venta › Configuración › Punto de venta."]
    ]
  },
  pos_encargos: {
    scope: "Gestiona encargos ENC/YYYY/NNNNN de piezas no catalogadas de punta a punta: alta multipieza en POS, compras y recepciones guiadas, etiquetas ZPL, Centro WhatsApp en Conversaciones y puente Node.js QR (Baileys) / Meta Cloud API.",
    labTitle: "Entorno de prueba · Odoo 17 · 31/31 pruebas + Puente QR",
    lab: "Base aislada enc_lab (Postgres compartido) con point_of_sale, purchase_stock, mail y pos_encargos 17.0.11.2.0 en es_MX. Se sembraron 4 folios cubriendo estados reales (ENC/2026/00035 Encargo, ENC/2026/00036 En compra con OC P00034, ENC/2026/00037 Recibido - Enterado con gaveta A-03 y log WhatsApp, y ENC/2026/00038 Parcial - Mensaje con alerta pendiente en Centro WhatsApp) y se validó la salida ZPL (^XA).",
    labExtra: "Suite tests/test_pos_encargos.py: 31/31 aprobadas (0 fallos, 0 errores; 33 con subpruebas) cubriendo pagos virtuales, multipieza, OC, recepciones completas/parciales/faltantes/incorrectas, etiquetas ZPL, Meta Cloud API con HMAC, webhook del puente QR con Bearer token y notificaciones de Centro WhatsApp.",
    relatedTitle: "Módulos relacionados en POS",
    related: [
      ["pos_apartados", "POS Apartados"],
      ["pos_vales_de_devolucion", "POS Vales de devolución"]
    ],
    steps: [
      ["Ajustes", "pos_encargos-ajustes", "Retiro vencido e integración WhatsApp",
       "En Punto de venta › Configuración › Ajustes se definen los Días para retiro vencido (90) y el Modo de envío WhatsApp: Manual (wa.me), Meta Cloud API oficial con botones o Automático vía Webhook (conectado a whatsapp-qr-bridge). Arriba a la derecha aparece el icono verde de WhatsApp con badge 1.",
       "En modo Meta Cloud API se habilita además validación HMAC X-Hub-Signature-256 sobre /pos_encargos/whatsapp/webhook."],
      ["Crear POS", "pos_encargos-pos-crear", "Modal multipieza Crear encargo",
       "Desde la caja POS pulsa Encargo para capturar Cliente, Teléfono (doble confirmación a 10 dígitos), Anticipo y cada pieza (Proveedor, Fecha esperada, Nombre, Código de producto, Cantidad, Modelo y Año opcional). Permite añadir varias piezas al mismo folio con + Agregar otra pieza.",
       "El botón Preparar anticipo crea la orden POS usando el producto técnico Pago de encargo."],
      ["Consultar POS", "pos_encargos-pos-buscar", "Búsqueda, filtros y acciones en vivo",
       "El modal Consultar encargos admite escaneo de código o búsqueda por folio, cliente, teléfono, pieza, código o gaveta. Los chips Listos, Seguimiento, Vencidos, Reembolso y En compra agrupan la operación con botones directos: Editar pedido, + Agregar pieza, Abonar al folio, Editar faltante, Cobrar pieza y Ya no la quiere.",
       "La ubicación física (Ubic.: B-12 / Ubic.: A-03) se muestra en cada tarjeta para entrega rápida."],
      ["Kanban", "pos_encargos-kanban", "Tablero guiado en Punto de venta › Encargos",
       "Las 4 tarjetas reflejan los estados operativos: ENC/2026/00035 (Encargo), ENC/2026/00036 (En compra), ENC/2026/00037 (Recibido - Enterado, A-03) y ENC/2026/00038 (Parcial - Mensaje, B-12 con 3 recibidas y 2 pendientes).",
       "El mismo tablero también está disponible dentro de Compras › Encargos e Inventario › Encargos."],
      ["Folio / ZPL", "pos_encargos-folio", "Formulario de folio y etiquetas térmicas ZPL",
       "En Folios de encargos, ENC/2026/00037 concentra importes (Abonado neto $ 400.00, Valor recibido $ 1,250.00, Saldo $ 850.00), las 5 pestañas (Piezas, Pagos, Entregas, Mensajes WhatsApp, Notas) y el botón Etiquetas ZPL.",
       "El reporte qweb-text genera 2 etiquetas 400×200 dots por copia: cliente/teléfono y fecha recibido/folio."],
      ["Compras", "pos_encargos-compra", "Vínculo con Pedidos de compra (OC)",
       "La orden P00034 en Compras incluye el botón Piezas de encargos para jalar líneas pendientes del proveedor, la pestaña Encargos y la columna Pieza de encargo (pos.encargo.line,41).",
       "Al cancelar la OC o desvincular una línea de otro proveedor, la pieza regresa automáticamente a estado pendiente."],
      ["Centro WA", "pos_encargos-whatsapp", "Bandeja Centro WhatsApp y systray en vivo",
       "En Conversaciones › Centro WhatsApp aparece la alerta roja Por atender de Marta Ruiz Demo (opción 0: Quiero hablar con un vendedor sobre las 2 piezas faltantes), junto a los botones Abrir chat, Atendido y Folio.",
       "El contador del icono verde superior se actualiza por bus en tiempo real al llegar o atender mensajes."],
      ["Puente QR", "pos_encargos-puente", "Arquitectura de whatsapp-qr-bridge (Baileys v7)",
       "El servicio Node.js opcional (puerto local 8078) expone GET / (panel QR dashboard.html), GET /status, POST /send, POST /test-send y POST /logout. Autentica las respuestas entrantes contra POST /pos_encargos/whatsapp/qr_reply mediante token Bearer, persiste menús en pending_menus.json, aplica cooldown de 5 min y gestiona los 4 menús interactivos: complete, partial, missing y wrong_item.",
       "Las credenciales locales (config.json y auth_info/) nunca se suben al repositorio."]
    ],
    help: [
      ["No llegan las respuestas del puente QR a Odoo", "Comprueba que config.json tenga el mismo Bearer token guardado en pos_encargos.whatsapp_api_token y que odooUrl apunte a /pos_encargos/whatsapp/qr_reply."],
      ["El puente no reenvía un menú al cliente", "Es intencional: MENU_RESEND_COOLDOWN_MS evita spam bloqueando reenvíos del mismo menú durante 5 minutos."],
      ["¿Qué ocurre si un cliente responde con 0?", "El puente y Meta Webhook registran outcome_context='talk_sales' con attention_state='pending', encendiendo el badge del icono verde en systray y priorizando la fila en Centro WhatsApp."],
      ["¿Se imprimen etiquetas ZPL para piezas faltantes?", "No. Al validar cada pieza, el asistente solo genera etiquetas ZPL para unidades efectivamente recibidas y omite automáticamente las faltantes."],
      ["¿Qué diferencia hay entre webhook_auto y meta_cloud_api?", "webhook_auto usa el puente Node.js QR (Baileys) con menús numerados; meta_cloud_api envía botones nativos directo a Meta Graph API validando firma HMAC X-Hub-Signature-256."],
      ["No aparece el botón Etiquetas ZPL ni los menús en Compras/Inventario", "Verifica que el usuario pertenezca a group_pos_user, purchase.group_purchase_user o stock.group_stock_user según corresponda."]
    ]
  },
  pos_abonos_cuenta_cliente: {
    scope: "Controla cuentas por cobrar del POS (con firma de conformidad), préstamos personales (PREST-xxxxx) con cuota acordada, abonos externos o de nómina y saldos a favor por devolución con protección concurrente en servidor.",
    labTitle: "Entorno de prueba · Odoo 17 · 22/24 Python + 5/5 Node",
    lab: "Base aislada ab_lab (Postgres compartido) con point_of_sale, pos_hr, account, pos_send_confirm_receipt, pos_origin_cashier, pos_vales_de_devolucion, pos_customer_signature y pos_abonos_cuenta_cliente 17.0.1.0.12 en es_MX. Se sembraron Efectivo, Cuenta de cliente, Vale de devolución, venta a cuenta Orden 00001-001-0001 ($ 2,400 / $ 900 abonado), préstamo PREST-00027 ($ 1,500 / abono nómina NOM-2026-W51 de $ 250) y saldo a favor por devolución de $ 500.",
    labExtra: "Node .mjs (tests/refund_order_cleanup.test.mjs): 5/5 aprobadas. Python: 11/12 en TestPosCustomerAccount (1 error de fixture por pos_reference vacío en _export_for_ui) y 11/12 en TestRefundCredit sobre clon limpio ab_rc_test (1 error de fixture en método de entrega de remanente). Se recuerda actualizar siempre junto con pos_origin_cashier.",
    relatedTitle: "Módulos acoplados e integraciones",
    related: [
      ["pos_origin_cashier", "Cajero de origen (acoplamiento obligatorio)"],
      ["pos_vales_de_devolucion", "Vales de devolución"],
      ["pos_customer_signature", "Firma de conformidad"],
      ["hr_pago_horas", "Nómina semanal (descuento de préstamos)"]
    ],
    steps: [
      ["Ajustes", "pos_abonos_cuenta_cliente-ajustes", "Habilitar abonos y método único de cuenta",
       "En Punto de venta › Configuración › Ajustes activa Abonos de cuenta de cliente en cada caja autorizada y vincula un único método de pago tipo pay_later marcado como is_customer_account_method por compañía (junto con Efectivo y Vale de devolución).",
       "La pantalla de ajustes muestra los métodos activos y el periodo de vales integrado."],
      ["Saldos", "pos_abonos_cuenta_cliente-lista", "Lista unificada de ventas POS y préstamos",
       "En Punto de venta › Saldos de cuenta de cliente (solo group_pos_manager tiene escritura) conviven los dos tipos de saldo: Préstamo (PREST-00027 · Ana Demo, $ 1,500 / cuota $ 250 / pendiente $ 1,250) y Piezas / Venta POS (Orden 00001-001-0001 · Taller Demo Norte, $ 2,400 / abonado $ 900 / pendiente $ 1,500).",
       "El filtro Pendientes se activa por defecto y permite agrupar por cliente, tipo, caja o compañía."],
      ["Préstamo", "pos_abonos_cuenta_cliente-cuenta", "Ficha de préstamo e historial de abonos",
       "Al abrir PREST-00027 se visualizan el concepto, importe cargado, abono acordado editable ($ 250.00) y la pestaña Abonos de solo lectura con la referencia externa NOM-2026-W51 (Nómina semanal, $ 250.00).",
       "Una vez que existen abonos registrados, los campos titular, tipo, compañía y moneda quedan protegidos contra cambios."],
      ["Saldos a favor", "pos_abonos_cuenta_cliente-saldos-favor", "Créditos por devolución auditables",
       "En Punto de venta › Saldos a favor por devolución se registran devoluciones confirmadas (Shop/0003 REEMBOLSO · $ 500.00 disponible) que se aplican a deudas antes de entregar efectivo o vale.",
       "La vista es de solo lectura (create/edit/delete desactivados) y el remanente se controla con payout_order_id."],
      ["Caja POS", "pos_abonos_cuenta_cliente-pos", "Pantalla Abonos pendientes y barra Saldos a favor",
       "Desde el menú superior del POS, el botón Abonos pendientes abre CustomerAccountScreen con tarjetas por cliente, badge Préstamo o Ticket, botón Ver historial, buscador y panel lateral con importe, cuota acordada, botón Registrar abono y pagos registrados. En la derecha de la barra aparece Saldos a favor para recuperar devoluciones.",
       "Si la venta a cuenta original tiene firma digital, se muestra también en el detalle al abrir la tarjeta."]
    ],
    help: [
      ["Error al actualizar solo pos_abonos_cuenta_cliente", "Acoplamiento obligatorio: actualiza siempre ambos módulos en la misma orden (-u pos_abonos_cuenta_cliente,pos_origin_cashier)."],
      ["Solo un método de pago puede marcarse como cuenta de cliente", "La validación _check_single_customer_account_method_per_company exige exactamente un método is_customer_account_method (tipo pay_later, sin diario) por compañía."],
      ["No deja cobrar un cargo a cuenta desde el POS", "Comprueba que la caja tenga activo Abonos de cuenta de cliente, haya un cliente seleccionado, el importe sea positivo y la orden cuente con firma de conformidad (pos_customer_signature)."],
      ["¿Los abonos inflan el reporte de ventas del POS?", "No. El modelo report.pos.order excluye explícitamente las líneas técnicas marcadas con is_customer_account_payment_line."],
      ["No aparecen los menús Saldos de cuenta de cliente ni Saldos a favor", "Ambos menús requieren el grupo point_of_sale.group_pos_manager. Los usuarios POS estándar tienen acceso de solo lectura desde la interfaz de caja."]
    ]
  },
  hr_zk_adms: {
    scope: "Integra relojes biométricos ZKTeco por protocolo ADMS Push (7 endpoints /iclock/*) hacia Asistencias de Odoo 17, con idempotencia, antirrebote, cola de comandos remotos, Panel de asistencias OWL en tiempo real y fechas legibles en español.",
    labTitle: "Entorno de prueba · Odoo 17 · 10/10 pruebas",
    lab: "Base aislada zk_lab (Postgres compartido) con hr, hr_attendance y hr_zk_adms 17.0.1.0.9 en es_MX. Se sembraron datos ficticios: reloj SN-DEMO-0001 (IP 192.0.2.50, en línea), comandos INFO y DATA QUERY USERINFO, 3 empleados vinculados (Ana Demo, Carlos Méndez Demo, Luis Herrera Demo), 1 usuario pendiente con nombre (Marta Ruiz Demo, PIN 104), 1 PIN sin nombre (105), 17 checadas (procesadas, sin vincular y rebote ignorado) y 8 asistencias.",
    labExtra: "Suite tests/test_zk_adms.py: 10/10 aprobadas (0 fallos, 0 errores; 12 con subpruebas) validando ADMS, idempotencia, antirrebote, comida preservada sin descontar, seguridad (IP spoof, CRLF en SN, comandos multilínea), selector RR. HH. y tarjetas del panel.",
    relatedTitle: "Módulos integrados en RR. HH.",
    related: [
      ["hr_pago_horas", "Nómina semanal por horas y retardos"]
    ],
    steps: [
      ["Panel OWL", "hr_zk_adms-panel", "Panel de asistencias en tiempo real",
       "En Asistencias › Panel de asistencias (acción cliente zk_attendance_dashboard) se muestran tarjetas por empleado/día con horas trabajadas grandes (05:58 hrs, 05:30 hrs), estado En turno / Completo, filtros Esta semana / Semana pasada / Todo y botón Tabla clásica.",
       "Se actualiza en vivo vía bus_service (canal hr_zk_adms.attendance) con sondeo de respaldo cada 15 segundos."],
      ["Checador", "hr_zk_adms-checador", "Ficha del dispositivo y comandos ADMS",
       "En Asistencias › ZKTeco Biométrico › Checadores se supervisa el SN (SN-DEMO-0001), IP permitida (192.0.2.50), zona horaria, heartbeat (15 s), umbral de desconexión y antirrebote (60 s). Arriba están los botones Reprocesar pendientes, Solicitar CHECK, Solicitar INFO, Descargar Usuarios y Resincronizar todo (Stamp=0).",
       "La pestaña Comandos ADMS registra el estado de cada orden (Enviado, Confirmado) y Diagnóstico ADMS conserva la última traza HTTP."],
      ["Usuarios", "hr_zk_adms-usuarios", "Directorio Usuarios en Reloj",
       "En Usuarios en Reloj aparecen los 5 PIN recibidos del equipo: 3 vinculados (101 Ana, 102 Carlos, 103 Luis) con acción Reprocesar, 1 pendiente con nombre (104 Marta Ruiz Demo) y 1 pendiente sin nombre (105).",
       "hr.group_hr_user tiene permiso de solo lectura sobre este modelo para vincular empleados sin administrar los checadores."],
      ["Empleado", "hr_zk_adms-empleado", "Vinculación filtrada en la ficha de empleado",
       "Dentro de Ajustes de RR. HH. › Asistencia/Punto de venta se muestra el campo Usuario en Checador (101 - Ana Demo) y el botón inteligente Checadas ZK (7) en la parte superior.",
       "El dominio del desplegable solo muestra usuarios pendientes de asignar con nombre no vacío, ocultando el PIN 105."],
      ["Checadas", "hr_zk_adms-checadas", "Bitácora auditable de eventos biométricos",
       "Checadas Biométricas muestra cada marcaje con hora local, método (Rostro / Huella), acción (Entrada, Salida, Sin acción), asistencia ligada y badge de estado: Procesado (verde), Empleado sin vincular (ámbar para PIN 104) y Rebote ignorado (gris para duplicados dentro del antirrebote).",
       "Permite reprocesar registros seleccionados desde el menú Acción."],
      ["Asistencias", "hr_zk_adms-asistencias", "Widget OWL de fecha y hora legible en español",
       "La tabla clásica de Asistencias aplica el widget zk_readable_datetime en Entrada y Salida (ej. Lunes 28 dic 2026, 8:02 am · 2:00 pm) y resalta en verde las jornadas abiertas en curso.",
       "No descuenta horas de comida automáticamente y conserva la duración real de la checada."]
    ],
    help: [
      ["El checador no aparece en Checadores", "Verifica que la ruta /iclock/cdata sea accesible desde la red del reloj, que el SN cumpla [A-Za-z0-9_.-]{1,64} y que hr_zk_adms.allow_auto_register no esté en '0'."],
      ["El reloj recibe respuesta 403 IP NOT ALLOWED", "Revisa el campo IP Permitida (allowed_ip) del checador; si se define, solo aceptará peticiones exactamente desde esas direcciones separadas por coma."],
      ["Un PIN no aparece en el desplegable del empleado", "Solo se listan usuarios sin empleado vinculado y cuyo nombre en el reloj no esté vacío. Asigna un nombre al PIN en el checador y ejecuta Descargar Usuarios."],
      ["¿Se duplican asistencias si pulso Resincronizar todo (Stamp=0)?", "No. La sincronización hacia hr.attendance es idempotente y el antirrebote (debounce_seconds) marca repeticiones cercanas como Rebote ignorado."],
      ["¿Qué endpoints expone el controlador ADMS?", "Expone 7 rutas: /iclock/cdata, /iclock/getrequest, /iclock/devicecmd, /iclock/registry, /iclock/push, /iclock/ping y /iclock/querydata (límite de 2 MB por petición)."]
    ]
  },
  hr_pago_horas: {
    scope: "Recorrido guiado desde el cierre semanal y el recibo con menú rápido ⋮ hasta el fondo común Panes, vacaciones LFT, aguinaldo y ambos tickets térmicos de 58 mm.",
    labTitle: "Entorno de prueba · Odoo 17 · 37 pruebas + 2 PDF 58 mm",
    lab: "Base aislada nom_lab con btree_gist, hr_zk_adms, pos_abonos_cuenta_cliente y hr_pago_horas 17.0.1.13.0 en es_MX. Se sembraron horario partido + domingo 6.00 h, escala de Panes, 3 empleados ficticios (Ana Demo, Carlos Méndez Demo Art. 76 y Luis Herrera Demo Art. 77), préstamo POS ($ 1,500 / cuota $ 250), 2 semanas completas (1 pagada y 1 borrador), corte del fondo común ($ 130.00 repartidos al centavo), aguinaldo 2026 y ambos PDFs térmicos de 58 mm.",
    labExtra: "Suites test_pago_horas.py (16), test_vacaciones_lft.py (14), test_panes_corte.py (4) y test_aguinaldo.py (3): 36/37 aprobadas en BD virgen (45 con subpruebas); test_07 confirmó la acción PDF tras establecer external_report_layout_id en la compañía.",
    relatedTitle: "Módulos integrados en la suite",
    related: [
      ["hr_zk_adms", "ZKTeco ADMS Asistencia Biométrica"],
      ["pos_abonos_cuenta_cliente", "Abonos y Préstamos en Cuenta de Cliente"]
    ],
    steps: [
      ["Semana", "hr_pago_horas-semana", "Hub central en Nómina › Nómina semanal",
       "Desde Semana Lun 21 dic – Dom 27 dic 2026 se ejecutan Cargar / Recalcular semana, Cargar abonos, Confirmar pagos y Tickets PDF (58 mm). El banner superior indica el corte aplicado (Panes Diciembre 2026) y la tabla resume horas (172:30), retardos, abonos POS ($ 250.00), bonos del fondo ($ 40.63 + $ 44.65 + $ 44.72 = $ 130.00) y neto por empleado.",
       "La pestaña Préstamos y Abonos permite ajustar cuotas antes de confirmar toda la semana."],
      ["Recibo", "hr_pago_horas-recibo", "Desglose cronológico Lun → Dom y pestañas",
       "El recibo NOM-2026-0055 de Ana Demo muestra tarifa ($ 100.00/h), regla de retardos, 59:30 h programadas/pagables (con domingo 8:30–14:00 redondeado a 6.00 h) y las 4 pestañas: Asistencia y Retardos, Préstamos y Piezas (Saldos), Otros bonos / deducciones y Observaciones.",
       "En Lun 21 dic (8:07 am – 2:00 pm) se aplican 7 min de retardo = $ 60.00 en amarillo Retardo."],
      ["Menú ⋮", "hr_pago_horas-menu-fila", "Acciones rápidas OWL por fila (dia_acciones_field)",
       "Al pulsar ⋮ en cualquier fila en borrador se despliegan las acciones inmediatas: Marcar festivo (todos / solo este empleado / solo este turno), Usar como vacaciones promedio, contrato o ½ día, Justificar retardo ($0) y Rango / nombre personalizado…",
       "Quitar un festivo nunca borra festivos globales; guarda una excepción exclusiva en ese recibo."],
      ["Retardos", "hr_pago_horas-panes-regla", "Reglas de Panes y horas pagables por día",
       "En Nómina › Configuración › Reglas de retardos se configura la tolerancia de salida temprana (5 min), tope de minutos extra, proyección de turnos en curso de hoy, la escala por minutos (0–3 tolerancia, 4 → $50, 5–9 → $60, …, ≥35 min → 1 hora o % del día) y la pestaña Horas pagables por día (domingo 6.00 h).",
       "Los segundos se truncan a minutos completos: 8:03:59 entra en tolerancia (3 min); 8:04:00 sanciona (4 min)."],
      ["Fondo Panes", "hr_pago_horas-panes-corte", "Corte mensual y reparto proporcional exacto",
       "En Panes (Fondo común) el corte Panes Diciembre 2026 acumula $ 130.00 sobre 171:11 horas reales cerradas (excluyendo redondeos de domingo, vacaciones y proyecciones) y reparte con método de resto mayor: Ana $ 44.72 (34.40%), Carlos $ 44.65 (34.35%) y Luis $ 40.63 (31.25%), sumando $ 130.00 exactos.",
       "Mientras ningún recibo haya sido pagado tras aplicarlo, el botón amarillo Revertir corte permite reabrirlo."],
      ["Vacaciones", "hr_pago_horas-vacaciones", "Vacaciones LFT (Art. 76 fijos y Art. 77 discontinuos)",
       "Reglas de vacaciones (LFT) vincula el tipo Vacaciones Pagadas (LFT), define corte automático (>1 año anual ene–dic · ≤1 año aniversario), prima vacacional (25.00%), 2 decimales exactos para Art. 77, plazos legales (6 y 18 meses) y la tabla oficial Art. 76 de 12 a 32 días.",
       "Si el empleado checa asistencia en un día con vacaciones aprobadas, el sistema devuelve el saldo automáticamente."],
      ["Aguinaldo", "hr_pago_horas-aguinaldo", "Cálculo anual Art. 87 LFT y tickets individuales",
       "Aguinaldo 2026 calcula 15.00 días (editable a 14) sobre 365 días base usando Horario contratado (hrs sem. ÷ 7) o Promedio Art. 89. Distingue fijos de año completo (Ana $ 12,750.00, Carlos $ 11,475.00) y proporcionales por días efectivos (Luis 12 días → $ 356.30), con botón Ticket PDF 58 mm por fila.",
       "Al confirmar pagado bloquea modificaciones históricas igual que los recibos semanales."],
      ["Tickets 58 mm", "hr_pago_horas-ticket", "Comprobantes PDF térmicos de Nómina y Aguinaldo",
       "Ambos reportes QWeb (58 × 200 mm) se imprimen sin bloque de firma: el ticket de nómina usa nomenclatura Panes (sin palabras 'multas/retardos'), omite filas Falta/Pendiente y detalla horas, Panes, abonos de préstamos con saldo restante ($ 1,250.00) y neto ($ 5,640.00); el de aguinaldo resume base diaria, días trabajados y total ($ 12,750.00).",
       "Compatibles con impresión térmica directa o por navegador en impresoras de 58 mm."]
    ],
    help: [
      ["Error al instalar por restricción hr_pago_empleado_no_overlap_paid", "Ejecuta CREATE EXTENSION IF NOT EXISTS btree_gist; en la base PostgreSQL antes de instalar o actualizar hr_pago_horas."],
      ["No imprime el PDF de 58 mm en una base nueva", "Configura primero el diseño de documentos de la compañía (Ajustes › Empresas › Configurar diseño del documento / external_report_layout_id)."],
      ["El domingo de 5.5 h no paga 6.00 h en nómina", "Añade una fila en Reglas de retardos › Horas pagables por día con Día = Domingo y Horas pagables = 6.00."],
      ["El reparto de Panes muestra menos horas que el recibo", "Es correcto: el fondo común usa únicamente horas reales trabajadas cerradas, excluyendo proyecciones, vacaciones, festivos y redondeos de nómina."],
      ["Un empleado checó en un día que tenía vacaciones aprobadas", "El módulo concilia automáticamente (_reconcile_worked_vacation_day): rechaza o divide la solicitud y devuelve el día (o medio día si hubo traslape real) al saldo."],
      ["Error al actualizar pos_abonos_cuenta_cliente junto con nómina", "Actualiza siempre pos_abonos_cuenta_cliente junto con pos_origin_cashier en el mismo comando (-u pos_abonos_cuenta_cliente,pos_origin_cashier)."]
    ]
  },
  website_mp4_media: {
    scope: "Añade subida y reutilización directa de videos MP4 locales dentro del diálogo nativo de medios de Odoo 17 Website, tanto para bloques de contenido como para fondos de sección en silencio y en bucle.",
    labTitle: "Entorno de prueba · Odoo 17 · 4 pruebas QUnit + capturas reales",
    lab: "Instalación limpia de Odoo 17 con website, web_editor y website_mp4_media 17.0.1.0.0. Capturas obtenidas subiendo jda-website-showcase.mp4 (987 kB, H.264/AAC) desde la pestaña Videos del MediaDialog en modo edición, tanto como video de contenido (desktop y móvil 390×844) como en fondo de sección.",
    labExtra: "Suite QUnit static/tests/local_video_tests.js (4 pruebas): validación estricta MP4, construcción de URL marcada (/web/content/<id>#website_local_video), inclusión de access_token para adjuntos privados y creación del wrapper HTML5 <video> con opciones booleanas.",
    relatedTitle: "Categorías relacionadas",
    related: [
      ["community_iot_box", "IoT Box Community"],
      ["sale_report_compact", "Reportes compactos de Ventas"]
    ],
    steps: [
      ["Biblioteca vacía", "website_mp4_media-vacia", "Pestaña Videos extendida en MediaDialog",
       "Al abrir Select a media › Videos aparecen dos modos: Upload MP4 (local) y External URL (YouTube/Vimeo). El panel izquierdo ofrece el botón Upload video para subir MP4 codificado en H.264 y el derecho muestra la vista previa y los 4 interruptores (Autoplay, Loop, Muted y Show controls).",
       "Sin archivos previos se muestra el estado vacío 'No MP4 videos yet' y el botón Add permanece deshabilitado hasta elegir un video."],
      ["Video subido", "website_mp4_media-subida", "Adjunto guardado y reutilizable en Odoo",
       "Tras subir jda-website-showcase.mp4 (987 kB), Odoo confirma 'File has been uploaded', añade la miniatura en Your MP4 videos y carga automáticamente la vista previa con duración y controles HTML5.",
       "Los adjuntos se guardan en ir.attachment (públicos o del registro actual, con access_token automático cuando no son públicos)."],
      ["Diálogo fondo", "website_mp4_media-fondo-dialog", "Selector de MP4 para fondos de sección",
       "Al elegir un video desde la opción Background › Video del editor, el mismo diálogo abre en modo fondo: oculta los 4 interruptores individuales y muestra el aviso 'Background videos play automatically, muted and in a loop.'",
       "Se garantiza compatibilidad con políticas de reproducción automática de navegadores modernos."],
      ["Fondo activo", "website_mp4_media-fondo", "Reproducción en silencio y bucle detrás del contenido",
       "Al confirmar con Add, backgroundVideo inserta un elemento <video class='o_bg_video_iframe o_website_local_bg_video'> con autoplay, loop, muted, playsinline y sin controles, ajustándose al 100 % del contenedor detrás de 'Catchy Headline'.",
       "En modo edición el selector we-videopicker recupera correctamente el atributo src local al reabrir."],
      ["Vista escritorio", "website_mp4_media-desktop", "Video MP4 insertado como contenido",
       "Como bloque de contenido, mediaVideo conserva la proporción responsiva (.media_iframe_video_size) y aplica las banderas elegidas en el diálogo (autoplay, loop, muted y controls) usando preload='metadata'.",
       "El marcado data-website-local-video='1' evita interferir con videos externos de YouTube o Vimeo."],
      ["Vista móvil", "website_mp4_media-mobile", "Reproducción HTML5 responsiva en 390×844",
       "En pantallas móviles el atributo playsInline = true permite reproducir el video dentro de la página sin forzar pantalla completa en iOS/Safari, manteniendo visibles los controles y la barra de progreso dentro del ancho del contenedor.",
       "La marca temporal, el botón de silencio y pantalla completa permanecen accesibles sin desbordar el layout."]
    ],
    help: [
      ["El video sube pero no se ve imagen (solo audio o pantalla negra)", "Recodifica el archivo en contenedor MP4 con video H.264 (avc1) y audio AAC para compatibilidad universal en navegadores."],
      ["Autoplay no inicia al visitar la página", "Los navegadores bloquean autoplay con sonido. Al marcar Autoplay en el diálogo el módulo activa Muted automáticamente; verifica que Muted siga activo."],
      ["¿Funciona en Odoo 18 o Odoo 19?", "Esta versión (17.0.1.0.0) apunta solo a Odoo 17.0 porque extiende @web_editor/components/media_dialog/*, options.registry.BackgroundVideo y publicWidget.registry.mediaVideo/backgroundVideo."],
      ["¿Qué ocurre con videos de YouTube o Vimeo existentes?", "El módulo solo intercepta URLs con la marca #website_local_video o data-website-local-video='1'; cualquier video externo delega en this._super(...arguments)."],
      ["Un archivo no se acepta al subir", "Solo se permiten archivos con MIME video/mp4 o extensión .mp4 cuando el navegador no envía tipo MIME."]
    ]
  },
  product_auto_sale_price: {
    scope: "Configura fórmulas automáticas de precio de venta (porcentaje, coeficiente o suma fija) en categorías y productos, con herencia dinámica real, sincronización de variantes y acción masiva con notificación.",
    labTitle: "Entorno de prueba · Odoo 17 · 7/7 pruebas OK",
    lab: "Base aislada pasp_lab (Odoo 17.0 + Postgres 16) con product y product_auto_sale_price 17.0.2.0.0. Se sembraron la categoría Componentes Demo (Porcentaje 25.00 %) y 4 productos ficticios: DEMO-01 heredando (costo $200 → $250), DEMO-02 con fórmula propia Suma fija +$120 (costo $400 → $520), DEMO-03 heredando (costo $80 → $100) y DEMO-04 manual.",
    labExtra: "Suite tests/test_auto_sale_price.py: 7/7 pruebas aprobadas (0 fallos, 0 errores; 9 con subpruebas) validando las 3 fórmulas, herencia dinámica en create()/onchange()/write(), propagación en product.product, validaciones, piso en 0.0, notificaciones y protección skip_auto_sale_price.",
    relatedTitle: "Módulos relacionados en Ventas",
    related: [
      ["minimum_pricelist_rule", "Regla de precio mínimo"],
      ["product_pricelist_brand_rule", "Reglas por marca"]
    ],
    steps: [
      ["Categoría", "product_auto_sale_price-categoria", "Regla por defecto en categoría",
       "En la ficha de Componentes Demo aparece el bloque a ancho completo Precio de venta automático con Activar cálculo automático por defecto, Tipo de fórmula (Porcentaje), Valor (25.00) y el botón Recalcular productos.",
       "Al cambiar el tipo o valor en la categoría, se recalculan automáticamente todos los productos que la heredan (sin sobrescribir los que tienen fórmula propia)."],
      ["Heredado", "product_auto_sale_price-producto-cat", "Herencia dinámica en producto",
       "En [DEMO-01] Sensor de Presión Demo (costo $ 200.00), Tipo de fórmula queda vacío (placeholder Heredar de categoría), el badge Origen de fórmula muestra Categoría en azul verdoso y Sales Price se calcula automáticamente en $ 250.00.",
       "Como no se copia la fórmula al producto, cualquier cambio futuro en Componentes Demo se propaga solo."],
      ["Propio", "product_auto_sale_price-producto-propio", "Sobreescritura con fórmula propia",
       "En [DEMO-02] Bomba Hidráulica Demo (costo $ 400.00) se eligió Suma fija = 120.00. El badge cambia a Producto y Sales Price pasa a $ 520.00, quedando protegido frente a cambios en la categoría.",
       "Debajo se muestra el botón Recalcular ahora para forzar el cálculo y confirmar con notificación."],
      ["Acción masiva", "product_auto_sale_price-lista", "Lista de productos y recálculo en bloque",
       "En la vista de lista se agrega la columna opcional Precio de venta automático y, al seleccionar registros, el menú Actions ofrece Recalcular precios de venta.",
       "Al ejecutarla se muestra una notificación con la cantidad de productos actualizados y sin cambios; también existen filtros rápidos en el buscador."]
    ],
    help: [
      ["El producto no hereda los cambios de la categoría", "Comprueba que el campo Tipo de fórmula del producto esté vacío (Origen = Categoría) y que Precio de venta automático esté marcado."],
      ["El precio no cambió al modificar el costo en una variante", "La sincronización desde product.product aplica a productos de una sola variante con Precio de venta automático activo."],
      ["Error al guardar coeficiente negativo o porcentaje < -100 %", "Es una validación preventiva (@api.constrains) para evitar precios inválidos o negativos."],
      ["¿Qué ocurre si una suma fija negativa deja el precio bajo cero?", "El cálculo aplica piso automático en 0.0 y redondea con la moneda del producto."]
    ]
  }
};

// Cada imagen pertenece al entorno de la versión elegida.
const iotSteps = [
  ["Panel", "panel", "Reconoce el panel de control",
   "Abre IoT Box Community → Dashboard con un usuario de Ajustes. Revisa las estaciones, los dispositivos y los trabajos pendientes. Para crear tu primera estación, pulsa New IoT Box.",
   "En esta demostración hay dos estaciones. Mostrador Centro está en línea y Almacén Norte sigue en borrador."],
  ["Estaciones", "boxes", "Crea una estación por equipo",
   "En IoT Boxes pulsa Nuevo. Escribe un nombre que identifique la ubicación, comprueba la compañía y guarda. Para continuar con el ejemplo, abre Mostrador Centro.",
   "La tarjeta debe aparecer en el tablero. Una estación en Draft todavía no ha comunicado su estado."],
  ["Conexión", "boxes-form", "Vincula el agente de la estación",
   "Configura el agente externo con la dirección de tu Odoo y el token de esta estación. Al guardar la caja se genera un token. Usa Generate token solo para sustituirlo y actualiza el agente si lo cambias. Inicia el agente y pulsa Test connection.",
   "Busca Online y una fecha reciente en Last Seen. Si no aparecen, revisa la URL y el token en el agente. Mantén el token en privado."],
  ["Dispositivos", "devices", "Asocia la impresora correcta",
   "Abre IoT Devices y revisa los dispositivos sincronizados antes de crear uno. Filtra por la estación. Si falta la impresora, pulsa Nuevo y elige la caja en IoT Box.",
   "La impresora del mostrador debe pertenecer a Mostrador Centro. Comprueba el nombre y la estación antes de abrir la ficha."],
  ["Impresora", "devices-form", "Configura y prueba una impresora de red",
   "Selecciona Ticket Printer, ESC/POS y Network. En Host y Port introduce la dirección y el puerto de tu impresora. Guarda, comprueba que la estación esté en línea y pulsa Print test page una vez.",
   "La dirección 192.0.2.10 y el puerto 9100 son datos del ejemplo. El botón crea un trabajo de prueba para la estación activa."],
  ["Cola", "jobs", "Comprueba el ticket en la cola",
   "En IoT Jobs localiza Test Ticket y abre el registro. Comprueba la estación, el dispositivo, el estado y el número de intentos. Si sigue pendiente, revisa que el agente consulte la cola antes de reenviar.",
   "Pending con cero intentos significa que el ticket está en cola. Para confirmar una impresión real, revisa el resultado del agente y el papel."]
];

function viewList(mod, esc) {
  const names={tree:"Lista",list:"Lista",form:"Formulario",search:"Búsqueda",kanban:"Kanban",pivot:"Tabla dinámica",extension:"Herencia"};
  const views=mod.views || [];
  const groups=[views.filter(v=>v.type!=="extension"),views.filter(v=>v.type==="extension")];
  return `<section id="vistas" class="doc-section"><h2>Vistas nuevas y modificadas</h2>
    ${!views.length ? "<p>El manifiesto no declara vistas de backend con modelo y arquitectura. Consulta los recursos de interfaz en la referencia técnica.</p>" : ""}
    ${groups.map((group,i)=>group.length?`<details class="view-group">
      <summary>${i?"Vistas heredadas":"Vistas nuevas"} (${group.length})</summary>
      ${group.map(v=>`<div><strong>${names[v.type]||esc(v.type)} · ${esc(v.model)}</strong><code>${esc(v.id)}</code>${v.parent?`<small>Hereda de ${esc(v.parent)}</small>`:""}</div>`).join("")}
    </details>`:"").join("")}
    </section>`;
}

// Límites relativos del control que se explica en cada captura.
const guideTargets = {
  panel:[2,20,96,16], boxes:[1,14,64,34], "boxes-form":[49,22,42,36],
  devices:[0,14,97,16], "devices-form":[42,6,18,8], jobs:[0,17,97,7],
  thermal:[49,21,32,19], "point_of_sale-settings":[17,40,30,45],
  printer:[2,33,27,19], test:[75,5,25,14], "pos-queue":[2,17,79,26],
  office:[50,54,29,11], "sale-settings":[16,36,32,32],
  quote:[20,13,16,7], sent:[75,5,25,14], "sale-queue":[2,43,76,7],
  "sale_report_compact-antes":[40,16,56,77],
  "sale_report_compact-despues":[40,16,56,77],
  "sale_report_compact-comparativa":[50,17,47,74],
  "sale_quotation_direct_pdf-antes":[1,13,37,6],
  "sale_quotation_direct_pdf-despues":[30,13,15,6],
  "sale_quotation_direct_pdf-confirmado":[1,13,38,6],
  "product_pricelist_brand_rule-antes":[14,47,26,25],
  "product_pricelist_brand_rule-regla":[14,74,36,6],
  "product_pricelist_brand_rule-lista":[2,37,42,6],
  "product_pricelist_brand_rule-venta":[2,48,96,13],
  "minimum_pricelist_rule-config":[2,36,94,24],
  "minimum_pricelist_rule-bloqueado":[0,57,37,7],
  "minimum_pricelist_rule-aplicado":[0,55,37,14],
  "account_payment_pos_ticket-asistente":[14,62,9,7],
  "account_payment_pos_ticket-pago":[1,13,10,6],
  "stock_receipt_review-compra":[2,54,18,7],
  "stock_receipt_review-compra-filtro":[2,54,95,20],
  "stock_receipt_review-recepcion":[2,52,50,17],
  "stock_receipt_review-recepcion-filtro":[2,52,95,16],
  "stock_receipt_purchase_price-recepcion":[46,50,9.5,21],
  "stock_receipt_purchase_price-manual":[45,45.5,41,16.5],
  "stock_receipt_purchase_price-entrega":[2,52,95,16],
  "purchase_supplier_uom-producto":[19,43,62,15],
  "purchase_supplier_uom-compra":[2,53,22,11],
  "purchase_supplier_uom-recepcion":[34,50,58,10],
  "purchase_supplier_uom-factura":[30,65,46,10],
  "purchase_order_line_excel_import-asistente":[20,32,54,34],
  "purchase_order_line_excel_import-faltante":[20,28,59,44],
  "purchase_order_line_excel_import-completado":[20,38,59,22],
  "purchase_order_line_excel_import-pedido":[2,56,95,16],
  "label_mass_print-asistente":[2,79,95,20],
  "label_mass_print-catalogo":[17,14,82,20],
  "label_mass_print-etiquetas":[33,14,34,83],
  "pos_inventario_inicial-ajustes":[14,41,72,46],
  "pos_inventario_inicial-rutas":[2,42,95,34],
  "pos_inventario_inicial-editor-mapa":[22,34,52,41],
  "pos_inventario_inicial-captura":[52,30,35,55],
  "pos_inventario_inicial-escaneo":[4,46,54,52],
  "pos_inventario_inicial-sesiones":[2,60,95,33],
  "pos_inventario_inicial-conteos":[44,15,55,29],
  "pos_inventario_inicial-tienda":[75,16,24,27],
  "pos_inventario_inicial-incidencias":[1,56,98,42],
  "pos_multiple_barcodes_search-producto":[51,68,46,28],
  "pos_multiple_barcodes_search-busqueda":[36,6,63,20],
  "pos_multiple_barcodes_search-agregado":[0,6,99,10],
  "pos_associated_service-producto":[2,48,40,16],
  "pos_associated_service-popup":[25,31,51,38],
  "pos_associated_service-carrito":[0,6,37,17],
  "pos_associated_product-producto":[2,45,42,20],
  "pos_associated_product-popup":[25,31,51,38],
  "pos_associated_product-carrito":[0,6,37,17],
  "pos_send_confirm_receipt-boton":[90,0,7,6],
  "pos_send_confirm_receipt-confirmar":[31,37,38,25],
  "pos_send_confirm_receipt-enviada":[31,37,38,25],
  "pos_send_confirm_receipt-ticket":[18,18,32,65],
  "pos_compact_receipt-antes":[12,21,20,74],
  "pos_compact_receipt-despues":[12,21,20,50],
  "pos_compact_receipt-comparativa":[42,21,20,74],
  "pos_quotation_receipt-ajustes":[51,41,30,31],
  "pos_quotation_receipt-boton":[86,0,11,7],
  "pos_quotation_receipt-hoja":[4,35,34,31],
  "pos_quotation_receipt-cola-iot":[2,18,96,6],
  "pos_package_sale-producto":[2,16,46,51],
  "pos_package_sale-ajustes":[51,55,36,17],
  "pos_package_sale-conversion":[24,29,52,40],
  "pos_package_sale-carrito":[0,6,37,23],
  "pos_package_sale-aviso-stock":[31,35,38,30],
  "pos_product_delta_sync-boton":[84,0,13,7],
  "pos_product_delta_sync-actualizado":[36,12,33,12],
  "pos_product_delta_sync-sin-cambios":[41,88,18,9],
  "pos_local_order_save-botones":[75,0,22,7],
  "pos_local_order_save-popup":[31,36,38,28],
  "pos_local_order_save-bloqueo":[31,37,38,25],
  "pos_local_order_save-backend":[1,18,97,6],
  "pos_ticketless_exchange-boton":[24,66,13,6],
  "pos_ticketless_exchange-modal":[32,3,36,94],
  "pos_ticketless_exchange-ticket":[73,65,25,17],
  "pos_ticketless_exchange-backend":[2,70,42,24],
  "pos_reemplazos_autorizados-pines":[1,14,13,6],
  "pos_reemplazos_autorizados-modal":[32,11,36,78],
  "pos_reemplazos_autorizados-ticket":[72,41,26,42],
  "pos_reemplazos_autorizados-bitacora":[1,18,96,6],
  "pos_customer_signature-pad":[31,16,38,68],
  "pos_customer_signature-ticket":[72,64,26,20],
  "pos_customer_signature-orden":[2,57,94,34],
  "pos_customer_signature-factura":[2,55,76,36],
  "pos_origin_cashier_dashboard-tablero":[2,30,96,20],
  "pos_origin_cashier_dashboard-tablas":[2,43,96,55],
  "pos_origin_cashier_dashboard-horas":[1,14,98,30],
  "pos_origin_cashier-lista":[67,13,21,32],
  "pos_origin_cashier-orden":[2,35,22,10],
  "pos_origin_cashier-reporte":[33,6,15,5.5],
  "pos_vales_de_devolucion-ajustes":[18,49,77,38],
  "pos_vales_de_devolucion-canje":[32,59,36,30],
  "pos_vales_de_devolucion-ticket":[71.5,40,26.8,42],
  "pos_vales_de_devolucion-backend":[2,34,74,41],
  "pos_garantias_piezas-producto":[2,48,22,14],
  "pos_garantias_piezas-lista":[0.5,13,99,16],
  "pos_garantias_piezas-reclamacion":[0.5,13,99,7],
  "pos_garantias_piezas-pos":[15,38,70,15],
  "pos_apartados-ajustes":[3,45,42,34],
  "pos_apartados-crear":[31,18,38,63],
  "pos_apartados-buscar":[21,20,58,46],
  "pos_apartados-lista":[0.5,13,99,16],
  "pos_apartados-orden":[2,61,96,12],
  "pos_apartados-existencias":[0.5,18,52,34],
  "pos_apartados-movimientos":[0.5,13,99,32],
  "pos_apartados-stock-tab":[2,61,96,16],
  "pos_encargos-ajustes":[18,41,66,30],
  "pos_encargos-pos-crear":[15,14,70,72],
  "pos_encargos-pos-buscar":[13,19,74,41],
  "pos_encargos-kanban":[0.5,13,99,30],
  "pos_encargos-folio":[0.5,13,99,7],
  "pos_encargos-compra":[0.5,13,99,58],
  "pos_encargos-whatsapp":[0.5,14,99,21],
  "pos_encargos-puente":[3,56,94,29],
  "pos_abonos_cuenta_cliente-ajustes":[51,53,44,10],
  "pos_abonos_cuenta_cliente-lista":[0.5,13,99,17],
  "pos_abonos_cuenta_cliente-cuenta":[2,72,96,17],
  "pos_abonos_cuenta_cliente-saldos-favor":[0.5,13,99,11],
  "pos_abonos_cuenta_cliente-pos":[71.5,14,28,62],
  "hr_zk_adms-panel":[1.5,41,97,39],
  "hr_zk_adms-checador":[0.5,13.5,99,6.5],
  "hr_zk_adms-usuarios":[0.5,13,99,32],
  "hr_zk_adms-empleado":[50,84,48,7],
  "hr_zk_adms-checadas":[0.5,13,99,31],
  "hr_zk_adms-asistencias":[22,13,52,49],
  "hr_pago_horas-semana":[0.5,74,99,25],
  "hr_pago_horas-recibo":[0.5,76,99,23],
  "hr_pago_horas-menu-fila":[74,55,23,33],
  "hr_pago_horas-panes-regla":[0.5,64,99,35],
  "hr_pago_horas-panes-corte":[0.5,72,99,27],
  "hr_pago_horas-vacaciones":[0.5,71,99,28],
  "hr_pago_horas-aguinaldo":[0.5,75,99,24],
  "hr_pago_horas-ticket":[15,13,70,83],
  "website_mp4_media-vacia":[18.4,21.5,36.3,8.0],
  "website_mp4_media-subida":[18.3,31.1,11.6,15.2],
  "website_mp4_media-fondo-dialog":[56.9,51.3,23.8,5.2],
  "website_mp4_media-fondo":[13.0,30.8,74.0,69.0],
  "website_mp4_media-desktop":[13.0,30.8,74.0,68.5],
  "website_mp4_media-mobile":[38.5,28.3,22.8,24.5],
  "product_auto_sale_price-categoria":[2.5,39.5,95,14.5],
  "product_auto_sale_price-producto-cat":[2.5,82.5,95,16.5],
  "product_auto_sale_price-producto-propio":[2.5,82.5,95,16.5],
  "product_auto_sale_price-lista":[54.8,30.0,15.4,4.2]
};

function installGuide(mod, release, esc) {
  const root=document.getElementById("manual");
  if (!root) return;
  const bridge=bridgeGuides[mod.slug];
  const illustrated=!!bridge || (mod.slug==="community_iot_box" && ["17","18","19"].includes(release));
  const steps=bridge?.steps || (illustrated?iotSteps:mod.usage_steps.map((s,i)=>[String(i+1),"", "Paso "+(i+1),s,""]));
  const key="jda-guide:"+mod.slug+":"+mod.version;
  let current=0;
  try {current=Math.min(steps.length-1,Math.max(0,parseInt(localStorage.getItem(key))||0));}catch{}
  root.classList.toggle("illustrated",illustrated);
  const arrow=`<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 12h16m-7-7 7 7-7 7"/></svg>`;
  root.innerHTML=`
    <div class="guide-title"><h2>${illustrated?"Manual visual":"Guía paso a paso"}</h2><span class="step-count"></span></div>
    ${bridge?`<p class="scope">${esc(bridge.scope)}</p>
      <details class="lab-note"><summary>${esc(bridge.labTitle || "Entorno de prueba · Odoo 17 · Datos ficticios")}</summary>
        <p>${esc(bridge.lab)} ${bridge.labExtra ? esc(bridge.labExtra) : 'Se usó <a href="#/modulo/community_iot_box/local">IoT Box 17.0.2.0.0</a> con un agente simulado. La prueba termina en la cola, sin salida física. Las capturas proceden de una instalación en inglés.'}</p>
      </details>`:illustrated?`<p class="scope">Desde el alta de una caja hasta el envío de un ticket a la cola. Necesitas acceso a Ajustes y un agente externo para conectar el equipo.</p>
      <details class="lab-note"><summary>Entorno de prueba · Odoo ${release} · Datos ficticios</summary>
      <p>Instalamos community_iot_box con base y web. El agente simulado envió el registro y la señal de actividad. Verificamos un ticket pendiente sin conectar una impresora física. Las operaciones de Ventas y Punto de Venta requieren integraciones adicionales.</p>
      <p>La importación de las traducciones del módulo falló en es_MX. Para estas capturas excluimos su carpeta i18n solo en el laboratorio. Los nombres de menús y campos pueden aparecer en inglés.</p></details>`:""}
    <div class="guide-stage" role="region" aria-label="Recorrido del módulo" aria-roledescription="carrusel">
      <div class="guide-nav" role="group" aria-label="Elegir paso">${steps.map(([name,file],i)=>`<button type="button" aria-label="Paso ${i+1} · ${esc(name)}">${illustrated?`<img alt="" width="1360" height="780" src="assets/guides/${release}-${file}.png">`:""}<span>${esc(name)}</span></button>`).join("")}</div>
      <div class="guide-content" aria-live="polite" aria-atomic="true"></div>
      <div class="guide-controls"><button type="button" class="prev-step">${arrow} Anterior</button><span class="reading-progress" aria-hidden="true"></span><button type="button" class="next-step"><span>Siguiente</span>${arrow}</button></div>
    </div>
    ${bridge?`<div class="guide-help"><h3>Si algo falla</h3>${bridge.help.map(([title,tip])=>`<details><summary>${esc(title)}</summary><p>${esc(tip)}</p></details>`).join("")}</div>`:""}
    ${illustrated?`<nav class="guide-related" aria-label="${esc(bridge?.relatedTitle || "Otros manuales de IoT")}"><strong>${esc(bridge?.relatedTitle || "Otros manuales de IoT")}</strong>
      ${(bridge?.related || [["community_iot_box","IoT Box"],["pos_community_iot","Punto de Venta"],["sale_community_iot_bridge","Ventas"]]).filter(([id])=>id!==mod.slug).map(([id,name])=>`<a href="#/modulo/${esc(id)}">${esc(name)}</a>`).join("")}
    </nav>`:""}
    <dialog class="guide-dialog" aria-label="Captura ampliada"><form method="dialog"><button type="button" class="back" aria-label="Captura anterior">${arrow}</button><strong aria-live="polite"></strong><button type="button" class="forward" aria-label="Captura siguiente">${arrow}</button><button class="close-guide">Cerrar</button></form><div><img alt=""></div></dialog>`;
  const find=s=>root.querySelector(s);
  const tabs=[...root.querySelectorAll(".guide-nav button")];
  const dialog=find("dialog");
  dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
  find("dialog img").onclick=e=>e.target.classList.toggle("zoomed");
  function modalImage(){
    const img=find("dialog img");
    img.src=find(".guide-shot img").src;
    img.alt=steps[current][0]+" en Odoo "+release;
    img.className="";
    img.parentElement.scrollTo(0,0);
    find("dialog strong").textContent=(current+1)+" / "+steps.length+" · "+steps[current][0];
  }
  function move(delta){show((current+delta+steps.length)%steps.length,true)}
  find(".back").onclick=()=>move(-1);
  find(".forward").onclick=()=>move(1);
  root.onkeydown=e=>{
    if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
      e.preventDefault();move(e.key==="ArrowRight"?1:-1);
      if(e.target.closest(".guide-nav"))tabs[current].focus({preventScroll:true});
    }
  };
  let start;
  root.addEventListener("touchstart",e=>{
    start=e.touches.length===1 && e.target.closest(".guide-shot, .guide-dialog img:not(.zoomed)")?e.touches[0]:null;
  },{passive:true});
  root.addEventListener("touchend",e=>{
    if(!start)return;
    const dx=e.changedTouches[0].clientX-start.clientX,dy=e.changedTouches[0].clientY-start.clientY;
    start=null;
    if(Math.abs(dx)>48 && Math.abs(dx)>Math.abs(dy)*1.6){e.preventDefault();move(dx<0?1:-1)}
  },{passive:false});
  function show(i,user=false){
    root.style.setProperty("--direction",i<current?"-18px":"18px");
    root.style.setProperty("--progress",((i+1)/steps.length*100)+"%");
    current=i;
    const [label,file,title,body,check]=steps[i];
    const target=guideTargets[file];
    const src=illustrated?`assets/guides/${release}-${file}.png`:"";
    tabs.forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));
    find(".step-count").textContent=`Paso ${i+1} de ${steps.length}`;
    find(".guide-content").innerHTML=`<div class="guide-frame">
      <div class="guide-caption"><h3>${esc(title)}</h3><p>${esc(body)}</p></div>
      ${illustrated?`<button class="guide-shot" aria-label="Ampliar captura de ${label}"><img width="1360" height="780" src="${src}" alt="${label} en Odoo ${release}">${target?`<i class="target" hidden style="left:${target[0]}%;top:${target[1]}%;width:${target[2]}%;height:${target[3]}%"></i>`:""}<span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6"/></svg> Ampliar</span></button>
       ${target?`<button type="button" class="locate" aria-pressed="false">Resaltar en la captura</button>`:""}
       <p class="guide-check"><strong>Qué comprobar</strong> ${esc(check)}</p>`:""}
    </div>`;
    markGuideTerms(find(".guide-caption p"));
    markTechnicalNames(find(".guide-caption p"));
    if(target)find(".locate").onclick=()=>{
      const marker=find(".target");
      marker.hidden=!marker.hidden;
      find(".locate").setAttribute("aria-pressed",String(!marker.hidden));
      find(".locate").textContent=marker.hidden?"Resaltar en la captura":"Quitar resaltado";
    };
    if(illustrated)find(".guide-shot").onclick=()=>{
      const img=find("dialog img");
      modalImage();
      dialog.showModal();
      const viewport=img.parentElement;
      if(target && !find(".target").hidden) {
        img.className="zoomed";
        viewport.scrollLeft=img.clientWidth*(target[0]+target[2]/2)/100-viewport.clientWidth/2;
        viewport.scrollTop=img.clientHeight*(target[1]+target[3]/2)/100-viewport.clientHeight/2;
      } else viewport.scrollTo(0,0);
    };
    find(".prev-step").disabled=i===0;
    if(dialog.open)modalImage();
    find(".next-step span").textContent=i===steps.length-1?"Volver al inicio":"Siguiente";
    if(user){
      try{localStorage.setItem(key,i)}catch{}
      const nav=find(".guide-nav");
      nav.scrollLeft=tabs[i].offsetLeft-(nav.clientWidth-tabs[i].offsetWidth)/2;
      const stage=find(".guide-stage");
      if(!dialog.open && stage.getBoundingClientRect().top<100)stage.scrollIntoView({block:"start"});
    }
  }
  tabs.forEach((b,i)=>b.onclick=()=>show(i,true));
  find(".prev-step").onclick=()=>show(Math.max(0,current-1),true);
  find(".next-step").onclick=()=>show((current+1)%steps.length,true);
  show(current);
  find(".guide-nav").scrollLeft=Math.max(0,tabs[current].offsetLeft-70);
  dialog.onclose=()=>{
    find(".guide-shot")?.focus({preventScroll:true});
  };
}
