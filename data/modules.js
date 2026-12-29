window.ODOO_DOCS_CATALOG = {
  "meta": {
    "title": "Documentación de Módulos Odoo 17 Community",
    "brand": "JDA Solutions",
    "author": "Julio César Arias Gaytán · JDA Solutions",
    "odoo_version": "17.0 Community",
    "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda",
    "generated_at": "2026-12-29",
    "total_modules": 37,
    "featured_count": 6
  },
  "categories": [
    {
      "id": "rrhh",
      "name": "RR. HH. y Nómina",
      "description": "Nómina semanal para Odoo Community, control de retardos, vacaciones LFT y biometría ADMS."
    },
    {
      "id": "pos",
      "name": "Punto de Venta",
      "description": "Extensiones operativas, crédito, garantías, devoluciones, sincronización delta y tickets en POS."
    },
    {
      "id": "inventario",
      "name": "Inventario y Compras",
      "description": "Conteo físico ciego, etiquetas masivas, importación desde Excel, UoM por proveedor y recepciones."
    },
    {
      "id": "ventas",
      "name": "Ventas y Facturación",
      "description": "Reglas de listas de precios, tickets de pago desde facturación y formatos compactos de cotización."
    },
    {
      "id": "iot",
      "name": "IoT e Impresión",
      "description": "Gestión de IoT Boxes para Odoo Community y puentes de impresión para POS y Ventas."
    },
    {
      "id": "web",
      "name": "Sitio Web",
      "description": "Multimedia, videos MP4 locales y mejoras visuales para el editor de Odoo Website."
    }
  ],
  "modules": [
    {
      "slug": "hr_pago_horas",
      "category": "rrhh",
      "featured": true,
      "title": "Nómina Semanal por Horas y Retardos",
      "tagline": "Aplicación completa de nómina semanal para Odoo 17 Community (6,276 líneas): LFT Art. 76/77/87/89, retardos (Panes), fondo común, festivos, préstamos POS y tickets PDF de 58 mm.",
      "version": "17.0.1.13.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": true,
      "depends": [
        "hr",
        "hr_attendance",
        "hr_holidays",
        "hr_zk_adms",
        "pos_abonos_cuenta_cliente"
      ],
      "internal_depends": [
        "hr_zk_adms",
        "pos_abonos_cuenta_cliente"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "zk",
            "label": "Asistencias ADMS",
            "sub": "hr_zk_adms",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "vac",
            "label": "Vacaciones LFT",
            "sub": "hr.leave (Art.76/77)",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "pos",
            "label": "Préstamos POS",
            "sub": "pos.customer.account",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "hub",
            "label": "Nómina Semanal",
            "sub": "hr.nomina.semana",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "rec",
            "label": "Recibo + ⋮ OWL",
            "sub": "btree_gist / pagos",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "panes",
            "label": "Fondo Panes",
            "sub": "hr.panes.corte",
            "col": 2,
            "row": 2,
            "tone": "teal"
          },
          {
            "id": "pdf",
            "label": "Tickets 58 mm",
            "sub": "Nómina / Aguinaldo",
            "col": 3,
            "row": 1,
            "tone": "neutral"
          }
        ],
        "edges": [
          [
            "zk",
            "hub"
          ],
          [
            "vac",
            "hub"
          ],
          [
            "pos",
            "rec"
          ],
          [
            "hub",
            "rec"
          ],
          [
            "hub",
            "panes"
          ],
          [
            "rec",
            "pdf"
          ],
          [
            "panes",
            "pdf"
          ]
        ]
      },
      "models_new": [
        {
          "name": "hr.aguinaldo",
          "description": "Cálculo Anual de Aguinaldo",
          "fields": 15,
          "methods": 8,
          "transient": false
        },
        {
          "name": "hr.aguinaldo.linea",
          "description": "Recibo Individual de Aguinaldo",
          "fields": 25,
          "methods": 5,
          "transient": false
        },
        {
          "name": "hr.empleado.bono.programado",
          "description": "Bono o Deducción Programada por Empleado",
          "fields": 12,
          "methods": 2,
          "transient": false
        },
        {
          "name": "hr.empleado.horario.vigencia",
          "description": "Horario Temporal por Rango de Fechas",
          "fields": 5,
          "methods": 1,
          "transient": false
        },
        {
          "name": "hr.nomina.semana",
          "description": "Nómina Semanal",
          "fields": 28,
          "methods": 21,
          "transient": false
        },
        {
          "name": "hr.nomina.semana.festivo",
          "description": "Confirmación de Día Festivo en Nómina",
          "fields": 5,
          "methods": 1,
          "transient": false
        },
        {
          "name": "hr.pago.empleado",
          "description": "Recibo de Nómina por Horas",
          "fields": 41,
          "methods": 30,
          "transient": false
        },
        {
          "name": "hr.pago.empleado.abono",
          "description": "Abono a Préstamo / Pieza desde Nómina",
          "fields": 18,
          "methods": 6,
          "transient": false
        },
        {
          "name": "hr.pago.empleado.ajuste",
          "description": "Otro bono o deducción de nómina",
          "fields": 7,
          "methods": 4,
          "transient": false
        },
        {
          "name": "hr.pago.empleado.linea",
          "description": "Detalle diario de nómina por horas",
          "fields": 36,
          "methods": 9,
          "transient": false
        },
        {
          "name": "hr.panes.corte",
          "description": "Corte y Reparto de Panes (Fondo Común)",
          "fields": 14,
          "methods": 11,
          "transient": false
        },
        {
          "name": "hr.panes.corte.linea",
          "description": "Reparto Individual de Panes",
          "fields": 9,
          "methods": 0,
          "transient": false
        },
        {
          "name": "hr.retardo.dia.horas",
          "description": "Horas Pagables Fijas por Día",
          "fields": 4,
          "methods": 1,
          "transient": false
        },
        {
          "name": "hr.retardo.escala",
          "description": "Escalón de Regla de Retardo",
          "fields": 10,
          "methods": 1,
          "transient": false
        },
        {
          "name": "hr.retardo.regla",
          "description": "Regla de Retardos y Salidas Tempranas",
          "fields": 12,
          "methods": 7,
          "transient": false
        },
        {
          "name": "hr.vacaciones.escala",
          "description": "Escalón de Antigüedad de Vacaciones (LFT Art. 76)",
          "fields": 6,
          "methods": 1,
          "transient": false
        },
        {
          "name": "hr.vacaciones.regla",
          "description": "Regla de Vacaciones (LFT)",
          "fields": 12,
          "methods": 7,
          "transient": false
        },
        {
          "name": "hr.nomina.confirmar.festivo.wizard",
          "description": "Confirmar Aplicación de Días Festivos en Nómina",
          "fields": 3,
          "methods": 1,
          "transient": true
        },
        {
          "name": "hr.nomina.confirmar.festivo.wizard.line",
          "description": "Línea de Confirmación de Día Festivo",
          "fields": 5,
          "methods": 0,
          "transient": true
        },
        {
          "name": "hr.pago.aplicar.dia.wizard",
          "description": "Marcar Vacaciones o Día Festivo desde el Recibo",
          "fields": 10,
          "methods": 2,
          "transient": true
        },
        {
          "name": "hr.pago.generar.wizard",
          "description": "Generar Nómina Semanal",
          "fields": 6,
          "methods": 4,
          "transient": true
        },
        {
          "name": "hr.vacaciones.generar.wizard",
          "description": "Calcular Asignaciones de Vacaciones LFT",
          "fields": 4,
          "methods": 1,
          "transient": true
        }
      ],
      "models_ext": [
        "hr.attendance",
        "hr.employee",
        "hr.leave",
        "hr.leave.allocation",
        "hr.leave.type",
        "pos.customer.account",
        "resource.calendar.leaves"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/dia_acciones_field.js"
      ],
      "qweb_files": [
        "static/src/xml/dia_acciones_field.xml"
      ],
      "xml_views": [
        "data/festivos_lft_data.xml",
        "data/nomina_sequence.xml",
        "data/vacaciones_data.xml",
        "views/aguinaldo_views.xml",
        "views/hr_employee_views.xml",
        "views/nomina_menus.xml",
        "views/nomina_semana_views.xml",
        "views/pago_empleado_views.xml",
        "views/panes_corte_views.xml",
        "views/pos_customer_account_emp_views.xml",
        "views/retardo_regla_views.xml",
        "views/vacaciones_views.xml",
        "wizard/aplicar_dia_wizard_views.xml",
        "wizard/confirmar_festivo_wizard_views.xml",
        "wizard/generar_nomina_wizard_views.xml",
        "wizard/generar_vacaciones_wizard_views.xml"
      ],
      "views": [
        {
          "model": "hr.retardo.regla",
          "type": "tree",
          "parent": "",
          "id": "view_hr_retardo_regla_tree"
        },
        {
          "model": "hr.retardo.regla",
          "type": "form",
          "parent": "",
          "id": "view_hr_retardo_regla_form"
        },
        {
          "model": "hr.vacaciones.regla",
          "type": "tree",
          "parent": "",
          "id": "view_hr_vacaciones_regla_tree"
        },
        {
          "model": "hr.vacaciones.regla",
          "type": "form",
          "parent": "",
          "id": "view_hr_vacaciones_regla_form"
        },
        {
          "model": "resource.calendar.leaves",
          "type": "tree",
          "parent": "",
          "id": "view_hr_festivos_lft_tree"
        },
        {
          "model": "hr.leave.type",
          "type": "extension",
          "parent": "hr_holidays.edit_holiday_status_form",
          "id": "view_hr_leave_type_form_inherit_lft"
        },
        {
          "model": "hr.leave.allocation",
          "type": "extension",
          "parent": "hr_holidays.hr_leave_allocation_view_form_manager",
          "id": "view_hr_leave_allocation_form_manager_inherit_lft"
        },
        {
          "model": "hr.leave",
          "type": "extension",
          "parent": "hr_holidays.hr_leave_view_form",
          "id": "view_hr_leave_form_inherit_lft"
        },
        {
          "model": "hr.employee",
          "type": "extension",
          "parent": "hr.view_employee_form",
          "id": "view_employee_form_inherit_pago_horas"
        },
        {
          "model": "hr.empleado.bono.programado",
          "type": "tree",
          "parent": "",
          "id": "view_hr_empleado_bono_programado_tree"
        },
        {
          "model": "pos.customer.account",
          "type": "extension",
          "parent": "pos_abonos_cuenta_cliente.view_pos_customer_account_search",
          "id": "view_pos_customer_account_search_inherit_emp"
        },
        {
          "model": "hr.pago.empleado",
          "type": "tree",
          "parent": "",
          "id": "view_hr_pago_empleado_tree"
        },
        {
          "model": "hr.pago.empleado",
          "type": "form",
          "parent": "",
          "id": "view_hr_pago_empleado_form"
        },
        {
          "model": "hr.pago.empleado",
          "type": "search",
          "parent": "",
          "id": "view_hr_pago_empleado_search"
        },
        {
          "model": "hr.nomina.semana",
          "type": "tree",
          "parent": "",
          "id": "view_hr_nomina_semana_tree"
        },
        {
          "model": "hr.nomina.semana",
          "type": "form",
          "parent": "",
          "id": "view_hr_nomina_semana_form"
        },
        {
          "model": "hr.nomina.semana",
          "type": "search",
          "parent": "",
          "id": "view_hr_nomina_semana_search"
        },
        {
          "model": "hr.panes.corte",
          "type": "tree",
          "parent": "",
          "id": "view_hr_panes_corte_tree"
        },
        {
          "model": "hr.panes.corte",
          "type": "form",
          "parent": "",
          "id": "view_hr_panes_corte_form"
        },
        {
          "model": "hr.panes.corte",
          "type": "search",
          "parent": "",
          "id": "view_hr_panes_corte_search"
        },
        {
          "model": "hr.aguinaldo",
          "type": "tree",
          "parent": "",
          "id": "view_hr_aguinaldo_tree"
        },
        {
          "model": "hr.aguinaldo",
          "type": "form",
          "parent": "",
          "id": "view_hr_aguinaldo_form"
        },
        {
          "model": "hr.aguinaldo",
          "type": "search",
          "parent": "",
          "id": "view_hr_aguinaldo_search"
        },
        {
          "model": "hr.pago.generar.wizard",
          "type": "form",
          "parent": "",
          "id": "view_hr_pago_generar_wizard_form"
        },
        {
          "model": "hr.vacaciones.generar.wizard",
          "type": "form",
          "parent": "",
          "id": "view_hr_vacaciones_generar_wizard_form"
        },
        {
          "model": "hr.pago.aplicar.dia.wizard",
          "type": "form",
          "parent": "",
          "id": "view_hr_pago_aplicar_dia_wizard_form"
        },
        {
          "model": "hr.nomina.confirmar.festivo.wizard",
          "type": "form",
          "parent": "",
          "id": "view_hr_nomina_confirmar_festivo_wizard_form"
        }
      ],
      "report_files": [
        "report/aguinaldo_ticket_report.xml",
        "report/nomina_ticket_report.xml"
      ],
      "security_xml": [
        "security/nomina_security.xml"
      ],
      "acl": [
        {
          "id": "access_hr_retardo_regla_user",
          "model": "hr.retardo.regla",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_hr_retardo_regla_manager",
          "model": "hr.retardo.regla",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_retardo_escala_user",
          "model": "hr.retardo.escala",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_retardo_escala_manager",
          "model": "hr.retardo.escala",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_retardo_dia_horas_user",
          "model": "hr.retardo.dia.horas",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_retardo_dia_horas_manager",
          "model": "hr.retardo.dia.horas",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_vacaciones_regla_user",
          "model": "hr.vacaciones.regla",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_hr_vacaciones_regla_manager",
          "model": "hr.vacaciones.regla",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_vacaciones_escala_user",
          "model": "hr.vacaciones.escala",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_vacaciones_escala_manager",
          "model": "hr.vacaciones.escala",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_vacaciones_generar_wizard_user",
          "model": "hr.vacaciones.generar.wizard",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_aplicar_dia_wizard_user",
          "model": "hr.pago.aplicar.dia.wizard",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_nomina_semana_festivo_user",
          "model": "hr.nomina.semana.festivo",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_nomina_semana_festivo_manager",
          "model": "hr.nomina.semana.festivo",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_nomina_confirmar_festivo_wizard_user",
          "model": "hr.nomina.confirmar.festivo.wizard",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_nomina_confirmar_festivo_wizard_line_user",
          "model": "hr.nomina.confirmar.festivo.wizard.line",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_empleado_horario_vigencia_user",
          "model": "hr.empleado.horario.vigencia",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_empleado_horario_vigencia_manager",
          "model": "hr.empleado.horario.vigencia",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_empleado_bono_programado_user",
          "model": "hr.empleado.bono.programado",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_empleado_bono_programado_manager",
          "model": "hr.empleado.bono.programado",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_user",
          "model": "hr.pago.empleado",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_hr_pago_empleado_manager",
          "model": "hr.pago.empleado",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_nomina_semana_user",
          "model": "hr.nomina.semana",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_hr_nomina_semana_manager",
          "model": "hr.nomina.semana",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_aguinaldo_user",
          "model": "hr.aguinaldo",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_hr_aguinaldo_manager",
          "model": "hr.aguinaldo",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_aguinaldo_linea_user",
          "model": "hr.aguinaldo.linea",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_aguinaldo_linea_manager",
          "model": "hr.aguinaldo.linea",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_panes_corte_user",
          "model": "hr.panes.corte",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_hr_panes_corte_manager",
          "model": "hr.panes.corte",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_panes_corte_linea_user",
          "model": "hr.panes.corte.linea",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_panes_corte_linea_manager",
          "model": "hr.panes.corte.linea",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_linea_user",
          "model": "hr.pago.empleado.linea",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_linea_manager",
          "model": "hr.pago.empleado.linea",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_abono_user",
          "model": "hr.pago.empleado.abono",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_abono_manager",
          "model": "hr.pago.empleado.abono",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_ajuste_user",
          "model": "hr.pago.empleado.ajuste",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_empleado_ajuste_manager",
          "model": "hr.pago.empleado.ajuste",
          "group": "hr.group_hr_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_hr_pago_generar_wizard_user",
          "model": "hr.pago.generar.wizard",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_customer_account_hr_user",
          "model": "pos.abonos.cuenta.cliente.pos.customer.account",
          "group": "hr.group_hr_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_customer_account_payment_hr_user",
          "model": "pos.abonos.cuenta.cliente.pos.customer.account.payment",
          "group": "hr.group_hr_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        }
      ],
      "test_files": [
        "tests/test_aguinaldo.py",
        "tests/test_pago_horas.py",
        "tests/test_panes_corte.py",
        "tests/test_vacaciones_lft.py"
      ],
      "test_methods": 37,
      "py_lines": 8104,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/hr_pago_horas",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/hr_pago_horas.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i hr_pago_horas --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u hr_pago_horas --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /hr_pago_horas --stop-after-init"
      }
    },
    {
      "slug": "hr_zk_adms",
      "category": "rrhh",
      "featured": true,
      "title": "ZKTeco ADMS Asistencia Biométrica",
      "tagline": "Recepción en tiempo real de checadas ZKTeco vía ADMS Push (7 endpoints /iclock/*), Panel de asistencias OWL y widget legible en español.",
      "version": "17.0.1.0.9",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "hr",
        "hr_attendance"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "dev",
            "label": "Reloj ZKTeco",
            "sub": "ADMS Push HTTP",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "ctrl",
            "label": "7 Endpoints",
            "sub": "/iclock/*",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "log",
            "label": "Bitácora Raw",
            "sub": "zk.attendance.log",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "map",
            "label": "Mapeo / Cmds",
            "sub": "zk.device.user/cmd",
            "col": 2,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "att",
            "label": "Asistencias",
            "sub": "hr.attendance",
            "col": 3,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "ui",
            "label": "Panel OWL + Bus",
            "sub": "zk_readable_datetime",
            "col": 3,
            "row": 2,
            "tone": "neutral"
          }
        ],
        "edges": [
          [
            "dev",
            "ctrl"
          ],
          [
            "ctrl",
            "log"
          ],
          [
            "ctrl",
            "map"
          ],
          [
            "log",
            "att"
          ],
          [
            "map",
            "att"
          ],
          [
            "att",
            "ui"
          ]
        ]
      },
      "models_new": [
        {
          "name": "zk.attendance.log",
          "description": "Bitácora de Checadas Biométricas ZKTeco",
          "fields": 18,
          "methods": 11,
          "transient": false
        },
        {
          "name": "zk.device",
          "description": "Checador Biométrico ZKTeco (ADMS)",
          "fields": 28,
          "methods": 13,
          "transient": false
        },
        {
          "name": "zk.device.command",
          "description": "Cola de Comandos ADMS ZKTeco",
          "fields": 6,
          "methods": 0,
          "transient": false
        },
        {
          "name": "zk.device.user",
          "description": "Usuario Registrado en Checador ZKTeco",
          "fields": 10,
          "methods": 7,
          "transient": false
        }
      ],
      "models_ext": [
        "hr.attendance",
        "hr.employee"
      ],
      "controllers": [
        {
          "routes": [
            "/iclock/cdata"
          ],
          "method": "iclock_cdata",
          "file": "controllers/iclock.py"
        },
        {
          "routes": [
            "/iclock/getrequest"
          ],
          "method": "iclock_getrequest",
          "file": "controllers/iclock.py"
        },
        {
          "routes": [
            "/iclock/devicecmd"
          ],
          "method": "iclock_devicecmd",
          "file": "controllers/iclock.py"
        },
        {
          "routes": [
            "/iclock/registry"
          ],
          "method": "iclock_registry",
          "file": "controllers/iclock.py"
        },
        {
          "routes": [
            "/iclock/push"
          ],
          "method": "iclock_push",
          "file": "controllers/iclock.py"
        },
        {
          "routes": [
            "/iclock/ping"
          ],
          "method": "iclock_ping",
          "file": "controllers/iclock.py"
        },
        {
          "routes": [
            "/iclock/querydata"
          ],
          "method": "iclock_querydata",
          "file": "controllers/iclock.py"
        }
      ],
      "js_files": [
        "static/src/js/attendance_dashboard.js",
        "static/src/js/readable_datetime_field.js"
      ],
      "qweb_files": [
        "static/src/xml/attendance_dashboard.xml",
        "static/src/xml/readable_datetime_field.xml"
      ],
      "xml_views": [
        "views/hr_attendance_views.xml",
        "views/hr_employee_views.xml",
        "views/zk_attendance_dashboard_views.xml",
        "views/zk_attendance_log_views.xml",
        "views/zk_device_user_views.xml",
        "views/zk_device_views.xml",
        "views/zk_menus.xml"
      ],
      "views": [
        {
          "model": "zk.device",
          "type": "tree",
          "parent": "",
          "id": "view_zk_device_tree"
        },
        {
          "model": "zk.device",
          "type": "form",
          "parent": "",
          "id": "view_zk_device_form"
        },
        {
          "model": "zk.device.user",
          "type": "tree",
          "parent": "",
          "id": "view_zk_device_user_tree"
        },
        {
          "model": "zk.device.user",
          "type": "form",
          "parent": "",
          "id": "view_zk_device_user_form"
        },
        {
          "model": "zk.device.user",
          "type": "search",
          "parent": "",
          "id": "view_zk_device_user_search"
        },
        {
          "model": "zk.attendance.log",
          "type": "tree",
          "parent": "",
          "id": "view_zk_attendance_log_tree"
        },
        {
          "model": "zk.attendance.log",
          "type": "form",
          "parent": "",
          "id": "view_zk_attendance_log_form"
        },
        {
          "model": "zk.attendance.log",
          "type": "search",
          "parent": "",
          "id": "view_zk_attendance_log_search"
        },
        {
          "model": "hr.employee",
          "type": "extension",
          "parent": "hr.view_employee_form",
          "id": "view_employee_form_inherit_zk_adms"
        },
        {
          "model": "hr.attendance",
          "type": "extension",
          "parent": "hr_attendance.view_attendance_tree",
          "id": "view_attendance_tree_inherit_zk_adms"
        },
        {
          "model": "hr.attendance",
          "type": "extension",
          "parent": "hr_attendance.hr_attendance_view_form",
          "id": "hr_attendance_view_form_inherit_zk_adms"
        },
        {
          "model": "hr.attendance",
          "type": "extension",
          "parent": "hr_attendance.hr_attendance_view_filter",
          "id": "hr_attendance_view_filter_inherit_zk_adms"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/zk_security.xml"
      ],
      "acl": [
        {
          "id": "access_zk_device_manager",
          "model": "zk.device",
          "group": "hr_attendance.group_hr_attendance_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_zk_device_officer",
          "model": "zk.device",
          "group": "hr_attendance.group_hr_attendance_officer",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_zk_device_command_manager",
          "model": "zk.device.command",
          "group": "hr_attendance.group_hr_attendance_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_zk_device_command_officer",
          "model": "zk.device.command",
          "group": "hr_attendance.group_hr_attendance_officer",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_zk_device_user_manager",
          "model": "zk.device.user",
          "group": "hr_attendance.group_hr_attendance_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_zk_device_user_officer",
          "model": "zk.device.user",
          "group": "hr_attendance.group_hr_attendance_officer",
          "r": true,
          "w": true,
          "c": false,
          "u": false
        },
        {
          "id": "access_zk_device_user_hr_user",
          "model": "zk.device.user",
          "group": "hr.group_hr_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_zk_attendance_log_manager",
          "model": "zk.attendance.log",
          "group": "hr_attendance.group_hr_attendance_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_zk_attendance_log_officer",
          "model": "zk.attendance.log",
          "group": "hr_attendance.group_hr_attendance_officer",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        }
      ],
      "test_files": [
        "tests/test_zk_adms.py"
      ],
      "test_methods": 10,
      "py_lines": 2021,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/hr_zk_adms",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/hr_zk_adms.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i hr_zk_adms --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u hr_zk_adms --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /hr_zk_adms --stop-after-init"
      }
    },
    {
      "slug": "pos_abonos_cuenta_cliente",
      "category": "pos",
      "featured": true,
      "title": "Abonos y Préstamos en Cuenta de Cliente",
      "tagline": "Control de saldos POS, préstamos con cuota acordada, abonos externos/nómina y saldos a favor por devolución en Punto de Venta.",
      "version": "17.0.1.0.12",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "pos_vales_de_devolucion",
        "pos_customer_signature",
        "pos_origin_cashier"
      ],
      "internal_depends": [
        "pos_vales_de_devolucion",
        "pos_customer_signature",
        "pos_origin_cashier"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pos",
            "label": "Caja POS",
            "sub": "Abonos pendientes",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "dev",
            "label": "Devolución",
            "sub": "refund.credit",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "nom",
            "label": "Nómina / Externo",
            "sub": "manual_reference",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "acc",
            "label": "Cuenta / Préstamo",
            "sub": "pos.customer.account",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "mov",
            "label": "Abonos (CHECK)",
            "sub": "payment_origin + lock",
            "col": 2,
            "row": 1,
            "tone": "teal"
          },
          {
            "id": "rep",
            "label": "Ticket / Reporte",
            "sub": "Sin inflar ventas",
            "col": 3,
            "row": 1,
            "tone": "neutral"
          }
        ],
        "edges": [
          [
            "pos",
            "acc"
          ],
          [
            "dev",
            "mov"
          ],
          [
            "nom",
            "mov"
          ],
          [
            "acc",
            "mov"
          ],
          [
            "mov",
            "rep"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.customer.account",
          "description": "Saldo de cuenta de cliente del POS",
          "fields": 16,
          "methods": 17,
          "transient": false
        },
        {
          "name": "pos.customer.account.payment",
          "description": "Abono a cuenta de cliente desde POS",
          "fields": 13,
          "methods": 1,
          "transient": false
        },
        {
          "name": "pos.customer.refund.credit",
          "description": "Saldo a favor por devolución",
          "fields": 8,
          "methods": 12,
          "transient": false
        }
      ],
      "models_ext": [
        "pos.config",
        "pos.customer.account.payment",
        "pos.order",
        "pos.order.line",
        "pos.payment.method",
        "pos.session",
        "report.pos.order",
        "res.config.settings"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/customer_account.js",
        "static/src/js/refund_credit.js",
        "static/src/js/refund_order_cleanup.js",
        "static/src/js/refund_voucher.js"
      ],
      "qweb_files": [
        "static/src/xml/customer_account.xml",
        "static/src/xml/refund_credit.xml"
      ],
      "xml_views": [
        "data/customer_account_product.xml",
        "views/pos_config_views.xml",
        "views/pos_customer_account_menus.xml",
        "views/pos_customer_account_views.xml",
        "views/pos_payment_method_views.xml",
        "views/refund_credit_views.xml",
        "views/res_config_settings_views.xml"
      ],
      "views": [
        {
          "model": "pos.payment.method",
          "type": "extension",
          "parent": "point_of_sale.pos_payment_method_view_form",
          "id": "pos_payment_method_view_form_customer_account"
        },
        {
          "model": "pos.payment.method",
          "type": "extension",
          "parent": "point_of_sale.pos_payment_method_view_tree",
          "id": "pos_payment_method_view_tree_customer_account"
        },
        {
          "model": "pos.config",
          "type": "extension",
          "parent": "point_of_sale.pos_config_view_form",
          "id": "pos_config_view_form_customer_account"
        },
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "point_of_sale.res_config_settings_view_form",
          "id": "res_config_settings_view_form_customer_account"
        },
        {
          "model": "pos.customer.account",
          "type": "tree",
          "parent": "",
          "id": "view_pos_customer_account_tree"
        },
        {
          "model": "pos.customer.account",
          "type": "form",
          "parent": "",
          "id": "view_pos_customer_account_form"
        },
        {
          "model": "pos.customer.account",
          "type": "search",
          "parent": "",
          "id": "view_pos_customer_account_search"
        },
        {
          "model": "pos.customer.refund.credit",
          "type": "tree",
          "parent": "",
          "id": "refund_credit_tree"
        },
        {
          "model": "pos.customer.refund.credit",
          "type": "form",
          "parent": "",
          "id": "refund_credit_form"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/pos_customer_account_security.xml"
      ],
      "acl": [
        {
          "id": "access_pos_customer_account_user",
          "model": "pos.customer.account",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_customer_account_manager",
          "model": "pos.customer.account",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_customer_account_payment_user",
          "model": "pos.customer.account.payment",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_customer_account_payment_manager",
          "model": "pos.customer.account.payment",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_refund_credit_user",
          "model": "pos.customer.refund.credit",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        }
      ],
      "test_files": [
        "tests/test_customer_account.py",
        "tests/test_refund_credit.py"
      ],
      "test_methods": 24,
      "py_lines": 1642,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_abonos_cuenta_cliente",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_abonos_cuenta_cliente.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_abonos_cuenta_cliente --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_abonos_cuenta_cliente,pos_origin_cashier --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_abonos_cuenta_cliente --stop-after-init"
      }
    },
    {
      "slug": "pos_encargos",
      "category": "pos",
      "featured": true,
      "title": "POS Encargos de Productos",
      "tagline": "Plataforma completa (10,929 líneas) de encargos de piezas no catalogadas: POS ↔ Compras ↔ Recepciones guiadas ↔ Etiquetas ZPL ↔ Centro WhatsApp en Conversaciones ↔ Puente Node.js QR (Baileys) y Meta Cloud API.",
      "version": "17.0.11.2.1",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "purchase_stock",
        "mail"
      ],
      "internal_depends": [],
      "external_depends": [],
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
            [
              "GET",
              "/",
              "Panel web de vinculación QR y actividad (dashboard.html)"
            ],
            [
              "GET",
              "/status",
              "Estado Baileys, QR base64, logs recientes y datos de empresa"
            ],
            [
              "GET",
              "/company-logo",
              "Sirve el logotipo local configurado en companyLogo (si existe)"
            ],
            [
              "POST",
              "/send",
              "Envía notificación + menú numerado (requiere Authorization: Bearer)"
            ],
            [
              "POST",
              "/test-send",
              "Envía mensaje de prueba desde el panel a un teléfono de 10 dígitos"
            ],
            [
              "POST",
              "/logout",
              "Cierra sesión de WhatsApp y genera un nuevo código QR"
            ]
          ],
          "menus": [
            [
              "complete",
              "Pieza recibida completa",
              [
                "1 · Enterado, paso por ella (informed)",
                "0 · Hablar con vendedor (talk_sales)"
              ]
            ],
            [
              "partial",
              "Llegada parcial (ej. 3 de 5)",
              [
                "1 · Reencargar faltante (partial_reorder)",
                "2 · Cerrar con lo recibido (partial_close)",
                "3 · Devolución / Vale (partial_refund)",
                "0 · Hablar con vendedor (talk_sales)"
              ]
            ],
            [
              "missing",
              "No llegó con el proveedor",
              [
                "1 · Volver a encargar (missing_reorder)",
                "2 · Devolución / Vale (missing_refund)",
                "0 · Hablar con vendedor (talk_sales)"
              ]
            ],
            [
              "wrong_item",
              "Pieza recibida incorrecta",
              [
                "1 · Reencargar correcta (missing_reorder)",
                "2 · Devolución / Vale (missing_refund)",
                "0 · Hablar con vendedor (talk_sales)"
              ]
            ]
          ],
          "config_example": "{\n  \"port\": 8078,\n  \"apiToken\": \"REEMPLAZA_CON_UN_TOKEN_SEGURO_IGUAL_AL_DE_ODOO\",\n  \"odooUrl\": \"http://127.0.0.1:8069/pos_encargos/whatsapp/qr_reply\",\n  \"companyName\": \"Mi Empresa\",\n  \"companyLogo\": \"./logo.png\"\n}",
          "install_cli": "git clone https://github.com/julesprog963-stack/whatsapp-qr-bridge.git\ncd whatsapp-qr-bridge\nnpm install\ncp config.example.json config.json\n# Edita apiToken, odooUrl, companyName y companyLogo\nnpm start",
          "architecture": {
            "nodes": [
              {
                "id": "odoo",
                "label": "Odoo 17 · pos_encargos",
                "sub": "webhook_auto · Bearer",
                "col": 0,
                "row": 1,
                "tone": "neutral"
              },
              {
                "id": "srv",
                "label": "index.mjs (:8078)",
                "sub": "REST + pending_menus.json",
                "col": 1,
                "row": 1,
                "tone": "primary"
              },
              {
                "id": "ui",
                "label": "Panel QR (dashboard)",
                "sub": "companyName · logo",
                "col": 2,
                "row": 0,
                "tone": "teal"
              },
              {
                "id": "wa",
                "label": "WhatsApp (Baileys v7)",
                "sub": "4 menús · cooldown 5 min",
                "col": 2,
                "row": 2,
                "tone": "teal"
              }
            ],
            "edges": [
              [
                "odoo",
                "srv"
              ],
              [
                "srv",
                "ui"
              ],
              [
                "srv",
                "wa"
              ],
              [
                "wa",
                "srv"
              ]
            ]
          }
        }
      ],
      "apps_url": "",
      "apps_downloads": null,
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
      "architecture": {
        "nodes": [
          {
            "id": "pos",
            "label": "POS + Kanban",
            "sub": "Encargos / Consultar",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "buy",
            "label": "Compras + Recepción",
            "sub": "OC · parcial/faltante · ZPL",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "core",
            "label": "pos.encargo / line",
            "sub": "ENC/YYYY/NNNNN · 17 estados",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "wa",
            "label": "Centro WhatsApp",
            "sub": "Discuss + systray badge",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "br",
            "label": "Puente QR / Meta API",
            "sub": "Baileys :8078 · HMAC/Bearer",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pos",
            "core"
          ],
          [
            "buy",
            "core"
          ],
          [
            "core",
            "wa"
          ],
          [
            "core",
            "br"
          ],
          [
            "br",
            "wa"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.encargo",
          "description": "Folio de encargo POS",
          "fields": 25,
          "methods": 24,
          "transient": false
        },
        {
          "name": "pos.encargo.delivery",
          "description": "Entrega parcial de línea de encargo",
          "fields": 7,
          "methods": 0,
          "transient": false
        },
        {
          "name": "pos.encargo.line",
          "description": "Pieza de folio de encargo",
          "fields": 48,
          "methods": 50,
          "transient": false
        },
        {
          "name": "pos.encargo.payment",
          "description": "Movimiento de pago de encargo",
          "fields": 10,
          "methods": 0,
          "transient": false
        },
        {
          "name": "pos.encargo.receipt",
          "description": "Recepción de línea de encargo",
          "fields": 14,
          "methods": 1,
          "transient": false
        },
        {
          "name": "pos.encargo.supplier.location",
          "description": "Ubicación de proveedor para encargos",
          "fields": 4,
          "methods": 1,
          "transient": false
        },
        {
          "name": "pos.encargo.whatsapp.log",
          "description": "Bitácora de mensajes WhatsApp de encargos",
          "fields": 18,
          "methods": 3,
          "transient": false
        },
        {
          "name": "pos.encargo.backend.refund.wizard",
          "description": "Registrar devolución administrativa de encargo",
          "fields": 6,
          "methods": 1,
          "transient": true
        },
        {
          "name": "pos.encargo.contact.wizard",
          "description": "Notificar y registrar respuesta del cliente tras recepción",
          "fields": 18,
          "methods": 6,
          "transient": true
        },
        {
          "name": "pos.encargo.decision.wizard",
          "description": "Registrar decisión del cliente en recepción parcial o faltante",
          "fields": 12,
          "methods": 5,
          "transient": true
        },
        {
          "name": "pos.encargo.purchase.wizard",
          "description": "Insertar piezas de encargos en orden de compra",
          "fields": 8,
          "methods": 3,
          "transient": true
        },
        {
          "name": "pos.encargo.receive.piece.wizard",
          "description": "Capturar llegada individual de pieza de encargo",
          "fields": 22,
          "methods": 7,
          "transient": true
        },
        {
          "name": "pos.encargo.receive.wizard",
          "description": "Capturar recepción de piezas de encargos",
          "fields": 2,
          "methods": 2,
          "transient": true
        },
        {
          "name": "pos.encargo.receive.wizard.line",
          "description": "Resultado de recepción de pieza de encargo",
          "fields": 16,
          "methods": 5,
          "transient": true
        },
        {
          "name": "pos.encargo.whatsapp.reply.wizard",
          "description": "Responder a cliente por WhatsApp desde Centro WhatsApp",
          "fields": 9,
          "methods": 1,
          "transient": true
        },
        {
          "name": "pos.encargo.wrong.item.wizard",
          "description": "Reportar pieza equivocada o dañada para devolver a proveedor",
          "fields": 5,
          "methods": 1,
          "transient": true
        },
        {
          "name": "pos.encargo.zpl.wizard",
          "description": "Generar etiquetas ZPL de encargos",
          "fields": 1,
          "methods": 4,
          "transient": true
        },
        {
          "name": "pos.encargo.zpl.wizard.line",
          "description": "Línea de impresión ZPL de encargo",
          "fields": 8,
          "methods": 5,
          "transient": true
        }
      ],
      "models_ext": [
        "discuss.channel",
        "discuss.channel.member",
        "pos.config",
        "pos.encargo.whatsapp.log",
        "pos.order",
        "purchase.order",
        "purchase.order.line",
        "res.config.settings",
        "res.partner",
        "stock.picking"
      ],
      "controllers": [
        {
          "routes": [
            "/pos_encargos/whatsapp/webhook"
          ],
          "method": "whatsapp_webhook",
          "file": "controllers/whatsapp_webhook.py"
        },
        {
          "routes": [
            "/pos_encargos/whatsapp/qr_reply"
          ],
          "method": "whatsapp_qr_reply",
          "file": "controllers/whatsapp_webhook.py"
        }
      ],
      "js_files": [
        "static/src/js/pos_encargos.js",
        "static/src/js/pos_encargos_backend.js",
        "static/src/js/whatsapp_indicator.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_encargos.xml",
        "static/src/xml/whatsapp_indicator.xml"
      ],
      "xml_views": [
        "data/pos_encargo_cron.xml",
        "data/pos_encargo_products.xml",
        "data/pos_encargo_sequence.xml",
        "views/menu_views.xml",
        "views/pos_config_views.xml",
        "views/pos_encargo_views.xml",
        "views/purchase_order_views.xml",
        "views/res_partner_views.xml",
        "views/stock_picking_views.xml",
        "views/wizard_views.xml"
      ],
      "views": [
        {
          "model": "pos.config",
          "type": "extension",
          "parent": "point_of_sale.pos_config_view_form",
          "id": "view_pos_config_form_encargos"
        },
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "point_of_sale.res_config_settings_view_form",
          "id": "view_res_config_settings_encargos"
        },
        {
          "model": "res.partner",
          "type": "extension",
          "parent": "base.view_partner_form",
          "id": "view_partner_form_encargo_locations"
        },
        {
          "model": "pos.encargo",
          "type": "tree",
          "parent": "",
          "id": "view_pos_encargo_tree"
        },
        {
          "model": "pos.encargo",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_form"
        },
        {
          "model": "pos.encargo",
          "type": "search",
          "parent": "",
          "id": "view_pos_encargo_search"
        },
        {
          "model": "pos.encargo.line",
          "type": "kanban",
          "parent": "",
          "id": "view_pos_encargo_line_kanban"
        },
        {
          "model": "pos.encargo.line",
          "type": "kanban",
          "parent": "",
          "id": "view_pos_encargo_line_receipt_kanban"
        },
        {
          "model": "pos.encargo.line",
          "type": "tree",
          "parent": "",
          "id": "view_pos_encargo_line_tree"
        },
        {
          "model": "pos.encargo.line",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_line_form"
        },
        {
          "model": "pos.encargo.line",
          "type": "kanban",
          "parent": "",
          "id": "view_pos_encargo_line_pos_kanban"
        },
        {
          "model": "pos.encargo.line",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_line_pos_form"
        },
        {
          "model": "pos.encargo.line",
          "type": "search",
          "parent": "",
          "id": "view_pos_encargo_line_search"
        },
        {
          "model": "pos.encargo.line",
          "type": "pivot",
          "parent": "",
          "id": "view_pos_encargo_line_pivot"
        },
        {
          "model": "pos.encargo.whatsapp.log",
          "type": "search",
          "parent": "",
          "id": "view_pos_encargo_whatsapp_log_search"
        },
        {
          "model": "pos.encargo.whatsapp.log",
          "type": "tree",
          "parent": "",
          "id": "view_pos_encargo_whatsapp_log_tree"
        },
        {
          "model": "pos.encargo.whatsapp.log",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_whatsapp_log_form"
        },
        {
          "model": "purchase.order",
          "type": "extension",
          "parent": "purchase.purchase_order_form",
          "id": "purchase_order_form_encargos"
        },
        {
          "model": "stock.picking",
          "type": "extension",
          "parent": "stock.view_picking_form",
          "id": "stock_picking_form_encargos"
        },
        {
          "model": "pos.encargo.purchase.wizard",
          "type": "form",
          "parent": "",
          "id": "view_purchase_encargo_wizard_form"
        },
        {
          "model": "pos.encargo.receive.wizard",
          "type": "form",
          "parent": "",
          "id": "view_receive_encargo_wizard_form"
        },
        {
          "model": "pos.encargo.wrong.item.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_wrong_item_wizard_form"
        },
        {
          "model": "pos.encargo.backend.refund.wizard",
          "type": "form",
          "parent": "",
          "id": "view_backend_refund_wizard_form"
        },
        {
          "model": "pos.encargo.zpl.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_zpl_wizard_form"
        },
        {
          "model": "pos.encargo.receive.piece.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_receive_piece_wizard_form"
        },
        {
          "model": "pos.encargo.contact.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_contact_wizard_form"
        },
        {
          "model": "pos.encargo.decision.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_decision_wizard_form"
        },
        {
          "model": "pos.encargo.whatsapp.reply.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_encargo_whatsapp_reply_wizard_form"
        }
      ],
      "report_files": [
        "report/pos_encargo_zpl_report.xml"
      ],
      "security_xml": [
        "security/pos_encargo_security.xml",
        "security/whatsapp_discuss_security.xml"
      ],
      "acl": [
        {
          "id": "access_pos_encargo_pos_user",
          "model": "pos.encargo",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_encargo_pos_manager",
          "model": "pos.encargo",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_purchase_user",
          "model": "pos.encargo",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_stock_user",
          "model": "pos.encargo",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_line_pos_user",
          "model": "pos.encargo.line",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_encargo_line_pos_manager",
          "model": "pos.encargo.line",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_line_purchase_user",
          "model": "pos.encargo.line",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_line_stock_user",
          "model": "pos.encargo.line",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_receipt_stock_user",
          "model": "pos.encargo.receipt",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_encargo_receipt_pos_user",
          "model": "pos.encargo.receipt",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_receipt_purchase_user",
          "model": "pos.encargo.receipt",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_delivery_pos_user",
          "model": "pos.encargo.delivery",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_encargo_delivery_pos_manager",
          "model": "pos.encargo.delivery",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_delivery_stock_user",
          "model": "pos.encargo.delivery",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_delivery_purchase_user",
          "model": "pos.encargo.delivery",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_payment_pos_user",
          "model": "pos.encargo.payment",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_encargo_payment_pos_manager",
          "model": "pos.encargo.payment",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_payment_stock_user",
          "model": "pos.encargo.payment",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_payment_purchase_user",
          "model": "pos.encargo.payment",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_purchase_encargo_wizard",
          "model": "pos.encargo.purchase.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_receive_encargo_wizard",
          "model": "pos.encargo.receive.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_receive_encargo_wizard_line",
          "model": "pos.encargo.receive.wizard.line",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_backend_refund_wizard",
          "model": "pos.encargo.backend.refund.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_zpl_wizard_pos",
          "model": "pos.encargo.zpl.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_zpl_wizard_stock",
          "model": "pos.encargo.zpl.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_zpl_wizard_purchase",
          "model": "pos.encargo.zpl.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_zpl_wizard_line_pos",
          "model": "pos.encargo.zpl.wizard.line",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_zpl_wizard_line_stock",
          "model": "pos.encargo.zpl.wizard.line",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_zpl_wizard_line_purchase",
          "model": "pos.encargo.zpl.wizard.line",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_supplier_location_purchase_user",
          "model": "pos.encargo.supplier.location",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_supplier_location_pos_manager",
          "model": "pos.encargo.supplier.location",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_encargo_supplier_location_pos_user",
          "model": "pos.encargo.supplier.location",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_encargo_supplier_location_stock_user",
          "model": "pos.encargo.supplier.location",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_wrong_item_wizard_stock",
          "model": "pos.encargo.wrong.item.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_wrong_item_wizard_purchase",
          "model": "pos.encargo.wrong.item.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_wrong_item_wizard_pos",
          "model": "pos.encargo.wrong.item.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_receive_piece_wizard_stock",
          "model": "pos.encargo.receive.piece.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_receive_piece_wizard_purchase",
          "model": "pos.encargo.receive.piece.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_receive_piece_wizard_pos",
          "model": "pos.encargo.receive.piece.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_contact_wizard_stock",
          "model": "pos.encargo.contact.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_contact_wizard_purchase",
          "model": "pos.encargo.contact.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_contact_wizard_pos",
          "model": "pos.encargo.contact.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_decision_wizard_stock",
          "model": "pos.encargo.decision.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_decision_wizard_purchase",
          "model": "pos.encargo.decision.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_decision_wizard_pos",
          "model": "pos.encargo.decision.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_whatsapp_log_stock",
          "model": "pos.encargo.whatsapp.log",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_whatsapp_log_purchase",
          "model": "pos.encargo.whatsapp.log",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_whatsapp_log_pos_user",
          "model": "pos.encargo.whatsapp.log",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_whatsapp_log_pos_manager",
          "model": "pos.encargo.whatsapp.log",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_whatsapp_reply_wizard_stock",
          "model": "pos.encargo.whatsapp.reply.wizard",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_whatsapp_reply_wizard_purchase",
          "model": "pos.encargo.whatsapp.reply.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_whatsapp_reply_wizard_pos",
          "model": "pos.encargo.whatsapp.reply.wizard",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_pos_encargos.py"
      ],
      "test_methods": 31,
      "py_lines": 6250,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_encargos",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_encargos.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_encargos --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_encargos --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_encargos --stop-after-init"
      }
    },
    {
      "slug": "pos_apartados",
      "category": "pos",
      "featured": false,
      "title": "POS Apartados",
      "tagline": "Gestión completa de apartados en Punto de Venta (AP/YY/NNNNN) con nombre y teléfono a 10 dígitos sin crear clientes temporales en res.partner, reserva real de stock hacia ubicación Apartados, abonos parciales, entrega y cancelación con o sin reembolso.",
      "version": "17.0.1.4.2",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "stock",
        "product",
        "account",
        "mail"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "cfg",
            "label": "pos.config + productos",
            "sub": "cliente genérico · servicios",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "pos",
            "label": "POS (3 botones / 4 modales)",
            "sub": "crear, A–Z, abonar, entregar",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "apt",
            "label": "pos.apartado / payment",
            "sub": "AP/YY/NNNNN · sin res.partner",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "stk",
            "label": "stock.move Apartados",
            "sub": "reserva, retorno o entrega",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "cfg",
            "apt"
          ],
          [
            "pos",
            "apt"
          ],
          [
            "apt",
            "stk"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.apartado",
          "description": "Apartado POS",
          "fields": 18,
          "methods": 22,
          "transient": false
        },
        {
          "name": "pos.apartado.line",
          "description": "Linea de apartado POS",
          "fields": 9,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.apartado.payment",
          "description": "Abono de apartado POS",
          "fields": 9,
          "methods": 2,
          "transient": false
        }
      ],
      "models_ext": [
        "pos.config",
        "pos.order",
        "pos.session",
        "stock.move"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_apartados.js",
        "static/src/js/pos_apartados_utils.js",
        "static/tests/pos_apartados_tests.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_apartados.xml"
      ],
      "xml_views": [
        "data/pos_apartado_products.xml",
        "data/pos_apartado_sequence.xml",
        "views/menu_views.xml",
        "views/pos_apartado_views.xml",
        "views/pos_config_views.xml"
      ],
      "views": [
        {
          "model": "pos.apartado",
          "type": "tree",
          "parent": "",
          "id": "view_pos_apartado_tree"
        },
        {
          "model": "pos.apartado",
          "type": "form",
          "parent": "",
          "id": "view_pos_apartado_form"
        },
        {
          "model": "pos.apartado",
          "type": "search",
          "parent": "",
          "id": "view_pos_apartado_search"
        },
        {
          "model": "pos.config",
          "type": "extension",
          "parent": "point_of_sale.pos_config_view_form",
          "id": "view_pos_config_form_apartados"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [
        {
          "id": "access_pos_apartado_user",
          "model": "pos.apartado",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_apartado_manager",
          "model": "pos.apartado",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_apartado_line_user",
          "model": "pos.apartado.line",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_apartado_line_manager",
          "model": "pos.apartado.line",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_apartado_payment_user",
          "model": "pos.apartado.payment",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_apartado_payment_manager",
          "model": "pos.apartado.payment",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_pos_apartados.py"
      ],
      "test_methods": 6,
      "py_lines": 939,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_apartados",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_apartados.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_apartados --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_apartados --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_apartados --stop-after-init"
      }
    },
    {
      "slug": "pos_garantias_piezas",
      "category": "pos",
      "featured": false,
      "title": "POS Garantías de Productos",
      "tagline": "Ciclo completo de garantías en Punto de Venta: emisión automática GAR/YYYY/NNNNN al vender, reclamaciones REC/YYYY/NNNNN, búsqueda en POS por ticket/código de barras y reemplazo controlado que archiva la garantía anterior y abre una nueva cobertura.",
      "version": "17.0.3.2.6",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "product",
        "mail"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "prd",
            "label": "product.template",
            "sub": "warranty_enabled · días",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "pos",
            "label": "Modales POS (OWL)",
            "sub": "búsqueda, reclamo, reemplazo",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "gar",
            "label": "pos.warranty / claim",
            "sub": "GAR y REC · guardia borrador",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "rep",
            "label": "Reemplazo + Cron",
            "sub": "nueva cobertura · retención",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "prd",
            "gar"
          ],
          [
            "pos",
            "gar"
          ],
          [
            "gar",
            "rep"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.warranty",
          "description": "Garantía de pieza vendida en POS",
          "fields": 29,
          "methods": 18,
          "transient": false
        },
        {
          "name": "pos.warranty.claim",
          "description": "Reclamación de garantía POS",
          "fields": 17,
          "methods": 9,
          "transient": false
        }
      ],
      "models_ext": [
        "pos.order",
        "product.template"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_garantias.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_garantias.xml"
      ],
      "xml_views": [
        "data/ir_cron_data.xml",
        "data/ir_sequence_data.xml",
        "views/menu_views.xml",
        "views/pos_order_views.xml",
        "views/pos_warranty_claim_views.xml",
        "views/pos_warranty_views.xml",
        "views/product_template_views.xml"
      ],
      "views": [
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_only_form_view",
          "id": "product_template_form_view_warranty"
        },
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "point_of_sale.view_pos_pos_form",
          "id": "pos_order_form_warranty"
        },
        {
          "model": "pos.warranty",
          "type": "tree",
          "parent": "",
          "id": "view_pos_warranty_tree"
        },
        {
          "model": "pos.warranty",
          "type": "form",
          "parent": "",
          "id": "view_pos_warranty_form"
        },
        {
          "model": "pos.warranty",
          "type": "search",
          "parent": "",
          "id": "view_pos_warranty_search"
        },
        {
          "model": "pos.warranty.claim",
          "type": "tree",
          "parent": "",
          "id": "view_pos_warranty_claim_tree"
        },
        {
          "model": "pos.warranty.claim",
          "type": "form",
          "parent": "",
          "id": "view_pos_warranty_claim_form"
        },
        {
          "model": "pos.warranty.claim",
          "type": "search",
          "parent": "",
          "id": "view_pos_warranty_claim_search"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/pos_garantias_security.xml"
      ],
      "acl": [
        {
          "id": "access_pos_warranty_user",
          "model": "pos.warranty",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_warranty_manager",
          "model": "pos.warranty",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_warranty_claim_user",
          "model": "pos.warranty.claim",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_warranty_claim_manager",
          "model": "pos.warranty.claim",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_pos_warranty.py"
      ],
      "test_methods": 15,
      "py_lines": 1422,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_garantias_piezas",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_garantias_piezas.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_garantias_piezas --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_garantias_piezas --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_garantias_piezas --stop-after-init"
      }
    },
    {
      "slug": "pos_vales_de_devolucion",
      "category": "pos",
      "featured": false,
      "title": "POS Vales de Devolución",
      "tagline": "Emisión y canje parcial reutilizable de vales de devolución en POS (RV/YY/NNNNN, código criptográfico RV-XXXXXXXXXXXX con código de barras), protección transaccional en servidor y trazabilidad completa.",
      "version": "17.0.1.0.16",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "cfg",
            "label": "Ajustes + Método pago",
            "sub": "vigencia · producto desc.",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "pos",
            "label": "POS Emitir / Canjear",
            "sub": "VoucherRedeemPopup + ticket",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "srv",
            "label": "pos.refund.voucher",
            "sub": "advisory lock + FOR UPDATE",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "aud",
            "label": "Backend y Trazabilidad",
            "sub": "saldo, origen y Canjes",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "cfg",
            "srv"
          ],
          [
            "pos",
            "srv"
          ],
          [
            "srv",
            "aud"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.refund.voucher",
          "description": "POS Refund Voucher",
          "fields": 19,
          "methods": 27,
          "transient": false
        }
      ],
      "models_ext": [
        "pos.order",
        "pos.order.line",
        "pos.payment.method",
        "pos.session",
        "res.config.settings"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_vales_de_devolucion.js",
        "static/src/js/voucher_receipt.js",
        "static/src/js/voucher_redeem_popup.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_refund_voucher_templates.xml",
        "static/src/xml/voucher_receipt.xml",
        "static/src/xml/voucher_redeem_popup.xml"
      ],
      "xml_views": [
        "data/ir_sequence_data.xml",
        "views/pos_payment_method_views.xml",
        "views/pos_refund_voucher_menus.xml",
        "views/pos_refund_voucher_views.xml",
        "views/res_config_settings_views.xml"
      ],
      "views": [
        {
          "model": "pos.refund.voucher",
          "type": "tree",
          "parent": "",
          "id": "view_pos_refund_voucher_tree"
        },
        {
          "model": "pos.refund.voucher",
          "type": "form",
          "parent": "",
          "id": "view_pos_refund_voucher_form"
        },
        {
          "model": "pos.refund.voucher",
          "type": "search",
          "parent": "",
          "id": "view_pos_refund_voucher_search"
        },
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "point_of_sale.res_config_settings_view_form",
          "id": "res_config_settings_view_form_pos_refund_voucher"
        },
        {
          "model": "pos.payment.method",
          "type": "extension",
          "parent": "point_of_sale.pos_payment_method_view_form",
          "id": "pos_payment_method_view_form_refund_voucher"
        },
        {
          "model": "pos.payment.method",
          "type": "extension",
          "parent": "point_of_sale.pos_payment_method_view_tree",
          "id": "pos_payment_method_view_tree_refund_voucher"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/security.xml"
      ],
      "acl": [
        {
          "id": "access_pos_refund_voucher_user",
          "model": "pos.refund.voucher",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_refund_voucher_manager",
          "model": "pos.refund.voucher",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        }
      ],
      "test_files": [
        "tests/test_refund_voucher_security.py"
      ],
      "test_methods": 15,
      "py_lines": 1054,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_vales_de_devolucion",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_vales_de_devolucion.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_vales_de_devolucion --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_vales_de_devolucion --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_vales_de_devolucion --stop-after-init"
      }
    },
    {
      "slug": "pos_origin_cashier",
      "category": "pos",
      "featured": false,
      "title": "POS Cajero / Vendedor de Origen",
      "tagline": "Persiste el empleado (origin_cashier_id) que envió la orden desde POS antes del cobro, protegiéndolo ante re-sincronizaciones y cobros posteriores en otra caja, y lo expone en vistas y análisis de órdenes.",
      "version": "17.0.1.0.8",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "pos_hr",
        "pos_send_confirm_receipt"
      ],
      "internal_depends": [
        "pos_send_confirm_receipt"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "send",
            "label": "Botón Enviar (POS)",
            "sub": "WeakSet explicitSends",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "srv",
            "label": "pos.order._process_order",
            "sub": "lock en write() + company",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "views",
            "label": "Órdenes POS (lista/form)",
            "sub": "employee_id vs origin",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "rep",
            "label": "report.pos.order",
            "sub": "agrupación Cashier origen",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "send",
            "srv"
          ],
          [
            "srv",
            "views"
          ],
          [
            "srv",
            "rep"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.order",
        "report.pos.order"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/origin_cashier.js",
        "static/src/js/origin_cashier_utils.js",
        "static/tests/origin_cashier_tests.js"
      ],
      "qweb_files": [],
      "xml_views": [
        "views/pos_order_report_search.xml",
        "views/pos_order_views.xml"
      ],
      "views": [
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "pos_hr.pos_order_form_inherit",
          "id": "pos_origin_cashier_pos_order_form"
        },
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "pos_hr.view_pos_order_tree_inherit",
          "id": "pos_origin_cashier_pos_order_tree"
        },
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "pos_hr.pos_order_list_select_inherit",
          "id": "pos_origin_cashier_pos_order_search"
        },
        {
          "model": "report.pos.order",
          "type": "extension",
          "parent": "pos_hr.view_report_pos_order_search_inherit",
          "id": "pos_origin_cashier_report_pos_order_search"
        },
        {
          "model": "report.pos.order",
          "type": "extension",
          "parent": "pos_hr.report_pos_order_view_tree",
          "id": "pos_origin_cashier_report_pos_order_tree"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_origin_cashier.py"
      ],
      "test_methods": 10,
      "py_lines": 309,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_origin_cashier",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_origin_cashier.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_origin_cashier --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_origin_cashier --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_origin_cashier --stop-after-init"
      }
    },
    {
      "slug": "pos_origin_cashier_dashboard",
      "category": "pos",
      "featured": false,
      "title": "Dashboard de Productividad POS",
      "tagline": "Tablero OWL de ventas, tickets y productividad por vendedor de origen en Punto de Venta, con horas declaradas opcionales, estimación automática por bloques de actividad POS y deducción de devoluciones al vendedor original.",
      "version": "17.0.1.1.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "pos_hr",
        "pos_origin_cashier"
      ],
      "internal_depends": [
        "pos_origin_cashier"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "ord",
            "label": "pos.order + reembolsos",
            "sub": "origin_cashier_id",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "hrs",
            "label": "pos.cashier.daily.hours",
            "sub": "manual 0–24 h (opcional)",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "eng",
            "label": "Motor de métricas",
            "sub": "30/5/10/15 min · reembolsos",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "owl",
            "label": "Tablero OWL + Pivot",
            "sub": "KPIs, SVG 24 h y ranking",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "ord",
            "eng"
          ],
          [
            "hrs",
            "eng"
          ],
          [
            "eng",
            "owl"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.cashier.daily.hours",
          "description": "Horas diarias de vendedor POS",
          "fields": 6,
          "methods": 10,
          "transient": false
        }
      ],
      "models_ext": [],
      "controllers": [],
      "js_files": [
        "static/src/js/dashboard.js"
      ],
      "qweb_files": [
        "static/src/xml/dashboard.xml"
      ],
      "xml_views": [
        "views/pos_cashier_daily_hours_views.xml",
        "views/pos_origin_cashier_dashboard_views.xml"
      ],
      "views": [
        {
          "model": "pos.cashier.daily.hours",
          "type": "tree",
          "parent": "",
          "id": "view_pos_cashier_daily_hours_tree"
        },
        {
          "model": "pos.cashier.daily.hours",
          "type": "form",
          "parent": "",
          "id": "view_pos_cashier_daily_hours_form"
        },
        {
          "model": "pos.cashier.daily.hours",
          "type": "search",
          "parent": "",
          "id": "view_pos_cashier_daily_hours_search"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/security.xml"
      ],
      "acl": [
        {
          "id": "access_pos_cashier_daily_hours_user",
          "model": "pos.cashier.daily.hours",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_cashier_daily_hours_manager",
          "model": "pos.cashier.daily.hours",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_dashboard.py"
      ],
      "test_methods": 6,
      "py_lines": 663,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_origin_cashier_dashboard",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_origin_cashier_dashboard.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_origin_cashier_dashboard --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_origin_cashier_dashboard --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_origin_cashier_dashboard --stop-after-init"
      }
    },
    {
      "slug": "pos_customer_signature",
      "category": "pos",
      "featured": false,
      "title": "Firma de Cliente en POS",
      "tagline": "Captura digital de firma de conformidad en canvas táctil/mouse al cobrar con métodos pay_later o «Cuenta de cliente», propagándola al ticket POS, la orden backend, la factura y su PDF.",
      "version": "17.0.1.0.1",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "account"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pay",
            "label": "Pago pay_later",
            "sub": "Cuenta de cliente · POS",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "pad",
            "label": "Canvas de firma",
            "sub": "mouse/touch · PNG 1024×512",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "ord",
            "label": "Ticket + pos.order",
            "sub": "pestaña Firma (readonly)",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "inv",
            "label": "account.move + PDF",
            "sub": "_prepare_invoice_vals()",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pay",
            "pad"
          ],
          [
            "pad",
            "ord"
          ],
          [
            "pad",
            "inv"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "account.move",
        "pos.order"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/customer_signature_popup.js",
        "static/src/js/pos_customer_signature.js"
      ],
      "qweb_files": [
        "static/src/xml/customer_signature_templates.xml"
      ],
      "xml_views": [
        "views/account_move_views.xml",
        "views/pos_order_views.xml",
        "views/report_invoice_templates.xml"
      ],
      "views": [
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "point_of_sale.view_pos_pos_form",
          "id": "view_pos_order_form_customer_signature"
        },
        {
          "model": "account.move",
          "type": "extension",
          "parent": "account.view_move_form",
          "id": "view_move_form_customer_signature"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 97,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_customer_signature",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_customer_signature.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_customer_signature --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_customer_signature --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "pos_reemplazos_autorizados",
      "category": "pos",
      "featured": false,
      "title": "Reemplazos Autorizados POS",
      "tagline": "Entrega controlada de productos de reemplazo a $0.00 (sin requerir ticket original) con autorización por PIN hasheado con scrypt, vencimiento de 30 min, compatible con Caja Central y bitácora auditable.",
      "version": "17.0.1.4.2",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pin",
            "label": "Gestión de PINes",
            "sub": "scrypt · 4–8 dígitos",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "auth",
            "label": "Autorizar reemplazo",
            "sub": "REPL/… · TTL 30 min",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "pos",
            "label": "Ticket POS $0.00",
            "sub": "FOR UPDATE · Central OK",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "log",
            "label": "Bitácora auditable",
            "sub": "pending → confirmed",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pin",
            "auth"
          ],
          [
            "auth",
            "pos"
          ],
          [
            "auth",
            "log"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.replacement.authorization",
          "description": "Autorización de reemplazo POS",
          "fields": 14,
          "methods": 8,
          "transient": false
        },
        {
          "name": "pos.replacement.pin",
          "description": "PIN de autorización de reemplazos POS",
          "fields": 5,
          "methods": 9,
          "transient": false
        },
        {
          "name": "pos.replacement.pin.wizard",
          "description": "Cambiar PIN de reemplazos POS",
          "fields": 3,
          "methods": 1,
          "transient": true
        }
      ],
      "models_ext": [
        "pos.order"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_replacements.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_replacements.xml"
      ],
      "xml_views": [
        "data/ir_cron_data.xml",
        "data/ir_sequence_data.xml",
        "views/pos_replacement_pin_views.xml",
        "views/pos_replacement_views.xml",
        "wizard/pos_replacement_pin_wizard_views.xml"
      ],
      "views": [
        {
          "model": "pos.replacement.authorization",
          "type": "tree",
          "parent": "",
          "id": "view_pos_replacement_authorization_tree"
        },
        {
          "model": "pos.replacement.authorization",
          "type": "form",
          "parent": "",
          "id": "view_pos_replacement_authorization_form"
        },
        {
          "model": "pos.replacement.pin.wizard",
          "type": "form",
          "parent": "",
          "id": "view_pos_replacement_pin_wizard_form"
        },
        {
          "model": "pos.replacement.pin",
          "type": "tree",
          "parent": "",
          "id": "view_pos_replacement_pin_tree"
        },
        {
          "model": "pos.replacement.pin",
          "type": "form",
          "parent": "",
          "id": "view_pos_replacement_pin_form"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/pos_replacement_security.xml"
      ],
      "acl": [
        {
          "id": "access_pos_replacement_authorization_user",
          "model": "pos.replacement.authorization",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_replacement_authorization_manager",
          "model": "pos.replacement.authorization",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_replacement_pin_manager",
          "model": "pos.replacement.pin",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_pos_replacement_pin_wizard_manager",
          "model": "pos.replacement.pin.wizard",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_pos_replacement.py"
      ],
      "test_methods": 6,
      "py_lines": 442,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_reemplazos_autorizados",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_reemplazos_autorizados.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_reemplazos_autorizados --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_reemplazos_autorizados --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_reemplazos_autorizados --stop-after-init"
      }
    },
    {
      "slug": "pos_ticketless_exchange",
      "category": "pos",
      "featured": false,
      "title": "Intercambios sin Ticket POS",
      "tagline": "Botón Intercambio en el POS con modal de dos columnas (entrada vs salida), cálculo en vivo de diferencia, bloqueo de vales, trazabilidad de cajero y movimientos de inventario en la ubicación exacta del PDV.",
      "version": "17.0.1.1.5",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "pos_origin_cashier"
      ],
      "internal_depends": [
        "pos_origin_cashier"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "btn",
            "label": "POS · Intercambio",
            "sub": "TicketlessExchangePopup",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "val",
            "label": "Validación in/out",
            "sub": "negativo/positivo · sin vales",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "ord",
            "label": "pos.order + Ticket",
            "sub": "in / out / diff / motivo",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "stk",
            "label": "stock.picking PDV",
            "sub": "default_location_src_id",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "btn",
            "val"
          ],
          [
            "val",
            "ord"
          ],
          [
            "val",
            "stk"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.order",
        "pos.order.line",
        "stock.picking"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/ticketless_exchange.js"
      ],
      "qweb_files": [
        "static/src/xml/ticketless_exchange_templates.xml"
      ],
      "xml_views": [
        "views/pos_order_views.xml"
      ],
      "views": [
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "pos_origin_cashier.pos_origin_cashier_pos_order_form",
          "id": "pos_ticketless_exchange_order_form"
        },
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "pos_origin_cashier.pos_origin_cashier_pos_order_tree",
          "id": "pos_ticketless_exchange_order_tree"
        },
        {
          "model": "pos.order",
          "type": "extension",
          "parent": "pos_origin_cashier.pos_origin_cashier_pos_order_search",
          "id": "pos_ticketless_exchange_order_search"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_stock_location.py"
      ],
      "test_methods": 2,
      "py_lines": 281,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_ticketless_exchange",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_ticketless_exchange.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_ticketless_exchange --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_ticketless_exchange --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_ticketless_exchange --stop-after-init"
      }
    },
    {
      "slug": "pos_local_order_save",
      "category": "pos",
      "featured": false,
      "title": "Guardado Local de Órdenes POS",
      "tagline": "Estaciona órdenes pendientes en backend por PDV (pos.local.order) para que sobrevivan al cierre de sesión, impidiendo cobro o sincronización automática hasta que el cajero pulse explícitamente ↑ Enviar.",
      "version": "17.0.1.6.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "pos_send_confirm_receipt"
      ],
      "internal_depends": [
        "pos_send_confirm_receipt"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "nav",
            "label": "Salvar / Guardadas",
            "sub": "pos.local.order (saved)",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "guard",
            "label": "Sync Guard + Rev",
            "sub": "FOR UPDATE · explicit_send",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "cen",
            "label": "↑ Enviar → Central",
            "sub": "pos.order (sent → paid)",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "cron",
            "label": "Cron purga 30 d",
            "sub": "conserva pos.order nativo",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "nav",
            "guard"
          ],
          [
            "guard",
            "cen"
          ],
          [
            "guard",
            "cron"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.local.order",
          "description": "Orden local guardada por PDV",
          "fields": 19,
          "methods": 9,
          "transient": false
        }
      ],
      "models_ext": [
        "pos.order"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/local_order_save.js"
      ],
      "qweb_files": [
        "static/src/xml/local_order_save.xml"
      ],
      "xml_views": [
        "data/pos_local_order_cron.xml",
        "views/pos_local_order_views.xml"
      ],
      "views": [
        {
          "model": "pos.local.order",
          "type": "tree",
          "parent": "",
          "id": "view_pos_local_order_tree"
        },
        {
          "model": "pos.local.order",
          "type": "form",
          "parent": "",
          "id": "view_pos_local_order_form"
        },
        {
          "model": "pos.local.order",
          "type": "search",
          "parent": "",
          "id": "view_pos_local_order_search"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/pos_local_order_rules.xml"
      ],
      "acl": [
        {
          "id": "access_pos_local_order_user",
          "model": "pos.local.order",
          "group": "point_of_sale.group_pos_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_local_order_manager",
          "model": "pos.local.order",
          "group": "point_of_sale.group_pos_manager",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        }
      ],
      "test_files": [
        "tests/test_pos_local_order.py"
      ],
      "test_methods": 7,
      "py_lines": 709,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_local_order_save",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_local_order_save.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_local_order_save --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_local_order_save --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_local_order_save --stop-after-init"
      }
    },
    {
      "slug": "pos_product_delta_sync",
      "category": "pos",
      "featured": false,
      "title": "Sincronización Delta de Productos POS",
      "tagline": "Botón Sincronizar en la barra superior del POS y refresco automático al abrir la caja para actualizar productos nuevos, editados o archivados y reglas de listas de precios sin recargar la sesión.",
      "version": "17.0.1.1.2",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "btn",
            "label": "Navbar · Sincronizar",
            "sub": "localStorage last_sync",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "rpc",
            "label": "get_pos_product_delta",
            "sub": "write_date + active_test=False",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "db",
            "label": "this.db productos",
            "sub": "altas · cambios · removidos",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "pl",
            "label": "Snapshot listas",
            "sub": "fingerprint · órdenes activas",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "btn",
            "rpc"
          ],
          [
            "rpc",
            "db"
          ],
          [
            "rpc",
            "pl"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.session"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/product_delta_sync.js"
      ],
      "qweb_files": [],
      "xml_views": [],
      "views": [],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_product_delta_sync.py"
      ],
      "test_methods": 2,
      "py_lines": 165,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_product_delta_sync",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_product_delta_sync.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_product_delta_sync --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_product_delta_sync --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_product_delta_sync --stop-after-init"
      }
    },
    {
      "slug": "pos_package_sale",
      "category": "pos",
      "featured": false,
      "title": "Venta por Paquete en POS",
      "tagline": "Venta por paquete/caja sin duplicar productos ni variantes: descuento de inventario real en piezas desde una ubicación interna propia, conversión automática, precio fijo opcional, compatibilidad pos_sale y aviso de stock previo al pago.",
      "version": "17.0.1.2.7",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "product",
        "point_of_sale",
        "pos_sale",
        "stock"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "cfg",
            "label": "Producto + Ajustes",
            "sub": "x_package_quantity · ubicación",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "pos",
            "label": "Carrito POS (OWL)",
            "sub": "ConversionPopup · warnStock",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "stk",
            "label": "stock.picking real",
            "sub": "stock_qty · origen paquete",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "so",
            "label": "pos_sale / Refund",
            "sub": "qty_delivered · metadatos",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "cfg",
            "pos"
          ],
          [
            "pos",
            "stk"
          ],
          [
            "pos",
            "so"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.config",
        "pos.order.line",
        "pos.session",
        "product.product",
        "product.template",
        "res.config.settings",
        "sale.order.line",
        "stock.picking"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_package_sale.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_package_sale_templates.xml"
      ],
      "xml_views": [
        "views/product_template_views.xml",
        "views/res_config_settings_views.xml"
      ],
      "views": [
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_form_view",
          "id": "product_template_form_view_inherit_pos_package_sale"
        },
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "point_of_sale.res_config_settings_view_form",
          "id": "res_config_settings_view_form_pos_stock_source"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_pos_package_sale.py"
      ],
      "test_methods": 5,
      "py_lines": 689,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_package_sale",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_package_sale.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_package_sale --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_package_sale --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_package_sale --stop-after-init"
      }
    },
    {
      "slug": "pos_quotation_receipt",
      "category": "pos",
      "featured": false,
      "title": "Ticket de Cotización desde POS",
      "tagline": "Botón Cotizacion en la barra superior del POS que genera hojas tamaño Carta con precios públicos tachados, descuento calculado, código de barras Code128 y salida dual (Community IoT a 192 DPI o impresión web).",
      "version": "17.0.1.5.3",
      "license": "AGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "pos_community_iot",
        "pos_return_barcode"
      ],
      "internal_depends": [
        "pos_community_iot"
      ],
      "external_depends": [
        {
          "slug": "pos_return_barcode",
          "name": "POS Return Barcode",
          "author": "Cybrosys Techno Solutions",
          "license": "AGPL-3",
          "github_url": "https://github.com/CybroOdoo/CybroAddons/tree/17.0/pos_return_barcode",
          "apps_url": "https://apps.odoo.com/apps/modules/17.0/pos_return_barcode"
        }
      ],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pos",
            "label": "Navbar · Cotizacion",
            "sub": "QuotationReceiptButton",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "data",
            "label": "Pricing + Code128",
            "sub": "quotation_pricing · normalize",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "iot",
            "label": "IoT Job PNG 192 DPI",
            "sub": "wkhtmltopdf + pypdfium2",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "web",
            "label": "Hoja Carta web",
            "sub": "webPrintFallback · 190 mm",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pos",
            "data"
          ],
          [
            "data",
            "iot"
          ],
          [
            "data",
            "web"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.config",
        "pos.session",
        "res.config.settings"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/quotation_pricing.js",
        "static/src/js/quotation_receipt.js",
        "static/tests/quotation_pricing_tests.js"
      ],
      "qweb_files": [
        "static/src/xml/quotation_receipt.xml"
      ],
      "xml_views": [
        "views/res_config_settings_views.xml"
      ],
      "views": [
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "pos_community_iot.res_config_settings_view_form_pos_community_iot",
          "id": "res_config_settings_view_form_pos_quotation_receipt"
        }
      ],
      "report_files": [
        "report/pos_quotation_report.xml"
      ],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_quotation_barcode.py"
      ],
      "test_methods": 5,
      "py_lines": 352,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_quotation_receipt",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_quotation_receipt.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_quotation_receipt --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_quotation_receipt --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_quotation_receipt --stop-after-init"
      }
    },
    {
      "slug": "pos_compact_receipt",
      "category": "pos",
      "featured": false,
      "title": "Ticket POS Compacto",
      "tagline": "Compacta tipografía, interlineado, márgenes y código QR del recibo POS para reducir la altura del papel térmico (−32.7 % medido en orden real).",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "base",
            "label": "OrderReceipt estándar",
            "sub": "point_of_sale · 749 px",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "ext",
            "label": "pos-compact-receipt",
            "sub": "XML extend + SCSS",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "scr",
            "label": "Pantalla POS",
            "sub": "11 px · 504 px (−32.7 %)",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "prt",
            "label": "Térmico / Print",
            "sub": "512 px (19 px) · 266 px",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "base",
            "ext"
          ],
          [
            "ext",
            "scr"
          ],
          [
            "ext",
            "prt"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [],
      "controllers": [],
      "js_files": [],
      "qweb_files": [
        "static/src/xml/order_receipt_compact.xml"
      ],
      "xml_views": [],
      "views": [],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_pos_compact_receipt.py"
      ],
      "test_methods": 2,
      "py_lines": 51,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_compact_receipt",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_compact_receipt.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_compact_receipt --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_compact_receipt --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_compact_receipt --stop-after-init"
      }
    },
    {
      "slug": "pos_send_confirm_receipt",
      "category": "pos",
      "featured": false,
      "title": "Botón Enviar con Confirmación en POS",
      "tagline": "Botón ↑ Enviar en la barra superior del POS con confirmación, validación de estado y total en servidor, reintentos e impresión de 2 copias de folio 58 mm Code128.",
      "version": "17.0.1.1.12",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "nav",
            "label": "Navbar ↑ Enviar",
            "sub": "trusted_config_ids > 0",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "val",
            "label": "Confirmación + Guard",
            "sub": "ensureOpenPosIdentity",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "srv",
            "label": "pos.order (draft)",
            "sub": "Verifica total y folio",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "tkt",
            "label": "Ticket 58 mm × 2",
            "sub": "Code128 · webPrintFallback",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "nav",
            "val"
          ],
          [
            "val",
            "srv"
          ],
          [
            "srv",
            "tkt"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [],
      "controllers": [],
      "js_files": [
        "static/src/js/send_button.js"
      ],
      "qweb_files": [
        "static/src/xml/send_button.xml"
      ],
      "xml_views": [],
      "views": [],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 25,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_send_confirm_receipt",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_send_confirm_receipt.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_send_confirm_receipt --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_send_confirm_receipt --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "pos_associated_product",
      "category": "pos",
      "featured": false,
      "title": "Productos Asociados en POS",
      "tagline": "Vincula un producto físico complementario en la pestaña Ventas y abre un popup OWL en POS para confirmar cantidad e inclusión en el pedido.",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "product",
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pt",
            "label": "product.template",
            "sub": "x_has_associated_product",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "ses",
            "label": "pos.session",
            "sub": "_loader_params_product_product",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "pop",
            "label": "AssociatedProductPopup",
            "sub": "Cantidad + Incluir producto",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "ord",
            "label": "Líneas POS separadas",
            "sub": "Principal + Complemento",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pt",
            "ses"
          ],
          [
            "ses",
            "pop"
          ],
          [
            "pop",
            "ord"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.session",
        "product.product",
        "product.template"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_associated_product.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_associated_product_templates.xml"
      ],
      "xml_views": [
        "views/product_template_views.xml"
      ],
      "views": [
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_form_view",
          "id": "product_template_form_view_inherit_pos_associated_product"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_pos_associated_product.py"
      ],
      "test_methods": 5,
      "py_lines": 161,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_associated_product",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_associated_product.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_associated_product --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_associated_product --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_associated_product --stop-after-init"
      }
    },
    {
      "slug": "pos_associated_service",
      "category": "pos",
      "featured": false,
      "title": "Servicios Asociados en POS",
      "tagline": "Vincula un producto de tipo Servicio en la pestaña Ventas y abre un popup OWL en POS para confirmar cantidad e inclusión en el pedido.",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "product",
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pt",
            "label": "product.template",
            "sub": "x_has_associated_service",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "ses",
            "label": "pos.session",
            "sub": "_loader_params_product_product",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "pop",
            "label": "AssociatedServicePopup",
            "sub": "Cantidad + Incluir servicio",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "ord",
            "label": "Líneas POS separadas",
            "sub": "Producto + Servicio",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pt",
            "ses"
          ],
          [
            "ses",
            "pop"
          ],
          [
            "pop",
            "ord"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.session",
        "product.product",
        "product.template"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/pos_associated_service.js"
      ],
      "qweb_files": [
        "static/src/xml/pos_associated_service_templates.xml"
      ],
      "xml_views": [
        "views/product_template_views.xml"
      ],
      "views": [
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_form_view",
          "id": "product_template_form_view_inherit_pos_associated_service"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 82,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_associated_service",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_associated_service.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_associated_service --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_associated_service --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "pos_multiple_barcodes_search",
      "category": "pos",
      "featured": false,
      "title": "Búsqueda por Múltiples Códigos de Barras en POS",
      "tagline": "Extiende la carga, búsqueda de texto, índice de escáner y búsqueda en servidor del POS para reconocer códigos adicionales de product_multiple_barcodes.",
      "version": "17.0.1.0.1",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "product_multiple_barcodes"
      ],
      "internal_depends": [],
      "external_depends": [
        {
          "slug": "product_multiple_barcodes",
          "name": "Product Multiple Barcodes",
          "author": "VentorTech",
          "license": "LGPL-3",
          "github_url": "https://github.com/ventor-tech/merp/tree/17.0/product_multiple_barcodes",
          "apps_url": "https://apps.odoo.com/apps/modules/17.0/product_multiple_barcodes"
        }
      ],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pmb",
            "label": "product.barcode.multi",
            "sub": "VentorTech (externo)",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "srv",
            "label": "pos.session",
            "sub": "search_read · find_by_barcode",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "idx",
            "label": "PosDB._product_search_string",
            "sub": "Búsqueda por texto",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "scan",
            "label": "PosDB.product_by_barcode",
            "sub": "Escáner / add & remove",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pmb",
            "srv"
          ],
          [
            "srv",
            "idx"
          ],
          [
            "srv",
            "scan"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.session"
      ],
      "controllers": [],
      "js_files": [
        "static/src/app/pos_multi_barcodes_search.js"
      ],
      "qweb_files": [],
      "xml_views": [],
      "views": [],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 51,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_multiple_barcodes_search",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_multiple_barcodes_search.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_multiple_barcodes_search --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_multiple_barcodes_search --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "pos_inventario_inicial",
      "category": "inventario",
      "featured": true,
      "title": "Inventario Inicial Ciego",
      "tagline": "Suite completa de conteo físico ciego para Odoo 17: rutas compartidas, PIN individual y por compañía, editor de planos, tienda virtual y dashboards de incidencias.",
      "version": "17.0.2.0.44",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "stock",
        "barcodes",
        "bus"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "cfg",
            "label": "Ajustes / Anaqueles / Rutas",
            "sub": "PIN hash · pos.inventory.route",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "map",
            "label": "Editor de Planos",
            "sub": "4 diseños · secciones · A*",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "cap",
            "label": "Captura Ciega OWL",
            "sub": "inventory_client_action.js",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "run",
            "label": "Vueltas Compartidas",
            "sub": "route.run · bitácora inmutable",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "vst",
            "label": "Tienda Virtual",
            "sub": "Último conteo terminado",
            "col": 2,
            "row": 2,
            "tone": "teal"
          },
          {
            "id": "inc",
            "label": "Dashboards Incidencias",
            "sub": "Almacén / Administración",
            "col": 3,
            "row": 1,
            "tone": "neutral"
          }
        ],
        "edges": [
          [
            "cfg",
            "cap"
          ],
          [
            "map",
            "cap"
          ],
          [
            "map",
            "vst"
          ],
          [
            "cap",
            "run"
          ],
          [
            "run",
            "vst"
          ],
          [
            "run",
            "inc"
          ],
          [
            "cap",
            "inc"
          ]
        ]
      },
      "models_new": [
        {
          "name": "pos.initial.inventory.event",
          "description": "Evento inmutable de inventario",
          "fields": 9,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.initial.inventory.line",
          "description": "Conteo de producto en inventario",
          "fields": 56,
          "methods": 14,
          "transient": false
        },
        {
          "name": "pos.initial.inventory.missing",
          "description": "Producto esperado no escaneado",
          "fields": 10,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.initial.inventory.session",
          "description": "Sesión de inventario físico",
          "fields": 26,
          "methods": 25,
          "transient": false
        },
        {
          "name": "pos.initial.inventory.task",
          "description": "Tarea de ubicación de inventario",
          "fields": 14,
          "methods": 3,
          "transient": false
        },
        {
          "name": "pos.initial.inventory.unregistered",
          "description": "Producto no dado de alta durante inventario",
          "fields": 13,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.inventory.incident",
          "description": "Incidencia de inventario por atender",
          "fields": 21,
          "methods": 11,
          "transient": false
        },
        {
          "name": "pos.inventory.incident.event",
          "description": "Historial de atención de incidencias",
          "fields": 6,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.inventory.incident.type",
          "description": "Tipo de incidencia de inventario",
          "fields": 6,
          "methods": 4,
          "transient": false
        },
        {
          "name": "pos.inventory.map",
          "description": "Plano del almacén",
          "fields": 4,
          "methods": 8,
          "transient": false
        },
        {
          "name": "pos.inventory.physical.location",
          "description": "Ubicación física habitual de inventario",
          "fields": 13,
          "methods": 9,
          "transient": false
        },
        {
          "name": "pos.inventory.product.location",
          "description": "Ubicación habitual de producto",
          "fields": 6,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.inventory.route",
          "description": "Ruta de inventariado",
          "fields": 5,
          "methods": 3,
          "transient": false
        },
        {
          "name": "pos.inventory.route.line",
          "description": "Parada de ruta de inventariado",
          "fields": 4,
          "methods": 1,
          "transient": false
        },
        {
          "name": "pos.inventory.route.run",
          "description": "Vuelta compartida de inventariado",
          "fields": 9,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.inventory.route.stop",
          "description": "Anaquel de vuelta compartida",
          "fields": 7,
          "methods": 2,
          "transient": false
        },
        {
          "name": "pos.inventory.settings",
          "description": "Ajustes de inventario físico",
          "fields": 14,
          "methods": 6,
          "transient": true
        }
      ],
      "models_ext": [
        "ir.ui.menu",
        "pos.initial.inventory.line",
        "pos.initial.inventory.missing",
        "pos.initial.inventory.session",
        "pos.initial.inventory.task",
        "pos.initial.inventory.unregistered",
        "pos.inventory.incident",
        "product.product",
        "res.company",
        "res.users",
        "stock.location"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/incident_dashboard.js",
        "static/src/js/inventory_client_action.js",
        "static/src/js/warehouse_map.js"
      ],
      "qweb_files": [
        "static/src/xml/incident_dashboard.xml",
        "static/src/xml/inventory_client_action.xml",
        "static/src/xml/warehouse_map.xml"
      ],
      "xml_views": [
        "data/incident_types.xml",
        "data/sequence.xml",
        "views/incident_dashboard_views.xml",
        "views/initial_inventory_menus.xml",
        "views/initial_inventory_views.xml",
        "views/inventory_map_views.xml",
        "views/inventory_route_views.xml",
        "views/inventory_run_views.xml",
        "views/inventory_settings_views.xml",
        "views/res_users_views.xml"
      ],
      "views": [
        {
          "model": "res.users",
          "type": "extension",
          "parent": "base.view_users_form",
          "id": "res_users_view_form_initial_inventory"
        },
        {
          "model": "pos.inventory.physical.location",
          "type": "tree",
          "parent": "",
          "id": "view_inventory_physical_location_tree"
        },
        {
          "model": "pos.inventory.physical.location",
          "type": "form",
          "parent": "",
          "id": "view_inventory_physical_location_form"
        },
        {
          "model": "pos.initial.inventory.session",
          "type": "tree",
          "parent": "",
          "id": "view_pos_initial_inventory_session_tree"
        },
        {
          "model": "pos.initial.inventory.session",
          "type": "form",
          "parent": "",
          "id": "view_pos_initial_inventory_session_form"
        },
        {
          "model": "pos.initial.inventory.line",
          "type": "tree",
          "parent": "",
          "id": "view_pos_initial_inventory_line_tree"
        },
        {
          "model": "pos.initial.inventory.line",
          "type": "form",
          "parent": "",
          "id": "view_pos_initial_inventory_line_form"
        },
        {
          "model": "pos.initial.inventory.missing",
          "type": "tree",
          "parent": "",
          "id": "view_pos_initial_inventory_missing_tree"
        },
        {
          "model": "pos.initial.inventory.event",
          "type": "tree",
          "parent": "",
          "id": "view_pos_initial_inventory_event_tree"
        },
        {
          "model": "pos.initial.inventory.unregistered",
          "type": "tree",
          "parent": "",
          "id": "view_pos_initial_inventory_unregistered_tree"
        },
        {
          "model": "pos.initial.inventory.unregistered",
          "type": "form",
          "parent": "",
          "id": "view_pos_initial_inventory_unregistered_form"
        },
        {
          "model": "pos.initial.inventory.line",
          "type": "search",
          "parent": "",
          "id": "view_pos_initial_inventory_line_search"
        },
        {
          "model": "product.product",
          "type": "extension",
          "parent": "product.product_normal_form_view",
          "id": "view_product_variant_inventory_locations"
        },
        {
          "model": "pos.inventory.settings",
          "type": "form",
          "parent": "",
          "id": "view_inventory_settings_form"
        },
        {
          "model": "pos.inventory.physical.location",
          "type": "tree",
          "parent": "",
          "id": "view_inventory_shelf_tree"
        },
        {
          "model": "pos.inventory.route",
          "type": "tree",
          "parent": "",
          "id": "view_inventory_route_tree"
        },
        {
          "model": "pos.inventory.route",
          "type": "form",
          "parent": "",
          "id": "view_inventory_route_form"
        },
        {
          "model": "pos.inventory.physical.location",
          "type": "extension",
          "parent": "view_inventory_physical_location_form",
          "id": "view_physical_location_shelf_fields"
        },
        {
          "model": "pos.initial.inventory.session",
          "type": "extension",
          "parent": "view_pos_initial_inventory_session_form",
          "id": "view_inventory_session_planned_route"
        },
        {
          "model": "pos.inventory.route.run",
          "type": "tree",
          "parent": "",
          "id": "view_inventory_run_tree"
        },
        {
          "model": "pos.inventory.route.run",
          "type": "form",
          "parent": "",
          "id": "view_inventory_run_form"
        },
        {
          "model": "pos.initial.inventory.session",
          "type": "extension",
          "parent": "view_pos_initial_inventory_session_form",
          "id": "view_inventory_session_shared_run"
        },
        {
          "model": "pos.inventory.map",
          "type": "tree",
          "parent": "",
          "id": "view_inventory_map_tree"
        },
        {
          "model": "pos.inventory.map",
          "type": "form",
          "parent": "",
          "id": "view_inventory_map_form"
        },
        {
          "model": "pos.inventory.incident.type",
          "type": "tree",
          "parent": "",
          "id": "view_inventory_incident_type_tree"
        },
        {
          "model": "pos.inventory.incident.type",
          "type": "form",
          "parent": "",
          "id": "view_inventory_incident_type_form"
        },
        {
          "model": "pos.inventory.incident.type",
          "type": "search",
          "parent": "",
          "id": "view_inventory_incident_type_search"
        },
        {
          "model": "pos.initial.inventory.line",
          "type": "extension",
          "parent": "view_pos_initial_inventory_line_tree",
          "id": "view_incident_label_line_tree"
        },
        {
          "model": "pos.initial.inventory.line",
          "type": "extension",
          "parent": "view_pos_initial_inventory_line_form",
          "id": "view_incident_label_line_form"
        }
      ],
      "report_files": [],
      "security_xml": [
        "security/incident_security.xml",
        "security/inventory_security.xml"
      ],
      "acl": [
        {
          "id": "access_incident_type_capture",
          "model": "pos.inventory.incident.type",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_incident_type_warehouse",
          "model": "pos.inventory.incident.type",
          "group": "pos_inventario_inicial.group_inventory_dashboard_warehouse",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_incident_type_admin",
          "model": "pos.inventory.incident.type",
          "group": "pos_inventario_inicial.group_inventory_dashboard_admin",
          "r": true,
          "w": true,
          "c": true,
          "u": false
        },
        {
          "id": "access_incident_warehouse",
          "model": "pos.inventory.incident",
          "group": "pos_inventario_inicial.group_inventory_dashboard_warehouse",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_incident_event_warehouse",
          "model": "pos.inventory.incident.event",
          "group": "pos_inventario_inicial.group_inventory_dashboard_warehouse",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_map_user",
          "model": "pos.inventory.map",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_map_dashboard",
          "model": "pos.inventory.map",
          "group": "pos_inventario_inicial.group_inventory_dashboard_warehouse",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_map_manager",
          "model": "pos.inventory.map",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_inventory_run_user",
          "model": "pos.inventory.route.run",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_stop_user",
          "model": "pos.inventory.route.stop",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_route_user",
          "model": "pos.inventory.route",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_route_manager",
          "model": "pos.inventory.route",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_inventory_route_line_user",
          "model": "pos.inventory.route.line",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_route_line_manager",
          "model": "pos.inventory.route.line",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_inventory_settings_manager",
          "model": "pos.inventory.settings",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_inventory_physical_location_user",
          "model": "pos.inventory.physical.location",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_physical_location_dashboard",
          "model": "pos.inventory.physical.location",
          "group": "pos_inventario_inicial.group_inventory_dashboard_warehouse",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_product_location_user",
          "model": "pos.inventory.product.location",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_initial_inventory_session_user",
          "model": "pos.initial.inventory.session",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_initial_inventory_task_user",
          "model": "pos.initial.inventory.task",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_initial_inventory_line_user",
          "model": "pos.initial.inventory.line",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_initial_inventory_missing_user",
          "model": "pos.initial.inventory.missing",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_initial_inventory_unregistered_user",
          "model": "pos.initial.inventory.unregistered",
          "group": "stock.group_stock_user",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_inventory_physical_location_manager",
          "model": "pos.inventory.physical.location",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_inventory_product_location_manager",
          "model": "pos.inventory.product.location",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_initial_inventory_session_manager",
          "model": "pos.initial.inventory.session",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_initial_inventory_task_manager",
          "model": "pos.initial.inventory.task",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_initial_inventory_line_manager",
          "model": "pos.initial.inventory.line",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_initial_inventory_missing_manager",
          "model": "pos.initial.inventory.missing",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_pos_initial_inventory_event_manager",
          "model": "pos.initial.inventory.event",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": false,
          "c": false,
          "u": false
        },
        {
          "id": "access_pos_initial_inventory_unregistered_manager",
          "model": "pos.initial.inventory.unregistered",
          "group": "stock.group_stock_manager",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_inventory_configuration.py",
        "tests/test_inventory_default_type.py",
        "tests/test_inventory_exceptions.py",
        "tests/test_inventory_incident_dashboard.py",
        "tests/test_inventory_legacy_recovery.py",
        "tests/test_inventory_map.py",
        "tests/test_inventory_menu_access.py",
        "tests/test_inventory_pin_options.py",
        "tests/test_inventory_routes.py",
        "tests/test_inventory_shared_routes.py",
        "tests/test_inventory_shelf_details.py",
        "tests/test_inventory_workflow.py"
      ],
      "test_methods": 107,
      "py_lines": 7166,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_inventario_inicial",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_inventario_inicial.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_inventario_inicial --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_inventario_inicial --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /pos_inventario_inicial --stop-after-init"
      }
    },
    {
      "slug": "label_mass_print",
      "category": "inventario",
      "featured": false,
      "title": "Impresión Masiva de Etiquetas",
      "tagline": "Menú dedicado en Inventario para seleccionar variantes (inline o desde el Catálogo) y generar etiquetas QWeb/ZPL con cantidades individuales.",
      "version": "17.0.1.1.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "product",
        "stock"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "cat",
            "label": "Catálogo Kanban",
            "sub": "product.catalog.mixin",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "wiz",
            "label": "label.mass.print",
            "sub": "Cantidades por variante",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "lay",
            "label": "product.label.layout",
            "sub": "_prepare_report_data()",
            "col": 2,
            "row": 1,
            "tone": "teal"
          },
          {
            "id": "out",
            "label": "QWeb PDF / ZPL",
            "sub": "7 formatos estándar",
            "col": 3,
            "row": 1,
            "tone": "neutral"
          }
        ],
        "edges": [
          [
            "cat",
            "wiz"
          ],
          [
            "wiz",
            "lay"
          ],
          [
            "lay",
            "out"
          ]
        ]
      },
      "models_new": [
        {
          "name": "label.mass.print",
          "description": "Impresión masiva de etiquetas de productos",
          "fields": 6,
          "methods": 13,
          "transient": true
        },
        {
          "name": "label.mass.print.line",
          "description": "Línea de impresión masiva de etiquetas",
          "fields": 6,
          "methods": 3,
          "transient": true
        }
      ],
      "models_ext": [],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "views/label_mass_print_menu.xml",
        "wizard/label_mass_print_views.xml"
      ],
      "views": [
        {
          "model": "label.mass.print.line",
          "type": "tree",
          "parent": "",
          "id": "view_label_mass_print_line_tree"
        },
        {
          "model": "label.mass.print",
          "type": "form",
          "parent": "",
          "id": "view_label_mass_print_form_catalog"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [
        {
          "id": "access_label_mass_print_user",
          "model": "label.mass.print",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_label_mass_print_line_user",
          "model": "label.mass.print.line",
          "group": "stock.group_stock_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_label_mass_print.py"
      ],
      "test_methods": 20,
      "py_lines": 666,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/label_mass_print",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/label_mass_print.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i label_mass_print --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u label_mass_print --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /label_mass_print --stop-after-init"
      }
    },
    {
      "slug": "purchase_order_line_excel_import",
      "category": "inventario",
      "featured": false,
      "title": "Importación de Líneas de Compra desde Excel",
      "tagline": "Asistente en purchase.order para cargar líneas desde archivos .xlsx por código de barras con validación todo-o-nada y consolidación de cantidades.",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "purchase",
        "product"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "xlsx",
            "label": "Archivo .xlsx",
            "sub": "barcode · quantity (openpyxl)",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "wiz",
            "label": "Asistente Importación",
            "sub": "purchase.order.import.wizard",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "val",
            "label": "Validación todo-o-nada",
            "sub": "barcode.multi opcional",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "po",
            "label": "Líneas de compra",
            "sub": "purchase.order.line",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "xlsx",
            "wiz"
          ],
          [
            "wiz",
            "val"
          ],
          [
            "val",
            "po"
          ]
        ]
      },
      "models_new": [
        {
          "name": "purchase.order.import.wizard",
          "description": "Import purchase order lines from Excel",
          "fields": 9,
          "methods": 13,
          "transient": true
        }
      ],
      "models_ext": [
        "purchase.order"
      ],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "views/purchase_order_import_wizard_views.xml",
        "views/purchase_order_views.xml"
      ],
      "views": [
        {
          "model": "purchase.order.import.wizard",
          "type": "form",
          "parent": "",
          "id": "purchase_order_import_wizard_form"
        },
        {
          "model": "purchase.order",
          "type": "extension",
          "parent": "purchase.purchase_order_form",
          "id": "purchase_order_form_excel_import"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [
        {
          "id": "access_purchase_order_import_wizard_user",
          "model": "purchase.order.import.wizard",
          "group": "purchase.group_purchase_user",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 351,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/purchase_order_line_excel_import",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/purchase_order_line_excel_import.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i purchase_order_line_excel_import --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u purchase_order_line_excel_import --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "purchase_supplier_uom",
      "category": "inventario",
      "featured": false,
      "title": "Unidad de Medida de Compra por Proveedor",
      "tagline": "Define unidades de compra y múltiplos de empaque por proveedor en product.supplierinfo, conservando trazabilidad en OC, recepción y factura.",
      "version": "17.0.1.1.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "purchase_stock"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "sup",
            "label": "Proveedor / Tarifa",
            "sub": "product.supplierinfo",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "po",
            "label": "Orden de compra",
            "sub": "purchase.order.line",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "stk",
            "label": "Recepción (UdM base)",
            "sub": "stock.move · trace",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "inv",
            "label": "Factura proveedor",
            "sub": "account.move.line · trace",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "sup",
            "po"
          ],
          [
            "po",
            "stk"
          ],
          [
            "po",
            "inv"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "account.move.line",
        "product.supplierinfo",
        "purchase.order",
        "purchase.order.line",
        "stock.move"
      ],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "views/account_views.xml",
        "views/product_views.xml",
        "views/purchase_views.xml",
        "views/stock_views.xml"
      ],
      "views": [
        {
          "model": "product.supplierinfo",
          "type": "extension",
          "parent": "purchase.product_supplierinfo_tree_view2",
          "id": "view_product_supplierinfo_tree_vendor_uom"
        },
        {
          "model": "product.supplierinfo",
          "type": "extension",
          "parent": "product.product_supplierinfo_form_view",
          "id": "view_product_supplierinfo_form_vendor_uom"
        },
        {
          "model": "purchase.order",
          "type": "extension",
          "parent": "purchase.purchase_order_form",
          "id": "purchase_order_form_vendor_uom"
        },
        {
          "model": "stock.picking",
          "type": "extension",
          "parent": "stock.view_picking_form",
          "id": "stock_picking_form_supplier_uom_trace"
        },
        {
          "model": "stock.move",
          "type": "extension",
          "parent": "stock.view_move_form",
          "id": "stock_move_form_supplier_uom_trace"
        },
        {
          "model": "account.move",
          "type": "extension",
          "parent": "account.view_move_form",
          "id": "account_move_form_supplier_uom_trace"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 801,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/purchase_supplier_uom",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/purchase_supplier_uom.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i purchase_supplier_uom --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u purchase_supplier_uom --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "stock_receipt_purchase_price",
      "category": "inventario",
      "featured": false,
      "title": "Precio al Público en Recepciones",
      "tagline": "Muestra la columna informativa y de solo lectura Precio al público (lst_price) en recepciones entrantes, incluso sin orden de compra.",
      "version": "17.0.1.0.1",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "purchase_stock"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "prod",
            "label": "Ficha de producto",
            "sub": "lst_price + extras + moneda",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "uom",
            "label": "Unidad movimiento",
            "sub": "product_uom._compute_price",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "move",
            "label": "stock.move",
            "sub": "receipt_public_price (readonly)",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "ui",
            "label": "Recepción entrante",
            "sub": "stock.picking (incoming)",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "prod",
            "move"
          ],
          [
            "uom",
            "move"
          ],
          [
            "move",
            "ui"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "stock.move"
      ],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "views/stock_picking_views.xml"
      ],
      "views": [
        {
          "model": "stock.picking",
          "type": "extension",
          "parent": "stock.view_picking_form",
          "id": "stock_picking_form_purchase_price"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 54,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/stock_receipt_purchase_price",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/stock_receipt_purchase_price.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i stock_receipt_purchase_price --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u stock_receipt_purchase_price --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "stock_receipt_review",
      "category": "inventario",
      "featured": false,
      "title": "Revisión Visual de Recepciones",
      "tagline": "Agrega control visual de revisado, código de barras y filtros instantáneos en recepciones entrantes y órdenes de compra.",
      "version": "17.0.1.3.1",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "stock",
        "purchase"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "po",
            "label": "Orden de compra",
            "sub": "purchase.order.line",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "in",
            "label": "Recepción entrante",
            "sub": "stock.picking (incoming)",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "owl",
            "label": "Filtros OWL + Revisado",
            "sub": "Campos transitorios / copy=False",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "res",
            "label": "Búsqueda sin alterar stock",
            "sub": "barcode_ids opcional",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "po",
            "owl"
          ],
          [
            "in",
            "owl"
          ],
          [
            "owl",
            "res"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "purchase.order",
        "purchase.order.line",
        "stock.move",
        "stock.picking"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/purchase_product_search.js",
        "static/src/js/receipt_barcode_search.js"
      ],
      "qweb_files": [
        "static/src/xml/purchase_product_search.xml",
        "static/src/xml/receipt_barcode_search.xml"
      ],
      "xml_views": [
        "views/purchase_order_views.xml",
        "views/stock_picking_views.xml"
      ],
      "views": [
        {
          "model": "stock.picking",
          "type": "extension",
          "parent": "stock.view_picking_form",
          "id": "stock_picking_form_receipt_review"
        },
        {
          "model": "purchase.order",
          "type": "extension",
          "parent": "purchase.purchase_order_form",
          "id": "purchase_order_form_product_search"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_purchase_product_search.py",
        "tests/test_stock_receipt_review.py"
      ],
      "test_methods": 6,
      "py_lines": 259,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/stock_receipt_review",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/stock_receipt_review.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i stock_receipt_review --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u stock_receipt_review --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /stock_receipt_review --stop-after-init"
      }
    },
    {
      "slug": "account_payment_pos_ticket",
      "category": "ventas",
      "featured": false,
      "title": "Recibo de Pago Tipo Ticket POS",
      "tagline": "Imprime un ticket térmico de 80 mm al registrar pagos desde Facturación y añade reimpresión desde el pago publicado.",
      "version": "17.0.1.1.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "account"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "inv",
            "label": "Factura / Pago",
            "sub": "account.payment.register",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "act",
            "label": "Acción de ticket",
            "sub": "account_payment_pos_ticket.print",
            "col": 1,
            "row": 0,
            "tone": "primary"
          },
          {
            "id": "pdf",
            "label": "Reporte QWeb 80 mm",
            "sub": "report_payment_ticket",
            "col": 1,
            "row": 2,
            "tone": "teal"
          },
          {
            "id": "out",
            "label": "Impresión / PDF",
            "sub": "window.print() · Shift+P",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "inv",
            "act"
          ],
          [
            "inv",
            "pdf"
          ],
          [
            "act",
            "out"
          ],
          [
            "pdf",
            "out"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "account.payment",
        "account.payment.register",
        "ir.actions.report"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/payment_ticket_print.js"
      ],
      "qweb_files": [],
      "xml_views": [
        "views/account_payment_views.xml"
      ],
      "views": [
        {
          "model": "account.payment",
          "type": "extension",
          "parent": "account.view_account_payment_form",
          "id": "view_account_payment_form_pos_ticket"
        }
      ],
      "report_files": [
        "report/payment_ticket_report.xml"
      ],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_payment_ticket.py"
      ],
      "test_methods": 2,
      "py_lines": 193,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/account_payment_pos_ticket",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/account_payment_pos_ticket.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i account_payment_pos_ticket --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u account_payment_pos_ticket --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /account_payment_pos_ticket --stop-after-init"
      }
    },
    {
      "slug": "minimum_pricelist_rule",
      "category": "ventas",
      "featured": false,
      "title": "Monto Mínimo para Lista de Precios",
      "tagline": "Condiciona tarifas preferenciales en Punto de Venta a un monto mínimo base y valida el pedido también en servidor.",
      "version": "17.0.1.0.4",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "product"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "pl",
            "label": "Lista de precios",
            "sub": "minimum_rule_amount",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "pos",
            "label": "Carrito POS",
            "sub": "OrderWidget / OWL",
            "col": 1,
            "row": 0,
            "tone": "primary"
          },
          {
            "id": "srv",
            "label": "Validación servidor",
            "sub": "check_pos_minimum_prices",
            "col": 1,
            "row": 2,
            "tone": "teal"
          },
          {
            "id": "res",
            "label": "Tarifa aplicada",
            "sub": "Pública ↔ Especial",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "pl",
            "pos"
          ],
          [
            "pl",
            "srv"
          ],
          [
            "pos",
            "res"
          ],
          [
            "srv",
            "res"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.order",
        "pos.order.line",
        "pos.session",
        "product.pricelist"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/minimum_pricelist_rule.js"
      ],
      "qweb_files": [
        "static/src/xml/minimum_pricelist_rule_templates.xml"
      ],
      "xml_views": [
        "views/product_pricelist_views.xml"
      ],
      "views": [
        {
          "model": "product.pricelist",
          "type": "extension",
          "parent": "product.product_pricelist_view",
          "id": "product_pricelist_view_minimum_rule_inherit"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_minimum_prices.py"
      ],
      "test_methods": 3,
      "py_lines": 233,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/minimum_pricelist_rule",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/minimum_pricelist_rule.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i minimum_pricelist_rule --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u minimum_pricelist_rule --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /minimum_pricelist_rule --stop-after-init"
      }
    },
    {
      "slug": "product_auto_sale_price",
      "category": "ventas",
      "featured": false,
      "title": "Precio de Venta Automático",
      "tagline": "Calcula list_price desde el costo con herencia dinámica de categoría, sincronización de variantes, validaciones y recálculo masivo.",
      "version": "17.0.2.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "product"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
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
          {
            "id": "cat",
            "label": "product.category",
            "sub": "Regla por defecto",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "var",
            "label": "product.product",
            "sub": "Cambio standard_price",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "tmpl",
            "label": "product.template",
            "sub": "_apply_auto_sale_price()",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "out",
            "label": "list_price + UI",
            "sub": "Redondeo / Notificación",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "cat",
            "tmpl"
          ],
          [
            "var",
            "tmpl"
          ],
          [
            "tmpl",
            "out"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "product.category",
        "product.product",
        "product.template"
      ],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "data/server_actions.xml",
        "views/product_category_views.xml",
        "views/product_template_views.xml"
      ],
      "views": [
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_form_view",
          "id": "view_product_template_form_auto_price"
        },
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_tree_view",
          "id": "view_product_template_tree_auto_price"
        },
        {
          "model": "product.template",
          "type": "extension",
          "parent": "product.product_template_search_view",
          "id": "view_product_template_search_auto_price"
        },
        {
          "model": "product.category",
          "type": "extension",
          "parent": "product.product_category_form_view",
          "id": "view_product_category_form_auto_price"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [
        "tests/test_auto_sale_price.py"
      ],
      "test_methods": 7,
      "py_lines": 474,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/product_auto_sale_price",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/product_auto_sale_price.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i product_auto_sale_price --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u product_auto_sale_price --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /product_auto_sale_price --stop-after-init"
      }
    },
    {
      "slug": "product_pricelist_brand_rule",
      "category": "ventas",
      "featured": false,
      "title": "Regla de Lista de Precios por Marca",
      "tagline": "Agrega la condición Aplicar en = Marca (1_z_brand) en product.pricelist.item para Ventas y Punto de Venta.",
      "version": "17.0.1.0.5",
      "license": "AGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "product",
        "product_brand_inventory",
        "point_of_sale"
      ],
      "internal_depends": [],
      "external_depends": [
        {
          "slug": "product_brand_inventory",
          "name": "Product Brand in Inventory",
          "author": "Cybrosys Techno Solutions",
          "license": "AGPL-3",
          "github_url": "https://github.com/CybroOdoo/CybroAddons/tree/17.0/product_brand_inventory",
          "apps_url": "https://apps.odoo.com/apps/modules/17.0/product_brand_inventory"
        }
      ],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "brand",
            "label": "Marca",
            "sub": "product.brand",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "rule",
            "label": "Regla Pricelist",
            "sub": "1_z_brand · brand_id",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "sale",
            "label": "Ventas",
            "sub": "_is_applicable_for",
            "col": 2,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "pos",
            "label": "Punto de Venta",
            "sub": "Expansión por plantilla",
            "col": 2,
            "row": 2,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "brand",
            "rule"
          ],
          [
            "rule",
            "sale"
          ],
          [
            "rule",
            "pos"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.session",
        "product.pricelist.item"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/product_pricelist_brand_rule.js"
      ],
      "qweb_files": [],
      "xml_views": [
        "views/product_pricelist_item_views.xml"
      ],
      "views": [
        {
          "model": "product.pricelist.item",
          "type": "extension",
          "parent": "product.product_pricelist_item_form_view",
          "id": "product_pricelist_item_form_view_brand_inherit"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 211,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/product_pricelist_brand_rule",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/product_pricelist_brand_rule.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i product_pricelist_brand_rule --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u product_pricelist_brand_rule --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "sale_quotation_direct_pdf",
      "category": "ventas",
      "featured": false,
      "title": "Descarga Directa de Cotización PDF",
      "tagline": "Agrega el botón Descargar cotización PDF en el encabezado de sale.order para obtener el PDF en un solo clic.",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "btn",
            "label": "Formulario Ventas",
            "sub": "sale.order · draft / sent",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "act",
            "label": "action_download_quotation_pdf",
            "sub": "sale_quotation_direct_pdf",
            "col": 1,
            "row": 0,
            "tone": "primary"
          },
          {
            "id": "pdf",
            "label": "PDF Cotización",
            "sub": "sale.action_report_saleorder",
            "col": 2,
            "row": 0,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "btn",
            "act"
          ],
          [
            "act",
            "pdf"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "sale.order"
      ],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "views/sale_order_views.xml"
      ],
      "views": [
        {
          "model": "sale.order",
          "type": "extension",
          "parent": "sale.view_order_form",
          "id": "view_order_form_direct_quotation_pdf"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 21,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/sale_quotation_direct_pdf",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/sale_quotation_direct_pdf.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i sale_quotation_direct_pdf --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u sale_quotation_direct_pdf --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "sale_report_compact",
      "category": "ventas",
      "featured": false,
      "title": "Reporte de Ventas Compacto",
      "tagline": "Reduce el espaciado vertical en las líneas PDF de cotizaciones y pedidos de venta manteniendo la tipografía estándar de Odoo.",
      "version": "17.0.1.0.1",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "sale"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "tpl",
            "label": "Plantilla estándar",
            "sub": "sale.report_saleorder_document",
            "col": 0,
            "row": 0,
            "tone": "neutral"
          },
          {
            "id": "css",
            "label": "sale_report_compact",
            "sub": "Inyección <style> · 3 px / 1.15",
            "col": 1,
            "row": 0,
            "tone": "primary"
          },
          {
            "id": "pdf",
            "label": "PDF Cotización",
            "sub": "wkhtmltopdf · 1 pág. A4",
            "col": 2,
            "row": 0,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "tpl",
            "css"
          ],
          [
            "css",
            "pdf"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [],
      "views": [],
      "report_files": [
        "report/sale_report_templates.xml"
      ],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 15,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/sale_report_compact",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/sale_report_compact.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i sale_report_compact --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u sale_report_compact --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "community_iot_box",
      "category": "iot",
      "featured": true,
      "title": "IoT Box Community",
      "tagline": "Conecta dispositivos, supervisa estaciones y gestiona la impresión remota desde Odoo 17 Community.",
      "version": "17.0.6.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": true,
      "depends": [
        "base",
        "web"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "https://apps.odoo.com/apps/modules/17.0/community_iot_box",
      "apps_downloads": 303,
      "overview": [
        "En Odoo 17, una estación IoT sirve de enlace entre la base de datos y los dispositivos de tu red. Un agente externo registra la estación y comunica su disponibilidad a Odoo.",
        "Cuando envías una impresión, el trabajo queda en la cola hasta que el agente lo recoge. El agente comunica el resultado para que puedas distinguir los trabajos pendientes de los completados o fallidos."
      ],
      "highlights": [
        "Registro de estaciones mediante token y seguimiento de la última conexión.",
        "Sincronización de dispositivos desde el agente externo.",
        "Consulta de la cola, reintento y cancelación de trabajos de documentos.",
        "Prueba de conexión y envío de una página de prueba."
      ],
      "usage_steps": [
        "Instala community_iot_box de la rama 17.0 en Odoo 17 Community.",
        "Crea una estación y genera su token. Configura el agente externo con la dirección de Odoo y los datos de registro.",
        "Comprueba la conexión y revisa los dispositivos sincronizados.",
        "Selecciona una impresora, envía una página de prueba y comprueba el resultado en la cola."
      ],
      "deploy_notes": "",
      "architecture": {
        "nodes": [
          {
            "id": "box",
            "label": "Odoo 17",
            "sub": "Cola de trabajos",
            "col": 0,
            "row": 0,
            "tone": "primary"
          },
          {
            "id": "agent",
            "label": "Agente IoT",
            "sub": "Registro y consulta",
            "col": 1,
            "row": 0,
            "tone": "teal"
          },
          {
            "id": "device",
            "label": "Impresora",
            "sub": "Dispositivo local",
            "col": 2,
            "row": 0,
            "tone": "neutral"
          }
        ],
        "edges": [
          [
            "box",
            "agent"
          ],
          [
            "agent",
            "device"
          ]
        ]
      },
      "models_new": [
        {
          "name": "community_iot_box.iot_box",
          "description": "Community IoT Box",
          "fields": 20,
          "methods": 23,
          "transient": false
        },
        {
          "name": "community_iot_box.iot_device",
          "description": "Community IoT Device",
          "fields": 35,
          "methods": 14,
          "transient": false
        },
        {
          "name": "community_iot_box.iot_job",
          "description": "Community IoT Job",
          "fields": 26,
          "methods": 18,
          "transient": false
        }
      ],
      "models_ext": [],
      "controllers": [
        {
          "routes": [
            "/iot/api/v1/register"
          ],
          "method": "api_register",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/heartbeat"
          ],
          "method": "api_heartbeat",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/telemetry"
          ],
          "method": "api_telemetry",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/jobs/poll"
          ],
          "method": "api_jobs_poll",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/jobs/<int:job_id>/document"
          ],
          "method": "api_job_document",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/jobs/lease/renew"
          ],
          "method": "api_jobs_lease_renew",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/jobs/result"
          ],
          "method": "api_jobs_result",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/config"
          ],
          "method": "api_config",
          "file": "controllers/iot_api.py"
        },
        {
          "routes": [
            "/iot/api/v1/devices/sync"
          ],
          "method": "api_devices_sync",
          "file": "controllers/iot_api.py"
        }
      ],
      "js_files": [
        "static/src/js/iot_dashboard.js"
      ],
      "qweb_files": [
        "static/src/xml/iot_dashboard.xml"
      ],
      "xml_views": [
        "data/iot_cron.xml",
        "views/iot_menu_views.xml"
      ],
      "views": [
        {
          "model": "community_iot_box.iot_box",
          "type": "kanban",
          "parent": "",
          "id": "view_community_iot_box_kanban"
        },
        {
          "model": "community_iot_box.iot_box",
          "type": "tree",
          "parent": "",
          "id": "view_community_iot_box_tree"
        },
        {
          "model": "community_iot_box.iot_box",
          "type": "form",
          "parent": "",
          "id": "view_community_iot_box_form"
        },
        {
          "model": "community_iot_box.iot_device",
          "type": "tree",
          "parent": "",
          "id": "view_community_iot_device_tree"
        },
        {
          "model": "community_iot_box.iot_device",
          "type": "form",
          "parent": "",
          "id": "view_community_iot_device_form"
        },
        {
          "model": "community_iot_box.iot_job",
          "type": "tree",
          "parent": "",
          "id": "view_community_iot_job_tree"
        },
        {
          "model": "community_iot_box.iot_job",
          "type": "form",
          "parent": "",
          "id": "view_community_iot_job_form"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [
        {
          "id": "access_community_iot_box_admin",
          "model": "community.iot.box.iot.box",
          "group": "base.group_system",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_community_iot_device_admin",
          "model": "community.iot.box.iot.device",
          "group": "base.group_system",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        },
        {
          "id": "access_community_iot_job_admin",
          "model": "community.iot.box.iot.job",
          "group": "base.group_system",
          "r": true,
          "w": true,
          "c": true,
          "u": true
        }
      ],
      "test_files": [
        "tests/test_iot_api.py",
        "tests/test_iot_dashboard.py",
        "tests/test_iot_document.py",
        "tests/test_iot_job.py"
      ],
      "test_methods": 66,
      "py_lines": 3844,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/community_iot_box",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/community_iot_box.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i community_iot_box --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u community_iot_box --stop-after-init",
        "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /community_iot_box --stop-after-init"
      },
      "ports": {
        "17": {
          "slug": "community_iot_box",
          "category": "iot",
          "featured": true,
          "title": "IoT Box Community",
          "tagline": "Conecta dispositivos, supervisa estaciones y gestiona la impresión remota desde Odoo 17 Community.",
          "version": "17.0.6.0.0",
          "license": "LGPL-3",
          "author": "Julio César Arias Gaytán · JDA Solutions",
          "application": true,
          "depends": [
            "base",
            "web"
          ],
          "internal_depends": [],
          "external_depends": [],
          "companions": [],
          "apps_url": "https://apps.odoo.com/apps/modules/17.0/community_iot_box",
          "apps_downloads": 303,
          "overview": [
            "En Odoo 17, una estación IoT sirve de enlace entre la base de datos y los dispositivos de tu red. Un agente externo registra la estación y comunica su disponibilidad a Odoo.",
            "Cuando envías una impresión, el trabajo queda en la cola hasta que el agente lo recoge. El agente comunica el resultado para que puedas distinguir los trabajos pendientes de los completados o fallidos."
          ],
          "highlights": [
            "Registro de estaciones mediante token y seguimiento de la última conexión.",
            "Sincronización de dispositivos desde el agente externo.",
            "Consulta de la cola, reintento y cancelación de trabajos de documentos.",
            "Prueba de conexión y envío de una página de prueba."
          ],
          "usage_steps": [
            "Instala community_iot_box de la rama 17.0 en Odoo 17 Community.",
            "Crea una estación y genera su token. Configura el agente externo con la dirección de Odoo y los datos de registro.",
            "Comprueba la conexión y revisa los dispositivos sincronizados.",
            "Selecciona una impresora, envía una página de prueba y comprueba el resultado en la cola."
          ],
          "deploy_notes": "",
          "architecture": {
            "nodes": [
              {
                "id": "box",
                "label": "Odoo 17",
                "sub": "Cola de trabajos",
                "col": 0,
                "row": 0,
                "tone": "primary"
              },
              {
                "id": "agent",
                "label": "Agente IoT",
                "sub": "Registro y consulta",
                "col": 1,
                "row": 0,
                "tone": "teal"
              },
              {
                "id": "device",
                "label": "Impresora",
                "sub": "Dispositivo local",
                "col": 2,
                "row": 0,
                "tone": "neutral"
              }
            ],
            "edges": [
              [
                "box",
                "agent"
              ],
              [
                "agent",
                "device"
              ]
            ]
          },
          "models_new": [
            {
              "name": "community_iot_box.iot_box",
              "description": "Community IoT Box",
              "fields": 20,
              "methods": 23,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_device",
              "description": "Community IoT Device",
              "fields": 35,
              "methods": 14,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_job",
              "description": "Community IoT Job",
              "fields": 26,
              "methods": 18,
              "transient": false
            }
          ],
          "models_ext": [],
          "controllers": [
            {
              "routes": [
                "/iot/api/v1/register"
              ],
              "method": "api_register",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/heartbeat"
              ],
              "method": "api_heartbeat",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/telemetry"
              ],
              "method": "api_telemetry",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/poll"
              ],
              "method": "api_jobs_poll",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/<int:job_id>/document"
              ],
              "method": "api_job_document",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/lease/renew"
              ],
              "method": "api_jobs_lease_renew",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/result"
              ],
              "method": "api_jobs_result",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/config"
              ],
              "method": "api_config",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/devices/sync"
              ],
              "method": "api_devices_sync",
              "file": "controllers/iot_api.py"
            }
          ],
          "js_files": [
            "static/src/js/iot_dashboard.js"
          ],
          "qweb_files": [
            "static/src/xml/iot_dashboard.xml"
          ],
          "xml_views": [
            "data/iot_cron.xml",
            "views/iot_menu_views.xml"
          ],
          "views": [
            {
              "model": "community_iot_box.iot_box",
              "type": "kanban",
              "parent": "",
              "id": "view_community_iot_box_kanban"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "tree",
              "parent": "",
              "id": "view_community_iot_box_tree"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_box_form"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "tree",
              "parent": "",
              "id": "view_community_iot_device_tree"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_device_form"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "tree",
              "parent": "",
              "id": "view_community_iot_job_tree"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_job_form"
            }
          ],
          "report_files": [],
          "security_xml": [],
          "acl": [
            {
              "id": "access_community_iot_box_admin",
              "model": "community.iot.box.iot.box",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_device_admin",
              "model": "community.iot.box.iot.device",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_job_admin",
              "model": "community.iot.box.iot.job",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            }
          ],
          "test_files": [
            "tests/test_iot_api.py",
            "tests/test_iot_dashboard.py",
            "tests/test_iot_document.py",
            "tests/test_iot_job.py"
          ],
          "test_methods": 66,
          "py_lines": 3844,
          "branch": "17.0",
          "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/community_iot_box",
          "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/community_iot_box.zip",
          "cli": {
            "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i community_iot_box --stop-after-init",
            "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u community_iot_box --stop-after-init",
            "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /community_iot_box --stop-after-init"
          }
        },
        "18": {
          "slug": "community_iot_box",
          "category": "iot",
          "featured": true,
          "title": "IoT Box Community",
          "tagline": "Conecta dispositivos, supervisa estaciones y gestiona la impresión remota desde Odoo 18 Community.",
          "version": "18.0.3.0.0",
          "license": "LGPL-3",
          "author": "Julio César Arias Gaytán · JDA Solutions",
          "application": true,
          "depends": [
            "base",
            "web"
          ],
          "internal_depends": [],
          "external_depends": [],
          "companions": [],
          "apps_url": "https://apps.odoo.com/apps/modules/18.0/community_iot_box",
          "apps_downloads": null,
          "overview": [
            "En Odoo 18, una estación IoT sirve de enlace entre la base de datos y los dispositivos de tu red. Un agente externo registra la estación y comunica su disponibilidad a Odoo.",
            "Cuando envías una impresión, el trabajo queda en la cola hasta que el agente lo recoge. El agente comunica el resultado para que puedas distinguir los trabajos pendientes de los completados o fallidos."
          ],
          "highlights": [
            "Registro de estaciones mediante token y seguimiento de la última conexión.",
            "Sincronización de dispositivos desde el agente externo.",
            "Consulta de la cola, reintento y cancelación de trabajos de documentos.",
            "Prueba de conexión y envío de una página de prueba."
          ],
          "usage_steps": [
            "Instala community_iot_box de la rama 18.0 en Odoo 18 Community.",
            "Crea una estación y genera su token. Configura el agente externo con la dirección de Odoo y los datos de registro.",
            "Comprueba la conexión y revisa los dispositivos sincronizados.",
            "Selecciona una impresora, envía una página de prueba y comprueba el resultado en la cola."
          ],
          "deploy_notes": "",
          "architecture": {
            "nodes": [
              {
                "id": "box",
                "label": "Odoo 18",
                "sub": "Cola de trabajos",
                "col": 0,
                "row": 0,
                "tone": "primary"
              },
              {
                "id": "agent",
                "label": "Agente IoT",
                "sub": "Registro y consulta",
                "col": 1,
                "row": 0,
                "tone": "teal"
              },
              {
                "id": "device",
                "label": "Impresora",
                "sub": "Dispositivo local",
                "col": 2,
                "row": 0,
                "tone": "neutral"
              }
            ],
            "edges": [
              [
                "box",
                "agent"
              ],
              [
                "agent",
                "device"
              ]
            ]
          },
          "models_new": [
            {
              "name": "community_iot_box.iot_box",
              "description": "Community IoT Box",
              "fields": 20,
              "methods": 23,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_device",
              "description": "Community IoT Device",
              "fields": 35,
              "methods": 14,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_job",
              "description": "Community IoT Job",
              "fields": 26,
              "methods": 18,
              "transient": false
            }
          ],
          "models_ext": [],
          "controllers": [
            {
              "routes": [
                "/iot/api/v1/register"
              ],
              "method": "api_register",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/heartbeat"
              ],
              "method": "api_heartbeat",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/telemetry"
              ],
              "method": "api_telemetry",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/poll"
              ],
              "method": "api_jobs_poll",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/<int:job_id>/document"
              ],
              "method": "api_job_document",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/lease/renew"
              ],
              "method": "api_jobs_lease_renew",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/result"
              ],
              "method": "api_jobs_result",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/config"
              ],
              "method": "api_config",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/devices/sync"
              ],
              "method": "api_devices_sync",
              "file": "controllers/iot_api.py"
            }
          ],
          "js_files": [
            "static/src/js/iot_dashboard.js"
          ],
          "qweb_files": [
            "static/src/xml/iot_dashboard.xml"
          ],
          "xml_views": [
            "data/iot_cron.xml",
            "views/iot_menu_views.xml"
          ],
          "views": [
            {
              "model": "community_iot_box.iot_box",
              "type": "kanban",
              "parent": "",
              "id": "view_community_iot_box_kanban"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "list",
              "parent": "",
              "id": "view_community_iot_box_tree"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_box_form"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "list",
              "parent": "",
              "id": "view_community_iot_device_tree"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_device_form"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "list",
              "parent": "",
              "id": "view_community_iot_job_tree"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_job_form"
            }
          ],
          "report_files": [],
          "security_xml": [],
          "acl": [
            {
              "id": "access_community_iot_box_admin",
              "model": "community.iot.box.iot.box",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_device_admin",
              "model": "community.iot.box.iot.device",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_job_admin",
              "model": "community.iot.box.iot.job",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            }
          ],
          "test_files": [
            "tests/test_iot_api.py",
            "tests/test_iot_dashboard.py",
            "tests/test_iot_document.py",
            "tests/test_iot_job.py"
          ],
          "test_methods": 66,
          "py_lines": 3790,
          "branch": "18.0",
          "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/18.0/community_iot_box",
          "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/18.0-latest/community_iot_box.zip",
          "cli": {
            "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i community_iot_box --stop-after-init",
            "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u community_iot_box --stop-after-init",
            "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /community_iot_box --stop-after-init"
          }
        },
        "19": {
          "slug": "community_iot_box",
          "category": "iot",
          "featured": true,
          "title": "IoT Box Community",
          "tagline": "Conecta dispositivos, supervisa estaciones y gestiona la impresión remota desde Odoo 19 Community.",
          "version": "19.0.3.0.0",
          "license": "LGPL-3",
          "author": "Julio César Arias Gaytán · JDA Solutions",
          "application": true,
          "depends": [
            "base",
            "web"
          ],
          "internal_depends": [],
          "external_depends": [],
          "companions": [],
          "apps_url": "https://apps.odoo.com/apps/modules/19.0/community_iot_box",
          "apps_downloads": null,
          "overview": [
            "En Odoo 19, una estación IoT sirve de enlace entre la base de datos y los dispositivos de tu red. Un agente externo registra la estación y comunica su disponibilidad a Odoo.",
            "Cuando envías una impresión, el trabajo queda en la cola hasta que el agente lo recoge. El agente comunica el resultado para que puedas distinguir los trabajos pendientes de los completados o fallidos."
          ],
          "highlights": [
            "Registro de estaciones mediante token y seguimiento de la última conexión.",
            "Sincronización de dispositivos desde el agente externo.",
            "Consulta de la cola, reintento y cancelación de trabajos de documentos.",
            "Prueba de conexión y envío de una página de prueba."
          ],
          "usage_steps": [
            "Instala community_iot_box de la rama 19.0 en Odoo 19 Community.",
            "Crea una estación y genera su token. Configura el agente externo con la dirección de Odoo y los datos de registro.",
            "Comprueba la conexión y revisa los dispositivos sincronizados.",
            "Selecciona una impresora, envía una página de prueba y comprueba el resultado en la cola."
          ],
          "deploy_notes": "",
          "architecture": {
            "nodes": [
              {
                "id": "box",
                "label": "Odoo 19",
                "sub": "Cola de trabajos",
                "col": 0,
                "row": 0,
                "tone": "primary"
              },
              {
                "id": "agent",
                "label": "Agente IoT",
                "sub": "Registro y consulta",
                "col": 1,
                "row": 0,
                "tone": "teal"
              },
              {
                "id": "device",
                "label": "Impresora",
                "sub": "Dispositivo local",
                "col": 2,
                "row": 0,
                "tone": "neutral"
              }
            ],
            "edges": [
              [
                "box",
                "agent"
              ],
              [
                "agent",
                "device"
              ]
            ]
          },
          "models_new": [
            {
              "name": "community_iot_box.iot_box",
              "description": "Community IoT Box",
              "fields": 20,
              "methods": 23,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_device",
              "description": "Community IoT Device",
              "fields": 35,
              "methods": 14,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_job",
              "description": "Community IoT Job",
              "fields": 26,
              "methods": 18,
              "transient": false
            }
          ],
          "models_ext": [],
          "controllers": [
            {
              "routes": [
                "/iot/api/v1/register"
              ],
              "method": "api_register",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/heartbeat"
              ],
              "method": "api_heartbeat",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/telemetry"
              ],
              "method": "api_telemetry",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/poll"
              ],
              "method": "api_jobs_poll",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/<int:job_id>/document"
              ],
              "method": "api_job_document",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/lease/renew"
              ],
              "method": "api_jobs_lease_renew",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/result"
              ],
              "method": "api_jobs_result",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/config"
              ],
              "method": "api_config",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/devices/sync"
              ],
              "method": "api_devices_sync",
              "file": "controllers/iot_api.py"
            }
          ],
          "js_files": [
            "static/src/js/iot_dashboard.js"
          ],
          "qweb_files": [
            "static/src/xml/iot_dashboard.xml"
          ],
          "xml_views": [
            "data/iot_cron.xml",
            "views/iot_menu_views.xml"
          ],
          "views": [
            {
              "model": "community_iot_box.iot_box",
              "type": "kanban",
              "parent": "",
              "id": "view_community_iot_box_kanban"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "list",
              "parent": "",
              "id": "view_community_iot_box_tree"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_box_form"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "list",
              "parent": "",
              "id": "view_community_iot_device_tree"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_device_form"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "list",
              "parent": "",
              "id": "view_community_iot_job_tree"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_job_form"
            }
          ],
          "report_files": [],
          "security_xml": [],
          "acl": [
            {
              "id": "access_community_iot_box_admin",
              "model": "community.iot.box.iot.box",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_device_admin",
              "model": "community.iot.box.iot.device",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_job_admin",
              "model": "community.iot.box.iot.job",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            }
          ],
          "test_files": [
            "tests/test_iot_api.py",
            "tests/test_iot_dashboard.py",
            "tests/test_iot_document.py",
            "tests/test_iot_job.py"
          ],
          "test_methods": 66,
          "py_lines": 3790,
          "branch": "19.0",
          "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/19.0/community_iot_box",
          "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/19.0-latest/community_iot_box.zip",
          "cli": {
            "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i community_iot_box --stop-after-init",
            "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u community_iot_box --stop-after-init",
            "test": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_PRUEBAS> --test-tags /community_iot_box --stop-after-init"
          }
        },
        "local": {
          "slug": "community_iot_box",
          "category": "iot",
          "featured": true,
          "title": "IoT Box Community",
          "tagline": "Gestión de IoT Boxes, dispositivos y cola de trabajos de impresión para Odoo 17 Community.",
          "version": "17.0.2.0.0",
          "license": "LGPL-3",
          "author": "Julio César Arias Gaytán · JDA Solutions",
          "application": true,
          "depends": [
            "base",
            "web"
          ],
          "internal_depends": [],
          "external_depends": [],
          "companions": [],
          "apps_url": "https://apps.odoo.com/apps/modules/17.0/community_iot_box",
          "apps_downloads": 303,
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
          "deploy_notes": "",
          "architecture": {
            "nodes": [
              {
                "id": "pos",
                "label": "Puente POS",
                "sub": "pos_community_iot",
                "col": 0,
                "row": 0,
                "tone": "neutral"
              },
              {
                "id": "sale",
                "label": "Puente Ventas",
                "sub": "sale_community_iot",
                "col": 0,
                "row": 2,
                "tone": "neutral"
              },
              {
                "id": "hub",
                "label": "IoT Box Community",
                "sub": "Cola de trabajos",
                "col": 1,
                "row": 1,
                "tone": "primary"
              },
              {
                "id": "dev",
                "label": "Dispositivo IoT",
                "sub": "Estado / Reintento",
                "col": 2,
                "row": 1,
                "tone": "teal"
              },
              {
                "id": "prt",
                "label": "Impresora Red",
                "sub": "Térmica / Láser",
                "col": 3,
                "row": 1,
                "tone": "neutral"
              }
            ],
            "edges": [
              [
                "pos",
                "hub"
              ],
              [
                "sale",
                "hub"
              ],
              [
                "hub",
                "dev"
              ],
              [
                "dev",
                "prt"
              ]
            ]
          },
          "models_new": [
            {
              "name": "community_iot_box.iot_box",
              "description": "Community IoT Box",
              "fields": 16,
              "methods": 18,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_device",
              "description": "Community IoT Device",
              "fields": 26,
              "methods": 14,
              "transient": false
            },
            {
              "name": "community_iot_box.iot_job",
              "description": "Community IoT Job",
              "fields": 16,
              "methods": 0,
              "transient": false
            }
          ],
          "models_ext": [],
          "controllers": [
            {
              "routes": [
                "/iot/api/v1/register"
              ],
              "method": "api_register",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/heartbeat"
              ],
              "method": "api_heartbeat",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/poll"
              ],
              "method": "api_jobs_poll",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/jobs/result"
              ],
              "method": "api_jobs_result",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/config"
              ],
              "method": "api_config",
              "file": "controllers/iot_api.py"
            },
            {
              "routes": [
                "/iot/api/v1/devices/sync"
              ],
              "method": "api_devices_sync",
              "file": "controllers/iot_api.py"
            }
          ],
          "js_files": [],
          "qweb_files": [],
          "xml_views": [
            "views/iot_menu_views.xml"
          ],
          "views": [
            {
              "model": "community_iot_box.iot_box",
              "type": "kanban",
              "parent": "",
              "id": "view_community_iot_box_kanban"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "tree",
              "parent": "",
              "id": "view_community_iot_box_tree"
            },
            {
              "model": "community_iot_box.iot_box",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_box_form"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "tree",
              "parent": "",
              "id": "view_community_iot_device_tree"
            },
            {
              "model": "community_iot_box.iot_device",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_device_form"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "tree",
              "parent": "",
              "id": "view_community_iot_job_tree"
            },
            {
              "model": "community_iot_box.iot_job",
              "type": "form",
              "parent": "",
              "id": "view_community_iot_job_form"
            }
          ],
          "report_files": [],
          "security_xml": [],
          "acl": [
            {
              "id": "access_community_iot_box_admin",
              "model": "community.iot.box.iot.box",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_device_admin",
              "model": "community.iot.box.iot.device",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            },
            {
              "id": "access_community_iot_job_admin",
              "model": "community.iot.box.iot.job",
              "group": "base.group_system",
              "r": true,
              "w": true,
              "c": true,
              "u": true
            }
          ],
          "test_files": [],
          "test_methods": 0,
          "py_lines": 1313,
          "branch": "17.0",
          "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/community_iot_box",
          "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/community_iot_box.zip",
          "cli": {
            "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i community_iot_box --stop-after-init",
            "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u community_iot_box --stop-after-init",
            "test": ""
          }
        }
      }
    },
    {
      "slug": "pos_community_iot",
      "category": "iot",
      "featured": false,
      "title": "POS Community IoT",
      "tagline": "Conecta la impresión del Punto de Venta con dispositivos registrados en IoT Box Community.",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "point_of_sale",
        "community_iot_box"
      ],
      "internal_depends": [
        "community_iot_box"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
      ],
      "deploy_notes": "",
      "architecture": {
        "nodes": [
          {
            "id": "in",
            "label": "Odoo Core",
            "sub": "OWL / 6 JS",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "mod",
            "label": "pos_community_iot",
            "sub": "Extensión ORM",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "out",
            "label": "Salida / UI",
            "sub": "Operación diaria",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "in",
            "mod"
          ],
          [
            "mod",
            "out"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "pos.config",
        "pos.printer",
        "pos.session",
        "res.config.settings"
      ],
      "controllers": [],
      "js_files": [
        "static/src/js/payment_receipt_iot_patch.js",
        "static/src/js/preparation_iot_patch.js",
        "static/src/js/receipt_iot_common.js",
        "static/src/js/receipt_iot_patch.js",
        "static/src/js/receipt_screen_iot_patch.js",
        "static/src/js/reprint_receipt_iot_patch.js"
      ],
      "qweb_files": [],
      "xml_views": [
        "views/pos_printer_views.xml",
        "views/res_config_settings_views.xml"
      ],
      "views": [
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "point_of_sale.res_config_settings_view_form",
          "id": "res_config_settings_view_form_pos_community_iot"
        },
        {
          "model": "pos.printer",
          "type": "extension",
          "parent": "point_of_sale.view_pos_printer_form",
          "id": "view_pos_printer_form_pos_community_iot"
        },
        {
          "model": "pos.printer",
          "type": "extension",
          "parent": "point_of_sale.view_pos_printer",
          "id": "view_pos_printer_tree_pos_community_iot"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 563,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/pos_community_iot",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/pos_community_iot.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i pos_community_iot --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u pos_community_iot --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "sale_community_iot_bridge",
      "category": "iot",
      "featured": false,
      "title": "Ventas Community IoT Bridge",
      "tagline": "Envía cotizaciones desde Ventas a una impresora estándar conectada a la caja IoT de la compañía.",
      "version": "17.0.1.0.2",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "community_iot_box",
        "sale",
        "sale_quotation_direct_pdf"
      ],
      "internal_depends": [
        "community_iot_box",
        "sale_quotation_direct_pdf"
      ],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
      ],
      "deploy_notes": "",
      "architecture": {
        "nodes": [
          {
            "id": "in",
            "label": "Odoo Core",
            "sub": "community_iot_box",
            "col": 0,
            "row": 1,
            "tone": "neutral"
          },
          {
            "id": "mod",
            "label": "sale_community_iot_bridge",
            "sub": "Extensión ORM",
            "col": 1,
            "row": 1,
            "tone": "primary"
          },
          {
            "id": "out",
            "label": "Salida / UI",
            "sub": "Operación diaria",
            "col": 2,
            "row": 1,
            "tone": "teal"
          }
        ],
        "edges": [
          [
            "in",
            "mod"
          ],
          [
            "mod",
            "out"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [
        "res.company",
        "res.config.settings",
        "sale.order"
      ],
      "controllers": [],
      "js_files": [],
      "qweb_files": [],
      "xml_views": [
        "views/res_config_settings_views.xml",
        "views/sale_order_views.xml"
      ],
      "views": [
        {
          "model": "res.config.settings",
          "type": "extension",
          "parent": "sale.res_config_settings_view_form",
          "id": "res_config_settings_view_form_sale_community_iot_bridge"
        },
        {
          "model": "sale.order",
          "type": "extension",
          "parent": "sale_quotation_direct_pdf.view_order_form_direct_quotation_pdf",
          "id": "view_order_form_direct_quotation_pdf_iot_bridge"
        }
      ],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 448,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/sale_community_iot_bridge",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/sale_community_iot_bridge.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i sale_community_iot_bridge --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u sale_community_iot_bridge --stop-after-init",
        "test": ""
      }
    },
    {
      "slug": "website_mp4_media",
      "category": "web",
      "featured": false,
      "title": "Website MP4 Media",
      "tagline": "Sube, reutiliza y reproduce videos MP4 locales desde el diálogo nativo de medios de Odoo 17 Website (contenido y fondos).",
      "version": "17.0.1.0.0",
      "license": "LGPL-3",
      "author": "Julio César Arias Gaytán · JDA Solutions",
      "application": false,
      "depends": [
        "website",
        "web_editor"
      ],
      "internal_depends": [],
      "external_depends": [],
      "companions": [],
      "apps_url": "",
      "apps_downloads": null,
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
          {
            "id": "dlg",
            "label": "MediaDialog",
            "sub": "LocalVideoSelector (OWL)",
            "col": 0,
            "row": 0,
            "tone": "primary"
          },
          {
            "id": "opt",
            "label": "Editor Fondo",
            "sub": "BackgroundVideo / we-videopicker",
            "col": 0,
            "row": 2,
            "tone": "neutral"
          },
          {
            "id": "att",
            "label": "ir.attachment",
            "sub": "/web/content/<id> + token",
            "col": 1,
            "row": 1,
            "tone": "teal"
          },
          {
            "id": "pub",
            "label": "Frontend HTML5",
            "sub": "mediaVideo / backgroundVideo",
            "col": 2,
            "row": 1,
            "tone": "primary"
          }
        ],
        "edges": [
          [
            "dlg",
            "att"
          ],
          [
            "opt",
            "att"
          ],
          [
            "att",
            "pub"
          ]
        ]
      },
      "models_new": [],
      "models_ext": [],
      "controllers": [],
      "js_files": [
        "static/src/components/local_video_selector.js",
        "static/src/js/background_video_editor.js",
        "static/src/js/local_video_player.js",
        "static/tests/local_video_tests.js"
      ],
      "qweb_files": [
        "static/src/components/local_video_selector.xml"
      ],
      "xml_views": [],
      "views": [],
      "report_files": [],
      "security_xml": [],
      "acl": [],
      "test_files": [],
      "test_methods": 0,
      "py_lines": 32,
      "branch": "17.0",
      "repo_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/tree/17.0/website_mp4_media",
      "zip_url": "https://github.com/julesprog963-stack/odoo-modulos-jda/releases/download/17.0-latest/website_mp4_media.zip",
      "cli": {
        "install": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -i website_mp4_media --stop-after-init",
        "update": "odoo-bin -c /etc/odoo/odoo.conf -d <BASE_DATOS> -u website_mp4_media --stop-after-init",
        "test": ""
      }
    }
  ]
};
