# Inventario físico

## Cambios en 17.0.2.0.42

- Corrige la creación de secciones y elementos del plano cuando el navegador no ofrece `crypto.randomUUID()` al acceder por HTTP.

## Cambios en 17.0.2.0.41

- Recupera como pendientes las incidencias históricas disponibles en los conteos y los reportes sin alta anteriores al inicio del dashboard. Las fichas indican que su atención está pendiente de revisión y conservan la fecha y los datos disponibles del registro original.
- No vuelve a crear fichas ya existentes ni modifica existencias. Los datos que fueron sobrescritos antes de la actualización no pueden reconstruirse.

## Cambios en 17.0.2.0.39

- Añade accesos a la tienda virtual desde los dashboards y limita al encargado la vista de existencias al estado del último conteo.

## Cambios en 17.0.2.0.38

- Permite girar y desplazar arrastrando la vista del plano en la tienda virtual.

## Cambios en 17.0.2.0.37

- Mejora la apariencia de los anaqueles con estructura metálica, esquinas naranjas y cajas con relieve.

## Cambios en 17.0.2.0.36

- Permite elegir cajas, mostrador metálico, llantas o cascos para cada anaquel; ajusta las etiquetas, la cuadrícula y las sombras del plano.

## Cambios en 17.0.2.0.35

- Representa los anaqueles con cajas y sombra en el diseñador y la tienda virtual.

## Cambios en 17.0.2.0.34

- Añade una estructura de anaquel metálico adaptable a las fichas de la tienda virtual.

## Cambios en 17.0.2.0.33

- Presenta los productos contados de cada anaquel en fichas tipo kanban, con búsqueda dentro del anaquel.

## Cambios en 17.0.2.0.32

- Resalta la chincheta del producto seleccionado, conecta sus marcadores con la lista y enfoca el buscador al abrir la tienda cuando no hay otro control activo.

## Cambios en 17.0.2.0.31

- Permite seleccionar un producto de la búsqueda para mostrar únicamente sus ubicaciones en el plano y volver a mostrar todas las coincidencias.

## Cambios en 17.0.2.0.30

- Reorganiza la tienda virtual con controles compactos y resultados junto al mapa.

## Cambios en 17.0.2.0.29

- Corrige el salto de escala al pasar del 100 % a un porcentaje superior en los planos.

## Cambios en 17.0.2.0.28

- Permite escribir el porcentaje del zoom y utilizar la rueda del ratón sobre el plano para acercarlo o alejarlo.

## Cambios en 17.0.2.0.27

- Señala directamente el anaquel encontrado con una chincheta roja sobre el plano.

## Cambios en 17.0.2.0.26

- Marca en el plano el lado de acceso a los anaqueles de los productos encontrados y limita la vista a la sección seleccionada.

## Cambios en 17.0.2.0.25

- Retira el modo de simulación de la tienda virtual; conserva las secciones.

## Cambios en 17.0.2.0.24

- Permite crear secciones rectangulares en el editor y seleccionar una sección al consultar el plano en la tienda virtual.
- Incluye una simulación temporal con productos accesibles del catálogo y cantidades y ubicaciones ficticias, sin registrar conteos ni modificar existencias.

## Cambios en 17.0.2.0.23

- Permite consultar en el mapa los productos del último recorrido terminado de un anaquel y sus incidencias visibles. El conteo pendiente o en curso permanece ciego. Los responsables de Inventario ven, además, las existencias actuales de la ubicación interna y la diferencia registrada al aplicar el conteo.
- Agrega **Inventario → Inventario físico → Ver tienda virtual**: permite explorar el plano, buscar por nombre, referencia o código de barras y ver imágenes cuando el producto cuenta con ellas. Las cantidades son instantáneas del último conteo terminado, no existencias en tiempo real.

## Cambios en 17.0.2.0.22

- Permite añadir textos a los planos sin bloquear el cálculo de recorridos.

## Cambios en 17.0.2.0.21

- Ajusta el texto de los anaqueles al ancho disponible en los planos sin recortar sus códigos.

## Cambios en 17.0.2.0.20

- Actualiza el icono del acceso a incidencias de inventario.

## Cambios en 17.0.2.0.19

- Muestra el dashboard de almacén al encargado y el de administración al administrador de inventario. El administrador de Odoo con ambos permisos conserva acceso a ambos menús.

## Cambios en 17.0.2.0.18

- Añade un icono propio al acceso de Incidencias de inventario.

## Cambios en 17.0.2.0.17

- Agrega dashboards de incidencias para Encargado de almacén y Administración. El administrador de Odoo asigna el acceso por usuario; los roles no dependen de nombres de personas ni exigen `stock_manager` al Encargado de almacén.
- Añade accesos desde **Inventario → Inventario físico → Incidencias** a los dashboards de almacén y administración y a los tipos de incidencia, respetando los grupos ya asignados. Se conserva la aplicación independiente de incidencias.
- Añade un catálogo configurable de tipos. Los cuatro tipos iniciales visibles para almacén son **Sin código o etiqueta**, **Precio diferente**, **No está físicamente** y **Producto sin alta**. Administración también puede revisar tipos adicionales, incluidos posibles duplicados, y definir disponibilidad y visibilidad por tipo.
- Ambos dashboards muestran los mismos casos y estado. Atender casos seleccionados requiere una nota y conserva quién atendió, cuándo y el historial; Administración puede reabrir con motivo. La atención no cambia productos, precios, códigos de barras ni existencias.
- Administración dispone de intentos de conteo y diferencias conciliadas, incluyendo reconteos y revisiones.
- Los casos nuevos se generan desde eventos nuevos. No se importan ni reconstruyen automáticamente casos, notas o estados de atención históricos.

## Cambios en 17.0.2.0.8

- Ajustes de conteo permite elegir Inicial o Cíclico como tipo predeterminado por compañía. Se preselecciona al abrir Capturar conteo y puede cambiarse antes de iniciar. No altera sesiones existentes ni los requisitos de PIN de cada tipo.

## Cambios en 17.0.2.0.7

- Un inventarista puede usar **Volver a mi anaquel anterior** para corregir el anaquel que él mismo atendió antes en su sesión y vuelta actuales. No se guía por el orden de la ruta, y bloquea el regreso si hay una vuelta posterior o un conflicto con otra ruta.
- Durante la corrección quedan reservados tanto el anaquel anterior como el anaquel actual. **Terminar corrección y continuar** vuelve a la reserva original; pausar, cerrar incompleta o reanudar también conserva la reserva.
- Las correcciones de conteos aplicados crean una revisión versionada: **Recontar el total** reemplaza el resultado previo y **Sumar un hallazgo** agrega cantidad según el modo existente.

## Cambios en 17.0.2.0.6

- Inventaristas que inician la misma ruta participan en una vuelta compartida: cada sesión recibe el siguiente anaquel libre y ve el avance común, los anaqueles ocupados y quién los tiene asignados. También se evita asignar a la vez un anaquel compartido entre rutas distintas.
- Un anaquel ocupado permanece reservado al pausar o cerrar una sesión incompleta. Al reanudar, el inventarista recupera esa misma tarea; el botón **Terminar anaquel y continuar** libera la tarea después de resolver sus conteos pendientes y asigna el siguiente anaquel libre, saltando los ya terminados u ocupados.
- Si todos los anaqueles restantes están ocupados, la sesión espera sin duplicar trabajo. Al completar la vuelta, el siguiente inicio crea una vuelta nueva con la ruta vigente.

## Cambios en 17.0.2.0.5

- Para iniciar la captura es obligatoria una ruta definida por el administrador. Su primer anaquel determina el inicio y sus paradas ordenadas se copian a las tareas de la sesión; editar después la ruta maestra no cambia una sesión iniciada.
- La pantalla de captura no permite iniciar con un anaquel manual ni crear uno a partir de un código. Si no hay una ruta compatible, solicita al personal con permisos de responsable que la defina en **Configuración → Rutas de inventariado**. El registro de anaqueles permanece en **Configuración → Anaqueles**.
- El servidor rechaza rutas vacías, anaqueles archivados y rutas fuera de la compañía o ubicación interna seleccionada. Los argumentos RPC antiguos para elegir un anaquel se conservan por compatibilidad, pero no cambian el recorrido.

## Cambios en 17.0.2.0.4

- En **Inventario físico → Configuración → Ajustes de conteo**, un responsable puede activar por separado el PIN adicional para inventarios cíclicos e iniciales. La opción cíclica queda activa por defecto para conservar el comportamiento anterior; la inicial queda desactivada por defecto.
- Cada tipo de inventario usa un PIN adicional de compañía independiente del PIN individual del inventariador. Los PIN adicionales deben tener entre 4 y 12 dígitos y se guardan como hash; cambiar la protección o el PIN obliga a recuperar las sesiones abiertas de ese tipo.
- Desactivar una opción deja guardado su PIN, pero ya no lo solicita. Si se activa una opción sin haber configurado su PIN, no se permite iniciar ni recuperar ese tipo de inventario hasta establecerlo.

## Cambios en 17.0.2.0.3

- Los responsables de Inventario pueden definir anaqueles con códigos alfanuméricos simples como `A1`, `A2` y `A3` desde **Inventario físico → Configuración → Anaqueles**. Cada código es único dentro de su compañía y ubicación interna de Odoo. Los códigos heredados como `M-P2-B3` siguen disponibles.
- En **Inventario físico → Configuración → Rutas de inventariado**, pueden crear rutas con nombre y ordenar sus anaqueles. La captura muestra las rutas compatibles con la ubicación interna seleccionada y una vista previa de sus paradas.

## Cambios en 17.0.2.0.2

- Los ajustes están en **Inventario físico → Configuración → Ajustes de conteo**. Un responsable de Inventario puede definir la ubicación interna predeterminada de la compañía y establecer o eliminar el PIN de autorización cíclica.
- La pantalla de captura usa la ubicación predeterminada de la compañía. Las rutas muestran ubicaciones físicas vinculadas a la ubicación de existencias elegida.
- Un inventario cíclico puede requerir el PIN individual del inventariador y un PIN adicional de la compañía, de 4 a 12 dígitos. Desde .0.4, el responsable puede desactivar el requisito; el sistema conserva un hash y no muestra el valor guardado. Si se cambia o elimina, las sesiones cíclicas abiertas requieren autorización de nuevo.
- En .0.2 el inventario inicial usaba solo el PIN individual; desde .0.4 se puede habilitar también el PIN adicional inicial por compañía.
