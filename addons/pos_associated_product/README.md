# POS Associated Product

## Funcionalidad
- Agrega en `product.template`:
  - `x_has_associated_product` (Tiene producto asociado)
  - `x_associated_product_id` (Producto asociado)
- Carga esos campos en POS.
- En POS, al agregar un producto con producto asociado, muestra popup para:
  - Cantidad
  - Incluir o no el producto asociado
- Si confirma:
  - Agrega cantidad del producto principal
  - Agrega la misma cantidad del producto asociado si se marcó incluir
- Si cancela: no agrega líneas.
- Evita asociar servicios o el mismo producto consigo mismo.

## Instalación
1. Asegura que el módulo esté en `custom_addons/` (contenedor: `/mnt/extra-addons/`).
2. Apps > Actualizar lista.
3. Instalar `POS Associated Product`.

## Upgrade
- Cambios XML/JS: Apps > Upgrade del módulo.
- Cambios Python: upgrade por CLI con `-u pos_associated_product --stop-after-init`.

## Autor
- Julio A.
