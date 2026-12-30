#!/usr/bin/env python3
"""Build the static English site (androiddevtools.com).

Usage:
  python3 scripts/build_en_site.py --site-dir ../site --out ../site-en [--date YYYY-MM-DD]

Reads verified download data from the published Chinese site checkout (--site-dir)
and prose fragments from en_site/content/*.html, and writes a dependency-free
static site into --out.  The script is deterministic and safe to re-run: it only
rewrites generated files and never touches .git.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

from update_android_downloads import select_stable_and_preview

ROOT = Path(__file__).resolve().parents[1]
EN_DIR = ROOT / "en_site"

DISCLAIMER = (
    "AndroidDevTools is an independent developer resource and is not affiliated with, "
    "endorsed by, or sponsored by Google LLC. Android, Android Studio, and Google Play are "
    "trademarks of Google LLC. All downloads link directly to official upstream servers."
)

NAV = [
    ("SDK & Downloads", [
        ("/android-studio", "Android Studio"),
        ("/sdk-platform-tools", "SDK Platform-Tools (ADB & Fastboot)"),
        ("/android-sdk", "Android SDK & Build-Tools"),
        ("/android-emulator", "Android Emulator"),
        ("/ndk", "Android NDK"),
        ("/gradle-jdk", "Gradle & JDK"),
    ]),
    ("Guides", [
        ("/guides/agp-gradle-jdk-compatibility", "AGP / Gradle / JDK Compatibility"),
        ("/guides/adb-fastboot-cheat-sheet", "ADB & Fastboot Cheat Sheet"),
        ("/guides/ci-cd-headless-android-sdk", "Headless SDK in CI (Actions & Docker)"),
        ("/guides/android-emulator-performance", "Emulator Performance Tuning"),
        ("/guides/verify-sha256-checksums", "Verify SHA-256 Checksums"),
        ("/guides/multiple-android-studio-versions", "Multiple Android Studio Versions"),
        ("/guides/gradle-build-optimization", "Gradle Build Optimization"),
        ("/guides/ndk-abi-splits", "NDK & ABI Splits"),
    ]),
    ("Dev & Design Tools", "/tools/dev-and-design"),
    ("More", [
        ("/about", "About"),
        ("/sponsor", "Sponsor"),
        ("/privacy", "Privacy Policy"),
        ("/terms", "Terms & Disclaimer"),
        ("https://github.com/inferjay/AndroidDevTools", "GitHub"),
        ("https://www.androiddevtools.cn/", "中文版 (Chinese)"),
    ]),
]

LOGO_SVG = (
    '<svg viewBox="0 0 32 32" aria-hidden="true" focusable="false"><rect width="32" height="32" rx="8" fill="#fff"/>'
    '<path d="M12 9 5.5 16 12 23M20 9l6.5 7L20 23" fill="none" stroke="#34a853" stroke-width="3" '
    'stroke-linecap="round" stroke-linejoin="round"/><path d="M17.5 8.5 14.5 23.5" stroke="#208738" '
    'stroke-width="2.4" stroke-linecap="round"/></svg>'
)

FC_SNIPPET = (
    '<script async src="https://fundingchoicesmessages.google.com/i/pub-5517858206486320?ers=1"></script>'
    "<script>(function(){function s(){if(!window.frames['googlefcPresent']){if(document.body){"
    "var i=document.createElement('iframe');i.style='width:0;height:0;border:none;z-index:-1000;left:-1000px;top:-1000px;';"
    "i.style.display='none';i.name='googlefcPresent';document.body.appendChild(i);}else{setTimeout(s,0);}}}s();})();</script>"
)

esc = html.escape


# --------------------------------------------------------------------------- data extraction
def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_releases(block: str) -> list[dict]:
    """Parse devsite-expandable release entries from an auto-generated download block."""
    releases = []
    for m in re.finditer(r"<devsite-expandable[^>]*\bid=\"([^\"]+)\"(.*?)</devsite-expandable>", block, re.S):
        rid, body = m.group(1), m.group(2)
        head = re.search(r'<p class="expand-control"[^>]*>\s*(.*?)\s*<span>(.*?)</span>', body, re.S)
        if not head:
            continue
        title = re.sub(r"\s+", " ", strip_tags(head.group(1))).strip()
        date = strip_tags(head.group(2)).strip()
        dl = re.search(r'<div class="downloads">(.*?)</div>', body, re.S)
        if not dl:
            continue
        section = ""
        items, hashes = [], {}
        for raw in dl.group(1).splitlines():
            line = raw.strip()
            if not line:
                continue
            am = re.match(r"(.*?):\s*<a href=\"([^\"]+)\"[^>]*>([^<]+)</a>\s*\(([^)]*)\)", line)
            if am:
                items.append({"section": section, "platform": am.group(1).strip(), "href": html.unescape(am.group(2)),
                              "file": am.group(3).strip(), "size": am.group(4).strip()})
                continue
            hm = re.match(r"^([0-9a-fA-F]{64})\s+(\S+)$", line)
            if hm:
                hashes[hm.group(2)] = hm.group(1).lower()
                continue
            text = strip_tags(line).strip()
            if text and "checksum" not in text.lower():
                section = text
        if items:
            releases.append({"id": rid, "title": title, "date": date, "items": items, "hashes": hashes})
    return releases


def channel(rid: str) -> str:
    for token, name in (("canary", "Canary"), ("beta", "Beta"), ("-rc", "RC"), ("stable", "Stable")):
        if token in rid:
            return name
    return "Other"


def human_size(size: str) -> str:
    m = re.match(r"^(\d+)\s*bytes$", size)
    if m:
        n = int(m.group(1))
        return f"{n / 1024 / 1024:,.0f} MB"
    return size


def extract_block(page: str, marker: str) -> str:
    m = re.search(rf"<!-- android-downloads:auto:{marker}:start -->(.*?)<!-- android-downloads:auto:{marker}:end -->", page, re.S)
    if not m:
        raise SystemExit(f"download block '{marker}' not found")
    return m.group(1)


def parse_repo_tables(page: str) -> list[dict]:
    """Parse headings + tables from the Chinese tool pages (platform-tools, sdk, ndk)."""
    start = page.index('<div class="page-breadcrumb">')
    end = page.index("</section>", start)
    body = page[start:end]
    groups = []
    heading = ""
    pos = 0
    for m in re.finditer(r"<h([23])[^>]*>(.*?)</h\1>|<table>(.*?)</table>", body, re.S):
        if m.group(3) is None:
            heading = strip_tags(m.group(2)).strip()
            continue
        rows = []
        for r in re.findall(r"<tr>(.*?)</tr>", m.group(3), re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
            if len(tds) != 4:
                continue
            link = re.search(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', tds[1])
            if not link:
                continue
            rows.append({"platform": strip_tags(tds[0]).strip(), "href": html.unescape(link.group(1)),
                         "file": link.group(2).strip(), "size": strip_tags(tds[2]).strip(),
                         "hash": strip_tags(tds[3]).strip().lower()})
        if rows:
            groups.append({"heading": heading, "rows": rows})
    return groups


def load_data(site_dir: Path) -> dict:
    studio_page = read(site_dir / "android-studio.html")
    emu_page = read(site_dir / "android-emulator.html")
    studio = parse_releases(extract_block(studio_page, "studio"))
    emulator = parse_releases(extract_block(emu_page, "emulator"))
    if not studio or not emulator:
        raise SystemExit("could not parse studio/emulator releases")
    pt = parse_repo_tables(read(site_dir / "sdk-platform-tools.html"))
    sdk = parse_repo_tables(read(site_dir / "android-sdk.html"))
    ndk = parse_repo_tables(read(site_dir / "ndk.html"))
    if not pt or not sdk or not ndk:
        raise SystemExit("could not parse tool tables")
    return {"studio": studio, "emulator": emulator, "platform_tools": pt, "sdk": sdk, "ndk": ndk}


# --------------------------------------------------------------------------- rendering helpers
def badge(ch: str) -> str:
    cls = {"Canary": " can", "Beta": " beta", "RC": " beta"}.get(ch, "")
    return f'<span class="badge{cls}">{esc(ch)}</span>'


def render_table(rows: list[dict], hash_label: str) -> str:
    out = ['<div class="table-wrap"><table><thead><tr><th>Platform</th><th>File</th><th>Size</th>'
           f"<th>{esc(hash_label)}</th></tr></thead><tbody>"]
    for r in rows:
        out.append(
            f'<tr><td>{esc(r["platform"])}</td><td class="file"><a href="{esc(r["href"])}" rel="noopener" data-dl>{esc(r["file"])}</a></td>'
            f'<td>{esc(r["size"])}</td><td class="hash">{esc(r.get("hash", "") or "-")}</td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def release_rows(rel: dict) -> list[dict]:
    rows = []
    for it in rel["items"]:
        rows.append({"platform": it["platform"], "href": it["href"], "file": it["file"],
                     "size": human_size(it["size"]), "hash": rel["hashes"].get(it["file"], "")})
    return rows


def render_release(rel: dict, opened: bool) -> str:
    ch = channel(rel["id"])
    sections: dict[str, list[dict]] = {}
    for it, row in zip(rel["items"], release_rows(rel)):
        sections.setdefault(it["section"] or "Downloads", []).append(row)
    inner = []
    for name, rows in sections.items():
        if len(sections) > 1:
            inner.append(f"<h4>{esc(name)}</h4>")
        inner.append(render_table(rows, "SHA-256"))
    title = re.sub(rf"\s+{re.escape(ch)}$", "", rel["title"], flags=re.I)
    return (f'<details class="release"{" open" if opened else ""}><summary>{esc(title)}{badge(ch)}'
            f'<span class="date">{esc(rel["date"])}</span></summary><div class="inner">{"".join(inner)}</div></details>')


def pick_releases(releases: list[dict], earlier_stable: int) -> list[tuple[str, dict, bool]]:
    picked, seen = [], set()
    first_stable = next((r for r in releases if channel(r["id"]) == "Stable"), None)
    if first_stable:
        picked.append(("Latest stable", first_stable, True))
        seen.add(first_stable["id"])
    for label, chans in (("Latest release candidate / beta", {"RC", "Beta"}), ("Latest Canary", {"Canary"})):
        rel = next((r for r in releases if channel(r["id"]) in chans), None)
        if rel and rel["id"] not in seen:
            picked.append((label, rel, False))
            seen.add(rel["id"])
    n = 0
    for r in releases:
        if r["id"] in seen or channel(r["id"]) != "Stable":
            continue
        picked.append(("Earlier stable releases", r, False))
        seen.add(r["id"])
        n += 1
        if n >= earlier_stable:
            break
    return picked


def render_release_block(releases: list[dict], marker: str, earlier: int) -> str:
    out = [f"<!-- android-downloads:auto:{marker}:start -->"]
    last = None
    for label, rel, opened in pick_releases(releases, earlier):
        if label != last:
            out.append(f"<h3>{esc(label)}</h3>")
            last = label
        out.append(render_release(rel, opened))
    out.append(f"<!-- android-downloads:auto:{marker}:end -->")
    return "\n".join(out)


def render_platform_tools(groups: list[dict]) -> str:
    g = groups[0]
    ver = re.search(r"r\d+\.\d+\.\d+", g["heading"])
    head = f"Platform-Tools {ver.group(0)}" if ver else "Platform-Tools"
    return f"<h2>Download {esc(head)}</h2>" + render_table(g["rows"], "SHA-1")


def render_sdk(groups: list[dict]) -> str:
    out = []
    first = groups[0]
    ver = re.search(r"(\d+\.\d+)", first["heading"])
    out.append(f"<h2>Command-line Tools {esc(ver.group(1)) if ver else ''}</h2>")
    out.append(render_table(first["rows"], "SHA-1"))
    out.append("<h2>Recent stable Build-Tools</h2>")
    for g in groups[1:]:
        out.append(f"<h3>{esc(g['heading'])}</h3>")
        out.append(render_table(g["rows"], "SHA-1"))
    return "\n".join(out)


def render_ndk(groups: list[dict]) -> str:
    out = ["<h2>Stable NDK releases</h2>"]
    for g in groups:
        h = g["heading"].replace("（", " (").replace("）", ")")
        out.append(f"<h3>{esc(h)}</h3>")
        out.append(render_table(g["rows"], "SHA-1"))
    return "\n".join(out)


# --------------------------------------------------------------------------- page assembly
def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", strip_tags(text).lower()).strip("-")
    return s or "section"


def add_heading_ids(body: str) -> tuple[str, list[tuple[str, str]]]:
    used: set[str] = set()
    toc: list[tuple[str, str]] = []

    def repl(m: re.Match) -> str:
        level, attrs, inner = m.group(1), m.group(2), m.group(3)
        if "id=" in attrs:
            return m.group(0)
        slug = slugify(inner)
        base, i = slug, 2
        while slug in used:
            slug, i = f"{base}-{i}", i + 1
        used.add(slug)
        if level == "2":
            toc.append((slug, strip_tags(inner).strip()))
        return f'<h{level}{attrs} id="{slug}">{inner}</h{level}>'

    return re.sub(r"<h([23])([^>]*)>(.*?)</h\1>", repl, body, flags=re.S), toc


def externalize_links(body: str) -> str:
    def repl(m: re.Match) -> str:
        tag = m.group(0)
        if re.search(r'href="https?://', tag) and "rel=" not in tag:
            return tag[:-1] + ' rel="noopener">'
        return tag

    return re.sub(r"<a [^>]*>", repl, body)


def faq_items(body: str) -> list[tuple[str, str]]:
    items = []
    for m in re.finditer(r'<div class="faq-item">\s*<h3[^>]*>(.*?)</h3>\s*<p>(.*?)</p>\s*</div>', body, re.S):
        items.append((re.sub(r"\s+", " ", strip_tags(m.group(1))).strip(), re.sub(r"\s+", " ", strip_tags(m.group(2))).strip()))
    return items


def jsonld(obj: dict) -> str:
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def render_nav(current: str) -> str:
    parts = []
    for i, entry in enumerate(NAV):
        label, target = entry
        if isinstance(target, str):
            cur = ' aria-current="page"' if target == current else ""
            parts.append(f'<div class="item"><a class="top" href="{target}"{cur}>{esc(label)}</a></div>')
            continue
        links = []
        for href, text in target:
            if href.startswith("http"):
                links.append(f'<a href="{esc(href)}" rel="noopener">{esc(text)}</a>')
            else:
                cur = ' aria-current="page"' if href == current else ""
                links.append(f'<a href="{href}"{cur}>{esc(text)}</a>')
        parts.append(
            f'<div class="item"><button class="top dd" type="button" aria-expanded="false" aria-controls="m{i}">{esc(label)}</button>'
            f'<div class="menu" id="m{i}">{"".join(links)}</div></div>')
    return "".join(parts)


def render_footer() -> str:
    def col(title: str, links: list[tuple[str, str]]) -> str:
        li = "".join(f'<li><a href="{esc(h)}"{" rel=noopener" if h.startswith("http") else ""}>{esc(t)}</a></li>' for h, t in links)
        return f"<div><h4>{esc(title)}</h4><ul>{li}</ul></div>"

    return (
        '<footer class="site"><div class="fgrid">'
        + col("Downloads", NAV[0][1])
        + col("Guides", NAV[1][1][:6])
        + col("Site", [("/about", "About"), ("/tools/dev-and-design", "Dev & Design Tools"), ("/sponsor", "Sponsor"), ("/privacy", "Privacy Policy"), ("/terms", "Terms & Disclaimer")])
        + col("Elsewhere", [("https://github.com/inferjay/AndroidDevTools", "GitHub"), ("https://www.androiddevtools.cn/", "中文版 (Chinese)")])
        + f'</div><p class="disc">{esc(DISCLAIMER)}</p><p class="disc" style="border:0;margin-top:6px;padding-top:0">&copy; {dt.date.today().year} AndroidDevTools. Original text and layout, all rights reserved.</p></footer>'
    )


def head_html(site: dict, page: dict, css_v: str, extra_ld: list[str], ga4: str) -> str:
    origin = site["origin"]
    canon = origin + (page["path"] if page["path"] != "/" else "/")
    alt = ""
    if page.get("cn"):
        alt = (f'<link rel="alternate" hreflang="en" href="{canon}">'
               f'<link rel="alternate" hreflang="zh-CN" href="{esc(page["cn"])}">'
               f'<link rel="alternate" hreflang="x-default" href="{canon}">')
    ga = ""
    if ga4:
        ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(ga4)}"></script>'
              f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{esc(ga4)}');</script>")
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(page['title'])}</title><meta name=\"description\" content=\"{esc(page['description'])}\">"
        f'<link rel="canonical" href="{canon}">{alt}'
        '<meta name="robots" content="index,follow,max-image-preview:large"><meta name="theme-color" content="#34a853">'
        f'<meta property="og:type" content="{"website" if page["kind"] == "home" else "article"}"><meta property="og:site_name" content="AndroidDevTools">'
        f'<meta property="og:title" content="{esc(page["title"])}"><meta property="og:description" content="{esc(page["description"])}">'
        f'<meta property="og:url" content="{canon}"><meta name="twitter:card" content="summary">'
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="32x32">'
        f'<link rel="stylesheet" href="/assets/site.css?v={css_v}">'
        + "".join(extra_ld)
        + f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={site["adsense_client"]}" crossorigin="anonymous"></script>'
        + FC_SNIPPET + ga + "</head>"
    )


def page_shell(site: dict, page: dict, main_html: str, css_v: str, ga4: str, extra_ld: list[str]) -> str:
    return (
        head_html(site, page, css_v, extra_ld, ga4)
        + '<body><a class="skip" href="#main">Skip to content</a><header class="site"><div class="bar">'
        f'<a class="brand" href="/" aria-label="AndroidDevTools home">{LOGO_SVG}<span>AndroidDevTools</span></a>'
        '<button class="burger" type="button" aria-expanded="false" aria-controls="mainnav">Menu</button>'
        f'<nav class="main" id="mainnav" aria-label="Main">{render_nav(page["path"])}</nav></div></header>'
        f'<main id="main">{main_html}</main>{render_footer()}<script src="/assets/site.js" defer></script></body></html>'
    )


def breadcrumb_ld(site: dict, page: dict) -> str:
    items = [{"@type": "ListItem", "position": 1, "name": "AndroidDevTools", "item": site["origin"] + "/"}]
    if page["path"] != "/":
        items.append({"@type": "ListItem", "position": 2, "name": page.get("crumb", page["h1"]), "item": site["origin"] + page["path"]})
    return jsonld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items})


def render_content_page(site: dict, page: dict, data: dict, css_v: str, ga4: str) -> str:
    frag_path = EN_DIR / "content" / f"{page['key']}.html"
    if not frag_path.exists():
        raise SystemExit(f"missing content fragment: {frag_path}")
    body = read(frag_path)
    token = "{{DOWNLOADS}}"
    key = page["key"]
    if key == "android-studio":
        dl = render_release_block(data["studio"], "studio", 9)
    elif key == "android-emulator":
        dl = render_release_block(data["emulator"], "emulator", 5)
    elif key == "sdk-platform-tools":
        dl = render_platform_tools(data["platform_tools"])
    elif key == "android-sdk":
        dl = render_sdk(data["sdk"])
    elif key == "ndk":
        dl = render_ndk(data["ndk"])
    else:
        dl = None
    if dl is not None:
        if token not in body:
            raise SystemExit(f"{frag_path} must contain {token}")
        body = body.replace(token, dl)
    elif token in body:
        raise SystemExit(f"{frag_path} must not contain {token}")
    faq = faq_items(body)
    body, toc = add_heading_ids(body)
    body = externalize_links(body)
    toc_html = ""
    if len(toc) >= 4 and page["kind"] == "article":
        toc_html = ('<nav class="toc" aria-label="On this page"><strong>On this page</strong><ol>'
                    + "".join(f'<li><a href="#{s}">{esc(t)}</a></li>' for s, t in toc if t.lower() != "faq") + "</ol></nav>")
    crumb = ""
    if page["path"] != "/":
        crumb = f'<div class="crumb"><a href="/">Home</a> &rsaquo; {esc(page.get("crumb", page["h1"]))}</div>'
    main = f'{crumb}<h1>{esc(page["h1"])}</h1><p class="lead">{esc(page["lead"])}</p>'
    if page["kind"] == "download":
        main += '<p class="date" style="margin:0 0 14px">Download versions are drawn from the published AndroidDevTools archive.</p>'
    main += toc_html + body
    ld = [breadcrumb_ld(site, page)]
    if faq:
        ld.append(jsonld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}))
    if page["kind"] in ("article", "download") and page.get("group") in ("guides", "tools", "downloads"):
        ld.append(jsonld({"@context": "https://schema.org", "@type": "TechArticle", "headline": page["h1"],
                          "description": page["description"], "datePublished": "2026-12-26",
                          "author": {"@type": "Organization", "name": "AndroidDevTools"},
                          "publisher": {"@type": "Organization", "name": "AndroidDevTools", "url": site["origin"] + "/"},
                          "mainEntityOfPage": site["origin"] + page["path"]}))
    return page_shell(site, page, main, css_v, ga4, ld)


def home_release_labels(releases: list[dict], product: str) -> tuple[str, ...]:
    """Match the Chinese homepage's two selected releases, shown Stable first."""
    selected = select_stable_and_preview(releases, lambda r: channel(r["id"]) == "Stable")
    selected.sort(key=lambda r: channel(r["id"]) != "Stable")
    labels = []
    for release in selected:
        ch = channel(release["id"])
        title = release["title"].removeprefix(f"Android {product} ")
        if ch == "Stable":
            title = re.sub(r"\s+Stable$", "", title, flags=re.I)
            if product == "Emulator":
                title = title.strip("()")
        elif product == "Emulator":
            title = re.sub(r"^\(([\d.]+)\)", r"\1", title)
        labels.append(f"{'Stable' if ch == 'Stable' else 'Preview' if ch != 'Other' else 'Other'}: {title}")
    return tuple(labels)


def latest_labels(data: dict) -> dict:
    pt = re.search(r"r\d+\.\d+\.\d+", data["platform_tools"][0]["heading"])
    cl = re.search(r"(\d+\.\d+)", data["sdk"][0]["heading"])
    nd = re.search(r"r\d+[a-z]?", data["ndk"][0]["heading"])
    return {
        "studio": home_release_labels(data["studio"], "Studio"),
        "pt": pt.group(0) if pt else "latest",
        "cl": cl.group(1) if cl else "latest",
        "emu": home_release_labels(data["emulator"], "Emulator"),
        "ndk": nd.group(0) if nd else "latest",
    }


def render_home(site: dict, page: dict, data: dict, css_v: str, ga4: str) -> str:
    lab = latest_labels(data)
    cards = [
        ("/android-studio", "Android Studio", "Installers for Windows, macOS, Linux and ChromeOS with SHA-256 checksums.", lab["studio"]),
        ("/sdk-platform-tools", "SDK Platform-Tools", "adb and fastboot, plus PATH setup for every operating system.", f"Latest: {lab['pt']}"),
        ("/android-sdk", "Android SDK & Build-Tools", "Command-line Tools and Build-Tools for IDE-free and CI setups.", f"Command-line Tools {lab['cl']}"),
        ("/android-emulator", "Android Emulator", "Standalone emulator builds, update steps and launch flags.", lab["emu"]),
        ("/ndk", "Android NDK", "Latest stable build of each recent NDK major version.", f"Newest: {lab['ndk']}"),
        ("/gradle-jdk", "Gradle & JDK", "Where to get them and how to wire them into Android builds.", "Setup guide"),
    ]
    guides = [
        ("/guides/agp-gradle-jdk-compatibility", "AGP / Gradle / JDK compatibility", "Make the three version numbers agree and upgrade in the right order."),
        ("/guides/adb-fastboot-cheat-sheet", "ADB & Fastboot cheat sheet", "Commands grouped by the problem you are solving."),
        ("/guides/ci-cd-headless-android-sdk", "Headless SDK for CI", "GitHub Actions and Docker without Android Studio."),
        ("/guides/android-emulator-performance", "Emulator performance", "WHPX, KVM, Apple Silicon, GPU modes and snapshots."),
        ("/guides/verify-sha256-checksums", "Verify checksums", "PowerShell, cmd, macOS and Linux, plus CI scripts."),
        ("/guides/multiple-android-studio-versions", "Multiple Studio versions", "Run Stable and Canary side by side safely."),
        ("/guides/gradle-build-optimization", "Gradle build optimization", "Memory, caching and diagnostics that actually help."),
        ("/guides/ndk-abi-splits", "NDK & ABI splits", "Smaller native libraries and 16 KB page size alignment."),
    ]
    def versions(value: str | tuple[str, ...]) -> str:
        labels = value if isinstance(value, tuple) else (value,)
        return '<div class="versions">' + '<br>'.join(f'<span class="ver">{esc(label)}</span>' for label in labels) + '</div>'
    c1 = "".join(f'<a class="card" href="{h}"><h3>{esc(t)}</h3><p>{esc(d)}</p>{versions(v)}</a>' for h, t, d, v in cards)
    c2 = "".join(f'<a class="card" href="{h}"><h3>{esc(t)}</h3><p>{esc(d)}</p></a>' for h, t, d in guides)
    main = (
        f'<section class="hero"><h1>{esc(page["h1"])}</h1><p class="lead">{esc(page["lead"])}</p>'
        '<div class="cta"><a class="btn" href="/android-studio">Download Android Studio</a>'
        '<a class="btn alt" href="/sdk-platform-tools">Get ADB &amp; Fastboot</a>'
        '<a class="btn alt" href="/guides/agp-gradle-jdk-compatibility">Fix a Gradle / JDK error</a></div>'
        '<div class="trust"><span>Links go straight to Google&#39;s servers</span><span>Checksums shown with every file</span>'
        '<span>Versions from the published archive</span><span>Independent, not affiliated with Google</span></div></section>'
        f"<h2>Official downloads</h2><div class=\"grid\">{c1}</div>"
        "<h2>Start with the problem you have</h2>"
        "<p><strong>Setting up a new machine.</strong> Install <a href=\"/android-studio\">Android Studio</a>, confirm the JDK and Gradle story in "
        "<a href=\"/gradle-jdk\">Gradle &amp; JDK</a>, then add <a href=\"/sdk-platform-tools\">Platform-Tools</a> to your PATH so <code>adb</code> works from any terminal.</p>"
        "<p><strong>A build that suddenly fails.</strong> Nine times out of ten the Android Gradle Plugin, Gradle and JDK disagree. "
        "Read the <a href=\"/guides/agp-gradle-jdk-compatibility\">compatibility guide</a> and then the <a href=\"/guides/gradle-build-optimization\">build optimization guide</a> if memory is the real culprit.</p>"
        "<p><strong>A device that will not connect.</strong> The <a href=\"/guides/adb-fastboot-cheat-sheet\">ADB cheat sheet</a> walks through unauthorized, offline and port 5037 problems.</p>"
        "<p><strong>Continuous integration.</strong> The <a href=\"/guides/ci-cd-headless-android-sdk\">headless SDK guide</a> shows how to install only what a runner needs, cache it, and run emulator tests with KVM.</p>"
        f"<h2>Practical guides</h2><div class=\"grid\">{c2}</div>"
        "<h2>Why this site exists</h2>"
        "<p>Official Android downloads are scattered across several pages, and the right version depends on the other tools you use. "
        "AndroidDevTools collects the direct links in one place, keeps checksums next to them, and explains the setup steps that usually go wrong. "
        "Nothing is mirrored: every download is served by its publisher. Read more <a href=\"/about\">about the project</a> and its "
        "<a href=\"/terms\">terms</a>, or browse <a href=\"/tools/dev-and-design\">tools worth adding to your workflow</a>.</p>"
        "<p>Prefer Chinese? A <a href=\"https://www.androiddevtools.cn/\" rel=\"noopener\">Chinese edition</a> with mirror guidance for mainland China is available.</p>"
    )
    ld = [jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": "AndroidDevTools", "url": site["origin"] + "/",
                  "description": page["description"], "inLanguage": "en"})]
    return page_shell(site, page, main, css_v, ga4, ld)


# --------------------------------------------------------------------------- misc files
def favicon_ico() -> bytes:
    import struct
    import zlib

    size = 32
    green, white = (52, 168, 83, 255), (255, 255, 255, 255)
    px = [[(0, 0, 0, 0)] * size for _ in range(size)]
    r = 7
    for y in range(size):
        for x in range(size):
            inside = True
            for cx, cy in ((r, r), (size - 1 - r, r), (r, size - 1 - r), (size - 1 - r, size - 1 - r)):
                if (x < r and cx == r or x > size - 1 - r and cx == size - 1 - r) and (y < r and cy == r or y > size - 1 - r and cy == size - 1 - r):
                    if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
                        inside = False
            if inside:
                px[y][x] = green

    def line(x0, y0, x1, y1, w=2):
        steps = max(abs(x1 - x0), abs(y1 - y0)) * 2
        for i in range(steps + 1):
            x = x0 + (x1 - x0) * i / steps
            y = y0 + (y1 - y0) * i / steps
            for dx in range(-w + 1, w + 1):
                for dy in range(-w + 1, w + 1):
                    xx, yy = int(round(x)) + dx, int(round(y)) + dy
                    if 0 <= xx < size and 0 <= yy < size:
                        px[yy][xx] = white

    line(12, 9, 5, 16)
    line(5, 16, 12, 23)
    line(20, 9, 27, 16)
    line(27, 16, 20, 23)
    raw = b"".join(b"\x00" + b"".join(bytes(p) for p in row) for row in px)

    def chunk(tag: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    header = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(png), 22)
    return header + png


FAVICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#34a853"/>'
               '<path d="M12 9 5.5 16 12 23M20 9l6.5 7L20 23" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
               '<path d="M17.5 8.5 14.5 23.5" stroke="#fff" stroke-width="2.4" stroke-linecap="round" opacity=".85"/></svg>')

HEADERS = """/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: SAMEORIGIN
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()

/assets/*
  Cache-Control: public, max-age=3600

/favicon.*
  Cache-Control: public, max-age=604800

https://androiddevtools-com.pages.dev/*
  X-Robots-Tag: noindex
"""


def render_404(site: dict, css_v: str, ga4: str) -> str:
    page = {"path": "/404", "kind": "article", "title": "Page not found | AndroidDevTools", "description": "The page you requested could not be found.",
            "h1": "Page not found", "lead": "That page does not exist or has moved."}
    main = ('<h1>Page not found</h1><p class="lead">That page does not exist or has moved. Try one of these:</p>'
            '<ul><li><a href="/">Home</a></li><li><a href="/android-studio">Android Studio downloads</a></li>'
            '<li><a href="/sdk-platform-tools">SDK Platform-Tools (ADB)</a></li><li><a href="/guides/agp-gradle-jdk-compatibility">AGP / Gradle / JDK compatibility</a></li></ul>')
    html_ = page_shell(site, page, main, css_v, ga4, [])
    return html_.replace('<meta name="robots" content="index,follow,max-image-preview:large">', '<meta name="robots" content="noindex">')


def render_llms(site: dict, pages: list[dict]) -> str:
    lines = ["# AndroidDevTools", "",
             "> Independent English reference for official Android developer tool downloads (Android Studio, SDK Platform-Tools, Command-line Tools, Emulator, NDK) with checksums, plus original guides on Gradle, JDK, ADB, CI and debugging. All download links point to Google's official servers. Not affiliated with Google LLC.", ""]
    groups = {"downloads": "Downloads", "guides": "Guides", "tools": "Tools", "more": "About"}
    for g, title in groups.items():
        sel = [p for p in pages if p.get("group") == g]
        if not sel:
            continue
        lines.append(f"## {title}")
        for p in sel:
            lines.append(f"- [{p['h1']}]({site['origin']}{p['path']}): {p['description']}")
        lines.append("")
    lines.append("## Chinese edition")
    lines.append("- [AndroidDevTools 中文站](https://www.androiddevtools.cn/)")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--date", help="Deprecated compatibility option; build dates do not imply content changes.")
    ap.add_argument("--ga4-id", default=None)
    args = ap.parse_args()

    meta = json.loads(read(EN_DIR / "pages.json"))
    site, pages = meta["site"], meta["pages"]
    ga4 = args.ga4_id if args.ga4_id is not None else site.get("ga4_id", "")
    data = load_data(args.site_dir)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    for child in out.iterdir():  # clean generated output, keep VCS metadata
        if child.name == ".git":
            continue
        shutil.rmtree(child) if child.is_dir() else child.unlink()

    assets = out / "assets"
    assets.mkdir()
    for name in ("site.css", "site.js"):
        shutil.copy2(EN_DIR / "assets" / name, assets / name)
    import hashlib
    css_v = hashlib.sha1((EN_DIR / "assets" / "site.css").read_bytes()).hexdigest()[:8]

    for page in pages:
        if page["kind"] == "home":
            doc = render_home(site, page, data, css_v, ga4)
            target = out / "index.html"
        else:
            doc = render_content_page(site, page, data, css_v, ga4)
            rel = page["path"].strip("/")
            target = out / f"{rel}.html"
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(doc, encoding="utf-8")

    (out / "404.html").write_text(render_404(site, css_v, ga4), encoding="utf-8")
    (out / "ads.txt").write_text(f"google.com, {site['adsense_client'].replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {site['origin']}/sitemap.xml\n", encoding="utf-8")
    urls = "".join(
        f"<url><loc>{site['origin']}{p['path']}</loc></url>" for p in pages)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>\n", encoding="utf-8")
    (out / "llms.txt").write_text(render_llms(site, pages), encoding="utf-8")
    (out / "_headers").write_text(HEADERS, encoding="utf-8")
    (out / "favicon.svg").write_text(FAVICON_SVG, encoding="utf-8")
    (out / "favicon.ico").write_bytes(favicon_ico())
    key = site.get("indexnow_key")
    if key:
        (out / f"{key}.txt").write_text(key, encoding="utf-8")
    print(f"built {len(pages)} pages into {out}")


if __name__ == "__main__":
    sys.exit(main())
