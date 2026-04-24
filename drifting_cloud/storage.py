import logging
import os
from datetime import datetime, timezone

from drifting_cloud import html_generator

logger = logging.getLogger(__name__)


def save(run_date: str, results: dict[str, str], metadata: dict, config: dict) -> dict[str, str]:
    base_dir = config["output"]["base_dir"]
    filenames = config["output"]["files"]

    run_dir = os.path.join(base_dir, run_date)
    os.makedirs(run_dir, exist_ok=True)

    # Directorio de artículos HTML (en la raíz del proyecto, al lado de index.html)
    articles_dir = os.path.join("articulos", run_date)
    os.makedirs(articles_dir, exist_ok=True)

    saved_paths = {}
    new_cards = []

    for content_type, text in results.items():
        # --- Guardar Markdown ---
        md_filename = filenames.get(content_type, f"{content_type}.md")
        md_path = os.path.join(run_dir, md_filename)
        frontmatter = (
            "---\n"
            f"date: {run_date}\n"
            f"type: {content_type}\n"
            f"sources_fetched: {metadata.get('sources_fetched', 0)}\n"
            f"articles_after_filter: {metadata.get('articles_used', 0)}\n"
            f"token_estimate: {metadata.get('token_estimate', 0)}\n"
            f"model: {metadata.get('model', '')}\n"
            f"run_duration_seconds: {metadata.get('run_duration_seconds', 0)}\n"
            "---\n\n"
        )
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(frontmatter)
            f.write(text)
        saved_paths[content_type] = md_path

        # --- Generar y guardar página HTML del artículo ---
        html_filename = f"{content_type}.html"
        html_path = os.path.join(articles_dir, html_filename)
        article_html = html_generator.generate_article_page(content_type, text, run_date)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(article_html)
        logger.info("Saved HTML → %s", html_path)

        # --- Generar tarjeta para el index ---
        # Ruta relativa desde index.html hacia el artículo
        article_relative_url = f"articulos/{run_date}/{html_filename}"
        card_html = html_generator.generate_pub_card(
            content_type, text, run_date, article_relative_url
        )
        new_cards.append(card_html)

    # --- Actualizar sección de publicaciones en index.html ---
    index_path = "index.html"
    if os.path.exists(index_path):
        combined_cards = "\n".join(new_cards)
        html_generator.update_index_publications(index_path, combined_cards)
    else:
        logger.warning("index.html not found at %s — skipping publications update.", index_path)

    return saved_paths


def append_run_log(metadata: dict, config: dict) -> None:
    base_dir = config["output"]["base_dir"]
    log_file = config["output"].get("log_file", "runs.log")
    log_path = os.path.join(base_dir, log_file)

    os.makedirs(base_dir, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    line = (
        f"[{timestamp}] "
        f"date={metadata.get('run_date', '?')} | "
        f"sources={metadata.get('sources_fetched', 0)} | "
        f"articles={metadata.get('articles_used', 0)} | "
        f"tokens≈{metadata.get('token_estimate', 0)} | "
        f"duration={metadata.get('run_duration_seconds', 0)}s\n"
    )

    with open(log_path, "a", encoding="utf-8") as f:
        f.write(line)

    logger.info("Run logged: %s", line.strip())
