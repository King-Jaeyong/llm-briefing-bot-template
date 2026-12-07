import unittest
from datetime import date
from briefing import parse_feed,extract_json,choose_concept,build_brief,render,deliver

FEED=b'<rss><channel><item><title>Example</title><link>https://example.org/a</link><description>Body</description></item></channel></rss>'
class Tests(unittest.TestCase):
    def test_feed(self):
        self.assertEqual(parse_feed(FEED)[0]["summary"],"Body")
    def test_atom(self):
        r=parse_feed(b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Example</title><link href="https://example.org/a"/><summary>Body</summary></entry></feed>')
        self.assertEqual(r[0]["link"],"https://example.org/a")
    def test_bad_link(self):
        r=parse_feed(FEED.replace(b'https://example.org/a',b'javascript:bad'))
        self.assertEqual(r[0]["link"],"")
    def test_dtd(self):
        with self.assertRaises(ValueError):parse_feed(b'<!DOCTYPE rss><rss/>')
    def test_json(self):
        self.assertEqual(extract_json('text ```json\n[{"a":"}"}]```'),[{"a":"}"}])
    def test_cooldown(self):
        c=[{"id":"x"}]
        self.assertIsNone(choose_concept(c,{"x":"2026-01-01"},date(2026,1,21)))
        self.assertEqual(choose_concept(c,{"x":"2026-01-01"},date(2026,1,22)),c[0])
    def test_default_analysis(self):
        rows=build_brief(parse_feed(FEED),[])
        self.assertEqual(rows[0]["analysis"],"Body")
    def test_unknown_evidence(self):
        with self.assertRaises(ValueError):build_brief(parse_feed(FEED),[],lambda a,b:[{"id":"unknown","analysis":"bad"}])
    def test_escape(self):
        items=parse_feed(FEED);rows=build_brief(items,[],lambda a,b:[{"id":a[0]["id"],"analysis":"<script>bad</script>"}])
        self.assertIn("&lt;script&gt;",render(rows));self.assertNotIn("<script>",render(rows))
    def test_delivery_default(self):
        called=[];self.assertFalse(deliver("example.html",called.append)["remote_called"]);self.assertEqual(called,[])
    def test_delivery_requires_adapter(self):
        with self.assertRaises(ValueError):deliver("example.html",execute=True)
