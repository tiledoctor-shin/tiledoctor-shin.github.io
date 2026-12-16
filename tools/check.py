#!/usr/bin/env python3
"""사이트 올리기 전 규칙 자동 검사. 사용: python3 tools/check.py  (저장소 루트에서)
통과하면 0, 하나라도 실패하면 1로 끝남. 새로 바뀐 사진은 _check_sheet.jpg 로 모아 보여줌(눈으로 확인용, 커밋 X)."""
import re, json, os, sys, subprocess
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
html = open('index.html', encoding='utf-8').read()
fails, warns = [], []
def fail(m): fails.append(m)
def warn(m): warns.append(m)

# 1. 상호·전화
NAME = '타일닥터'
if NAME not in html: fail(f'상호 "{NAME}" 없음')
if '신사장' in html: fail('옛 이름 "신사장" 남아 있음')
if '신문균' in html: fail('실명 "신문균" 남아 있음 (상호는 "타일닥터"만)')
if 'href="tel:01037836781"' not in html: fail('전화 버튼 tel:01037836781 없음')

# 2. 사이트에 넣지 않기로 한 문구
for w in ['가렸습니다', '가렸어요', '모자이크', '경력', '시공 건수', '누적']:
    if w in html: fail(f'금지 문구 "{w}" 있음')

# 3. 사례 데이터
m = re.search(r'const CASES=(\[.*?\]);', html, re.S)
if not m: sys.exit('CASES 못 찾음')
cases = json.loads(m.group(1))
TAGS = {'단차','물고임','크랙','파손','들뜸','솟음','누수','줄눈','배수','깨짐','구배','실리콘','오염','기타','시공불량','처짐','탈락','고난도','문걸림'}
ids, photos_all = set(), []
for c in cases:
    cid = c.get('id', '?')
    for k in ['id','apt','space','date','tag','problem','fix','photos']:
        if not c.get(k): fail(f'{cid}: {k} 비어 있음')
    if cid in ids: fail(f'{cid}: id 중복')
    ids.add(cid)
    if not re.fullmatch(r'20\d\d\.(0[1-9]|1[0-2])', c.get('date','')): fail(f'{cid}: 날짜 형식(YYYY.MM) 아님')
    if c.get('tag') not in TAGS: warn(f'{cid}: 처음 보는 태그 "{c.get("tag")}"')
    text = ' '.join(str(c.get(k,'')) for k in ['apt','space','problem','cause','fix'])
    if re.search(r'\d+\s*동|\d+\s*호|\d{3,4}-\d{3,4}', text): fail(f'{cid}: 동·호수로 보이는 글자 "{text}"')
    ph = c.get('photos') or []
    labs = [l for _, l in ph]
    if '전' in labs and labs[0] != '전': fail(f'{cid}: 보수 전 사진이 있는데 첫 사진이 아님')
    if '전' not in labs and not c.get('note'): fail(f'{cid}: 보수 전 사진이 없으면 note(하자 설명 띠)=true 필요')
    for p, lab in ph:
        if lab not in ('전','중','후'): fail(f'{cid}: 라벨 "{lab}" (전/중/후만)')
        photos_all.append(p)
        f = f'p/{p}.jpg'
        if not os.path.exists(f): fail(f'{cid}: 사진 파일 없음 {f}'); continue
        w, h = Image.open(f).size
        if max(w, h) > 1000: fail(f'{f}: 긴 변 {max(w,h)}px (1000 이하)')
    if ph and not any(l == '후' for _, l in ph): warn(f'{cid}: "보수 후" 사진 없음')
    if c.get('pair'):  # 전·후 맞춘 사진(Pxx_pb, Pxx_pa)
        for k in ('pb','pa'):
            f = f'p/{cid}_{k}.jpg'; photos_all.append(f'{cid}_{k}')
            if not os.path.exists(f): fail(f'{cid}: 맞춘 사진 없음 {f}')
            elif max(Image.open(f).size) > 1000: fail(f'{f}: 긴 변 1000 넘음')
# 3-1. 목록용 작은 사진·HTML 미리 쓰기·검색 등록 파일 (tools/build.py 로 만듦)
for p in set(photos_all):
    if not os.path.exists(f't/{p}.webp'): fail(f't/{p}.webp 없음 → python3 tools/build.py 실행'); break
pre = re.search(r'<!--CASES:START-->(.*?)<!--CASES:END-->', html, re.S)
if not pre: fail('사례 미리 쓰기 자리(<!--CASES:START-->) 없음')
elif pre.group(1).count('<article class="case">') != len(cases): fail('HTML에 미리 쓴 사례 수가 CASES와 다름 → python3 tools/build.py 실행')
for f in ['robots.txt', 'sitemap.xml']:
    if not os.path.exists(f): fail(f'{f} 없음')
if 'application/ld+json' not in html: fail('검색용 업체 정보(ld+json) 없음')
unused = set(x[:-4] for x in os.listdir('p') if x.endswith('.jpg')) - set(photos_all)
if unused: warn(f'안 쓰는 사진 파일: {sorted(unused)}')

# 4. 사진이 바뀌었으면 캐시 번호(?v=)도 올렸는지
v = re.search(r"\.jpg\?v=(\d+)", html)
if not v: fail('사진 주소에 ?v= 캐시 번호 없음')
else:
    try:
        old = subprocess.run(['git','show','HEAD:index.html'], capture_output=True, text=True).stdout
        ov = re.search(r"\.jpg\?v=(\d+)", old)
        changed = subprocess.run(['git','status','--porcelain','p/'], capture_output=True, text=True).stdout.split('\n')
        changed = [l[3:] for l in changed if l.strip()]
        raw = [l for l in subprocess.run(['git','status','--porcelain','p/'], capture_output=True, text=True).stdout.split('\n') if l.strip()]
        modified = [l for l in raw if 'M' in l[:2]]  # 기존 사진을 고친 경우만 캐시 번호 필요(새 사진·삭제는 불필요)
        if modified and ov and ov.group(1) == v.group(1): fail(f'기존 사진 {len(modified)}개 바뀌었는데 ?v={v.group(1)} 그대로')
        # 바뀐 사진 모아보기(기록판·동호수 남았는지 눈으로 확인)
        imgs = [Image.open(x).convert('RGB') for x in changed if x.endswith('.jpg') and os.path.exists(x)]
        if imgs:
            th = [i.copy() for i in imgs]
            for t in th: t.thumbnail((300, 300))
            cols = 6; rows = (len(th)+cols-1)//cols
            sheet = Image.new('RGB', (cols*310, rows*310), 'white')
            for i, t in enumerate(th): sheet.paste(t, ((i%cols)*310, (i//cols)*310))
            sheet.save('_check_sheet.jpg'); warn(f'바뀐 사진 {len(imgs)}장 → _check_sheet.jpg 눈으로 확인(기록판·동호수·모자이크)')
    except Exception as e:
        warn(f'git 비교 못 함: {e}')

print(f'사례 {len(cases)}건, 사진 {len(photos_all)}장')
for w in warns: print('주의:', w)
for f in fails: print('실패:', f)
print('결과:', '통과' if not fails else f'실패 {len(fails)}개')
sys.exit(1 if fails else 0)
