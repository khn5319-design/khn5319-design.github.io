#!/usr/bin/env python3
"""오늘의 부동산·청약 노트 정적 사이트 빌더.

content/posts.json + content/<slug>.html -> index.html, posts/*.html, sitemap.xml, feed.xml
실행: python3 build.py
"""
import html
import json
import pathlib
import re
import shutil
from datetime import datetime, timezone, timedelta

ROOT = pathlib.Path(__file__).parent
CONTENT = ROOT / "content"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
POSTS = json.loads((CONTENT / "posts.json").read_text(encoding="utf-8"))
KST = timezone(timedelta(hours=9))

SITE = CONFIG["site_name"]
TAGLINE = CONFIG["tagline"]
BASE = CONFIG["base_url"].rstrip("/")


def head(title, desc, canonical=None, extra_head=""):
    canonical_tag = f'\n<link rel="canonical" href="{canonical}">' if canonical else ""
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="naver-site-verification" content="5f724c91323ea11aaa43d6446712a82b91f2fb54" />
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{html.escape(SITE)}">
<link rel="stylesheet" href="/assets/style.css">
<link rel="alternate" type="application/rss+xml" title="{html.escape(SITE)}" href="/feed.xml">{canonical_tag}
{extra_head}
</head>
<body>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">
      <span class="brand-mark">🏠</span>
      <span class="brand-text">{html.escape(SITE)}</span>
    </a>
    <nav class="site-nav">
      <a href="/about.html">소개</a>
      <a href="/feed.xml">RSS</a>
    </nav>
  </div>
</header>
<main class="wrap">
"""


FOOT = f"""</main>
<footer class="site-footer">
  <div class="wrap">
    <p><strong>{html.escape(SITE)}</strong> — 부동산 정보는 참고용이며, 투자 판단과 그 결과의 책임은 본인에게 있습니다.</p>
    <p class="foot-meta">© {datetime.now(KST).year} {html.escape(CONFIG['author'])} · 모든 가격은 국토교통부 실거래가 기준입니다.</p>
  </div>
</footer>
</body>
</html>
"""


def fmt_date(s):
    d = datetime.strptime(s, "%Y-%m-%d")
    return f"{d.year}년 {d.month}월 {d.day}일"


def tag_links(tags):
    return "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in tags)


def faq_html(faq):
    if not faq:
        return ""
    rows = "".join(
        f'<div class="faq-item"><h3 class="faq-q">{html.escape(q)}</h3><p>{html.escape(a)}</p></div>'
        for q, a in faq
    )
    return f'<section class="faq"><h2>자주 묻는 질문</h2>{rows}</section>'


def ld_json(post, url):
    data = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": post["title"],
        "description": post["summary"],
        "datePublished": post["date"],
        "dateModified": post.get("updated", post["date"]),
        "inLanguage": "ko",
        "author": {"@type": "Person", "name": CONFIG["author"]},
        "publisher": {"@type": "Organization", "name": SITE},
        "mainEntityOfPage": url,
        "image": [f"{BASE}{post['image']}"] if post.get("image") else [],
        "keywords": ", ".join(post.get("tags", [])),
    }
    if post.get("faq"):
        data["mainEntity"] = [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in post["faq"]
        ]
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


def build_index(posts):
    cards = []
    for p in posts:
        if p.get("image"):
            thumb = f'<div class="card-thumb"><img src="{p["image"]}" alt="{html.escape(p["title"])}" loading="lazy"></div>'
        else:
            short = p.get("short") or p["title"].split(" — ")[0].split(",")[0].split("?")[0]
            thumb = f'<div class="card-thumb noimg"><span>{html.escape(short)}</span></div>'
        cards.append(f"""  <a class="card" href="/posts/{p['slug']}.html">
    {thumb}
    <div class="card-body">
      <time datetime="{p['date']}">{fmt_date(p['date'])}</time>
      <h2>{html.escape(p['title'])}</h2>
      <p>{html.escape(p['summary'])}</p>
      <div class="tags">{tag_links(p.get('tags', [])[:3])}</div>
    </div>
  </a>""")
    body = f"""<section class="intro">
  <h1>{html.escape(SITE)}</h1>
  <p>{html.escape(TAGLINE)}</p>
</section>
<section class="post-list">
{chr(10).join(cards) or '  <p class="empty">아직 올린 글이 없습니다.</p>'}
</section>
"""
    return head(f"{SITE}", TAGLINE, f"{BASE}/") + body + FOOT


def build_post(post, prev_post, next_post):
    frag = (CONTENT / f"{post['slug']}.html").read_text(encoding="utf-8")
    url = f"{BASE}/posts/{post['slug']}.html"
    nav = []
    if next_post:
        nav.append(f'<a class="pager-next" href="/posts/{next_post["slug"]}.html"><span>다음 글</span>{html.escape(next_post["title"])}</a>')
    if prev_post:
        nav.append(f'<a class="pager-prev" href="/posts/{prev_post["slug"]}.html"><span>이전 글</span>{html.escape(prev_post["title"])}</a>')
    nav_html = f'<nav class="pager">{"".join(nav)}</nav>' if nav else ""
    body = f"""<article class="post">
  <header class="post-head">
    <h1>{html.escape(post['title'])}</h1>
    <p class="post-meta"><time datetime="{post['date']}">{fmt_date(post['date'])}</time><span class="dot">·</span>{html.escape(CONFIG['author'])}</p>
    <div class="tags">{tag_links(post.get('tags', []))}</div>
  </header>
{frag}
{faq_html(post.get('faq'))}
  <p class="disclaimer">※ 이 글은 정보 정리이며 매수·매도를 권하는 글이 아닙니다. 판단과 그 결과의 책임은 본인에게 있습니다.</p>
</article>
{nav_html}
"""
    return head(post["title"], post["summary"], url, ld_json(post, url)) + body + FOOT


def build_about():
    body = f"""<article class="post about">
  <h1>소개</h1>
  <p>안녕하세요, <strong>{html.escape(CONFIG['author'])}</strong>입니다.</p>
  <p>{html.escape(TAGLINE)}</p>
  <p>매주 발표되는 한국부동산원 주간 동향, 국토교통부 실거래 신고분, 청약 공고를 직접 확인하고 숫자로 정리합니다. 결론은 짧게, 근거는 앞에 둡니다.</p>
  <h2>이 블로그의 원칙</h2>
  <ul>
    <li>모든 수치는 출처와 기준 시점을 함께 적습니다.</li>
    <li>매수·매도를 권하지 않습니다. 판단과 책임은 본인에게 있습니다.</li>
    <li>보도사진은 쓰지 않고, 공식 자료와 직접 만든 도표만 사용합니다.</li>
  </ul>
  <h2>문의</h2>
  <p>받은편지함으로 연락 주시면 확인 후 답변드립니다.</p>
</article>
"""
    return head("소개", TAGLINE, f"{BASE}/about.html") + body + FOOT


def build_sitemap(posts):
    newest = max((p.get("updated", p["date"]) for p in posts), default=None)
    urls = [(f"{BASE}/", newest), (f"{BASE}/about.html", newest)] + [
        (f"{BASE}/posts/{p['slug']}.html", p.get("updated", p["date"])) for p in posts
    ]
    items = "".join(
        f"<url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>"
        for u, d in urls
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>'


def build_feed(posts):
    def item(p):
        url = f"{BASE}/posts/{p['slug']}.html"
        d = datetime.strptime(p["date"], "%Y-%m-%d").replace(tzinfo=KST).astimezone(timezone.utc)
        return f"""<item>
<title>{html.escape(p['title'])}</title>
<link>{url}</link>
<guid>{url}</guid>
<pubDate>{d.strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate>
<description>{html.escape(p['summary'])}</description>
</item>"""
    items = "".join(item(p) for p in posts[:20])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<title>{html.escape(SITE)}</title>
<link>{BASE}/</link>
<description>{html.escape(TAGLINE)}</description>
<language>ko</language>
{items}
</channel></rss>"""


def main():
    posts = sorted([p for p in POSTS if not p.get("draft")], key=lambda p: p["date"], reverse=True)
    (ROOT / "index.html").write_text(build_index(posts), encoding="utf-8")
    (ROOT / "about.html").write_text(build_about(), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(build_sitemap(posts), encoding="utf-8")
    (ROOT / "feed.xml").write_text(build_feed(posts), encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    out = ROOT / "posts"
    out.mkdir(exist_ok=True)
    for i, p in enumerate(posts):
        prev_post = posts[i + 1] if i + 1 < len(posts) else None
        next_post = posts[i - 1] if i > 0 else None
        (out / f"{p['slug']}.html").write_text(build_post(p, prev_post, next_post), encoding="utf-8")
    print(f"built {len(posts)} post(s)")


if __name__ == "__main__":
    main()
