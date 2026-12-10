#!/usr/bin/env python3
"""오늘의 부동산·청약 노트 정적 사이트 빌더.

content/posts.json + content/<slug>.html -> index.html, posts/*.html, sitemap.xml, feed.xml
실행: python3 build.py
"""
import hashlib
import html
import json
import math
import pathlib
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import quote

ROOT = pathlib.Path(__file__).parent
CONTENT = ROOT / "content"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
POSTS = json.loads((CONTENT / "posts.json").read_text(encoding="utf-8"))
KST = timezone(timedelta(hours=9))

SITE = CONFIG["site_name"]
TAGLINE = CONFIG["tagline"]
BASE = CONFIG["base_url"].rstrip("/")
AUTHOR = CONFIG["author"]
# 스타일시트 캐시 무효화용 콘텐츠 해시
CSS_VERSION = hashlib.sha1((ROOT / "assets" / "style.css").read_bytes()).hexdigest()[:8]

# Google Analytics 4 측정 ID (config.json의 ga_measurement_id, 비어 있으면 스니펫을 넣지 않는다)
GA_MEASUREMENT_ID = (CONFIG.get("ga_measurement_id") or "").strip()
GA_SNIPPET = (
    f'''<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA_MEASUREMENT_ID}');
</script>'''
    if GA_MEASUREMENT_ID
    else ""
)

# 읽기 속도: 한국어 산문 기준 분당 약 500자(공백 제외)
READ_CHARS_PER_MIN = 500


def head(title, desc, canonical=None, extra_head="", page_class="", progress=False):
    canonical_tag = f'\n<link rel="canonical" href="{canonical}">' if canonical else ""
    progress_bar = (
        '<div class="progress" aria-hidden="true"><span class="progress-bar" id="readProgress"></span></div>\n'
        if progress
        else ""
    )
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="naver-site-verification" content="5f724c91323ea11aaa43d6446712a82b91f2fb54" />
{GA_SNIPPET}
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{html.escape(SITE)}">
<link rel="stylesheet" href="/assets/style.css?v={CSS_VERSION}">
<link rel="alternate" type="application/rss+xml" title="{html.escape(SITE)}" href="/feed.xml">{canonical_tag}
{extra_head}
<script>document.documentElement.classList.add("js");</script>
</head>
<body class="{page_class}">
{progress_bar}<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">
      <span class="brand-mark" aria-hidden="true">부</span>
      <span class="brand-text">{html.escape(SITE)}</span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="/about.html">소개</a>
      <a href="/feed.xml">RSS</a>
    </nav>
  </div>
</header>
<main class="site-main">
"""


def foot(script=""):
    tail = f"\n{script}" if script else ""
    return f"""</main>
<footer class="site-footer">
  <div class="wrap foot-inner">
    <div class="foot-brand">
      <a class="brand" href="/">
        <span class="brand-mark" aria-hidden="true">부</span>
        <span class="brand-text">{html.escape(SITE)}</span>
      </a>
      <p class="foot-note">부동산 정보는 참고용이며, 투자 판단과 그 결과의 책임은 본인에게 있습니다.</p>
    </div>
    <nav class="foot-links" aria-label="바닥글 메뉴">
      <a href="/">글 목록</a>
      <a href="/about.html">소개</a>
      <a href="/feed.xml">RSS</a>
      <a href="/sitemap.xml">사이트맵</a>
    </nav>
  </div>
  <div class="wrap">
    <p class="foot-meta">© {datetime.now(KST).year} {html.escape(AUTHOR)} · 모든 가격은 국토교통부 실거래가 기준입니다.</p>
  </div>
</footer>{tail}
</body>
</html>
"""


def fmt_date(s):
    d = datetime.strptime(s, "%Y-%m-%d")
    return f"{d.year}년 {d.month}월 {d.day}일"


def tag_links(tags, link=False):
    if link:
        return "".join(
            f'<a class="tag" href="/#tag={quote(t)}">#{html.escape(t)}</a>' for t in tags
        )
    return "".join(f'<span class="tag">#{html.escape(t)}</span>' for t in tags)


def plain_chars(fragment):
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", fragment, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return len(re.sub(r"\s+", "", text))


def read_minutes(fragment):
    return max(1, int(plain_chars(fragment) / READ_CHARS_PER_MIN + 0.5))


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


INDEX_SCRIPT = """<script>
(function () {
  var chips = Array.prototype.slice.call(document.querySelectorAll(".chip"));
  var cards = Array.prototype.slice.call(document.querySelectorAll("#postList .card"));
  var status = document.getElementById("filterStatus");
  var list = document.getElementById("postList");
  if (!chips.length) return;

  function apply(tag, active) {
    chips.forEach(function (chip) {
      var on = chip === active;
      chip.classList.toggle("is-active", on);
      chip.setAttribute("aria-pressed", on ? "true" : "false");
    });
    var shown = 0;
    cards.forEach(function (card) {
      var tags = (card.getAttribute("data-tags") || "").split("|");
      var show = !tag || tag === "all" || tags.indexOf(tag) !== -1;
      if (show) {
        card.removeAttribute("hidden");
        shown += 1;
      } else {
        card.setAttribute("hidden", "");
      }
    });
    if (list) list.classList.toggle("single", shown === 1);
    if (status) {
      status.textContent = (!tag || tag === "all") ? "전체 " + shown + "편" : "#" + tag + " " + shown + "편";
    }
    var more = document.getElementById("filterEmpty");
    if (more) {
      if (shown) { more.setAttribute("hidden", ""); } else { more.removeAttribute("hidden"); }
    }
  }

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      apply(chip.getAttribute("data-filter"), chip);
      chip.scrollIntoView({ block: "nearest", inline: "center" });
    });
  });

  var filterBar = document.querySelector(".filters");
  var hero = document.querySelector(".hero");
  function updateFade() {
    if (!filterBar || !hero) return;
    var atEnd = filterBar.scrollLeft + filterBar.clientWidth >= filterBar.scrollWidth - 2;
    hero.classList.toggle("filters-end", atEnd);
  }
  if (filterBar) {
    filterBar.addEventListener("scroll", updateFade, { passive: true });
    window.addEventListener("resize", updateFade);
    updateFade();
  }

  var m = decodeURIComponent(location.hash || "").match(/^#tag=(.+)$/);
  if (m) {
    var target = chips.filter(function (chip) {
      return chip.getAttribute("data-filter") === m[1];
    })[0];
    if (target) {
      apply(m[1], target);
      target.scrollIntoView({ block: "nearest", inline: "center" });
    }
  }
})();
</script>"""

POST_SCRIPT = """<script>
(function () {
  var bar = document.getElementById("readProgress");
  if (!bar) return;
  var doc = document.documentElement;
  function update() {
    var max = doc.scrollHeight - window.innerHeight;
    var ratio = max > 0 ? (window.pageYOffset || doc.scrollTop || 0) / max : 0;
    bar.style.transform = "scaleX(" + Math.min(1, Math.max(0, ratio)) + ")";
  }
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  update();
})();
</script>"""


def card_html(p, read_map, featured=False):
    tags = p.get("tags", [])
    if p.get("image"):
        loading = 'eager" fetchpriority="high' if featured else 'lazy'
        thumb = (
            f'<div class="card-thumb"><img src="{html.escape(p["image"])}" '
            f'alt="{html.escape(p["title"])}" loading="{loading}" decoding="async"></div>'
        )
    else:
        short = p.get("short") or p["title"].split(" — ")[0].split(",")[0].split("?")[0]
        thumb = f'<div class="card-thumb noimg"><span>{html.escape(short)}</span></div>'
    kicker = '<span class="card-kicker">최신 글</span>' if featured else ""
    cls = "card card--featured" if featured else "card"
    minutes = read_map.get(p["slug"], 1)
    return f"""  <a class="{cls}" href="/posts/{p['slug']}.html" data-tags="{html.escape('|'.join(tags), quote=True)}">
    {thumb}
    <div class="card-body">
      {kicker}<p class="card-meta"><time datetime="{p['date']}">{fmt_date(p['date'])}</time><span aria-hidden="true">·</span><span>{minutes}분 읽기</span></p>
      <h2>{html.escape(p['title'])}</h2>
      <p class="card-summary">{html.escape(p['summary'])}</p>
      <div class="tags">{tag_links(tags[:3])}</div>
    </div>
  </a>"""


def build_index(posts, read_map):
    total = len(posts)
    cards = []
    if posts:
        cards.append(card_html(posts[0], read_map, featured=True))
        for p in posts[1:]:
            cards.append(card_html(p, read_map))

    tags = list(dict.fromkeys(t for p in posts for t in p.get("tags", [])))
    chips = [
        f'<button class="chip is-active" type="button" data-filter="all" aria-pressed="true">전체 <span class="chip-num">{total}</span></button>'
    ]
    for t in tags:
        chips.append(
            f'<button class="chip" type="button" data-filter="{html.escape(t, quote=True)}" aria-pressed="false">#{html.escape(t)}</button>'
        )

    newest = fmt_date(posts[0]["date"]) if posts else "—"
    body = f"""<div class="wrap">
  <section class="hero">
    <p class="hero-eyebrow">Seoul · Gyeonggi · Real Estate Note</p>
    <h1>{html.escape(SITE)}</h1>
    <p class="hero-copy">{html.escape(TAGLINE)}</p>
    <div class="hero-meta">
      <span class="hero-stat"><strong>{total}</strong>편의 기록</span>
      <span class="hero-sep" aria-hidden="true"></span>
      <span class="hero-region">서울 · 경기 · 수도권</span>
      <span class="hero-sep hero-sep-region" aria-hidden="true"></span>
      <span>최근 업데이트 {newest}</span>
    </div>
    <div class="filters" role="group" aria-label="태그로 글 걸러보기">
      {chr(10) + '      '.join(chips)}
    </div>
  </section>

  <div class="list-head">
    <p class="section-label">글 목록</p>
    <p class="list-count" id="filterStatus" aria-live="polite">전체 {total}편</p>
  </div>

  <section class="post-list" id="postList">
{chr(10).join(cards) if cards else '    <p class="empty">아직 올린 글이 없습니다.</p>'}
  </section>
  <p class="filter-empty" id="filterEmpty" hidden>해당 주제의 글이 아직 없습니다.</p>
</div>
"""
    return head(f"{SITE}", TAGLINE, f"{BASE}/", page_class="page-home") + body + foot(INDEX_SCRIPT)


def build_post(post, prev_post, next_post, frag, minutes):
    url = f"{BASE}/posts/{post['slug']}.html"
    tags = post.get("tags", [])
    kicker = (
        f'<a class="post-kicker" href="/#tag={quote(tags[0])}">#{html.escape(tags[0])}</a>'
        if tags
        else ""
    )
    nav = []
    if prev_post:
        nav.append(
            f'<a class="post-nav-card is-prev" href="/posts/{prev_post["slug"]}.html"><span class="nav-label">← 이전 글</span><strong>{html.escape(prev_post["title"])}</strong></a>'
        )
    if next_post:
        nav.append(
            f'<a class="post-nav-card is-next" href="/posts/{next_post["slug"]}.html"><span class="nav-label">다음 글 →</span><strong>{html.escape(next_post["title"])}</strong></a>'
        )
    nav_class = "post-nav" if len(nav) == 2 else "post-nav single"
    pager = (
        f'<nav class="{nav_class}" aria-label="다른 글">\n    {"".join(nav)}\n  </nav>'
        if nav
        else ""
    )
    body = f"""<div class="wrap">
<article class="post">
  <header class="post-head">
    {kicker}
    <h1>{html.escape(post['title'])}</h1>
    <p class="post-meta"><time datetime="{post['date']}">{fmt_date(post['date'])}</time><span class="dot" aria-hidden="true">·</span><span>{html.escape(AUTHOR)}</span><span class="dot" aria-hidden="true">·</span><span>{minutes}분 읽기</span></p>
    <div class="tags">{tag_links(tags[1:], link=True)}</div>
  </header>
{frag}
{faq_html(post.get('faq'))}
  <p class="disclaimer">※ 이 글은 정보 정리이며 매수·매도를 권하는 글이 아닙니다. 판단과 그 결과의 책임은 본인에게 있습니다.</p>
</article>
<div class="post-foot">
  {pager}
  <a class="back-link" href="/">전체 글 목록 보기</a>
</div>
</div>
"""
    return head(post["title"], post["summary"], url, ld_json(post, url), page_class="page-post", progress=True) + body + foot(POST_SCRIPT)


def build_about():
    body = f"""<div class="wrap">
<article class="post about">
  <header class="post-head">
    <p class="post-kicker">About</p>
    <h1>소개</h1>
  </header>
  <p class="about-lead">안녕하세요, <strong>{html.escape(AUTHOR)}</strong>입니다.</p>
  <p>{html.escape(TAGLINE)}</p>
  <p>매주 발표되는 한국부동산원 주간 동향, 국토교통부 실거래 신고분, 청약 공고를 직접 확인하고 숫자로 정리합니다. 결론은 짧게, 근거는 앞에 둡니다.</p>
  <h2>이 블로그의 원칙</h2>
  <ul class="about-list">
    <li>모든 수치는 출처와 기준 시점을 함께 적습니다.</li>
    <li>매수·매도를 권하지 않습니다. 판단과 책임은 본인에게 있습니다.</li>
    <li>보도사진은 쓰지 않고, 공식 자료와 직접 만든 도표만 사용합니다.</li>
  </ul>
  <h2>문의</h2>
  <p>받은편지함으로 연락 주시면 확인 후 답변드립니다.</p>
</article>
<div class="post-foot">
  <a class="back-link" href="/">전체 글 목록 보기</a>
</div>
</div>
"""
    return head("소개", TAGLINE, f"{BASE}/about.html", page_class="page-post page-about") + body + foot()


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
    frags, read_map = {}, {}
    for p in posts:
        frag = (CONTENT / f"{p['slug']}.html").read_text(encoding="utf-8")
        frags[p["slug"]] = frag
        read_map[p["slug"]] = read_minutes(frag)
    (ROOT / "index.html").write_text(build_index(posts, read_map), encoding="utf-8")
    (ROOT / "about.html").write_text(build_about(), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(build_sitemap(posts), encoding="utf-8")
    (ROOT / "feed.xml").write_text(build_feed(posts), encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    out = ROOT / "posts"
    out.mkdir(exist_ok=True)
    for i, p in enumerate(posts):
        prev_post = posts[i + 1] if i + 1 < len(posts) else None
        next_post = posts[i - 1] if i > 0 else None
        (out / f"{p['slug']}.html").write_text(
            build_post(p, prev_post, next_post, frags[p["slug"]], read_map[p["slug"]]), encoding="utf-8"
        )
    print(f"built {len(posts)} post(s)")


if __name__ == "__main__":
    main()
