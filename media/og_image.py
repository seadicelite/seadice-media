#!/usr/bin/env python3
"""メディアのトップ・カテゴリ等のSNS共有画像（1200x630 JPG）を、テーマ色・ピクトグラム・名前・キャッチから作る。
使い方: python3 media/og_image.py <slug> [<slug> ...]
sites/{slug}/og.jpg を書き出し、media/{slug}.json に "ogImage": "/og.jpg" が無ければ足す（build.py の site_og が使う）。
記事ページは各記事の写真を使うので対象外。描画は手元の Chrome（playwright）。1回作れば再実行は不要。"""
import html, json, re, sys
from pathlib import Path

import favicon
from build import DEFAULT_THEME

ROOT = Path(__file__).resolve().parent.parent


def split_tagline(t):
    """'Learn how to learn. 独学のしかたを…' → ('Learn how to learn.', '独学のしかたを…')"""
    m = re.match(r"^([A-Za-z][\x20-\x7E]*?[.?!])\s+(.+)$", t or "")
    if m:
        return m[1], m[2]
    if t and re.fullmatch(r"[\x20-\x7E]+", t):
        return t, ""
    return "", t or ""


def page(cfg):
    th = {**DEFAULT_THEME, **cfg.get("theme", {})}
    en, ja = split_tagline(cfg.get("tagline", ""))
    picto = favicon.PICTO.get(cfg["slug"], '<circle cx="12" cy="12" r="8.5"/>')
    host = cfg["url"].split("//")[1].rstrip("/")
    E = html.escape
    return f"""<!doctype html><html lang="ja"><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1200px;height:630px;background:{th['bg']};color:{th['text']};font-family:"Hiragino Sans","Hiragino Kaku Gothic ProN",sans-serif;
 padding:72px 88px;display:flex;flex-direction:column;border-top:10px solid {th['accent']}}}
.k{{display:flex;align-items:center;gap:20px;font:600 22px/1 Menlo,monospace;letter-spacing:.18em;text-transform:uppercase;color:{th['accent']}}}
.k svg{{width:64px;height:64px;fill:none;stroke:{th['accent']};stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}}
h1{{font-weight:800;font-size:{112 if len(cfg['name']) <= 8 else 88}px;line-height:1.15;letter-spacing:.02em;margin:44px 0 22px}}
p{{font-size:34px;line-height:1.5;font-weight:600;opacity:.82;max-width:1000px}}
.f{{margin-top:auto;display:flex;justify-content:space-between;border-top:1px solid {th['text']}33;padding-top:22px;font:600 22px/1 Menlo,monospace;letter-spacing:.2em;opacity:.7}}
</style><body><div class="k"><svg viewBox="0 0 24 24">{picto}</svg>{E(en)}</div><h1>{E(cfg['name'])}</h1><p>{E(ja)}</p>
<div class="f"><span>SEADICE</span><span>{E(host)}</span></div></body></html>"""


def main(slugs):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 1200, "height": 630})
        for slug in slugs:
            cf = ROOT / "media" / f"{slug}.json"
            cfg = json.loads(cf.read_text())
            cfg.setdefault("slug", slug)
            out = ROOT / cfg["path"] / "og.jpg"
            pg.set_content(page(cfg))
            pg.screenshot(path=str(out), type="jpeg", quality=85)
            if not cfg.get("ogImage"):
                s = cf.read_text()
                s = re.sub(r'\n}\s*$', ',\n  "ogImage": "/og.jpg"\n}\n', s, count=1)
                json.loads(s)
                cf.write_text(s)
            print(out.relative_to(ROOT), out.stat().st_size // 1024, "KB")
        b.close()


if __name__ == "__main__":
    main(sys.argv[1:])
