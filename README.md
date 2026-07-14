# 📰 Web Scraper for Headlines

A lightweight, configurable Python scraper that fetches news headlines from one or more websites, parses out the **title**, **URL**, and **publish time** (when available), and saves the results to **JSON** or **CSV**. Built with `requests` + `BeautifulSoup`, respects `robots.txt`, handles errors gracefully, and supports keyword filtering across multiple sources.

## ✨ Features

- 🔗 Fetch headlines from any news website using `requests` + `BeautifulSoup`
- 📄 Parses and displays title, URL, and time (if available)
- 💾 Saves results to **JSON** or **CSV**
- 🤖 Respects `robots.txt` before scraping any site
- ⏱️ Configurable delay between requests + automatic retries with backoff
- 🛡️ Robust error handling (timeouts, connection errors, HTTP errors)
- 🔍 Optional keyword filtering
- 🌐 Supports multiple sources at once via a simple config file — no code changes needed to add a new site

## 🗂️ Project Structure

```
web-scraper-headlines/
├── scraper.py          # Main scraper script
├── sources.json         # Configurable list of sites to scrape
├── requirements.txt      # Python dependencies
├── output/               # Scraped results (JSON/CSV) saved here
├── logs/                 # Run logs saved here
└── README.md
```

## ⚙️ Installation

```bash
git clone https://github.com/<your-username>/web-scraper-headlines.git
cd web-scraper-headlines
pip install -r requirements.txt
```

## 🚀 Usage

Scrape all sources defined in `sources.json`:

```bash
python scraper.py
```

Scrape a single source:

```bash
python scraper.py --source hackernews
```

Filter headlines by keyword:

```bash
python scraper.py --keyword "AI"
```

Save as CSV instead of JSON:

```bash
python scraper.py --format csv
```

Set a custom delay (in seconds) between requests:

```bash
python scraper.py --delay 3
```

Combine options:

```bash
python scraper.py --source bbc --keyword "climate" --format csv --delay 2
```

### CLI Options

| Flag         | Description                                         | Default |
|--------------|------------------------------------------------------|---------|
| `--source`   | Scrape only the named source from `sources.json`     | all     |
| `--keyword`  | Only keep headlines containing this keyword           | none    |
| `--format`   | Output format: `json` or `csv`                        | `json`  |
| `--delay`    | Delay in seconds between requests to different sources| `1.5`   |

## 🧩 Adding a New Source

Sources are fully configurable in `sources.json` — no code changes required. Open your browser's DevTools, inspect a headline element, and fill in the CSS selectors:

```json
{
  "name": "example-news",
  "url": "https://example.com/news",
  "article_selector": "a.headline-link",
  "title_selector": null,
  "link_attr": "href",
  "base_url": "https://example.com",
  "time_selector": "time.published"
}
```

- **`article_selector`** – selects each headline container/link
- **`title_selector`** – selects the title text within the container (set to `null` if the container itself is the title)
- **`link_attr`** – the HTML attribute holding the URL (usually `href`)
- **`base_url`** – used to resolve relative links
- **`time_selector`** – optional selector for a publish-time element

## 📤 Output

Results are saved to `output/` with a timestamped filename, e.g. `output/headlines_20260714_093000.json`:

```json
[
  {
    "source": "hackernews",
    "title": "Example Headline",
    "url": "https://example.com/article",
    "time": null,
    "scraped_at": "2026-07-14T09:30:00+00:00"
  }
]
```

## 🛡️ Responsible Scraping

This project:
- Checks `robots.txt` before fetching any page and skips disallowed sources
- Uses a descriptive `User-Agent` string
- Adds delays between requests to avoid hammering servers
- Retries failed requests with exponential backoff instead of spamming

Please scrape responsibly and respect each site's terms of service.

## 🧰 Tech Stack

- Python 3.10+
- [requests](https://pypi.org/project/requests/)
- [BeautifulSoup4](https://pypi.org/project/beautifulsoup4/)
- [lxml](https://pypi.org/project/lxml/)

## 👤 Author

**Adarsh Singh**

## 📄 License

This project is licensed under the MIT License.
