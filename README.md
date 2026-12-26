# Documentación de Módulos Odoo 17 Community · JDA Solutions

Portal estático híbrido estilo **Odoo Apps + Odoo Documentation** que cataloga y documenta **35 módulos generales reutilizables** para Odoo 17 Community.

## Estructura del proyecto

- `index.html`: aplicación web estática (catálogo + lector de 3 columnas + paleta de búsqueda `Ctrl+K`).
- `styles.css`: sistema de diseño claro/oscuro con tokens CSS y maquetación responsiva.
- `app.js`: enrutamiento hash (`#/` y `#/modulo/<slug>`), filtros instantáneos, diagramas SVG dinámicos, scrollspy y copiado de comandos CLI.
- `data/modules.json` y `data/modules.js`: catálogo generado automáticamente y neutralizado (funciona tanto por HTTP como abriendo `file://` directo sin CORS).
- `scripts/build_catalog.py`: extractor AST desde los módulos fuente y curador editorial.
- `assets/`: logotipo y favicon de JDA Solutions.

## Uso local

### Opción 1: Apertura directa
Abre `index.html` directamente en tu navegador. Gracias a `data/modules.js`, no requiere servidor para navegar ni buscar.

### Opción 2: Servidor HTTP local
```bash
python3 -m http.server 8080 --directory /home/itadmin/Escritorio/odoo17-modules-docs
```
Luego visita `http://127.0.0.1:8080/`.

## Regenerar el catálogo

Cuando actualices versiones, modelos, pruebas o vistas en los módulos fuente, ejecuta:

```bash
python3 scripts/build_catalog.py
```

El script vuelve a leer los 35 módulos curados, aplica filtros de neutralización para no exponer nombres de clientes, direcciones IP internas ni números de serie, y actualiza `data/modules.json` y `data/modules.js`.

## Publicación gratuita (sin build step)

- **GitHub Pages:** sube el contenido de esta carpeta a un repositorio y activa *Settings → Pages → Deploy from branch*.
- **Cloudflare Pages / Netlify:** conecta el repositorio o arrastra esta carpeta directamente con *Build command* vacío y *Output directory* `.`.

## IoT Box Community

El generador lee los manifiestos y archivos de `community_iot_box` en las carpetas
`~/Escritorio/Iot_box_community`, `Iot_box_community_18` e `Iot_box_community_19`.
La ficha principal usa el repositorio de Odoo 17. Si la versión del directorio
de addons es distinta, queda disponible en la opción Anterior.
Las rutas `#/modulo/community_iot_box/17`, `/18` y `/19` seleccionan cada port.
El contador de pruebas indica métodos encontrados en el código. No acredita su ejecución.

El paisaje animado de `skyline.js` se dibuja localmente. Se pausa fuera de pantalla
y utiliza una imagen fija si el sistema solicita movimiento reducido.

## Manuales y capturas

El catálogo genera el inventario de vistas desde los XML del manifiesto. El lector
guarda el paso actual por módulo y versión en el navegador. La primera tanda
visual cubre IoT Box Community de Odoo 17, 18 y 19 con seis capturas por versión
en assets/guides. Los demás módulos conservan sus instrucciones editoriales.
Las bases aisladas tenían dos cajas y dos dispositivos ficticios. Se registró
un agente simulado, se recibió la señal de actividad y se encoló un ticket.
No se imprimió en papel. Los archivos i18n del módulo se excluyeron en el
laboratorio por un fallo de importación de es_MX en las tres versiones.

La segunda tanda cubre POS Community IoT y Ventas Community IoT Bridge en Odoo 17.
Incluye cinco capturas por módulo y resaltado opcional. Los puentes se probaron
contra community_iot_box 17.0.2.0.0. En el laboratorio se instalaron sale_management
para la pantalla de ajustes y pypdfium2 para la conversión de cotizaciones.
Se probaron los métodos del POS con datos ficticios, el botón de prueba de preparación
y el envío de una cotización guardada. Los seis trabajos quedaron pendientes sin
conectar hardware. Los valores de cero copias y de impresora térmica en Ventas
se rechazaron en pruebas con reversión.
