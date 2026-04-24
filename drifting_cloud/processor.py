import logging
import re
from typing import Optional

import tiktoken

logger = logging.getLogger(__name__)

_REGION_ORDER = [
    "international",
    "europe",
    "north-america",
    "asia-pacific",
    "middle-east",
    "africa",
    "latam",
]

_REGION_LABELS = {
    "international": "Internacional",
    "europe": "Europa",
    "north-america": "América del Norte",
    "asia-pacific": "Asia-Pacífico",
    "middle-east": "Medio Oriente",
    "africa": "África",
    "latam": "América Latina",
}


def _count_tokens(text: str, enc) -> int:
    return len(enc.encode(text))


def _normalize(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def _title_overlap(a: str, b: str) -> float:
    wa = set(_normalize(a).split())
    wb = set(_normalize(b).split())
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / min(len(wa), len(wb))


def _deduplicate(articles: list[dict]) -> list[dict]:
    seen_urls: set[str] = set()
    seen_titles: list[str] = []
    result = []

    for art in articles:
        url = art["url"]
        if url in seen_urls:
            continue

        title = art["title"]
        duplicate = any(_title_overlap(title, t) > 0.75 for t in seen_titles)
        if duplicate:
            continue

        seen_urls.add(url)
        seen_titles.append(title)
        result.append(art)

    return result


def _passes_thematic_filter(article: dict, filter_config: dict) -> bool:
    text = (article["title"] + " " + article["body_snippet"]).lower()
    min_matches = filter_config.get("min_keyword_matches", 2)
    keywords_by_cat = filter_config.get("keywords", {})

    total_matches = 0
    for keywords in keywords_by_cat.values():
        for kw in keywords:
            if kw.lower() in text:
                total_matches += 1
                if total_matches >= min_matches:
                    return True

    return False


def _truncate_body(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + "…"


def _build_context_block(articles: list[dict]) -> str:
    by_region: dict[str, list[dict]] = {}
    for art in articles:
        region = art.get("region", "international")
        by_region.setdefault(region, []).append(art)

    sections = []
    idx = 1
    for region in _REGION_ORDER:
        if region not in by_region:
            continue
        label = _REGION_LABELS.get(region, region.title())
        section_lines = [f"### {label}"]
        for art in by_region[region]:
            lang_note = f"[{art['lang'].upper()}]" if art.get("lang") else ""
            pub = art.get("published_at", "")[:10] if art.get("published_at") else "s/f"
            section_lines.append(
                f"\n[{idx}] **{art['title']}** — {art['source']} {lang_note} ({pub})\n{art['body_snippet']}"
            )
            idx += 1
        sections.append("\n".join(section_lines))

    # Articles in regions not in _REGION_ORDER
    for region, arts in by_region.items():
        if region in _REGION_ORDER:
            continue
        label = _REGION_LABELS.get(region, region.title())
        section_lines = [f"### {label}"]
        for art in arts:
            lang_note = f"[{art['lang'].upper()}]" if art.get("lang") else ""
            pub = art.get("published_at", "")[:10] if art.get("published_at") else "s/f"
            section_lines.append(
                f"\n[{idx}] **{art['title']}** — {art['source']} {lang_note} ({pub})\n{art['body_snippet']}"
            )
            idx += 1
        sections.append("\n".join(section_lines))

    return "\n\n".join(sections)


def process(articles: list[dict], config: dict) -> Optional[dict]:
    filter_cfg = config.get("thematic_filter", {})
    max_words = config["fetcher"]["article_body_max_words"]
    max_tokens = config["fetcher"]["max_total_tokens"]

    enc = tiktoken.get_encoding("cl100k_base")

    logger.info("Processing %d raw articles...", len(articles))

    deduped = _deduplicate(articles)
    logger.info("After deduplication: %d articles", len(deduped))

    filtered = [a for a in deduped if _passes_thematic_filter(a, filter_cfg)]
    logger.info("After thematic filter: %d articles", len(filtered))

    if not filtered:
        logger.warning("No articles passed the thematic filter.")
        return None

    # Truncate bodies
    for art in filtered:
        art["body_snippet"] = _truncate_body(art["body_snippet"], max_words)

    # Sort: articles with published_at first (most recent first), then undated
    dated = [a for a in filtered if a.get("published_at")]
    undated = [a for a in filtered if not a.get("published_at")]
    dated.sort(key=lambda a: a["published_at"], reverse=True)
    filtered = dated + undated

    # Trim to token budget (remove least-recent from the end)
    while filtered:
        block = _build_context_block(filtered)
        token_count = _count_tokens(block, enc)
        if token_count <= max_tokens:
            break
        filtered.pop()
        logger.debug("Trimming: %d tokens > %d limit, removed 1 article", token_count, max_tokens)

    block = _build_context_block(filtered)
    token_count = _count_tokens(block, enc)
    logger.info("Context block: %d articles, ~%d tokens", len(filtered), token_count)

    return {
        "context_block": block,
        "articles_used": len(filtered),
        "token_estimate": token_count,
    }
