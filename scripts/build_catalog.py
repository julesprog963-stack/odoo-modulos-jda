#!/usr/bin/env python3
"""Genera data/modules.json y data/modules.js para el portal estático de documentación Odoo 17 CE."""

from __future__ import annotations

import ast
import csv
import hashlib
import xml.etree.ElementTree as ET
import json
import pathlib
import re
from datetime import datetime, timezone
from typing import Any

ADDONS_ROOT = pathlib.Path(
    "/home/itadmin/Escritorio/Arsenio_Odoo17/dev-hp-20261209/custom-addons"
)
OUT_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"

AUTHOR = "Julio César Arias Gaytán · JDA Solutions"

CATEGORIES = [
    {
        "id": "rrhh",
        "name": "RR. HH. y Nómina",
        "description": "Nómina semanal para Odoo Community, control de retardos, vacaciones LFT y biometría ADMS.",
    },
    {
        "id": "pos",
        "name": "Punto de Venta",
        "description": "Extensiones operativas, crédito, garantías, devoluciones, sincronización delta y tickets en POS.",
    },
    {
        "id": "inventario",
        "name": "Inventario y Compras",
        "description": "Conteo físico ciego, etiquetas masivas, importación desde Excel, UoM por proveedor y recepciones.",
    },
    {
        "id": "ventas",
        "name": "Ventas y Facturación",
        "description": "Reglas de listas de precios, tickets de pago desde facturación y formatos compactos de cotización.",
    },
    {
        "id": "iot",
        "name": "IoT e Impresión",
        "description": "Gestión de IoT Boxes para Odoo Community y puentes de impresión para POS y Ventas.",
    },
    {
        "id": "web",
        "name": "Sitio Web",
        "description": "Multimedia, videos MP4 locales y mejoras visuales para el editor de Odoo Website.",
    },
]

# Módulos cuyo código fuente vive fuera de ADDONS_ROOT
MODULE_ROOT_OVERRIDES: dict[str, pathlib.Path] = {
    "website_mp4_media": pathlib.Path("/home/itadmin/Escritorio/odoo-website-mp4-media"),
    "product_auto_sale_price": pathlib.Path(__file__).resolve().parent.parent / "addons",
}

# Dependencias externas de terceros (no incluidas en este repositorio)
EXTERNAL_DEPENDS: dict[str, dict[str, str]] = {
    "product_brand_inventory": {
        "name": "Product Brand in Inventory",
        "author": "Cybrosys Techno Solutions",
        "license": "AGPL-3",
        "github_url": "https://github.com/CybroOdoo/CybroAddons/tree/17.0/product_brand_inventory",
        "apps_url": "https://apps.odoo.com/apps/modules/17.0/product_brand_inventory",
    },
    "pos_return_barcode": {
        "name": "POS Return Barcode",
        "author": "Cybrosys Techno Solutions",
        "license": "AGPL-3",
        "github_url": "https://github.com/CybroOdoo/CybroAddons/tree/17.0/pos_return_barcode",
        "apps_url": "https://apps.odoo.com/apps/modules/17.0/pos_return_barcode",
    },
    "product_multiple_barcodes": {
        "name": "Product Multiple Barcodes",
        "author": "VentorTech",
        "license": "LGPL-3",
        "github_url": "https://github.com/ventor-tech/merp/tree/17.0/product_multiple_barcodes",
        "apps_url": "https://apps.odoo.com/apps/modules/17.0/product_multiple_barcodes",
    },
}

# 37 módulos generales curados (excluye terceros/OCA, respaldos y módulos con marca/parches privados)
MODULE_PLAN: list[tuple[str, str, bool]] = [
    # RR. HH. y Nómina (2)
    ("hr_pago_horas", "rrhh", True),
    ("hr_zk_adms", "rrhh", True),
    # Punto de Venta (19)
    ("pos_abonos_cuenta_cliente", "pos", True),
    ("pos_encargos", "pos", True),
    ("pos_apartados", "pos", False),
    ("pos_garantias_piezas", "pos", False),
    ("pos_vales_de_devolucion", "pos", False),
    ("pos_origin_cashier", "pos", False),
    ("pos_origin_cashier_dashboard", "pos", False),
    ("pos_customer_signature", "pos", False),
    ("pos_reemplazos_autorizados", "pos", False),
    ("pos_ticketless_exchange", "pos", False),
    ("pos_local_order_save", "pos", False),
    ("pos_product_delta_sync", "pos", False),
    ("pos_package_sale", "pos", False),
    ("pos_quotation_receipt", "pos", False),
    ("pos_compact_receipt", "pos", False),
    ("pos_send_confirm_receipt", "pos", False),
    ("pos_associated_product", "pos", False),
    ("pos_associated_service", "pos", False),
    ("pos_multiple_barcodes_search", "pos", False),
    # Inventario y Compras (6)
    ("pos_inventario_inicial", "inventario", True),
    ("label_mass_print", "inventario", False),
    ("purchase_order_line_excel_import", "inventario", False),
    ("purchase_supplier_uom", "inventario", False),
    ("stock_receipt_purchase_price", "inventario", False),
    ("stock_receipt_review", "inventario", False),
    # Ventas y Facturación (6)
    ("account_payment_pos_ticket", "ventas", False),
    ("minimum_pricelist_rule", "ventas", False),
    ("product_auto_sale_price", "ventas", False),
    ("product_pricelist_brand_rule", "ventas", False),
    ("sale_quotation_direct_pdf", "ventas", False),
    ("sale_report_compact", "ventas", False),
    # IoT e Impresión (3)
    ("community_iot_box", "iot", True),
    ("pos_community_iot", "iot", False),
    ("sale_community_iot_bridge", "iot", False),
    # Sitio Web (1)
    ("website_mp4_media", "web", False),
]

# Contenido editorial curado y neutralizado en español
EDITORIAL: dict[str, dict[str, Any]] = {
    "hr_pago_horas": {
        "title": "Nómina Semanal por Horas y Retardos",
        "tagline": "Aplicación completa de nómina semanal para Odoo 17 Community (6,276 líneas): LFT Art. 76/77/87/89, retardos (Panes), fondo común, festivos, préstamos POS y tickets PDF de 58 mm.",
        "overview": [
            "Implementa una aplicación completa de nómina semanal para Odoo 17 Community (application=True, licencia LGPL-3, sin depender de Enterprise). Centraliza el ciclo semanal en hr.nomina.semana con desglose cronológico Lun → Dom, generación/recálculo masivo, pago anticipado con proyección de turnos en curso, detección de jornada corrida e integración nativa con hr_zk_adms, hr_holidays y pos_abonos_cuenta_cliente.",
            "Separa el horario contratado (horario_contratado_id) de las horas laborales estándar, soporta horarios temporales por fecha sin empalmes (hr.empleado.horario.vigencia), bonos/deducciones programados (5 frecuencias en hr.empleado.bono.programado) y reglas de horas pagables fijas por día (hr.retardo.dia.horas, ej. domingo 8:30–14:00 = 5.5 h reales pagadas a 6.00 h). En PostgreSQL blinda la operación concurrente mediante inmutabilidad de recibos pagados/cancelados y la restricción de exclusión btree_gist (hr_pago_empleado_no_overlap_paid).",
            "Incorpora escala configurable de retardos ('Panes', truncando a minutos completos), fondo común mensual (hr.panes.corte) repartido proporcionalmente solo sobre horas reales cerradas con redondeo de centavos por resto mayor y botón Revertir corte, vacaciones LFT (Art. 76 fijos y Art. 77 discontinuos con devolución automática si hay checada y prima vacacional 25%), días festivos con confirmación semanal, aguinaldo Art. 87, menú rápido OWL (⋮) por fila y tickets térmicos PDF de 58 mm (nómina y aguinaldo)."
        ],
        "highlights": [
            "Hub semanal (hr.nomina.semana) con recálculo masivo, confirmación en bloque, alertas post-pago y menú rápido OWL (⋮) por fila.",
            "Escala de retardos ('Panes') con tolerancia, monto fijo, descuento por hora o % del día, justificación manual y horas fijas por día (domingo 6.00 h).",
            "Fondo común mensual (hr.panes.corte) repartido al centavo por resto mayor únicamente sobre horas trabajadas reales cerradas, reversible antes del cobro.",
            "Vacaciones LFT (Art. 76 / Art. 77 con 2 decimales exactos, prima 25%, pago por contrato o promedio Art. 89 y devolución automática si asiste).",
            "Días festivos LFT automáticos o con asistente de confirmación semanal y excepciones por recibo sin alterar festivos globales.",
            "Descuento idempotente de préstamos y piezas de pos_abonos_cuenta_cliente validando titularidad, empresa y saldo en servidor.",
            "Aguinaldo Art. 87 (15 días editables) y dos reportes QWeb térmicos de 58 mm (nómina sin filas Falta ni firma, y aguinaldo)."
        ],
        "usage_steps": [
            "Habilitar la extensión PostgreSQL btree_gist (CREATE EXTENSION IF NOT EXISTS btree_gist;) e instalar hr_pago_horas junto con hr_zk_adms y pos_abonos_cuenta_cliente.",
            "Configurar en Nómina › Configuración las Reglas de retardos (escala y horas por día), Reglas de vacaciones (LFT), Días festivos (LFT) y Bonos programados.",
            "Asignar a cada empleado su tarifa por hora, horario contratado, fecha de ingreso, esquema LFT (Art. 76/77) y contacto de saldos si tiene préstamos POS.",
            "Abrir Nómina › Nómina semanal, pulsar Cargar / Recalcular semana y, cuando aplique, confirmar el modo de los días festivos de la semana.",
            "Usar el menú rápido (⋮) de cada fila del recibo para aplicar festivos, vacaciones (promedio, contrato o ½ día) o justificar retardos ($0).",
            "Cerrar el corte mensual en Panes (Fondo común), revisar Préstamos y Abonos, pulsar Confirmar pagos e imprimir los Tickets PDF (58 mm) o calcular Aguinaldo."
        ],
        "deploy_notes": "Requiere CREATE EXTENSION IF NOT EXISTS btree_gist en PostgreSQL y tener configurado external_report_layout_id antes de imprimir PDFs. Si actualizas pos_abonos_cuenta_cliente, hazlo junto con pos_origin_cashier.",
        "architecture": {
            "nodes": [
                {"id": "zk", "label": "Asistencias ADMS", "sub": "hr_zk_adms", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "vac", "label": "Vacaciones LFT", "sub": "hr.leave (Art.76/77)", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "pos", "label": "Préstamos POS", "sub": "pos.customer.account", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "hub", "label": "Nómina Semanal", "sub": "hr.nomina.semana", "col": 1, "row": 1, "tone": "primary"},
                {"id": "rec", "label": "Recibo + ⋮ OWL", "sub": "btree_gist / pagos", "col": 2, "row": 0, "tone": "teal"},
                {"id": "panes", "label": "Fondo Panes", "sub": "hr.panes.corte", "col": 2, "row": 2, "tone": "teal"},
                {"id": "pdf", "label": "Tickets 58 mm", "sub": "Nómina / Aguinaldo", "col": 3, "row": 1, "tone": "neutral"},
            ],
            "edges": [
                ["zk", "hub"], ["vac", "hub"], ["pos", "rec"],
                ["hub", "rec"], ["hub", "panes"], ["rec", "pdf"], ["panes", "pdf"]
            ]
        }
    },
    "hr_zk_adms": {
        "title": "ZKTeco ADMS Asistencia Biométrica",
        "tagline": "Recepción en tiempo real de checadas ZKTeco vía ADMS Push (7 endpoints /iclock/*), Panel de asistencias OWL y widget legible en español.",
        "overview": [
            "Conecta relojes biométricos ZKTeco compatibles con ADMS Push directamente a Odoo 17 sin agentes externos ni descargas USB. Expone 7 endpoints HTTP en controllers/iclock.py (/iclock/cdata, /iclock/getrequest, /iclock/devicecmd, /iclock/registry, /iclock/push, /iclock/ping y /iclock/querydata) con validación estricta de número de serie (_SN_PATTERN), límite de payload de 2 MB y lista blanca opcional de IP (allowed_ip).",
            "Procesa marcajes de forma idempotente hacia hr.attendance sin descontar automáticamente horas de comida, aplica antirrebote configurable (debounce_seconds = 60 s por defecto, marcando duplicados como Rebote ignorado) y protege la telemetría concurrente con bloqueo PostgreSQL no bloqueante (FOR UPDATE SKIP LOCKED). Soporta registro automático opcional (hr_zk_adms.allow_auto_register), cola de comandos remotos (CHECK, INFO, DATA QUERY USERINFO) y reinicio de stamps sin duplicar historial.",
            "Incluye dos mejoras de interfaz en OWL: el cliente Panel de asistencias (zk_attendance_dashboard) con tarjetas por día, horas destacadas, filtros Esta semana / Semana pasada / Todo y refresco en tiempo real vía bus_service (canal hr_zk_adms.attendance + sondeo cada 15 s); y el widget zk_readable_datetime para leer fechas en español (ej. Lunes 28 dic 2026, 8:02 am). Además, el selector Usuario en Checador en la ficha del empleado solo ofrece usuarios libres con nombre no vacío."
        ],
        "highlights": [
            "7 endpoints ADMS Push nativos (/iclock/cdata, getrequest, devicecmd, registry, push, ping, querydata) con control de SN, IP y 2 MB.",
            "Sincronización idempotente hacia hr.attendance sin restar comida, antirrebote configurable y recuperación de salidas pendientes.",
            "Panel de asistencias OWL en tiempo real (bus_service + polling 15 s) con horas diarias grandes y filtro semanal.",
            "Widget OWL zk_readable_datetime en español para listas de Asistencias y resaltado de salidas pendientes (zk_incomplete_checkout).",
            "Cola de comandos remotos (CHECK, INFO, DATA QUERY USERINFO, Stamp=0) y telemetría concurrente con FOR UPDATE SKIP LOCKED.",
            "ACLs mínimas: hr.group_hr_user tiene solo lectura sobre zk.device.user para vincular empleados sin administrar checadores."
        ],
        "usage_steps": [
            "Instalar hr_zk_adms (requiere hr y hr_attendance; licencia LGPL-3) y apuntar el servidor ADMS del reloj biométrico a /iclock/cdata.",
            "Verificar el equipo en Asistencias › ZKTeco Biométrico › Checadores (estado En línea, zona horaria, IP permitida y antirrebote).",
            "Encolar Descargar Usuarios (DATA QUERY USERINFO) y revisar los PIN en Usuarios en Reloj.",
            "Vincular cada empleado desde Ajustes de RR. HH. › Usuario en Checador (el desplegable excluye asignados y nombres vacíos).",
            "Supervisar marcajes en Checadas Biométricas y revisar jornadas en Panel de asistencias o Asistencias."
        ],
        "deploy_notes": "Las rutas /iclock/* deben ser accesibles desde la red del reloj biométrico. Para restringir el alta automática usa hr_zk_adms.allow_auto_register = 0 y el campo allowed_ip.",
        "architecture": {
            "nodes": [
                {"id": "dev", "label": "Reloj ZKTeco", "sub": "ADMS Push HTTP", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "ctrl", "label": "7 Endpoints", "sub": "/iclock/*", "col": 1, "row": 1, "tone": "primary"},
                {"id": "log", "label": "Bitácora Raw", "sub": "zk.attendance.log", "col": 2, "row": 0, "tone": "teal"},
                {"id": "map", "label": "Mapeo / Cmds", "sub": "zk.device.user/cmd", "col": 2, "row": 2, "tone": "neutral"},
                {"id": "att", "label": "Asistencias", "sub": "hr.attendance", "col": 3, "row": 0, "tone": "teal"},
                {"id": "ui", "label": "Panel OWL + Bus", "sub": "zk_readable_datetime", "col": 3, "row": 2, "tone": "neutral"},
            ],
            "edges": [
                ["dev", "ctrl"], ["ctrl", "log"], ["ctrl", "map"],
                ["log", "att"], ["map", "att"], ["att", "ui"]
            ]
        }
    },
    "pos_abonos_cuenta_cliente": {
        "title": "Abonos y Préstamos en Cuenta de Cliente",
        "tagline": "Control de saldos POS, préstamos con cuota acordada, abonos externos/nómina y saldos a favor por devolución en Punto de Venta.",
        "overview": [
            "Administra dos tipos de deuda sobre el modelo pos.customer.account: cargos de ventas POS (account_type='pos', ligados obligatoriamente a source_order_id y firma de conformidad vía pos_customer_signature) y préstamos personales o adelantos sin ticket de origen (account_type='loan', referencia automática PREST-00001 y cuota sugerida agreed_installment_amount).",
            "Cada abono registrado en pos.customer.account.payment cumple el SQL constraint payment_origin con tres orígenes mutuamente excluyentes: pago de caja POS (pos_payment_id), aplicación de saldo a favor por devolución (refund_credit_id + refund_request_key) o abono externo/nómina (manual_reference + manual_method_label). Además, report.pos.order excluye las líneas de servicio técnico (is_customer_account_payment_line) para no inflar las métricas de ventas.",
            "En la caja POS integra dos pantallas OWL: Abonos pendientes (CustomerAccountScreen, con búsqueda, filtro Ver historial y consulta de firma) y Abonar a saldo pendiente (RefundCreditScreen, más botón Saldos a favor en barra superior y comprobante RefundCreditReceipt). Toda operación bloquea registros con SELECT FOR UPDATE y pg_advisory_xact_lock para evitar sobreabonos o duplicados."
        ],
        "highlights": [
            "Doble tipo de saldo: ventas a cuenta POS (con firma obligatoria de pos_customer_signature) y préstamos (PREST-xxxxx) con abono acordado editable.",
            "Trazabilidad estricta mediante CHECK payment_origin: exactamente un origen por abono (POS, saldo a favor por devolución o nómina/externo).",
            "Saldos a favor por devolución (pos.customer.refund.credit) con bloqueo FOR UPDATE, validación contra el ticket original y entrega controlada del remanente.",
            "Exclusión automática de líneas de abono en report.pos.order y restricción multiempresa en los tres modelos.",
            "Un solo método de pago marcado como is_customer_account_method por compañía y acoplamiento directo con pos_origin_cashier y hr_pago_horas."
        ],
        "usage_steps": [
            "Instalar o actualizar pos_abonos_cuenta_cliente siempre junto con pos_origin_cashier (-u pos_abonos_cuenta_cliente,pos_origin_cashier).",
            "Configurar un único método de pago tipo pay_later marcado como cuenta de cliente y activar Abonos de cuenta de cliente en Punto de venta › Configuración › Ajustes.",
            "Consultar o crear préstamos en Punto de venta › Saldos de cuenta de cliente (solo gerentes de POS tienen escritura; usuarios POS leen).",
            "En caja POS abrir Abonos pendientes para cobrar abonos parciales/totales o revisar historial y firma; usar Abonar a saldo pendiente / Saldos a favor en devoluciones.",
            "Auditar saldos a favor pendientes y aplicaciones sin efectivo en Punto de venta › Saldos a favor por devolución."
        ],
        "deploy_notes": "Acoplamiento obligatorio: actualiza siempre pos_abonos_cuenta_cliente junto con pos_origin_cashier (-u pos_abonos_cuenta_cliente,pos_origin_cashier), nunca de forma aislada.",
        "architecture": {
            "nodes": [
                {"id": "pos", "label": "Caja POS", "sub": "Abonos pendientes", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "dev", "label": "Devolución", "sub": "refund.credit", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "nom", "label": "Nómina / Externo", "sub": "manual_reference", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "acc", "label": "Cuenta / Préstamo", "sub": "pos.customer.account", "col": 1, "row": 1, "tone": "primary"},
                {"id": "mov", "label": "Abonos (CHECK)", "sub": "payment_origin + lock", "col": 2, "row": 1, "tone": "teal"},
                {"id": "rep", "label": "Ticket / Reporte", "sub": "Sin inflar ventas", "col": 3, "row": 1, "tone": "neutral"},
            ],
            "edges": [
                ["pos", "acc"], ["dev", "mov"], ["nom", "mov"], ["acc", "mov"], ["mov", "rep"]
            ]
        }
    },
    "pos_encargos": {
        "title": "POS Encargos de Productos",
        "tagline": "Plataforma completa (10,929 líneas) de encargos de piezas no catalogadas: POS ↔ Compras ↔ Recepciones guiadas ↔ Etiquetas ZPL ↔ Centro WhatsApp en Conversaciones ↔ Puente Node.js QR (Baileys) y Meta Cloud API.",
        "overview": [
            "Resuelve de extremo a extremo el ciclo de piezas bajo pedido o no catalogadas desde el mostrador POS sin crear clientes temporales en res.partner. Desde la caja (botones Crear encargo y Consultar encargos) permite capturar múltiples piezas por folio (ENC/YYYY/NNNNN) con validación de teléfono a 10 dígitos, doble confirmación, proveedor (y sucursal si el proveedor tiene varias ubicaciones), código de producto, modelo/año y anticipo inicial.",
            "En backend enlaza directamente con Compras (purchase_stock) mediante el asistente Piezas de encargos en purchase.order y la vista Encargos por reencargar; soporta recepciones completas, parciales (ej. 3 de 5), faltantes y pieza incorrecta con devolución a proveedor, generando etiquetas térmicas dobles ZPL (400×200 dots: cliente/teléfono y fecha/folio) e imprimiendo/registrando ubicación de anaquel o gaveta (shelf_location). Un cron diario actualiza alertas de retiro vencido (90 días configurables).",
            "Incluye tres modos de integración con WhatsApp: Manual (enlace wa.me prellenado), Meta WhatsApp Cloud API oficial (/pos_encargos/whatsapp/webhook con validación HMAC X-Hub-Signature-256 y botones nativos) y Automático vía Webhook (webhook_auto) acoplado al puente Node.js whatsapp-qr-bridge (@whiskeysockets/baileys v7, puerto local 8078, panel dashboard.html, endpoints GET /, GET /status, POST /send, POST /test-send, POST /logout, autenticación Bearer hacia POST /pos_encargos/whatsapp/qr_reply y cooldown anti-spam de 5 min). Los clientes responden con dígitos (1/2/3/0) en 4 menús interactivos (complete, partial, missing, wrong_item); la opción 0 enciende el icono verde de systray y envía la conversación al Centro WhatsApp en Conversaciones."
        ],
        "highlights": [
            "Flujo POS completo: alta multipieza, herencia de datos de la línea previa, edición previa a compra o solo de faltantes, abonos al folio, entrega parcial/total y cancelación o devolución/vale (compatible con pos_vales_de_devolucion).",
            "Tablero Kanban guiado con 17 estados operativos (Encargo, En compra, Recibido, Recibido - Enterado, Parcial - Mensaje, Parcial - Reencargo, No llegó, Devolución, Entregado, Cancelado, etc.) y alertas de retiro vencido (90 días).",
            "Integración nativa con Compras e Inventario: asistente Piezas de encargos en OC, desvinculación segura entre proveedores, recepciones guiadas (completa/parcial/faltante/incorrecta) y devolución a proveedor.",
            "Generación de etiquetas térmicas ZPL dobles (400×200 dots) desde wizard o al validar cada pieza recibida, omitiendo faltantes.",
            "Centro WhatsApp integrado en Conversaciones + indicador global verde en systray con conteo en vivo y asistente de respuesta.",
            "Tres canales WhatsApp intercambiables: wa.me manual, Meta Cloud API oficial (botones nativos + firma X-Hub-Signature-256) y puente Node.js QR (whatsapp-qr-bridge con Baileys v7, 4 menús MENU_SPECS y token Bearer)."
        ],
        "usage_steps": [
            "Instala pos_encargos (depende de point_of_sale, purchase_stock y mail). Define los días de retiro vencido (90) y el modo de WhatsApp en Punto de venta › Configuración › Ajustes.",
            "En el POS usa Encargo para capturar cliente, teléfono confirmado, anticipo y piezas (admite multipieza). Usa Consultar encargo para buscar/escanear tickets, abonar, cobrar o gestionar faltantes.",
            "Desde Compras › Pedidos de compra usa Piezas de encargos para vincular líneas pendientes y procesar llegadas completas, parciales, faltantes o pieza incorrecta.",
            "Imprime etiquetas ZPL (anaquel/gaveta) y notifica al cliente por WhatsApp (manual wa.me, Meta Cloud API o puente Node.js whatsapp-qr-bridge).",
            "Atiende solicitudes «Hablar con vendedor» (opción 0) desde el icono verde del systray o Conversaciones › Centro WhatsApp."
        ],
        "deploy_notes": "El puente opcional whatsapp-qr-bridge (puerto 8078) usa config.json local con token Bearer; mantén credenciales y auth_info/ siempre fuera del repositorio.",
        "companions": [
            {
                "id": "whatsapp-qr-bridge",
                "name": "Puente WhatsApp QR",
                "slug": "whatsapp-qr-bridge",
                "version": "1.0.0",
                "license": "LGPL-3",
                "kind": "Servicio complemento",
                "stack": "Node.js · @whiskeysockets/baileys v7",
                "summary": "Portal local (puerto 8078) con vinculación QR, marca y logotipo configurables, 4 menús interactivos y webhook Bearer hacia pos_encargos.",
                "repo_url": "https://github.com/julesprog963-stack/whatsapp-qr-bridge",
                "zip_url": "https://github.com/julesprog963-stack/whatsapp-qr-bridge/releases/download/v1.0.0/whatsapp-qr-bridge.zip",
                "portal_image": "assets/guides/17-pos_encargos-bridge-portal.png",
                "diagram_image": "assets/guides/17-pos_encargos-puente.png",
                "overview": [
                    "Servicio Node.js ligero y opcional basado en @whiskeysockets/baileys v7 que enlaza pos_encargos (Odoo 17 Community) con WhatsApp Web mediante código QR, evitando exponer credenciales en el repositorio.",
                    "A diferencia de la versión interna original, la edición pública elimina cualquier marca fija: permite definir companyName y companyLogo (URL https://... o archivo local logo.png/svg/webp/jpg junto a index.mjs) desde config.json, reflejándolos automáticamente en el encabezado, título del navegador, sesión de WhatsApp y mensajes de prueba.",
                    "Mantiene la sesión en auth_info/, los menús activos en pending_menus.json y evita reenvíos repetidos con un cooldown anti-spam de 5 minutos (MENU_RESEND_COOLDOWN_MS)."
                ],
                "highlights": [
                    "Marca blanca por config.json: nombre de empresa (companyName) y logotipo (companyLogo) dinámicos sin tocar código.",
                    "Panel web local (GET /) con estado de conexión en vivo, código QR de vinculación, envío de prueba y tabla de actividad filtrable.",
                    "Autenticación Bearer compartida entre Odoo y el puente en POST /send y POST /pos_encargos/whatsapp/qr_reply.",
                    "4 menús interactivos (complete, partial, missing y wrong_item) con enrutamiento directo de la opción 0 al Centro WhatsApp.",
                    "Credenciales (config.json, auth_info/) y cola (pending_menus.json) excluidas del repo mediante .gitignore."
                ],
                "endpoints": [
                    ["GET", "/", "Panel web de vinculación QR y actividad (dashboard.html)"],
                    ["GET", "/status", "Estado Baileys, QR base64, logs recientes y datos de empresa"],
                    ["GET", "/company-logo", "Sirve el logotipo local configurado en companyLogo (si existe)"],
                    ["POST", "/send", "Envía notificación + menú numerado (requiere Authorization: Bearer)"],
                    ["POST", "/test-send", "Envía mensaje de prueba desde el panel a un teléfono de 10 dígitos"],
                    ["POST", "/logout", "Cierra sesión de WhatsApp y genera un nuevo código QR"]
                ],
                "menus": [
                    ["complete", "Pieza recibida completa", ["1 · Enterado, paso por ella (informed)", "0 · Hablar con vendedor (talk_sales)"]],
                    ["partial", "Llegada parcial (ej. 3 de 5)", ["1 · Reencargar faltante (partial_reorder)", "2 · Cerrar con lo recibido (partial_close)", "3 · Devolución / Vale (partial_refund)", "0 · Hablar con vendedor (talk_sales)"]],
                    ["missing", "No llegó con el proveedor", ["1 · Volver a encargar (missing_reorder)", "2 · Devolución / Vale (missing_refund)", "0 · Hablar con vendedor (talk_sales)"]],
                    ["wrong_item", "Pieza recibida incorrecta", ["1 · Reencargar correcta (missing_reorder)", "2 · Devolución / Vale (missing_refund)", "0 · Hablar con vendedor (talk_sales)"]]
                ],
                "config_example": "{\n  \"port\": 8078,\n  \"apiToken\": \"REEMPLAZA_CON_UN_TOKEN_SEGURO_IGUAL_AL_DE_ODOO\",\n  \"odooUrl\": \"http://127.0.0.1:8069/pos_encargos/whatsapp/qr_reply\",\n  \"companyName\": \"Mi Empresa\",\n  \"companyLogo\": \"./logo.png\"\n}",
                "install_cli": "git clone https://github.com/julesprog963-stack/whatsapp-qr-bridge.git\ncd whatsapp-qr-bridge\nnpm install\ncp config.example.json config.json\n# Edita apiToken, odooUrl, companyName y companyLogo\nnpm start",
                "architecture": {
                    "nodes": [
                        {"id": "odoo", "label": "Odoo 17 · pos_encargos", "sub": "webhook_auto · Bearer", "col": 0, "row": 1, "tone": "neutral"},
                        {"id": "srv", "label": "index.mjs (:8078)", "sub": "REST + pending_menus.json", "col": 1, "row": 1, "tone": "primary"},
                        {"id": "ui", "label": "Panel QR (dashboard)", "sub": "companyName · logo", "col": 2, "row": 0, "tone": "teal"},
                        {"id": "wa", "label": "WhatsApp (Baileys v7)", "sub": "4 menús · cooldown 5 min", "col": 2, "row": 2, "tone": "teal"}
                    ],
                    "edges": [["odoo", "srv"], ["srv", "ui"], ["srv", "wa"], ["wa", "srv"]]
                }
            }
        ],
        "architecture": {
            "nodes": [
                {"id": "pos", "label": "POS + Kanban", "sub": "Encargos / Consultar", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "buy", "label": "Compras + Recepción", "sub": "OC · parcial/faltante · ZPL", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "core", "label": "pos.encargo / line", "sub": "ENC/YYYY/NNNNN · 17 estados", "col": 1, "row": 1, "tone": "primary"},
                {"id": "wa", "label": "Centro WhatsApp", "sub": "Discuss + systray badge", "col": 2, "row": 0, "tone": "teal"},
                {"id": "br", "label": "Puente QR / Meta API", "sub": "Baileys :8078 · HMAC/Bearer", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pos", "core"], ["buy", "core"], ["core", "wa"], ["core", "br"], ["br", "wa"]]
        }
    },
    "pos_inventario_inicial": {
        "title": "Inventario Inicial Ciego",
        "tagline": "Suite completa de conteo físico ciego para Odoo 17: rutas compartidas, PIN individual y por compañía, editor de planos, tienda virtual y dashboards de incidencias.",
        "overview": [
            "Suite integral de inventario físico ciego sobre Inventario (stock, barcodes, bus) diseñada para arranques de almacén y conteos cíclicos auditables. Separa la operación en seis bloques integrados: configuración de seguridad y PIN (pos.inventory.settings), anaqueles y rutas obligatorias (pos.inventory.physical.location y pos.inventory.route), captura ciega guiada por ruta en OWL (inventory_client_action.js), vueltas compartidas multiusuario con reserva exclusiva (pos.inventory.route.run y route.stop), editor visual de planos y tienda virtual (warehouse_map.js), y dos dashboards independientes de incidencias (incident_dashboard.js).",
            "Durante la captura el conteo es estrictamente ciego: jamás expone existencias teóricas al inventariador ni en el cliente ni en la API de la tienda virtual mientras haya una tarea abierta. Soporta conteo por unidad o empaque (bodega y mostrador), identificación por PIN individual más PIN adicional de compañía con hash criptográfico (independiente para Inicial y Cíclico), reintentos idempotentes mediante request_key, conciliación automática de movimientos ocurridos durante el conteo y correcciones versionadas (Recontar el total o Sumar un hallazgo) con bitácora inmutable (pos.initial.inventory.event).",
            "El diseñador de planos (pos.inventory.map) admite lienzos de 250 a 3000 px, secciones rectangulares, obstáculos, textos libres, rotación, punto de entrada y 4 diseños de anaquel (boxes, metal, tires, helmets) con cálculo de rutas ortogonales que esquivan obstáculos. La tienda virtual permite buscar por nombre, referencia o código de barras y ubica cada hallazgo con marcador sobre el anaquel mostrando la instantánea del último conteo terminado. Los dashboards de incidencias separan Encargado de almacén y Administración de inventario con 7 tipos iniciales configurables, atención con nota obligatoria e historial auditable."
        ],
        "highlights": [
            "Conteo físico 100% ciego con acceso por PIN individual y PIN adicional opcional de compañía (hash) independiente para Inicial y Cíclico.",
            "Rutas planificadas obligatorias y vueltas compartidas: varios inventaristas toman el siguiente anaquel libre sin duplicar trabajo ni colisionar.",
            "Corrección versionada en el anaquel anterior (Volver a mi anaquel anterior), pausa/reanudación con reserva conservada e idempotencia por request_key.",
            "Conciliación automática de movimientos intermedios y bitácora inmutable con vistas separadas para Conteos y ajustes, No escaneados y Sin alta.",
            "Editor de planos interactivo con 4 diseños de anaquel (cajas, mostrador metálico, llantas, cascos), secciones, obstáculos, rotación y zoom.",
            "Tienda virtual con buscador, filtro por sección, giro/arrastre del plano y marcador sobre el anaquel (instantánea del último conteo terminado).",
            "App y submenú dedicados de Incidencias de inventario con 2 roles (Encargado de almacén y Administración), 7 tipos configurables y reapertura con motivo.",
            "Amplia cobertura de pruebas: 107 pruebas Python (0 failed, 0 errors; 3 MRP omitidas sin mrp) y 3 suites Node .cjs pasando al 100%."
        ],
        "usage_steps": [
            "Instala pos_inventario_inicial (depende de stock, barcodes y bus) y asigna los grupos: Usuario/Responsable de Inventario, Encargado de almacén y Administración de inventario.",
            "Configura en Inventario físico › Configuración › Ajustes de conteo la ubicación interna predeterminada, el tipo por defecto (Inicial o Cíclico) y los PIN adicionales de compañía.",
            "Da de alta los anaqueles (A1, A2, L1, C1, M1) en Configuración › Anaqueles, arma el recorrido en Rutas de inventariado y dibuja el almacén en Planos del almacén.",
            "Desde Inventario físico › Capturar conteo, el inventariador ingresa su PIN individual, elige Inicial o Cíclico y selecciona una ruta para recibir su primer anaquel y la ruta ortogonal guiada.",
            "Registra cantidades (bodega y mostrador), incidencias y productos sin alta; usa Terminar anaquel y continuar para avanzar dentro de la vuelta compartida hasta cerrar la sesión.",
            "Audita diferencias en Sesiones, Conteos y ajustes y Bitácora; explora ubicaciones desde Ver tienda virtual y atiende casos desde Incidencias de inventario."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo stock, barcodes y bus). Las 3 pruebas de exclusión de kits fantasma solo se ejecutan si mrp está instalado. Desde 17.0.2.0.42 se evita el uso de crypto.randomUUID() para permitir crear secciones y elementos del plano también por HTTP. Ejecuta 107 tests Python (131 con subtests, 0 fallos) y 3 suites Node .cjs (11/11 en rutas del plano).",
        "architecture": {
            "nodes": [
                {"id": "cfg", "label": "Ajustes / Anaqueles / Rutas", "sub": "PIN hash · pos.inventory.route", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "map", "label": "Editor de Planos", "sub": "4 diseños · secciones · A*", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "cap", "label": "Captura Ciega OWL", "sub": "inventory_client_action.js", "col": 1, "row": 1, "tone": "primary"},
                {"id": "run", "label": "Vueltas Compartidas", "sub": "route.run · bitácora inmutable", "col": 2, "row": 0, "tone": "teal"},
                {"id": "vst", "label": "Tienda Virtual", "sub": "Último conteo terminado", "col": 2, "row": 2, "tone": "teal"},
                {"id": "inc", "label": "Dashboards Incidencias", "sub": "Almacén / Administración", "col": 3, "row": 1, "tone": "neutral"}
            ],
            "edges": [
                ["cfg", "cap"], ["map", "cap"], ["map", "vst"],
                ["cap", "run"], ["run", "vst"], ["run", "inc"], ["cap", "inc"]
            ]
        }
    },
    "community_iot_box": {
        "title": "IoT Box Community",
        "apps_url": "https://apps.odoo.com/apps/modules/17.0/community_iot_box",
        "apps_downloads": 303,
        "tagline": "Gestión de IoT Boxes, dispositivos y cola de trabajos de impresión para Odoo 17 Community.",
        "overview": [
            "Ofrece una capa de integración de dispositivos e impresión silenciosa para Odoo 17 Community, permitiendo registrar estaciones IoT, monitorear su disponibilidad y encolar trabajos de impresión remota sin requerir la suscripción Enterprise de IoT.",
            "Expone una arquitectura extensible mediante puentes específicos para Punto de Venta (pos_community_iot) y Ventas (sale_community_iot_bridge), centralizando la configuración de impresoras, formatos y trazabilidad de cada trabajo enviado.",
            "Permite diagnosticar rápidamente trabajos fallidos, pendientes o completados desde el panel administrativo con registros de estado claros."
        ],
        "highlights": [
            "Registro centralizado de IoT Boxes y dispositivos conectados en Odoo 17 Community.",
            "Cola persistente de trabajos de impresión con estados y trazabilidad de errores.",
            "Arquitectura modular consumida por puentes de Punto de Venta y Ventas.",
            "Gestión de permisos y configuración por dispositivo desde backend."
        ],
        "usage_steps": [
            "Instalar community_iot_box en Odoo 17 Community.",
            "Dar de alta la estación IoT y registrar las impresoras o dispositivos disponibles.",
            "Instalar el puente correspondiente (pos_community_iot o sale_community_iot_bridge) según el flujo requerido.",
            "Enviar una prueba de impresión y supervisar el estado del trabajo en la cola."
        ],
        "architecture": {
            "nodes": [
                {"id": "pos", "label": "Puente POS", "sub": "pos_community_iot", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "sale", "label": "Puente Ventas", "sub": "sale_community_iot", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "hub", "label": "IoT Box Community", "sub": "Cola de trabajos", "col": 1, "row": 1, "tone": "primary"},
                {"id": "dev", "label": "Dispositivo IoT", "sub": "Estado / Reintento", "col": 2, "row": 1, "tone": "teal"},
                {"id": "prt", "label": "Impresora Red", "sub": "Térmica / Láser", "col": 3, "row": 1, "tone": "neutral"},
            ],
            "edges": [["pos", "hub"], ["sale", "hub"], ["hub", "dev"], ["dev", "prt"]]
        }
    },
    # Punto de Venta (17 adicionales)
    "pos_apartados": {
        "title": "POS Apartados",
        "tagline": "Gestión completa de apartados en Punto de Venta (AP/YY/NNNNN) con nombre y teléfono a 10 dígitos sin crear clientes temporales en res.partner, reserva real de stock hacia ubicación Apartados, abonos parciales, entrega y cancelación con o sin reembolso.",
        "overview": [
            "Permite crear, buscar, abonar, entregar y cancelar apartados directamente desde el Punto de Venta usando los tres botones añadidos al carrito (Apartado, Buscar apartado y Cancelar apartado) y cuatro modales OWL (ApartadoCreatePopup, ApartadoBrowserPopup con filtro alfabético A–Z, ApartadoPaymentPopup y ApartadoSettlementPopup para elegir entre liquidar y conservar o entregar).",
            "Registra customer_name y customer_phone (validado estrictamente a 10 dígitos en Python y JS) directamente en pos.apartado (folio secuencial AP/YY/NNNNN) sin contaminar la tabla res.partner; las órdenes POS generadas usan un único cliente genérico configurado en pos.config (apartado_generic_partner_id) junto con los productos técnicos creados automáticamente: Anticipo de apartado (línea positiva) y Aplicacion de anticipo de apartado (línea negativa al entregar).",
            "Cuando apartado_reserve_stock está activo en pos.config, reserva automáticamente la mercancía mediante movimientos internos de inventario (stock.move) desde Existencias hacia la ubicación interna Apartados (stock_location_apartados). Al entregar consume/libera el movimiento y al cancelar lo regresa a la ubicación de origen (o a apartado_cancel_return_location_id). Distingue entre Cancelar apartado (conserva pagos registrados) y Cancelar y reembolsar (valida que el reembolso no exceda el importe neto pagado)."
        ],
        "highlights": [
            "Cero clientes basura en res.partner: datos del cliente (nombre y teléfono de 10 dígitos) almacenados en el propio apartado AP/YY/NNNNN.",
            "Reserva real de inventario (stock.move) hacia la ubicación interna Apartados con devolución automática al cancelar y salida al entregar.",
            "Productos técnicos preconfigurados (Anticipo de apartado y Aplicacion de anticipo de apartado) sin impuestos para cuadre exacto en caja.",
            "Buscador A–Z en vivo en el POS con acciones directas: Abonar, Entregar, Cancelar apartado y Cancelar y reembolsar.",
            "Soporte para liquidar el saldo manteniendo la mercancía apartada o entregarla en el momento (ApartadoSettlementPopup).",
            "Historial completo en pos.apartado.payment, trazabilidad en chatter (mail) y prevención de sobrepagos o reembolsos mayores al neto abonado."
        ],
        "usage_steps": [
            "Instala pos_apartados (depende de point_of_sale, stock, product, account y mail). El módulo crea automáticamente los productos técnicos y la ubicación interna Apartados.",
            "En Punto de venta › Configuración › Punto de venta abre tu caja, activa Apartados y asigna el Cliente genérico para apartados (y la ubicación de devolución si deseas una distinta).",
            "En el POS agrega los productos al carrito, pulsa Apartado, captura nombre, teléfono a 10 dígitos, anticipo inicial y fecha límite.",
            "Usa Buscar apartado para registrar abonos posteriores, entregar cuando el saldo llegue a $ 0.00 o cancelar (con o sin reembolso).",
            "Supervisa saldos, fechas límite, abonos y movimientos de reserva desde Punto de venta › Apartados."
        ],
        "deploy_notes": "Sin dependencias de terceros (requiere point_of_sale, stock, product, account y mail). Licencia LGPL-3. Suite tests/test_pos_apartados.py: 6/6 pruebas aprobadas (8 con subpruebas) cubriendo validación de teléfono de 10 dígitos, rechazo de fecha límite inválida, cancelación con/sin reembolso y tope de reembolso contra el neto abonado. Incluye 3 pruebas QUnit JS en static/tests/pos_apartados_tests.js.",
        "architecture": {
            "nodes": [
                {"id": "cfg", "label": "pos.config + productos", "sub": "cliente genérico · servicios", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "pos", "label": "POS (3 botones / 4 modales)", "sub": "crear, A–Z, abonar, entregar", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "apt", "label": "pos.apartado / payment", "sub": "AP/YY/NNNNN · sin res.partner", "col": 1, "row": 1, "tone": "primary"},
                {"id": "stk", "label": "stock.move Apartados", "sub": "reserva, retorno o entrega", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["cfg", "apt"], ["pos", "apt"], ["apt", "stk"]]
        }
    },
    "pos_garantias_piezas": {
        "title": "POS Garantías de Productos",
        "tagline": "Ciclo completo de garantías en Punto de Venta: emisión automática GAR/YYYY/NNNNN al vender, reclamaciones REC/YYYY/NNNNN, búsqueda en POS por ticket/código de barras y reemplazo controlado que archiva la garantía anterior y abre una nueva cobertura.",
        "overview": [
            "Extiende product.template con los campos Ofrece garantía (warranty_enabled) y Duración de garantía (días) (warranty_duration_days, 90 por defecto, > 0). Al validar una orden POS con productos habilitados, create_from_pos_line() genera de forma idempotente el folio secuencial GAR/YYYY/NNNNN vinculado al ticket original, cliente y cantidad cubierta.",
            "En el POS añade el botón Garantías y tres modales OWL (WarrantySearchPopup, WarrantyClaimPopup y WarrantyProductPopup). Permite buscar por folio, ticket original, código de barras escaneado, producto o cliente; registrar reclamaciones (REC/YYYY/NNNNN, descripción opcional), aprobarlas para reemplazo (o rechazarlas) y preparar un único borrador de reemplazo por reclamación priorizando el producto original.",
            "Al cobrar el ticket de reemplazo en POS (_apply_warranty_replacement_from_paid_order), el servidor valida que la cantidad no haya sido alterada, archiva la garantía previa y crea una nueva cobertura si la pieza sustituta tiene garantía configurada. Incluye un cron diario de retención (_cron_cleanup_retention) que depura garantías vencidas tras un mes y reclamaciones reemplazadas tras un año."
        ],
        "highlights": [
            "Activación por producto (Ofrece garantía + días de vigencia) con validación > 0 en product.template.",
            "Generación idempotente de garantías GAR/YYYY/NNNNN y reclamaciones REC/YYYY/NNNNN con trazabilidad en chatter (mail).",
            "Búsqueda en vivo desde el POS por ticket, código de barras escaneado, folio, producto o cliente.",
            "Flujo de estados completo: Recibida → Aprobada (Reemplazo) / Rechazada → Reemplazada → Cerrada, con guardia contra borradores duplicados.",
            "El ticket de reemplazo pagado vincula la reclamación, archiva la garantía anterior y abre un nuevo periodo de cobertura si aplica.",
            "Reglas multi-compañía ir.rule, ACL separadas (cajero vs. administrador POS) y cron diario de limpieza por retención."
        ],
        "usage_steps": [
            "Instala pos_garantias_piezas (depende de point_of_sale, product y mail) y activa Ofrece garantía en cada producto elegible con su duración en días.",
            "Vende el producto en POS: al validarse el pago se genera automáticamente el registro GAR/YYYY/NNNNN en Garantías de piezas › Garantías.",
            "Para atender una falla, abre Garantías en el POS, busca el folio o escanea el ticket y pulsa Registrar reclamación (REC/YYYY/NNNNN).",
            "Aprueba la reclamación y pulsa Preparar reemplazo en el POS para generar y cobrar la orden de sustitución."
        ],
        "deploy_notes": "Sin dependencias de terceros (requiere point_of_sale, product y mail). Licencia LGPL-3. Incluye traducciones al español (es.po y es_419.po) y migración 17.0.3.2.0. Suite tests/test_pos_warranty.py: 15/15 pruebas aprobadas (17 con subpruebas; requiere una sesión POS reutilizable en la base para ejecutarse). Cron activo por defecto: Garantías: limpieza por retención (diario).",
        "architecture": {
            "nodes": [
                {"id": "prd", "label": "product.template", "sub": "warranty_enabled · días", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "pos", "label": "Modales POS (OWL)", "sub": "búsqueda, reclamo, reemplazo", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "gar", "label": "pos.warranty / claim", "sub": "GAR y REC · guardia borrador", "col": 1, "row": 1, "tone": "primary"},
                {"id": "rep", "label": "Reemplazo + Cron", "sub": "nueva cobertura · retención", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["prd", "gar"], ["pos", "gar"], ["gar", "rep"]]
        }
    },
    "pos_vales_de_devolucion": {
        "title": "POS Vales de Devolución",
        "tagline": "Emisión y canje parcial reutilizable de vales de devolución en POS (RV/YY/NNNNN, código criptográfico RV-XXXXXXXXXXXX con código de barras), protección transaccional en servidor y trazabilidad completa.",
        "overview": [
            "Permite emitir vales de devolución desde órdenes negativas en Punto de Venta usando un único método de pago marcado por compañía (is_pos_refund_voucher_method). Al validar el reembolso genera el folio secuencial RV/YY/NNNNN y un código aleatorio criptográfico de 12 caracteres (secrets.choice, prefijo RV-), imprimiendo el comprobante con código de barras en el ticket POS (RefundVoucherReceipt / OrderReceipt).",
            "Para canjear, añade el botón Canjear vale (modal VoucherRedeemPopup con teclado en pantalla). El servidor valida compañía, vigencia (default 30 días vía pos_vales_de_devolucion.validity_days) y saldo disponible, muestra la vista previa (Saldo disponible, Aplicar a esta compra y Saldo después del canje) y aplica una línea negativa usando el producto técnico configurado en pos_vales_de_devolucion.discount_product_id.",
            "Soporta canjes parciales reutilizando el mismo código hasta agotar el saldo (amount, amount_used, available_amount e historial redemption_order_ids). En servidor protege la emisión y el canje con pg_advisory_xact_lock, bloqueo de fila SELECT ... FOR UPDATE, verificación del total de venta antes de descuento contra manipulaciones y restricciones SQL de unicidad y monto positivo. La cancelación manual (action_cancel) está restringida a Administradores POS (group_pos_manager) y solo aplica a vales no canjeados."
        ],
        "highlights": [
            "Emisión en un clic desde devoluciones POS (Generar vale) con ticket y código de barras imprimible.",
            "Código criptográfico único RV-XXXXXXXXXXXX (secrets.choice) y folio RV/YY/NNNNN con vigencia configurable por compañía.",
            "Canje parcial o total en múltiples compras reutilizando el mismo vale hasta agotar el saldo disponible.",
            "Línea negativa automática usando producto técnico validado (disponible en POS y vendible).",
            "Seguridad en servidor: pg_advisory_xact_lock, SELECT ... FOR UPDATE, validación anti-alteración de totales y ACL de solo lectura para cajeros.",
            "Regla multi-compañía ir.rule, filtros de vencimiento y cancelación auditada (solo group_pos_manager)."
        ],
        "usage_steps": [
            "Instala pos_vales_de_devolucion (solo depende de point_of_sale) y marca exactamente un método de pago por compañía como método de vale de devolución.",
            "En Punto de venta › Configuración › Ajustes define los días de vigencia (ej. 30) y selecciona el producto de descuento para vales.",
            "En una devolución POS pulsa Pago › Generar vale y valida para emitir el ticket con código de barras.",
            "En compras posteriores pulsa Canjear vale, captura o escanea el código, pulsa Validar y confirma con Aplicar.",
            "Audita saldos, fechas de vencimiento e historial de canjes en Punto de venta › Órdenes › Vales de devolución."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo point_of_sale). Incluye traducciones al español (es.po y es_419.po) y migración 17.0.1.0.16.",
        "architecture": {
            "nodes": [
                {"id": "cfg", "label": "Ajustes + Método pago", "sub": "vigencia · producto desc.", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "pos", "label": "POS Emitir / Canjear", "sub": "VoucherRedeemPopup + ticket", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "srv", "label": "pos.refund.voucher", "sub": "advisory lock + FOR UPDATE", "col": 1, "row": 1, "tone": "primary"},
                {"id": "aud", "label": "Backend y Trazabilidad", "sub": "saldo, origen y Canjes", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["cfg", "srv"], ["pos", "srv"], ["srv", "aud"]]
        }
    },
    "pos_origin_cashier": {
        "title": "POS Cajero / Vendedor de Origen",
        "tagline": "Persiste el empleado (origin_cashier_id) que envió la orden desde POS antes del cobro, protegiéndolo ante re-sincronizaciones y cobros posteriores en otra caja, y lo expone en vistas y análisis de órdenes.",
        "overview": [
            "Agrega el campo readonly origin_cashier_id (Many2one a hr.employee, indexado, copy=False, check_company=True) en pos.order y report.pos.order para distinguir quién originó y envió la venta (Origin Cashier) de quién terminó cobrándola (Cajero / employee_id).",
            "En el frontend POS intercepta SendButton._saveCurrentOrderForLater() mediante un WeakSet (explicitSends) fuera del estado reactivo de la orden. Solo al pulsar explícitamente Enviar se captura el empleado activo como origin_cashier_id / origin_cashier_name y se exige que exista un cajero seleccionado (module_pos_hr). Si el envío falla, revierte los valores previos.",
            "En servidor (_process_order y write()) valida existencia y pertenencia a la misma compañía de la sesión u orden, normaliza payloads many2one y bloquea cambios sobre órdenes cerradas (paid, done, invoiced, cancel) o borradores ya sincronizados que no vengan con el contexto origin_cashier_explicit_send=True. También incluye _export_for_ui con origin_cashier_name para conservar el nombre aunque el empleado ya no esté cargado en la caja."
        ],
        "highlights": [
            "Separación exacta entre Cajero que cobra (employee_id) y vendedor que envió la orden (origin_cashier_id).",
            "Permiso de reasignación explícita controlado con WeakSet en JS y contexto origin_cashier_explicit_send únicamente en borradores abiertos.",
            "Bloqueo estricto en servidor para órdenes pagadas, cerradas, facturadas, canceladas y lotes mixtos (preserva el origen previo).",
            "Validación multi-compañía y normalización de payloads many2one con errores ValidationError descriptivos.",
            "Columna y avatar many2one_avatar_employee en lista y formulario de Órdenes POS, más agrupación Cashier origen en Órdenes y Análisis de órdenes (report.pos.order).",
            "Base de atribución requerida por pos_origin_cashier_dashboard y compatible con pos_abonos_cuenta_cliente."
        ],
        "usage_steps": [
            "Instala pos_origin_cashier (depende de point_of_sale, pos_hr y pos_send_confirm_receipt). Si usas pos_abonos_cuenta_cliente, actualiza ambos módulos juntos.",
            "Habilita varios empleados en el Punto de venta (module_pos_hr) y haz que el vendedor seleccione su perfil antes de pulsar Enviar.",
            "Cuando otro cajero recupere y cobre el ticket en caja, revisa Punto de venta › Órdenes para verificar que Cajero y Origin Cashier queden separados.",
            "Usa Punto de venta › Reportes › Órdenes y el filtro de agrupación Cashier origen para analizar ventas por vendedor original."
        ],
        "deploy_notes": "Si pos_abonos_cuenta_cliente está instalado en la misma base, actualiza siempre ambos módulos juntos (-u pos_origin_cashier,pos_abonos_cuenta_cliente).",
        "architecture": {
            "nodes": [
                {"id": "send", "label": "Botón Enviar (POS)", "sub": "WeakSet explicitSends", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "srv", "label": "pos.order._process_order", "sub": "lock en write() + company", "col": 1, "row": 1, "tone": "primary"},
                {"id": "views", "label": "Órdenes POS (lista/form)", "sub": "employee_id vs origin", "col": 2, "row": 0, "tone": "teal"},
                {"id": "rep", "label": "report.pos.order", "sub": "agrupación Cashier origen", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["send", "srv"], ["srv", "views"], ["srv", "rep"]]
        }
    },
    "pos_origin_cashier_dashboard": {
        "title": "Dashboard de Productividad POS",
        "tagline": "Tablero OWL de ventas, tickets y productividad por vendedor de origen en Punto de Venta, con horas declaradas opcionales, estimación automática por bloques de actividad POS y deducción de devoluciones al vendedor original.",
        "overview": [
            "Explota la atribución registrada por pos_origin_cashier mediante la acción cliente OWL pos_origin_cashier_dashboard.Dashboard (Punto de venta › Reportes › Rendimiento de ventas). Incluye filtros persistidos en sessionStorage (Desde, Hasta, Sucursal, Vendedor y Restablecer), 6 tarjetas KPI con variación porcentual respecto al periodo anterior equivalente, aviso para órdenes sin vendedor asignado y acceso rápido al registro de horas.",
            "Para medir la productividad (Venta neta/hora y Clientes atendidos/hora) prioriza las horas declaradas en pos.cashier.daily.hours (0–24 h, único por empleado, sucursal y fecha). Cuando un vendedor no tiene horas capturadas en un día, estima el tiempo activo a partir de bloques de ventas reales: agrupa ventas con pausas de hasta 30 min (ACTIVITY_GAP_MINUTES=30), agrega 5 min antes (LEAD=5) y 10 min después (TRAIL=10), y aplica un piso mínimo de 15 min por bloque (MIN_BLOCK=15), etiquetando el cálculo como Horas declaradas, Actividad POS por intervalos o mixto.",
            "Las devoluciones se rastrean desde la línea original (refunded_orderline_id.order_id.origin_cashier_id) y se descuentan siempre al vendedor original —nunca al cajero que procesó el reembolso—, además de excluirse del conteo de clientes atendidos. Al hacer clic en un vendedor del ranking (top 8), se abre el desglose de órdenes en pos.order."
        ],
        "highlights": [
            "6 KPIs con comparativa automática vs. periodo anterior: Ventas brutas, Ventas netas, Dinero cobrado, Tickets, Venta neta/hora y Clientes atendidos/hora.",
            "Gráfica SVG interactiva de Ventas netas por hora (00–23 h) y ranking de Vendedores (top 8) con drill-down a pos.order.",
            "Modelo pos.cashier.daily.hours con vistas lista editable (float_time y suma), formulario, búsqueda y tabla dinámica (pivot) restringido a group_pos_manager.",
            "Respaldo automático por intervalos de actividad POS (pausa máx. 30 min, +5 min antes, +10 min después, mínimo 15 min por bloque).",
            "Devoluciones descontadas al vendedor de origen sin inflar el conteo de clientes atendidos.",
            "Filtros persistidos por sesión y regla multi-compañía ir.rule sobre horas declaradas."
        ],
        "usage_steps": [
            "Instala pos_origin_cashier_dashboard (depende de point_of_sale, pos_hr y pos_origin_cashier).",
            "Abre Punto de venta › Reportes › Rendimiento de ventas para consultar KPIs, gráfica horaria, ranking y tablas de productividad y devoluciones.",
            "Opcionalmente captura turnos reales desde el botón Capturar horas o en Reportes › Horas declaradas (requiere Administrador de Punto de Venta).",
            "Haz clic en un vendedor del ranking o en los filtros de fecha/sucursal para auditar periodos y órdenes específicas."
        ],
        "deploy_notes": "Sin dependencias de terceros (requiere point_of_sale, pos_hr y pos_origin_cashier). El tablero está disponible para usuarios POS (group_pos_user) y la captura/edición de Horas declaradas para administradores POS (group_pos_manager). Incluye suite tests/test_dashboard.py con 6/6 pruebas aprobadas (8 con subpruebas).",
        "architecture": {
            "nodes": [
                {"id": "ord", "label": "pos.order + reembolsos", "sub": "origin_cashier_id", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "hrs", "label": "pos.cashier.daily.hours", "sub": "manual 0–24 h (opcional)", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "eng", "label": "Motor de métricas", "sub": "30/5/10/15 min · reembolsos", "col": 1, "row": 1, "tone": "primary"},
                {"id": "owl", "label": "Tablero OWL + Pivot", "sub": "KPIs, SVG 24 h y ranking", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["ord", "eng"], ["hrs", "eng"], ["eng", "owl"]]
        }
    },
    "pos_customer_signature": {
        "title": "Firma de Cliente en POS",
        "tagline": "Captura digital de firma de conformidad en canvas táctil/mouse al cobrar con métodos pay_later o «Cuenta de cliente», propagándola al ticket POS, la orden backend, la factura y su PDF.",
        "overview": [
            "Intercepta automáticamente PaymentScreen._isOrderValid() cuando alguna línea de pago corresponde a un método de tipo pay_later (sin diario asignado) o cuyo nombre contiene «cuenta de cliente» —no requiere casillas de activación manual—. Si la orden aún no tiene firma, abre el modal CustomerSignaturePopup con campo de nombre precargado del cliente y un lienzo HTML5 (<canvas> sensible a devicePixelRatio, soporte mouse y táctil, trazo #111827 de 3 px).",
            "El botón Insertar firma permanece deshabilitado hasta trazar al menos una línea, y el modal incluye Reintentar (limpiar) y Cancelar. Si el cajero cancela sin firmar, la validación se bloquea con el aviso Firma requerida. Al retirar el método de crédito de la orden, la firma temporal se limpia automáticamente.",
            "Al confirmar, almacena la imagen PNG (pos_customer_signature, máx. 1024×512), la fecha (pos_customer_signature_date) y el nombre de firmante (pos_customer_signature_name) en pos.order (nueva pestaña Firma), los imprime en el recibo del POS y los copia vía _prepare_invoice_vals() a la factura account.move (visible en las pestañas Líneas de factura y Otra información, así como en el PDF account.report_invoice_document)."
        ],
        "highlights": [
            "Activación automática en cualquier pago de tipo pay_later o que incluya «cuenta de cliente» en el nombre (cero configuración extra).",
            "Pad de firma HTML5 <canvas> de alta resolución (mouse y pantalla táctil) con nombre de firmante precargado y botón Reintentar.",
            "Bloqueo estricto de validación si se cancela sin firmar; limpieza automática si se retira el método de crédito.",
            "Impresión directa de la firma y nombre de firmante en el ticket del Punto de Venta (OrderReceipt).",
            "Persistencia en pos.order (pestaña Firma) y copia automática hacia account.move y el reporte PDF de factura.",
            "Campos en solo lectura en backend para preservar la evidencia de conformidad."
        ],
        "usage_steps": [
            "Instala pos_customer_signature (depende de point_of_sale y account) y recarga la sesión POS.",
            "En el POS selecciona el cliente, agrega los productos, elige un método de tipo pay_later (ej. Cuenta de cliente) y pulsa Validar.",
            "Solicita al cliente confirmar su nombre, firmar sobre el recuadro punteado y presionar Insertar firma para completar el cobro.",
            "Consulta la evidencia en el ticket impreso, en la pestaña Firma de la orden POS y en la factura vinculada (y su PDF)."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo point_of_sale y account). No añade casillas de configuración en el método de pago: el disparador evalúa type === 'pay_later' o coincidencia con 'cuenta de cliente' en el nombre. Este addon no incluye suite de pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "pay", "label": "Pago pay_later", "sub": "Cuenta de cliente · POS", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "pad", "label": "Canvas de firma", "sub": "mouse/touch · PNG 1024×512", "col": 1, "row": 1, "tone": "primary"},
                {"id": "ord", "label": "Ticket + pos.order", "sub": "pestaña Firma (readonly)", "col": 2, "row": 0, "tone": "teal"},
                {"id": "inv", "label": "account.move + PDF", "sub": "_prepare_invoice_vals()", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pay", "pad"], ["pad", "ord"], ["pad", "inv"]]
        }
    },
    "pos_reemplazos_autorizados": {
        "title": "Reemplazos Autorizados POS",
        "tagline": "Entrega controlada de productos de reemplazo a $0.00 (sin requerir ticket original) con autorización por PIN hasheado con scrypt, vencimiento de 30 min, compatible con Caja Central y bitácora auditable.",
        "overview": [
            "Agrega en POS el botón Reemplazo (modal Autorizar reemplazo) para entregar mercancía de reposición a precio $0.00 sin depender de un ticket previo. Solicita producto de reemplazo, cantidad (> 0), nombre de cliente (opcional), motivo (opcional) y PIN de 4 a 8 dígitos de un administrador de Punto de Venta (point_of_sale.group_pos_manager). El icono de ojo (👁) para revelar los dígitos del PIN exige además la contraseña real de un administrador de sistema (base.group_system).",
            "Los PINes se almacenan en pos.replacement.pin únicamente como hash scrypt (n=2^14, r=8, p=1, sal aleatoria de 16 bytes) y se comparan con hmac.compare_digest. Al crear un registro nuevo se genera un hash temporal aleatorio no revelado para impedir autorizaciones hasta configurar el PIN definitivo mediante el asistente Definir / cambiar PIN (pos.replacement.pin.wizard).",
            "Cada autorización aprobada crea un folio secuencial en pos.replacement.authorization (ej. REPL/2026/00003) en estado Pendiente de cobro con vencimiento de 30 minutos (liberado por cron si se abandona). Al confirmar el pago —ya sea en la misma caja o enviado como borrador a Caja Central—, confirm_from_pos_order bloquea la fila (SELECT ... FOR UPDATE), valida producto, cantidad exacta, operation_uid y precio $0.00, pasa el estado a Confirmado e imprime el bloque REEMPLAZO AUTORIZADO en el ticket."
        ],
        "highlights": [
            "PIN de 4–8 dígitos exclusivo para gerentes POS, guardado con hash scrypt + sal aleatoria y comparación constante (hmac.compare_digest).",
            "Revelado temporal del PIN en POS protegido con contraseña real de un administrador del sistema (base.group_system).",
            "Folio secuencial pos.replacement.authorization (REPL/…) con vencimiento automático de 30 min y cron de liberación.",
            "Validación estricta en servidor al cobrar: producto exacto, cantidad exacta, operation_uid coincidente y precio estrictamente $0.00.",
            "Compatible con flujo compartido de borrador → cobro en Caja Central y reglas multi-compañía (ir.rule).",
            "Ticket impreso con folio/autorizador en la línea y bloque pie REEMPLAZO AUTORIZADO, más bitácora auditable de solo lectura."
        ],
        "usage_steps": [
            "Instala pos_reemplazos_autorizados (solo depende de point_of_sale) y ve a Punto de venta › Reemplazos › Gestión de PINes.",
            "Crea un registro para el administrador POS (group_pos_manager) y pulsa Definir / cambiar PIN para asignar de 4 a 8 dígitos.",
            "En el POS pulsa Reemplazo, selecciona el producto, captura cantidad, cliente/motivo (opcionales) y solicita el PIN del administrador para pulsar Autorizar y preparar.",
            "Valida el cobro a $ 0.00 y audita la operación en Punto de venta › Reemplazos › Bitácora de reemplazos (estado Confirmado)."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo point_of_sale). Incluye reglas de compañía (ir.rule), secuencia ir.sequence y cron de expiración de pendientes (30 min). Verificado con 6/6 pruebas automatizadas (tests/test_pos_replacement.py: 0 fallos, 0 errores; 10 con subpruebas), incluyendo flujo de borrador hacia Caja Central.",
        "architecture": {
            "nodes": [
                {"id": "pin", "label": "Gestión de PINes", "sub": "scrypt · 4–8 dígitos", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "auth", "label": "Autorizar reemplazo", "sub": "REPL/… · TTL 30 min", "col": 1, "row": 1, "tone": "primary"},
                {"id": "pos", "label": "Ticket POS $0.00", "sub": "FOR UPDATE · Central OK", "col": 2, "row": 0, "tone": "teal"},
                {"id": "log", "label": "Bitácora auditable", "sub": "pending → confirmed", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pin", "auth"], ["auth", "pos"], ["auth", "log"]]
        }
    },
    "pos_ticketless_exchange": {
        "title": "Intercambios sin Ticket POS",
        "tagline": "Botón Intercambio en el POS con modal de dos columnas (entrada vs salida), cálculo en vivo de diferencia, bloqueo de vales, trazabilidad de cajero y movimientos de inventario en la ubicación exacta del PDV.",
        "overview": [
            "Añade el botón de control Intercambio (cambia a Ver intercambio mientras la orden está activa) en ProductScreen. Abre el modal TicketlessExchangePopup en dos columnas: 1) La tienda recibe (rol in, cantidad negativa) y 2) El cliente se lleva (rol out, cantidad positiva), con campo opcional de Motivo, buscador integrado por nombre/clave/código de barras, ajuste rápido +/− y balance en vivo (paga diferencia, saldo a favor o sin diferencia).",
            "Protege la integridad operativa antes y durante el registro: exige al menos una línea de entrada negativa y una de salida positiva (_validate_ticketless_exchange_payload), impide mezclar el intercambio con emisión o canje de vales de devolución (tanto en cliente como en servidor) y mueve el inventario únicamente al cobrar la orden (si se abandona antes de pagar, no genera picking).",
            "En backend hereda de pos_origin_cashier para conservar origin_cashier_id y agrega en pos.order los campos is_ticketless_exchange, ticketless_exchange_reason, ticketless_exchange_amount_in, ticketless_exchange_amount_out y ticketless_exchange_difference (almacenados y filtrables en la búsqueda Intercambios sin ticket), además de imprimir el resumen en el ticket estándar. En inventario, stock.picking._prepare_stock_move_vals fuerza la entrada y la salida sobre default_location_src_id del PDV sin alterar ventas normales."
        ],
        "highlights": [
            "Botón Intercambio / Ver intercambio en la barra de controles del POS con modal guiado de dos columnas.",
            "Buscador integrado de productos por lado (entrada negativa vs salida positiva) con motivo opcional y cálculo automático de diferencia.",
            "Confirmación segura para cancelar el intercambio sin afectar otras ventas y bloqueo de mezcla con vales de devolución.",
            "Resumen auditable impreso en el ticket POS (Entrada, Salida, Diferencia y Motivo).",
            "Trazabilidad en pos.order heredando origin_cashier_id, campos calculados almacenados y filtro Intercambios sin ticket.",
            "Movimientos de stock.picking enrutados a la ubicación origen del PDV únicamente al cobrar la orden."
        ],
        "usage_steps": [
            "Instala pos_ticketless_exchange junto con pos_origin_cashier (requiere point_of_sale y pos_hr).",
            "En el POS pulsa Intercambio, captura un Motivo (opcional) y agrega productos en La tienda recibe (entrada) y El cliente se lleva (salida).",
            "Revisa la diferencia calculada en el pie del modal, pulsa Listo, continuar al cobro y valida el pago (el inventario solo se mueve al cobrar).",
            "Consulta la auditoría completa en Punto de venta › Órdenes (filtro Intercambios sin ticket, pestaña Información adicional)."
        ],
        "deploy_notes": "Requiere pos_origin_cashier (dependencias internas: point_of_sale, pos_hr y pos_send_confirm_receipt; cero librerías de terceros). Verificado con 2/2 pruebas automatizadas (tests/test_stock_location.py: 0 fallos, 0 errores) y flujo completo cobrado en POS. Nota visual menor: en la cabecera oscura del modal, el título usa color oscuro con contraste bajo.",
        "architecture": {
            "nodes": [
                {"id": "btn", "label": "POS · Intercambio", "sub": "TicketlessExchangePopup", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "val", "label": "Validación in/out", "sub": "negativo/positivo · sin vales", "col": 1, "row": 1, "tone": "primary"},
                {"id": "ord", "label": "pos.order + Ticket", "sub": "in / out / diff / motivo", "col": 2, "row": 0, "tone": "teal"},
                {"id": "stk", "label": "stock.picking PDV", "sub": "default_location_src_id", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["btn", "val"], ["val", "ord"], ["val", "stk"]]
        }
    },
    "pos_local_order_save": {
        "title": "Guardado Local de Órdenes POS",
        "tagline": "Estaciona órdenes pendientes en backend por PDV (pos.local.order) para que sobrevivan al cierre de sesión, impidiendo cobro o sincronización automática hasta que el cajero pulse explícitamente ↑ Enviar.",
        "overview": [
            "Añade los botones Salvar orden y Órdenes guardadas en la barra superior del POS (Navbar) respaldados por el modelo de backend pos.local.order (con aislamiento por compañía vía ir.rule y índice único (config_id, source_uid)). A diferencia de los borradores efímeros en navegador, las órdenes guardadas sobreviven al cierre de la sesión y al recargar la caja, y nunca aceptan pagos capturados antes del envío.",
            "Intercepta _onReactiveOrderUpdated, sendDraftToServer y _save_to_server para que una orden local jamás se sincronice automáticamente con Caja Central: el permiso de sincronización (local_explicit_send) solo se concede durante una pulsación explícita de ↑ Enviar (pos_send_confirm_receipt). Además bloquea el cobro directo en el PDV de origen (Cobro en Caja Central) y usa bloqueo SELECT ... FOR UPDATE junto con local_draft_revision para evitar cobros de copias obsoletas o envíos duplicados.",
            "En backend (Punto de venta › Órdenes locales, solo gerentes POS) ofrece vistas de lista, formulario y búsqueda de solo lectura con acción Cancelar para órdenes en estado Guardada. Un cron diario (ir_cron_purge_expired_pos_local_orders) purga únicamente los registros auxiliares en estado paid o cancelled con más de 30 días sin tocar pos.order nativo (ondelete='set null')."
        ],
        "highlights": [
            "Persistencia real por PDV en pos.local.order (sobrevive al cierre de sesión, recargas y cambios de pestaña).",
            "Botones Salvar orden y Órdenes guardadas con buscador por folio/cliente; rechaza carritos vacíos o con pagos capturados.",
            "Envío explícito obligatorio: bloquea sincronización automática y cobro en el PDV de origen hasta pulsar ↑ Enviar.",
            "Control de concurrencia optimista (local_draft_revision) y SELECT ... FOR UPDATE para impedir reenvíos o cobros obsoletos.",
            "Idempotencia garantizada: UNIQUE(config_id, source_uid) y UNIQUE(local_saved_order_id) en pos.order.",
            "Cron diario de retención de 30 días para estados terminales sin eliminar el historial nativo de pos.order."
        ],
        "usage_steps": [
            "Instala pos_local_order_save junto con pos_send_confirm_receipt (y configura trusted_config_ids entre Mostrador Ventas y Caja Central).",
            "En el POS arma el carrito (con o sin cliente), pulsa Salvar orden en la barra superior y confirma para estacionar el pedido en backend.",
            "Para retomarlo, pulsa Órdenes guardadas, filtra por folio o cliente y haz clic en Cargar.",
            "Cuando el cliente esté listo para pagar, usa ↑ Enviar (no Pago en el PDV de origen) para crear el borrador compartido y cobrarlo en Caja Central."
        ],
        "deploy_notes": "Requiere pos_send_confirm_receipt (ambos dependen únicamente de point_of_sale, sin librerías de terceros). Incluye regla de compañía (ir.rule), cron diario de purga (30 días) y suite doble verificada: 7/7 pruebas Python (tests/test_pos_local_order.py, 0 fallos, 0 saltos) + 10/10 pruebas de regresión Node .mjs (local_order_save_regressions.test.mjs).",
        "architecture": {
            "nodes": [
                {"id": "nav", "label": "Salvar / Guardadas", "sub": "pos.local.order (saved)", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "guard", "label": "Sync Guard + Rev", "sub": "FOR UPDATE · explicit_send", "col": 1, "row": 1, "tone": "primary"},
                {"id": "cen", "label": "↑ Enviar → Central", "sub": "pos.order (sent → paid)", "col": 2, "row": 0, "tone": "teal"},
                {"id": "cron", "label": "Cron purga 30 d", "sub": "conserva pos.order nativo", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["nav", "guard"], ["guard", "cen"], ["guard", "cron"]]
        }
    },
    "pos_product_delta_sync": {
        "title": "Sincronización Delta de Productos POS",
        "tagline": "Botón Sincronizar en la barra superior del POS y refresco automático al abrir la caja para actualizar productos nuevos, editados o archivados y reglas de listas de precios sin recargar la sesión.",
        "overview": [
            "Agrega el botón Sincronizar (imagen sincronizar_2_0.png con animación de pulso mientras carga) en .pos-topheader .status-buttons y además ejecuta syncBackendProducts() automáticamente en after_load_server_data() para que las sesiones que permanecen abiertas varios días arranquen siempre con listas de precios vigentes.",
            "En backend, pos.session.get_pos_product_delta(last_sync, known_product_ids) consulta únicamente los productos cuyo write_date (en product.product o product.template) cambió entre el cursor guardado en localStorage (pos_product_delta_sync.last_sync.<configId>) y la hora del servidor. También detecta productos removidos o archivados (active_test=False → removed_product_ids), carga combos faltantes y añade códigos múltiples si product.barcode.multi está instalado.",
            "Cada llamada devuelve además el snapshot completo de listas de precios (_get_pos_pricelist_snapshot). El cliente compara su huella digital (pricelistFingerprint, incluyendo brand_id, minimum_rule_active y minimum_rule_amount) para detectar cambios en reglas globales, de categoría, marca o producto, reconstruir applicablePricelistItems y refrescar órdenes abiertas sin perder el carrito ni recargar el navegador."
        ],
        "highlights": [
            "Botón Sincronizar en la barra superior del POS (sincronizar_2_0.png) con bloqueo contra doble clic y animación de carga.",
            "Sincronización automática al abrir la sesión (after_load_server_data) sin bloquear el arranque si falla la red.",
            "Consulta delta real por write_date (product.product y product.template) con cursor persistente en localStorage por caja.",
            "Detecta altas, cambios de precio/nombre, archivados (removed_product_ids) y reglas de listas de precios en caliente.",
            "Preserva los precios de las líneas ya capturadas en el carrito actual salvo que cambie la lista de precios (refreshMinimumPrices).",
            "Compatible automáticamente con product_multiple_barcodes (product.barcode.multi) y combos POS."
        ],
        "usage_steps": [
            "Instala pos_product_delta_sync (depende únicamente de point_of_sale) y recarga el Punto de Venta.",
            "Al abrir la sesión se ejecuta una sincronización automática inicial para asegurar reglas de precios vigentes.",
            "Tras crear productos, cambiar precios, archivar artículos o editar listas en backend, pulsa el botón Sincronizar en la barra superior.",
            "Revisa la notificación de resumen («X productos actualizados, Y removidos, Z reglas de precio» o «No hay cambios de productos»)."
        ],
        "deploy_notes": "Sin dependencias de terceros, sin vistas backend ni archivos de datos (data: []). Compatible de forma opcional con product_multiple_barcodes, product_pricelist_brand_rule y minimum_pricelist_rule. Verificado con 2/2 pruebas automatizadas (tests/test_product_delta_sync.py: 0 fallos, 0 errores) y prueba real en vivo en POS sin recargar.",
        "architecture": {
            "nodes": [
                {"id": "btn", "label": "Navbar · Sincronizar", "sub": "localStorage last_sync", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "rpc", "label": "get_pos_product_delta", "sub": "write_date + active_test=False", "col": 1, "row": 1, "tone": "primary"},
                {"id": "db", "label": "this.db productos", "sub": "altas · cambios · removidos", "col": 2, "row": 0, "tone": "teal"},
                {"id": "pl", "label": "Snapshot listas", "sub": "fingerprint · órdenes activas", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["btn", "rpc"], ["rpc", "db"], ["rpc", "pl"]]
        }
    },
    "pos_package_sale": {
        "title": "Venta por Paquete en POS",
        "tagline": "Venta por paquete/caja sin duplicar productos ni variantes: descuento de inventario real en piezas desde una ubicación interna propia, conversión automática, precio fijo opcional, compatibilidad pos_sale y aviso de stock previo al pago.",
        "overview": [
            "Extiende product.template con la sección Venta por paquete (pestaña Ventas) para habilitar múltiplos por paquete sin crear SKUs duplicados: x_allow_package_sale, x_package_quantity (> 1), x_use_package_price / x_package_price (precio fijo final manual), pos_package_location_id (ubicación interna obligatoria), pos_package_conversion_mode (suggest, mandatory o manual) y pos_package_show_on_receipt.",
            "En el POS añade el botón Paquete / Editar paquete por línea y los popups PackageSalePopup y PackageConversionPopup. Cuando el cajero captura una cantidad igual o mayor a un paquete (por clic, escáner o teclado numérico), propone o exige dividirla en paquetes + sobrante suelto manteniendo líneas separadas (can_be_merged_with devuelve false). En pantalla y ticket estándar las líneas de paquete se presentan en piezas totales con el precio unitario equivalente (ej. 12 piezas x $ 8.00 = $ 96.00), preservando internamente is_package_line, package_qty, pieces_per_package, stock_qty y package_source_location_id para devoluciones y trazabilidad.",
            "Antes del pago ejecuta validatePackageConversionsBeforePayment() y check_pos_package_stock() en servidor (derivando siempre la ubicación del producto en backend para no confiar en el cliente y usando pos_stock_warning_location_id para líneas normales). Al cerrar sesión, stock.picking agrupa los movimientos por ubicación interna de paquete y cantidad real en piezas (stock_qty), libera reservas previas de pos_sale y actualiza qty_delivered / qty_invoiced en sale.order.line con piezas reales."
        ],
        "highlights": [
            "Sin productos ni variantes duplicados: un solo product.product con inventario real en piezas y ubicación interna exclusiva para paquetes.",
            "Botón Paquete / Editar paquete en cada línea elegible del carrito POS y detección automática al capturar múltiplos (suggest, mandatory o manual).",
            "Líneas de paquete y sueltas siempre separadas (no se fusionan) con precio fijo de paquete opcional (no alterado por listas ni descuentos).",
            "Presentación clara en piezas totales con precio unitario equivalente por pieza (ej. 12 piezas x $ 8.00 / piezas = $ 96.00).",
            "Aviso de stock previo al pago validado en servidor (ubicación real de paquete + pos_stock_warning_location_id para sueltas), sin bloquear la venta.",
            "Movimientos de stock.picking agrupados por ubicación interna real, compatibilidad idempotente con pos_sale y devoluciones que preservan metadatos históricos."
        ],
        "usage_steps": [
            "Instala pos_package_sale (depende de product, point_of_sale, pos_sale y stock) y recarga el POS.",
            "En el producto › pestaña Ventas › Venta por paquete activa Permitir venta por paquete, indica Piezas por paquete (> 1), la Ubicación interna de salida por paquete, el Modo de conversión POS y opcionalmente el Precio fijo del paquete.",
            "Opcional: en Ajustes › Punto de Venta › Inventario define Ubicación para aviso de stock para consultar el stock de líneas normales sin cambiar el tipo de operación.",
            "En el POS pulsa Paquete en la línea o captura directamente una cantidad ≥ un paquete para convertirla en paquetes + sobrante, revisa el aviso de stock al pagar y confirma la orden."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo product, point_of_sale, pos_sale y stock). El campo pos_package_show_on_receipt se conserva por compatibilidad pero la presentación actual siempre muestra piezas totales con precio unitario equivalente. Verificado con 5/5 pruebas automatizadas (tests/test_pos_package_sale.py: 0 fallos, 0 errores).",
        "architecture": {
            "nodes": [
                {"id": "cfg", "label": "Producto + Ajustes", "sub": "x_package_quantity · ubicación", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "pos", "label": "Carrito POS (OWL)", "sub": "ConversionPopup · warnStock", "col": 1, "row": 1, "tone": "primary"},
                {"id": "stk", "label": "stock.picking real", "sub": "stock_qty · origen paquete", "col": 2, "row": 0, "tone": "teal"},
                {"id": "so", "label": "pos_sale / Refund", "sub": "qty_delivered · metadatos", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["cfg", "pos"], ["pos", "stk"], ["pos", "so"]]
        }
    },
    "pos_quotation_receipt": {
        "title": "Ticket de Cotización desde POS",
        "tagline": "Botón Cotizacion en la barra superior del POS que genera hojas tamaño Carta con precios públicos tachados, descuento calculado, código de barras Code128 y salida dual (Community IoT a 192 DPI o impresión web).",
        "overview": [
            "Añade el botón Cotizacion (QuotationReceiptButton) en la barra superior del POS (Navbar) sin afectar inventario, sesiones contables ni cerrar la orden. Valida que el carrito no esté vacío, invoca los hooks opcionales ensureOpenPosIdentity (pos_send_confirm_receipt) y validateMinimumPrices (minimum_pricelist_rule) cuando están instalados, y arma un payload completo con datos fiscales de empresa y cliente (o Publico general), vendedor, fecha de emisión, lista de precios y leyenda no fiscal.",
            "Para cada línea compara el precio unitario efectivo contra el precio público de la lista por defecto (quotation_pricing.js), mostrando el precio público tachado, el neto en negritas y el porcentaje de descuento en la columna DESC.% —incluyendo compatibilidad con líneas de paquete (is_package_line / pieces_per_package)—, además del desglose unitario «Sin imp.», totales y código de barras Code128 normalizado con normalizePosBarcode (dependencia externa pos_return_barcode).",
            "Soporta doble canal de salida: si se activa Cotizaciones POS por IoT en Ajustes › Punto de Venta (res.config.settings / pos.config) con una impresora standard_printer de Community IoT en línea, el servidor renderiza la plantilla QWeb report_pos_quotation_document con wkhtmltopdf (Carta, 96 DPI), rasteriza cada página con pypdfium2 + Pillow a PNG de 192 DPI (máx. 50 páginas) y encola N copias en community_iot_box.iot_job. Si IoT está desactivado o falla, cae automáticamente a la impresión web del navegador (PosQuotationReceipt con webPrintFallback: true)."
        ],
        "highlights": [
            "Botón naranja Cotizacion siempre visible en la barra superior del POS; bloquea carritos vacíos sin alterar inventario ni folio.",
            "Hoja tamaño Carta con logo, datos fiscales de empresa/cliente, vendedor, lista de precios, totales y nota legal no fiscal.",
            "Precio público tachado, neto en negritas y columna DESC.% calculada (compatible con líneas de paquete pos_package_sale).",
            "Código de barras Code128 normalizado con pos_return_barcode (escaneable al cobrar, sin romper devoluciones de órdenes pagadas).",
            "Doble salida: cola Community IoT (wkhtmltopdf + pypdfium2 a PNG 192 DPI, hasta 50 pág., N copias) o respaldo webPrintFallback.",
            "Hooks automáticos con ensureOpenPosIdentity y validateMinimumPrices cuando los módulos hermanos están instalados."
        ],
        "usage_steps": [
            "Instala pos_quotation_receipt junto con sus dependencias (point_of_sale, pos_community_iot, pos_return_barcode) y el paquete Python pypdfium2.",
            "Opcional (salida IoT): en Ajustes › Punto de Venta › Dispositivos conectados activa Cotizaciones POS por IoT, elige la IoT Box, una impresora standard_printer y el número de copias.",
            "En la caja del POS selecciona cliente/lista de precios (opcional), agrega productos al carrito y pulsa el botón naranja Cotizacion en la barra superior.",
            "Si IoT está activo, el trabajo POS Quotation se encola en IoT › IoT Jobs (PNG 192 DPI listo para imprimir); si no, se abre la hoja Carta mediante el diálogo de impresión del navegador."
        ],
        "deploy_notes": "Requiere la dependencia externa de terceros pos_return_barcode (Cybrosys Techno Solutions, AGPL-3) y el paquete Python pypdfium2 (más Pillow) para rasterizar PDF a PNG de 192 DPI. Verificado con 5/5 pruebas automatizadas Python (test_quotation_barcode.py: 0 fallos, 0 errores), 4 pruebas QUnit JS de precios y generación real en cola IoT (1632×2112 px, 1 página).",
        "architecture": {
            "nodes": [
                {"id": "pos", "label": "Navbar · Cotizacion", "sub": "QuotationReceiptButton", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "data", "label": "Pricing + Code128", "sub": "quotation_pricing · normalize", "col": 1, "row": 1, "tone": "primary"},
                {"id": "iot", "label": "IoT Job PNG 192 DPI", "sub": "wkhtmltopdf + pypdfium2", "col": 2, "row": 0, "tone": "teal"},
                {"id": "web", "label": "Hoja Carta web", "sub": "webPrintFallback · 190 mm", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pos", "data"], ["data", "iot"], ["data", "web"]]
        }
    },
    "pos_compact_receipt": {
        "title": "Ticket POS Compacto",
        "tagline": "Compacta tipografía, interlineado, márgenes y código QR del recibo POS para reducir la altura del papel térmico (−32.7 % medido en orden real).",
        "overview": [
            "Extiende la plantilla QWeb point_of_sale.OrderReceipt mediante herencia XML mínima (pos_compact_receipt/static/src/xml/order_receipt_compact.xml) agregando la clase pos-compact-receipt al contenedor .pos-receipt, sin modificar modelos Python, tablas ni lógica de cálculo.",
            "En pantalla aplica tipografía de 11 px, line-height: 1.15, relleno de 8×10 px, logo limitado al 40 %, folio h1.tracking-number de 42 px, líneas de producto con relleno de 2 px y separador punteado #e8e8e8, pagos en 10.5 px, tabla de impuestos al 90 %, pie de orden al 80 %, código QR de hasta 100 px y menor espacio vertical en etiquetas <br>.",
            "Incluye además reglas dedicadas para los dos modos de salida: renderizado offscreen de impresora térmica (.pos-receipt-print.pos-compact-receipt a 512 px de ancho y 19 px de tipografía) y diálogo de impresión del navegador (@media print a 266 px, 11 px y relleno de 4 px). En una orden real de prueba de 5 productos ($ 1,210.95), la altura del ticket baja de 334 × 749 px a 334 × 504 px (−245 px, −32.7 %)."
        ],
        "highlights": [
            "Reducción real verificada de 749 px a 504 px (−245 px, −32.7 %) en el mismo ticket de 5 productos.",
            "Solo extiende XML + SCSS en point_of_sale._assets_pos: cero modelos nuevos, cero ACL y cero impacto en cálculos.",
            "Separadores punteados sutiles (#e8e8e8), logo máx. 40 %, folio de 42 px y código QR máx. 100 px.",
            "Reglas calibradas para pantalla (11 px), canvas térmico offscreen (512 px / 19 px) y @media print (266 px / 11 px).",
            "Mantiene íntegros precios, cantidades, método de pago, cambio, impuestos, QR y metadatos de la orden."
        ],
        "usage_steps": [
            "Instala pos_compact_receipt (depende únicamente de point_of_sale) y recarga el Punto de Venta con Ctrl+Shift+R para actualizar point_of_sale._assets_pos.",
            "Completa una venta normal en el POS para revisar la nueva maquetación compacta directamente en la pantalla de recibo.",
            "Imprime un ticket de prueba en tu impresora térmica (58/80 mm) o por navegador (@media print) para validar márgenes y legibilidad de logo y QR."
        ],
        "deploy_notes": "Sin dependencias de terceros ni archivos de datos (data: []). Verificado con la suite de 2 pruebas automatizadas del addon (test_module_installed y test_module_manifest_assets: 0 fallos, 0 errores) y medición real en DOM de Odoo 17 (749 px → 504 px, −32.7 %).",
        "architecture": {
            "nodes": [
                {"id": "base", "label": "OrderReceipt estándar", "sub": "point_of_sale · 749 px", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "ext", "label": "pos-compact-receipt", "sub": "XML extend + SCSS", "col": 1, "row": 1, "tone": "primary"},
                {"id": "scr", "label": "Pantalla POS", "sub": "11 px · 504 px (−32.7 %)", "col": 2, "row": 0, "tone": "teal"},
                {"id": "prt", "label": "Térmico / Print", "sub": "512 px (19 px) · 266 px", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["base", "ext"], ["ext", "scr"], ["ext", "prt"]]
        }
    },
    "pos_send_confirm_receipt": {
        "title": "Botón Enviar con Confirmación en POS",
        "tagline": "Botón ↑ Enviar en la barra superior del POS con confirmación, validación de estado y total en servidor, reintentos e impresión de 2 copias de folio 58 mm Code128.",
        "overview": [
            "Extiende la barra superior del POS (Navbar) con el botón ↑ Enviar (SendButton, visible únicamente cuando pos.config.trusted_config_ids tiene cajas vinculadas). Protege contra doble clic con useAsyncLockedMethod, bloquea pedidos vacíos con ErrorPopup («Pedido vacío») y solicita confirmación explícita («¿Seguro de enviar la orden?»).",
            "Antes de imprimir ejecuta una cadena de salvaguardas sobre servidor: verifica con ensureOpenPosIdentity que el folio siga abierto en estado draft (si ya fue cerrado/facturado en Caja Central, ofrece clonarlo como venta nueva en lugar de sobreescribirlo), invoca validateMinimumPrices si está instalado minimum_pricelist_rule, fuerza sendDraftToServer() y confirma vía searchRead que la orden quedó en draft con referencia y total coincidentes.",
            "Una vez confirmado, retira la copia local de órdenes pendientes (usando un WeakSet retiredOrders para evitar actualizaciones tardías), prepara un carrito nuevo, imprime 2 copias del ticket térmico de 58 mm SendReceipt58mm (empresa, FOLIO, código de barras Code128 de /report/barcode/, Fecha y Total con webPrintFallback: true) y muestra «Orden enviada» (o «Pedido enviado. Falló la impresión» si falla la impresora). Además, en load_orders() aparta en closed_order_copies cualquier borrador local cuyo folio ya esté cerrado en servidor."
        ],
        "highlights": [
            "Botón ↑ Enviar en Navbar visible solo con cajas de confianza (trusted_config_ids), con bloqueo contra doble clic (useAsyncLockedMethod).",
            "Validación de pedido vacío, confirmación explícita y bucle de reintento ante errores de red o guardado.",
            "Comprobación en servidor de estado draft, referencia y total antes de retirar la orden local o imprimir.",
            "Impresión automática de 2 copias de ticket térmico 58 mm con código de barras Code128 (respaldo webPrintFallback).",
            "Protección de folios cerrados en load_orders() y ensureOpenPosIdentity; compatible con minimum_pricelist_rule."
        ],
        "usage_steps": [
            "Instala pos_send_confirm_receipt (depende únicamente de point_of_sale) y recarga la caja con Ctrl+Shift+R.",
            "Configura al menos una caja de confianza en los ajustes de Mostrador Ventas (trusted_config_ids) para mostrar el botón ↑ Enviar.",
            "Agrega productos al carrito, pulsa ↑ Enviar en la barra superior y confirma en el popup ¿Seguro de enviar la orden?.",
            "Recoge las 2 copias del ticket de 58 mm con código de barras Code128 y escanea el folio en Caja Central para cobrar."
        ],
        "deploy_notes": "Sin dependencias obligatorias de terceros (solo point_of_sale). El botón ↑ Enviar permanece oculto si trusted_config_ids está vacío. Se integra automáticamente con minimum_pricelist_rule cuando está instalado. No incluye suite de pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "nav", "label": "Navbar ↑ Enviar", "sub": "trusted_config_ids > 0", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "val", "label": "Confirmación + Guard", "sub": "ensureOpenPosIdentity", "col": 1, "row": 1, "tone": "primary"},
                {"id": "srv", "label": "pos.order (draft)", "sub": "Verifica total y folio", "col": 2, "row": 0, "tone": "teal"},
                {"id": "tkt", "label": "Ticket 58 mm × 2", "sub": "Code128 · webPrintFallback", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["nav", "val"], ["val", "srv"], ["srv", "tkt"]]
        }
    },
    "pos_associated_product": {
        "title": "Productos Asociados en POS",
        "tagline": "Vincula un producto físico complementario en la pestaña Ventas y abre un popup OWL en POS para confirmar cantidad e inclusión en el pedido.",
        "overview": [
            "Extiende product.template (y expone campos relacionados en product.product) con x_has_associated_product («Tiene producto asociado») y x_associated_product_id («Producto asociado», con dominio ('type', '!=', 'service') y ('product_tmpl_id', '!=', id)). Limpia automáticamente el producto asociado al desmarcar la casilla tanto en onchange como en create/write, e impide en servidor vincular servicios o referenciar el mismo producto.",
            "En backend hereda pos.session._loader_params_product_product para incluir ambos campos en el payload inicial del Punto de Venta. En frontend parchea PosStore.prototype.addProductToCurrentOrder (static/src/js/pos_associated_product.js): cuando el producto tiene un complemento asociado cargado en la sesión, abre el modal OWL AssociatedProductPopup («Configurar producto asociado»).",
            "El popup solicita la cantidad entera y ofrece la casilla «Incluir producto». Al confirmar inserta primero la cantidad del producto principal y, si se marcó incluir, añade el complemento como línea independiente con la misma cantidad; al cancelar no agrega ninguna línea."
        ],
        "highlights": [
            "Grupo Producto asociado para POS en la pestaña Ventas (excluye servicios y autorreferencias).",
            "Limpieza automática en onchange, create y write al desmarcar Tiene producto asociado, más validaciones @api.constrains en servidor.",
            "Popup OWL Configurar producto asociado en caja POS (cantidad entera + casilla Incluir producto).",
            "Inserta producto principal y complemento como líneas independientes; incluye 5 pruebas automatizadas en tests/test_pos_associated_product.py (0 failed, 0 errors)."
        ],
        "usage_steps": [
            "Instala pos_associated_product (solo depende de los módulos nativos product y point_of_sale).",
            "Asegúrate de que el producto complementario no sea de tipo Servicio y tenga marcado Disponible en PdV (available_in_pos).",
            "En la pestaña Ventas del producto principal, marca Tiene producto asociado y selecciona el complemento.",
            "Abre o recarga (Ctrl+Shift+R) el POS, pulsa el producto, elige cantidad e inclusión en el popup y confirma."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo product y point_of_sale). El producto asociado debe estar disponible en POS para que aparezca el popup. Incluye 5 pruebas automatizadas (7 con subtests, 0 failed, 0 errors).",
        "architecture": {
            "nodes": [
                {"id": "pt", "label": "product.template", "sub": "x_has_associated_product", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "ses", "label": "pos.session", "sub": "_loader_params_product_product", "col": 1, "row": 1, "tone": "primary"},
                {"id": "pop", "label": "AssociatedProductPopup", "sub": "Cantidad + Incluir producto", "col": 2, "row": 0, "tone": "teal"},
                {"id": "ord", "label": "Líneas POS separadas", "sub": "Principal + Complemento", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pt", "ses"], ["ses", "pop"], ["pop", "ord"]]
        }
    },
    "pos_associated_service": {
        "title": "Servicios Asociados en POS",
        "tagline": "Vincula un producto de tipo Servicio en la pestaña Ventas y abre un popup OWL en POS para confirmar cantidad e inclusión en el pedido.",
        "overview": [
            "Extiende product.template (y expone campos relacionados en product.product) con x_has_associated_service («Tiene servicio asociado») y x_associated_service_id («Servicio asociado», restringido a productos con type = 'service'). Incluye onchange para limpiar el servicio al desmarcar la casilla y restricciones @api.constrains que impiden guardar combinaciones inconsistentes o vincular productos que no sean servicios.",
            "En backend hereda pos.session._loader_params_product_product para incluir ambos campos en el payload inicial del Punto de Venta. En frontend parchea PosStore.prototype.addProductToCurrentOrder (static/src/js/pos_associated_service.js): cuando el producto tiene un servicio asociado cargado en la sesión, abre el modal OWL AssociatedServicePopup («Configurar servicio asociado»).",
            "El popup permite elegir la cantidad entera y marcar o desmarcar «Incluir servicio». Al confirmar agrega primero la cantidad indicada del producto principal y, si se incluyó el servicio, añade una línea independiente del servicio con esa misma cantidad; al cancelar no agrega ninguna línea."
        ],
        "highlights": [
            "Grupo Servicio asociado para POS en la pestaña Ventas de product.template (dominio estricto type = 'service').",
            "Limpieza automática en onchange y validaciones en servidor (@api.constrains) contra servicios no válidos o casilla desmarcada.",
            "Popup OWL Configurar servicio asociado al agregar el producto en caja POS (cantidad entera + casilla Incluir servicio).",
            "Inserta producto y servicio como líneas independientes (precios, impuestos y reportes separados); cancelar no añade nada."
        ],
        "usage_steps": [
            "Instala pos_associated_service (solo depende de los módulos nativos product y point_of_sale).",
            "Asegúrate de que el servicio (type = 'service') tenga marcado Disponible en PdV (available_in_pos).",
            "En la pestaña Ventas del producto principal, marca Tiene servicio asociado y selecciona el servicio.",
            "Abre o recarga (Ctrl+Shift+R) el POS, pulsa el producto, elige cantidad e inclusión en el popup y confirma."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo product y point_of_sale). El servicio asociado también debe estar disponible en el POS para que el popup aparezca; si no se carga en la sesión, el producto se agrega con el comportamiento estándar. No incluye suite de pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "pt", "label": "product.template", "sub": "x_has_associated_service", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "ses", "label": "pos.session", "sub": "_loader_params_product_product", "col": 1, "row": 1, "tone": "primary"},
                {"id": "pop", "label": "AssociatedServicePopup", "sub": "Cantidad + Incluir servicio", "col": 2, "row": 0, "tone": "teal"},
                {"id": "ord", "label": "Líneas POS separadas", "sub": "Producto + Servicio", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pt", "ses"], ["ses", "pop"], ["pop", "ord"]]
        }
    },
    "pos_multiple_barcodes_search": {
        "title": "Búsqueda por Múltiples Códigos de Barras en POS",
        "tagline": "Extiende la carga, búsqueda de texto, índice de escáner y búsqueda en servidor del POS para reconocer códigos adicionales de product_multiple_barcodes.",
        "overview": [
            "Conecta el módulo externo product_multiple_barcodes (VentorTech, LGPL-3) con el Punto de Venta de Odoo 17 sin agregar pantallas, menús ni botones. En backend extiende pos.session._get_pos_ui_product_product ejecutando una sola consulta search_read sobre product.barcode.multi por cada carga de productos para adjuntar la lista plana pos_multi_barcodes (sin RPC adicionales por tecla).",
            "También extiende pos.session.find_product_by_barcode como respaldo de servidor: cuando el código principal no coincide, busca en product.barcode.multi filtrando únicamente productos con sale_ok = True y available_in_pos = True.",
            "En frontend parchea PosDB.prototype (static/src/app/pos_multi_barcodes_search.js dentro de point_of_sale._assets_pos): inyecta los códigos adicionales en _product_search_string para la barra de búsqueda nativa, los registra en product_by_barcode al ejecutar add_products (para productos activos) y los limpia correctamente en remove_products."
        ],
        "highlights": [
            "Carga eficiente en pos.session._get_pos_ui_product_product: un solo search_read en product.barcode.multi (cero RPC por tecla).",
            "Búsqueda de respaldo en servidor (find_product_by_barcode) limitada a productos vendibles y disponibles en POS.",
            "Parche OWL/JS sobre PosDB: _product_search_string (búsqueda por texto), add_products (índice de escáner) y remove_products (limpieza).",
            "Cero vistas o botones nuevos: se integra de forma transparente con el buscador y escáner estándar del POS."
        ],
        "usage_steps": [
            "Instala primero la dependencia externa product_multiple_barcodes (VentorTech, LGPL-3) y después pos_multiple_barcodes_search.",
            "En la ficha de cada producto (campo Additional Barcodes), captura los códigos de barras alternativos.",
            "Abre o recarga con Ctrl+Shift+R una sesión del Punto de Venta para cargar pos_multi_barcodes en el índice PosDB.",
            "Escribe o escanea cualquiera de los códigos alternativos en la barra del POS para localizar y agregar el producto al carrito."
        ],
        "deploy_notes": "Requiere el módulo externo product_multiple_barcodes (VentorTech, LGPL-3, no incluido en este repositorio). Tras instalar o actualizar, realiza una recarga forzada (Ctrl+Shift+R) en la caja POS para actualizar point_of_sale._assets_pos. No incluye suite de pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "pmb", "label": "product.barcode.multi", "sub": "VentorTech (externo)", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "srv", "label": "pos.session", "sub": "search_read · find_by_barcode", "col": 1, "row": 1, "tone": "primary"},
                {"id": "idx", "label": "PosDB._product_search_string", "sub": "Búsqueda por texto", "col": 2, "row": 0, "tone": "teal"},
                {"id": "scan", "label": "PosDB.product_by_barcode", "sub": "Escáner / add & remove", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["pmb", "srv"], ["srv", "idx"], ["srv", "scan"]]
        }
    },
    # Inventario y Compras (5 adicionales)
    "label_mass_print": {
        "title": "Impresión Masiva de Etiquetas",
        "tagline": "Menú dedicado en Inventario para seleccionar variantes (inline o desde el Catálogo) y generar etiquetas QWeb/ZPL con cantidades individuales.",
        "overview": [
            "Agrega el menú Inventario › Productos › Impresión Masiva de Etiquetas (restringido a stock.group_stock_user) respaldado por el asistente transitorio label.mass.print y sus líneas label.mass.print.line. A diferencia del asistente estándar de Odoo —que aplica la misma cantidad a todos los productos— permite definir una cantidad entera independiente (>= 1) por cada variante y acumula duplicados automáticamente.",
            "Hereda product.catalog.mixin para ofrecer el botón Catálogo de productos con la vista Kanban estándar de Odoo, mostrando precios unitarios reales (según la lista de precios elegida o lst_price del producto) y controles + / - para ajustar copias en vivo. Rechaza cantidades fraccionarias desde el catálogo y valida que no existan productos archivados antes de imprimir.",
            "Soporta los 7 formatos estándar de Odoo (dymo, 2x7xprice, 4x7xprice, 4x12, 4x12xprice, zpl y zplxprice) y habilita el campo HTML Contenido adicional en 2x7xprice. Para evitar sobrescribir cantidades, instancia un product.label.layout temporal únicamente para invocar _prepare_report_data(), sustituye data['quantity_by_product'] con claves en cadena {str(product_id): cantidad} y dispara report_action() directamente sin llamar a layout.process()."
        ],
        "highlights": [
            "Menú dedicado Inventario › Productos › Impresión Masiva de Etiquetas para usuarios de Inventario (stock.group_stock_user).",
            "Cantidades individuales enteras por variante (>= 1) con acumulación automática de líneas repetidas.",
            "Botón Catálogo de productos (product.catalog.mixin) con precios de la lista seleccionada o precio de venta (lst_price).",
            "Reutiliza los 7 formatos estándar QWeb y ZPL de Odoo (incluye Contenido adicional HTML en 2 × 7 con precio).",
            "Validaciones en servidor y 20 pruebas automatizadas en tests/test_label_mass_print.py (0 failed, 0 errors)."
        ],
        "usage_steps": [
            "Instala label_mass_print (solo depende de los módulos nativos product y stock).",
            "Abre Inventario › Productos › Impresión Masiva de Etiquetas, elige el formato deseado (p. ej. 2 x 7 con precio) y, si aplica, la lista de precios y el Contenido adicional.",
            "Agrega variantes desde la tabla editable o pulsando Catálogo de productos y define cuántas etiquetas deseas imprimir de cada una.",
            "Pulsa Imprimir Etiquetas para generar el PDF QWeb o el archivo ZPL respetando las cantidades exactas por producto."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo product y stock). Si se elige un formato con lista de precios, asegúrate de tener activas las listas de precios en el usuario (product.group_product_pricelist). El campo Contenido adicional se muestra únicamente cuando el formato es 2x7xprice. Incluye 20 pruebas automatizadas con renderizado QWeb y ZPL (0 failed, 0 errors).",
        "architecture": {
            "nodes": [
                {"id": "cat", "label": "Catálogo Kanban", "sub": "product.catalog.mixin", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "wiz", "label": "label.mass.print", "sub": "Cantidades por variante", "col": 1, "row": 1, "tone": "primary"},
                {"id": "lay", "label": "product.label.layout", "sub": "_prepare_report_data()", "col": 2, "row": 1, "tone": "teal"},
                {"id": "out", "label": "QWeb PDF / ZPL", "sub": "7 formatos estándar", "col": 3, "row": 1, "tone": "neutral"}
            ],
            "edges": [["cat", "wiz"], ["wiz", "lay"], ["lay", "out"]]
        }
    },
    "purchase_order_line_excel_import": {
        "title": "Importación de Líneas de Compra desde Excel",
        "tagline": "Asistente en purchase.order para cargar líneas desde archivos .xlsx por código de barras con validación todo-o-nada y consolidación de cantidades.",
        "overview": [
            "Agrega el botón Importar líneas desde Excel en la cabecera de purchase.order (visible para purchase.group_purchase_user cuando el pedido no está en estado done ni cancel). Abre el asistente modal purchase.order.import.wizard con instrucciones del formato esperado (columnas obligatorias barcode y quantity en .xlsx) y un resumen visual de resultados con tarjetas de métricas.",
            "Valida de forma estricta todo el archivo antes de escribir: exige extensión .xlsx, rechaza encabezados faltantes, filas con código vacío o cantidades cero/negativas/no numéricas, códigos duplicados en Odoo y productos con purchase_ok = False. Si al menos un código de barras no existe, aplica una regla todo-o-nada: detiene la importación sin modificar ninguna línea y muestra la lista de códigos faltantes para darlos de alta y reimportar el mismo archivo sin duplicar cantidades.",
            "Cuando todos los códigos son válidos, consolida filas repetidas dentro del mismo Excel (usando Decimal) y suma las cantidades a las líneas existentes del pedido sin borrar otras partidas. Detecta automáticamente integraciones opcionales: product_multiple_barcodes (product.barcode.multi) para códigos alternos y purchase_supplier_uom para convertir la cantidad a la UdM de la línea antes de sumarla."
        ],
        "highlights": [
            "Botón Importar líneas desde Excel y asistente modal con tabla de ejemplo y tarjetas de conteo (Líneas leídas, Encontrados, No encontrados).",
            "Protección todo-o-nada: si falta un código de barras no importa ninguna línea y muestra los faltantes para reintentar sin duplicados.",
            "Consolida códigos repetidos en el archivo y suma cantidades sobre líneas existentes del pedido usando precisión Decimal.",
            "Validaciones en servidor: solo .xlsx, cantidad > 0, códigos únicos y productos habilitados para compra (purchase_ok).",
            "Integración opcional automática con product_multiple_barcodes y purchase_supplier_uom."
        ],
        "usage_steps": [
            "Instala openpyxl en el entorno Python de Odoo y luego instala purchase_order_line_excel_import (depende de purchase y product).",
            "Prepara un archivo .xlsx con las columnas barcode (como texto para conservar ceros iniciales) y quantity (> 0).",
            "Abre una orden de compra editable y pulsa Importar líneas desde Excel en la barra superior.",
            "Sube el archivo .xlsx y pulsa Importar; revisa si el resultado muestra Importación completada o la lista de códigos faltantes en Importación detenida."
        ],
        "deploy_notes": "Requiere la librería Python openpyxl en el entorno de Odoo (si no está instalada, el asistente muestra un UserError claro indicando cómo instalarla). La compatibilidad con product_multiple_barcodes (códigos alternos) y purchase_supplier_uom (conversión de UdM por proveedor) es opcional y automática. No incluye suite de pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "xlsx", "label": "Archivo .xlsx", "sub": "barcode · quantity (openpyxl)", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "wiz", "label": "Asistente Importación", "sub": "purchase.order.import.wizard", "col": 1, "row": 1, "tone": "primary"},
                {"id": "val", "label": "Validación todo-o-nada", "sub": "barcode.multi opcional", "col": 2, "row": 0, "tone": "teal"},
                {"id": "po", "label": "Líneas de compra", "sub": "purchase.order.line", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["xlsx", "wiz"], ["wiz", "val"], ["val", "po"]]
        }
    },
    "purchase_supplier_uom": {
        "title": "Unidad de Medida de Compra por Proveedor",
        "tagline": "Define unidades de compra y múltiplos de empaque por proveedor en product.supplierinfo, conservando trazabilidad en OC, recepción y factura.",
        "overview": [
            "Extiende product.supplierinfo con vendor_purchase_uom_id (reemplazando visualmente product_uom), vendor_pack_qty, vendor_uom_equivalence (ej. «1 Paquete x5 = 5 Unidades») y round_to_vendor_pack (Pack Only). Valida en servidor que la UdM del proveedor pertenezca a la misma categoría que la UdM base del producto y que el tamaño de empaque sea mayor que cero.",
            "En órdenes de compra (purchase.order y purchase.order.line), selecciona automáticamente la UdM, equivalencia y precio del proveedor activo —incluyendo la sincronización de UdM, cantidad y precio al cambiar de proveedor en borrador— y evalúa min_qty en la unidad de compra del proveedor. Cuando round_to_vendor_pack está activo, alerta en onchange y bloquea con ValidationError cualquier cantidad que no sea múltiplo exacto del empaque.",
            "Guarda una instantánea de trazabilidad (supplier_uom_trace_*) cuando existe una UdM explícita en product.supplierinfo y la propaga automáticamente al confirmar la OC hacia los movimientos de almacén (stock.move, que convierten la cantidad de vuelta a la UdM base) y hacia las líneas de factura de proveedor (account.move.line). No crea modelos nuevos ni reglas ACL adicionales."
        ],
        "highlights": [
            "UdM de compra específica por proveedor (vendor_purchase_uom_id) con equivalencia automática (1 Paquete x5 = 5 Unidades).",
            "Validación opcional de múltiplos de empaque (round_to_vendor_pack / Pack Only) en onchange y servidor.",
            "Sincronización automática de UdM, cantidad y precio al cambiar de proveedor en una solicitud de cotización.",
            "Trazabilidad propagada en purchase.order.line, stock.move y account.move.line (equivalencia, precio por empaque y costo por unidad base).",
            "Conversión automática a la UdM base en recepciones de almacén manteniendo el snapshot de compra."
        ],
        "usage_steps": [
            "Instala purchase_supplier_uom (depende únicamente de purchase_stock) y habilita Unidades de medida (uom.group_uom) en tu usuario.",
            "Crea o usa una UdM compatible con la unidad base del producto (p. ej. Paquete x5 con factor 5 en la categoría Unidades).",
            "En la pestaña Compras del producto agrega una línea por proveedor eligiendo Purchase UoM, precio por empaque y, si aplica, marca Pack Only.",
            "Crea una orden de compra para ese proveedor y verifica las columnas Equivalence, Pack Only y Trace; al confirmar, revisa la recepción (convertida a unidad base) y la factura de proveedor con Purchase Trace."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo purchase_stock). La trazabilidad supplier_uom_trace_* solo se almacena cuando el proveedor tiene configurado explícitamente vendor_purchase_uom_id. La cantidad mínima (min_qty) del proveedor se compara convertida a su UdM de compra. No incluye suite de pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "sup", "label": "Proveedor / Tarifa", "sub": "product.supplierinfo", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "po", "label": "Orden de compra", "sub": "purchase.order.line", "col": 1, "row": 1, "tone": "primary"},
                {"id": "stk", "label": "Recepción (UdM base)", "sub": "stock.move · trace", "col": 2, "row": 0, "tone": "teal"},
                {"id": "inv", "label": "Factura proveedor", "sub": "account.move.line · trace", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["sup", "po"], ["po", "stk"], ["po", "inv"]]
        }
    },
    "stock_receipt_purchase_price": {
        "title": "Precio al Público en Recepciones",
        "tagline": "Muestra la columna informativa y de solo lectura Precio al público (lst_price) en recepciones entrantes, incluso sin orden de compra.",
        "overview": [
            "Extiende stock.move con el campo calculado de solo lectura receipt_public_price (etiquetado «Precio al público»), más los campos auxiliares receipt_public_currency_id y receipt_has_public_price, restringidos a usuarios de Inventario (stock.group_stock_user). Toma el precio de venta del producto (lst_price, incluidos extras de variante) en la moneda del producto y lo convierte a la unidad de medida del movimiento mediante product.uom_id._compute_price.",
            "Hereda stock.view_picking_form para insertar la columna Precio al público (widget monetary, optional=\"show\", readonly=\"1\") justo después de Producto en la pestaña Operaciones. Solo se muestra en recepciones entrantes (picking_type_code == 'incoming') y cuando el producto no tiene compañía o pertenece a la misma compañía del movimiento; permanece oculta en entregas y transferencias internas.",
            "Funciona tanto en recepciones generadas desde órdenes de compra como en recepciones manuales sin documento origen. No aplica listas de precios de clientes ni de POS, descuentos ni ajustes de impuestos, y no modifica precios, cantidades, valoración ni órdenes de compra. Desde la versión 17.0.1.0.1 sustituye la columna previa de precio de compra conservando el nombre técnico stock_receipt_purchase_price."
        ],
        "highlights": [
            "Columna Precio al público (readonly, optional=\"show\") tras Producto en recepciones entrantes (stock.picking).",
            "Usa lst_price con extras de variante en la moneda del producto (sin listas de precios, descuentos ni impuestos).",
            "Convierte automáticamente el precio desde la UdM del producto hacia la UdM del movimiento (p. ej. Unidades → Docenas).",
            "Opera también en recepciones manuales sin orden de compra y valida compatibilidad de compañía.",
            "Oculta automáticamente en salidas y transferencias internas (column_invisible cuando picking_type_code != 'incoming')."
        ],
        "usage_steps": [
            "Instala o actualiza stock_receipt_purchase_price (depende únicamente de purchase_stock).",
            "Abre una recepción entrante (WH/IN/...) vinculada a una orden de compra para consultar Precio al público en cada línea.",
            "Crea o abre una recepción manual sin documento origen y cambia la unidad del movimiento (p. ej. a Docenas) para confirmar la conversión automática.",
            "Abre una orden de entrega (WH/OUT/...) para verificar que la columna permanece oculta fuera de recepciones entrantes."
        ],
        "deploy_notes": "Conserva el nombre técnico stock_receipt_purchase_price (y el ID de vista stock_picking_form_purchase_price) para actualizar desde versiones anteriores que mostraban precio de compra. Al actualizar a 17.0.1.0.1 la columna pasa a mostrar Precio al público (lst_price). Solo visible para el grupo stock.group_stock_user. No contiene pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "prod", "label": "Ficha de producto", "sub": "lst_price + extras + moneda", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "uom", "label": "Unidad movimiento", "sub": "product_uom._compute_price", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "move", "label": "stock.move", "sub": "receipt_public_price (readonly)", "col": 1, "row": 1, "tone": "primary"},
                {"id": "ui", "label": "Recepción entrante", "sub": "stock.picking (incoming)", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["prod", "move"], ["uom", "move"], ["move", "ui"]]
        }
    },
    "stock_receipt_review": {
        "title": "Revisión Visual de Recepciones",
        "tagline": "Agrega control visual de revisado, código de barras y filtros instantáneos en recepciones entrantes y órdenes de compra.",
        "overview": [
            "Extiende la pestaña Operaciones de recepciones entrantes (stock.picking con picking_type_code = 'incoming') añadiendo el campo de filtro Buscar código de barras (widget OWL stock_receipt_barcode_search), la columna persistente Revisado (reception_reviewed, copy=False) y la columna de solo lectura Código de barras (reception_product_barcode). La casilla Revisado es estrictamente visual: no modifica cantidades, reservas, movimientos ni el flujo de validación.",
            "Extiende también el formulario de órdenes de compra (purchase.order) con el filtro Buscar producto en esta orden (widget OWL purchase_receipt_product_search). Admite búsqueda multipalabra insensible a acentos y mayúsculas sobre nombre, descripción de línea, referencia interna, código de barras y códigos o nombres del proveedor en seller_ids (limitados al proveedor comercial de la orden, la variante y la compañía).",
            "Ambos campos de búsqueda son transitorios (no se almacenan en base de datos ni ensucian la orden al guardar) y se integran de forma opcional con product_multiple_barcodes: si el campo barcode_ids existe en el producto, todos los códigos adicionales también se incluyen automáticamente en la búsqueda. No crea modelos nuevos, menús ni reglas de seguridad."
        ],
        "highlights": [
            "Columna Revisado (checkbox persistente, copy=False) y columna Código de barras en recepciones entrantes (stock.picking).",
            "Filtro instantáneo por código de barras en recepciones (stock_receipt_barcode_search) compatible con lector y coincidencias parciales.",
            "Filtro instantáneo en órdenes de compra (purchase_receipt_product_search) multipalabra, sin distinción de acentos ni mayúsculas.",
            "Soporte opcional automático para códigos adicionales si está instalado product_multiple_barcodes (barcode_ids).",
            "Sin impacto en inventario, reservas ni validación; incluye 6 pruebas automatizadas (0 failed, 0 errors)."
        ],
        "usage_steps": [
            "Instala stock_receipt_review (requiere únicamente los módulos nativos stock y purchase; product_multiple_barcodes es opcional).",
            "Abre una orden de compra con varias partidas y escribe en Buscar producto en esta orden nombre, referencia, código de barras o clave de proveedor (p. ej. \"bujia\").",
            "Abre la recepción entrante vinculada (WH/IN/...), revisa las columnas Revisado y Código de barras y marca cada partida verificada físicamente.",
            "Escanea o escribe un código parcial en Buscar código de barras para aislar la línea deseada; borra el texto para volver a ver todas las líneas."
        ],
        "deploy_notes": "Sin dependencias obligatorias de terceros: la compatibilidad con product_multiple_barcodes se detecta dinámicamente si existe barcode_ids en el producto. Tras instalar o actualizar, recarga el navegador con Ctrl+Shift+R para actualizar los recursos OWL/JS. Incluye tests Python en tests/test_stock_receipt_review.py y tests/test_purchase_product_search.py (6 pruebas, 0 fallos).",
        "architecture": {
            "nodes": [
                {"id": "po", "label": "Orden de compra", "sub": "purchase.order.line", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "in", "label": "Recepción entrante", "sub": "stock.picking (incoming)", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "owl", "label": "Filtros OWL + Revisado", "sub": "Campos transitorios / copy=False", "col": 1, "row": 1, "tone": "primary"},
                {"id": "res", "label": "Búsqueda sin alterar stock", "sub": "barcode_ids opcional", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["po", "owl"], ["in", "owl"], ["owl", "res"]]
        }
    },
    # Ventas y Facturación (5)
    "account_payment_pos_ticket": {
        "title": "Recibo de Pago Tipo Ticket POS",
        "tagline": "Imprime un ticket térmico de 80 mm al registrar pagos desde Facturación y añade reimpresión desde el pago publicado.",
        "overview": [
            "Extiende el asistente account.payment.register para que, al confirmar Crear pago desde una factura, nota de crédito o recibo, renderice el ticket HTML de 80 mm y lance la acción de cliente account_payment_pos_ticket.print (window.print() en navegador, cerrando el asistente al terminar). Los pagos registrados desde asientos contables que no son facturas conservan el flujo estándar de Odoo.",
            "En el formulario de account.payment agrega el botón Imprimir ticket (atajo Shift+P), visible únicamente cuando el pago está publicado (state = posted). Además registra el reporte PDF qweb-pdf Ticket de pago con formato personalizado de 80 × 150 mm (margins 3/3/4/4, dpi 96, --encoding utf-8).",
            "El comprobante incluye logotipo y datos fiscales de la empresa, título RECIBO DE PAGO (Comprobante interno), Folio, Fecha, Cliente, RFC, TOTAL, Método, Diario, Referencia y lista de DOCUMENTOS APLICADOS. No requiere dependencias de terceros (únicamente account)."
        ],
        "highlights": [
            "Impresión automática vía navegador (window.print() sobre HTML de 80 mm) al registrar pagos desde facturas, notas de crédito o recibos.",
            "Botón Imprimir ticket (atajo Shift+P) en account.payment publicado para reimpresiones en un clic.",
            "Muestra empresa, folio, fecha, cliente, RFC, total, método, diario, referencia y documentos aplicados.",
            "Respeta el flujo estándar de Odoo en pagos creados desde asientos contables no facturados.",
            "Incluye 2 pruebas automatizadas en tests/test_payment_ticket.py (0 failed, 0 errors)."
        ],
        "usage_steps": [
            "Instala account_payment_pos_ticket (solo depende del módulo nativo account).",
            "Abre una factura publicada y pulsa Registrar pago; revisa diario, método, importe y memo antes de confirmar.",
            "Al pulsar Crear pago, el módulo registra el pago y abre el diálogo de impresión del navegador con el ticket HTML de 80 mm (cierra el asistente automáticamente al terminar).",
            "Para reimprimir, abre el pago publicado en Facturación → Pagos y pulsa Imprimir ticket (o presiona Shift+P), o usa Imprimir → Ticket de pago (PDF 80 × 150 mm)."
        ],
        "deploy_notes": "La impresión automática usa window.print() en el navegador (no descarga un PDF). En impresoras térmicas de 80 mm conviene configurar el tamaño de papel del navegador. En el reporte PDF opcional de 80 × 150 mm, si el pago incluye logo y varios datos puede dividirse en 2 páginas por el alto fijo de 150 mm.",
        "architecture": {
            "nodes": [
                {"id": "inv", "label": "Factura / Pago", "sub": "account.payment.register", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "act", "label": "Acción de ticket", "sub": "account_payment_pos_ticket.print", "col": 1, "row": 0, "tone": "primary"},
                {"id": "pdf", "label": "Reporte QWeb 80 mm", "sub": "report_payment_ticket", "col": 1, "row": 2, "tone": "teal"},
                {"id": "out", "label": "Impresión / PDF", "sub": "window.print() · Shift+P", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["inv", "act"], ["inv", "pdf"], ["act", "out"], ["pdf", "out"]]
        }
    },
    "minimum_pricelist_rule": {
        "title": "Monto Mínimo para Lista de Precios",
        "tagline": "Condiciona tarifas preferenciales en Punto de Venta a un monto mínimo base y valida el pedido también en servidor.",
        "overview": [
            "Extiende product.pricelist con el grupo Compra minima POS (minimum_rule_active, minimum_rule_amount y minimum_rule_message con marcador %(amount)s). Cuando un cliente tiene asignada una tarifa especial en POS, el módulo evalúa el subtotal del carrito calculado con la tarifa pública base.",
            "Mientras no se alcance el mínimo configurado, mantiene automáticamente la tarifa pública y muestra un aviso informativo bajo el resumen del pedido (OrderWidget) indicando el monto mínimo y cuánto falta para activar la tarifa especial. Al alcanzar o superar el umbral, aplica la tarifa preferencial y actualiza todos los precios en vivo.",
            "Además del control visual en OWL/JS, valida los importes en servidor antes de sincronizar o cobrar mediante pos.order.check_pos_minimum_prices (invocado en _process_order y desde PaymentScreen._isOrderValid). Excluye devoluciones y vales de reembolso del subtotal mínimo, conserva el origen del precio en pos.order.line.price_type y guarda la tarifa solicitada en pos.order.minimum_candidate_id."
        ],
        "highlights": [
            "Configuración directa en product.pricelist (Activar compra minima, Compra minima requerida y Mensaje informativo).",
            "Aviso dinámico en POS debajo del total indicando el mínimo y el importe faltante.",
            "Cambio automático entre tarifa pública y tarifa especial al agregar, quitar o ajustar cantidades.",
            "Doble validación frontend OWL y backend (check_pos_minimum_prices) excluyendo devoluciones y vales de reembolso.",
            "Incluye 3 pruebas automatizadas en tests/test_minimum_prices.py (umbral, canasta mixta, líneas manuales y devoluciones)."
        ],
        "usage_steps": [
            "Instala minimum_pricelist_rule (solo requiere módulos nativos point_of_sale y product) y habilita listas de precios en la configuración del POS.",
            "Abre la tarifa preferencial (p. ej. Mayoreo), activa Activar compra minima, indica Compra minima requerida (> 0) y ajusta el Mensaje informativo usando %(amount)s.",
            "Asigna esa tarifa al cliente e incluye tanto la tarifa pública como la tarifa especial en las listas disponibles del Punto de Venta.",
            "En la caja POS selecciona al cliente y agrega productos por debajo del mínimo: verás que mantiene la tarifa pública y muestra cuánto falta.",
            "Aumenta la cantidad hasta igualar o superar el mínimo base para confirmar que el aviso desaparece y la tarifa especial se aplica automáticamente."
        ],
        "deploy_notes": "Sin dependencias de terceros (solo point_of_sale y product). La validación check_pos_minimum_prices rechaza ventas si el cliente envía una tarifa distinta a la esperada o precios alterados.",
        "architecture": {
            "nodes": [
                {"id": "pl", "label": "Lista de precios", "sub": "minimum_rule_amount", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "pos", "label": "Carrito POS", "sub": "OrderWidget / OWL", "col": 1, "row": 0, "tone": "primary"},
                {"id": "srv", "label": "Validación servidor", "sub": "check_pos_minimum_prices", "col": 1, "row": 2, "tone": "teal"},
                {"id": "res", "label": "Tarifa aplicada", "sub": "Pública ↔ Especial", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [["pl", "pos"], ["pl", "srv"], ["pos", "res"], ["srv", "res"]]
        }
    },
    "product_pricelist_brand_rule": {
        "title": "Regla de Lista de Precios por Marca",
        "tagline": "Agrega la condición Aplicar en = Marca (1_z_brand) en product.pricelist.item para Ventas y Punto de Venta.",
        "overview": [
            "Extiende el motor estándar de product.pricelist.item incorporando la opción Marca (1_z_brand) en el campo applied_on y el campo obligatorio brand_id (product.brand). En el orden de evaluación (_order), las reglas por marca se ubican entre las reglas por producto y las reglas por categoría.",
            "Valida la coherencia de los campos de alcance al crear o editar (_infer_applied_on, _normalize_scope_values y _check_product_consistency) y nombra automáticamente cada regla como Brand: <marca>. En backend (_is_applicable_for), compara la marca del producto (o su plantilla) y respeta la cantidad mínima configurada.",
            "Incluye integración completa para Punto de Venta (models/pos_session.py y static/src/js/product_pricelist_brand_rule.js): expande cada regla de marca en reglas virtuales por plantilla de producto (brand-rule-<id>-tmpl-<tmpl_id>) para que el frontend POS nunca interprete erróneamente una regla de marca como global."
        ],
        "highlights": [
            "Opción Aplicar en = Marca (1_z_brand) y campo obligatorio brand_id en el formulario de reglas de lista de precios.",
            "Prioridad definida en _order: variante/producto → marca → categoría → global.",
            "Validación en servidor para impedir reglas de marca sin brand_id y limpieza mutua de campos de alcance.",
            "Soporte en Punto de Venta mediante expansión a reglas virtuales por plantilla (backend pos.session + parche OWL PosStore/Product)."
        ],
        "usage_steps": [
            "Asegúrate de tener instalados product_brand_inventory y point_of_sale (dependencias declaradas) y las listas de precios avanzadas activas en Ajustes.",
            "Asigna su marca (brand_id) a los productos del catálogo que quieras agrupar bajo la regla.",
            "Abre una lista de precios, pulsa Agregar una línea, elige el cálculo (p. ej. Descuento 15.00 %) y en Condiciones selecciona Aplicar en = Marca y elige la marca objetivo.",
            "Verifica que la lista muestre la regla como Brand: <marca> y prueba una cotización con un producto de esa marca y otro de una marca distinta."
        ],
        "deploy_notes": "Requiere el módulo product_brand_inventory (define product.brand y brand_id en product.template) y point_of_sale. Para ver el selector Aplicar en en backend, habilita las listas de precios avanzadas en Configuración.",
        "architecture": {
            "nodes": [
                {"id": "brand", "label": "Marca", "sub": "product.brand", "col": 0, "row": 1, "tone": "neutral"},
                {"id": "rule", "label": "Regla Pricelist", "sub": "1_z_brand · brand_id", "col": 1, "row": 1, "tone": "primary"},
                {"id": "sale", "label": "Ventas", "sub": "_is_applicable_for", "col": 2, "row": 0, "tone": "teal"},
                {"id": "pos", "label": "Punto de Venta", "sub": "Expansión por plantilla", "col": 2, "row": 2, "tone": "teal"}
            ],
            "edges": [["brand", "rule"], ["rule", "sale"], ["rule", "pos"]]
        }
    },
    "sale_quotation_direct_pdf": {
        "title": "Descarga Directa de Cotización PDF",
        "tagline": "Agrega el botón Descargar cotización PDF en el encabezado de sale.order para obtener el PDF en un solo clic.",
        "overview": [
            "Hereda el formulario estándar sale.view_order_form e inserta el botón Descargar cotización PDF (class btn-secondary) justo después de Vista previa. En servidor extiende sale.order con el método action_download_quotation_pdf, que invoca la acción oficial sale.action_report_saleorder.",
            "El botón se muestra únicamente cuando la cotización ya está guardada y permanece en estado borrador o enviada (invisible=\"not id or state not in ('draft', 'sent')\"). En registros nuevos sin guardar, pedidos confirmados o cancelados se oculta automáticamente.",
            "No crea modelos, campos, reglas de seguridad ni modifica precios, inventario o facturación. Si además instalas sale_community_iot_bridge, ese puente reutiliza este mismo botón para enviar la cotización a una impresora estándar de Community IoT en lugar de descargar el PDF."
        ],
        "highlights": [
            "Botón Descargar cotización PDF en la barra superior del formulario sale.order junto a Vista previa.",
            "Reutiliza sale.action_report_saleorder (respeta el formato de papel, diseño y reportes compactos instalados).",
            "Regla de visibilidad exacta: visible solo en registros guardados con estado draft (Cotización) o sent (Cotización enviada).",
            "Sin modelos nuevos, sin ACLs adicionales y compatible con sale_report_compact y sale_community_iot_bridge."
        ],
        "usage_steps": [
            "Instala sale_quotation_direct_pdf en una base de Odoo 17 con Ventas (sale) activo.",
            "Abre una cotización guardada en estado Cotización o Cotización enviada y localiza el botón Descargar cotización PDF junto a Vista previa.",
            "Pulsa Descargar cotización PDF una sola vez para ejecutar sale.action_report_saleorder y obtener el documento (si la empresa aún no ha guardado su diseño de reporte, Odoo abrirá primero el asistente Configura el diseño de tu documento).",
            "Confirma la cotización para verificar que al pasar a Orden de venta el botón se oculta automáticamente."
        ],
        "deploy_notes": "Si sale_community_iot_bridge está instalado en la misma base, sobrescribe el comportamiento de este botón para imprimir vía Community IoT en lugar de descargar el archivo. No contiene pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "btn", "label": "Formulario Ventas", "sub": "sale.order · draft / sent", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "act", "label": "action_download_quotation_pdf", "sub": "sale_quotation_direct_pdf", "col": 1, "row": 0, "tone": "primary"},
                {"id": "pdf", "label": "PDF Cotización", "sub": "sale.action_report_saleorder", "col": 2, "row": 0, "tone": "teal"}
            ],
            "edges": [["btn", "act"], ["act", "pdf"]]
        }
    },
    "sale_report_compact": {
        "title": "Reporte de Ventas Compacto",
        "tagline": "Reduce el espaciado vertical en las líneas PDF de cotizaciones y pedidos de venta manteniendo la tipografía estándar de Odoo.",
        "overview": [
            "Hereda la plantilla QWeb sale.report_saleorder_document y agrega un bloque <style> justo antes de la tabla .o_main_table. No crea modelos, campos, ACL, vistas de backend ni lógica de negocio; únicamente compacta el diseño visual al generar el PDF de cotizaciones y pedidos de venta.",
            "En la versión 17.0.1.0.1 se eliminó el font-size: 18px heredado de 17.0.1.0.0 (que agrandaba el texto y provocaba saltos de línea innecesarios en A4), conservando la tipografía nativa de Odoo 17 con padding vertical de 3 px en filas de producto (4 px en encabezado, secciones, notas y subtotales) y line-height de 1.15.",
            "En la prueba real de laboratorio sobre Odoo 17 Community (cotización S00001 en A4 a 90 DPI con 12 partidas, 2 secciones, 1 nota y nota final), el reporte estándar genera 2 páginas (la nota final salta a la hoja 2), mientras que con sale_report_compact v17.0.1.0.1 todo el documento cabe en 1 sola página manteniendo todas las columnas en una línea."
        ],
        "highlights": [
            "Herencia QWeb mínima (report/sale_report_templates.xml) sin modificar el ORM ni los datos fiscales.",
            "Compacta padding vertical a 3 px en filas de producto y 4 px en encabezados, secciones, notas y subtotales.",
            "Respeta la tipografía estándar de Odoo 17 y fija line-height: 1.15 con vertical-align: top.",
            "Resultado verificado en A4 (90 DPI): reduce la cotización de muestra S00001 de 2 páginas a 1 página."
        ],
        "usage_steps": [
            "Instala o actualiza sale_report_compact a 17.0.1.0.1 en una base con sale activo.",
            "Abre una cotización o pedido con varias partidas, secciones y notas para comparar el resultado.",
            "Descarga el PDF desde Imprimir → Cotización / Pedido y verifica que las columnas queden en una sola línea.",
            "Comprueba que el bloque Total y la nota final aprovechen mejor la primera página."
        ],
        "deploy_notes": "En v17.0.1.0.1 se corrigió el font-size: 18px de v17.0.1.0.0 para conservar la fuente nativa de Odoo 17. Al actualizar desde 17.0.1.0.0, ejecuta -u sale_report_compact. No contiene pruebas automatizadas.",
        "architecture": {
            "nodes": [
                {"id": "tpl", "label": "Plantilla estándar", "sub": "sale.report_saleorder_document", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "css", "label": "sale_report_compact", "sub": "Inyección <style> · 3 px / 1.15", "col": 1, "row": 0, "tone": "primary"},
                {"id": "pdf", "label": "PDF Cotización", "sub": "wkhtmltopdf · 1 pág. A4", "col": 2, "row": 0, "tone": "teal"}
            ],
            "edges": [["tpl", "css"], ["css", "pdf"]]
        }
    },
    # IoT e Impresión (2 adicionales)
    "pos_community_iot": {
        "title": "POS Community IoT",
        "tagline": "Conecta la impresión del Punto de Venta con dispositivos registrados en IoT Box Community.",
        "overview": [
            "Este puente enlaza cada punto de venta con una caja IoT. El ticket y el folio tienen destinos y cantidades independientes. Las comandas usan la configuración de cada impresora de preparación.",
            "El módulo modifica los ajustes del POS y las vistas de lista y formulario de las impresoras. También modifica el servicio de impresión de recibos del navegador. Si el envío del recibo falla, el servicio puede volver a la impresión predeterminada."
        ],
        "highlights": [
            "Envío de recibos desde el POS cuando están habilitados el puente y Auto print ticket.",
            "Folios con código de barras y copias independientes.",
            "Envío de comandas y botón de prueba en la impresora de preparación."
        ],
        "usage_steps": [
            "Instala point_of_sale y community_iot_box junto con pos_community_iot. Registra una caja y una impresora activa.",
            "Abre los ajustes del Punto de Venta y selecciona el establecimiento. En Community IoT Printing elige la caja, los destinos de tickets y folios y al menos una copia de cada uno.",
            "Activa Auto print ticket para que el servicio de impresión de recibos use Community IoT. Guarda y vuelve a cargar el POS.",
            "Si usas comandas, asigna una impresora de preparación al punto de venta. Activa Use Community IoT en su ficha y selecciona la caja y el dispositivo.",
            "Envía una prueba y comprueba los trabajos en IoT Jobs antes de repetir el envío."
        ]
    },
    "sale_community_iot_bridge": {
        "title": "Ventas Community IoT Bridge",
        "tagline": "Envía cotizaciones desde Ventas a una impresora estándar conectada a la caja IoT de la compañía.",
        "overview": [
            "Este puente sustituye la acción de descarga directa de sale_quotation_direct_pdf por Imprimir cotización PDF en el formulario de venta. El botón se muestra en registros guardados que no están cancelados.",
            "Odoo genera el PDF del reporte y convierte cada página en una imagen. Por cada página y copia crea un trabajo asociado al documento de venta. La notificación de envío confirma el alta en la cola."
        ],
        "highlights": [
            "Caja, impresora y número de copias por compañía.",
            "Validación de impresora estándar, cola CUPS y estación en línea.",
            "Conversión del reporte con pypdfium2 y Pillow."
        ],
        "usage_steps": [
            "Instala sale, community_iot_box, sale_quotation_direct_pdf y sale_community_iot_bridge. Comprueba que el entorno de Odoo tenga pypdfium2 y Pillow.",
            "En IoT Devices elige una Standard Printer activa con CUPS Printer Name y verifica que su caja esté en línea.",
            "Para acceder a los ajustes en una instalación mínima, instala la aplicación Ventas (sale_management). En los ajustes de Ventas habilita Community IoT Direct Print para la compañía. Selecciona la caja, la impresora y una o más copias. Guarda los cambios.",
            "Abre una cotización guardada, pulsa Imprimir cotización PDF y revisa la notificación y los trabajos en IoT Jobs."
        ]
    },
    "website_mp4_media": {
        "title": "Website MP4 Media",
        "tagline": "Sube, reutiliza y reproduce videos MP4 locales desde el diálogo nativo de medios de Odoo 17 Website (contenido y fondos).",
        "overview": [
            "Extiende la pestaña Videos del MediaDialog nativo de Odoo 17 (web_editor) sustituyendo TABS.VIDEOS.Component por LocalVideoSelector. Permite subir archivos MP4 directamente a ir.attachment (validando MIME video/mp4 o extensión .mp4), reutilizar videos existentes desde la biblioteca de adjuntos y conservar la opción de URL externa.",
            "En el frontend parchea publicWidget.registry.mediaVideo y backgroundVideo para renderizar etiquetas HTML5 <video> responsivas con playsinline, soporte para tokens de acceso en adjuntos privados (/web/content/<id>?access_token=...#website_local_video) y configuración de autoplay (que activa mute automáticamente para cumplir políticas de navegadores), loop, muted y controls.",
            "Para secciones con video de fondo amplía we-videopicker y options.registry.BackgroundVideo en website.assets_wysiwyg, reproduciendo archivos MP4 locales en silencio y en bucle sin depender de YouTube ni Vimeo. Incluye traducción completa al español (i18n/es.po) y 4 pruebas QUnit (static/tests/local_video_tests.js)."
        ],
        "highlights": [
            "Subida directa de MP4 a ir.attachment desde el diálogo nativo de medios sin plataformas externas.",
            "Reutilización de adjuntos existentes (públicos o ligados al registro actual) con soporte de access_token.",
            "Videos de contenido con controles configurables: autoplay, loop, muted y controls (playsinline).",
            "Fondos de sección MP4 automáticos, en silencio y en bucle integrados con BackgroundVideo y we-videopicker.",
            "Traducción al español (i18n/es.po) y 4 pruebas QUnit para validación MP4, URLs marcadas, tokens y DOM."
        ],
        "usage_steps": [
            "Instalar website_mp4_media (requiere website y web_editor; licencia LGPL-3, sin dependencias de terceros).",
            "Abrir el sitio web en modo Editar, añadir o seleccionar un bloque de video o fondo y abrir la pestaña Videos.",
            "Pulsar Upload video para subir un MP4 codificado en H.264/AAC o elegir uno ya guardado en la biblioteca.",
            "Configurar Autoplay, Loop, Muted y Show controls (en fondos se fuerzan automático, silencio y bucle) y guardar."
        ],
        "deploy_notes": "Sin dependencias de terceros (requiere website y web_editor). Actualmente solo para Odoo 17.0 (usa APIs web_editor/publicWidget de 17.0); se recomienda MP4 con H.264/AAC.",
        "architecture": {
            "nodes": [
                {"id": "dlg", "label": "MediaDialog", "sub": "LocalVideoSelector (OWL)", "col": 0, "row": 0, "tone": "primary"},
                {"id": "opt", "label": "Editor Fondo", "sub": "BackgroundVideo / we-videopicker", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "att", "label": "ir.attachment", "sub": "/web/content/<id> + token", "col": 1, "row": 1, "tone": "teal"},
                {"id": "pub", "label": "Frontend HTML5", "sub": "mediaVideo / backgroundVideo", "col": 2, "row": 1, "tone": "primary"}
            ],
            "edges": [
                ["dlg", "att"],
                ["opt", "att"],
                ["att", "pub"]
            ]
        }
    },
    "product_auto_sale_price": {
        "title": "Precio de Venta Automático",
        "tagline": "Calcula list_price desde el costo con herencia dinámica de categoría, sincronización de variantes, validaciones y recálculo masivo.",
        "apps_url": "https://apps.odoo.com/apps/modules/17.0/product_auto_sale_price",
        "apps_downloads": 6,
        "overview": [
            "Calcula automáticamente el precio de venta (list_price) en product.template a partir del costo (standard_price) usando tres fórmulas configurables: porcentaje (costo × (1 + valor/100)), coeficiente (costo × valor) y suma fija (costo + valor), redondeadas con la moneda del producto y limitadas a valores no negativos.",
            "En la versión 17.0.2.0.0 se corrigió la herencia de categoría para que sea verdaderamente dinámica: al crear un producto o cambiar de categoría solo se hereda la activación por defecto (x_auto_price_enabled), sin copiar la fórmula al producto. Así x_formula_source permanece en Categoría y cualquier cambio en la regla de la categoría actualiza automáticamente a los productos que la heredan.",
            "También intercepta cambios directos de standard_price en product.product (para productos de una variante, ej. costeo o recepciones), valida fórmulas inválidas (coeficientes negativos o porcentajes menores a -100 %), respeta skip_auto_sale_price para evitar bucles e incluye filtros de búsqueda, botones de recálculo con notificación toast y 7 pruebas automatizadas en Odoo 17."
        ],
        "highlights": [
            "Tres fórmulas nativas: porcentaje (+%), coeficiente (×) y suma fija (+$) con redondeo por moneda.",
            "Herencia dinámica real producto → categoría (badge Categoría / Producto y actualización en cascada).",
            "Sincronización al cambiar standard_price directamente en product.product (variantes únicas).",
            "Validaciones @api.constrains (factor ≥ 0, porcentaje ≥ -100 %), piso en 0.0 y contexto skip_auto_sale_price.",
            "Bloque a ancho completo en producto, filtros en búsqueda, botones Recalcular ahora / Recalcular productos y acción masiva con notificación.",
            "Suite tests/test_auto_sale_price.py: 7/7 pruebas aprobadas (9 con subpruebas) en Odoo 17."
        ],
        "usage_steps": [
            "Instalar product_auto_sale_price (solo requiere product; licencia LGPL-3, sin dependencias de terceros).",
            "En una categoría de producto activar Activar cálculo automático por defecto, elegir tipo (Porcentaje, Coeficiente o Suma fija) y valor.",
            "En los productos nuevos dentro de esa categoría se activa automáticamente y heredan la regla (Origen: Categoría).",
            "Para un producto puntual puedes indicar una fórmula propia (Origen: Producto) sin afectar al resto de la categoría.",
            "Usar Recalcular ahora, Recalcular productos (en categoría) o la acción masiva Recalcular precios de venta desde la lista."
        ],
        "deploy_notes": "Solo depende de product (sin terceros). Actualización 17.0.2.0.0 100 % compatible con versiones previas (conserva nombres de campo existentes).",
        "architecture": {
            "nodes": [
                {"id": "cat", "label": "product.category", "sub": "Regla por defecto", "col": 0, "row": 0, "tone": "neutral"},
                {"id": "var", "label": "product.product", "sub": "Cambio standard_price", "col": 0, "row": 2, "tone": "neutral"},
                {"id": "tmpl", "label": "product.template", "sub": "_apply_auto_sale_price()", "col": 1, "row": 1, "tone": "primary"},
                {"id": "out", "label": "list_price + UI", "sub": "Redondeo / Notificación", "col": 2, "row": 1, "tone": "teal"}
            ],
            "edges": [
                ["cat", "tmpl"],
                ["var", "tmpl"],
                ["tmpl", "out"]
            ]
        }
    },
}

# Neutralización estricta de referencias privadas
REPLACEMENTS = [
    (re.compile(r"refaccionaria\s+arsenio", re.I), "entorno comercial"),
    (re.compile(r"refacciones\s+arsenio", re.I), "entorno comercial"),
    (re.compile(r"arsenio\s+it", re.I), "JDA Solutions"),
    (re.compile(r"\barsenio\b", re.I), "JDA"),
    (re.compile(r"\bNYU7262600717\b", re.I), "<SERIAL_RELOJ>"),
    (re.compile(r"\b192\.168\.\d{1,3}\.\d{1,3}\b"), "<IP_LOCAL>"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "contacto@jdasolutions.example"),
]


def neutralize(value: Any) -> str:
    if not value:
        return ""
    text = str(value).strip()
    for pat, repl in REPLACEMENTS:
        text = pat.sub(repl, text)
    return text


def extract_str_or_list(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, (ast.List, ast.Tuple)):
        return [
            elt.value
            for elt in node.elts
            if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
        ]
    return []


def parse_python_metrics(mod_dir: pathlib.Path) -> dict[str, Any]:
    models_new: list[dict[str, Any]] = []
    seen_new: set[str] = set()
    models_ext: set[str] = set()
    controllers: list[dict[str, Any]] = []
    test_files: list[str] = []
    test_methods = 0
    py_lines = 0

    for py_file in sorted(mod_dir.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        rel = py_file.relative_to(mod_dir).as_posix()
        try:
            source = py_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        py_lines += sum(1 for ln in source.splitlines() if ln.strip())

        is_test = rel.startswith("tests/") and py_file.name.startswith("test_")
        if is_test:
            test_files.append(rel)

        try:
            tree = ast.parse(source, filename=rel)
        except SyntaxError:
            continue

        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue

            if is_test:
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                        test_methods += 1
                continue

            # Rutas HTTP en controllers
            if rel.startswith("controllers/"):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        for dec in item.decorator_list:
                            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                                if dec.func.attr == "route" and dec.args:
                                    routes = extract_str_or_list(dec.args[0])
                                    if routes:
                                        controllers.append(
                                            {
                                                "routes": [neutralize(r) for r in routes],
                                                "method": item.name,
                                                "file": rel,
                                            }
                                        )

            # Modelos ORM
            name_val = None
            inherit_vals: list[str] = []
            desc_val = ""
            fields_count = 0
            methods_count = 0

            for stmt in node.body:
                if isinstance(stmt, ast.Assign):
                    for target in stmt.targets:
                        if isinstance(target, ast.Name):
                            if target.id == "_name" and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                                name_val = stmt.value.value
                            elif target.id == "_inherit":
                                inherit_vals.extend(extract_str_or_list(stmt.value))
                            elif target.id == "_description" and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                                desc_val = stmt.value.value
                    # Contar fields.*
                    if isinstance(stmt.value, ast.Call) and isinstance(stmt.value.func, ast.Attribute):
                        if isinstance(stmt.value.func.value, ast.Name) and stmt.value.func.value.id == "fields":
                            fields_count += 1
                elif isinstance(stmt, ast.FunctionDef) and not stmt.name.startswith("__"):
                    methods_count += 1

            is_model = any(
                (isinstance(b, ast.Attribute) and b.attr in {"Model", "TransientModel", "AbstractModel"})
                for b in node.bases
            )
            if not is_model:
                continue

            if name_val and name_val not in seen_new:
                seen_new.add(name_val)
                models_new.append(
                    {
                        "name": name_val,
                        "description": neutralize(desc_val or ast.get_docstring(node) or "").split("\n")[0][:140],
                        "fields": fields_count,
                        "methods": methods_count,
                        "transient": any(
                            isinstance(b, ast.Attribute) and b.attr == "TransientModel"
                            for b in node.bases
                        ),
                    }
                )
            elif not name_val:
                for inh in inherit_vals:
                    models_ext.add(inh)

    models_new.sort(key=lambda m: (m["transient"], m["name"]))
    return {
        "models_new": models_new,
        "models_ext": sorted(models_ext),
        "controllers": controllers,
        "test_files": test_files,
        "test_methods": test_methods,
        "py_lines": py_lines,
    }


def parse_acl(mod_dir: pathlib.Path) -> list[dict[str, Any]]:
    acl_file = mod_dir / "security" / "ir.model.access.csv"
    if not acl_file.exists():
        return []
    rows: list[dict[str, Any]] = []
    try:
        with acl_file.open("r", encoding="utf-8", errors="ignore", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                if not row.get("id") and not row.get("model_id:id"):
                    continue
                rows.append(
                    {
                        "id": neutralize(row.get("id", "")),
                        "model": neutralize(row.get("model_id:id", "").replace("model_", "").replace("_", ".")),
                        "group": neutralize(row.get("group_id:id", "") or "Todos los internos"),
                        "r": row.get("perm_read", "0").strip() == "1",
                        "w": row.get("perm_write", "0").strip() == "1",
                        "c": row.get("perm_create", "0").strip() == "1",
                        "u": row.get("perm_unlink", "0").strip() == "1",
                    }
                )
    except OSError:
        return []
    return rows


def default_architecture(slug: str, category: str, depends: list[str], models_new: list[dict[str, Any]], js_files: list[str]) -> dict[str, Any]:
    dep_label = depends[0] if depends else "base"
    if js_files:
        left_sub = f"OWL / {len(js_files)} JS"
    elif category == "inventario":
        left_sub = "stock / purchase"
    elif category == "ventas":
        left_sub = "sale / account"
    else:
        left_sub = dep_label

    mid_sub = models_new[0]["name"] if models_new else "Extensión ORM"
    right_sub = "Vistas XML / PDF" if category in {"ventas", "inventario"} else "Operación diaria"
    return {
        "nodes": [
            {"id": "in", "label": "Odoo Core", "sub": left_sub, "col": 0, "row": 1, "tone": "neutral"},
            {"id": "mod", "label": slug, "sub": mid_sub, "col": 1, "row": 1, "tone": "primary"},
            {"id": "out", "label": "Salida / UI", "sub": right_sub, "col": 2, "row": 1, "tone": "teal"},
        ],
        "edges": [["in", "mod"], ["mod", "out"]],
    }


def view_inventory(folder, manifest):
    """Only include backend views loaded by the manifest."""
    views = []
    for rel in manifest.get("data", []):
        if not rel.endswith(".xml"):
            continue
        root = ET.parse(folder / rel)
        for rec in root.iter("record"):
            if rec.get("model") != "ir.ui.view":
                continue
            fields = {f.get("name"): f for f in rec.findall("field")}
            if "arch" not in fields or "model" not in fields:
                continue
            kind = next(iter(fields["arch"]), None)
            inherited = "inherit_id" in fields
            views.append({
                "model": (fields["model"].text or "").strip(),
                "type": "extension" if inherited else kind.tag if kind is not None else "view",
                "parent": fields["inherit_id"].get("ref", "") if inherited else "",
                "id": rec.get("id", ""),
            })
    return views


def read_module(mod_dir, slug, cat_id, featured, catalog_set, release=None):
    manifest_path = mod_dir / "__manifest__.py"
    if not manifest_path.exists():
        raise SystemExit(f"Falta __manifest__.py en {slug}")

    manifest = ast.literal_eval(manifest_path.read_text(encoding="utf-8"))
    py = parse_python_metrics(mod_dir)
    acl = parse_acl(mod_dir)

    js_files = sorted(
        p.relative_to(mod_dir).as_posix()
        for p in mod_dir.rglob("*.js")
        if "static/" in p.relative_to(mod_dir).as_posix()
    )
    qweb_files = sorted(
        p.relative_to(mod_dir).as_posix()
        for p in mod_dir.rglob("*.xml")
        if "static/" in p.relative_to(mod_dir).as_posix()
    )
    xml_views = sorted(
        p.relative_to(mod_dir).as_posix()
        for p in mod_dir.rglob("*.xml")
        if p.relative_to(mod_dir).parts[0] in {"views", "wizard", "data"}
    )
    report_files = sorted(
        p.relative_to(mod_dir).as_posix()
        for p in mod_dir.rglob("*.xml")
        if p.relative_to(mod_dir).parts[0] == "report"
    )
    security_xml = sorted(
        p.relative_to(mod_dir).as_posix()
        for p in (mod_dir / "security").glob("*.xml")
    ) if (mod_dir / "security").exists() else []

    depends = [str(d) for d in manifest.get("depends", [])]
    internal_depends = [d for d in depends if d in catalog_set]
    external_depends = [
        {"slug": d, **EXTERNAL_DEPENDS[d]}
        for d in depends
        if d in EXTERNAL_DEPENDS
    ]
    ed = EDITORIAL.get(slug, {})

    if release:
        ed = {
            "title": "IoT Box Community",
            "apps_url": f"https://apps.odoo.com/apps/modules/{release}.0/{slug}",
            "apps_downloads": 303 if release == "17" else None,
            "tagline": f"Conecta dispositivos, supervisa estaciones y gestiona la impresión remota desde Odoo {release} Community.",
            "overview": [
                f"En Odoo {release}, una estación IoT sirve de enlace entre la base de datos y los dispositivos de tu red. Un agente externo registra la estación y comunica su disponibilidad a Odoo.",
                "Cuando envías una impresión, el trabajo queda en la cola hasta que el agente lo recoge. El agente comunica el resultado para que puedas distinguir los trabajos pendientes de los completados o fallidos."
            ],
            "highlights": [
                "Registro de estaciones mediante token y seguimiento de la última conexión.",
                "Sincronización de dispositivos desde el agente externo.",
                "Consulta de la cola, reintento y cancelación de trabajos de documentos.",
                "Prueba de conexión y envío de una página de prueba."
            ],
            "usage_steps": [
                f"Instala community_iot_box de la rama {release}.0 en Odoo {release} Community.",
                "Crea una estación y genera su token. Configura el agente externo con la dirección de Odoo y los datos de registro.",
                "Comprueba la conexión y revisa los dispositivos sincronizados.",
                "Selecciona una impresora, envía una página de prueba y comprueba el resultado en la cola."
            ],
            "architecture": {
                "nodes": [
                    {"id":"box","label":"Odoo " + release,"sub":"Cola de trabajos","col":0,"row":0,"tone":"primary"},
                    {"id":"agent","label":"Agente IoT","sub":"Registro y consulta","col":1,"row":0,"tone":"teal"},
                    {"id":"device","label":"Impresora","sub":"Dispositivo local","col":2,"row":0,"tone":"neutral"}
                ],
                "edges":[["box","agent"],["agent","device"]]
            }
        }

    title = neutralize(ed.get("title") or manifest.get("name") or slug)
    tagline = neutralize(ed.get("tagline") or manifest.get("summary") or "")
    overview = [neutralize(p) for p in ed.get("overview", [])]
    if not overview:
        raw_desc = neutralize(manifest.get("description") or manifest.get("summary") or "")
        if raw_desc:
            overview = [raw_desc]

    highlights = [neutralize(h) for h in ed.get("highlights", [])]
    usage_steps = [neutralize(s) for s in ed.get("usage_steps", [])]
    deploy_notes = neutralize(ed.get("deploy_notes", ""))
    architecture = ed.get("architecture") or default_architecture(
        slug, cat_id, depends, py["models_new"], js_files
    )

    # CLI commands
    update_pkgs = f"{slug},pos_origin_cashier" if slug == "pos_abonos_cuenta_cliente" else slug
    cli = {
        "install": f"odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i {slug} --stop-after-init",
        "update": f"odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u {update_pkgs} --stop-after-init",
        "test": (
            f"odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /{slug} --stop-after-init"
            if py["test_files"]
            else ""
        ),
    }

    branch = f"{release}.0" if release in {"17", "18", "19"} else "17.0"
    repo_base = "https://github.com/julesprog963-stack/odoo-modulos-jda"
    license_str = "AGPL-3" if slug in {"product_pricelist_brand_rule", "pos_quotation_receipt"} else "LGPL-3"
    return (
        {
            "slug": slug,
            "category": cat_id,
            "featured": featured,
            "title": title,
            "tagline": tagline,
            "version": str(manifest.get("version", "17.0.1.0.0")),
            "license": license_str,
            "author": AUTHOR,
            "application": bool(manifest.get("application", False)),
            "depends": depends,
            "internal_depends": internal_depends,
            "external_depends": external_depends,
            "companions": ed.get("companions", []),
            "apps_url": ed.get("apps_url", ""),
            "apps_downloads": ed.get("apps_downloads"),
            "overview": overview,
            "highlights": highlights,
            "usage_steps": usage_steps,
            "deploy_notes": deploy_notes,
            "architecture": architecture,
            "models_new": py["models_new"],
            "models_ext": py["models_ext"],
            "controllers": py["controllers"],
            "js_files": js_files,
            "qweb_files": qweb_files,
            "xml_views": xml_views,
            "views": view_inventory(mod_dir, manifest),
            "report_files": report_files,
            "security_xml": security_xml,
            "acl": acl,
            "test_files": py["test_files"],
            "test_methods": py["test_methods"],
            "py_lines": py["py_lines"],
            "branch": branch,
            "repo_url": f"{repo_base}/tree/{branch}/{slug}",
            "zip_url": f"{repo_base}/releases/download/{branch}-latest/{slug}.zip",
            "cli": cli,
        }
    )

def build() -> None:
    if not ADDONS_ROOT.exists():
        raise SystemExit(f"No existe el directorio de addons: {ADDONS_ROOT}")

    catalog_set = {slug for slug, _, _ in MODULE_PLAN}
    modules_out: list[dict[str, Any]] = []

    for slug, cat_id, featured in MODULE_PLAN:
        mod_dir = MODULE_ROOT_OVERRIDES.get(slug, ADDONS_ROOT) / slug
        def extract(folder, release=None):
            return read_module(folder, slug, cat_id, featured, catalog_set, release)

        base = extract(mod_dir)
        if slug == "community_iot_box":
            ports = {}
            for major in ("17", "18", "19"):
                suffix = "" if major == "17" else "_" + major
                folder = pathlib.Path.home() / "Escritorio" / ("Iot_box_community" + suffix) / slug
                port = extract(folder, major)
                if not port["version"].startswith(major + "."):
                    raise ValueError(f"Versión incorrecta en {folder}")
                ports[major] = port
            if base["version"] != ports["17"]["version"]:
                ports["local"] = base
            base = {**ports["17"], "ports": ports}
        modules_out.append(base)

    payload = {
        "meta": {
            "title": "Documentación de Módulos Odoo 17 Community",
            "brand": "JDA Solutions",
            "author": AUTHOR,
            "odoo_version": "17.0 Community",
            "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda",
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "total_modules": len(modules_out),
            "featured_count": sum(1 for m in modules_out if m["featured"]),
        },
        "categories": CATEGORIES,
        "modules": modules_out,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "modules.json"
    js_path = OUT_DIR / "modules.js"
    json_text = json.dumps(payload, ensure_ascii=False, indent=2)
    json_path.write_text(json_text, encoding="utf-8")
    js_path.write_text(f"window.ODOO_DOCS_CATALOG = {json_text};\n", encoding="utf-8")

    from build_seo import build_seo
    build_seo(payload)
    updated_assets = update_index_asset_hashes(OUT_DIR.parent)
    print(f"OK: {len(modules_out)} módulos generados -> {json_path} y {js_path}")
    print(f"    Destacados: {payload['meta']['featured_count']} | Con JS/OWL: {sum(1 for m in modules_out if m['js_files'])} | Con pruebas: {sum(1 for m in modules_out if m['test_files'])}")
    print(f"    Cache-bust automático en index.html: {updated_assets} recursos actualizados")


def update_index_asset_hashes(portal_root: pathlib.Path) -> int:
    """Actualiza ?v=<sha8> en index.html usando el hash SHA-256 real de cada CSS/JS."""
    index_path = portal_root / "index.html"
    if not index_path.is_file():
        return 0
    text = index_path.read_text(encoding="utf-8")
    count = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal count
        prefix, rel_path, suffix = match.group(1), match.group(2), match.group(3)
        asset_path = portal_root / rel_path
        if not asset_path.is_file():
            return match.group(0)
        digest = hashlib.sha256(asset_path.read_bytes()).hexdigest()[:8]
        count += 1
        return f"{prefix}{rel_path}?v={digest}{suffix}"

    new_text = re.sub(
        r'((?:href|src)=")([A-Za-z0-9_./-]+\.(?:css|js))(?:\?v=[^"]*)?(")',
        _replace,
        text,
    )
    if new_text != text:
        index_path.write_text(new_text, encoding="utf-8")
    return count


if __name__ == "__main__":
    build()
