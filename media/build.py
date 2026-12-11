#!/usr/bin/env python3
"""media/{slug}-posts.json から一覧ページ(sites/{slug}/index.html)とsitemapを再生成する。
使い方: python3 media/build.py <slug>   （設定は media/{slug}.json の theme / categories / types）
記事を追加するときは posts.json の先頭に1件足してから実行する。JS不使用。"""
import html, json, random, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import favicon


ROOT = Path(__file__).resolve().parent.parent
ICONS = {  # カテゴリ用アイコン(24x24 path)
    "moon": "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z",
    "target": "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 5a5 5 0 1 1 0 10 5 5 0 0 1 0-10zm0 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
    "clock": "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 5v5.4l3.7 2.2-.8 1.3L11 13V7z",
    "heart": "M12 21s-8-5.2-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.8-8 11-8 11z",
    "repeat": "M17 2l4 4-4 4V7H8a3 3 0 0 0-3 3v1H3v-1a5 5 0 0 1 5-5h9V2zm-10 20l-4-4 4-4v3h9a3 3 0 0 0 3-3v-1h2v1a5 5 0 0 1-5 5H7v3z",
    "book": "M4 4h7a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4V4zm16 0h-4a3 3 0 0 0-2 .8V20a2 2 0 0 1 2-2h4V4z",
    "mask": "M12 3C7 3 3 5 3 9c0 5 4 12 9 12s9-7 9-12c0-4-4-6-9-6zM8.5 9a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm7 0a2 2 0 1 1 0 4 2 2 0 0 1 0-4z",
    "eye": "M12 5C6 5 2 12 2 12s4 7 10 7 10-7 10-7-4-7-10-7zm0 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm0-2.2a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z",
    "shield": "M12 2l8 3v6c0 5-3.5 9.5-8 11-4.5-1.5-8-6-8-11V5l8-3z",
    "link": "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1 1.4 1.4 1-1a2 2 0 1 1 2.8 2.8l-3 3a2 2 0 0 1-2.8 0zm4-4a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1-1.4-1.4-1 1a2 2 0 1 1-2.8-2.8l3-3a2 2 0 0 1 2.8 0z",
    "dot": "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z",
}
def favicon_tag(cfg, theme):
    """メディアのピクトグラムのファビコン（media/favicon.py）。sites/{slug}/favicon.svg も書き出す。"""
    return favicon.tag(cfg["path"], theme.get("faviconBg", theme["accent"]), theme.get("faviconFg"))


DEFAULT_THEME = {"bg": "#05050C", "card": "#0C0C1A", "accent": "#00FFD1", "accent2": "#38BDF8", "border": "#1a1a2e",
                 "text": "#e2e8f0", "muted": "#8592a6", "link": "#7dd3fc"}
LEGACY = {  # 旧形式(カテゴリ名だけ)の既定
    "睡眠": ("sleep", "#6366f1", "moon"), "集中力": ("focus", "#06b6d4", "target"), "先延ばし": ("delay", "#f59e0b", "clock"),
    "気分・ストレス": ("mood", "#ec4899", "heart"), "習慣": ("habit", "#10b981", "repeat"), "記憶・学習": ("memory", "#8b5cf6", "book")}


def cats_of(cfg):
    out = {}
    for c in cfg["categories"]:
        if isinstance(c, str):
            i, col, ic = LEGACY[c]
            out[c] = {"id": i, "color": col, "icon": ICONS[ic]}
        else:
            out[c["name"]] = {"id": c["id"], "color": c["color"], "icon": ICONS.get(c.get("icon", "dot"), ICONS["dot"]), "desc": c.get("desc", "")}
    return out


def img_url(i, w, h):
    if "src" in i:  # Wikimedia Commons(標準幅のサムネイルURL)
        return i["src640"] if w <= 640 else i["src"]
    return f"{i['raw']}&w={w}&h={h}&fit=crop&q=70&fm=webp"


def card(p, cats, images, types):
    c = cats.get(p["category"], {"id": "x", "color": "#64748b", "icon": ICONS["dot"]})
    img = ""
    if p["slug"] in images:
        i = images[p["slug"]]
        img = f'<img src="{img_url(i, 640, 320)}" width="640" height="320" alt="{html.escape(i["alt"], quote=True)}" loading="lazy">'
    th = f'<div class="th" style="--c:{c["color"]}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{c["icon"]}"/></svg>{img}</div>'
    tl = types.get(p.get("type", ""), "")
    tb = f'<span class="ty">{html.escape(tl)}</span>' if tl else ""
    return (f'<a class="card" href="/{p["slug"]}/">{th}<div class="cb"><span class="tag" style="--c:{c["color"]}">{html.escape(p["category"])}</span>{tb}'
            f'<p class="t">{html.escape(p["title"])}</p><p class="d">{html.escape(p["summary"])}</p></div></a>')


CSS = """*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}:root{--bg:%(bg)s;--card:%(card)s;--accent:%(accent)s;--accent2:%(accent2)s;--border:%(border)s;--text:%(text)s;--muted:%(muted)s;--link:%(link)s}html{scroll-behavior:smooth}body{background:var(--bg);color:var(--text);font-family:-apple-system,'Helvetica Neue',sans-serif;line-height:1.7;-webkit-text-size-adjust:100%%}nav.top{position:fixed;top:0;left:0;right:0;z-index:100;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);background:color-mix(in srgb,var(--bg) 82%%,transparent);border-bottom:1px solid var(--border);padding:0 20px;height:56px;display:flex;align-items:center;justify-content:space-between}.nav-logo{font-size:15px;font-weight:800;letter-spacing:.15em;background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;text-decoration:none}nav.top a.r{font-size:13px;color:var(--muted);text-decoration:none;letter-spacing:.08em}main{max-width:960px;margin:0 auto;padding:88px 20px 64px}.hero{padding:24px 0 28px}h1{font-size:clamp(28px,7vw,46px);font-weight:800;letter-spacing:.06em;line-height:1.15;background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}.tagline{font-size:15px;color:var(--muted);margin-top:8px;letter-spacing:.04em}.lead{font-size:15px;color:var(--text);opacity:.85;margin-top:14px;max-width:620px}.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 40px}.chip{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--text);text-decoration:none;border:1px solid var(--border);background:var(--card);border-radius:999px;padding:7px 14px}.chip svg{width:15px;height:15px;fill:var(--c)}.chip:hover{border-color:var(--c)}h2.sec{font-size:14px;letter-spacing:.14em;color:var(--muted);margin:0 0 14px}h2.cat{display:flex;align-items:center;gap:8px;font-size:18px;margin:44px 0 14px;padding-left:12px;border-left:4px solid var(--c)}h2.cat svg{width:20px;height:20px;fill:var(--c)}.grid{display:grid;gap:16px;grid-template-columns:1fr}@media(min-width:620px){.grid{grid-template-columns:1fr 1fr}}@media(min-width:900px){.grid{grid-template-columns:1fr 1fr 1fr}}.card{display:flex;flex-direction:column;background:var(--card);border:1px solid var(--border);border-radius:14px;overflow:hidden;text-decoration:none;color:var(--text);transition:border-color .15s,transform .15s}.card:hover{border-color:var(--accent);transform:translateY(-2px)}.th{position:relative;overflow:hidden;aspect-ratio:16/8;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,color-mix(in srgb,var(--c) 38%%,var(--bg)),color-mix(in srgb,var(--c) 10%%,var(--bg)))}.th img{position:absolute;inset:0;width:100%%;height:100%%;object-fit:cover}.th svg{width:44px;height:44px;fill:var(--c);opacity:.95}.cb{padding:14px 16px 16px}.tag{display:inline-block;font-size:12px;letter-spacing:.06em;color:var(--c);border:1px solid var(--c);border-radius:4px;padding:1px 8px}.ty{display:inline-block;font-size:12px;letter-spacing:.06em;color:var(--bg);background:var(--accent);border-radius:4px;padding:1px 8px;margin-left:6px}.card .t{font-size:16px;font-weight:700;line-height:1.5;margin:8px 0 6px}.card .d{font-size:13px;color:var(--muted);line-height:1.65}.card time{display:block;font-size:12px;color:var(--muted);margin-top:10px}.empty{grid-column:1/-1;background:var(--card);border:1px dashed var(--border);border-radius:12px;padding:20px;font-size:14px;color:var(--muted)}.adslot{margin:40px 0;min-height:250px;background:var(--card);border:1px dashed var(--border);border-radius:12px;display:none}.about{margin-top:56px;padding:22px;background:var(--card);border:1px solid var(--border);border-radius:16px;font-size:14px;color:var(--text);opacity:.92}.about strong{color:var(--accent)}.about a{color:var(--link)}.trust{display:grid;gap:10px;grid-template-columns:1fr;margin:40px 0 0}@media(min-width:760px){.trust{grid-template-columns:repeat(3,1fr)}}.trust div{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:14px 16px;font-size:12.5px;color:var(--muted);line-height:1.7}.trust b{display:block;color:var(--accent);font-size:13px;margin-bottom:2px}footer{border-top:1px solid var(--border);padding:24px;text-align:center;font-size:12px;color:var(--muted)}footer a{color:var(--muted);margin:0 6px}.maghead{padding:4px 0 22px}.maghead h1{font-size:clamp(24px,6vw,34px)}.faq{margin-top:56px}.faq details{background:var(--card);border:1px solid var(--border);border-radius:12px;margin:10px 0}.faq summary{cursor:pointer;padding:14px 18px;font-weight:700;font-size:15px}.faq details p{padding:0 18px 16px;font-size:14px;color:var(--text);opacity:.88;line-height:1.8}a:focus-visible,summary:focus-visible,button:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:4px}"""


def write_feed(cfg, posts, outdir):
    """アプリが読む記事一覧 feed.json を書き出す（新しい順。中身が変わったときだけ書き換える）"""
    url = cfg["url"]
    items = []
    for p in sorted(posts, key=lambda p: (p["date"], p["slug"]), reverse=True):
        img = outdir / "img" / f'{p["slug"]}-sm.webp'
        items.append({
            "slug": p["slug"], "title": p["title"], "summary": p.get("summary", ""),
            "category": p["category"], "date": p["date"], "url": f'{url}{p["slug"]}/',
            "image": f'{url}img/{p["slug"]}-sm.webp' if img.exists() else "",
        })
    # カテゴリは {"name": ...} の形と、名前だけの文字の形のメディアがある
    names = [c["name"] if isinstance(c, dict) else str(c) for c in cfg.get("categories", [])]
    body = json.dumps({"name": cfg["name"], "url": url, "categories": names,
                       "items": items}, ensure_ascii=False, separators=(",", ":"))
    f = outdir / "feed.json"
    if not f.exists() or f.read_text() != body:
        f.write_text(body)


TODAY_CSS = ".today{position:relative;display:flex;align-items:flex-end;min-height:260px;margin:0 0 36px;border-radius:18px;overflow:hidden;text-decoration:none;color:var(--text);border:1px solid var(--border);background:linear-gradient(140deg,color-mix(in srgb,var(--c) 40%,var(--bg)),color-mix(in srgb,var(--c) 8%,var(--bg)))}.today img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.today .sh{position:absolute;inset:0;background:linear-gradient(180deg,transparent 25%,rgba(0,0,0,.8))}.today>svg{position:absolute;right:-24px;top:-16px;width:220px;height:220px;fill:var(--c);opacity:.18}.today .in{position:relative;padding:20px 22px}.today.ph .in{color:#fff}.today .tag{background:var(--bg)}.today h2{font-size:clamp(20px,4.6vw,28px);line-height:1.4;margin:10px 0 6px;font-weight:800}.today p{font-size:14px;opacity:.9;max-width:600px}.kick{display:inline-block;font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--bg);background:var(--accent);border-radius:4px;padding:2px 9px;margin-right:8px}"


def build(slug, preview=None):
    cfg = json.loads((ROOT / f"media/{slug}.json").read_text())
    pf = ROOT / (f"media/{slug}-posts.sample.json" if preview else f"media/{slug}-posts.json")
    posts = json.loads(pf.read_text())
    if not preview and cfg.get("localizeImages", True):
        # 外部画像の直リンクをやめ、写真を自サイト配信に切り替える(新しく付いた写真だけ処理。失敗しても公開は止めない)
        try:
            import localize_images
            localize_images.main(slug)
        except Exception as e:  # noqa: BLE001
            print("localize_images skipped:", e)
    ip = ROOT / f"media/{slug}-images.json"
    images = json.loads(ip.read_text()) if ip.exists() else {}
    theme = {**DEFAULT_THEME, **cfg.get("theme", {})}
    cats = cats_of(cfg)
    types = {t["id"]: t["label"] for t in cfg.get("types", [])}
    latest_date = max((p["date"] for p in posts), default="")
    # 日付は表に出さず、日本時間の日付をシードに表示順を毎日入れ替える（古い記事にも順番に光が当たる）
    seed = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
    posts = sorted(posts, key=lambda p: p["slug"])
    random.Random(f"{slug}:{seed}").shuffle(posts)
    name, url = cfg["name"], cfg["url"]
    tagline = cfg.get("tagline", "")
    lead = cfg.get("lead", "")
    has = {p["category"] for p in posts}  # 記事がまだ無いカテゴリはハブページが作られないので、トップの見出しへ飛ばす（404を避ける）
    chref = lambda n, v: f'/category/{v["id"]}/' if n in has else f'/#c-{v["id"]}'
    chips = "".join(f'<a class="chip" href="{chref(n, v)}" style="--c:{v["color"]}"><svg viewBox="0 0 24 24"><path d="{v["icon"]}"/></svg>{html.escape(n)}</a>' for n, v in cats.items())
    # 今日の1本: 日付シードで並べた先頭を大きく出す（記事が増えない日もトップが毎日変わって見える）
    today = posts[0] if posts else None
    today_html = ""
    if today:
        tc = cats.get(today["category"], {"color": "#64748b", "icon": ICONS["dot"]})
        ti = images.get(today["slug"])
        tbg = (f'<img src="{img_url(ti, 960, 540)}" alt="{html.escape(ti["alt"], quote=True)}" width="960" height="540"><span class="sh"></span>' if ti
               else f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{tc["icon"]}"/></svg>')
        today_html = (f'<a class="today{" ph" if ti else ""}" style="--c:{tc["color"]}" href="/{today["slug"]}/">{tbg}<div class="in"><span class="kick">今日の1本</span>'
                      f'<span class="tag" style="--c:{tc["color"]}">{html.escape(today["category"])}</span><h2>{html.escape(today["title"])}</h2><p>{html.escape(today["summary"])}</p></div></a>')
    latest = "".join(card(p, cats, images, types) for p in posts[1:13]) or '<p class="empty">記事を準備中です。</p>'
    secs = ""
    # catLimit があればトップのカテゴリ欄はその本数までにし、残りはカテゴリページへ送る（スマホで縦に長くなりすぎるのを防ぐ）
    cat_limit = cfg.get("catLimit")
    for n, v in cats.items():
        items = [p for p in posts if p["category"] == n]
        body = "".join(card(p, cats, images, types) for p in items[:cat_limit]) or '<p class="empty">記事を準備中です。</p>'
        more = (f'<a href="/category/{v["id"]}/" style="display:inline-block;margin-top:14px;padding:10px 0;font-size:14px;font-weight:700;color:var(--link)">{html.escape(n)}の記事をすべて見る（{len(items)}本）</a>'
                if cat_limit and len(items) > cat_limit else "")
        secs += f'<section id="c-{v["id"]}"><h2 class="cat" style="--c:{v["color"]}"><svg viewBox="0 0 24 24"><path d="{v["icon"]}"/></svg>{html.escape(n)}</h2><div class="grid">{body}</div>{more}</section>'
    mag = cfg.get("layout") == "magazine"
    ticker_html = ""
    if mag:
        import magazine
        ticker_html, body_html = magazine.render(cfg, posts, cats, images, types, img_url, card)
        # 今日の1本（ヒーロー）はツール一覧より上、タイトルのすぐ下に出す
        cut = body_html.find('<h2 class="sec">CATEGORIES')
        mag_hero, body_html = (body_html[:cut], body_html[cut:]) if body_html.startswith('<div class="mhero">') and cut > 0 else ("", body_html)
        extra_css = magazine.EXTRA_CSS
        secs_html = secs.replace('<section id="c-', '<section style="margin-top:8px" id="c-')
    elif cfg.get("layout") == "hub":
        import hub
        secs = hub.render(cfg, posts, cats, images, types, card)
        extra_css = hub.EXTRA_CSS
    tick_css = ""
    if not mag and cfg.get("ticker", True):  # 通常・hub のトップにも、マガジン型と同じ横に流れる PICK UP 帯を出す（新しいメディアも最初から。止めるときだけ "ticker": false）
        import magazine
        ticker_html = magazine.ticker(cfg, posts)
        tick_css = magazine.TICKER_CSS + "main{padding-top:122px}" if ticker_html else ""
    # hub は年齢・悩みの入口と新着を本文側に持つので、カテゴリチップと PICK UP を出さない
    pick = "" if cfg.get("layout") == "hub" else f'<div class="chips" aria-label="カテゴリ">{chips}</div><h2 class="sec">PICK UP</h2><div class="grid">{latest}</div>'
    import toolbox  # ツールとアプリをトップのヒーロー直下に出す（設定に toolbox / apps があるメディアだけ）
    tb_top = toolbox.top_html(cfg)
    ttl = f"{name} | {cfg.get('titleSuffix', '')}".rstrip(" |")
    desc = html.escape(cfg.get("description", ""), quote=True)
    ld = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": url + "#website", "name": name, "url": url, "description": cfg.get("description", ""), "inLanguage": "ja", "publisher": {"@type": "Organization", "@id": "https://seadice.win/#organization", "name": "SEADICE", "url": "https://seadice.win/"}},
        {"@type": "CollectionPage", "name": name, "url": url, "description": cfg.get("description", ""), "isPartOf": {"@id": url + "#website"}, "dateModified": max((p["date"] for p in posts), default=None), "publisher": {"@type": "Organization", "@id": "https://seadice.win/#organization", "name": "SEADICE", "url": "https://seadice.win/"}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": name, "item": url}]}]
        + ([{"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in cfg["faq"]]}] if cfg.get("faq") else [])}, ensure_ascii=False)
    # 設定にfaqがあればトップにQ&Aを表示する（AI検索が引用しやすい「質問→言い切りの答え」）
    faq_html = ("<section class=\"faq\"><h2 class=\"sec\">よくある質問</h2>" + "".join(f"<details open><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>" for q, a in cfg["faq"]) + "</section>") if cfg.get("faq") else ""
    about = cfg.get("about", "記事はAIが公開された研究論文や公的機関の資料を調べ、出典の内容を確認して作成しています。SEADICEが独自に実験したものではありません。各記事の末尾に出典を掲載しています。")
    default_trust = [
        ("AIが出典を確認して作成", "公開されている研究論文・公的機関の資料をAIが調べ、内容を照合しています。"),
        ("診断ではありません", "特定の人を診断・判定するものではありません。深刻な被害や不調は専門機関へ。"),
        ("断定しません", "「研究ではこうだった」と精度や限界を添えて紹介します。"),
    ]
    trust_html = ""
    if not mag:
        trust_items = cfg.get("trust") or default_trust
        trust_html = '<div class="trust">' + "".join(f'<div><b>{html.escape(t)}</b>{html.escape(d)}</div>' for t, d in trust_items) + '</div>'
    out = f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(ttl)}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(ttl, quote=True)}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary">
{favicon_tag(cfg, theme)}
<script type="application/ld+json">{ld}</script>
<style>{CSS % theme}{extra_css if mag or cfg.get("layout") == "hub" else ""}{toolbox.CSS if tb_top else ""}{tick_css}{"" if mag else TODAY_CSS}{cfg.get("extraCss", "")}</style>
</head>
<body>
<nav class="top">
  <a href="https://seadice.win/" class="nav-logo">SEADICE</a>
  <a href="/" class="r">{html.escape(name)}</a>
</nav>
{ticker_html}<main{' class="mag"' if mag else ''}>
  {(cfg.get("mastheadHtml") or f'<div class="maghead"><h1>{html.escape(name)}</h1><p class="tagline">{html.escape(tagline)}</p></div>').replace("%NAME%", html.escape(name)).replace("%TAGLINE%", html.escape(tagline)).replace("%LEAD%", html.escape(cfg.get("lead", ""))).replace("%POSTS%", str(len(posts))).replace("%CATS%", str(len(cats))).replace("%UPDATED%", max((p["date"] for p in posts), default="")) + mag_hero + tb_top if mag else ''}{'' if mag else (cfg.get("mastheadHtml") or f'<div class="hero"><h1>{html.escape(name)}</h1><p class="tagline">{html.escape(tagline)}</p><p class="lead">{html.escape(lead)}</p></div>').replace("%NAME%", html.escape(name)).replace("%TAGLINE%", html.escape(tagline)).replace("%LEAD%", html.escape(lead)).replace("%POSTS%", str(len(posts))).replace("%CATS%", str(len(cats))).replace("%UPDATED%", max((p["date"] for p in posts), default="")) + today_html + tb_top + pick}
  {body_html + secs_html if mag else secs}
  {faq_html}
  {trust_html}
  <div class="about"><strong>このメディアについて</strong><br>{about} 写真は <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener">Wikimedia Commons</a> の自由ライセンス素材で、各記事に撮影者とライセンスを表示しています。</div>
</main>
<footer><p><a href="/about/">このメディアについて</a> | <a href="/sources/">出典と検証の方法</a> | <a href="/disclaimer/">免責事項</a>{"".join(f' | <a href="{n["path"]}">{html.escape(n["label"])}</a>' for n in cfg.get("footerNav", cfg.get("extraNav", [])))} | <a href="https://seadice.win/">SEADICE</a> | &copy; SEADICE</p></footer>
</body>
</html>
'''
    outdir = Path(preview) if preview else ROOT / cfg["path"]
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "index.html").write_text(out)
    nf = (f'<!DOCTYPE html>\n<html lang="ja">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
          f'<title>ページが見つかりません | {html.escape(name)}</title>\n<meta name="robots" content="noindex">\n{favicon_tag(cfg, theme)}\n<style>{CSS % theme}{cfg.get("extraCss", "")}</style>\n</head>\n<body>\n'
          f'<nav class="top"><a href="https://seadice.win/" class="nav-logo">SEADICE</a><a href="/" class="r">{html.escape(name)}</a></nav>\n'
          f'<main><div class="hero"><h1>ページが見つかりません</h1><p class="lead">お探しのページは移動したか、削除された可能性があります。</p></div>'
          f'<div class="chips" aria-label="カテゴリ"><a class="chip" style="--c:var(--accent)" href="/">{html.escape(name)} のトップへ</a>'
          + "".join(f'<a class="chip" style="--c:{v["color"]}" href="{chref(n, v)}">{html.escape(n)}</a>' for n, v in cats.items()) +
          '</div></main>\n<footer><p><a href="/about/">このメディアについて</a> | <a href="https://seadice.win/">SEADICE</a> | &copy; SEADICE</p></footer>\n</body>\n</html>\n')
    (outdir / "404.html").write_text(nf)
    if preview:
        return print("preview:", outdir / "index.html")
    sm = ROOT / cfg["path"] / "sitemap.xml"
    s = sm.read_text() if sm.exists() else '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n</urlset>\n'
    urls = ([url] + [f"{url}{p['slug']}/" for p in posts] + [f"{url}{x}/" for x in ("about", "sources", "disclaimer")]
             + [url.rstrip("/") + n["path"] for n in cfg.get("extraNav", []) if not n["path"].startswith("http")])
    add = "".join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{latest_date}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.7</priority>\n  </url>\n' for u in urls if f"<loc>{u}</loc>" not in s)
    s = s.replace("</urlset>", add + "</urlset>") if add else s
    # 空のlastmod（記事0本の時期に作られた行）は無効なので、最新の記事日付（なければ今日）で埋める
    s = s.replace("<lastmod></lastmod>", f"<lastmod>{latest_date or seed}</lastmod>")
    sm.write_text(s)
    write_feed(cfg, posts, outdir)
    cat_urls = build_category_pages(cfg, posts, cats, images, types, theme, name, url)
    add2 = "".join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{latest_date}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.6</priority>\n  </url>\n' for u in cat_urls if f"<loc>{u}</loc>" not in s)
    if add2:
        cur = sm.read_text()
        sm.write_text(cur.replace("</urlset>", add2 + "</urlset>"))
    import seo
    n, pages = seo.apply(cfg, posts, images, favicon_tag(cfg, theme))
    import extras  # まとめページ・用語集・固定ページ・照合済み表示(設定ファイルがあるメディアだけ)
    xn, xb = extras.apply(cfg, posts, cats, images, types, theme, favicon_tag(cfg, theme), CSS % theme, card)
    import apps  # 公開済みアプリへの送客カードと、アプリから飛んでくる先の /apps/{id}/ (設定に apps があるメディアだけ)
    an, aurls = apps.apply(cfg, posts, cats, images, types, theme, favicon_tag(cfg, theme), CSS % theme, card)
    add3 = "".join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{latest_date}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.6</priority>\n  </url>\n'
                   for u in aurls if f"<loc>{u}</loc>" not in sm.read_text())
    if add3:
        sm.write_text(sm.read_text().replace("</urlset>", add3 + "</urlset>"))
    tn, turls = toolbox.apply(cfg, posts, theme, favicon_tag(cfg, theme), CSS % theme)  # 記事冒頭の「この記事と一緒に使える」と /tools/
    add4 = "".join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{latest_date}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.7</priority>\n  </url>\n'
                   for u in turls if f"<loc>{u}</loc>" not in sm.read_text())
    if add4:
        sm.write_text(sm.read_text().replace("</urlset>", add4 + "</urlset>"))
    if an:
        print(f"app cards: {an} articles, {len(aurls)} app pages")
    if tn:
        print(f"toolbox: {tn} articles, hub {turls or 'kept'}")
    import dailypick  # トップの日替わり1本(設定 dailyPick があるメディアだけ。readcheck より前に入れる)
    dailypick.apply(cfg, posts)
    import readcheck  # 読んだ記事のチェック(設定 readCheck があるメディアだけ。最後に作り直されたトップ・カテゴリにも入れる)
    readcheck.apply(cfg, posts)
    import sidenav  # 左の記事一覧(設定 sideIndex があるメディアだけ。全ページの最後に入れる)
    if (sn := sidenav.apply(cfg, posts, cats)):
        print(f"side index: {sn} pages")
    site_og(cfg)
    caption_links(cfg)
    if (bn := title_brand(cfg)):
        print(f"title brand: {bn} pages -> {cfg['titleName']}")
    print(f"built {cfg['path']}index.html ({len(posts)} posts), seo-patched {n} articles, {len(pages)} trust pages, {len(cat_urls)} category hubs"
          + (f", {xn} extra pages, {xb} verified badges" if xn or xb else ""))


def title_brand(cfg):
    """設定に titleName があるメディアは、<title> と og/twitter:title の「| メディア名」を titleName に差し替える。
    名前がよくある言葉で、検索やAIの要約で他と見分けにくいメディア用(例: 「AI時代の子育て（SEADICE）」)。何度実行しても同じ結果になる。"""
    tn, name = cfg.get("titleName"), cfg["name"]
    if not tn:
        return 0
    en, et = html.escape(name, quote=True), html.escape(tn, quote=True)
    def fix(t):
        if t.endswith(f"| {en}"):
            return t[: -len(en)] + et
        if t.endswith(f"|{en}"):
            return t[: -len(en)] + et
        if t.startswith(f"{en} |"):
            return et + t[len(en):]
        return t if et in t or not t else f"{t} | {et}"
    n = 0
    for f in (ROOT / cfg["path"]).rglob("*.html"):
        s = f.read_text()
        s2 = re.sub(r"(<title>)(.*?)(</title>)", lambda m: m[1] + fix(m[2]) + m[3], s, count=1)
        s2 = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")([^"]*)(")', lambda m: m[1] + fix(m[2]) + m[3], s2)
        if s2 != s:
            f.write_text(s2)
            n += 1
    return n


CAPLINK = "/*caplink*/.hero figcaption a{color:inherit;text-decoration:underline;text-underline-offset:2px}"


def caption_links(cfg):
    """写真の出典リンク（Photo: … / CC BY … / Wikimedia Commons）を、キャプションと同じ色＋下線にする。
    以前の photo.py は var(--link,#7dd3fc) で、--link の無い明るいテーマでは水色が背景に溶け、
    リンク色の指定が無いテンプレート（umbra 等）では暗い背景に既定の青が出ていた。"""
    for f in (ROOT / cfg["path"]).rglob("index.html"):
        t = f.read_text()
        if '<figure class="hero">' not in t or "/*caplink*/" in t:
            continue
        i = t.find("</head>")
        j = t.rfind("</style>", 0, i)
        if j < 0:
            continue
        f.write_text(t[:j] + CAPLINK + t[j:])


def site_og(cfg):
    """記事以外のページ(トップ・カテゴリ・用語集など)に、設定 ogImage のSNS共有画像を付ける。記事は写真を使う(seo.py)。"""
    og = cfg.get("ogImage")
    if not og:
        return
    src = og if og.startswith("http") else cfg["url"].rstrip("/") + og
    tag = f'<meta property="og:image" content="{src}">\n<meta name="twitter:image" content="{src}">\n'
    for f in (ROOT / cfg["path"]).rglob("index.html"):
        t = f.read_text()
        if 'property="og:image"' in t or 'property="og:type"' not in t:
            continue
        card = '<meta name="twitter:card" content="summary_large_image">\n'
        t = re.sub(r'<meta name="twitter:card" content="[^"]*">\n?', "", t, count=1)
        t = re.sub(r'(<meta property="og:type"[^>]*>\n?)', lambda m: m.group(1).rstrip("\n") + "\n" + card + tag, t, count=1)
        f.write_text(t)


def build_category_pages(cfg, posts, cats, images, types, theme, name, url):
    """カテゴリごとに独立URL(/category/{id}/)のハブページを作る。カテゴリ名での検索に個別評価を受けられるようにする。"""
    urls = []
    for n, v in cats.items():
        items = [p for p in posts if p["category"] == n]
        if not items:
            continue
        cdesc = v.get("desc", "")
        body = "".join(card(p, cats, images, types) for p in items)
        ttl = f"{n} | {name}"
        desc = html.escape(cdesc or f"{name}の「{n}」カテゴリの記事一覧。", quote=True)
        curl = f"{url}category/{v['id']}/"
        ld = json.dumps({"@context": "https://schema.org", "@graph": [
            {"@type": "CollectionPage", "name": ttl, "url": curl, "description": cdesc,
             "publisher": {"@type": "Organization", "@id": "https://seadice.win/#organization", "name": "SEADICE", "url": "https://seadice.win/"}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "HOME", "item": "https://seadice.win/"},
                {"@type": "ListItem", "position": 2, "name": name, "item": url},
                {"@type": "ListItem", "position": 3, "name": n, "item": curl}]}]}, ensure_ascii=False)
        out = f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(ttl)}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{curl}">
<meta property="og:title" content="{html.escape(ttl, quote=True)}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{curl}">
<meta property="og:type" content="website">
<meta name="robots" content="index,follow">
{favicon_tag(cfg, theme)}
<script type="application/ld+json">{ld}</script>
<style>{CSS % theme}{cfg.get("extraCss", "")}</style>
</head>
<body>
<nav class="top">
  <a href="https://seadice.win/" class="nav-logo">SEADICE</a>
  <a href="/" class="r">{html.escape(name)}</a>
</nav>
<main>
  <p style="font-size:12px;color:var(--muted);margin:0 0 16px"><a href="https://seadice.win/" style="color:var(--muted)">HOME</a> / <a href="/" style="color:var(--muted)">{html.escape(name)}</a> / {html.escape(n)}</p>
  <div class="hero"><h1>{html.escape(n)}</h1><p class="lead">{html.escape(cdesc)}</p></div>
  <div class="grid">{body}</div>
</main>
<footer><p><a href="/about/">このメディアについて</a> | <a href="/sources/">出典と検証の方法</a> | <a href="/disclaimer/">免責事項</a> | <a href="https://seadice.win/">SEADICE</a> | &copy; SEADICE</p></footer>
</body>
</html>
'''
        outdir = ROOT / cfg["path"] / "category" / v["id"]
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "index.html").write_text(out)
        urls.append(curl)
    return urls


if __name__ == "__main__":
    a = sys.argv[1:]
    build(a[0] if a else "research", a[a.index("--preview") + 1] if "--preview" in a else None)
