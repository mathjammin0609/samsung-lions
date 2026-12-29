/* 삼성라이온즈 PWA 서비스 워커 — 오프라인 셸 캐시
   모든 경로는 서비스 워커 위치(scope) 기준 상대 경로라 GitHub Pages 프로젝트 경로
   (/samsung-lions/) 에서도 그대로 동작합니다. 외부(YouTube 등) 요청은 건드리지 않습니다.
   v7: 5탭 통합 홈페이지(홈·선수단·경기·순위·뉴스·야구 룰) + rules-data.js 프리캐시
   v8: 홈 탭 상단 중복 히어로 배너 제거
   v9: 응원가 탭(팀·타자·투수) 상단 설명 박스 3개 제거
   v10: 경기·순위 하이라이트 하위 탭을 없애고 '결과' 탭 안 결과 카드 아래로 통합
   v11: 뉴스 탭 실데이터(news-data.json) 연결 — 30분마다 자동 갱신, 화보·포토 제외
   v12: 뉴스 기사 실제 썸네일 사진 연동 — 사진 없는 기사는 아이콘 상자 없이 텍스트만
   v13: 탭·하위 탭·정렬 상태를 URL 해시+sessionStorage로 복원, 뉴스 수동 새로고침 버튼·캐시 버스팅,
        경기 결과 카드 바로 아래에 그 경기 하이라이트를 붙임, 팀 순위에 10개 구단 로고 추가
   v14: 2026 정규시즌 최종 팀 순위·개인 기록 순위(rank-data.json) 실제 기록으로 채움
   v15: 2026 KBO 최종 팀 순위(한국시리즈 반영, 삼성 1위) + 2027 KBO 정규시즌 삼성 135경기
        일정(schedule-data.json) 추가, 홈 '오늘의 브리핑' 실데이터 연동
   v16: 개인 기록 순위 카테고리 칩 줄(#rankCatChips)과 상단 순위 탭 사이 여백 추가
   v17: 응원가 탭 '팀 응원가·타자·투수' 칩 줄 위·아래 여백 18px 대칭 확대,
        경기·순위 '결과' 카드 머리글을 '경기 날짜 자리'로 바꾸고 '최근 · 해당일 경기 우선' 줄 제거
   v18: 경기·순위 '결과' 탭에 2026 KBO 포스트시즌(플레이오프 vs KIA · 한국시리즈 vs KT 우승)
        실데이터 10경기(results-data.json) 연결 — 결과 탭 전용 월(2026.10/2026.11),
        최신 날짜순 정렬, 노란 '최근 · 해당일 경기 우선' 줄·빈 하이라이트 자리 제거
   v19: 결과 카드 바로 아래에 경기별 공식 하이라이트(KBO/LionsTV 유튜브) 연결 —
        실제 썸네일(i.ytimg.com/vi/{id}/hqdefault.jpg) + 재생 버튼 + 길이 배지, 탭하면
        youtube-nocookie 임베드로 바로 재생, 월·탭 이동 시 iframe 언로드
   v20: 홈 빠른 이동 2×2 카드에 하단 탭과 같은 라인 아이콘 배지(.quick-icon) 추가 —
        아이콘+제목을 한 줄(.quick-head)로 놓고 부제를 바로 붙여 가운데 빈 틈 제거(카드 높이 84px)
   v21: 앱 아이콘 전면 교체(새 스쿼클 로고를 흰 모서리 없는 full-bleed 정사각형으로 가공) —
        any·maskable·apple-touch·favicon 6종 파일 교체 + manifest/index 아이콘 링크에 ?v=21 캐시 버스팅
   v22: 뉴스 자동 새로고침 — 앱으로 돌아오기(visibilitychange)·뉴스/홈 탭 전환 시 조용한 백그라운드 새로고침
        (목록 유지·내용 같으면 재렌더 생략·겹침 방지·최소 60초 간격)
   v23: 뉴스 탭 정리 — 상시 새로고침 버튼·업데이트 시각·화보기사 제외 안내 줄 제거,
        최신순/인기순 토글은 왼쪽 정렬 (조용한 자동 새로고침과 오류 시 '다시 불러오기'는 유지)
   v24: 뉴스 탭 건수 줄과 정렬 토글을 한 줄로 합침 — 왼쪽 '40건 표시 · 최신순 정렬',
        오른쪽 최신순/인기순 토글(세로 가운데 정렬, 390px에서 줄바꿈 없음),
        인기순 정렬 안내의 '(노출 순)' 괄호와 행별 순위 숫자 배지 제거
   v25: 포스트시즌 하이라이트 10경기(PO 1~5차전·KS 1~5차전) 전부 KBO 공식 채널의
        KBO X TVING 하이라이트로 통일 — 남은 4경기(PO 5차전·KS 3·4·5차전) LionsTV → KBO X TVING 교체,
        표시 라벨도 10경기 모두 'KBO X TVING · 하이라이트' 로 통일
   v26: 결과 카드 탭 → 박스스코어 모달 — 결과 카드를 누르면 삼성 타자·투수 기록·합계·이닝 스코어
        모달이 열림(네이버 스포츠 기록 탭 스타일, boxscores-data.json 10경기 검증 데이터 프리캐시),
        하이라이트 영역(썸네일·재생 버튼·유튜브 링크)은 눌러도 모달이 열리지 않음
   v27: 앱 안의 모든 가로·세로 스크롤바 숨김 — 박스스코어 표(타자·투수·이닝 스코어)의 커스텀 6px
        스크롤바를 없앴고, 본문(html·body)·모달·설정 목록·순위표·탭 줄까지 포함해 모든 스크롤
        컨테이너에 scrollbar-width: none / -ms-overflow-style: none / ::-webkit-scrollbar display: none 적용
        (스크롤·스와이프·sticky 고정 열 동작은 그대로)
   v28: 박스스코어 모달 이닝 스코어 표 아래 작은 범례 안내 줄('R 득점 · H 안타 · E 실책 · B 4사구')과
        .bs-legend 스타일 제거 — 이닝 스코어 박스 아래 바로 '삼성 타자 기록'으로 이어짐
   v29: 테마 3종(기본 dark · 밝은 light · 우승 champion) + 첫 페인트 전 테마 적용(head 인라인 스크립트,
        localStorage 'lions-web-theme' 는 테마를 선택했을 때만 저장) + 홈 히어로 포스터형 엠블럼
        (고화질 1024px 라이온즈 엠블럼 215px · 공식 2026 V9 우승 엠블럼 172px) — 새 자산
        ./photos/lions_emblem_1024.webp?v=29 · ./photos/v9_champions_emblem.webp?v=29 프리캐시,
        ⚙️ 설정(홈 전용) = 테마 설정 모달, 히어로 로고 탭 = 기존 관리자 설정
   v30: 홈 히어로 제목 아래 문구('선수단 · 응원가 · 경기·순위 · 뉴스 · 야구 룰') 제거 + 아래 여백 정리,
        우승(champion) 테마 V9 우승 엠블럼을 일반 엠블럼과 같은 215px(max-width 70%)로 확대
   v31: 포팅 때 빠졌던 '보충 설명 요청' 버튼 3곳 복구(선수 상세 모달 · 선수 추가 결과 · 관리자 설정 —
        📋 지우몬에게 조사 요청 복사 + navigator.clipboard/execCommand 대체 복사 + 복사 완료 안내),
        외국인 투수 브라이언 마타(마타 · 번호 미정) 공식 프로필을 기본층(site-data.js)에 추가하고
        Supabase 편집층의 같은 선수(id:4 · 업로드 사진)와 합쳐 카드 한 장으로 표시(사진 유지)
   v32: 테마 4종(기본 royal #074CA1 · 밝은 light · 어두운 dark · 우승 champion #074CA1+gold) —
        허브 시안의 exact 팔레트를 lions-web 에 포팅, 기본값은 royal(#074CA1)이며 저장값이 없거나
        잘못되면 royal 로 켜진다(localStorage 'lions-web-theme' 는 테마 카드를 눌렀을 때만 기록),
        테마 설정 모달은 2×2 미리보기 카드(기본·밝은 / 어두운·우승, swatch+label 만)로 정리,
        우승 테마 히어로 V9 엠블럼 뒤에 골드 방사형 halo 추가(엠블럼은 둘 다 215px · max-width 70% 유지)
   v33: 야구 룰 93개(인사이드 더 파크 홈런 · 만루 홈런 · 연타석 홈런 추가) — 룰 모달의 노란 삼성 배지·
        삼성 영상 N개·글로 배우는 룰 표시/박스 4개 제거, 학습 목록 전체·익힘·모름 필터(실시간 개수),
        익힘 검증 퀴즈 재구축(익힘 룰에서만 출제 · 틀리면 익힘 자동 해제 + 결과 목록 · 문제 수 슬라이더
        · 영상/설명→이름/이름→설명/O,X/한 줄 요약→이름 5유형 · 스포일러 없는 youtube-nocookie 영상
        · lions-rules-quiz-history 반복 방지)
   v34: 야구 룰 상세 모달 좌우 스와이프 — 손가락 1:1 추적 translateX(dx) · 왼쪽=다음/오른쪽=이전 ·
        첫/마지막 룰 경계 고무줄 저항(dx * 0.25, 순환 없음) · 56px 또는 빠른 튕김으로 넘김 ·
        |dx|>|dy| & |dx|>8 가로 방향 잠금(세로 스크롤은 그대로) · 모달을 연 필터/검색 목록 순서 캡처
        (목록 밖에서 열면 전체 93개 순서) · 익힘 토글 뒤에도 순서 유지 · ←/→ 키보드 이동 ·
        스와이프 시 기존 영상 iframe 제거 · 모달이 열려 있으면 배경 5탭 스와이프 차단
   v35: 퀴즈 슬라이더 정렬 수정(quiz-range-wrap 위에 track·fill 분리, --thumb-d 24px·--thumb-r 12px·--p 0..1
        계산으로 fill이 thumb 중심에서 정확히 끝남) · 퀴즈 2모드 토글(익힘 검증 / 실력 테스트 — 전체 93개 룰
        풀·익힘 표시 유지·카테고리별 정답·틀린 룰 복습·모드별 최고 기록) · 학습 필터·결과 문구를 '모름'으로 통일
   v36: 실력 테스트 전용 분야 선택 칩(#quizCatChips) — 전체 93 + CATS 6개 분야(기본 23·주루 17·타격·포수 11·
        투수 16·특수·판정 14·기록·용어 12)의 실시간 룰 개수, 익힘 검증에서는 숨김 · 고른 분야 룰로만 출제
        · 분야 전환 시 슬라이더 max·문제 수·--p clamp · 결과 화면 분야 배지(#resultScope) · 한 분야만
        고른 경우 1줄 카테고리 표 숨김 · 익힘 표시 유지 · 최고 기록은 quiz_best_all 유지
   v37: 선수단 탭 '퀴즈' 서브탭 — 선수 퀴즈(얼굴 맞추기 · 응원가 가사 맞추기)
        · 출제 대상은 지금 삼성 라이온즈 현역 선수만(코치·감독·영구결번·숨김 제외, 사진 있는 선수만 얼굴 출제
        · PLAYERS 런타임 기준이라 사진이 있는 추가 선수는 자동 포함)
        · 얼굴 문제는 선수 사진만 표시(이름·등번호·포지션 텍스트 스포일러 0)
        · 응원가 문제는 타자 응원가 가사 25곡에서 출제, 전체 이름·성 뗀 이름·별명·띄어쓰기 변형을
        ○○○ 로 가려 이름 누출 0 · 정답 뒤 가사 원문·제목 공개
        · 유형 칩 전체/얼굴/응원가 + 문제 수 슬라이더(quiz-range-wrap · --p · 유형 전환 clamp)
        · 4지선다 같은 포지션 우선 오답 3개(이름 중복 0) · 정답·오답 피드백 · 결과(점수·정답률·
        유형별 최고 기록 lions-player-quiz-best-v1·최고 연속·틀린 문제 복습·틀린 문제만 다시 풀기)
        · 슬라이더 터치 시 탭 스와이프 차단(.quiz-range)
   v38: 선수 퀴즈에 '등번호' 유형 추가(유형 칩 전체·얼굴·응원가·등번호) — 지원님이 제공한 삼성
        유니폼 자수 0~9 이미지를 숫자별로 크롭·투명 알파 처리해 photos/digits/0.webp~9.webp 로 저장
        (높이 360px · 3× DPR 대응 · 프리캐시 포함) · #074CA1 유니폼 배경 위에 이음새 없이 합성 ·
        현역 선수 중 등번호가 정해진 선수만 출제(0번 포함, 번호 미정 제외, 코치·감독·영구결번·숨김 제외)
        · 문제 화면에는 숫자만 표시(이름 스포일러 0) · 정답 뒤 유니폼 아래에 선수 사진·이름·포지션
        공개 · 얼굴 사진 카드 240px→200px 축소로 390×844에서 4번 보기까지 하단 탭 바 위에 노출
        · 등번호 기록은 유형별(lions-player-quiz-best-v1·streak)
   v39: 등번호 카드 디자인을 지원님 원본 58 사진(1000078365 · 1080×739)과 똑같이 재현 —
        점박이 메쉬 도트 패턴 제거 · 배경 실측 rgb(27,61,162)=#1B3DA2 매끈한 로열 블루(미세한 상하 명암만)
        · 카드 비율 272×186(1080:739) · 흰 실 높이 77.8% · 위 16px·아래 7px·좌우 12.2% 여백 · 숫자 사이 gap 15.5px
        · 0~9 자수 숫자를 1000078366 에서 다시 크롭(흰 실 마스크 거리 기반 알파로 바깥 진한 테두리·청록
        지그재그 스티치까지 보존, 숫자 안쪽 구멍 투명) · 원본 58 비율에 맞춰 가로 0.86배 리샘플 · ?v=39
   v40: 서브탭 스와이프를 메인 5탭처럼 자연스럽게 — 선수단(선수단·1군 엔트리·응원가·퀴즈) · 경기·순위(오늘·일정·결과·순위) ·
        야구 룰(학습·퀴즈) 세그먼트 바에 슬라이딩 인디케이터(.seg-indicator) — 드래그 중 손가락 진행률 1:1 추적
        (pos = idx - dx / subW · transition none) · 글자는 ::after(data-seg-label) 겹을 --seg-clip-l/r px
        clip-path inset 으로 인디케이터가 덮은 구간만 --seg-active-ink 로 보여 4테마 모두 대비 4.5:1 이상 유지 ·
        클릭/스와이프 완료 시 본문 트랙과 같은 260ms cubic-bezier(0.22, 1, 0.36, 1) 안착 · 서브탭 sub-viewport 를
        좌우 -14px 전체 폭으로 넓히고 sub-panel 안쪽 padding 14px 로 옮겨 화면 가장자리에서 깔끔하게 자르고
        인접 페이지 사이 28px 간격 유지 · 4테마 토큰 그대로
   v41: 현재 선수단을 기본값으로 고정 — Supabase app_state 편집분(추가 마타·오러클린·백정현, 오러클린
        '좌투좌타 투수', 마타 사진 photos/custom-id-4.jpg, 팀 응원가 16곡)을 정적 기본값(site-data.js·photos/)으로
        굽고 custom-id-4.jpg 를 프리캐시 · 74번 완전 삭제(PLAYERS·PLAYER_DETAILS·SONG_INDEX·응원가 카드/패널·
        photos/74.jpg·deleted 목록) · 관리자 '선수·코치 추가' 폼의 포지션·보직을 드롭다운 대신 직접 입력 텍스트칸
        으로 교체(예시 등번호 99 · 이름 홍길동) · 기본 명단에 없는 번호는 deleted 에서 무시
   v42: 뉴스 날짜별 하루 기사 보기 — news-data.json 에 KST 날짜별 by_date(최근 30일 누적 보존)와
        구글 뉴스 피드 노출·관련도 순위 pop_rank 추가(기존 latest·popular 필드 유지),
        뉴스 탭 최신순·인기순 모두에서 가로 날짜 선택 바(12월 22일 … 12월 25일 · 오른쪽이 최신 · 자동 오른쪽 스크롤)로
        선택한 날짜의 기사를 최신순(발행 시각) 또는 인기순(pop_rank 오름차순 · 순위 없으면 뒤에 최신순)으로 정렬,
        상단 건수는 선택한 날짜의 N건, 오늘 기사가 아직 없으면 안내 + 어제 기사 보기 버튼
   v43: 경기·순위 '오늘' 탭을 2026 한국시리즈 최종전(2026.11.08 대구 · 삼성 12 : 1 KT 우승 확정) 3단으로 교체 —
        ① 경기 요약 카드(#todayMatch: 오늘의 경기 & 선발 라인업 · 2026 KS 최종전 · 대구 · 11.08 ·
           삼성 (선발 원태인) VS KT 위즈 (선발 대니엘) · 대구 삼성라이온즈파크 · 12 : 1 · 우승 확정),
        ② 풀폭 초록 그라운드(#todayLineup: 수비 9명 정위치 마커 + 왼쪽 아래 지명타자 구자욱 마커 ·
           이름 캡슐은 그라운드 폭 비례(--lu-s = 폭/206, 390px에서 약 12.7px) · 원형 얼굴 50px),
        ③ 1~9번 타순 라인업(#todayBatting: 36px 얼굴 사진 · 380px 이하 33px · 행 높이 52px/600px 이상 56px ·
           tabular-nums 우측 정렬 · 2026 KS 1~5차전 누적 KS 타율 9명) — '시즌 준비 중 · 비실시간' 배지와
        회색 스켈레톤 막대 제거 · 구자욱 2026 삼성 공식 프로필 얼굴 photos/05_koo.webp 프리캐시 ·
        fitLineupField()가 탭 전환·리사이즈·ResizeObserver·load 에서 자동 실행
        + 선수단 '1군 엔트리' 서브탭을 2026 한국시리즈 삼성 라이온즈 공식 엔트리 30명(투수 13 · 포수 3 ·
        내야수 7 · 외야수 7)으로 채움 — '2026 한국시리즈 엔트리 · 30명' 한 줄 헤더, 포지션별 그룹,
        선수 카드(원형 얼굴 사진 photos/NN.jpg · 사진 없는 페덱(59)·사토시(74)는 이니셜 배지 · 등번호 ·
        이름 · 투타 · 세부 포지션), 현재 선수단에 있는 27명은 탭하면 선수 상세 모달, 구자욱·페덱·사토시는
        표시 전용(비실시간·준비 중 배지 제거)
   v44: 1군 엔트리 전원 사진 — 공개 시트 '2026 삼성라이온즈 등번호'에서 추출한 구자욱·페덱·사토시 실제 얼굴 반영
        (photos/05_koo.webp 시트 사진으로 교체 · photos/59_entry.webp 페덱 · photos/74_entry.webp 사토시 프리캐시 추가 ·
        1군 엔트리 30/30 전원 사진 · 이니셜 배지 0개 · 오늘 탭 구자욱 얼굴도 같은 05_koo.webp)
   v45: 시트 PDF '2026 삼성라이온즈 등번호'에서 고화질 선수 사진 38장(400×600 JPEG · 김백산만 320×480) 교체
        — 구자욱 photos/05_koo.webp는 모자·얼굴·목·파란 유니폼 어깨가 보이는 400×600 세로 크롭으로 다시 저장
        오늘 탭 17개 96×96 data URI 얼굴 → photos/NN.jpg 실제 파일 참조(.lu-face/.lu-dh-face/.bat-face object-position top center + scale 1.18)
        1군 엔트리에서 연 선수 상세 모달은 엔트리 27명(투수→포수→내야수→외야수) 안에서만 이전/다음(modalNavList)
   v46: (v5.5) ⚙️ 설정 등번호 변경·맞바꾸기 — 등번호를 바꾸거나 서로 맞바꿔도 2026 시즌 성적(STATS_BY_KEY 원본 번호 기준) ·
        기본 응원가·수정/숨김 상태(원본 번호 패널) · 기본 사진(photos/원본번호.jpg) · 커스텀 업로드 사진(사진 키 이동·스왑)이
        선수 본인을 따라가고, 선수단·1군 엔트리·퀴즈(얼굴·응원가·등번호)가 새 등번호를 표시한다.
        다른 선수·코치 번호를 입력하면 모달 안에 `18번 원태인 ↔ 20번 최원태 등번호를 서로 맞바꿀까요?` 확인 안내 +
        [취소]/[맞바꾸기] 버튼 표시(기본↔기본·기본↔추가·추가↔추가 지원). 영구결번 10·21·22·36 은 바꾸기·맞바꾸기 불가 안내.
        1군 엔트리 카드는 2026 한국시리즈 당시 등번호·이름으로 고정 표시하고, 탭하면 origNum 매칭으로 바뀐 등번호의 본인 상세 모달을 연다
   v47: (v5.6) 선수단 '선수' 필터 칩(현역 선수만 — 감독·코치·영구결번·결번 제외) · 선수단 안 정렬 바(등번호순 · 이름순 · 나이순 — 나이순 재클릭 시 많은순↔어린순, localStorage 저장, 0~99 전체판에서는 숨김) · ⚙️ 설정 모달 안 '홈 화면 구성 고르기'(빠른 이동 · 오늘의 라인업 · 현재 순위 · 다음 경기 · 최신 소식 숨기기/보이기, localStorage 저장, 헤더·⚙️ 설정은 숨길 수 없음, 모두 숨기면 설정에서 다시 켜기 안내)
   v48: (v5.6.1) 선수단 정렬 바에서 '나이순' 제거 — 등번호순 · 이름순 2개만 유지(birthTimeOf·rosterAgeDir·lions-web-roster-age-dir 제거,
        저장된 값이 'age'면 등번호순으로 자동 전환)
   v49: (v5.6.2) 홈 히어로 제목 아래 `2027 개막 D-Day` 배지 추가 — 2027-03-20 KST 달력 날짜 기준(D-N → D-DAY → 개막 후 자동 숨김),
        4테마 스타일 · `홈 화면 구성 고르기` 5개 토글 밖 고정 · 배지 표시 중에는 히어로 아래 여백을 줄여 균형 유지
   v50: (v5.7) 허브에서 승인된 내비게이션·UI 구조를 홈페이지에 이식 —
        홈 빠른 이동 2×3 6카드(선수단 · 응원가 · 경기·순위 · 퀴즈 · 뉴스 · 야구 룰 학습) ·
        네이버식 플로팅 프로스트 글래스 캡슐 하단 바(홈 고정 + 선택 1~4개, 4테마) ·
        ⚙️ 설정의 `하단 바 메뉴 (최대 4개)` 선택(즉시 반영 · localStorage 'lions-web-nav-tabs') ·
        응원가 독립 탭 · 통합 퀴즈 탭(선수 퀴즈 + 야구 룰 퀴즈) · 야구 룰 학습 탭 ·
        하단 바에 없는 목적지는 ← 뒤로 버튼으로 복귀 · 동적 탭 순서에 맞춘 좌우 스와이프 */
   v51: (v5.8) 허브에서 승인된 고정 4탭 구조(홈 · 팀 · 경기 · 블루존)를 라이브 홈페이지에 이식 —
        팀(선수단 | 뉴스) · 경기(경기·순위 | 야구 룰) · 블루존(응원가 | 퀴즈) 2단 서브탭 +
        하위 서브탭(선수 목록·1군 엔트리 / 오늘·일정·결과·순위 / 팀 응원가·타자·투수 / 선수·야구 룰 퀴즈)의
        3단 가로 트랙 · 네이버식 플로팅 프로스트 글래스 캡슐 4탭 하단 바(활성 알약 · 홈 아이콘 fill=none) ·
        하단 바 메뉴 선택 UI/뒤로 버튼 제거 · ⚙️ 설정에 `하단 바 글자 표시` 토글(기본 ON · OFF면 아이콘만 ·
        localStorage 'lions-web-tab-labels' · 첫 페인트 전 적용) · 하단 탭 더블탭/더블클릭 → 맨 위로 + 탭 새로고침
        (홈·팀 뉴스 news-data.json?t= · 선수단/응원가 재적용 · 경기·퀴즈 다시 그리기 · 토스트 + 아이콘 피드백) ·
        짧은 탭 빈 여백 제거(view-viewport min-height 0) · 스프링 모션(--ease-spring · 눌림 스쿼시 · 글래스 하이라이트)
   v52: (v5.8.1) 모션 물리 튜닝 — '물렁' → '쫀득·탱글'
        --ease-spring cubic-bezier(0.22, 1.32, 0.38, 1) · --ease-soft-spring cubic-bezier(0.2, 1.12, 0.32, 1) (과한 1.56 오버슈트 제거)
        탭 알약 팝 210ms(0.96→1.02→1) · 탭 아이콘 팝 230ms(0.94→1.06→1) · 더블탭 스핀 540ms · 탭 전환 180ms
        세그먼트 인디케이터 200ms · 스위치 노브 200ms · 모달 팝 240ms(0.965) · 토스트 220ms · 탭바 패딩 200ms
        눌림 스쿼시: .tab 0.96 · 퀵카드/카드/칩/설정 버튼 0.97 · 작은 버튼 0.96 · month-arrow 0.95 (누를 때 120ms ease-out · 뗄 때 180ms 스프링),
        prefers-reduced-motion 모션 해제 유지(카드 포함), 아이콘·텍스트·레이아웃·기능 변화 없음
        + 빈 배경 스와이프 수정: 블루존 > 퀴즈 > 선수 퀴즈처럼 짧은 탭의 카드 아래 빈 배경에서도 좌우 스와이프가 되도록
        touchstart 를 document 에서 받고(제스처 시작 시에만 touchmove 비-passive 리스너 부착·해제), 모달·하단 바·입력/슬라이더·가로 스크롤러는 무시
   v53: (v5.8.2) 인스타그램식 상단 원형 스피너 새로고침 — 하단 토스트(`최신 상태로 갱신했어요`) 제거,
        .app 맨 위 #ptrHeader(높이 0 ↔ 56px)가 내용을 부드럽게 아래로 밀며 30px 원형 링(2.2px)이 회전,
        트리거 2가지: 활성 탭 더블탭/더블클릭(380ms) + 맨 위에서 아래로 당기기(PTR · 유효 56px/원시 112px ·
        최대 78px · 놓으면 200ms 스프링으로 복귀 · 가로 스와이프·세로 스크롤·모달·탭바·슬라이더는 무시),
        새로고침은 v5.8.1 과 동일(홈·팀 뉴스 news-data.json?t= · 선수단 Supabase 읽기-only · 경기·블루존 다시 그림),
        최소 600ms 스피너 회전 · 최대 4000ms 상한 · 4테마 색상(기본 #EAF4FF · 밝은 #074CA1 · 어두운 #EAF2FF · 우승 #F4C542)
   v54: (v5.8.3) 응원가 하단 잘림 버그 수정 — #bzpanel-songs .song-tab-panel 의 margin-top 14px 이
        패널 rect 높이에 포함되지 않아 #sgsubViewport / #bzViewport / #viewViewport 높이가 14px 짧게 잡히고
        블루존 > 응원가 > 팀·타자·투수 맨 아래 카드가 잘렸다. margin-top → padding-top 으로 바꾸고,
        높이 측정을 panelExtent(뷰포트 top → 패널 bottom)로 바꿔 트랙 안 offset 이 있어도 아래 끝까지 담는다 */
const CACHE_NAME = 'lions-web-v54';
const CORE_ASSETS = [
  './',
  './index.html',
  './site-data.js',
  './rules-data.js',
  './news-data.json',
  './rank-data.json',
  './schedule-data.json',
  './results-data.json',
  './boxscores-data.json',
  './manifest.json',
  './photos/logo.png',
  './photos/lions_emblem_1024.webp?v=29',
  './photos/v9_champions_emblem.webp?v=29',
  './photos/digits/0.webp?v=39',
  './photos/digits/1.webp?v=39',
  './photos/digits/2.webp?v=39',
  './photos/digits/3.webp?v=39',
  './photos/digits/4.webp?v=39',
  './photos/digits/5.webp?v=39',
  './photos/digits/6.webp?v=39',
  './photos/digits/7.webp?v=39',
  './photos/digits/8.webp?v=39',
  './photos/digits/9.webp?v=39',
  './photos/custom-id-4.jpg',
  './photos/05_koo.webp',
  './photos/59_entry.webp',
  './photos/74_entry.webp',
  './photos/teams/kia.png',
  './photos/teams/kt.png',
  './photos/teams/lg.png',
  './photos/teams/nc.png',
  './photos/teams/ssg.png',
  './photos/teams/doosan.png',
  './photos/teams/lotte.png',
  './photos/teams/kiwoom.png',
  './photos/teams/hanwha.png',
  './icons/icon-192.png?v=21',
  './icons/icon-512.png?v=21',
  './icons/icon-maskable-192.png?v=21',
  './icons/icon-maskable-512.png?v=21',
  './icons/apple-touch-icon.png?v=21',
  './icons/favicon-32.png?v=21'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(CORE_ASSETS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

function putInCache(request, response) {
  if (!response || !response.ok || response.type !== 'basic') return;
  const copy = response.clone();
  caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => {});
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return; /* YouTube iframe 등 외부 요청은 통과 */

  /* HTML 문서: 네트워크 우선 → 오프라인이면 캐시된 셸 */
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put('./index.html', copy)).catch(() => {});
          return response;
        })
        .catch(() => caches.match('./index.html').then((hit) => hit || caches.match('./')))
    );
    return;
  }

  /* 뉴스 데이터(news-data.json, ?t= 캐시 버스팅 쿼리 포함): url.pathname 기준으로 네트워크 우선.
     성공하면 쿼리 없는 ./news-data.json 키로 캐시에 저장하고, 오프라인이면 그 캐시로 폴백한다. */
  if (/\/news-data\.json$/.test(url.pathname)) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok && response.type === 'basic') {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put('./news-data.json', copy)).catch(() => {});
          }
          return response;
        })
        .catch(() => caches.match('./news-data.json'))
    );
    return;
  }

  /* 페이지·데이터·매니페스트(.html/.js/.json): 네트워크 우선 → 캐시 폴백 (업데이트가 바로 보이도록) */
  if (/\.(?:html|js|json)$/i.test(url.pathname) || url.pathname.endsWith('/')) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          putInCache(request, response);
          return response;
        })
        .catch(() => caches.match(request))
    );
    return;
  }

  /* 사진·아이콘 등 정적 자산: 캐시 우선 + 백그라운드 갱신 */
  event.respondWith(
    caches.match(request).then((cached) => {
      const network = fetch(request)
        .then((response) => {
          putInCache(request, response);
          return response;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
