import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

import feedparser
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def _parse_feed_entry(entry, source_name: str, lang: str, region: str, cutoff: datetime) -> Optional[dict]:
    published = None
    for field in ("published_parsed", "updated_parsed"):
        t = getattr(entry, field, None)
        if t:
            try:
                published = datetime(*t[:6], tzinfo=timezone.utc)
                break
            except Exception:
                pass

    if published and published < cutoff:
        return None

    title = getattr(entry, "title", "").strip()
    url = getattr(entry, "link", "").strip()
    if not title or not url:
        return None

    snippet = ""
    for attr in ("summary", "description", "content"):
        raw = getattr(entry, attr, None)
        if raw:
            if isinstance(raw, list):
                raw = raw[0].get("value", "") if raw else ""
            soup = BeautifulSoup(raw, "lxml")
            snippet = soup.get_text(" ", strip=True)[:1500]
            break

    return {
        "title": title,
        "url": url,
        "source": source_name,
        "lang": lang,
        "region": region,
        "published_at": published.isoformat() if published else None,
        "body_snippet": snippet,
    }


def _fetch_rss(source: dict, cutoff: datetime, max_per_source: int, timeout: int) -> list[dict]:
    feed_url = source["feed_url"]
    name = source["name"]
    lang = source.get("lang", "en")
    region = source.get("region", "international")

    try:
        response = httpx.get(feed_url, timeout=timeout, follow_redirects=True,
                             headers={"User-Agent": "DriftingCloud/1.0"})
        response.raise_for_status()
        feed = feedparser.parse(response.text)
    except Exception as exc:
        logger.warning("RSS fetch failed for %s: %s", name, exc)
        return []

    articles = []
    for entry in feed.entries[:max_per_source * 2]:
        article = _parse_feed_entry(entry, name, lang, region, cutoff)
        if article:
            articles.append(article)
        if len(articles) >= max_per_source:
            break

    logger.info("  %s → %d articles (RSS)", name, len(articles))
    return articles


def _fetch_scrape(source: dict, cutoff: datetime, max_per_source: int, timeout: int) -> list[dict]:
    url = source["url"]
    name = source["name"]
    lang = source.get("lang", "en")
    region = source.get("region", "international")
    selectors = source.get("scrape_selectors", ["article p", "p"])

    try:
        response = httpx.get(url, timeout=timeout, follow_redirects=True,
                             headers={"User-Agent": "DriftingCloud/1.0"})
        response.raise_for_status()
    except Exception as exc:
        logger.warning("Scrape fetch failed for %s: %s", name, exc)
        return []

    soup = BeautifulSoup(response.text, "lxml")

    articles = []
    seen_urls = set()

    links = soup.find_all("a", href=True)
    for link in links:
        href = link["href"]
        if not href.startswith("http"):
            base = url.rstrip("/")
            href = base + "/" + href.lstrip("/")

        if href in seen_urls:
            continue
        seen_urls.add(href)

        title_text = link.get_text(strip=True)
        if len(title_text) < 20:
            continue

        snippet_parts = []
        for sel in selectors:
            tag, _, cls = sel.partition(".")
            container = link.find_parent(tag) if tag else None
            if container:
                snippet_parts = [p.get_text(" ", strip=True) for p in container.find_all("p")]
                if snippet_parts:
                    break

        snippet = " ".join(snippet_parts)[:1500]

        articles.append({
            "title": title_text,
            "url": href,
            "source": name,
            "lang": lang,
            "region": region,
            "published_at": None,
            "body_snippet": snippet,
        })

        if len(articles) >= max_per_source:
            break

    logger.info("  %s → %d articles (scrape)", name, len(articles))
    return articles


def fetch_all(sources: list[dict], config: dict) -> list[dict]:
    recency_days = config["fetcher"]["recency_days"]
    max_per_source = config["fetcher"]["max_articles_per_source"]
    timeout = config["fetcher"]["request_timeout_seconds"]
    cutoff = datetime.now(timezone.utc) - timedelta(days=recency_days)

    all_articles = []
    for source in sources:
        try:
            if "feed_url" in source:
                articles = _fetch_rss(source, cutoff, max_per_source, timeout)
            else:
                articles = _fetch_scrape(source, cutoff, max_per_source, timeout)
            all_articles.extend(articles)
        except Exception as exc:
            logger.error("Unexpected error fetching %s: %s", source.get("name", "?"), exc)

    logger.info("Total fetched: %d articles from %d sources", len(all_articles), len(sources))
    return all_articles
