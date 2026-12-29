#!/usr/bin/env python3
"""Genera activos SEO para el portal estático JDA Solutions (OpenGraph, páginas estáticas, sitemap y robots)."""

from __future__ import annotations

import html
import json
import math
import pathlib
import re
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PORTAL_ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_URL = "https://julesprog963-stack.github.io/odoo-modulos-jda"
SITE_NAME = "JDA Solutions · Documentación Odoo"
DEFAULT_DESC = (
    "Catálogo y documentación técnica interactiva de módulos gratuitos (LGPL-3) "
    "para Odoo 17 Community desarrollados por JDA Solutions."
)

CAT_LABELS = {
    "rrhh": ("RR. HH. Y NÓMINA", (129, 140, 248)),
    "pos": ("PUNTO DE VENTA", (45, 212, 191)),
    "inventario": ("INVENTARIO Y COMPRAS", (251, 191, 36)),
    "ventas": ("VENTAS Y FACTURACIÓN", (167, 139, 250)),
    "iot": ("IOT E IMPRESIÓN", (56, 189, 248)),
    "web": ("SITIO WEB", (96, 165, 250)),
}

PREFERRED_SHOT_ORDER = (
    "despues",
    "subida",
    "fondo",
    "panel",
    "semana",
    "tablero",
    "cuenta",
    "asistencias",
    "desktop",
)


def _pick_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if pathlib.Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT_BOLD = [
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_REG = [
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
FONT_MONO = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def _make_bg(width: int = 1200, height: int = 630) -> Image.Image:
    """Fondo oscuro con gradiente radial suave y cuadrícula de puntos sutil."""
    base = Image.new("RGBA", (width, height), (12, 17, 36, 255))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    px = base.load()
    for y in range(height):
        ny = y / height
        for x in range(width):
            nx = x / width
            # Gradiente indigo -> navy -> teal sutil en esquina superior derecha
            glow_l = math.exp(-(((nx - 0.14) / 0.55) ** 2 + ((ny - 0.25) / 0.65) ** 2))
            glow_r = math.exp(-(((nx - 0.88) / 0.45) ** 2 + ((ny - 0.18) / 0.55) ** 2))
            r = min(255, int(13 + 38 * glow_l + 8 * glow_r))
            g = min(255, int(19 + 34 * glow_l + 58 * glow_r))
            b = min(255, int(42 + 86 * glow_l + 76 * glow_r))
            px[x, y] = (r, g, b, 255)
    draw = ImageDraw.Draw(overlay)
    for y in range(28, height, 34):
        for x in range(28, width, 34):
            draw.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(148, 163, 184, 34))
    return Image.alpha_composite(base, overlay)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int, max_lines: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
                if len(lines) == max_lines:
                    break
            cur = word
    if cur and len(lines) < max_lines:
        lines.append(cur)
    # Truncate final line cleanly if words remained
    joined_used = len(" ".join(lines).split())
    if joined_used < len(words) and lines:
        last = lines[-1].rstrip(".,;: ")
        while last and draw.textlength(last + "…", font=font) > max_w:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return lines


def _clean_og_text(text: str) -> str:
    """Normaliza símbolos sin glifo en Noto Sans para evitar recuadros vacíos."""
    return (
        text.replace("↔", " · ")
        .replace("→", " / ")
        .replace("←", " / ")
        .replace("↑", "")
        .replace("↓", "")
        .replace("−", "-")
        .replace("⋮", "...")
        .replace("  ", " ")
        .strip()
    )


def _draw_pill(canvas: Image.Image, xy: tuple[int, int], text: str, font: ImageFont.FreeTypeFont,
               fill: tuple[int, int, int, int], border: tuple[int, int, int, int],
               ink: tuple[int, int, int, int]) -> int:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 14, 7
    w, h = tw + pad_x * 2, th + pad_y * 2 + 2
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=fill, outline=border, width=1)
    d.text((x + pad_x - bb[0], y + pad_y - bb[1] + 1), text, font=font, fill=ink)
    canvas.alpha_composite(layer)
    return x + w


def _pick_guide_image(slug: str, guides_dir: pathlib.Path) -> pathlib.Path | None:
    if slug == "community_iot_box":
        for name in ("17-panel.png", "17-boxes.png", "17-devices.png"):
            p = guides_dir / name
            if p.is_file():
                return p
    elif slug == "pos_community_iot":
        for name in ("17-pos-thermal.png", "17-pos-queue.png"):
            p = guides_dir / name
            if p.is_file():
                return p
    elif slug == "sale_community_iot_bridge":
        for name in ("17-sale-office.png", "17-sale-queue.png", "17-sale-settings.png"):
            p = guides_dir / name
            if p.is_file():
                return p

    candidates = sorted(guides_dir.glob(f"17-{slug}-*.png"))
    if not candidates:
        return None
    for pref in PREFERRED_SHOT_ORDER:
        for c in candidates:
            if c.stem.endswith(f"-{pref}"):
                return c
    return candidates[0]


def _paste_framed_screenshot(canvas: Image.Image, shot_path: pathlib.Path, box: tuple[int, int, int, int]) -> None:
    x, y, w, h = box
    bar_h = 28
    # Drop shadow
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((x + 6, y + 14, x + w + 6, y + h + 14), radius=16, fill=(0, 0, 0, 140))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas.alpha_composite(shadow)

    # Frame chrome
    frame = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rounded_rectangle((0, 0, w, h), radius=14, fill=(17, 24, 39, 255), outline=(71, 85, 105, 180), width=1)
    # macOS dots
    for idx, col in enumerate(((248, 113, 113, 255), (251, 191, 36, 255), (52, 211, 153, 255))):
        cx = 16 + idx * 16
        fd.ellipse((cx - 4, bar_h // 2 - 4, cx + 4, bar_h // 2 + 4), fill=col)

    shot = Image.open(shot_path).convert("RGB")
    target_w, target_h = w - 2, h - bar_h - 1
    sw, sh = shot.size
    scale = max(target_w / sw, target_h / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    shot = shot.resize((nw, nh), Image.Resampling.LANCZOS)
    left = max(0, (nw - target_w) // 2)
    top = 0  # preserve top toolbar/header of Odoo screenshot
    shot = shot.crop((left, top, left + target_w, top + target_h)).convert("RGBA")

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w, h), radius=14, fill=255)
    frame.paste(shot, (1, bar_h))
    canvas.paste(frame, (x, y), mask)


def _render_home_og(payload: dict[str, Any], bg_template: Image.Image, out_path: pathlib.Path) -> None:
    canvas = bg_template.copy()
    draw = ImageDraw.Draw(canvas)
    logo_path = PORTAL_ROOT / "assets" / "jda-logo-dark.png"
    if logo_path.is_file():
        logo = Image.open(logo_path).convert("RGBA")
        lw = 168
        lh = int(round(logo.height * (lw / logo.width)))
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        canvas.alpha_composite(logo, (64, 58))

    total = payload["meta"]["total_modules"]
    f_pill = _pick_font(FONT_BOLD, 16)
    f_title = _pick_font(FONT_BOLD, 58)
    f_sub = _pick_font(FONT_REG, 25)
    f_cat = _pick_font(FONT_BOLD, 17)
    f_foot = _pick_font(FONT_BOLD, 18)

    _draw_pill(
        canvas, (260, 72), f"ODOO 17 COMMUNITY · {total} MÓDULOS · LGPL-3 GRATIS", f_pill,
        (13, 148, 136, 60), (45, 212, 191, 140), (153, 246, 228, 255),
    )

    draw.text((64, 188), "Documentación de", font=f_title, fill=(248, 250, 252, 255))
    draw.text((64, 254), "Módulos Odoo", font=f_title, fill=(248, 250, 252, 255))
    sub = (
        "Manuales visuales paso a paso, diagramas de arquitectura, descargas .zip "
        "y código público para Odoo Community."
    )
    sub_lines = _wrap_text(draw, sub, f_sub, 1020, 2)
    for i, ln in enumerate(sub_lines):
        draw.text((64, 344 + i * 36), ln, font=f_sub, fill=(203, 213, 225, 255))

    # Category pills (auto-wrap across rows so nothing clips past x=1136)
    px, py = 64, 434
    tmp_draw = ImageDraw.Draw(canvas)
    for cat in payload["categories"]:
        label = cat["name"]
        count = sum(1 for m in payload["modules"] if m["category"] == cat["id"])
        pill_txt = f"{label} ({count})"
        bb = tmp_draw.textbbox((0, 0), pill_txt, font=f_cat)
        pill_w = (bb[2] - bb[0]) + 28
        if px + pill_w > 1136 and px > 64:
            px = 64
            py += 46
        accent = CAT_LABELS.get(cat["id"], ("", (129, 140, 248)))[1]
        px = _draw_pill(
            canvas, (px, py), pill_txt, f_cat,
            (accent[0], accent[1], accent[2], 38),
            (accent[0], accent[1], accent[2], 145),
            (226, 232, 240, 255),
        ) + 12

    draw.line((64, 540, 1136, 540), fill=(71, 85, 105, 140), width=1)
    draw.text((64, 560), "julesprog963-stack.github.io/odoo-modulos-jda", font=f_foot, fill=(148, 163, 184, 255))
    draw.text((924, 560), "by JDA SOLUTIONS", font=f_foot, fill=(125, 211, 252, 255))

    canvas.convert("RGB").save(out_path, "JPEG", quality=87, optimize=True, progressive=True)


def _render_module_og(mod: dict[str, Any], cat_name: str, bg_template: Image.Image,
                      guides_dir: pathlib.Path, out_path: pathlib.Path) -> None:
    canvas = bg_template.copy()
    draw = ImageDraw.Draw(canvas)
    accent = CAT_LABELS.get(mod["category"], ("MÓDULO", (129, 140, 248)))[1]

    f_pill = _pick_font(FONT_BOLD, 15)
    f_title = _pick_font(FONT_BOLD, 44)
    f_title_sm = _pick_font(FONT_BOLD, 38)
    f_slug = _pick_font(FONT_MONO, 19)
    f_sub = _pick_font(FONT_REG, 21)
    f_foot = _pick_font(FONT_BOLD, 17)

    has_shot = _pick_guide_image(mod["slug"], guides_dir) is not None
    text_w = 570 if has_shot else 1040

    next_x = _draw_pill(
        canvas, (56, 52), cat_name.upper(), f_pill,
        (accent[0], accent[1], accent[2], 42),
        (accent[0], accent[1], accent[2], 160),
        (241, 245, 249, 255),
    )
    _draw_pill(
        canvas, (next_x + 12, 52), "ODOO 17 · LGPL-3 · GRATIS", f_pill,
        (13, 148, 136, 58),
        (45, 212, 191, 155),
        (153, 246, 228, 255),
    )

    title_font = f_title if len(mod["title"]) <= 34 else f_title_sm
    title_lines = _wrap_text(draw, mod["title"], title_font, text_w, 3)
    ty = 128
    line_step = 52 if title_font is f_title else 46
    for ln in title_lines:
        draw.text((56, ty), ln, font=title_font, fill=(248, 250, 252, 255))
        ty += line_step

    ty += 12
    _draw_pill(
        canvas, (56, ty), mod["slug"], f_slug,
        (30, 41, 59, 210),
        (99, 102, 241, 150),
        (199, 210, 254, 255),
    )
    ty += 62

    sub_lines = _wrap_text(draw, _clean_og_text(mod.get("tagline", "")), f_sub, text_w, 4)
    for ln in sub_lines:
        draw.text((56, ty), ln, font=f_sub, fill=(203, 213, 225, 255))
        ty += 31

    shot_path = _pick_guide_image(mod["slug"], guides_dir)
    if shot_path:
        _paste_framed_screenshot(canvas, shot_path, (648, 144, 502, 316))

    # Footer bar
    draw.line((56, 542, 1144, 542), fill=(71, 85, 105, 140), width=1)
    logo_path = PORTAL_ROOT / "assets" / "jda-logo-dark.png"
    foot_x = 56
    if logo_path.is_file():
        logo = Image.open(logo_path).convert("RGBA")
        lw = 82
        lh = int(round(logo.height * (lw / logo.width)))
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        canvas.alpha_composite(logo, (56, 558))
        foot_x = 152

    apps_txt = f"  ·  Odoo Apps ({mod['apps_downloads']} descargas)" if mod.get("apps_downloads") else ""
    footer_label = f"JDA SOLUTIONS  ·  v{mod['version']}  ·  LGPL-3{apps_txt}"
    draw.text((foot_x, 567), footer_label, font=f_foot, fill=(148, 163, 184, 255))

    canvas.convert("RGB").save(out_path, "JPEG", quality=86, optimize=True, progressive=True)


def _json_ld(data: dict[str, Any]) -> str:
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/")


def _render_static_page(mod: dict[str, Any], cat_name: str, prev_mod: dict[str, Any] | None,
                        next_mod: dict[str, Any] | None) -> str:
    slug = mod["slug"]
    title = mod["title"]
    desc = mod.get("tagline") or DEFAULT_DESC
    page_url = f"{BASE_URL}/modulo/{slug}/"
    spa_url = f"../../#/modulo/{slug}"
    og_img = f"{BASE_URL}/assets/og/{slug}.jpg"
    e = html.escape

    deps = mod.get("depends") or []
    models_new = mod.get("models_new") or []
    models_ext = mod.get("models_ext") or []
    cli = mod.get("cli") or {}

    ld_app: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": title,
        "alternateName": slug,
        "description": desc,
        "url": page_url,
        "image": og_img,
        "screenshot": og_img,
        "applicationCategory": f"BusinessApplication, {cat_name}",
        "operatingSystem": "Odoo 17.0 Community",
        "softwareVersion": mod["version"],
        "license": "https://www.gnu.org/licenses/lgpl-3.0.html",
        "isAccessibleForFree": True,
        "inLanguage": "es",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "author": {"@type": "Organization", "name": "JDA Solutions", "url": BASE_URL},
    }
    if mod.get("repo_url"):
        ld_app["codeRepository"] = mod["repo_url"]
    if mod.get("zip_url"):
        ld_app["downloadUrl"] = mod["zip_url"]

    ld_crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Catálogo", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": title, "item": page_url},
        ],
    }

    overview_html = "\n      ".join(f"<p>{e(p)}</p>" for p in (mod.get("overview") or [desc]))
    highlights_html = (
        "<ul>\n        " + "\n        ".join(f"<li>{e(h)}</li>" for h in mod["highlights"]) + "\n      </ul>"
        if mod.get("highlights") else ""
    )
    steps_html = (
        "<ol>\n        " + "\n        ".join(f"<li>{e(s)}</li>" for s in mod["usage_steps"]) + "\n      </ol>"
        if mod.get("usage_steps") else ""
    )
    deploy_html = (
        f'<div class="notice"><strong>Nota de despliegue:</strong> {e(mod["deploy_notes"])}</div>'
        if mod.get("deploy_notes") else ""
    )
    deps_html = " ".join(f'<code>{e(d)}</code>' for d in deps) or "Ninguna"
    models_parts = []
    if models_new:
        models_parts.append(
            "<strong>Nuevos:</strong> " + " ".join(f"<code>{e(m['name'])}</code>" for m in models_new[:12])
        )
    if models_ext:
        models_parts.append(
            "<strong>Extendidos:</strong> " + " ".join(f"<code>{e(m)}</code>" for m in models_ext[:12])
        )
    models_html = "<br />".join(models_parts) or "Sin cambios de esquema Python"

    cli_blocks = []
    for label, cmd in (("Instalar", cli.get("install")), ("Actualizar", cli.get("update")), ("Pruebas", cli.get("test"))):
        if cmd:
            cli_blocks.append(f'<p class="cli-label">{label}</p><pre><code>{e(cmd)}</code></pre>')
    cli_html = "\n      ".join(cli_blocks)

    apps_btn = ""
    if mod.get("apps_url"):
        dl = f' <span class="badge-dl">↓ {e(str(mod["apps_downloads"]))}</span>' if mod.get("apps_downloads") else ""
        apps_btn = f'<a class="btn btn-emerald" href="{e(mod["apps_url"])}" target="_blank" rel="noopener noreferrer">Odoo Apps{dl}</a>'

    pager_links = []
    if prev_mod:
        pager_links.append(f'<a href="../{e(prev_mod["slug"])}/">← {e(prev_mod["title"])}</a>')
    pager_links.append('<a href="../../">Catálogo completo</a>')
    if next_mod:
        pager_links.append(f'<a href="../{e(next_mod["slug"])}/">{e(next_mod["title"])} →</a>')

    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{e(title)} · Odoo 17 · JDA Solutions</title>
  <meta name="description" content="{e(desc)}" />
  <meta name="robots" content="index,follow" />
  <meta name="theme-color" content="#0f172a" />
  <link rel="canonical" href="{e(page_url)}" />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="{e(SITE_NAME)}" />
  <meta property="og:locale" content="es_MX" />
  <meta property="og:title" content="{e(title)} · Odoo 17 · JDA Solutions" />
  <meta property="og:description" content="{e(desc)}" />
  <meta property="og:url" content="{e(page_url)}" />
  <meta property="og:image" content="{e(og_img)}" />
  <meta property="og:image:type" content="image/jpeg" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="Vista previa de {e(title)} para Odoo 17 Community" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{e(title)} · Odoo 17 · JDA Solutions" />
  <meta name="twitter:description" content="{e(desc)}" />
  <meta name="twitter:image" content="{e(og_img)}" />
  <meta name="twitter:image:alt" content="Vista previa de {e(title)} para Odoo 17 Community" />
  <link rel="icon" type="image/png" href="../../assets/favicon.png" />
  <script type="application/ld+json">{_json_ld(ld_app)}</script>
  <script type="application/ld+json">{_json_ld(ld_crumbs)}</script>
  <script>
    (function () {{
      try {{
        var saved = localStorage.getItem("jda_docs_theme");
        var theme = saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
        document.documentElement.setAttribute("data-theme", theme);
      }} catch (e) {{}}
    }})();
  </script>
  <style>
    :root {{
      --bg: #f8fafc; --panel: #ffffff; --text: #0f172a; --muted: #475569; --line: #e2e8f0;
      --accent: #4f46e5; --accent-ink: #ffffff; --soft: #eef2ff; --code-bg: #f1f5f9;
      --warn-bg: #fefce8; --warn-line: #fde047; --warn-ink: #713f12;
      --emerald-bg: #ecfdf5; --emerald-line: #6ee7b7; --emerald-ink: #065f46;
    }}
    [data-theme="dark"] {{
      --bg: #0b1120; --panel: #111827; --text: #f8fafc; --muted: #cbd5e1; --line: #1e293b;
      --accent: #6366f1; --accent-ink: #ffffff; --soft: #1e1b4b; --code-bg: #0f172a;
      --warn-bg: #422006; --warn-line: #854d0e; --warn-ink: #fef08a;
      --emerald-bg: #064e3b; --emerald-line: #059669; --emerald-ink: #a7f3d0;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font: 16px/1.6 system-ui, -apple-system, "Segoe UI", sans-serif; background: var(--bg); color: var(--text); }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    header {{ border-bottom: 1px solid var(--line); background: var(--panel); }}
    .wrap {{ max-width: 960px; margin: 0 auto; padding: 0 20px; }}
    .bar {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 60px; padding-block: 10px; flex-wrap: wrap; }}
    .brand {{ display: flex; align-items: center; gap: 10px; color: var(--text); font-weight: 700; text-decoration: none; }}
    .brand img {{ height: 32px; width: auto; }}
    .brand .logo-light {{ display: block; }}
    .brand .logo-dark {{ display: none; }}
    [data-theme="dark"] .brand .logo-light {{ display: none; }}
    [data-theme="dark"] .brand .logo-dark {{ display: block; }}
    main {{ padding: 28px 0 48px; }}
    .crumbs {{ font-size: 0.85rem; color: var(--muted); margin-bottom: 14px; display: flex; flex-wrap: wrap; gap: 6px; }}
    .hero {{ background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 24px; margin-bottom: 24px; }}
    .kicker {{ display: inline-block; font-size: 0.78rem; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: var(--accent); background: var(--soft); padding: 4px 10px; border-radius: 999px; margin-bottom: 10px; }}
    h1 {{ margin: 0 0 8px; font-size: clamp(1.6rem, 3.2vw, 2.25rem); line-height: 1.18; letter-spacing: -0.02em; }}
    .slug {{ display: inline-block; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.85rem; background: var(--code-bg); padding: 2px 8px; border-radius: 6px; color: var(--muted); }}
    .lead {{ margin: 12px 0 18px; color: var(--muted); font-size: 1.05rem; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; }}
    .btn {{ display: inline-flex; align-items: center; gap: 8px; padding: 9px 14px; border-radius: 10px; font-weight: 600; font-size: 0.92rem; border: 1px solid var(--line); background: var(--panel); color: var(--text); text-decoration: none; }}
    .btn:hover {{ border-color: var(--accent); text-decoration: none; }}
    .btn-primary {{ background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }}
    .btn-primary:hover {{ filter: brightness(1.06); }}
    .btn-emerald {{ background: var(--emerald-bg); border-color: var(--emerald-line); color: var(--emerald-ink); }}
    .badge-dl {{ font-family: ui-monospace, monospace; font-size: 0.78rem; opacity: 0.9; }}
    .preview {{ width: 100%; height: auto; display: block; border-radius: 10px; border: 1px solid var(--line); }}
    .notice {{ margin: 0 0 22px; padding: 12px 16px; border-radius: 10px; background: var(--warn-bg); border: 1px solid var(--warn-line); color: var(--warn-ink); font-size: 0.93rem; }}
    section {{ background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 20px 24px; margin-bottom: 18px; }}
    h2 {{ margin: 0 0 12px; font-size: 1.2rem; }}
    ul, ol {{ margin: 0; padding-left: 20px; }}
    li {{ margin-bottom: 6px; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.85em; background: var(--code-bg); padding: 1px 6px; border-radius: 5px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.94rem; }}
    th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }}
    th {{ width: 28%; color: var(--muted); font-weight: 600; }}
    tr:last-child th, tr:last-child td {{ border-bottom: 0; }}
    .cli-label {{ font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); margin: 12px 0 4px; }}
    pre {{ margin: 0; padding: 10px 12px; background: var(--code-bg); border: 1px solid var(--line); border-radius: 8px; overflow-x: auto; font-size: 0.84rem; }}
    pre code {{ padding: 0; background: transparent; }}
    footer {{ border-top: 1px solid var(--line); padding: 20px 0 32px; color: var(--muted); font-size: 0.9rem; }}
    .pager {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; margin-bottom: 12px; font-weight: 600; }}
  </style>
</head>
<body>
  <header>
    <div class="wrap bar">
      <a class="brand" href="../../">
        <img class="logo-light" src="../../assets/jda-logo.png" alt="JDA Solutions" width="60" height="34" />
        <img class="logo-dark" src="../../assets/jda-logo-dark.png" alt="JDA Solutions" width="60" height="34" />
        <span>Documentación Odoo</span>
      </a>
      <a class="btn btn-primary" href="{e(spa_url)}">Abrir manual interactivo →</a>
    </div>
  </header>
  <main class="wrap">
    <nav class="crumbs" aria-label="Ruta de navegación">
      <a href="../../">Catálogo</a><span>/</span><span>{e(cat_name)}</span><span>/</span><span>{e(slug)}</span>
    </nav>
    <article class="hero">
      <span class="kicker">{e(cat_name)} · Odoo 17 · LGPL-3 Gratis</span>
      <h1>{e(title)}</h1>
      <span class="slug">{e(slug)}</span>
      <p class="lead">{e(desc)}</p>
      <div class="actions">
        <a class="btn btn-primary" href="{e(spa_url)}">Abrir manual interactivo →</a>
        {f'<a class="btn" href="{e(mod["zip_url"])}" target="_blank" rel="noopener noreferrer">Descargar .zip</a>' if mod.get("zip_url") else ""}
        {f'<a class="btn" href="{e(mod["repo_url"])}" target="_blank" rel="noopener noreferrer">Ver código</a>' if mod.get("repo_url") else ""}
        {apps_btn}
      </div>
      <img class="preview" src="../../assets/og/{e(slug)}.jpg" alt="Vista previa de {e(title)}" width="1200" height="630" />
    </article>
    {deploy_html}
    <section>
      <h2>Alcance</h2>
      {overview_html}
    </section>
    {f'<section><h2>Funcionalidades clave</h2>{highlights_html}</section>' if highlights_html else ''}
    {f'<section><h2>Guía de uso</h2>{steps_html}</section>' if steps_html else ''}
    <section>
      <h2>Ficha técnica</h2>
      <table>
        <tr><th>Nombre técnico</th><td><code>{e(slug)}</code></td></tr>
        <tr><th>Versión</th><td>{e(mod["version"])}</td></tr>
        <tr><th>Licencia</th><td>{e(mod.get("license", "LGPL-3"))} · Gratis</td></tr>
        <tr><th>Dependencias</th><td>{deps_html}</td></tr>
        <tr><th>Modelos ORM</th><td>{models_html}</td></tr>
        <tr><th>Código Python</th><td>{int(mod.get("py_lines", 0)):,} líneas · {len(mod.get("js_files") or [])} JS/OWL · {int(mod.get("test_methods", 0))} pruebas</td></tr>
      </table>
    </section>
    {f'<section><h2>Instalación y pruebas</h2>{cli_html}</section>' if cli_html else ''}
  </main>
  <footer class="wrap">
    <nav class="pager" aria-label="Navegación entre módulos">{" · ".join(pager_links)}</nav>
    <p>Julio César Arias Gaytán · JDA Solutions · Documentación estática para Odoo 17 Community.</p>
  </footer>
</body>
</html>
"""


def _update_index_seo(payload: dict[str, Any]) -> None:
    index_path = PORTAL_ROOT / "index.html"
    text = index_path.read_text(encoding="utf-8")
    total = payload["meta"]["total_modules"]
    desc = (
        f"Catálogo y documentación técnica interactiva de {total} módulos gratuitos (LGPL-3) "
        "para Odoo 17 Community desarrollados por JDA Solutions."
    )
    home_og = f"{BASE_URL}/assets/og/home.jpg"
    e = html.escape

    ld_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "name": SITE_NAME,
                "url": f"{BASE_URL}/",
                "inLanguage": "es",
                "description": desc,
            },
            {
                "@type": "Organization",
                "name": "JDA Solutions",
                "url": f"{BASE_URL}/",
                "logo": f"{BASE_URL}/assets/jda-logo.png",
            },
            {
                "@type": "ItemList",
                "name": "Módulos Odoo 17 Community · JDA Solutions",
                "numberOfItems": total,
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": idx + 1,
                        "name": m["title"],
                        "url": f"{BASE_URL}/modulo/{m['slug']}/",
                    }
                    for idx, m in enumerate(payload["modules"])
                ],
            },
        ],
    }

    seo_block = "\n".join([
        "  <!-- SEO:START -->",
        f'  <meta name="description" content="{e(desc)}" />',
        '  <meta name="robots" content="index,follow" />',
        '  <meta name="theme-color" content="#0f172a" />',
        f'  <link rel="canonical" href="{BASE_URL}/" />',
        '  <meta property="og:type" content="website" />',
        f'  <meta property="og:site_name" content="{e(SITE_NAME)}" />',
        '  <meta property="og:locale" content="es_MX" />',
        f'  <meta property="og:title" content="Documentación Odoo · {total} módulos gratis (LGPL-3) · JDA Solutions" />',
        f'  <meta property="og:description" content="{e(desc)}" />',
        f'  <meta property="og:url" content="{BASE_URL}/" />',
        f'  <meta property="og:image" content="{home_og}" />',
        '  <meta property="og:image:type" content="image/jpeg" />',
        '  <meta property="og:image:width" content="1200" />',
        '  <meta property="og:image:height" content="630" />',
        f'  <meta property="og:image:alt" content="Catálogo de {total} módulos gratuitos para Odoo 17 Community por JDA Solutions" />',
        '  <meta name="twitter:card" content="summary_large_image" />',
        f'  <meta name="twitter:title" content="Documentación Odoo · {total} módulos gratis (LGPL-3) · JDA Solutions" />',
        f'  <meta name="twitter:description" content="{e(desc)}" />',
        f'  <meta name="twitter:image" content="{home_og}" />',
        f'  <script type="application/ld+json">{_json_ld(ld_graph)}</script>',
        "  <!-- SEO:END -->",
    ])

    if "<!-- SEO:START -->" in text and "<!-- SEO:END -->" in text:
        new_text = re.sub(
            r"[ \t]*<!-- SEO:START -->[\s\S]*?<!-- SEO:END -->",
            seo_block,
            text,
            count=1,
        )
    else:
        new_text = re.sub(
            r'[ \t]*<meta name="description" content="[^"]*" />',
            seo_block,
            text,
            count=1,
        )
    if new_text != text:
        index_path.write_text(new_text, encoding="utf-8")


def _write_sitemap_and_robots(payload: dict[str, Any]) -> None:
    lastmod = payload["meta"].get("generated_at", "2026-12-29")
    urls = [
        f"  <url>\n    <loc>{BASE_URL}/</loc>\n    <lastmod>{lastmod}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>"
    ]
    for m in payload["modules"]:
        urls.append(
            f"  <url>\n    <loc>{BASE_URL}/modulo/{m['slug']}/</loc>\n    <lastmod>{lastmod}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.8</priority>\n  </url>"
        )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    (PORTAL_ROOT / "sitemap.xml").write_text(sitemap, encoding="utf-8")

    robots = f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n"
    (PORTAL_ROOT / "robots.txt").write_text(robots, encoding="utf-8")


def build_seo(payload: dict[str, Any] | None = None) -> tuple[int, int]:
    if payload is None:
        payload = json.loads((PORTAL_ROOT / "data" / "modules.json").read_text(encoding="utf-8"))

    og_dir = PORTAL_ROOT / "assets" / "og"
    og_dir.mkdir(parents=True, exist_ok=True)
    guides_dir = PORTAL_ROOT / "assets" / "guides"
    cat_map = {c["id"]: c["name"] for c in payload["categories"]}
    modules = payload["modules"]

    bg = _make_bg(1200, 630)
    _render_home_og(payload, bg, og_dir / "home.jpg")
    og_count = 1

    pages_dir = PORTAL_ROOT / "modulo"
    pages_dir.mkdir(parents=True, exist_ok=True)
    page_count = 0

    for i, mod in enumerate(modules):
        slug = mod["slug"]
        cat_name = cat_map.get(mod["category"], mod["category"])
        _render_module_og(mod, cat_name, bg, guides_dir, og_dir / f"{slug}.jpg")
        og_count += 1

        mod_dir = pages_dir / slug
        mod_dir.mkdir(parents=True, exist_ok=True)
        prev_mod = modules[i - 1] if i > 0 else None
        next_mod = modules[i + 1] if i < len(modules) - 1 else None
        (mod_dir / "index.html").write_text(
            _render_static_page(mod, cat_name, prev_mod, next_mod),
            encoding="utf-8",
        )
        page_count += 1

    _update_index_seo(payload)
    _write_sitemap_and_robots(payload)
    print(f"    SEO generado: {og_count} imágenes OG (1200×630), {page_count} páginas estáticas, sitemap.xml y robots.txt")
    return og_count, page_count


if __name__ == "__main__":
    build_seo()
