# Módulos Odoo · JDA Solutions

Catálogo y documentación técnica interactiva publicada en **GitHub Pages**, con ramas independientes por versión mayor de Odoo y descargas `.zip` automáticas vía **GitHub Releases**.

- **Portal público:** https://julesprog963-stack.github.io/odoo-modulos-jda/
- **Releases y descargas `.zip`:** https://github.com/julesprog963-stack/odoo-modulos-jda/releases

## Estructura de ramas

| Rama | Contenido |
|---|---|
| `main` | Portal estático de documentación (publicado en GitHub Pages) |
| `17.0` | Código de los 35 módulos para **Odoo 17 Community** |
| `18.0` | Ports para **Odoo 18 Community** (inicia con `community_iot_box`) |
| `19.0` | Ports para **Odoo 19 Community** (inicia con `community_iot_box`) |

> Cada rama de versión contiene los módulos directamente en la raíz (`<modulo>/__manifest__.py`) para que un `git clone -b 17.0` funcione directo como `addons_path` sin descargar archivos del portal.

## Paquetes `.zip` automáticos

Las ramas `17.0`, `18.0` y `19.0` incluyen `.github/workflows/release-zips.yml`. Al hacer push a cualquiera de esas ramas, GitHub Actions empaqueta cada módulo limpio (sin `__pycache__` ni `*.pyc`) y actualiza automáticamente el Release `<rama>-latest` (`17.0-latest`, `18.0-latest`, `19.0-latest`).

## Regenerar el catálogo en `main`

```bash
python3 scripts/build_catalog.py
```

El generador actualiza `data/modules.json` y `data/modules.js` (compatible tanto con GitHub Pages / HTTP como abriendo `index.html` local).
