"""Offline tests for the English static site generator (androiddevtools.com).

The generator is run against trimmed fixtures of the published download pages, so
these tests need no network and no checkout of the published site.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "en_site"
META = json.loads((ROOT / "en_site" / "pages.json").read_text(encoding="utf-8"))
PAGES = META["pages"]
SITE = META["site"]
FORBIDDEN = ["adsterra", "bauval.org", "cdn.staticfile.net", "sinaimg.cn", "inferjay@gmail.com", "gmail.com"]
DISCLAIMER = "not affiliated with, endorsed by, or sponsored by Google LLC"


def visible_words(fragment: str) -> int:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'_./-]*", text))


class EnSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "out"
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_en_site.py"), "--site-dir", str(FIXTURES),
             "--out", str(cls.out), "--date", "2026-12-26"],
            check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page_file(self, page):
        if page["path"] == "/":
            return self.out / "index.html"
        return self.out / (page["path"].strip("/") + ".html")

    def test_twenty_pages_and_infrastructure(self):
        self.assertEqual(len(PAGES), 20)
        for page in PAGES:
            self.assertTrue(self.page_file(page).is_file(), page["path"])
        for name in ["404.html", "ads.txt", "robots.txt", "sitemap.xml", "llms.txt", "_headers",
                     "assets/site.css", "assets/site.js", "favicon.svg", "favicon.ico", f"{SITE['indexnow_key']}.txt"]:
            self.assertTrue((self.out / name).is_file(), name)

    def test_head_requirements_and_unique_titles(self):
        titles = set()
        for page in PAGES:
            doc = self.page_file(page).read_text(encoding="utf-8")
            title = re.search(r"<title>(.*?)</title>", doc).group(1)
            self.assertNotIn(title, titles)
            titles.add(title)
            self.assertRegex(doc, r'<meta name="description" content="[^"]{60,}')
            canon = SITE["origin"] + page["path"]
            self.assertIn(f'<link rel="canonical" href="{canon}">', doc)
            self.assertIn(SITE["adsense_client"], doc)
            self.assertIn(DISCLAIMER, doc)
            self.assertIn('<script src="/assets/site.js" defer>', doc)
            if page.get("cn"):
                self.assertIn('hreflang="zh-CN"', doc)
                self.assertIn('hreflang="x-default"', doc)

    def test_no_forbidden_strings(self):
        for path in self.out.rglob("*"):
            if path.is_file() and path.suffix in {".html", ".txt", ".xml", ".css", ".js", ".svg"}:
                low = path.read_text(encoding="utf-8").lower()
                for bad in FORBIDDEN:
                    self.assertNotIn(bad, low, f"{bad} in {path.name}")

    def test_internal_links_resolve(self):
        known = {p["path"] for p in PAGES} | {"/favicon.svg", "/favicon.ico"}
        for page in PAGES:
            doc = self.page_file(page).read_text(encoding="utf-8")
            for href in re.findall(r'href="(/[^"#?]*)', doc):
                if href.startswith("/assets/"):
                    self.assertTrue((self.out / href.lstrip("/")).is_file(), href)
                else:
                    self.assertIn(href, known, f"dead link {href} on {page['path']}")
            for frag in re.findall(r'href="(?:/[^"#]*)?#([^"]+)"', doc):
                self.assertIn(f'id="{frag}"', doc, f"missing anchor #{frag} on {page['path']}")

    def test_content_depth(self):
        minimums = {"article": 330, "download": 450}
        for page in PAGES:
            if page["kind"] == "home":
                continue
            frag = (ROOT / "en_site" / "content" / f"{page['key']}.html").read_text(encoding="utf-8")
            words = visible_words(frag)
            if page["group"] in ("guides", "tools"):
                need = 1000
            elif page["key"] == "privacy":
                need = 600
            elif page["key"] in ("terms", "about"):
                need = 400
            elif page["key"] == "sponsor":
                need = 300
            elif page["key"] == "gradle-jdk":
                need = 700
            else:
                need = minimums[page["kind"]]
            self.assertGreaterEqual(words, need, f"{page['key']} has only {words} words")

    def test_download_pages_use_official_hosts_only(self):
        official = ("dl.google.com", "edgedl.me.gvt1.com", "redirector.gvt1.com", "dl-ssl.google.com")
        for key in ("android-studio", "sdk-platform-tools", "android-sdk", "android-emulator", "ndk"):
            page = next(p for p in PAGES if p["key"] == key)
            doc = self.page_file(page).read_text(encoding="utf-8")
            links = re.findall(r'<a href="(https://[^"]+)"[^>]*data-dl', doc)
            self.assertGreaterEqual(len(links), 3, key)
            for link in links:
                self.assertTrue(any(f"//{h}/" in link for h in official), link)
            self.assertRegex(doc, r"[0-9a-f]{40,64}")

    def test_android_downloads_markers_preserved(self):
        studio = (self.out / "android-studio.html").read_text(encoding="utf-8")
        emu = (self.out / "android-emulator.html").read_text(encoding="utf-8")
        for doc, marker in ((studio, "studio"), (emu, "emulator")):
            self.assertIn(f"<!-- android-downloads:auto:{marker}:start -->", doc)
            self.assertIn(f"<!-- android-downloads:auto:{marker}:end -->", doc)

    def test_faq_jsonld_matches_visible_faq(self):
        for page in PAGES:
            frag = (ROOT / "en_site" / "content" / f"{page['key']}.html").read_text(encoding="utf-8") if page["kind"] != "home" else ""
            if 'class="faq-item"' not in frag:
                continue
            doc = self.page_file(page).read_text(encoding="utf-8")
            self.assertIn('"@type":"FAQPage"', doc, page["key"])

    def test_sitemap_ads_robots(self):
        root = ET.parse(self.out / "sitemap.xml").getroot()
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = {e.text for e in root.findall("s:url/s:loc", ns)}
        self.assertEqual(locs, {SITE["origin"] + p["path"] for p in PAGES})
        self.assertEqual((self.out / "ads.txt").read_text().strip(), "google.com, pub-5517858206486320, DIRECT, f08c47fec0942fa0")
        robots = (self.out / "robots.txt").read_text()
        self.assertIn("Sitemap: https://androiddevtools.com/sitemap.xml", robots)
        self.assertEqual((self.out / f"{SITE['indexnow_key']}.txt").read_text(), SITE["indexnow_key"])

    def test_assets_are_small_and_dependency_free(self):
        css = (self.out / "assets" / "site.css").stat().st_size
        js = (self.out / "assets" / "site.js").stat().st_size
        self.assertLess(css, 15 * 1024)
        self.assertLess(js, 3 * 1024)
        for page in PAGES:
            doc = self.page_file(page).read_text(encoding="utf-8")
            self.assertNotIn("jquery", doc.lower())
            self.assertNotIn("bootstrap", doc.lower())

    def test_rebuild_is_idempotent(self):
        before = {p.name: p.read_bytes() for p in self.out.glob("*.html")}
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_en_site.py"), "--site-dir", str(FIXTURES),
                        "--out", str(self.out), "--date", "2026-12-26"], check=True, capture_output=True)
        after = {p.name: p.read_bytes() for p in self.out.glob("*.html")}
        self.assertEqual(before, after)

    def test_workflow_includes_en_sync(self):
        wf = (ROOT / ".github" / "workflows" / "update-android-downloads.yml").read_text(encoding="utf-8")
        for needle in ("force_en_sync", "ref: gh-pages-en", "build_en_site.py", "HEAD:gh-pages-en",
                       "api.indexnow.org", "androiddevtools.com", "steps.sync_en.outputs.pushed"):
            self.assertIn(needle, wf)
        # every step line must be indented consistently (cheap structural sanity without a YAML parser)
        steps = [l for l in wf.splitlines() if l.startswith("      - name:")]
        self.assertGreaterEqual(len(steps), 10)
        self.assertEqual(len(steps), len(set(steps)))
        self.assertNotIn("\t", wf)


if __name__ == "__main__":
    unittest.main()
