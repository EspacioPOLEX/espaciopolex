import logging
import os
import re

import markdown as md_lib

logger = logging.getLogger(__name__)

_TYPE_META = {
    "resumen": {
        "label": "Resumen de noticias",
        "tag": "Internacional",
        "data_type": "resumen",
        "desc_fallback": "Síntesis de los hechos más relevantes de la agenda internacional en los últimos tres días.",
    },
    "tendencias": {
        "label": "Análisis de tendencias",
        "tag": "Geopolítica",
        "data_type": "tendencias",
        "desc_fallback": "Patrones y dinámicas transversales que emergen del corpus de noticias internacionales.",
    },
    "opinion": {
        "label": "Artículo de opinión",
        "tag": "Opinión",
        "data_type": "opinion",
        "desc_fallback": "Columna editorial con tesis propia sobre la cuestión más significativa del período.",
    },
    "newsletter": {
        "label": "Newsletter",
        "tag": "Newsletter",
        "data_type": "newsletter",
        "desc_fallback": "Boletín temático con las principales noticias y análisis de política internacional.",
    },
}

_MONTHS_ES = {
    "01": "enero", "02": "febrero", "03": "marzo", "04": "abril",
    "05": "mayo", "06": "junio", "07": "julio", "08": "agosto",
    "09": "septiembre", "10": "octubre", "11": "noviembre", "12": "diciembre",
}


def _format_date_es(iso_date: str) -> str:
    parts = iso_date.split("-")
    if len(parts) == 3:
        return f"{int(parts[2])} de {_MONTHS_ES.get(parts[1], parts[1])} de {parts[0]}"
    return iso_date


def _extract_title(text: str) -> str:
    for line in text.split("\n"):
        line = line.strip()
        if line.startswith("## "):
            return line[3:].strip()
        if line.startswith("# "):
            return line[2:].strip()
    return "Sin título"


def _extract_description(text: str, max_chars: int = 200) -> str:
    for line in text.split("\n"):
        line = line.strip()
        if (line and not line.startswith("#") and not line.startswith("---")
                and not line.startswith("*") and not line.startswith("-")
                and len(line) > 40):
            clean = re.sub(r"\*+", "", line).strip()
            if len(clean) > max_chars:
                return clean[:max_chars] + "…"
            return clean
    return ""


def _markdown_to_html(text: str) -> str:
    return md_lib.markdown(text, extensions=["extra", "nl2br"])


_ARTICLE_TEMPLATE = """\
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} · Espacio POLEX</title>
  <link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,600;0,700;1,400;1,600&family=Outfit:wght@300;400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --sky:#2a7abf; --sky-dk:#1a5a9a; --sky-lt:#d6eaf8; --sky-pale:#eef6fc;
      --white:#ffffff; --yellow:#f0c040; --yellow-dk:#d4a415;
      --ink:#0f1923; --ink-mid:#2c3e50; --muted:#6b7f90; --rule:#cce0f0; --bg:#f7fafd;
    }}
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; font-size: 16px; }}
    body {{ background: var(--bg); color: var(--ink); font-family: 'Outfit', sans-serif; font-weight: 300; line-height: 1.7; }}
    ::-webkit-scrollbar {{ width: 6px; }}
    ::-webkit-scrollbar-track {{ background: var(--sky-pale); }}
    ::-webkit-scrollbar-thumb {{ background: var(--sky); border-radius: 3px; }}

    nav {{
      position: fixed; top: 0; left: 0; right: 0; z-index: 200;
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 5vw; height: 64px;
      background: rgba(255,255,255,0.94); backdrop-filter: blur(10px);
      border-bottom: 2px solid var(--sky); box-shadow: 0 2px 20px rgba(42,122,191,.1);
    }}
    .nav-brand {{ display: flex; align-items: center; gap: .7rem; text-decoration: none; }}
    .nav-logo-mark {{
      width: 36px; height: 36px; background: var(--sky); border-radius: 4px;
      display: flex; align-items: center; justify-content: center; position: relative; overflow: hidden; flex-shrink: 0;
    }}
    .nav-logo-mark svg {{ display: block; }}
    .nav-wordmark {{ font-family: 'Cormorant Garamond', serif; font-size: 1.25rem; font-weight: 700; color: var(--sky-dk); letter-spacing: .04em; }}
    .nav-wordmark span {{ color: var(--yellow-dk); }}
    .nav-back {{
      text-decoration: none; color: var(--ink-mid); font-size: .8rem;
      letter-spacing: .1em; text-transform: uppercase; font-weight: 500;
      display: flex; align-items: center; gap: .4rem; transition: color .2s;
    }}
    .nav-back:hover {{ color: var(--sky-dk); }}

    .article-hero {{
      background: linear-gradient(160deg, var(--sky-dk) 0%, var(--sky) 55%, #3a9ad9 100%);
      padding: 8rem 5vw 4rem; position: relative; overflow: hidden;
    }}
    .article-hero::before {{
      content: ''; position: absolute; inset: 0;
      background-image: linear-gradient(rgba(255,255,255,.07) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,.07) 1px, transparent 1px);
      background-size: 60px 60px; pointer-events: none;
    }}
    .article-hero-content {{ position: relative; z-index: 1; max-width: 800px; margin: 0 auto; }}
    .article-type-badge {{
      display: inline-block; font-size: .65rem; letter-spacing: .2em; text-transform: uppercase;
      background: rgba(240,192,64,.25); border: 1px solid rgba(240,192,64,.5);
      color: var(--yellow); padding: .25rem .8rem; border-radius: 2px; margin-bottom: 1.2rem;
    }}
    .article-hero h1 {{
      font-family: 'Cormorant Garamond', serif;
      font-size: clamp(2rem, 5vw, 3.5rem); font-weight: 700;
      color: var(--white); line-height: 1.15; margin-bottom: 1.2rem;
    }}
    .article-meta {{
      display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;
      color: rgba(255,255,255,.6); font-size: .78rem;
    }}
    .article-meta-tag {{
      background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.2);
      padding: .2rem .7rem; border-radius: 20px; color: rgba(255,255,255,.8); font-size: .72rem;
    }}

    /* AdSense slots */
    .ad-slot {{
      background: var(--sky-pale); border: 1px dashed var(--rule);
      border-radius: 4px; padding: 1rem; text-align: center;
      color: var(--muted); font-size: .75rem; margin: 2rem 0;
      min-height: 90px; display: flex; align-items: center; justify-content: center;
    }}

    .article-body {{
      max-width: 800px; margin: 0 auto; padding: 3rem 5vw 5rem;
    }}
    .article-body h1, .article-body h2 {{
      font-family: 'Cormorant Garamond', serif; font-weight: 700;
      color: var(--sky-dk); margin: 2rem 0 .8rem; line-height: 1.2;
    }}
    .article-body h1 {{ font-size: 2rem; }}
    .article-body h2 {{ font-size: 1.6rem; border-bottom: 2px solid var(--sky-lt); padding-bottom: .4rem; }}
    .article-body h3 {{ font-family: 'Cormorant Garamond', serif; font-size: 1.2rem; font-weight: 700; color: var(--ink-mid); margin: 1.5rem 0 .5rem; }}
    .article-body p {{ margin-bottom: 1.2rem; font-size: 1rem; line-height: 1.8; color: var(--ink-mid); }}
    .article-body strong {{ color: var(--ink); font-weight: 600; }}
    .article-body em {{ font-style: italic; color: var(--ink-mid); }}
    .article-body ul, .article-body ol {{ margin: 1rem 0 1.2rem 1.5rem; }}
    .article-body li {{ margin-bottom: .5rem; font-size: 1rem; color: var(--ink-mid); line-height: 1.7; }}
    .article-body blockquote {{
      border-left: 4px solid var(--yellow); margin: 1.5rem 0;
      padding: .8rem 1.2rem; background: var(--sky-pale); border-radius: 0 4px 4px 0;
      font-style: italic; color: var(--ink-mid);
    }}
    .article-body hr {{ border: none; border-top: 2px solid var(--rule); margin: 2rem 0; }}

    .back-btn {{
      display: inline-flex; align-items: center; gap: .5rem;
      text-decoration: none; color: var(--sky); font-weight: 600; font-size: .85rem;
      margin-bottom: 2rem; transition: color .2s;
    }}
    .back-btn:hover {{ color: var(--yellow-dk); }}

    footer {{
      background: #080f17; padding: 2.2rem 5vw;
      display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 1rem;
    }}
    .footer-brand {{ font-family: 'Cormorant Garamond', serif; font-size: 1.05rem; font-weight: 700; color: rgba(255,255,255,.7); }}
    .footer-brand span {{ color: var(--yellow); }}
    footer p {{ font-size: .72rem; color: rgba(255,255,255,.35); }}
  </style>
</head>
<body>

<nav>
  <a href="../../index.html" class="nav-brand">
    <div class="nav-logo-mark">
      <svg viewBox="0 0 36 36" xmlns="http://www.w3.org/2000/svg" width="36" height="36" aria-hidden="true">
        <circle cx="18" cy="18" r="13" fill="none" stroke="rgba(255,255,255,0.22)" stroke-width="1"/>
        <ellipse cx="18" cy="18" rx="13" ry="5" fill="none" stroke="rgba(255,255,255,0.18)" stroke-width="1"/>
        <ellipse cx="18" cy="18" rx="5" ry="13" fill="none" stroke="rgba(255,255,255,0.18)" stroke-width="1"/>
        <ellipse cx="18" cy="13" rx="10" ry="3.5" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="0.8"/>
        <rect x="0" y="31" width="36" height="5" fill="#f0c040"/>
        <text x="18" y="25" text-anchor="middle" font-family="Georgia,serif" font-size="15" font-weight="bold" fill="#f0c040">P</text>
      </svg>
    </div>
    <span class="nav-wordmark">Espacio <span>POLEX</span></span>
  </a>
  <a href="../../index.html#publicaciones" class="nav-back">← Volver a publicaciones</a>
</nav>

<div class="article-hero">
  <div class="article-hero-content">
    <span class="article-type-badge">{type_label}</span>
    <h1>{title}</h1>
    <div class="article-meta">
      <span class="article-meta-tag">🌐 Espacio POLEX</span>
      <span>{date_es}</span>
      <span class="article-meta-tag">{tag}</span>
    </div>
  </div>
</div>

<div class="article-body">
  <a href="../../index.html#publicaciones" class="back-btn">← Volver a publicaciones</a>

  <!-- ADSENSE: TOP — reemplazá este bloque con tu código de Google AdSense -->
  <div class="ad-slot">
    Espacio publicitario · Google AdSense
  </div>

  {content_html}

  <!-- ADSENSE: BOTTOM — reemplazá este bloque con tu código de Google AdSense -->
  <div class="ad-slot">
    Espacio publicitario · Google AdSense
  </div>

  <a href="../../index.html#publicaciones" class="back-btn" style="margin-top:1rem;">← Volver a publicaciones</a>
</div>

<footer>
  <div class="footer-brand">Espacio <span>POLEX</span></div>
  <p>© 2026 · Política Internacional & Relaciones Internacionales</p>
</footer>

</body>
</html>
"""


def generate_article_page(content_type: str, markdown_text: str, run_date: str) -> str:
    meta = _TYPE_META.get(content_type, _TYPE_META["resumen"])
    title = _extract_title(markdown_text)
    content_html = _markdown_to_html(markdown_text)
    date_es = _format_date_es(run_date)

    return _ARTICLE_TEMPLATE.format(
        title=title,
        type_label=meta["label"],
        tag=meta["tag"],
        date_es=date_es,
        content_html=content_html,
    )


def generate_pub_card(content_type: str, markdown_text: str, run_date: str, article_path: str) -> str:
    meta = _TYPE_META.get(content_type, _TYPE_META["resumen"])
    title = _extract_title(markdown_text)
    description = _extract_description(markdown_text) or meta["desc_fallback"]
    date_es = _format_date_es(run_date)

    return f"""\
    <div class="pub-card reveal" data-type="{meta['data_type']}">
      <div class="pub-card-top">
        <span class="pub-type">{meta['label']}</span>
        <h3>{title}</h3>
      </div>
      <div class="pub-card-body">
        <p>{description}</p>
        <div class="pub-meta">
          <span class="pub-tag">{meta['tag']}</span>
          <span>{date_es}</span>
        </div>
        <a href="{article_path}" class="pub-link">Leer artículo →</a>
      </div>
    </div>"""


def update_index_publications(index_path: str, new_cards_html: str) -> None:
    with open(index_path, encoding="utf-8") as f:
        content = f.read()

    start_marker = "<!-- PUBLICACIONES_INICIO -->"
    end_marker = "<!-- PUBLICACIONES_FIN -->"

    start_idx = content.find(start_marker)
    end_idx = content.find(end_marker)

    if start_idx == -1 or end_idx == -1:
        logger.warning("Markers not found in index.html — skipping publications update.")
        return

    existing_block = content[start_idx + len(start_marker):end_idx]

    updated = (
        content[:start_idx + len(start_marker)]
        + "\n"
        + new_cards_html
        + "\n"
        + existing_block
        + content[end_idx:]
    )

    with open(index_path, "w", encoding="utf-8") as f:
        f.write(updated)

    logger.info("index.html publications section updated.")
