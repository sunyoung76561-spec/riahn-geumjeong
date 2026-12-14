#!/usr/bin/env python3
"""리안헤어 금정역점 블로그 글 생성기.

사용법:  python3 _tools/new_post.py _tools/drafts/<slug>.json [더 많은 json ...]

하는 일
  1. blog/<slug>/index.html 생성 (기존 글과 같은 머리말·메뉴·푸터)
  2. blog/index.html  : '헤어 팁·스타일 가이드' 칸 맨 앞에 카드 추가 + JSON-LD 목록 추가
  3. sitemap.xml, rss.xml 에 새 글 추가
글 내용 규칙은 _tools/BLOG_GUIDE.md 참고.
"""
import html, json, os, re, struct, sys
from datetime import date as _date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://www.riahn-geumjeong.kr"
BOOK = "https://m.place.naver.com/hairshop/1643346891/stylist?entry=pll"
REF_POST = "blog/geumjeong-salon-recommend/index.html"  # 머리말/푸터를 가져올 기준 글

DESIGNERS = {
    "won":   {"name": "원", "title": "원장", "label": "원 원장", "photo": "designer-won.jpg",
              "spec": "볼륨매직 · 레이어드컷 · 레이어드펌 · 레이어드C컬펌 · 아이롱펌 · 다운펌 · 컬러체인지 · 블랙빼기 · 남자 커트"},
    "banya": {"name": "반야", "title": "실장", "label": "반야 실장", "photo": "designer-banya.jpg",
              "spec": "히피펌 · 특수펌 · 남성 세미히피펌"},
    "jiyu":  {"name": "지유", "title": "헤어크리에이터", "label": "지유 헤어크리에이터", "photo": "designer-jiyu.jpg",
              "spec": "레이어드펌 · 레이어드컷 · 엘리자벳펌 · 그레이스펌 · 남성 컨설팅펌 · 다운펌 · 애쉬브라운"},
    "hyeji": {"name": "혜지", "title": "헤어크리에이터", "label": "혜지 헤어크리에이터", "photo": "designer-hyeji.jpg",
              "spec": "허쉬컷 · 레이어드컷 · C컬펌 · 히피펌 · 시스루댄디컷 · 애쉬브라운"},
}
CATEGORIES = {"헤어 팁", "스타일 모음", "시술 Q&A", "미용실 추천", "매장 소식"}
TIPS_ID = "tips"
TIPS_H2 = '<h2 class="gallery-cat" id="tips">헤어 팁·스타일 가이드</h2>'


def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


def wr(p, s):
    full = os.path.join(ROOT, p)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(s)


def jpeg_size(name):
    path = os.path.join(ROOT, "images", name)
    if not os.path.exists(path):
        sys.exit(f"[오류] 사진이 없습니다: images/{name}")
    with open(path, "rb") as f:
        data = f.read()
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        seg = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + seg
    sys.exit(f"[오류] 사진 크기를 읽지 못했습니다: {name}")


def esc(s):
    return html.escape(s, quote=True)


def img_tag(name, alt, eager=False):
    w, h = jpeg_size(name)
    load = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    return f'<img src="../../images/{name}" alt="{esc(alt)}" width="{w}" height="{h}" {load}>'


def render_block(b):
    t = b["type"]
    if t == "p":
        return f"  <p>{b['html']}</p>"
    if t == "h2":
        return f"  <h2>{esc(b['text'])}</h2>"
    if t == "persona":
        inner = "".join(f"<div><b>{esc(x['title'])}</b>{x['html']}</div>" for x in b["items"])
        return f'  <div class="persona">{inner}</div>'
    if t == "check":
        return '  <ul class="post-check">' + "".join(f"<li>{x}</li>" for x in b["items"]) + "</ul>"
    if t == "img":
        return "  " + img_tag(b["img"], b["alt"])
    if t == "grid":
        figs = []
        for x in b["items"]:
            im = img_tag(x["img"], x["alt"])
            if x.get("href"):
                im = f'<a href="{x["href"]}">{im}</a>'
            cap = f"<b>{esc(x['caption'])}</b>"
            if x.get("href"):
                cap += f'<a href="{x["href"]}">글 보기 →</a>'
            figs.append(f"    <figure>{im}<figcaption>{cap}</figcaption></figure>")
        return '  <div class="post-grid">\n' + "\n".join(figs) + "\n  </div>"
    sys.exit(f"[오류] 알 수 없는 블록 종류: {t}")


def build_post(sp):
    slug, url = sp["slug"], f"{SITE}/blog/{sp['slug']}/"
    title, desc = sp["title"], sp["description"]
    authors = [DESIGNERS[a] for a in sp.get("authors", [])]
    cover = sp["cover"]
    cw, ch = jpeg_size(cover)
    cover_url = f"{SITE}/images/{cover}"
    d = sp["date"]
    y, m, dd = d.split("-")
    byline = " · ".join(a["label"] for a in authors) or "리안헤어 금정역점"

    if authors:
        author_ld = [{"@type": "Person", "name": a["name"], "jobTitle": a["title"],
                      "url": f"{SITE}/designers/#{k}"} for k, a in zip(sp["authors"], authors)]
        if len(author_ld) == 1:
            author_ld = author_ld[0]
    else:
        author_ld = {"@type": "Organization", "name": "리안헤어 금정역점", "url": f"{SITE}/"}
    ld_post = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": title,
               "description": desc, "inLanguage": "ko",
               "image": {"@type": "ImageObject", "url": cover_url, "width": cw, "height": ch},
               "datePublished": d, "dateModified": d, "mainEntityOfPage": url,
               "keywords": ", ".join(sp["tags"]), "author": author_ld,
               "publisher": {"@type": "HairSalon", "name": "리안헤어 금정역점", "url": f"{SITE}/",
                             "logo": {"@type": "ImageObject", "url": f"{SITE}/images/logo.png"}}}
    ld_page = {"@context": "https://schema.org", "@type": "WebPage", "@id": url + "#webpage", "url": url,
               "name": title, "inLanguage": "ko",
               "primaryImageOfPage": {"@type": "ImageObject", "url": cover_url, "contentUrl": cover_url,
                                      "width": cw, "height": ch}}
    ld_bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{SITE}/"},
        {"@type": "ListItem", "position": 2, "name": "블로그", "item": f"{SITE}/blog/"},
        {"@type": "ListItem", "position": 3, "name": sp["short"], "item": url}]}
    lds = "".join('<script type="application/ld+json">\n' + json.dumps(x, ensure_ascii=False, indent=2) + "\n</script>\n"
                  for x in (ld_post, ld_page, ld_bc))

    ref = rd(REF_POST)
    css_ver = re.search(r'css/style\.css\?v=([\w]+)', ref).group(1)
    body_start = ref.index("<body>")
    header = ref[body_start:ref.index("<main>")]
    header = header.replace("../../blog/geumjeong-salon-recommend/", f"../../blog/{slug}/")
    footer = ref[ref.index("</main>"):]

    head = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)} | 리안헤어 금정역점</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="ko" href="{url}">
<link rel="alternate" hreflang="x-default" href="{url}">
<meta property="og:type" content="article">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{cover_url}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="ko_KR">
<meta property="og:site_name" content="리안헤어 금정역점">
<meta property="article:published_time" content="{d}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{cover_url}">
{lds}<link rel="icon" href="../../favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="../../images/favicon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="../../images/apple-touch-icon.png">
<link rel="stylesheet" href="../../css/style.css?v={css_ver}">
</head>
"""
    tags = "".join(f"<span>{esc(t)}</span>" for t in sp["tags"])
    cap = f'<figcaption>{esc(sp["cover_caption"])}</figcaption>' if sp.get("cover_caption") else ""
    blocks = "\n".join(render_block(b) for b in sp["body"])
    links = "".join(f'<a href="{h}">{esc(t)}</a>' for h, t in sp.get("links", []))
    des = ""
    for k, a in zip(sp.get("authors", []), authors):
        des += (f'  <div class="post-des">{img_tag(a["photo"], "금정역 미용실 리안헤어 금정역점 " + a["label"] + " 프로필 사진")}'
                f'<div><b>{a["name"]}</b><small>{a["title"]}</small><p>{a["spec"]}</p>'
                f'<a href="../../designers/#{k}">디자이너 소개 보기 →</a></div></div>\n')
    cta_txt = sp.get("cta_text", "궁금한 점은 사진을 보여 주시면서 편하게 상담 예약해 주세요.")
    cta_btn = "네이버 예약하기" if len(authors) != 1 else f'{authors[0]["label"]} 예약하기'
    main = f"""<main>
<div class="page-head">
  <div class="eyebrow">Blog · {esc(sp['category'])}</div>
  <h1>{esc(title)}</h1>
  <nav class="breadcrumb" aria-label="현재 위치"><a href="../../">홈</a><span class="sep">/</span><a href="../../blog/">블로그</a><span class="sep">/</span><span>{esc(sp['short'])}</span></nav>
</div>

<section>
<article class="post">
  <div class="post-meta"><time datetime="{d}">{y}. {m}. {dd}</time> · {esc(byline)}</div>
  <div class="post-tags">{tags}</div>
  <figure class="post-cover">{img_tag(cover, sp['cover_alt'], eager=True)}{cap}</figure>
{blocks}
  <div class="post-links">{links}</div>
{des}  <p class="post-store">리안헤어 금정역점 · 금정역 5번 출구에서 걸어서 1분 · 031-689-4033</p>
  <div class="post-foot"><a href="../../blog/">← 블로그 목록</a><a href="../../gallery/">스타일 갤러리 보기</a></div>
</article>
</section>
<div class="service-cta">
  <p>{esc(cta_txt)}</p>
  <a class="btn btn-wood" href="{BOOK}" target="_blank" rel="noopener">{esc(cta_btn)}</a>
</div>
"""
    wr(f"blog/{slug}/index.html", head + header + main + footer)
    return {"url": url, "cover": cover, "cw": cw, "ch": ch}


def update_index(sp, info):
    p = "blog/index.html"
    s = rd(p)
    if f'href="../blog/{sp["slug"]}/"' in s:
        return
    # JSON-LD Blog 목록
    m = re.search(r'(<script type="application/ld\+json">\s*)(\{\s*"@context": "https://schema.org",\s*"@type": "Blog".*?)(\s*</script>)', s, re.S)
    data = json.loads(m.group(2))
    data["blogPost"].insert(0, {"@type": "BlogPosting", "headline": sp["title"], "url": info["url"],
                                "datePublished": sp["date"], "image": f"{SITE}/images/{info['cover']}"})
    s = s[:m.start(2)] + json.dumps(data, ensure_ascii=False, indent=2) + s[m.end(2):]
    # 팁 칸이 없으면 만들기
    if TIPS_H2 not in s:
        s = s.replace('<nav class="blog-filter" aria-label="디자이너별 글">\n',
                      '<nav class="blog-filter" aria-label="디자이너별 글">\n      <a href="#tips">헤어 팁</a>\n', 1)
        anchor = '    <h2 class="gallery-cat" id="store-news">'
        s = s.replace(anchor, f'    {TIPS_H2}\n    <div class="blog-grid" id="tips-grid">\n    </div>\n' + anchor, 1)
    card = (f'      <a class="blog-card" href="../blog/{sp["slug"]}/">\n'
            f'        <img src="../images/{info["cover"]}" alt="{esc("금정역 미용실 리안헤어 금정역점 " + sp["title"])}" width="{info["cw"]}" height="{info["ch"]}" loading="lazy">\n'
            f'        <div class="blog-card-body"><span class="blog-card-meta">{esc(sp["category"])}</span><h3>{esc(sp["title"])}</h3></div>\n'
            f'      </a>\n')
    g = '<div class="blog-grid" id="tips-grid">\n'
    s = s.replace(g, g + card, 1)
    wr(p, s)


def update_sitemap(sp, info):
    p = "sitemap.xml"
    s = rd(p)
    if info["url"] in s:
        return
    u = (f"  <url>\n    <loc>{info['url']}</loc>\n    <lastmod>{sp['date']}</lastmod>\n    <priority>0.5</priority>\n"
         f'    <xhtml:link rel="alternate" hreflang="ko" href="{info["url"]}"/>\n'
         f'    <xhtml:link rel="alternate" hreflang="x-default" href="{info["url"]}"/>\n  </url>\n')
    s = s.replace("</urlset>", u + "</urlset>")
    s = re.sub(r"(<loc>https://www\.riahn-geumjeong\.kr/blog/</loc>\s*<lastmod>)[\d-]+", r"\g<1>" + sp["date"], s)
    wr(p, s)


def rfc822(d):
    dt = _date.fromisoformat(d)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    mons = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{days[dt.weekday()]}, {dt.day:02d} {mons[dt.month-1]} {dt.year} 09:00:00 +0900"


def update_rss(sp, info):
    p = "rss.xml"
    s = rd(p)
    if f"<guid>{info['url']}</guid>" in s:
        return
    item = (f"    <item>\n      <title>{esc(sp['title'])}</title>\n      <link>{info['url']}</link>\n"
            f"      <guid>{info['url']}</guid>\n      <description>{esc(sp['description'])}</description>\n"
            f"      <pubDate>{rfc822(sp['date'])}</pubDate>\n    </item>\n")
    i = s.index("    <item>")
    s = s[:i] + item + s[i:]
    s = re.sub(r"<lastBuildDate>.*?</lastBuildDate>", f"<lastBuildDate>{rfc822(sp['date'])}</lastBuildDate>", s, count=1)
    wr(p, s)


def check(sp):
    need = ["slug", "date", "category", "title", "short", "description", "tags", "cover", "cover_alt", "body"]
    miss = [k for k in need if not sp.get(k)]
    if miss:
        sys.exit(f"[오류] {sp.get('slug')} 빠진 항목: {miss}")
    if not re.fullmatch(r"[a-z0-9-]+", sp["slug"]):
        sys.exit("[오류] slug는 영어 소문자·숫자·하이픈만")
    if sp["category"] not in CATEGORIES:
        sys.exit(f"[오류] category는 {CATEGORIES} 중 하나")
    for a in sp.get("authors", []):
        if a not in DESIGNERS:
            sys.exit(f"[오류] 없는 디자이너: {a}")
    if not 2 <= len(sp["tags"]) <= 5:
        sys.exit("[오류] 태그는 2~5개")
    if os.path.exists(os.path.join(ROOT, "blog", sp["slug"], "index.html")):
        sys.exit(f"[오류] 이미 있는 글: {sp['slug']}")
    text = json.dumps(sp["body"], ensure_ascii=False)
    for bad in ["~고요", "고요.", "짠", "할인", "%"]:
        if bad in text:
            print(f"[경고] {sp['slug']}: '{bad}' 표현이 있어요. 가이드를 확인하세요.")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    specs = []
    for f in sys.argv[1:]:
        with open(f, encoding="utf-8") as fh:
            sp = json.load(fh)
        check(sp)
        specs.append(sp)
    # 오래된 것부터 넣어야 목록 맨 앞에 최신 글이 옵니다
    for sp in specs:
        info = build_post(sp)
        update_index(sp, info)
        update_sitemap(sp, info)
        update_rss(sp, info)
        print(f"[완료] {info['url']}")


if __name__ == "__main__":
    main()
