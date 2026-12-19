import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_events as updater


class UpdateEventsTest(unittest.TestCase):
    def test_json_ld_event(self):
        page = """
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"Event","name":"Japanese Festival",
         "startDate":"2027-05-16","endDate":"2027-05-16",
         "location":{"@type":"Place","name":"Park","address":{"addressLocality":"Fort Wayne","addressRegion":"IN"}},
         "url":"/festival"}
        </script>
        """
        events = updater.parse_json_ld_events(page, {"name": "Test", "state": "IN", "city": "Fort Wayne", "url": "https://example.org/"})
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start_date"], "2027-05-16")
        self.assertEqual(events[0]["url"], "https://example.org/festival")

    def test_general_venue_events_are_included(self):
        page = """
        <script type="application/ld+json">
        {"@type":"Event","name":"Exploring Feminism","startDate":"2026-02-07","endDate":"2027-01-31"}
        </script>
        <script type="application/ld+json">
        {"@type":"Event","name":"Japanese Ceramics","startDate":"2026-02-07","endDate":"2027-01-31"}
        </script>
        """
        events = updater.parse_json_ld_events(page, {"name": "Museum", "state": "OH", "city": "Dayton", "url": "https://example.org/", "japan_specific": False})
        self.assertEqual([e["title"] for e in events], ["Exploring Feminism", "Japanese Ceramics"])

    def test_dated_link(self):
        page = '<a href="/event">Japan Festival in Columbus - September 12, 2027</a>'
        events = updater.parse_dated_links(page, {"name": "Test", "state": "OH", "city": "Columbus", "url": "https://example.org/"}, date(2026, 12, 18))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start_date"], "2027-09-12")

    def test_news_filter(self):
        xml = """<rss><channel>
        <item><title>Japanese cultural festival announced in Columbus - Example News</title>
        <link>https://example.org/news</link><pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate>
        <source>Example News</source></item>
        <item><title>Local sports team wins game</title><link>https://example.org/sports</link>
        <pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate></item>
        <item><title>Fairfield, Ohio: Pacific Manufacturing Keeps Growing Its Largest Plant Outside Japan</title>
        <link>https://example.org/factory</link><pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate></item>
        <item><title>Japan Festival held in Seoul</title><link>https://example.org/seoul</link>
        <pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate></item>
        <item><title>Winter art exhibition opens in Dayton, Ohio</title>
        <link>https://example.org/art</link><pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate></item>
        <item><title>Ohio Athletic Conference to Sponsor Flag Football</title>
        <link>https://example.org/sports2</link><pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate></item>
        </channel></rss>"""
        items = updater.parse_news(xml, "OH", date(2026, 12, 18))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["state"], "OH")

    def test_dedupe_and_expired(self):
        today = date(2026, 12, 18)
        events = [
            {"title": "Japan Festival", "state": "OH", "start_date": "2027-01-01", "end_date": "2027-01-01"},
            {"title": "Japan Festival!", "state": "OH", "start_date": "2027-01-01", "end_date": "2027-01-01"},
            {"title": "Old Event", "state": "OH", "start_date": "2026-01-01", "end_date": "2026-01-01"},
        ]
        self.assertEqual(len(updater.dedupe_events(events, today)), 1)


if __name__ == "__main__":
    unittest.main()
