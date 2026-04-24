"""
Drifting Cloud — News analysis and article generation system.

Usage:
  python main.py          Run once immediately, then schedule every N days
  python main.py --now    Run once and exit (useful for testing)
"""

import argparse
import logging
import os
import sys
import time
from datetime import datetime, timezone

import yaml
from dotenv import load_dotenv

from drifting_cloud import fetcher, processor, generator, storage, scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("drifting_cloud.main")


def load_config(path: str = "config.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_pipeline(config: dict) -> None:
    start_time = time.monotonic()
    run_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    logger.info("=== Drifting Cloud pipeline starting — %s ===", run_date)

    # 1. Fetch
    sources = config["sources"]
    logger.info("Fetching from %d sources...", len(sources))
    articles = fetcher.fetch_all(sources, config)
    sources_fetched = len(articles)

    # 2. Process
    processed = processor.process(articles, config)
    if not processed:
        logger.warning("No relevant articles found. Skipping generation.")
        return

    context_block = processed["context_block"]
    articles_used = processed["articles_used"]
    token_estimate = processed["token_estimate"]

    # 3. Generate
    logger.info("Generating articles with Claude (%s)...", config["claude"]["model"])
    results = generator.generate_all(context_block, config)

    # 4. Store
    duration = round(time.monotonic() - start_time)
    metadata = {
        "run_date": run_date,
        "sources_fetched": sources_fetched,
        "articles_used": articles_used,
        "token_estimate": token_estimate,
        "model": config["claude"]["model"],
        "run_duration_seconds": duration,
    }

    saved = storage.save(run_date, results, metadata, config)
    storage.append_run_log(metadata, config)

    logger.info("=== Pipeline complete in %ds. Files saved: ===", duration)
    for content_type, path in saved.items():
        logger.info("  [%s] %s", content_type, path)


def main() -> None:
    # Asegura que los paths relativos (index.html, articulos/) funcionen desde cualquier lugar
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    load_dotenv()

    if not os.getenv("ANTHROPIC_API_KEY"):
        logger.error(
            "ANTHROPIC_API_KEY not set. Copy .env.example to .env and add your key."
        )
        sys.exit(1)

    parser = argparse.ArgumentParser(description="Drifting Cloud news pipeline")
    parser.add_argument(
        "--now",
        action="store_true",
        help="Run once immediately and exit (no scheduling)",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config file (default: config.yaml)",
    )
    args = parser.parse_args()

    config = load_config(args.config)

    if args.now:
        run_pipeline(config)
    else:
        interval_days = config["schedule"]["interval_days"]
        scheduler.run_scheduled(lambda: run_pipeline(config), interval_days)


if __name__ == "__main__":
    main()
