#!/usr/bin/env python3
"""사례를 고친 뒤 올리기 전에 실행: python3 tools/build.py  (저장소 루트에서)
1) 목록용 작은 사진(t/*.webp) 만들기 — 휴대폰에서 빨리 뜨게 (원본 p/*.jpg는 크게 보기용)
2) 사례 목록을 HTML에 미리 써 넣기 — 네이버·구글 검색 로봇이 사례 글을 읽을 수 있게
3) sitemap.xml 날짜 갱신
그다음 python3 tools/check.py 로 검사."""
import re, json, os, html as H, datetime
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
src = open('index.html', encoding='utf-8').read()
cases = json.loads(re.search(r'const CASES=(\[.*?\]);', src, re.S).group(1))
V = re.search(r"\.jpg\?v=(\d+)", src).group(1)
TW = 640  # 작은 사진 가로 최대(px)

# 1) 작은 사진
os.makedirs('t', exist_ok=True)
need = set()
for c in cases:
    for p, _ in c['photos']: need.add(p)
    if c.get('pair'): need |= {c['id'] + '_pb', c['id'] + '_pa'}
made = 0
for n in sorted(need):
    s, d = f'p/{n}.jpg', f't/{n}.webp'
    if not os.path.exists(s): continue
    if os.path.exists(d) and os.path.getmtime(d) >= os.path.getmtime(s): continue
    im = Image.open(s).convert('RGB')
    if im.width > TW: im = im.resize((TW, round(im.height * TW / im.width)), Image.LANCZOS)
    im.save(d, 'WEBP', quality=74, method=4); made += 1
for f in os.listdir('t'):  # 안 쓰는 작은 사진 정리
    if f.endswith('.webp') and f[:-5] not in need: os.remove(f't/{f}')

# 2) 사례 목록 미리 쓰기 (index.html 안의 JS card()와 같은 모양)
esc = lambda s: H.escape(str(s), quote=True)
ST = {'전': ('보수 전', ''), '중': ('작업 중', ''), '후': ('보수 후', ' after')}
LAST = max((c.get('added', '') for c in cases), default='')
def img(n, alt):
    return (f'<img loading="lazy" src="t/{esc(n)}.webp?v={V}" data-full="p/{esc(n)}.jpg?v={V}" '
            f'onerror="this.onerror=null;this.src=this.dataset.full" alt="{esc(alt)}">')
def card(c):
    ph = c['photos']; n = len(ph); pair = n >= 2; out = ['<article class="case">']
    def fig(p, l, k):
        s = ST[l]; p = c['id'] + '_' + k if c.get('pair') else p
        return f'<figure>{img(p, c["apt"]+" "+c["space"]+" "+s[0])}<span class="stage{s[1]}">{s[0]}</span></figure>'
    if pair: out.append('<div class="pair">' + fig(*ph[0], 'pb') + fig(*ph[-1], 'pa') + '</div>')
    out.append(f'<div class="reel{" hide" if pair else ""}"><div class="track">')
    for i, (p, l) in enumerate(ph):
        s = ST[l]
        cap = f'<p class="cap"><b>하자</b>{esc(c["problem"])}</p>' if i == 0 else ''
        out.append(f'<figure>{img(p, c["apt"]+" "+c["space"]+" "+s[0])}<span class="stage{s[1]}">{s[0]}</span>{cap}</figure>')
    out.append('</div><div class="dots">' + ''.join('<i class="on"></i>' if i == 0 else '<i></i>' for i in range(n)) + '</div>')
    out.append('<button class="arrow prev" aria-label="이전 사진">‹</button><button class="arrow next" aria-label="다음 사진">›</button></div>')
    new = '<span class="new">NEW</span>' if LAST and c.get('added') == LAST else ''
    out.append(f'<p class="meta">{new}{esc(c["apt"])} · {esc(c["space"])} · {esc(c["date"])}</p><h2>{esc(c["problem"])}</h2>')
    dl = (f'<dt>원인</dt><dd>{esc(c["cause"])}</dd>' if c.get('cause') else '') + f'<dt>보수</dt><dd>{esc(c["fix"])}</dd>'
    out.append(f'<dl>{dl}</dl></article>')
    return ''.join(out)
order = sorted(cases, key=lambda c: c.get('added') != LAST)  # 최근 올린 사례 먼저(JS와 같음)
static = ''.join(card(c) for c in order)
a, b = '<!--CASES:START-->', '<!--CASES:END-->'
src = re.sub(re.escape(a) + '.*?' + re.escape(b), lambda m: a + static + b, src, flags=re.S)
open('index.html', 'w', encoding='utf-8').write(src)

# 3) sitemap 날짜
today = datetime.date.today().isoformat()
open('sitemap.xml', 'w', encoding='utf-8').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f'<url><loc>https://tiledoctor-shin.github.io/</loc><lastmod>{today}</lastmod></url>\n</urlset>\n')
print(f'작은 사진 새로 {made}장, 사례 {len(cases)}건 HTML에 넣음, sitemap {today}')
