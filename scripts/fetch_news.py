#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""삼성 라이온즈 실시간 뉴스 수집 → lions-web/news-data.json

- 표준 라이브러리만 사용합니다 (pip 설치 불필요).
- 공개 RSS만 읽습니다: Google 뉴스 RSS(한국어, "삼성 라이온즈" 검색) + 연합뉴스 스포츠 RSS.
- 화보·포토 기사는 제목 기준으로 제외하고, 같은 기사는 중복 제거합니다.
- 썸네일: 구글 뉴스 기사 링크를 원문 주소로 풀어(batchexecute) 원문 페이지의
  og:image / twitter:image 를 읽고, 실제로 이미지 응답이 오는 URL 인지 확인한 뒤 넣습니다.
  로고·기본 이미지·깨진 URL 이거나 확인에 실패하면 빈 값으로 두고 화면에는 텍스트만 표시합니다.
- 인기순은 실제 조회수 순위가 아니라 피드 노출(관련도) 순서입니다 (가짜 조회수 만들지 않음).
- 네트워크가 모두 실패하면 기존 news-data.json 을 덮어쓰지 않고 종료 코드 1로 끝냅니다.
"""
import concurrent.futures
import gzip
import html
import json
import os
import re
import ssl
import struct
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, '..'))
OUT_PATH = os.path.join(REPO_ROOT, 'news-data.json')

RSS_UA = 'Mozilla/5.0 (compatible; SamsungLionsHubNewsBot/1.0; +https://mathjammin0609.github.io/samsung-lions/)'
# 기사 페이지·썸네일 확인용: 일반 브라우저 UA (구글 뉴스/언론사가 봇 UA 를 막는 경우가 있어)
BROWSER_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
PAGE_HEADERS = {
    'User-Agent': BROWSER_UA,
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'ko-KR,ko;q=0.9,en;q=0.8',
}
IMAGE_HEADERS = {
    'User-Agent': BROWSER_UA,
    'Accept': 'image/avif,image/webp,image/png,image/*;q=0.8,*/*;q=0.5',
}

GOOGLE_QUERIES = [
    '"삼성 라이온즈"',
    '삼성라이온즈',
]
GOOGLE_URL = 'https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko'
GOOGLE_BATCHEXECUTE = 'https://news.google.com/_/DotsSplashUi/data/batchexecute'
YONHAP_SPORTS_URL = 'https://www.yna.co.kr/rss/sports.xml'

# 화보·포토 기사 제외 (제목 기준)
PHOTO_RE = re.compile(
    r'화보|포토|\[\s*사진\s*\]|\[\s*사진|사진\s*\]|사진\s*뉴스|사진\s*기사|사진으로|포토뉴스|photo|gallery',
    re.IGNORECASE,
)

# 기사 사진이 아닌 사이트 로고·기본 이미지로 흔히 쓰이는 URL 패턴
PLACEHOLDER_IMG_RE = re.compile(
    r'logo|favicon|sprite|blank|no[-_]?image|placeholder|spacer|pixel|'
    r'/common/meta/|meta_mt_sns|snslogotrans|/icons?/|default[-_]?(?:img|image|thumb)|og_default',
    re.IGNORECASE,
)

MAX_LATEST = 100          # 호환용 latest 상한 (v42: 40 → 100)
MAX_POPULAR = 30
POPULAR_WINDOW_DAYS = 7
BY_DATE_KEEP_DAYS = 30    # 날짜별 by_date 는 최근 30일만 유지

# 썸네일 확인은 기사당 최대 4개 요청(구글 페이지 → batchexecute → 원문 페이지 → 이미지 확인)이라
# 요청당 타임아웃을 짧게 두고, 동시에 6개씩 처리합니다.
THUMB_TIMEOUT = 5
THUMB_WORKERS = 6
THUMB_ATTEMPTS = 3
ARTICLE_HTML_LIMIT = 160 * 1024
IMAGE_PROBE_BYTES = 32 * 1024


def http_get(url, timeout=20, headers=None, data=None, limit=None, context=None):
    hdrs = headers or {'User-Agent': RSS_UA, 'Accept': 'application/rss+xml, application/xml, text/xml, */*'}
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout, context=context) as res:
        raw = res.read(limit) if limit else res.read()
        if (res.headers.get('Content-Encoding') or '').lower() == 'gzip':
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return raw


def http_get_retry(url, timeout=THUMB_TIMEOUT, headers=None, data=None, limit=None, context=None,
                   attempts=THUMB_ATTEMPTS, backoff=1.2):
    """429/5xx/일시적 네트워크 오류는 짧게 기다렸다 다시 시도"""
    last = None
    for i in range(attempts):
        try:
            return http_get(url, timeout=timeout, headers=headers, data=data, limit=limit, context=context)
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (408, 429, 500, 502, 503, 504):
                raise
        except Exception as e:  # noqa: BLE001
            last = e
            if isinstance(getattr(e, 'reason', None), ssl.SSLCertVerificationError):
                raise
        if i < attempts - 1:
            time.sleep(backoff * (i + 1))
    raise last


def clean_text(s):
    s = html.unescape(s or '')
    s = re.sub(r'<[^>]+>', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def parse_date(text):
    text = (text or '').strip()
    if not text:
        return None
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    for fmt in ('%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%d %H:%M:%S%z', '%Y-%m-%dT%H:%M:%SZ', '%Y-%m-%d %H:%M:%S'):
        try:
            dt = datetime.strptime(text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            continue
    return None


def norm_key(title):
    t = unicodedata.normalize('NFKC', title or '').lower()
    return re.sub(r'[^0-9a-z가-힣]+', '', t)


def title_looks_like_photo(title):
    return bool(PHOTO_RE.search(title or ''))


def rss_image(it):
    """RSS item 에 이미 media:content / enclosure 이미지가 있으면 사용 (연합뉴스 등)"""
    for ch in it:
        tag = ch.tag.split('}')[-1].lower()
        if tag not in ('content', 'thumbnail', 'enclosure'):
            continue
        url = (ch.attrib.get('url') or '').strip()
        ctype = (ch.attrib.get('type') or 'image').lower()
        if url and ctype.startswith('image'):
            return url
    return ''


def parse_google(query):
    url = GOOGLE_URL.format(q=urllib.parse.quote(query))
    data = http_get(url)
    root = ET.fromstring(data)
    out = []
    for it in root.findall('.//item'):
        title = clean_text(it.findtext('title'))
        link = (it.findtext('link') or '').strip()
        if not title or not link:
            continue
        source = clean_text(it.findtext('source'))
        if source and title.endswith(' - ' + source):
            title = title[: -(len(source) + 3)].strip()
        elif ' - ' in title:
            head, tail = title.rsplit(' - ', 1)
            if 1 <= len(tail) <= 24 and not re.search(r'[.!?]$', tail):
                title = head.strip()
                source = source or tail.strip()
        # 구글 뉴스 RSS 자체에는 썸네일이 거의 없다 → 원문 페이지에서 따로 찾는다
        desc = clean_text(it.findtext('description'))
        out.append({
            'title': title,
            'source': source or '구글 뉴스',
            'link': link,
            'published': parse_date(it.findtext('pubDate')),
            'thumb': rss_image(it),
            'desc': desc,
            'feed': 'google',
            '_order': len(out),
        })
    return out


def parse_yonhap():
    data = http_get(YONHAP_SPORTS_URL)
    root = ET.fromstring(data)
    out = []
    for it in root.findall('.//item'):
        title = clean_text(it.findtext('title'))
        link = (it.findtext('link') or '').strip()
        desc = clean_text(it.findtext('description'))
        if not title or not link:
            continue
        # 야구/라이온즈 관련 기사만
        if '라이온즈' not in title and '라이온즈' not in desc:
            continue
        out.append({
            'title': title,
            'source': '연합뉴스',
            'link': link,
            'published': parse_date(it.findtext('pubDate')),
            'thumb': rss_image(it),
            'desc': desc,
            'feed': 'yonhap',
            '_order': len(out),
        })
    return out


# ---------------------------------------------------------------------------
# 썸네일 찾기: 구글 뉴스 링크 → 원문 URL → og:image / twitter:image → 실제 이미지 확인
# ---------------------------------------------------------------------------

def _deescape(u):
    # batchexecute 응답은 이중 JSON 문자열이라 백슬래시가 겹칠 수 있다 (\\u003d, \/ 등)
    u = re.sub(r'\\+u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), u or '')
    u = re.sub(r'\\+/', '/', u)
    return u.strip()


def resolve_article_url(link, timeout=THUMB_TIMEOUT):
    """news.google.com/rss/articles/... 링크를 실제 언론사 기사 URL 로 변환한다.

    구글 뉴스의 새 기사 ID 는 URL 을 담지 않은 불투명 ID 라서, 기사 페이지의
    data-n-a-id / data-n-a-ts / data-n-a-sg 를 읽어 batchexecute 로 원문 주소를 받는다.
    """
    link = (link or '').strip()
    if not link:
        return ''
    parts = urllib.parse.urlsplit(link)
    if parts.netloc != 'news.google.com' or '/articles/' not in parts.path:
        return link

    q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
         if k not in ('hl', 'gl', 'ceid')]
    q += [('hl', 'ko'), ('gl', 'KR'), ('ceid', 'KR:ko')]
    page_url = urllib.parse.urlunsplit((parts.scheme or 'https', parts.netloc, parts.path,
                                        urllib.parse.urlencode(q), ''))
    page = http_get_retry(page_url, timeout=timeout, headers=PAGE_HEADERS).decode('utf-8', 'replace')
    aid = re.search(r'data-n-a-id="([^"]+)"', page)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page)
    sg = re.search(r'data-n-a-sg="([^"]+)"', page)
    if not (aid and ts and sg):
        return ''

    inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
             '"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]'
             % (aid.group(1), ts.group(1), sg.group(1)))
    freq = '[[["Fbv4je",%s]]]' % json.dumps(inner, ensure_ascii=False)
    post_headers = dict(PAGE_HEADERS)
    post_headers.update({
        'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
        'Origin': 'https://news.google.com',
        'Referer': page_url,
    })
    body = http_get_retry(GOOGLE_BATCHEXECUTE, timeout=timeout, headers=post_headers,
                          data=('f.req=' + urllib.parse.quote(freq)).encode('utf-8')).decode('utf-8', 'replace')
    m = re.search(r'\[\\"garturlres\\",\\"(.*?)\\"', body)
    if not m:
        return ''
    real = _deescape(m.group(1))
    if not re.match(r'^https?://', real, re.I):
        return ''
    return real


def fetch_article_html(url, timeout=THUMB_TIMEOUT):
    try:
        return http_get_retry(url, timeout=timeout, headers=PAGE_HEADERS, limit=ARTICLE_HTML_LIMIT, attempts=2)
    except urllib.error.URLError as e:
        # 일부 지방 언론사는 인증서 체인이 잘못돼 있어(예: idomin.com) 메타데이터만 읽을 때는 한 번 더 시도
        if isinstance(getattr(e, 'reason', None), ssl.SSLCertVerificationError) or 'CERTIFICATE_VERIFY_FAILED' in str(e):
            return http_get_retry(url, timeout=timeout, headers=PAGE_HEADERS, limit=ARTICLE_HTML_LIMIT,
                                  context=ssl._create_unverified_context(), attempts=2)
        raise


def decode_html(raw):
    head = raw[:4096].decode('ascii', 'ignore')
    m = re.search(r'charset\s*=\s*["\']?([a-zA-Z0-9_-]+)', head, re.I)
    enc = (m.group(1).lower() if m else 'utf-8')
    if enc in ('euc-kr', 'euc_kr', 'ks_c_5601-1987', 'cp949', 'ms949'):
        enc = 'cp949'
    for e in (enc, 'utf-8', 'cp949'):
        try:
            return raw.decode(e)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode('utf-8', 'replace')


def normalize_image_url(u, base):
    u = html.unescape((u or '').strip()).strip('"\' ')
    if not u or u.startswith('data:') or u.startswith('javascript:'):
        return ''
    if u.startswith('//'):
        u = 'https:' + u
    elif not re.match(r'^https?://', u, re.I):
        u = urllib.parse.urljoin(base, u)
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if not u.startswith('https://') or len(u) > 2000:
        return ''
    return u


META_IMAGE_KEYS = ('og:image', 'og:image:url', 'og:image:secure_url', 'twitter:image', 'twitter:image:src', 'image')


def extract_image_candidates(page, base):
    """원문 HTML 의 <head> 에서 og:image · twitter:image · link[rel=image_src] 후보를 순서대로 뽑는다."""
    head = page[:120000]
    found = []
    meta_re = re.compile(r'<meta\b[^>]*>', re.I)
    attr_re = re.compile(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*("([^"]*)"|\'([^\']*)\'|([^\s"\'>]+))')
    by_key = {}
    for m in meta_re.finditer(head):
        tag = m.group(0)
        attrs = {}
        for a in attr_re.finditer(tag):
            val = a.group(3) if a.group(3) is not None else (a.group(4) if a.group(4) is not None else (a.group(5) or ''))
            attrs[a.group(1).lower()] = val
        key = (attrs.get('property') or attrs.get('name') or attrs.get('itemprop') or '').strip().lower()
        content = attrs.get('content') or attrs.get('value') or ''
        if key in META_IMAGE_KEYS and content:
            by_key.setdefault(key, []).append(content)
    for key in META_IMAGE_KEYS:
        for raw in by_key.get(key, []):
            u = normalize_image_url(raw, base)
            if u and u not in found:
                found.append(u)
    for m in re.finditer(r'<link\b[^>]*>', head, re.I):
        tag = m.group(0)
        if re.search(r'rel\s*=\s*["\']?image_src', tag, re.I):
            hm = re.search(r'href\s*=\s*["\']([^"\']+)["\']', tag, re.I)
            if hm:
                u = normalize_image_url(hm.group(1), base)
                if u and u not in found:
                    found.append(u)
    return found


def image_dims(b):
    if b[:8] == b'\x89PNG\r\n\x1a\n' and len(b) >= 24:
        w, h = struct.unpack('>II', b[16:24])
        return 'png', w, h
    if b[:2] == b'\xff\xd8':
        i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF:
                i += 1
                continue
            mark = b[i + 1]
            if mark in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack('>HH', b[i + 5:i + 9])
                return 'jpg', w, h
            if mark in (0xD8, 0xD9) or 0xD0 <= mark <= 0xD7:
                i += 2
                continue
            if i + 3 >= len(b):
                break
            seg = struct.unpack('>H', b[i + 2:i + 4])[0]
            i += 2 + seg
        return 'jpg', None, None
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        if b[12:16] == b'VP8X' and len(b) >= 30:
            return 'webp', 1 + int.from_bytes(b[24:27], 'little'), 1 + int.from_bytes(b[27:30], 'little')
        if b[12:16] == b'VP8 ' and len(b) >= 30:
            w, h = struct.unpack('<HH', b[26:30])
            return 'webp', w & 0x3FFF, h & 0x3FFF
        if b[12:16] == b'VP8L' and len(b) >= 25:
            bits = int.from_bytes(b[21:25], 'little')
            return 'webp', (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        return 'webp', None, None
    if b[:6] in (b'GIF87a', b'GIF89a') and len(b) >= 10:
        w, h = struct.unpack('<HH', b[6:10])
        return 'gif', w, h
    return 'unknown', None, None


def probe_image(url, timeout=THUMB_TIMEOUT):
    """이미지 URL 이 실제로 image/* 응답을 주고, 작은 아이콘·HTML 오류 페이지가 아닌지 확인."""
    req = urllib.request.Request(url, headers=IMAGE_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            ct = (res.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            raw = res.read(IMAGE_PROBE_BYTES)
    except Exception:  # noqa: BLE001
        return False
    if not ct.startswith('image/'):
        return False
    if raw[:1] == b'<' or b'<html' in raw[:512].lower():
        return False
    if len(raw) < 800:
        return False
    _fmt, w, h = image_dims(raw)
    if w and h and (w < 100 or h < 50):
        return False
    return True


def fetch_thumb_for(link, timeout=THUMB_TIMEOUT):
    """기사 하나의 대표 이미지 URL 을 찾는다. 실패하면 빈 문자열 (예외를 밖으로 던지지 않음)."""
    try:
        real = resolve_article_url(link, timeout=timeout)
    except Exception as e:  # noqa: BLE001
        return link, '', 'resolve_error:%s' % type(e).__name__
    if not real:
        return link, '', 'resolve_failed'
    try:
        raw = fetch_article_html(real, timeout=timeout)
    except Exception as e:  # noqa: BLE001
        return link, '', 'page_error:%s' % type(e).__name__
    page = decode_html(raw)
    for cand in extract_image_candidates(page, real)[:3]:
        if PLACEHOLDER_IMG_RE.search(cand):
            continue
        if probe_image(cand, timeout=timeout):
            return link, cand, 'ok'
    return link, '', 'no_image'


def resolve_thumbs(links, cached=None, timeout=THUMB_TIMEOUT):
    """링크 목록 → {link: thumb_url}. cached(이전 실행의 thumb)가 있으면 그대로 재사용한다."""
    cached = cached or {}
    thumbs = {}
    pending = []
    for link in links:
        if cached.get(link):
            thumbs[link] = cached[link]
        else:
            thumbs[link] = ''
            if link not in pending:
                pending.append(link)
    if pending:
        with concurrent.futures.ThreadPoolExecutor(max_workers=THUMB_WORKERS) as pool:
            futs = [pool.submit(fetch_thumb_for, link, timeout) for link in pending]
            for fut in concurrent.futures.as_completed(futs):
                try:
                    link, thumb, _status = fut.result()
                except Exception:  # noqa: BLE001
                    continue
                thumbs[link] = thumb
    # 같은 이미지가 서로 다른 기사 여러 개에 붙으면 기사 사진이 아닌 사이트 기본 이미지로 보고 버린다
    counts = {}
    for link in links:
        u = thumbs.get(link)
        if u:
            counts[u] = counts.get(u, 0) + 1
    for link in list(thumbs):
        if thumbs[link] and counts.get(thumbs[link], 0) > 1:
            thumbs[link] = ''
    return thumbs


def public_item(it, thumb):
    dt_utc = it['published'].astimezone(timezone.utc)
    dt_kst = dt_utc.astimezone(KST)
    out = {
        'title': it['title'],
        'source': it['source'],
        'link': it['link'],
        'published_at': dt_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'published_kst': dt_kst.strftime('%m.%d %H:%M'),
        'thumb': thumb,
    }
    # 구글 뉴스 피드 노출·관련도 순위 (1이 가장 위). 연합뉴스 단독 기사 등 피드 순위가 없는 기사는 생략.
    if it.get('pop_rank') is not None:
        out['pop_rank'] = int(it['pop_rank'])
    return out


def public_dt(item):
    """저장된 public 기사 dict 에서 발행 시각(UTC)을 복원한다."""
    s = (item.get('published_at') or '').strip()
    if s:
        try:
            return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        except Exception:
            dt = parse_date(s)
            if dt:
                return dt
    m = re.match(r'^(\d{1,2})\.(\d{1,2})\s+(\d{1,2}):(\d{2})$', (item.get('published_kst') or '').strip())
    if m:
        now_kst = datetime.now(timezone.utc).astimezone(KST)
        year = now_kst.year
        month = int(m.group(1))
        if month - now_kst.month > 6:
            year -= 1
        try:
            return datetime(year, month, int(m.group(2)), int(m.group(3)), int(m.group(4)),
                            tzinfo=KST).astimezone(timezone.utc)
        except Exception:
            return None
    return None


def public_kst_date(item):
    dt = public_dt(item)
    return dt.astimezone(KST).strftime('%Y-%m-%d') if dt else ''


def item_key(it):
    link = (it.get('link') or '').strip()
    if link:
        return 'L:' + link
    return 'T:' + norm_key(it.get('title') or '')


def old_by_date(old_data):
    """기존 news-data.json 에서 날짜별 기사 사본을 꺼낸다.

    by_date 가 있으면 그대로, 없으면(v41 이전 데이터) latest/popular 를 KST 날짜별로 묶어 이관한다.
    """
    out = {}
    if not isinstance(old_data, dict):
        return out
    bd = old_data.get('by_date')
    if isinstance(bd, dict) and bd:
        for d, arr in bd.items():
            if not re.match(r'^\d{4}-\d{2}-\d{2}$', str(d)) or not isinstance(arr, list):
                continue
            items = [dict(x) for x in arr if isinstance(x, dict) and x.get('title') and x.get('link')]
            if items:
                out[d] = items
        return out
    for field in ('latest', 'popular'):
        for it in old_data.get(field) or []:
            if not isinstance(it, dict) or not it.get('title') or not it.get('link'):
                continue
            d = public_kst_date(it)
            if not d:
                continue
            bucket = out.setdefault(d, [])
            if any(item_key(x) == item_key(it) for x in bucket):
                continue
            # 예전 데이터에는 피드 노출 순위가 없으므로 pop_rank 는 넣지 않는다 (인기순에서는 뒤에 최신순으로 붙는다)
            bucket.append(dict(it))
    return out


def merge_day(old_items, new_items):
    """같은 날짜 기사 합치기 — 새 수집분이 우선, 썸네일·pop_rank 는 비어 있으면 예전 값 유지."""
    by_key = {}
    for it in old_items:
        k = item_key(it)
        if k and k not in by_key:
            by_key[k] = dict(it)
    for it in new_items:
        k = item_key(it)
        if not k:
            continue
        cur = dict(it)
        prev = by_key.get(k)
        if prev:
            if not cur.get('thumb') and prev.get('thumb'):
                cur['thumb'] = prev['thumb']
            if cur.get('pop_rank') is None and prev.get('pop_rank') is not None:
                cur['pop_rank'] = prev['pop_rank']
        by_key[k] = cur
    arr = list(by_key.values())
    arr.sort(key=lambda x: x.get('published_at') or '', reverse=True)
    return arr


def build(old_data=None):
    raw = []
    errors = []
    for q in GOOGLE_QUERIES:
        try:
            raw.extend(parse_google(q))
        except Exception as e:  # noqa: BLE001
            errors.append('google[%s]: %s' % (q, e))
    try:
        raw.extend(parse_yonhap())
    except Exception as e:  # noqa: BLE001
        errors.append('yonhap: %s' % e)

    # 사진 기사 제외 + 같은 기사 중복 제거 + 발행시각 없는 항목 제외
    photo_out = 0
    seen = set()
    items = []
    for it in raw:
        if title_looks_like_photo(it['title']):
            photo_out += 1
            continue
        if not it.get('published'):
            continue
        key = norm_key(it['title'])
        if not key or key in seen:
            continue
        seen.add(key)
        items.append(it)

    if not items:
        raise RuntimeError('수집된 기사가 없습니다: ' + '; '.join(errors))

    # 인기순(노출·관련도) 순위: 실제 조회수 순위를 공개 RSS 로 얻을 수 없어,
    # 구글 뉴스 피드에 노출된 순서를 그대로 pop_rank(1부터, 낮을수록 상위)로 기록한다.
    # 연합뉴스 단독 기사처럼 구글 뉴스 피드에 없는 기사는 순위 없음(None).
    pop_rank = 0
    for it in items:
        if it.get('feed') == 'google':
            pop_rank += 1
            it['pop_rank'] = pop_rank
        else:
            it['pop_rank'] = None

    # 최신순: 발행 시각 내림차순 (v42: 40건 제한 없이 하루 기사를 모두 보존)
    latest_sorted = sorted(items, key=lambda x: x['published'], reverse=True)

    # 인기순(호환용 popular 필드): 최근 7일 노출 순 30건
    cutoff = datetime.now(timezone.utc) - timedelta(days=POPULAR_WINDOW_DAYS)
    popular_pool = [it for it in items if it['published'] >= cutoff] or items
    popular_items = popular_pool[:MAX_POPULAR]

    # ---------- 썸네일 캐시: 기존 news-data.json 에서 확보된 thumb 재사용 (URL·제목 기준) ----------
    cached_by_link = {}
    cached_by_title = {}

    def remember_thumb(x):
        if not isinstance(x, dict) or not x.get('thumb'):
            return
        link = (x.get('link') or '').strip()
        if link and link not in cached_by_link:
            cached_by_link[link] = x['thumb']
        nt = norm_key(x.get('title') or '')
        if nt and nt not in cached_by_title:
            cached_by_title[nt] = x['thumb']

    if isinstance(old_data, dict):
        for field in ('latest', 'popular'):
            for x in old_data.get(field) or []:
                remember_thumb(x)
        obd = old_data.get('by_date')
        if isinstance(obd, dict):
            for arr in obd.values():
                for x in arr or []:
                    remember_thumb(x)

    def old_thumb_of(it):
        link = (it.get('link') or '').strip()
        return cached_by_link.get(link, '') or cached_by_title.get(norm_key(it.get('title') or ''), '')

    # 새로 수집된 기사 전체가 대상 — 이전 실행에서 같은 링크/제목의 썸네일을 확보했으면 네트워크로 다시 확인하지 않고 재사용
    cached = {}
    fresh_links = []
    for it in latest_sorted:
        link = it['link']
        if not link or link in cached:
            continue
        cached[link] = it.get('thumb') or old_thumb_of(it) or ''
        fresh_links.append(link)
    thumb_new_checked = sum(1 for l in fresh_links if not cached.get(l))
    thumbs = resolve_thumbs(fresh_links, cached=cached)

    def thumb_of(it):
        return it.get('thumb') or thumbs.get(it['link'], '') or old_thumb_of(it) or ''

    # ---------- 날짜별 by_date: 기존 by_date 와 병합해 지난 날짜 기사도 누적 보존 (최근 30일만) ----------
    now_utc = datetime.now(timezone.utc)
    now_kst = now_utc.astimezone(KST)
    cutoff_date = (now_kst.date() - timedelta(days=BY_DATE_KEEP_DAYS - 1)).isoformat()

    old_bd = old_by_date(old_data)
    fresh_public = [public_item(it, thumb_of(it)) for it in latest_sorted]
    fresh_by_date = {}
    for p in fresh_public:
        d = public_kst_date(p)
        if not d or d < cutoff_date:
            continue
        fresh_by_date.setdefault(d, []).append(p)

    by_date = {}
    for d in sorted(set(old_bd) | set(fresh_by_date), reverse=True):
        if d < cutoff_date:
            continue
        merged = merge_day(old_bd.get(d, []), fresh_by_date.get(d, []))
        if merged:
            by_date[d] = merged

    by_date_items = [x for arr in by_date.values() for x in arr]
    by_date_items.sort(key=lambda x: x.get('published_at') or '', reverse=True)
    latest_items = by_date_items[:MAX_LATEST]

    data = {
        'updated_at': now_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'updated_kst': now_kst.strftime('%m.%d %H:%M'),
        'updated_at_kst': now_kst.strftime('%Y-%m-%d %H:%M KST'),
        'sources': ['Google 뉴스 RSS ("삼성 라이온즈" 검색)', '연합뉴스 스포츠 RSS'],
        'popular_label': '인기순 정렬 (노출 순)',
        'popular_note': '인기순은 조회수 순위가 아니라 구글 뉴스 피드 노출 순서입니다.',
        'stats': {
            'fetched': len(raw),
            'photo_excluded': photo_out,
            'kept': len(items),
            'latest': len(latest_items),
            'popular': len(popular_items),
            'by_date_days': len(by_date),
            'by_date_items': len(by_date_items),
            'by_date_counts': {d: len(by_date[d]) for d in sorted(by_date)},
            'thumb_latest': sum(1 for x in latest_items if x.get('thumb')),
            'thumb_popular': sum(1 for x in popular_items if thumb_of(x)),
            'thumb_unique_checked': len(fresh_links),
            'thumb_unique_found': sum(1 for l in fresh_links if thumbs.get(l)),
            'thumb_new_checked': thumb_new_checked,
        },
        'by_date': {d: by_date[d] for d in sorted(by_date, reverse=True)},
        'latest': latest_items,
        'popular': [public_item(it, thumb_of(it)) for it in popular_items],
    }
    if errors:
        data['warnings'] = errors
    return data


def content_key(data):
    return json.dumps(
        {k: data.get(k) for k in ('popular_label', 'popular_note', 'by_date', 'latest', 'popular')},
        ensure_ascii=False, sort_keys=True,
    )


def main():
    old_text = ''
    old_data = None
    if os.path.exists(OUT_PATH):
        try:
            old_text = open(OUT_PATH, encoding='utf-8').read()
            old_data = json.loads(old_text)
        except Exception:
            old_data = None

    try:
        data = build(old_data=old_data)
    except Exception as e:  # noqa: BLE001
        print('fetch_news: failed — keeping existing news-data.json:', e, file=sys.stderr)
        sys.exit(1)

    # 기사 목록이 그대로면 updated_at 만 바뀌는 불필요한 커밋을 만들지 않는다
    if isinstance(old_data, dict) and content_key(old_data) == content_key(data):
        print('fetch_news: no changes (%d latest, %d popular, %d by_date days)' % (len(data['latest']), len(data['popular']), len(data['by_date'])))
        return

    new_text = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        f.write(new_text)
    st = data['stats']
    print('fetch_news: wrote %s — %d latest / %d popular / by_date %d days %d items %s (photo excluded %d, fetched %d, thumbs latest %d/%d, popular %d/%d, new checks %d)' % (
        OUT_PATH, len(data['latest']), len(data['popular']), st['by_date_days'], st['by_date_items'], st['by_date_counts'],
        st['photo_excluded'], st['fetched'], st['thumb_latest'], st['latest'], st['thumb_popular'], st['popular'], st['thumb_new_checked']))


if __name__ == '__main__':
    main()
