#!/usr/bin/env python3
"""Daily updater for the Ohio / neighboring-states Japanese events site.

It checks registered official pages for structured event data (JSON-LD / iCal)
and dated event links, then checks state-by-state Google News RSS searches for
new possible event announcements. Only the Python standard library is used so
it can run unchanged in GitHub Actions.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
USER_AGENT = "OhioJapaneseEventsBot/1.0 (+https://github.com/)"
MAX_BYTES = 2_000_000

STATE_TERMS = {
    "OH": ["ohio", "columbus", "cincinnati", "cleveland", "dayton", "akron", "dublin", "toledo"],
    "IN": ["indiana", "indianapolis", "fort wayne", "bloomington", "lafayette"],
    "MI": ["michigan", "detroit", "ann arbor", "novi", "grand rapids", "lansing"],
    "KY": ["kentucky", "lexington", "louisville", "frankfort", "georgetown"],
    "PA": ["pennsylvania", "pittsburgh", "philadelphia", "harrisburg", "erie"],
    "WV": ["west virginia", "huntington", "charleston", "morgantown", "wheeling"],
}
EVENT_WORDS = [
    "event", "festival", "exhibition", "expo", "fair", "conference", "workshop",
    "lecture", "screening", "performance", "concert", "meetup", "gala",
    "seminar", "celebration", "matsuri", "bon odori", "cherry blossom",
    "イベント", "祭り", "展示", "交流会", "講演", "上映", "公演", "セミナー",
]
JAPAN_WORDS = ["japan", "japanese", "日本", "日米", "sakura", "matsuri", "anime", "taiko"]
EXCLUDE_WORDS = ["obituary", "arrested", "lawsuit", "murder", "dies at", "death of"]


def contains_any(text: str, words: list[str]) -> bool:
    lowered = text.lower()
    for word in words:
        if word.isascii():
            if re.search(rf"\b{re.escape(word)}\b", lowered):
                return True
        elif word in lowered:
            return True
    return False


def is_japan_related(text: str, source: dict) -> bool:
    return bool(source.get("japan_specific")) or contains_any(text, JAPAN_WORDS)

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def clean_text(value: object) -> str:
    text = html.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def safe_url(value: object, base: str = "") -> str:
    url = urllib.parse.urljoin(base, str(value or "").strip())
    parsed = urllib.parse.urlparse(url)
    return url if parsed.scheme in {"http", "https"} and parsed.netloc else ""


def parse_date_value(value: object) -> date | None:
    text = clean_text(value)
    if not text:
        return None
    match = re.search(r"(20\d{2})-(\d{1,2})-(\d{1,2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    match = re.search(r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    match = re.search(
        r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b",
        text,
        re.I,
    )
    if match:
        try:
            return date(int(match.group(3)), MONTHS[match.group(1).lower().rstrip(".")], int(match.group(2)))
        except (KeyError, ValueError):
            return None
    match = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(20\d{2})\b", text, re.I)
    if match:
        try:
            return date(int(match.group(3)), MONTHS[match.group(2).lower().rstrip(".")], int(match.group(1)))
        except (KeyError, ValueError):
            return None
    return None


def find_dates(text: str) -> list[date]:
    found: list[date] = []
    patterns = [
        r"20\d{2}-\d{1,2}-\d{1,2}",
        r"20\d{2}年\s*\d{1,2}月\s*\d{1,2}日",
        r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d{2}",
        r"\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+20\d{2}",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.I):
            parsed = parse_date_value(match.group(0))
            if parsed and parsed not in found:
                found.append(parsed)
    return sorted(found)


def detect_state(text: str, fallback: str) -> str:
    lowered = text.lower()
    for state, terms in STATE_TERMS.items():
        if any(re.search(rf"\b{re.escape(term)}\b", lowered) for term in terms):
            return state
    return fallback


def location_text(value: object) -> str:
    if isinstance(value, dict):
        parts = [value.get("name")]
        address = value.get("address")
        if isinstance(address, dict):
            parts.extend([address.get("addressLocality"), address.get("addressRegion")])
        elif address:
            parts.append(address)
        return clean_text(", ".join(str(p) for p in parts if p))
    if isinstance(value, list):
        return clean_text(", ".join(location_text(v) for v in value))
    return clean_text(value)


def iter_json_ld(value: object):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from iter_json_ld(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_json_ld(child)


def parse_json_ld_events(page: str, source: dict) -> list[dict]:
    events: list[dict] = []
    scripts = re.findall(
        r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
        page,
        re.I | re.S,
    )
    for script in scripts:
        try:
            payload = json.loads(html.unescape(script).strip())
        except json.JSONDecodeError:
            continue
        for node in iter_json_ld(payload):
            types = node.get("@type", [])
            if isinstance(types, str):
                types = [types]
            if not any(str(t).lower().endswith("event") for t in types):
                continue
            title = clean_text(node.get("name"))
            start = parse_date_value(node.get("startDate"))
            end = parse_date_value(node.get("endDate")) or start
            if not title or not start:
                continue
            if not is_japan_related(f"{title} {clean_text(node.get('description'))}", source):
                continue
            venue = location_text(node.get("location"))
            events.append({
                "title": title,
                "state": detect_state(f"{title} {venue}", source.get("state", "")),
                "city": source.get("city", ""),
                "venue": venue,
                "start_date": start.isoformat(),
                "end_date": (end or start).isoformat(),
                "description": clean_text(node.get("description"))[:300],
                "url": safe_url(node.get("url"), source.get("url", "")) or source.get("url", ""),
                "source": source.get("name", ""),
            })
    return events


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href = ""
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            self._href = dict(attrs).get("href") or ""
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._href:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href:
            self.links.append((self._href, clean_text(" ".join(self._parts))))
            self._href = ""
            self._parts = []


def parse_dated_links(page: str, source: dict, today: date) -> list[dict]:
    parser = LinkParser()
    try:
        parser.feed(page)
    except Exception:
        return []
    events: list[dict] = []
    for href, title in parser.links:
        if len(title) < 10 or len(title) > 180:
            continue
        dates = [d for d in find_dates(title) if d >= today - timedelta(days=1)]
        if not dates:
            continue
        if not contains_any(title, EVENT_WORDS + JAPAN_WORDS):
            continue
        if not is_japan_related(title, source):
            continue
        url = safe_url(href, source.get("url", ""))
        if not url:
            continue
        events.append({
            "title": title,
            "state": detect_state(title, source.get("state", "")),
            "city": source.get("city", ""),
            "venue": "",
            "start_date": dates[0].isoformat(),
            "end_date": dates[-1].isoformat(),
            "description": "公式ページで見つかった日付付きのイベント情報です。詳細はリンク先でご確認ください。",
            "url": url,
            "source": source.get("name", ""),
        })
    return events


def parse_ical_events(text: str, source: dict) -> list[dict]:
    events: list[dict] = []
    unfolded = re.sub(r"\r?\n[ \t]", "", text)
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, re.S):
        fields = {}
        for line in block.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.split(";")[0].upper()] = value.strip()
        title = clean_text(fields.get("SUMMARY", ""))
        start_raw = re.sub(r"\D", "", fields.get("DTSTART", ""))[:8]
        end_raw = re.sub(r"\D", "", fields.get("DTEND", ""))[:8]
        try:
            start = datetime.strptime(start_raw, "%Y%m%d").date()
            end = datetime.strptime(end_raw, "%Y%m%d").date() if end_raw else start
        except ValueError:
            continue
        if not title:
            continue
        venue = clean_text(fields.get("LOCATION", ""))
        events.append({
            "title": title,
            "state": detect_state(f"{title} {venue}", source.get("state", "")),
            "city": source.get("city", ""),
            "venue": venue,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "description": clean_text(fields.get("DESCRIPTION", ""))[:300],
            "url": safe_url(fields.get("URL", ""), source.get("url", "")) or source.get("url", ""),
            "source": source.get("name", ""),
        })
    return events


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def parse_rss_items(xml_text: str) -> list[dict]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    items: list[dict] = []
    for node in root.iter():
        if local_name(node.tag) not in {"item", "entry"}:
            continue
        item: dict[str, str] = {}
        for child in list(node):
            name = local_name(child.tag)
            if name == "link":
                item["link"] = child.attrib.get("href") or clean_text(child.text)
            elif name in {"title", "pubdate", "published", "updated", "description", "summary", "source"}:
                item[name] = clean_text(child.text)
        if item.get("title") and item.get("link"):
            items.append(item)
    return items


def parse_news(xml_text: str, state: str, today: date) -> list[dict]:
    results: list[dict] = []
    for item in parse_rss_items(xml_text):
        title = clean_text(item.get("title"))
        if not contains_any(title, JAPAN_WORDS):
            continue
        if not contains_any(title, EVENT_WORDS):
            continue
        if contains_any(title, EXCLUDE_WORDS):
            continue
        if state in STATE_TERMS and not contains_any(title, STATE_TERMS[state]):
            continue
        published = None
        raw_date = item.get("pubdate") or item.get("published") or item.get("updated")
        if raw_date:
            try:
                published = parsedate_to_datetime(raw_date).date()
            except (TypeError, ValueError):
                parsed = parse_date_value(raw_date)
                published = parsed
        if published and not (today - timedelta(days=21) <= published <= today + timedelta(days=1)):
            continue
        url = safe_url(item.get("link"))
        if not url:
            continue
        results.append({
            "title": title,
            "state": detect_state(title, state),
            "source": clean_text(item.get("source")) or "Google News検索",
            "published_label": published.isoformat() if published else "",
            "url": url,
        })
    return results


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/rss+xml,text/calendar,*/*"})
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read(MAX_BYTES + 1)[:MAX_BYTES]
        charset = response.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="replace")


def google_news_url(query: str) -> str:
    params = urllib.parse.urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    return f"https://news.google.com/rss/search?{params}"


def event_is_current(event: dict, today: date) -> bool:
    start = parse_date_value(event.get("start_date"))
    end = parse_date_value(event.get("end_date")) or start
    return bool(end and end >= today - timedelta(days=1))


def dedupe_events(events: list[dict], today: date) -> list[dict]:
    seen: set[tuple[str, str, str]] = set()
    result: list[dict] = []
    for event in events:
        if not event.get("title") or not event_is_current(event, today):
            continue
        key = (
            re.sub(r"[^a-z0-9\u3040-\u30ff\u3400-\u9fff]+", "", str(event["title"]).lower()),
            str(event.get("start_date", "")),
            str(event.get("state", "")),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(event)
    return sorted(result, key=lambda e: (max(str(e.get("start_date", "")), today.isoformat()), str(e.get("end_date", "")), str(e.get("title", ""))))


def dedupe_news(items: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result: list[dict] = []
    for item in items:
        key = re.sub(r"\W+", "", item.get("title", "").lower())
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(item)
    return sorted(result, key=lambda x: x.get("published_label", ""), reverse=True)[:40]


def read_json(path: Path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def write_json(path: Path, value) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Do not fetch the web; rebuild from manual data only.")
    args = parser.parse_args(argv)

    today = datetime.now(ZoneInfo("America/New_York")).date()
    sources = read_json(DATA / "sources.json", {"pages": [], "searches": []})
    manual = read_json(DATA / "manual-events.json", [])
    discovered: list[dict] = []
    news: list[dict] = []
    checked = 0
    failed = 0

    if not args.offline:
        for source in sources.get("pages", []):
            try:
                page = fetch(source["url"])
                checked += 1
                if "BEGIN:VCALENDAR" in page:
                    discovered.extend(parse_ical_events(page, source))
                else:
                    discovered.extend(parse_json_ld_events(page, source))
                    discovered.extend(parse_dated_links(page, source, today))
            except Exception as exc:  # keep the daily job alive if one site is down
                failed += 1
                print(f"WARN page failed: {source.get('name')} {exc}", file=sys.stderr)

        for search in sources.get("searches", []):
            try:
                xml_text = fetch(google_news_url(search["query"]))
                checked += 1
                news.extend(parse_news(xml_text, search.get("state", ""), today))
            except Exception as exc:
                failed += 1
                print(f"WARN search failed: {search.get('state')} {exc}", file=sys.stderr)
    else:
        news = read_json(DATA / "news.json", [])

    events = dedupe_events(list(manual) + discovered, today)
    news = dedupe_news(news)
    now_utc = datetime.now(timezone.utc)
    local_now = now_utc.astimezone(ZoneInfo("America/New_York"))
    status = {
        "last_checked": now_utc.isoformat().replace("+00:00", "Z"),
        "last_checked_label": local_now.strftime("%Y年%m月%d日 %H:%M（東部時間）"),
        "sources_checked": checked,
        "sources_failed": failed,
        "events_found": len(events),
        "news_found": len(news),
    }
    write_json(DATA / "events.json", events)
    write_json(DATA / "news.json", news)
    write_json(DATA / "status.json", status)
    print(json.dumps(status, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
