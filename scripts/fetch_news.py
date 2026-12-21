#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""삼성 라이온즈 실시간 뉴스 수집 → lions-web/news-data.json

- 표준 라이브러리만 사용합니다 (pip 설치 불필요).
- 공개 RSS만 읽습니다: Google 뉴스 RSS(한국어, "삼성 라이온즈" 검색) + 연합뉴스 스포츠 RSS.
- 화보·포토 기사는 제목 기준으로 제외하고, 같은 기사는 중복 제거합니다.
- 인기순은 실제 조회수 순위가 아니라 피드 노출(관련도) 순서입니다 (가짜 조회수 만들지 않음).
- 네트워크가 모두 실패하면 기존 news-data.json 을 덮어쓰지 않고 종료 코드 1로 끝냅니다.
"""
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, '..'))
OUT_PATH = os.path.join(REPO_ROOT, 'news-data.json')

UA = 'Mozilla/5.0 (compatible; SamsungLionsHubNewsBot/1.0; +https://mathjammin0609.github.io/samsung-lions/)'

GOOGLE_QUERIES = [
    '"삼성 라이온즈"',
    '삼성라이온즈',
]
GOOGLE_URL = 'https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko'
YONHAP_SPORTS_URL = 'https://www.yna.co.kr/rss/sports.xml'

# 화보·포토 기사 제외 (제목 기준)
PHOTO_RE = re.compile(
    r'화보|포토|\[\s*사진\s*\]|\[\s*사진|사진\s*\]|사진\s*뉴스|사진\s*기사|사진으로|포토뉴스|photo|gallery',
    re.IGNORECASE,
)

MAX_LATEST = 40
MAX_POPULAR = 30
POPULAR_WINDOW_DAYS = 7


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/rss+xml, application/xml, text/xml, */*'})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return res.read()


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
        # 구글 뉴스 RSS 에는 media:content 썸네일이 없다 → 빈 값
        thumb = ''
        for ch in it:
            if ch.tag.endswith('}content') or ch.tag.endswith('}thumbnail'):
                thumb = (ch.attrib.get('url') or '').strip()
                if thumb:
                    break
        desc = clean_text(it.findtext('description'))
        out.append({
            'title': title,
            'source': source or '구글 뉴스',
            'link': link,
            'published': parse_date(it.findtext('pubDate')),
            'thumb': thumb,
            'desc': desc,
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
        thumb = ''
        for ch in it:
            if ch.tag.endswith('}content') or ch.tag.endswith('}thumbnail'):
                url = (ch.attrib.get('url') or '').strip()
                ctype = (ch.attrib.get('type') or 'image').lower()
                if url and ctype.startswith('image'):
                    thumb = url
                    break
        out.append({
            'title': title,
            'source': '연합뉴스',
            'link': link,
            'published': parse_date(it.findtext('pubDate')),
            'thumb': thumb,
            'desc': desc,
            '_order': len(out),
        })
    return out


def build():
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

    def public(it):
        dt_utc = it['published'].astimezone(timezone.utc)
        dt_kst = dt_utc.astimezone(KST)
        return {
            'title': it['title'],
            'source': it['source'],
            'link': it['link'],
            'published_at': dt_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'published_kst': dt_kst.strftime('%m.%d %H:%M'),
            'thumb': it['thumb'] or '',
        }

    # 최신순: 발행 시각 내림차순
    latest_sorted = sorted(items, key=lambda x: x['published'], reverse=True)
    latest_items = latest_sorted[:MAX_LATEST]

    # 인기순: 실제 조회수 순위를 공개 RSS 로 얻을 수 없어, 구글 뉴스 피드 노출(관련도) 순서를 그대로 사용
    cutoff = datetime.now(timezone.utc) - timedelta(days=POPULAR_WINDOW_DAYS)
    popular_pool = [it for it in items if it['published'] >= cutoff] or items
    popular_items = popular_pool[:MAX_POPULAR]

    now_utc = datetime.now(timezone.utc)
    now_kst = now_utc.astimezone(KST)

    data = {
        'updated_at': now_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'updated_kst': now_kst.strftime('%m.%d %H:%M'),
        'updated_at_kst': now_kst.strftime('%Y-%m-%d %H:%M KST'),
        'sources': ['Google 뉴스 RSS ("삼성 라이온즈" 검색)', '연합뉴스 스포츠 RSS'],
        'popular_label': '인기순 정렬 (노출 순)',
        'popular_note': '인기순은 조회수 순위가 아니라 구글 뉴스 피드 노출 순서(관련도)입니다.',
        'stats': {
            'fetched': len(raw),
            'photo_excluded': photo_out,
            'kept': len(items),
            'latest': len(latest_items),
            'popular': len(popular_items),
        },
        'latest': [public(it) for it in latest_items],
        'popular': [public(it) for it in popular_items],
    }
    if errors:
        data['warnings'] = errors
    return data


def content_key(data):
    return json.dumps(
        {k: data.get(k) for k in ('popular_label', 'popular_note', 'latest', 'popular')},
        ensure_ascii=False, sort_keys=True,
    )


def main():
    try:
        data = build()
    except Exception as e:  # noqa: BLE001
        print('fetch_news: failed — keeping existing news-data.json:', e, file=sys.stderr)
        sys.exit(1)

    old_text = ''
    old_data = None
    if os.path.exists(OUT_PATH):
        try:
            old_text = open(OUT_PATH, encoding='utf-8').read()
            old_data = json.loads(old_text)
        except Exception:
            old_data = None

    # 기사 목록이 그대로면 updated_at 만 바뀌는 불필요한 커밋을 만들지 않는다
    if isinstance(old_data, dict) and content_key(old_data) == content_key(data):
        print('fetch_news: no changes (%d latest, %d popular)' % (len(data['latest']), len(data['popular'])))
        return

    new_text = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        f.write(new_text)
    print('fetch_news: wrote %s — %d latest / %d popular (photo excluded %d, fetched %d)' % (
        OUT_PATH, len(data['latest']), len(data['popular']),
        data['stats']['photo_excluded'], data['stats']['fetched']))


if __name__ == '__main__':
    main()
