#!/usr/bin/env python3
"""
Web Scraper for Headlines
--------------------------
Fetches headlines from one or more news websites, parses out the
title, URL and (when available) publish time, and saves the results
to JSON or CSV.

Author: Adarsh Singh

Usage:
    python scraper.py                          # scrape all sources in sources.json
    python scraper.py --source hackernews       # scrape a single source
    python scraper.py --keyword "AI"             # only keep headlines containing "AI"
    python scraper.py --format csv               # save as CSV instead of JSON
    python scraper.py --delay 2                   # 2 second delay between requests
"""

import argparse
import csv
import json
import logging
import sys
import time
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent
SOURCES_FILE = BASE_DIR / "sources.json"
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR = BASE_DIR / "logs"

USER_AGENT = (
    "HeadlineScraperBot/1.0 (+https://github.com/; educational/personal project)"
)
REQUEST_TIMEOUT = 10  # seconds
MAX_RETRIES = 3

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "scraper.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("headline_scraper")


# ---------------------------------------------------------------------------
# robots.txt handling
# ---------------------------------------------------------------------------
def is_allowed_by_robots(url: str, user_agent: str = USER_AGENT) -> bool:
    """Check whether scraping `url` is permitted by the site's robots.txt."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)
    try:
        rp.read()
    except Exception as exc:
        # If robots.txt can't be read, err on the side of caution but don't
        # block the whole run -- just warn and proceed.
        logger.warning("Could not read robots.txt at %s (%s). Proceeding cautiously.", robots_url, exc)
        return True
    allowed = rp.can_fetch(user_agent, url)
    if not allowed:
        logger.warning("robots.txt disallows fetching %s for UA '%s'.", url, user_agent)
    return allowed


# ---------------------------------------------------------------------------
# Fetching with retries + error handling
# ---------------------------------------------------------------------------
def fetch_page(url: str, retries: int = MAX_RETRIES) -> str | None:
    """Fetch a URL with retries and basic error handling. Returns HTML text or None."""
    headers = {"User-Agent": USER_AGENT}
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return response.text
        except requests.exceptions.HTTPError as exc:
            logger.error("HTTP error fetching %s (attempt %d/%d): %s", url, attempt, retries, exc)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error fetching %s (attempt %d/%d): %s", url, attempt, retries, exc)
        except requests.exceptions.Timeout as exc:
            logger.error("Timeout fetching %s (attempt %d/%d): %s", url, attempt, retries, exc)
        except requests.exceptions.RequestException as exc:
            logger.error("Request failed for %s (attempt %d/%d): %s", url, attempt, retries, exc)

        if attempt < retries:
            backoff = attempt * 2
            logger.info("Retrying %s in %d seconds...", url, backoff)
            time.sleep(backoff)

    logger.error("Giving up on %s after %d attempts.", url, retries)
    return None


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def parse_headlines(html: str, source: dict) -> list[dict]:
    """Parse headlines out of raw HTML using the selectors defined for `source`."""
    soup = BeautifulSoup(html, "lxml")
    articles = soup.select(source["article_selector"])
    results = []

    for article in articles:
        # Title element: either a sub-selector inside the article, or the
        # article tag itself acts as both link and title container.
        title_el = article.select_one(source["title_selector"]) if source.get("title_selector") else article
        link_el = article if article.name == "a" else article.select_one("a")

        if not title_el or not link_el:
            continue

        title = title_el.get_text(strip=True)
        href = link_el.get(source.get("link_attr", "href"))
        if not title or not href:
            continue

        base_url = source.get("base_url") or source["url"]
        full_url = urljoin(base_url, href)

        time_text = None
        if source.get("time_selector"):
            time_el = article.select_one(source["time_selector"])
            if time_el:
                time_text = time_el.get("datetime") or time_el.get_text(strip=True)

        results.append(
            {
                "source": source["name"],
                "title": title,
                "url": full_url,
                "time": time_text,
                "scraped_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    return results


# ---------------------------------------------------------------------------
# Filtering
# ---------------------------------------------------------------------------
def filter_by_keyword(headlines: list[dict], keyword: str) -> list[dict]:
    keyword_lower = keyword.lower()
    return [h for h in headlines if keyword_lower in h["title"].lower()]


# ---------------------------------------------------------------------------
# Saving
# ---------------------------------------------------------------------------
def save_results(headlines: list[dict], fmt: str) -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if fmt == "json":
        out_path = OUTPUT_DIR / f"headlines_{timestamp}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(headlines, f, indent=2, ensure_ascii=False)
    else:  # csv
        out_path = OUTPUT_DIR / f"headlines_{timestamp}.csv"
        fieldnames = ["source", "title", "url", "time", "scraped_at"]
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(headlines)

    logger.info("Saved %d headlines to %s", len(headlines), out_path)
    return out_path


# ---------------------------------------------------------------------------
# Main scraping orchestration
# ---------------------------------------------------------------------------
def load_sources() -> list[dict]:
    with open(SOURCES_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["sources"]


def run(source_filter: str | None, keyword: str | None, fmt: str, delay: float) -> None:
    sources = load_sources()

    if source_filter:
        sources = [s for s in sources if s["name"] == source_filter]
        if not sources:
            logger.error("No source named '%s' found in sources.json", source_filter)
            sys.exit(1)

    all_headlines: list[dict] = []

    for i, source in enumerate(sources):
        url = source["url"]
        logger.info("Processing source '%s' (%s)", source["name"], url)

        if not is_allowed_by_robots(url):
            logger.warning("Skipping '%s' — disallowed by robots.txt", source["name"])
            continue

        html = fetch_page(url)
        if html is None:
            logger.warning("Skipping '%s' — could not fetch page", source["name"])
            continue

        headlines = parse_headlines(html, source)
        logger.info("Parsed %d headlines from '%s'", len(headlines), source["name"])
        all_headlines.extend(headlines)

        # Be polite: delay between requests (skip after the last source)
        if i < len(sources) - 1:
            time.sleep(delay)

    if keyword:
        before = len(all_headlines)
        all_headlines = filter_by_keyword(all_headlines, keyword)
        logger.info("Keyword filter '%s': %d -> %d headlines", keyword, before, len(all_headlines))

    if not all_headlines:
        logger.warning("No headlines collected. Nothing to save.")
        return

    save_results(all_headlines, fmt)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape headlines from news websites.")
    parser.add_argument("--source", type=str, default=None, help="Only scrape the named source from sources.json")
    parser.add_argument("--keyword", type=str, default=None, help="Only keep headlines containing this keyword")
    parser.add_argument("--format", type=str, choices=["json", "csv"], default="json", help="Output format")
    parser.add_argument("--delay", type=float, default=1.5, help="Delay in seconds between requests to different sources")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run(source_filter=args.source, keyword=args.keyword, fmt=args.format, delay=args.delay)
