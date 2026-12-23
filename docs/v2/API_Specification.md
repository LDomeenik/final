# API 명세서 (v2)

## v1 대비 변경점

| 변경 | 이유 | 영향 받는 API |
| :--- | --- | --- |
| 비로그인은 레시피 목록·상세만 호출, 나머지는 모두 로그인 필요 | 2026-12-19 합의: 비로그인은 레시피 목록·상세만, 로그인하면 모든 기능 | `/ingredient-groups/`(없음 → 필요), `/recipes/`(필요 → 선택), `/recipes/{id}/` |
| 비회원 재료로 레시피 보기(REC-07)·시작 화면 기본 칩(`featured`)·가입 직후 비회원 재료 옮기기 제외 | "가입 없이 써 보기" 시작 화면 제외, 기본 화면은 레시피 목록 | `/guest/recipes/` 제외 (v2), `/ingredient-groups/?featured`, `/recipes/{id}/?groups`, `/auth/signup/` 안내 |
| 재료 추가 검색은 그룹 검색 (`/ingredient-groups/?q=`), `/ingredients/` 자동완성은 칩 화면에서 안 씀 | 칩 하나 = 재료 그룹 하나 | `/ingredient-groups/`, `/ingredients/`, `POST /inventory-items/` (`group_id`로 추가) |
| 재고에서 소비기한·수량·단위·가격·할인·배송비 제외, 넣은 날짜(purchase_date)와 있음/없음만 | 선입재고 방식으로 범위 축소 (모든 재료 presence) | `/captures/*`, `/inventory-items/*`, 공통 객체 `quantity`·`expiry`·`zone` |
| 개봉·남은 양·소비기한 수정(INV-05 PATCH), 보관 위치 이동·소분(INV-09), 버림, "아직 있나요?"(INV-08) 제외 | 소비기한·수량·냉장고 그림 기능 제외, 버림은 칩 끄기·다 씀으로 없음 처리 | `PATCH /inventory-items/{id}/`, `.../move/`, `.../discard/`, `.../check/` 제외 (v2) |
| 칩 끄기 신규: 그 재료 그룹의 모든 건 없음 처리 | 같은 재료 재구매는 건별 기록, 칩 끄기 = 모든 건 없음 | `POST /inventory-items/turn-off/` (신규) |
| 추천 응답을 "먼저 쓸 재료" / "지금 바로 만들 수 있어요" / "하나만 더 있으면"으로 나눔 | 임박 재료 대신 먼저 쓸 재료(오래된 넣은 날짜 상위 30%) 기준 | `POST /recommendations/` |
| 요리 완료는 다 쓴 재료 그룹 ID 목록만 받고, 그룹마다 가장 오래된 건 하나만 없음 처리 | 선입선출, 새로 산 건 유지, 사용량 입력 제외 | `GET /recipes/{id}/completion-preview/`, `POST /recipe-completions/` |
| 리포트(RPT-01~03) 제외 | 리포트 제거 → 뱃지로 대체 | `/reports/daily/`·`weekly/`·`monthly/` 제외 (v2) |
| 점수: 임박 소진 → 선입재고 소진(+3 고정, used_up과 겹치면 큰 쪽만), 감점(폐기·방치) 제거, 다 씀 점수는 요리 완료의 다 쓴 재료 체크에만(칩 끄기는 점수 없음), 뱃지 보너스 +3~5, 지역 랭킹 신규 | 감점 제거 합의, 묵히기 유도 방지, v1 확장 기능 '동네 랭킹'을 지역 기준으로 당겨옴 | 2.5 점수 표, `POST /inventory-items/{id}/use-up/`·`turn-off/`의 `score`, `GET /rankings/region/` (SCR-04, 신규, P1) |
| 장보기 메모 신규 (REC-08, P1): 조회·추가·완료·삭제 | 와이어프레임 v2 | `/shopping-memos/` (3.8) |
| 오늘의 냉장고 카드(REC-02) 제외 | 메인(첫 화면)은 레시피 목록(REC-04) 중심 | `/welcome-card/`, `/recommendations/{id}/next/`·`dismiss/`, `trigger=welcome` 제외 (v2) |
| 챌린지는 별도 규칙 없이 "이번 주 요리한 날 N/4일" 뱃지 진행 표시로 합침 | 챌린지 규칙을 따로 두지 않기로 합의 | `POST /recipe-completions/` 응답 (진행 필드) |
| 우선순위 조정: 레시피 목록(REC-04)과 커뮤니티 COM-01·02·04·07·08을 P0로 | 13회차 명세 F1303(다양한 방식 소통, 필수), NF1304(URL·페이지 5개 이상), fixture 요건 | 1장 엔드포인트 목록의 우선 칸 |
| 소비기한 배치(BAT-01 임박 알림, BAT-02 확인 요청·방치 감점) 제외 | 소비기한 기능 전부 제외 | 4장, 알림 `notif_type` |
| `GET /health/` 목록에 추가 | v1 목록에 빠져 있었으나 코드에 있음 | `GET /health/` |

**v2 확정 추가** (2026-12-19 v2 개발 전 결정, 2026-12-20 팀 합의)

| 변경 | 이유 | 영향 받는 API |
| :--- | --- | --- |
| 1건 다 씀을 구매 건 지정(`{item_id}/use-up/`)에서 그룹 지정(`use-oldest/`)으로 바꿈, 서버가 가장 오래된 건을 고름 | 칩 메뉴는 그룹 단위이고, 요리 완료와 같은 선입선출 함수를 씀 | `POST /inventory-items/use-oldest/` (신규), `POST /inventory-items/{id}/use-up/` (삭제) |
| 칩 처리 되돌리기를 P0로: 이벤트 ID 목록을 한 번에 되돌림 | 칩을 누르면 바로 반영되므로 실수 복구가 필요, 칩 끄기는 여러 건이 한 번에 처리됨 | `POST /inventory-events/revert/` (신규, P0), `POST /inventory-events/{id}/revert/` (P1 → 위 API로 통합) |
| 이벤트 타입: 칩 끄기 `turned_off`(신규), 1건 다 씀 `used_up`, 요리 완료 `consumed` | 칩 끄기에는 버린 경우가 섞여 있어 레시피 소비와 구분 | `turn-off/`, `use-oldest/`, `recipe-completions/` |
| 내 재료 응답에 빈 칩(`recently_used`, 최근 14일 안에 다 쓴 그룹) 추가 | 다 쓴 재료를 다시 넣기 쉽게 | `GET /inventory-items/` |
| v2 제외 API·필드는 코드에서도 삭제 (`v1-final` 태그로 보존) | 코드와 문서 일치 | PATCH·`move/`·`discard/`·`use-up/`, 보관 위치·수량·가격 필드 |
| 요청에 정의되지 않은 필드는 무시 (`400` 아님) | DRF serializer 기본 동작 | `POST /inventory-items/`, `confirm/` 등 |
| 재고·재료 응답에서 보관 위치(`storage`, `default_storage`, `available_storages`) 제거 | 보관 위치 컬럼 삭제 | `/ingredients/`, `/captures/*`, `/inventory-items/*` |
| 양념 분류 이름 '음료·소스·양념' → '소스·양념' | 음료를 다른 분류로 옮김 | `category` 값 |
| 먼저 쓸 재료 동점 처리 확정, 비율 params 키 `use_first_ratio` | 결정 사항 | 공통 객체 `use_first` |

v1: [../API_Specification.md](../API_Specification.md) (12회차 초기 기획, 2026-12-19 범위 축소 전), v1 코드는 `v1-final` 태그

```
본 문서는 기능 명세서의 기능 ID별로 REST API의 경로, 메서드, 요청·응답 형식, 에러를 정의합니다.
백엔드(Django + DRF)와 프론트엔드(Vue 3)는 이 문서를 기준으로 동시에 작업합니다.

P0(핵심 흐름)은 요청·응답 예시까지 정의하고,
P1은 경로·주요 파라미터·응답 필드를 정의한 뒤 구현하면서 예시를 채웁니다.
테이블·컬럼은 데이터 명세서를, 동작 규칙은 기능 명세서를 따릅니다.
명세를 바꿀 때는 이 문서를 먼저 고치고 상대에게 알립니다.

실제 요청·응답 필드는 drf-spectacular가 코드에서 자동으로 만드는 Swagger 화면에서도 확인할 수 있습니다.
이 문서는 공통 규칙, 동작 설명, 에러 기준을 정하는 역할을 하며, 두 곳이 다르면 이 문서를 기준으로 코드를 고칩니다.
```

---

## Table of contents

- [0. 공통 규칙](#0-공통-규칙)
- [1. 엔드포인트 목록](#1-엔드포인트-목록)
- [2. P0 상세](#2-p0-상세)
  - [2.1 회원 (AUTH)](#21-회원-auth)
  - [2.2 기준 데이터](#22-기준-데이터)
  - [2.3 재고 (INV)](#23-재고-inv)
  - [2.4 레시피·추천 (REC)](#24-레시피추천-rec)
  - [2.5 점수 피드백 (SCR-01)](#25-점수-피드백-scr-01)
  - [2.6 커뮤니티 (COM)](#26-커뮤니티-com)
- [3. P1 요약](#3-p1-요약)
- [4. 관리 명령·배치](#4-관리-명령배치)
- [5. 확장 시 변경 예정](#5-확장-시-변경-예정)

---

## 0. 공통 규칙

### 0.1 인증

| 항목 | 규칙 |
| :--- | --- |
| 방식 | JWT (`djangorestframework-simplejwt`), 회원 API(가입·로그인·로그아웃)는 직접 구현하고 토큰 발급만 simplejwt 사용 |
| 헤더 | `Authorization: Bearer {access}` |
| 만료 | access 30분, refresh 14일 |
| 재발급 | `POST /auth/token/refresh/`에 refresh를 보내면 새 access·refresh 발급 (refresh 회전, 이전 refresh는 블랙리스트) |
| 로그아웃 | `POST /auth/logout/`에 refresh를 보내 블랙리스트 등록 (access 없이 호출, 헤더의 access는 확인하지 않음) |
| 비회원 허용 | 표의 인증 칸이 `없음`인 API만 토큰 없이 호출, `선택`은 토큰이 있으면 회원 기준으로 응답 |
| 비회원 범위 (v2) | `없음`은 회원 API(가입·로그인·중복 확인·시·군·구·토큰)와 `/health/`만, `선택`은 레시피 목록(`GET /recipes/`)·레시피 상세(`GET /recipes/{id}/`)만. 그 외 재고·추천·요리 완료·커뮤니티·점수·뱃지·랭킹은 모두 `필요` |
| 실패 | 토큰이 없으면 `401 not_authenticated`, 만료·위조면 `401 token_invalid` |

- **프론트 저장 위치**: access는 메모리(Pinia), refresh는 localStorage
- **프론트 401 처리 규칙** (`api/` 모듈의 Axios 인터셉터 한 곳에서만 처리)
  1. `invalid_credentials`(로그인 실패): 아무것도 하지 않음, 화면에 메시지만 표시
  2. 그 외 401: refresh로 **한 번만** 재발급 → 원래 요청을 다시 보냄. 여러 요청이 동시에 실패하면 재발급이 끝날 때까지 기다렸다가 다시 보냄
  3. 재발급도 실패(`/auth/token/refresh/`가 401): 토큰 삭제 → 로그인 화면으로 이동
- simplejwt의 기본 에러 응답은 공통 예외 처리기에서 아래 0.2 형식(`token_invalid`)으로 바꿉니다.

### 0.2 에러 응답

모든 에러는 같은 형식으로 응답합니다. (DRF 커스텀 예외 처리기로 통일)

```json
{
  "error": {
    "code": "validation_error",
    "message": "입력값을 확인해 주세요.",
    "fields": {
      "nickname": ["이미 사용 중인 닉네임이에요."]
    }
  }
}
```

- `fields`는 `validation_error`일 때만 포함하며, 배열 안의 항목은 `items.1.ingredient_id`처럼 위치로 표시합니다.
- `message`는 화면에 그대로 보여줄 수 있는 문구입니다.
- 일부 에러는 화면 처리에 필요한 값을 `detail`에 함께 담습니다. (예: `duplicate_capture`의 기존 캡처 ID)

| HTTP | code | 상황 |
| :---: | --- | --- |
| 400 | `validation_error` | 입력값 오류 |
| 400 | `invalid_file` | 파일 형식·용량 위반 |
| 401 | `not_authenticated` | 토큰이 없음 |
| 401 | `token_invalid` | 토큰 만료·위조·블랙리스트 (재발급 대상) |
| 401 | `invalid_credentials` | 로그인 실패 (이메일·비밀번호 구분 없음, 탈퇴 계정 포함) |
| 403 | `permission_denied` | 작성자가 아님, 비공개 계정의 게시글 등 권한 없음 |
| 404 | `not_found` | 없는 리소스, 다른 사용자의 재고·캡처·추천 |
| 409 | `conflict` | 상태가 맞지 않는 요청 (이미 확정된 캡처, 이미 처리된 재고, 완료된 거래 등) |
| 409 | `duplicate_capture` | 이미 확정한 캡처와 같은 이미지 (계속하려면 `allow_duplicate=true`로 다시 요청) |
| 409 | `revert_not_allowed` | 취소 불가 (시간 경과, 확정된 주, 이미 취소됨, 이후 다른 처리 있음) |
| 429 | `too_many_requests` | 호출 횟수 제한 초과 (요청 문장 추천, 비회원 레시피 API 제한 여부는 0.8 참고) |
| 502 | `external_api_error` | LLM·외부 API 실패로 대체 결과도 없음 |

### 0.3 목록 페이지 나누기

| 방식 | 대상 | 요청 | 응답 |
| :--- | --- | --- | --- |
| 커서 (무한 스크롤) | 피드, 나눔 목록, 채팅 목록, 알림, 점수 내역, 팔로워·팔로잉, 받은 팔로우 요청 | `?cursor={next}` | `{ "results": [...], "next": "cD0yMDI2...", "has_next": true }` |
| 페이지 번호 | 레시피 검색 (비회원 레시피 결과는 v2 제외) | `?page=1` | `{ "results": [...], "count": 132, "page": 1, "next": 2, "has_next": true }` |
| 나누지 않음 | 댓글, 시·군·구, 재료 그룹, 냉장고 재고 | — | `{ "results": [...] }` |
| 상위 50명 | 지역 랭킹 | — | `{ "results": [...], "my_rank": {...} }` (3.5 참고) |

- `next`가 `null`이면 마지막입니다. (커서 방식은 다음 커서 값, 페이지 방식은 다음 페이지 번호)
- 한 번에 가져오는 개수: 피드·나눔 10개, 알림·점수 내역·팔로워 20개, 레시피 12개
- DRF 기본 `CursorPagination`, `PageNumberPagination`을 상속해 응답 모양만 맞춥니다.

### 0.4 주소 규칙

- Base URL `/api/v1`, 복수형 명사, 단어는 하이픈, 끝에 `/` (예: `/api/v1/inventory-items/`)
- 조회 `GET`, 생성 `POST`, 단순 수정 `PATCH`, 삭제 `DELETE`
- 재고 이벤트·점수·알림이 따라오는 동작은 하위 경로 동사로 `POST` (예: `POST /inventory-items/use-oldest/`)
- 요청 본문에 정의되지 않은 필드(예: v2에서 뺀 `quantity`·`price`·`storage`)가 와도 무시합니다. (`400` 아님, DRF serializer 기본 동작)
- 켜고 끄는 관계(좋아요·관심, 팔로우)는 토글 하나가 아니라 `POST`(추가)와 `DELETE`(취소)로 나눕니다. 같은 요청을 여러 번 보내도 결과가 같습니다.

### 0.5 형식

| 항목 | 규칙 |
| :--- | --- |
| 필드 이름 | snake_case (데이터 명세서 컬럼명과 맞춤) |
| 시각 | ISO 8601, 한국 시간 오프셋 포함 (`2026-11-27T11:34:00+09:00`) |
| 날짜 | `YYYY-MM-DD` |
| 금액 | v2 제외 (가격·할인·배송비를 받지 않음) |
| 수량 | v2 제외 (모든 재료 presence, 수량·단위를 받지 않음) |
| 표시용 값 | 먼저 쓸 재료 여부 등은 서버가 계산해서 함께 응답 (남은 일수·임박 상태·수량 단계·냉장고 칸은 v2 제외) |

- **화면 표시 형식**: 프론트는 시각을 `2026-11-27 11:34`, 날짜를 `2026-11-27`로 표시합니다. (공통 함수 `formatDateTime`, `formatDate`)

### 0.6 이미지 업로드

- 게시글·프로필·레시피 단계 사진은 **먼저 업로드**하고, 작성·수정 API에는 받은 `image_path`만 보냅니다.
- 캡처는 인식을 바로 해야 하므로 `POST /captures/`에 파일을 직접 보냅니다.
- 서버는 파일을 `default_storage`로 저장·삭제합니다. 개발·시연은 Django media 폴더이며, 배포(확장) 시 설정만 외부 저장소로 바꿉니다.
- 캡처 원본은 확정 후 7일이 지나면 삭제되며, 이후 응답의 `image_url`은 `null`입니다.
- 업로드만 하고 쓰지 않은 이미지는 정리 배치로 삭제합니다. (확장)

### 0.7 공통 객체

**score**: 점수가 바뀔 수 있는 API 응답에 포함 (SCR-01)

```json
{
  "score": {
    "delta": 6,
    "reason": "먼저 쓸 재료 2개 소진",
    "current_score": 72,
    "capped": false
  }
}
```

- 가점 조건을 채우지 못하면 `delta`는 0이고 `reason`에 이유를 담습니다. (예: `"등록 당일 처리는 점수가 없어요"`)
- 점수 규칙이 적용되지 않는 동작(등록 취소 등)은 `"score": null`
- `capped`: 하루 가점 상한으로 잘렸으면 `true` (화면에 "오늘 가점 상한 도달" 표시)
- 점수 집계 시간(월요일 00:00~05:00)에는 `delta`가 0이고 `reason`에 집계 중이라는 안내를 담습니다.
- 여러 규칙이 함께 적용되면 `delta`는 합계, `reason`은 대표 사유 1개

**badges_earned**: 뱃지를 판정하는 API 응답에 포함 (`POST /captures/{id}/confirm/`·`add-items/`, `POST /recipe-completions/`, `POST /posts/{id}/trade-status/`, `PATCH /shopping-memos/{id}/`, `POST /posts/feed/brag/`·`recipe/`, 없으면 빈 배열). 이번 요청으로 받은 뱃지만 담고, `score.delta`에는 뱃지 보너스를 더하지 않습니다.

```json
{ "badges_earned": [{ "code": "first_capture", "name": "첫 캡처 등록", "icon": "capture", "category": "feature", "bonus_points": 0 }] }
```

**quantity**: v2 제외 (수량·단위·사용량 입력 제외, 모든 재료 presence)

**expiry**: v2 제외 (소비기한 계산·표시·임박 상태 전부 제외)

**zone**, **storage**: v2 제외 (냉장고 그림·보관 위치를 다루지 않음, 컬럼 삭제)

**use_first** (v2 신규): 먼저 쓸 재료 여부 (서버 계산)

- 양념(분류 '소스·양념')을 뺀 재료를 그룹 단위로, 그룹마다 기준일(active 건의 `purchase_date` + 그룹의 보관 기준 일수, 여러 건이면 가장 빠른 날짜)이 빠른 순으로 줄 세워 상위 30%(올림, 최소 1개)
- 얼린 건(`is_frozen`)은 보관 기준 일수를 90일로 계산 (원래 90일보다 긴 재료는 그대로)
- 기준일과 보관 기준 일수(`keep_days`)는 서버에서 순서를 정할 때만 쓰고 응답에 넣지 않음 (소비기한이 아님)
- 경계에 걸친 날짜는 통째로 빼고, 그 결과가 0개면 기준일이 가장 빠른 묶음은 넣음 / 기준일이 모두 같으면 먼저 쓸 재료 없음 (사례 표: 기능 명세서 INV-04)
- 비율은 `score_rule(expiring_used).params.use_first_ratio` (기본 0.3), Admin에서 조정
- 서버 함수: `get_use_first_group_ids(user)`, 보유 그룹은 `get_owned_group_ids(user)` (inventory/services.py, 추천·점수가 같은 함수 사용)

**follow_status**: 사용자와의 팔로우 관계

- `none`(관계 없음) / `requested`(요청됨, 승인 대기) / `accepted`(팔로잉)

### 0.8 호출 횟수 제한

비회원 제한은 DRF 기본 Throttling으로, 요청 문장 추천은 저장된 추천 요청 수로 셉니다. 값은 개발하면서 조정합니다.

| 대상 | 기준 | 제한 | 클래스 |
| :--- | --- | --- | --- |
| ~~비회원 API (`/guest/recipes/`, `/ingredient-groups/`)~~ | — | v2 제외 (두 API 모두 비회원 호출 대상 아님) | — |
| 비회원 레시피 목록·상세 | IP | 분당 60회 (목록·상세 합산) | `AnonRateThrottle` |
| 요청 문장 추천 (`POST /recommendations/`, trigger=`query`) | 사용자 | 하루 30회 (한국 시간 기준, 저장된 요청만 셈) | 오늘 저장된 `recommendation_request`(trigger=`query`) 수 |

### 0.9 필터

- 레시피 목록(`GET /recipes/`)의 `dish_type`, `source`는 query serializer로 검증하고 view에서 거릅니다. (`django-filter` 안 씀)
- 그 외 목록 API의 Query 필터(`trade_status`, `share_type`, `region_code` 등)는 `django-filter`의 FilterSet으로 정의합니다.

---

## 1. 엔드포인트 목록

| 기능 ID | 메서드 | 경로 | 설명 | 인증 | 우선 |
| :--- | :---: | --- | --- | :---: | :---: |
| AUTH-01 | POST | `/auth/signup/` | 회원가입 | 없음 | P0 |
| AUTH-01 | POST | `/auth/email/send-code/` | 이메일 인증번호 보내기 | 없음 | P0 |
| AUTH-01 | POST | `/auth/email/verify-code/` | 이메일 인증번호 확인 | 없음 | P0 |
| AUTH-07 | POST | `/auth/password-reset/send-code/` | 비밀번호 찾기 인증번호 보내기 | 없음 | P1 |
| AUTH-07 | POST | `/auth/password-reset/` | 새 비밀번호 정하기 | 없음 | P1 |
| AUTH-01 | GET | `/auth/check-email/` | 이메일 중복 확인 | 없음 | P0 |
| AUTH-01 | GET | `/auth/check-nickname/` | 닉네임 중복 확인 | 없음 | P0 |
| AUTH-01 | GET | `/regions/` | 시·군·구 목록 | 없음 | P0 |
| AUTH-02 | POST | `/auth/login/` | 로그인 | 없음 | P0 |
| AUTH-06 | GET | `/auth/social/` | 쓸 수 있는 소셜 로그인 | 없음 | P1 |
| AUTH-06 | POST | `/auth/social/{provider}/` | 소셜 로그인 (google·kakao·naver) | 없음 | P1 |
| AUTH-06 | POST | `/auth/social/signup/` | 소셜 가입 | 없음 | P1 |
| AUTH-02 | POST | `/auth/token/refresh/` | 토큰 재발급 | 없음 (refresh) | P0 |
| AUTH-02 | POST | `/auth/logout/` | 로그아웃 (refresh 블랙리스트) | 없음 (refresh) | P0 |
| AUTH-02 | GET | `/users/me/` | 내 정보 | 필요 | P0 |
| 공통 | GET | `/health/` | 서버 상태 확인 (`{"status": "ok"}`) | 없음 | P0 |
| ADM-01 | GET | `/ingredient-groups/` | 재료 그룹 목록·검색 (칩 추가 검색) | 필요 | P0 |
| ADM-01 | GET | `/ingredients/` | 표준 재료 자동완성 (칩 화면에서 안 씀) | 필요 | P0 |
| INV-01 | POST | `/captures/` | 캡처 업로드·인식 (품목·구매일만) | 필요 | P0 |
| INV-01 | GET | `/captures/{capture_id}/` | 캡처·인식 결과 조회 | 필요 | P0 |
| INV-01 | POST | `/captures/{capture_id}/retry/` | 인식 재시도 | 필요 | P0 |
| INV-02 | POST | `/captures/{capture_id}/confirm/` | 인식 결과 확정·재고 저장 | 필요 | P0 |
| INV-02 | POST | `/captures/{capture_id}/add-items/` | 확정한 캡처에서 빠뜨린 품목 추가 | 필요 | P0 |
| INV-03 | POST | `/inventory-items/` | 재료 직접 추가 (1~20건, 넣은 날짜만) | 필요 | P0 |
| INV-04 | GET | `/inventory-items/` | 내 재료 (재고 목록) | 필요 | P0 |
| INV-06 | POST | `/inventory-items/turn-off/` | 칩 끄기 (그 그룹 모든 건 없음, 신규) | 필요 | P0 |
| INV-06 | POST | `/inventory-items/use-oldest/` | 1건 다 씀 (그 그룹 가장 오래된 건, 신규) | 필요 | P0 |
| INV-06 | POST | `/inventory-items/set-frozen/` | 얼림 표시·해제 (그 그룹 모든 건, 신규) | 필요 | P0 |
| INV-06 | POST | `/inventory-events/revert/` | 칩 처리 되돌리기 (점수 없는 이벤트, 신규) | 필요 | P0 |
| INV-05 | GET | `/inventory-items/{item_id}/` | 재고 상세·이력 (빼는 쪽으로 기울어 있음, v1 코드는 #49에서 삭제) | 필요 | 제외 (v2, 코드 삭제) |
| INV-05 | PATCH | `/inventory-items/{item_id}/` | 개봉·남은 양·소비기한 수정 | 필요 | 제외 (v2, 코드 삭제) |
| INV-05·09 | POST | `/inventory-items/{item_id}/move/` | 보관 위치 변경 | 필요 | 제외 (v2, 코드 삭제) |
| INV-06 | POST | `/inventory-items/{item_id}/use-up/` | 다 씀 (구매 건 하나) | 필요 | 삭제 (`use-oldest/`로 대체) |
| INV-06 | POST | `/inventory-items/{item_id}/discard/` | 버림 | 필요 | 제외 (v2, 코드 삭제) |
| REC-01 | POST | `/recommendations/` | RAG 추천 요청 (자동·한 문장 요청, REC-06 공용) | 필요 | P0 |
| REC-01 | POST | `/recommendations/impressions/{impression_id}/click/` | 추천 클릭 기록 | 필요 | P0 |
| REC-03 | GET | `/recipes/{recipe_id}/` | 레시피 상세 | 선택 | P0 |
| REC-05 | GET | `/recipes/{recipe_id}/completion-preview/` | 완료 확인 화면 데이터 | 필요 | P0 |
| REC-05 | POST | `/recipe-completions/` | 요리 완료·다 쓴 재료 없음 처리 | 필요 | P0 |
| REC-07 | GET | `/guest/recipes/` | 비회원 재료로 레시피 보기 | 없음 | 제외 (v2) |
| AUTH-03 | PATCH | `/users/me/` | 프로필 수정 (공개 여부 포함) | 필요 | P1 |
| AUTH-03 | POST | `/users/me/password/` | 비밀번호 변경 | 필요 | P1 |
| AUTH-04 | POST | `/users/me/withdraw/` | 회원 탈퇴 | 필요 | P1 |
| AUTH-05 | GET | `/users/{user_id}/` | 사용자 프로필 | 필요 | P1 |
| AUTH-05 | GET | `/users/{user_id}/posts/` | 사용자 게시글 (피드 / 나눔) | 필요 | P1 |
| 공통 | POST | `/uploads/images/` | 이미지 업로드 | 필요 | P0 (자랑 글 사진), P1 (그 외) |
| INV-07 | POST | `/inventory-events/revert/` | 점수가 걸린 처리 취소 (P0 API를 넓힘) | 필요 | P1 |
| INV-07 | GET | `/recipe-completions/recent/` | 지금 취소할 수 있는 요리 완료 | 필요 | P1 |
| INV-07 | GET·POST | `/recipe-completions/{completion_id}/revert/` | 요리 완료 취소 미리 보기·취소 | 필요 | P1 |
| INV-07 | POST | `/inventory-items/{item_id}/cancel/` | 등록 취소 | 필요 | 제외 (v2) |
| INV-08 | POST | `/inventory-items/{item_id}/check/` | "아직 있나요?" 응답 | 필요 | 제외 (v2) |
| REC-02 | GET | `/welcome-card/` | 오늘의 냉장고 카드 표시 여부·재고 상태 | 필요 | 제외 (v2) |
| REC-02 | POST | `/recommendations/{request_id}/next/` | 다음 순위 추천 보기 | 필요 | 제외 (v2) |
| REC-02 | POST | `/recommendations/{request_id}/dismiss/` | 오늘은 그만 보기 | 필요 | 제외 (v2) |
| REC-04 | GET | `/recipes/` | 레시피 목록·검색 (메인·비회원 기본 화면) | 선택 | P0 |
| REC-04 | POST | `/recipes/{recipe_id}/like/` | 레시피 좋아요 (즐겨찾기) | 필요 | P1 |
| REC-04 | DELETE | `/recipes/{recipe_id}/like/` | 레시피 좋아요 취소 | 필요 | P1 |
| REC-09 | GET | `/recipes/{recipe_id}/share/` | 레시피를 받을 수 있는 사람 | 필요 | P1 |
| REC-09 | POST | `/recipes/{recipe_id}/share/` | 레시피를 알림으로 보내기 | 필요 | P1 |
| RPT-01 | GET | `/reports/daily/` | 오늘의 변화 | 필요 | 제외 (v2) |
| RPT-02 | GET | `/reports/weekly/` | 주간 리포트 | 필요 | 제외 (v2) |
| RPT-03 | GET | `/reports/monthly/` | 월간 가계부 | 필요 | 제외 (v2) |
| SCR-02 | GET | `/scores/weekly/` | 점수 게이지·요일별 추이 | 필요 | P1 |
| SCR-02 | GET | `/users/me/score-events/` | 점수 내역 | 필요 | P1 |
| SCR-03 | GET | `/badges/` | 뱃지 목록 (획득 여부 포함) | 필요 | P1 |
| SCR-03 | PUT | `/badges/equipped/` | 프로필에 붙일 업적 뱃지 고르기 | 필요 | P1 |
| SCR-04 | GET | `/rankings/region/` | 지역 랭킹 (신규) | 필요 | P1 |
| REC-08 | GET | `/shopping-memos/` | 장보기 메모 목록 (신규) | 필요 | P1 |
| REC-08 | POST | `/shopping-memos/` | 장보기 메모 추가 (재료 그룹 또는 직접 입력) | 필요 | P1 |
| REC-08 | PATCH | `/shopping-memos/{memo_id}/` | 장보기 메모 완료 표시·해제 | 필요 | P1 |
| REC-08 | DELETE | `/shopping-memos/{memo_id}/` | 장보기 메모 삭제 | 필요 | P1 |
| COM-01 | GET | `/posts/feed/` | 피드 목록 | 필요 | P0 |
| COM-02 | GET | `/posts/feed/completions/` | 자랑 글에 연결할 완료 기록 | 필요 | P0 |
| COM-02 | POST | `/posts/feed/brag/` | 자랑 글 작성 | 필요 | P0 |
| COM-03 | POST | `/posts/feed/recipe/` | 레시피 공유 글 작성 | 필요 | P1 |
| COM-04 | GET | `/posts/{post_id}/` | 게시글 상세 | 필요 | P0 |
| COM-02·03·06 | PATCH | `/posts/{post_id}/` | 게시글 수정 | 필요 | P0 (자랑 글), P1 (그 외) |
| COM-02·03·06 | DELETE | `/posts/{post_id}/` | 게시글 삭제 | 필요 | P0 (자랑 글), P1 (그 외) |
| COM-05 | GET | `/posts/share/` | 나눔 게시판 목록 | 필요 | P1 |
| COM-06 | POST | `/posts/share/` | 나눔 글 작성 | 필요 | P1 |
| COM-06 | POST | `/posts/{post_id}/trade-status/` | 거래 상태 변경 | 필요 | P1 |
| COM-07 | GET | `/posts/{post_id}/comments/` | 댓글 목록 | 필요 | P0 |
| COM-07 | POST | `/posts/{post_id}/comments/` | 댓글·답글 작성 | 필요 | P0 |
| COM-07 | PATCH | `/comments/{comment_id}/` | 댓글 수정 | 필요 | P0 |
| COM-07 | DELETE | `/comments/{comment_id}/` | 댓글 삭제 | 필요 | P0 |
| COM-08 | POST | `/posts/{post_id}/reaction/` | 좋아요·관심 추가 | 필요 | P0 |
| COM-08 | DELETE | `/posts/{post_id}/reaction/` | 좋아요·관심 취소 | 필요 | P0 |
| COM-09 | POST | `/users/{user_id}/follow/` | 팔로우·팔로우 요청 | 필요 | P1 |
| COM-09 | DELETE | `/users/{user_id}/follow/` | 언팔로우·요청 취소 | 필요 | P1 |
| COM-09 | GET | `/users/{user_id}/followers/` | 팔로워 목록 | 필요 | P1 |
| COM-09 | GET | `/users/{user_id}/followings/` | 팔로잉 목록 | 필요 | P1 |
| COM-09 | DELETE | `/users/me/followers/{user_id}/` | 팔로워 삭제 | 필요 | P1 |
| COM-09 | GET | `/users/me/follow-requests/` | 받은 팔로우 요청 목록 | 필요 | P1 |
| COM-09 | POST | `/users/me/follow-requests/{user_id}/accept/` | 팔로우 요청 승인 | 필요 | P1 |
| COM-09 | POST | `/users/me/follow-requests/{user_id}/reject/` | 팔로우 요청 거절 | 필요 | P1 |
| COM-10 | POST | `/posts/{post_id}/chat/` | 채팅 시작 | 필요 | P1 |
| COM-10 | GET | `/chats/` | 내 채팅 목록 | 필요 | P1 |
| COM-10 | DELETE | `/chats/{room_id}/` | 채팅방 삭제 (내 화면에서만) | 필요 | P1 |
| COM-10 | GET | `/chats/{room_id}/messages/` | 메시지 목록 (폴링) | 필요 | P1 |
| COM-10 | POST | `/chats/{room_id}/messages/` | 메시지 보내기 | 필요 | P1 |
| COM-10 | PATCH | `/chat-messages/{message_id}/` | 메시지 수정 | 필요 | P1 |
| COM-10 | DELETE | `/chat-messages/{message_id}/` | 메시지 삭제 | 필요 | P1 |
| COM-10 | POST | `/chats/{room_id}/read/` | 읽음 처리 | 필요 | P1 |
| COM-10 | POST | `/chats/{room_id}/block/` | 상대 차단 | 필요 | P1 |
| COM-10 | DELETE | `/chats/{room_id}/block/` | 차단 해제 | 필요 | P1 |
| COM-10 | POST | `/chats/{room_id}/report/` | 상대·메시지 신고 | 필요 | P1 |
| NOTI-02 | GET | `/notifications/unread-count/` | 안 읽은 알림 수 (폴링) | 필요 | P1 |
| NOTI-02 | GET | `/notifications/` | 알림 목록 | 필요 | P1 |
| NOTI-02 | POST | `/notifications/{notification_id}/read/` | 알림 읽음 | 필요 | P1 |
| NOTI-02 | POST | `/notifications/read-all/` | 모두 읽음 | 필요 | P1 |
| NOTI-02 | DELETE | `/notifications/{notification_id}/` | 알림 삭제 | 필요 | P1 |
| NOTI-02 | DELETE | `/notifications/` | 알림 전체 삭제 | 필요 | P1 |

> 인증 칸 `필요` = 비로그인 호출 불가 (v2: 비로그인은 회원 API·`/health/`·레시피 목록·상세만)
> v2 우선순위: P0 = AUTH-01·02, INV-01~04·06, REC-01·03·04·05, SCR-01, ADM-01·02, COM-01·02·04·07·08. P1 = 나머지 (그중 먼저 REC-08, SCR-04, SCR-03, COM-05·06, 그 다음 COM-03·09, NOTI, 프로필 등)
> NOTI-01, BAT-01~04, ADM-02~04는 API 없이 서버 내부 처리·관리 명령·Django Admin으로 동작합니다. ([4장](#4-관리-명령배치) 참고)
> 자동 생성 API 문서: `/api/schema/swagger-ui/` (drf-spectacular, 개발 환경)

---

## 2. P0 상세

### 2.1 회원 (AUTH)

#### `POST /auth/signup/`: 회원가입 (AUTH-01)

**Request**

```json
{
  "email": "jongyun@example.com",
  "email_token": "ImpvbmcuLi4i:1wAbCd:Xy...",
  "password": "fridge1234!",
  "password_confirm": "fridge1234!",
  "nickname": "냉장고지킴이",
  "region_code": "30200",
  "household_size": 1,
  "preferred_cuisines": ["국&찌개", "반찬"]
}
```

| 필드 | 필수 | 규칙 |
| :--- | :---: | --- |
| email | O | 이메일 형식, 중복 불가 |
| email_token | O | 인증번호를 확인하고 받은 토큰 (30분 유효, 같은 이메일로 가입할 때만 사용) |
| password, password_confirm | O | Django 비밀번호 검증, 두 값 일치 |
| nickname | O | 2~20자, 중복 불가 |
| region_code | | `/regions/`의 코드 |
| household_size | | 1~10 |
| preferred_cuisines | | `밥` / `국&찌개` / `반찬` / `일품` / `후식` 중 다중 (공공 레시피 요리 종류와 같은 값) |

**Response `201`**

```json
{
  "user": {
    "id": 12,
    "email": "jongyun@example.com",
    "nickname": "냉장고지킴이",
    "profile_image_url": null,
    "region": { "region_code": "30200", "sido_name": "대전광역시", "sigungu_name": "유성구" }
  },
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

- 가입 즉시 로그인 상태가 됩니다.
- 비회원 선택 재료 옮기기: v2에서 제외 ("가입 없이 써 보기" 시작 화면 제외)
- **Errors**: `400 validation_error` (이메일·닉네임 중복, 이메일 인증 안 함(`fields.email`), 비밀번호 규칙·불일치)

#### `POST /auth/email/send-code/`: 이메일 인증번호 보내기 (AUTH-01)

**Request**: `{ "email": "jongyun@example.com" }`

**Response `200`**

```json
{ "expires_in": 300, "resend_after": 60, "is_console": false }
```

- 6자리 번호를 메일로 보냅니다. 다시 보내면 이전 번호는 쓸 수 없습니다.
- `is_console`: 메일 설정(`EMAIL_HOST_USER`·`EMAIL_HOST_PASSWORD`)이 없어서 백엔드 터미널에 번호를 출력했으면 `true` (개발용)
- **Errors**: `400 validation_error` (형식, 이미 가입한 이메일), `429 too_many_requests` (같은 이메일은 1분에 한 번, 같은 IP는 1시간에 20번), `502 external_api_error` (메일 보내기 실패, 바로 다시 요청 가능)

#### `POST /auth/email/verify-code/`: 이메일 인증번호 확인 (AUTH-01)

**Request**: `{ "email": "jongyun@example.com", "code": "048213" }`

**Response `200`**: `{ "email_token": "ImpvbmcuLi4i:1wAbCd:Xy..." }`

- 번호는 5분 동안 쓸 수 있고, 한 번 확인하면 다시 쓸 수 없습니다.
- **Errors**: `400 validation_error` (`fields.code`: 번호 틀림, 만료, 5번 넘게 틀림)

#### `GET /auth/check-email/?email=` · `GET /auth/check-nickname/?nickname=`: 중복 확인 (AUTH-01)

- 입력칸에서 포커스가 빠질 때 호출합니다.

**Response `200`**

```json
{ "available": false, "message": "이미 사용 중인 닉네임이에요." }
```

#### `GET /regions/`: 시·군·구 목록 (AUTH-01)

- 전체(약 250개)를 시·도별로 묶어서 한 번에 응답합니다.

**Response `200`**

```json
{
  "results": [
    {
      "sido_name": "대전광역시",
      "sigungu": [
        { "region_code": "30200", "sigungu_name": "유성구" },
        { "region_code": "30170", "sigungu_name": "서구" }
      ]
    }
  ]
}
```

#### `POST /auth/login/`: 로그인 (AUTH-02)

**Request**

```json
{ "email": "jongyun@example.com", "password": "fridge1234!" }
```

**Response `200`**: 회원가입 응답과 같은 형식 (`user`, `access`, `refresh`)

- **Errors**: `401 invalid_credentials` ("이메일 또는 비밀번호를 확인해 주세요") → 프론트 인터셉터는 재발급·이동 없이 메시지만 표시

#### `POST /auth/token/refresh/`: 토큰 재발급 (AUTH-02)

- **인증**: 없음 (본문의 refresh로 확인)

**Request**

```json
{ "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." }
```

**Response `200`**

```json
{ "access": "eyJ...새 access", "refresh": "eyJ...새 refresh" }
```

- 이전 refresh는 블랙리스트에 등록됩니다. 프론트는 새 refresh로 localStorage를 바꿉니다.
- **Errors**: `401 token_invalid` (만료·블랙리스트·위조) → 프론트는 토큰 삭제 후 로그인 화면으로 이동

#### `POST /auth/logout/`: 로그아웃 (AUTH-02)

- **인증**: 없음 (본문의 refresh로 확인, access가 만료돼도 로그아웃되도록 헤더를 보지 않음)

**Request**

```json
{ "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." }
```

- refresh를 블랙리스트에 등록합니다. → **Response `204`**
- 프론트는 응답과 관계없이 메모리의 access와 localStorage의 refresh를 지웁니다.

#### `GET /users/me/`: 내 정보 (AUTH-02)

**Response `200`**

```json
{
  "id": 12,
  "email": "jongyun@example.com",
  "nickname": "냉장고지킴이",
  "profile_image_url": null,
  "bio": null,
  "household_size": 1,
  "preferred_cuisines": ["국&찌개", "반찬"],
  "region": { "region_code": "30200", "sido_name": "대전광역시", "sigungu_name": "유성구" },
  "is_public": true,
  "pending_follow_request_cnt": 0,
  "date_joined": "2026-11-27T10:12:00+09:00"
}
```

- `pending_follow_request_cnt`: 받은 팔로우 요청 수 (비공개 계정, P1)

---

### 2.2 기준 데이터

#### `GET /ingredient-groups/`: 재료 그룹 목록·검색 (INV-03 칩 추가 검색, COM-03)

- **인증**: 필요 (v2, 비회원 시작 화면 제외)
- **Query**: `q` (그룹명 검색 = 내 재료 화면의 재료 추가 검색, pg_trgm 유사도 순), 없으면 전체 그룹 (분류·그룹명 가나다순)
  - `featured`: v2 제외 (비회원 시작 화면 기본 칩 제외)
- 칩 하나 = 재료 그룹 하나, 칩 묶음 제목은 `category` (채소·과일 / 육류 / 수산물 / 유제품·계란 / 가공식품 / 곡류·가루 / 소스·양념)
- 검색 정렬(예: "파"에서 파인애플이 대파보다 먼저)과 다른 이름(달걀 → 계란)은 지금 방식 유지, 시간이 남으면 보완

**Response `200`**

```json
{
  "results": [
    { "group_id": 3, "group_name": "계란", "category": "유제품·계란", "icon": "egg" },
    { "group_id": 7, "group_name": "대파", "category": "채소·과일", "icon": "green_onion" }
  ]
}
```

- `icon`: 재료 그림 키 (`ingredient_group.icon`), 없으면 `null` → 프론트는 분류 기본 그림 사용

- 검색 규칙: 이름에 검색어가 들어 있거나 유사도 0.3 이상이면 결과에 포함, 유사도 높은 순 → 같으면 가나다순 (`/ingredients/`도 같음)
- **Errors**: `400 validation_error` (빈 검색어), `401` (로그인 필요)

#### `GET /ingredients/`: 표준 재료 자동완성 (INV-02, INV-03)

- v2: 칩 화면의 재료 추가 검색에서는 쓰지 않습니다. (그룹 검색 `GET /ingredient-groups/?q=` 사용) 캡처 확인 화면 재료 선택 등 다른 화면 사용 여부는 추후 결정
- **Query**: `q` (재료명 검색, pg_trgm 유사도 순) 또는 `group_id` (그룹의 표준 재료 전체, 가입 직후 재료 넣기에서 사용), 둘 중 하나 필수

**Response `200`**

```json
{
  "results": [
    {
      "ingredient_id": 21,
      "ingredient_name": "저지방우유",
      "group": { "group_id": 5, "group_name": "우유", "icon": "milk" }
    }
  ]
}
```

- v2 제외 필드: `default_storage`, `available_storages`, `quantity_mode`, `default_unit` (컬럼 삭제)

- `group_id`만 보내면 그룹의 표준 재료를 가나다순으로, `q`와 함께 보내면 두 조건을 모두 적용
- **Errors**: `400 validation_error` (`q`·`group_id` 둘 다 없음, 빈 검색어), `401` (로그인 필요)

---

### 2.3 재고 (INV)

#### `POST /captures/`: 캡처 업로드·인식 (INV-01)

- **Content-Type**: `multipart/form-data`
  - `image` (jpg·png·webp, 10MB 이하)
  - `allow_duplicate` (선택, `true`면 같은 이미지 경고를 넘기고 진행)
- **처리**
  1. 이미지 SHA-256 계산 → 같은 사용자의 확정된 캡처와 같고 `allow_duplicate`가 아니면 LLM 호출 없이 `409 duplicate_capture`
  2. 업로드부터 비전 LLM 결과까지 한 요청에서 처리 (동기, 서버 시간 제한 20초), 화면은 응답이 올 때까지 "인식 중" 표시
  3. LLM 응답은 Pydantic 스키마로 검증 (이름·주소·연락처 필드 없음)
  4. v2: 품목(재료)과 구매일만 인식합니다. 수량·가격·할인·배송비·금액 합계 인식과 검증은 제외
- 업로드 화면에는 "캡처는 인식을 위해 외부 AI로 전송되며, 확정 후 7일 뒤 삭제돼요"를 표시합니다.

**Response `201`** (인식 성공)

```json
{
  "capture_id": 88,
  "status": "recognized",
  "image_url": "http://localhost:8000/media/captures/3f9c….jpg",
  "platform": "coupang",
  "purchase_date": "2026-11-26",
  "error_message": null,
  "items": [
    {
      "capture_item_id": 501,
      "raw_product_name": "곰곰 무항생제 대란 30구",
      "is_food": true,
      "is_frozen": false,
      "predicted_ingredient": { "ingredient_id": 3, "ingredient_name": "계란", "group_id": 3, "group_name": "계란" },
      "confirmed_ingredient": null,
      "is_excluded": false
    },
    {
      "capture_item_id": 502,
      "raw_product_name": "탐사 키친타월 6롤",
      "is_food": false,
      "is_frozen": false,
      "predicted_ingredient": null,
      "confirmed_ingredient": null,
      "is_excluded": false
    }
  ],
  "warnings": []
}
```

- v2 제외 필드: `order_total_amount`, `order_discount_amount`, `delivery_fee`, `items[].raw_quantity_text`, `predicted_price`, `predicted_quantity`, `predicted_unit`
- `image_url`: 전체 주소 (개발 서버는 프론트와 주소가 달라서), 파일 이름은 추측할 수 없는 임의 값
- `platform`: `coupang` / `kurly` / `emart` / `naver` / `other` / `null`
- `purchase_date`: 주문일이 보이지 않거나 오늘 이후로 읽히면 `null` → 확인 화면에서 오늘로 시작
- `predicted_ingredient`: 사용자가 확정한 상품 별칭(product_alias) 정확 일치 → LLM이 상품명을 읽으면서 고른 재료 그룹의 대표 재료 순으로 예측. LLM이 고르지 않았거나 목록에 없는 이름이면 `null`, 식재료가 아니면 예측하지 않음
- `predicted_ingredient`가 `null`이고 `is_food = true`면(과자·음료·즉석식품, 그룹이 없는 재료) 확인 화면에서 제외로 시작하고 "맞는 재료를 찾지 못했어요" 안내, 체크하면 재료를 골라야 저장
- `is_food = false`는 확인 화면에서 기본 제외 상태
- `is_frozen`: 캡처에 냉동 표시가 보이거나 상품명에 "냉동"이 있으면 `true` (냉장·상온·표시 없음은 `false`), 확인 화면의 "냉동" 체크 기본값
- `warnings`
  - `no_items_found`: 품목을 하나도 찾지 못함 (`items = []`) → 화면에서 직접 추가 버튼

**Response `201`** (인식 실패, 이미지는 저장됨)

```json
{ "capture_id": 89, "status": "failed", "error_message": "인식 시간이 초과됐어요. 다시 시도해 주세요.", "items": [], "warnings": [] }
```

**Response `409`** (같은 이미지)

```json
{
  "error": {
    "code": "duplicate_capture",
    "message": "이미 등록한 캡처예요. 빠뜨린 재료만 추가로 넣을 수 있어요.",
    "detail": { "capture_id": 71, "confirmed_at": "2026-11-20T19:03:00+09:00" }
  }
}
```

- 화면은 `detail.capture_id`의 확인 화면을 열어 빠뜨린 품목만 추가합니다. (`add-items/`) `allow_duplicate=true`는 API에만 남아 있고 화면에서는 쓰지 않습니다.
- `error_message`는 화면 문구 (시간 초과 / 그 밖의 실패 두 가지), 자세한 사유는 `capture.error_message`(Admin)에만 남김
- 파일 형식은 확장자가 아니라 파일 앞부분(매직 넘버)으로 확인
- **Errors**: `400 invalid_file` (이미지 없음, 형식, 10MB 초과), `409 duplicate_capture`

#### `GET /captures/{capture_id}/`: 캡처 조회 (INV-01, INV-02)

- 새로고침해도 확인 화면을 다시 그릴 수 있도록 `POST /captures/`와 같은 형식으로 응답합니다.
- 확정된 캡처는 `status = "confirmed"`, 품목에 `confirmed_*` 값을 포함합니다.
- 원본이 삭제된 캡처는 `image_url = null`입니다.
- `items[].is_registered`: 이미 재고로 넣은 품목이면 `true` (다 쓴 재료 포함, 등록 취소한 재료는 `false`). `POST /captures/`, `retry/` 응답에도 있습니다.

#### `POST /captures/{capture_id}/retry/`: 인식 재시도 (INV-01)

- `status = "failed"`인 캡처만 가능하며, 저장해 둔 원본 이미지로 다시 인식합니다. 응답은 `POST /captures/`와 같은 형식의 `200`입니다.
- **Errors**: `409 conflict` (실패 상태가 아님)

#### `POST /captures/{capture_id}/confirm/`: 인식 결과 확정·재고 저장 (INV-02)

- 확인 화면에서 고친 내용은 프론트가 들고 있다가 "저장"할 때 한 번에 보냅니다. 서버는 한 트랜잭션으로 처리합니다.

**Request**

```json
{
  "purchase_date": "2026-11-26",
  "items": [
    { "capture_item_id": 501, "is_excluded": false, "ingredient_id": 3 },
    { "capture_item_id": 502, "is_excluded": true }
  ]
}
```

| 필드 | 필수 | 규칙 |
| :--- | :---: | --- |
| purchase_date | O | 오늘 또는 그 이전 날짜 (미래 날짜 불가) |
| items[] | O | 캡처의 모든 capture_item을 빠짐없이 포함 |
| items[].is_excluded | O | `true`면 나머지 필드 생략 가능 |
| items[].is_frozen | X | 얼린 재료인지, 생략하면 인식한 값 |
| items[].ingredient_id | 제외 안 함이면 `group_id`와 둘 중 하나 | 표준 재료 (예측한 재료를 그대로 쓸 때) |
| items[].group_id | 제외 안 함이면 `ingredient_id`와 둘 중 하나 | 재료 그룹 (검색으로 바꿨을 때), 그룹의 대표 표준 재료로 저장 |

- v2 제외 필드: `order_discount_amount`, `delivery_fee`, `items[].quantity`, `unit`, `price`, `storage` (와도 무시, 0.4 참고)
- 할인·배송비의 식재료 몫 계산은 v2 제외

**Response `201`**

```json
{
  "capture_id": 88,
  "status": "confirmed",
  "created_items": [
    { "item_id": 1201, "event_id": 9001, "ingredient_name": "계란", "purchase_date": "2026-11-26" }
  ],
  "warnings": [],
  "badges_earned": [{ "code": "first_capture", "name": "첫 캡처 등록", "icon": "capture", "category": "feature", "bonus_points": 0 }]
}
```

- v2 제외 필드: `food_discount_amount`, `food_delivery_fee`, `created_items[].expiry`, `most_urgent`
- `warnings`
  - `amount_mismatch`: v2 제외 (금액 검증 없음)
  - `possible_duplicate_order`: 구매일과 품목(다듬은 상품명, 제외 품목 빼고)이 모두 같은 확정 캡처가 있음 (저장은 됨)
- **Errors**: `400 validation_error` (재료 미선택 품목, 미래 구매일), `409 conflict` (이미 확정·실패 상태)

#### `POST /captures/{capture_id}/add-items/`: 빠뜨린 품목 추가 (INV-02)

- 확정한 캡처에서 등록되지 않은 품목만 추가합니다. 넣은 날짜는 처음 확정한 구매일입니다.

**Request** (추가할 품목만, 1개 이상)

```json
{ "items": [{ "capture_item_id": 503, "group_id": 12 }] }
```

- `ingredient_id`와 `group_id` 중 하나, `is_frozen`은 선택 (`confirm/`과 같음)

**Response `201`**: `{ "capture_id": 88, "created_items": [ ...confirm/과 같은 형식... ], "badges_earned": [] }`

- **Errors**: `400 validation_error` (재료 미선택, 이 캡처의 품목이 아님, 중복), `409 conflict` (확정 전, 이미 등록된 품목)

#### `POST /inventory-items/`: 재료 직접 추가 (INV-03)

- 내 재료 화면의 "재료 추가"(그룹 검색 → 칩 선택)에서 사용합니다. (가입 직후 고른 재료 넣기는 v2 제외)
- v2: 재료는 있음/없음과 넣은 날짜(`purchase_date`)만 저장합니다. (모든 재료 presence)

**Request** (1~20건)

```json
{
  "items": [
    { "group_id": 7, "purchase_date": "2026-11-27" },
    { "ingredient_id": 40 }
  ]
}
```

| 필드 | 필수 | 규칙 |
| :--- | :---: | --- |
| group_id (v2 신규) | `ingredient_id`와 둘 중 하나 | 재료 그룹, 서버가 그룹의 대표 표준 재료(그룹과 같은 이름, presence)로 저장 |
| ingredient_id | `group_id`와 둘 중 하나 | 표준 재료 |
| purchase_date | | 생략 시 오늘, 미래 날짜 불가 |

- v2 제외 필드: `quantity`, `unit`, `price`, `storage` (와도 무시하고 저장하지 않음, 0.4 참고)
- 양념(분류 '소스·양념')은 화면에서 날짜 입력을 숨기고 오늘 날짜로 저장합니다. 응답에는 `purchase_date`가 있지만 화면은 "계속 있음"으로 표시합니다.
- 같은 재료(양념 포함)를 다시 사면 구매 건을 따로 기록합니다. (기존 건과 합치지 않음, 칩에 ×N)
- 빈 칩을 눌러 다시 추가할 때도 이 API를 씁니다. (`group_id`만, 날짜 = 오늘)
- 한 건이라도 오류면 전체를 저장하지 않습니다. (`fields`에 `items.1.purchase_date` 형식으로 위치 표시)

**Response `201`**: `{ "created_items": [ ...내 재료 목록의 재고 형식 + event_id... ], "revertible_until": "2026-11-28T10:30:00+09:00" }`

- `created_items[].event_id`: 등록(created) 이벤트 ID. 빈 칩 추가를 되돌릴 때 `POST /inventory-events/revert/`에 보냅니다.
- **Errors**: `400 validation_error` (그룹·재료 없음, 미래 날짜, 21건 이상)

#### `GET /inventory-items/`: 내 재료 (INV-04)

- active 재고를 **구매 건(lot) 단위로 평평하게** 응답합니다. 칩(그룹) 단위 묶기·분류별 묶기는 프론트가 합니다.
- 요약 숫자는 화면마다 같아야 하므로 서버가 `summary`로 함께 줍니다.
- 정렬: 넣은 날짜(`purchase_date`) 오래된 순 → 그룹명 가나다순 → `item_id` 순 (프론트의 칩 날짜·×N·칩 정렬이 이 순서를 사용)

**Response `200`**

```json
{
  "summary": { "total_count": 14 },
  "results": [
    {
      "item_id": 1203,
      "ingredient": { "ingredient_id": 25, "ingredient_name": "두부", "group_id": 25, "group_name": "두부", "category": "가공식품", "icon": "tofu" },
      "purchase_date": "2026-11-24",
      "is_frozen": false,
      "is_use_first": true,
      "is_sharing": false,
      "created_at": "2026-11-24T19:02:00+09:00"
    }
  ],
  "recently_used": [
    { "group_id": 7, "group_name": "대파", "category": "채소·과일", "icon": "green_onion", "last_used_at": "2026-11-25T20:10:00+09:00" }
  ]
}
```

- v2 제외 필드: `summary.expiring_count`, `summary.check_needed_count`, `zone`, `storage`, `purchase_price`, `is_opened`, `quantity`, `expiry`, `ingredient.quantity_mode`
- `recently_used` (v2 신규, 빈 칩): 지금 active 건이 없고, 최근 14일(오늘 포함, 이벤트의 `effective_date` 기준) 안에 마지막 건이 없음 처리(consumed·used_up·turned_off)된 그룹. 마지막 처리 시각 최신순. 누르면 `POST /inventory-items/`로 오늘 날짜 추가
- `ingredient.category` (v2 추가): 칩 묶음 제목 (분류 7개)
- `is_frozen` (v2 신규): 얼려 둔 건인지. 화면은 칩에 "냉동", 일부만 얼렸으면 "냉동 1건"으로 표시
- `is_use_first` (v2 신규): 이 건의 그룹이 먼저 쓸 재료인지 ([use_first](#07-공통-객체) 규칙), 양념은 항상 `false`
- `is_sharing`: 진행 중인 나눔 글에 연결된 재고 (P1)
- 프론트 묶기 규칙: 같은 `group_id`면 칩 하나로 묶고, 칩에는 남은 건 중 가장 오래된 `purchase_date`("N일째" 표기)와 건수(×N)를 표시. N일째는 넣은 날을 1일째로 셈 (오늘 넣으면 1일째)
- 칩 정렬: 분류 묶음 안에서 N일째 큰 순(= 남은 건 중 가장 오래된 `purchase_date`가 오래된 순), 같으면 가나다순. 양념(분류 '소스·양념')은 날짜 표시 없이 가나다순. 색 강조 없이 순서로만 구분 (먼저 쓸 재료 포함)

#### `GET /inventory-items/{item_id}/`: 재고 상세 (INV-05, P1)

> v2에서 빼는 쪽으로 기울어 있음 (기능 명세서 INV-05). 넣게 되면 아래 형식을 따릅니다.
> 2026-12-21 (#49): v1 상세 API(수량·가치·개봉 응답)는 화면에서 쓰는 곳이 없어 코드에서 삭제했습니다. 넣게 되면 아래 v2 형식으로 새로 구현합니다.

- active가 아닌 내 재고(다 씀·나눔·등록 취소)도 조회할 수 있습니다. (이력 확인용, `status`로 구분)

**Response `200`**: 내 재료 목록의 재고 형식에 아래 필드를 더해 응답

```json
{
  "status": "active",
  "share_post_id": null,
  "cancelable": false,
  "events": [
    { "event_id": 9001, "event_type": "created", "effective_date": "2026-11-24", "created_at": "2026-11-24T19:02:00+09:00", "revertible": false }
  ]
}
```

- v2 제외 필드: `remaining_value`, `opened_at`, `available_storages`, `has_opened_days`, `parent_item_id`, `storage`, `events[].quantity_delta`, `events[].value_delta`
- `status`: `active` / `used_up` / `shared` / `cancelled` (`discarded`는 v2에서 새로 생기지 않음), 칩 끄기·1건 다 씀·요리 완료는 모두 `used_up`이고 이벤트 타입(`turned_off` / `used_up` / `consumed`)으로 구분
- `events`: 최신순 전체
- `share_post_id`: 연결된 진행 중 나눔 글이 있으면 ID ("나눔하기" 대신 "나눔 글 보기", "나눔 중인 재료예요" 표시)
- `cancelable`: 등록 취소가 가능한지 (created 이후 다른 이벤트가 없을 때, INV-07)
- `revertible`: 취소 가능한 이벤트인지 (24시간 이내 + 원래 주 확정 전, INV-07)

#### `PATCH /inventory-items/{item_id}/`, `.../move/`, `.../discard/`, `.../use-up/`: v2 삭제

- 소비기한·수량·보관 위치·버림을 다루지 않으므로 코드에서도 삭제합니다. (v1 구현은 `v1-final` 태그로 보존)
- 구매 건 하나를 지정하던 다 씀(`use-up/`)은 그룹 단위의 `use-oldest/`로 대체합니다.

#### `POST /inventory-items/turn-off/`: 칩 끄기 (INV-06, v2 신규)

- 칩 메뉴의 "다 썼어요(없음 처리)"(×1) 또는 "전부 없음"(×2 이상)에서 호출합니다. 그 재료 그룹의 **active 구매 건 전부**를 없음 처리합니다. 버림도 별도 처리 없이 이 API로 처리합니다.

**Request**

```json
{ "group_id": 25 }
```

- **처리** (한 트랜잭션): 그 그룹의 내 active 재고를 `item_id` 순으로 잠근 뒤 상태를 다시 확인하고, 건마다 `status = used_up` + 이벤트 `turned_off` 기록
- 점수 없음: 칩 끄기에는 버린 경우도 포함되므로 가점을 주지 않습니다. (`score`는 항상 `null`)

**Response `200`**

```json
{
  "group_id": 25,
  "turned_off": [{ "item_id": 1203, "event_id": 9051 }, { "item_id": 1250, "event_id": 9052 }],
  "message": "두부 없음 처리",
  "score": null,
  "revertible_until": "2026-11-28T10:30:00+09:00"
}
```

- 토스트의 "되돌리기"는 `turned_off[].event_id` 전부를 `POST /inventory-events/revert/`로 보냅니다.
- `revertible_until` = 처리 + 24시간
- **Errors**: `400 validation_error` (`group_id` 없음), `409 conflict` (그 그룹의 active 재고 없음, "이미 처리된 재료예요.")

#### `POST /inventory-items/use-oldest/`: 1건 다 씀 (INV-06, v2 신규)

- 칩이 ×2 이상일 때 메뉴의 "가장 오래된 1건만 다 씀"에서 호출합니다. 서버가 그 그룹에서 얼리지 않은 것 중 가장 오래된 건을 고릅니다. (모두 얼렸으면 얼린 것 중 가장 오래된 건)

**Request**

```json
{ "group_id": 25 }
```

- **처리** (한 트랜잭션): 그 그룹의 내 active 재고 중 `is_frozen`(false 먼저) → `purchase_date` → `item_id` 순으로 첫 건을 잠그고 상태를 다시 확인한 뒤 `status = used_up` + 이벤트 `used_up` 기록
- 요리 완료(`POST /recipe-completions/`)의 그룹별 처리와 같은 서버 함수를 씁니다. (이벤트 타입만 `consumed`로 다름)
- 점수 없음: 다 씀 점수는 요리 완료의 다 쓴 재료 체크에만 줍니다. (`score`는 항상 `null`)
- ×1 칩에서 호출해도 동작하지만, 화면은 ×1이면 `turn-off/`를 씁니다.

**Response `200`**

```json
{
  "group_id": 25,
  "item_id": 1203,
  "event_id": 9050,
  "status": "used_up",
  "remaining_lot_cnt": 1,
  "message": "두부 1건 다 씀",
  "score": null,
  "revertible_until": "2026-11-28T10:30:00+09:00"
}
```

- `remaining_lot_cnt`: 처리 후 그 그룹에 남은 active 건수 (0이면 칩이 빈 칩으로 바뀜)
- **Errors**: `400 validation_error` (`group_id` 없음), `409 conflict` (그 그룹의 active 재고 없음, 동시에 처리됨)

#### `POST /inventory-items/set-frozen/`: 얼림 표시·해제 (INV-06, v2 신규)

- 칩 메뉴의 "얼려 뒀어요"·"녹였어요"에서 호출합니다. 그 재료 그룹의 **active 구매 건 전부**에 적용합니다.

**Request**

```json
{ "group_id": 25, "is_frozen": true }
```

- **처리** (한 트랜잭션): 그 그룹의 내 active 재고를 `item_id` 순으로 잠근 뒤 `is_frozen`을 바꿈. 같은 값을 다시 보내도 결과가 같음
- 재고가 늘거나 줄지 않으므로 이벤트와 점수를 남기지 않습니다. 되돌릴 때는 반대 값으로 다시 호출합니다.
- 캡처 저장(`confirm/`, `add-items/`)에서는 확인 화면에서 고른 냉동 여부로 저장합니다. 직접 추가는 항상 `false`로 시작합니다.

**Response `200`** (`lot_cnt`: 적용한 구매 건 수)

```json
{ "group_id": 25, "is_frozen": true, "lot_cnt": 2 }
```

- **Errors**: `400 validation_error` (`group_id`·`is_frozen` 없음), `409 conflict` (그 그룹의 active 재고 없음, "이미 처리된 재료예요.")

#### `POST /inventory-events/revert/`: 칩 처리 되돌리기 (INV-06, v2 신규, P0)

- 칩 끄기·1건 다 씀·빈 칩 추가 직후 토스트의 "되돌리기"에서 호출합니다.

**Request**

```json
{ "event_ids": [9051, 9052] }
```

- **조건** (하나라도 어기면 전체 실패)
  - 본인 재고의 이벤트
  - 처리 후 24시간 이내
  - P0는 점수 없는 이벤트만: `turned_off`, `used_up`, 빈 칩·직접 추가로 생긴 `created` (요리 완료의 `consumed` 취소는 P1, INV-07)
  - 아직 되돌리지 않은 이벤트이고, 그 재고에 이후 다른 처리가 없음
- **처리** (한 트랜잭션, 재고 행을 `item_id` 순으로 잠금)
  - `turned_off`·`used_up` → 같은 행을 `status = active`로 되돌림 (넣은 날짜 그대로)
  - `created` → 그 행을 `status = cancelled` (빈 칩 추가 되돌리기)
  - 이벤트마다 `reverted` 이벤트 기록 (`reverted_event_id` = 원래 이벤트)

**Response `200`**

```json
{
  "reverted": [
    { "event_id": 9051, "reverted_event_id": 9070, "item_id": 1203, "item_status": "active" },
    { "event_id": 9052, "reverted_event_id": 9071, "item_id": 1250, "item_status": "active" }
  ],
  "score": null
}
```

- 다시 추가와 다름: 되돌리기는 같은 행이 원래 날짜로 돌아오고, 다시 추가(`POST /inventory-items/`)는 오늘 날짜로 새 행이 생겨 선입 순서가 바뀝니다.
- **Errors**: `400 validation_error` (`event_ids` 비었음·중복), `404 not_found` (다른 사용자의 이벤트), `409 revert_not_allowed` (24시간 경과, 점수가 걸린 이벤트, 이미 되돌림, 이후 다른 처리 있음)

---

### 2.4 레시피·추천 (REC)

#### `POST /recommendations/`: RAG 추천 요청 (REC-01, REC-06)

- 요청·후보·LLM 응답·노출을 기록하는 동작이라 `POST`를 씁니다.

**Request**

```json
{ "trigger": "query", "query": "매콤한 국물 요리" }
```

| trigger | 용도 | 비고 |
| :--- | --- | --- |
| `home` | 내 재료 화면의 "이 재료로 추천받기" | 같은 날 같은 재고 조합·같은 시간대면 캐시 사용 |
| `refresh` | 새로 추천 받기 (자동 추천) | 캐시 사용 안 함, 이전 노출 레시피 후순위 |
| `query` | 한 문장 요청 추천 | `query` 필수 (1~100자), 캐시 사용 안 함, 사용자당 하루 30회. 같은 문장을 다시 보내면 오늘 그 문장으로 보여 준 레시피는 후순위 |
| `welcome` | 오늘의 냉장고 카드 | v2 제외 (REC-02 제외) |
| `ingredient` | 고른 재료로 추천 (REC-06) | `group_ids` 필수 (재료 그룹 1~10개), 캐시 사용 안 함. 같은 재료를 다시 고르면 오늘 그 재료로 보여 준 레시피는 후순위 |

- `meal_slot`은 서버가 요청 시각으로 계산합니다. (`breakfast` 05~10시 / `lunch` 10~14시 / `snack` 14~17시 / `dinner` 17~22시 / `late_night` 22~05시)
- **검색**
  - `ingredient`: 고른 재료 그룹이 하나라도 들어가는 레시피만, 고른 재료를 많이 쓰는 순 → 부족 재료 적은 순으로 상위 20개
  - `home`·`refresh`: 보유(칩)·먼저 쓸 재료 그룹과 레시피 재료 그룹의 겹침 점수
  - `query`: 요청 문장 임베딩 유사도 + 0.1 × 보유 비율로 상위 30개. 임베딩이 실패하면 재료 겹침 후보에서 LLM이 고름
- **생성**: `query`는 요청 조건을 먼저 따르고, 같은 조건이면 먼저 쓸 재료를 쓰는 레시피를 위로 올립니다. 요청 문장은 프롬프트에서 데이터로만 다룹니다.
- **나누기 (v2)**: 결과를 세 묶음으로 나눠 응답합니다. 한 레시피는 한 묶음에만 들어가며(`use_first` → `ready_now` → `one_more` 순), 묶음별 최대 3개, 후보는 묶음별 10개까지 기록. `query`는 나누지 않고 `query` 한 묶음에 최대 6개 (부족 재료 수로 거르지 않음), `ingredient`도 `ingredient` 한 묶음에 최대 6개 (거르지 않고 적은 순서로)
  - `use_first`: 먼저 쓸 재료를 쓰고 부족 재료가 1개 이하인 레시피 (맨 위)
  - `ready_now`: 지금 바로 만들 수 있어요 (양념(분류 '소스·양념')을 제외하고 세어 재료를 모두 보유)
  - `one_more`: 하나만 더 있으면 (양념을 제외하고 세어 부족 재료 1개, 장보기 메모에 추가 버튼 → `POST /shopping-memos/`)
- **처리 시간**: 동기 처리, 캐시 적중 1초 이내·미적중 수 초 (LLM 시간 제한 15초, 넘으면 검색 상위 결과로 대체), 화면은 카드 자리만 먼저 표시

**Response `200`**

```json
{
  "request_id": "6f1c2a4e-9b1d-4c1e-8f0a-2d3b4c5d6e7f",
  "status": "success",
  "cache_hit": false,
  "meal_slot": "dinner",
  "basis": "query",
  "query": "매콤한 국물 요리",
  "use_first_groups": [{ "group_id": 25, "group_name": "두부", "purchase_date": "2026-11-20" }],
  "recipes": [
    {
      "impression_id": 7001,
      "rank": 1,
      "section": "query",
      "recipe": {
        "recipe_id": 345,
        "recipe_name": "두부 고추장찌개",
        "image_url": "https://www.foodsafetykorea.go.kr/uploadimg/cook/10_00345_1.png",
        "dish_type": "국&찌개",
        "source": "public"
      },
      "reason": "매콤한 국물 요리 중 먼저 쓸 두부와 대파를 한 번에 쓸 수 있어요.",
      "used_groups": [{ "group_id": 25, "group_name": "두부", "is_use_first": true }],
      "use_first_used_cnt": 2,
      "owned_cnt": 4,
      "total_cnt": 5,
      "missing_groups": [{ "group_id": 31, "group_name": "청양고추" }],
      "substitutes": [{ "missing": "청양고추", "suggestion": "고춧가루로 대체할 수 있어요." }]
    }
  ]
}
```

- `section` (v2 신규): `use_first` / `ready_now` / `one_more` / `query`(한 문장 요청) / `ingredient`(고른 재료), 프론트는 이 값으로 묶어 표시 (`rank`는 묶음 안 순서)
- `use_first_groups` (v2 신규): 지금 먼저 쓸 재료 그룹 목록 (규칙은 [use_first](#07-공통-객체))
- `used_groups` (v1 `used_items` 대체): 레시피에 쓰이는 내 재료 그룹, 소비기한 `days_left`는 v2 제외
- `use_first_used_cnt` (v1 `expiring_used_cnt` 대체): 쓰이는 먼저 쓸 재료 수
- `missing_groups` (v2 신규): 양념 제외 부족 재료 (`one_more`는 1개, `query`는 여러 개일 수 있음, 1개일 때 "장보기에 담기" 버튼에서 사용), 그룹이 없는 재료는 `group_id`가 `null`이고 `group_name`에 재료 이름

- `status`
  - `success`: 검증을 통과한 LLM 선택이 1개 이상, LLM이 덜 고른 묶음은 검색 순서와 기본 문구로 채움 (`query`는 채우지 않고 고른 것만)
  - `fallback`: LLM 키 없음·호출 실패·시간 초과·유효한 선택 없음 → 검색 상위 결과, `reason`은 기본 문구
  - `off_topic`: LLM이 요리와 관계없는 요청으로 판단 → `recipes = []`, 화면에 "요리 요청을 입력해 주세요"
- `basis`: `use_first` (먼저 쓸 재료 기준, v1 `expiring` 대체) / `owned` (먼저 쓸 재료 없음) / `empty` (재고 없음 → `recipes = []`, 화면에 등록 안내) / `query` (요청 문장 기준) / `ingredient` (고른 재료 기준)
- `picked_groups`: 고른 재료 `[{ group_id, group_name }]`, 고른 재료로 추천이 아니면 빈 배열
- `recipes[].picked_names`: 고른 재료 중 이 레시피에 들어가는 재료 이름 (양념 포함)
- `owned_cnt`, `total_cnt`: 양념 제외 재료 기준 ("재료 5개 중 4개 보유")
- **Errors**: `502 external_api_error` (`query`에서 임베딩과 LLM이 모두 실패하거나, 임베딩이 실패했는데 재고도 없음 → 저장하지 않고 횟수에도 안 셈, "추천을 불러오지 못했어요" 안내), `400 validation_error` (`query`인데 요청 문장 없음·100자 초과, `ingredient`인데 `item_id` 없음), `429 too_many_requests` (요청 문장 추천 하루 횟수 초과)

#### `POST /recommendations/impressions/{impression_id}/click/`: 추천 클릭 기록 (REC-03)

- 상세 화면이 응답에서 `recommendation`을 받은 직후 프론트가 따로 호출합니다. (`is_clicked = TRUE`, 상세 조회는 데이터를 바꾸지 않음)
- **Response `204`** (여러 번 호출해도 같음)
- **Errors**: `404 not_found` (없거나 남의 노출)

#### `GET /recipes/{recipe_id}/`: 레시피 상세 (REC-03)

- **인증**: 선택 (비회원 열람 가능, v2에서 비회원이 볼 수 있는 화면은 레시피 목록·상세뿐)
- **Query**
  - `impression_id` (선택): 추천에서 들어온 경우 → 응답의 `recommendation`에 추천 이유 포함. 비회원, 남의 노출, 다른 레시피의 노출, 숫자가 아닌 값이면 `null`이고 상세는 그대로 응답
  - `groups`: v2 제외 (비회원 시작 화면 제외)

**Response `200`**

```json
{
  "recipe_id": 345,
  "recipe_name": "두부조림",
  "source": "public",
  "author": null,
  "feed_post_id": null,
  "dish_type": "반찬",
  "cooking_method": "조리기",
  "servings": 1,
  "image_url": "https://www.foodsafetykorea.go.kr/uploadimg/cook/10_00345_1.png",
  "tip": "간장은 저염 간장을 사용하면 나트륨을 줄일 수 있어요.",
  "is_active": true,
  "ingredients": [
    {
      "recipe_ingredient_id": 9120,
      "section": "주재료",
      "ingredient_name": "두부",
      "amount_text": "100g(1/3모)",
      "group_id": 25,
      "is_seasoning": false,
      "is_optional": false,
      "owned_status": "owned"
    }
  ],
  "steps": [{ "order": 1, "text": "두부는 1cm 두께로 썰어 소금을 뿌려 둔다.", "image_url": "https://..." }],
  "recommendation": { "impression_id": 7001, "reason": "먼저 쓸 두부와 대파를 한 번에 쓸 수 있어요." },
  "owned_cnt": 4,
  "total_cnt": 5,
  "can_complete": true
}
```

- `owned_status`: 회원은 `owned` / `missing` (`expiring`은 v2 제외), 비회원은 `null` (재고 없음)
  - 그룹 매칭이 안 된 재료는 `missing` ("내 재료 N/M"의 M에 들어가므로 숫자와 맞춤)
  - 물·육수류(`NOT_COUNTED_NAMES`)는 M에서 빠지므로 `unknown` → 화면에 표시하지 않음
  - 양념은 `is_seasoning = true`로 구분하고, 화면에는 보유 여부와 관계없이 "양념"으로 표시
- `owned_cnt`·`total_cnt`·`recommendation`: 비회원은 `null`
- `can_complete`: 비회원이면 `false` → "요리 완료"를 누르면 로그인 안내, 비활성 레시피도 `false` → 버튼 숨김
- `author`·`feed_post_id`: 사용자가 공유한 레시피면 작성자 닉네임과 원본 글 번호, 공공 레시피는 `null` (글이 삭제됐으면 `feed_post_id`도 `null`)
- 비공개 계정이 공유한 레시피는 본인과 승인된 팔로워가 아니면 `403` (비회원 포함, `completion-preview`와 요리 완료도 같음)
- 비활성 레시피는 `is_active = false`로 내용과 함께 응답 (화면에서 "삭제된 레시피예요", 완료 기록에서 들어온 경우 내용 표시)
- **Errors**: `404 not_found`, `429 too_many_requests` (비회원, 목록과 합산)

#### `GET /recipes/{recipe_id}/completion-preview/`: 완료 확인 화면 데이터 (REC-05)

- "요리 완료"를 누를 때 호출합니다. (누르는 시점의 재고 기준) 프론트는 이때 `request_key`(UUID)를 만들어 둡니다.
- **Query**: `impression_id` (선택). 내 노출이고 레시피도 같으면 그 번호를 응답에 돌려주고, 아니면 `null`
- v2: 레시피 재료 중 **내 재료(칩)만** 보여주고, 사용자는 다 쓴 재료만 체크합니다. (사용량 입력·구매 건 선택 없음)

**Response `200`**

```json
{
  "recipe_id": 345,
  "recipe_name": "두부조림",
  "impression_id": 7001,
  "ingredients": [
    {
      "recipe_ingredient_id": 9120,
      "ingredient_name": "두부",
      "amount_text": "100g(1/3모)",
      "group_id": 25,
      "group_name": "두부",
      "oldest_purchase_date": "2026-11-20",
      "lot_cnt": 2,
      "is_seasoning": false
    }
  ]
}
```

- 같은 그룹 active 재고가 있는 재료만 포함합니다.
- `is_seasoning`: 양념이면 `true` → 화면은 "양념 · 계속 있음"으로 표시만 하고 체크할 수 없음
- `oldest_purchase_date`: 다 씀 처리될 건의 넣은 날짜 (얼리지 않은 것 중 가장 오래된 건, 모두 얼렸으면 얼린 건), `lot_cnt`: 그 그룹의 active 건수 (2 이상이면 화면에 "1건 더 있음" 표시)
- v2 제외 필드: `quantity_mode`, `default_item_id`, `default_selected`, `candidates`
- "재료 추가"(레시피에 없는 재료) 사용 여부는 추후 결정

#### `POST /recipe-completions/`: 요리 완료·다 쓴 재료 없음 처리 (REC-05)

**Request**

```json
{
  "request_key": "0b9f2f7e-3c1a-4b7a-9d55-8f1f0e2a7c11",
  "recipe_id": 345,
  "impression_id": 7001,
  "used_up_group_ids": [25, 7],
  "confirm_without_inventory": false
}
```

| 필드 | 규칙 |
| :--- | --- |
| request_key | 필수, 완료 확인 화면을 열 때 프론트가 만든 UUID. 같은 키로 다시 보내면 새로 만들지 않고 처음 결과를 `200`으로 응답 |
| used_up_group_ids (v2) | 다 쓴 재료 그룹 ID 목록, 중복 불가. 그룹마다 **먼저 쓸 active 건 하나만** 없음 처리 (얼리지 않은 건부터 선입선출, 새로 산 건 유지). 체크 안 한 재료는 그대로 |
| impression_id | 선택, 추천에서 들어온 경우 완료 확인 화면 응답의 값. 내 노출이 아니거나 레시피가 다르면 `NULL`로 저장하고 완료는 그대로 처리 |
| confirm_without_inventory | `used_up_group_ids`가 비었으면 `true`로 보내야 완료 기록만 저장 (아니면 `400`) |

- v2 제외 필드: `servings`, `usages[]` (`usage_level`, `count`, `item_id`)
- 서버는 그룹마다 먼저 쓸 건(`is_frozen` false 먼저 → `purchase_date` → `item_id` 순)을 `item_id` 순으로 잠근 뒤 상태를 다시 확인하고, 한 트랜잭션으로 처리합니다. (`use-oldest/`와 같은 함수, 이벤트 타입 `consumed`)
- 먼저 쓸 재료는 잠금 직후 처리 전에 **한 번만** 계산합니다. (요리 완료 시점의 재고 기준, 체크 순서와 무관)
- 양념 그룹은 `used_up_group_ids`에 넣을 수 없습니다. (`400`, 완료 확인 화면에서는 "양념 · 계속 있음"으로 표시만)
- 다 쓴 재료를 장보기 메모에 자동으로 넣지 않습니다. 결과 화면의 "장보기에 담기" 버튼이 `consumed[].group_id`로 `POST /shopping-memos/`를 호출합니다. (12/23 변경)
- 프론트는 요청 중에 저장 버튼을 비활성화합니다.

**Response `201`** (처음 요청) / **`200`** (같은 `request_key`의 재요청, 처음 결과 그대로)

```json
{
  "completion_id": 520,
  "recipe_id": 345,
  "use_first_used_cnt": 1,
  "message": "먼저 쓸 재료 1개 소진",
  "consumed": [
    { "event_id": 9060, "item_id": 1203, "group_id": 25, "ingredient_name": "두부", "item_status": "used_up", "remaining_lot_cnt": 1 }
  ],
  "score": { "delta": 3, "reason": "먼저 쓸 재료 1개 소진", "current_score": 72, "capped": false },
  "is_settling": false,
  "badges_earned": [],
  "challenge": { "cooked_days": 3, "target_days": 4 },
  "revertible_until": "2026-11-28T12:40:00+09:00"
}
```

- v2 제외 필드: `used_value`, `consumed[].usage_level`, `quantity_delta`, `value_delta`
- `use_first_used_cnt` (v1 `expiring_used_cnt` 대체): 다 쓴 재료 중 먼저 쓸 재료 수
- `consumed[].remaining_lot_cnt` (v2 신규): 처리 후 그 그룹에 남은 건수 (1 이상이면 "1건 더 있음")
- `score.delta`: 다 쓴 그룹마다 먼저 쓸 재료면 +3(선입재고 소진, 고정), 아니면 +2(used_up), 두 조건이 겹치면 큰 쪽만 (2.5 참고)
- `is_settling`: 점수 집계 시간(월요일 00:00~05:00)에 완료해서 점수가 없는지
- `badges_earned`: 이 완료로 받은 뱃지 (뱃지 조건은 3.5 참고, 같은 `request_key`의 재요청에서는 빈 배열)
- `challenge` (v2 신규, 필드 이름은 구현 시 결정): "이번 주 요리한 날 N/4일" 뱃지 진행. `cooked_days` = 이번 주 요리한 날 수 (하루 여러 번 요리해도 1일, 이번 완료 포함), `target_days` = 뱃지 조건 값(기본 4). 챌린지는 별도 규칙 없이 이 진행 표시로 합침. 랭킹 화면은 같은 진행을 `GET /badges/`의 `progress`로 보여 줌
- 화면: 결과 메시지 + 점수·챌린지 진행 표시(`challenge`, "이번 주 요리한 날 3/4일") + "피드에 자랑하기"(`completion_id`로 COM-02 연결) + 취소 버튼 (`POST /recipe-completions/{completion_id}/revert/`, P1)
- **Errors**: `400 validation_error` (그룹 ID 중복, 보유 재료 없이 확인 안 함, `request_key` 없음), `404 not_found` (내 active 재고가 없는 그룹), `409 conflict` (다른 탭에서 재고가 바뀜 → "재고가 바뀌었어요. 다시 확인해 주세요")

#### `GET /guest/recipes/`: 비회원 재료로 레시피 보기 (REC-07)

- v2에서 제외: "가입 없이 써 보기" 시작 화면이 빠지고, 비회원은 레시피 목록(`GET /recipes/`)·상세만 봅니다.

---

### 2.5 점수 피드백 (SCR-01)

- 별도 API 없이, 점수가 바뀔 수 있는 API의 응답에 [`score` 객체](#07-공통-객체)를 포함합니다.
- 점수 규칙 값은 `score_rule`에 데이터 마이그레이션(`scores/0002_seed_score_rules`)으로 넣고, Admin(ADM-04)에서 조정합니다.

| 규칙 | 초기 점수 | 조건 |
| :--- | --- | --- |
| expiring_used (v2: 선입재고 소진) | +3 고정 (오래된 정도로 차등 없음, 묵히기 유도 방지) | 등록 다음 날부터(`min_days_after_created`) + 처리한 건의 그룹이 먼저 쓸 재료([use_first](#07-공통-객체))일 때. used_up과 겹치면 큰 쪽만(+3). 규칙 틀(`score_rule` code·params)은 그대로, 판정 기준만 변경 |
| used_up | +2 | 등록 다음 날부터, 선입재고 소진 가점 조건을 채우지 못한 다 씀 (v2: 요리 완료의 다 쓴 재료 체크에만) |
| discarded | v2 제외 (`is_active = FALSE`) | 감점 제거 |
| shared_done | +3 | 연결된 재고가 active일 때 (P1) |
| neglected | v2 제외 (`is_active = FALSE`) | 감점 제거, BAT-02 제외 |
| cooked (요리 완료, 2026-12-23 추가) | +2 | 요리 완료 때 하루 한 번 (다 쓴 재료를 체크하지 않아도 받음) |
| badge_bonus (뱃지 획득 보너스, v2 신규) | +3~5 고정, 주마다 받는 뱃지 3개만 (`badge.bonus_points`, Admin 조정) | 뱃지(SCR-03)를 받을 때. 하루 가점 상한에 넣지 않음 |
| 이번 주 챌린지 (v2 신규) | 없음 | 별도 규칙 없음. "이번 주 요리한 날 N/4일" 뱃지 진행 표시로 합침 (`POST /recipe-completions/` 응답의 `challenge`) |

- **하루 가점 상한**: 뱃지 보너스를 뺀 가점 규칙 전체 합계 +10 (서비스 상수 `DAILY_BONUS_CAP`, v2는 감점 규칙 없음), 넘으면 남은 만큼만 반영하고 `capped = true`, `reason` 뒤에 " (오늘 가점 상한 도달)"
- 실제 반영 점수가 0이면(조건 미충족, 상한 도달, 꺼진 규칙, 점수 집계 시간) 점수 이벤트를 만들지 않습니다.
- 이번 주 점수 행을 잠근 뒤 계산하므로, 같은 사용자의 처리가 동시에 들어와도 하루 상한이 깨지지 않습니다.

| 점수가 바뀌는 API | 적용 규칙 |
| :--- | --- |
| `POST /inventory-items/turn-off/` (v2 신규) | 점수 없음 (버린 경우도 포함되므로) |
| `POST /inventory-items/use-oldest/` (v2 신규) | 점수 없음 (다 씀 점수는 요리 완료의 다 쓴 재료 체크에만) |
| `POST /inventory-events/revert/` (v2 신규, P0) | 점수 없음 (점수 없는 이벤트만 되돌림) |
| `POST /recipe-completions/` | 다 쓴 그룹마다 판정: 먼저 쓸 재료는 expiring_used(선입재고 소진 +3), 아니면 used_up(+2), 겹치면 큰 쪽만 (등록 다음 날부터) |
| `POST /inventory-items/{id}/check/` (P1) | v2 제외 |
| `POST /posts/{id}/trade-status/` (P1) | done 변경 시 shared_done (연결된 재고가 active일 때) |
| `POST /inventory-events/revert/` 확장, `POST /recipe-completions/{id}/revert/` (P1) | 원래 점수의 반대 값을 원래 주·날짜에 기록 |

- 등록 취소(`cancel`)에는 점수가 없습니다. (`score: null`)
- 가점 조건을 채우지 못하면 `score.delta = 0`과 이유를 응답합니다.
- 프론트는 `score`가 있으면 토스트("+3점 · 먼저 쓸 재료 1개 소진", "+2점 · 두부 다 씀", "0점 · 등록 당일 처리는 점수가 없어요")와 게이지 애니메이션을 띄우고, 게이지 값은 `current_score`로 갱신합니다.

### 2.6 커뮤니티 (COM)

- 모두 로그인이 필요합니다.
- 비공개 계정(`users.is_public = FALSE`)의 피드 글은 **본인과 승인된 팔로워에게만** 보입니다. 목록에서는 빠지고, 상세·댓글·좋아요는 `403`입니다. (COM-09)

#### `POST /uploads/images/`: 이미지 업로드 (COM-02, 0.6)

multipart로 `image`와 `purpose`를 보냅니다.

| 필드 | 필수 | 규칙 |
| :--- | :---: | --- |
| image | O | jpg·png·webp. 파일 이름이 아니라 내용으로 형식을 확인 |
| purpose | O | `post`(10MB) / `profile`(5MB) / `recipe_step`(10MB) / `chat`(10MB) |

`201`

```json
{
  "image_path": "uploads/post/3/9ebc2a423cd84a54aa2bb4408624e892.png",
  "url": "http://localhost:8000/media/uploads/post/3/9ebc2a423cd84a54aa2bb4408624e892.png"
}
```

- 경로는 `uploads/{purpose}/{user_id}/{uuid}`입니다. 작성 API는 이 경로로 본인이 올린 이미지인지 확인합니다.
- 형식·용량 위반, 파일 없음은 `400 invalid_file`, `purpose` 오류는 `400 validation_error`

#### `GET /posts/feed/`: 피드 목록 (COM-01)

| 파라미터 | 기본값 | 규칙 |
| :--- | --- | --- |
| scope | `all` | `all`(전체) / `following`(승인된 팔로잉의 글만, 내 글은 빠짐) |
| type | `all` | `all` / `brag` / `recipe` |
| cursor | — | 이전 응답의 `next` |

`200`, 최신순 10개씩

```json
{
  "results": [
    {
      "post_id": 9005,
      "author": { "id": 2, "nickname": "미나네부엌", "profile_image_url": null },
      "feed_type": "brag",
      "thumbnail_url": "http://localhost:8000/media/uploads/post/seed/06.jpg",
      "content_preview": "두부를 먼저 바싹 볶아서 물기를 날리는 게 포인트예요.",
      "completion_badge": { "use_first_used_cnt": 3 },
      "badge_tags": [{ "code": "use_many_at_once", "name": "한 번에 재료 3개 소진" }],
      "recipe": { "recipe_id": 956, "recipe_name": "두부 채소 볶음밥" },
      "like_cnt": 3,
      "comment_cnt": 2,
      "is_liked": false,
      "created_at": "2026-12-17T20:15:00+09:00"
    }
  ],
  "next": "cD0yMDI2...",
  "has_next": true
}
```

- `content_preview`: 본문 앞 100자, 더 길면 끝에 `…`
- `completion_badge`, `recipe`: 연결된 완료 기록이 없으면 `null`. `recipe`는 볼 수 없는 비공개 계정의 레시피여도 `null`. `use_first_used_cnt`가 0이면 화면에 소진 표시를 그리지 않음
- `badge_tags`: 글에 태그로 붙인 작성자의 뱃지 (없으면 빈 배열). 작성·수정 요청의 `badge_codes`(받은 뱃지 코드 0~5개)로 정하고, 받지 않은 뱃지면 `400`. 수정에서 보내지 않으면 그대로. 글을 쓰면서 받은 첫 자랑 글·첫 레시피 공유 글 뱃지는 자동으로 추가
- 삭제된 글과 볼 권한이 없는 비공개 글은 제외
- 잘못된 `cursor`는 `404`

#### `GET /posts/{post_id}/`: 게시글 상세 (COM-04)

`200`

```json
{
  "post_id": 9005,
  "board": "feed",
  "author": { "id": 2, "nickname": "미나네부엌", "profile_image_url": null },
  "content": "두부를 먼저 바싹 볶아서 물기를 날리는 게 포인트예요.",
  "images": [
    {
      "image_path": "uploads/post/seed/06.jpg",
      "url": "http://localhost:8000/media/uploads/post/seed/06.jpg"
    }
  ],
  "reaction_cnt": 3,
  "is_reacted": false,
  "comment_cnt": 2,
  "is_mine": false,
  "created_at": "2026-12-17T20:15:00+09:00",
  "feed": {
    "feed_type": "brag",
    "completion_badge": { "use_first_used_cnt": 3 },
    "badge_tags": [{ "code": "use_many_at_once", "name": "한 번에 재료 3개 소진" }],
    "recipe": { "recipe_id": 956, "recipe_name": "두부 채소 볶음밥" }
  }
}
```

- `images[].image_path`는 수정할 때 남길 사진을 다시 보내는 데 씁니다.
- 삭제된 글은 작성자에게도 `404` "삭제된 게시글이에요", 볼 권한이 없는 비공개 글은 `403` "비공개 계정의 게시글이에요"

#### `GET /posts/feed/completions/`: 자랑 글에 연결할 완료 기록 (COM-02)

`200`, 최근 7일(지금부터 168시간) 안의 내 완료 기록을 최신순으로 전부 응답합니다. 없으면 `results = []`

```json
{
  "results": [
    {
      "completion_id": 12,
      "recipe_id": 956,
      "recipe_name": "두부 채소 볶음밥",
      "use_first_used_cnt": 2,
      "created_at": "2026-12-22T18:30:00+09:00"
    }
  ]
}
```

#### `POST /posts/feed/brag/`: 자랑 글 작성 (COM-02)

```json
{
  "content": "두부조림 완성!",
  "image_paths": ["uploads/post/3/9ebc2a423cd84a54aa2bb4408624e892.png"],
  "completion_id": 12
}
```

| 필드 | 필수 | 규칙 |
| :--- | :---: | --- |
| content | O | 1~2000자 (앞뒤 공백 제거) |
| image_paths | O | 1~5개, 순서대로 저장하고 첫 번째가 대표 사진. 본인이 `purpose=post`로 올린 이미지만, 중복 불가 |
| completion_id | | 최근 7일(지금부터 168시간) 안의 내 완료 기록. 레시피는 자동 연결 |

- `201`, 응답은 게시글 상세와 같음
- 남의 완료 기록, 7일이 지난 기록, 없는 번호는 모두 `400 validation_error`(`completion_id`)로 구분하지 않고 알림

#### `PATCH /posts/{post_id}/`: 게시글 수정 (COM-02)

- `content`, `image_paths` 중 보낸 값만 바꿉니다. 규칙은 작성과 같습니다.
- `image_paths`는 남길 사진까지 포함한 **전체 목록**입니다. 이미 글에 붙어 있는 사진은 다시 올리지 않고 상세의 `image_path`를 보냅니다.
- `completion_id`는 바꿀 수 없어서 보내도 무시합니다. (0.4)
- `200`, 응답은 게시글 상세와 같음 / 남의 글 `403` / 삭제된 글 `404`

#### `DELETE /posts/{post_id}/`: 게시글 삭제 (COM-02)

- `204`. 행은 남기고 `is_deleted`, `deleted_at`만 기록합니다. / 남의 글 `403` / 이미 삭제된 글 `404`

#### `POST /posts/{post_id}/reaction/` · `DELETE /posts/{post_id}/reaction/`: 좋아요 누르기·취소 (COM-08)

`200`, 처리한 뒤의 현재 상태

```json
{ "is_reacted": true, "reaction_cnt": 4 }
```

- 이미 누른 글에 `POST`, 안 누른 글에 `DELETE`를 보내도 `200`과 현재 상태를 응답합니다.
- 삭제된 글 `404`, 볼 권한이 없는 비공개 글 `403`
- 처음 눌렀을 때만 글 작성자에게 알림을 만듭니다. (NOTI-01)

#### `GET /posts/{post_id}/comments/`: 댓글 목록 (COM-07)

`200`, 나누지 않고 전부 오래된 순. 답글은 최상위 댓글의 `replies` 안에 들어 있습니다.

```json
{
  "results": [
    {
      "comment_id": 9001,
      "parent_id": null,
      "author": { "id": 3, "nickname": "자취생준호", "profile_image_url": null },
      "content": "두부 먼저 볶는 거 꿀팁이네요.",
      "is_deleted": false,
      "is_mine": false,
      "created_at": "2026-12-17T20:40:00+09:00",
      "replies": [
        {
          "comment_id": 9002,
          "parent_id": 9001,
          "author": null,
          "content": "삭제된 댓글입니다",
          "is_deleted": true,
          "is_mine": false,
          "created_at": "2026-12-17T20:52:00+09:00"
        }
      ]
    }
  ]
}
```

- 삭제된 댓글은 자리만 남기고, 작성자(`null`)와 원래 내용은 응답에 담지 않습니다.
- 게시글의 `comment_cnt`는 답글까지 세고 삭제된 댓글은 뺍니다.
- 삭제된 글 `404`, 볼 권한이 없는 비공개 글 `403`

#### `POST /posts/{post_id}/comments/`: 댓글·답글 작성 (COM-07)

```json
{ "content": "맛있겠어요", "parent_id": 9001 }
```

- `content`는 1~500자(앞뒤 공백 제거), `parent_id`는 선택
- `201`, 응답은 목록의 댓글 하나와 같음(`replies` 없음)
- 답글의 답글, 삭제된 댓글, 다른 글의 댓글에 달면 `400 validation_error`(`parent_id`)
- 삭제된 글 `409`, 볼 권한이 없는 비공개 글 `403`

#### `PATCH /comments/{comment_id}/` · `DELETE /comments/{comment_id}/`: 댓글 수정·삭제 (COM-07)

- 수정은 `{ "content": "..." }`를 보내고 `200`으로 고친 댓글을, 삭제는 `204`를 응답합니다.
- 남의 댓글 `403`(글 작성자도 마찬가지), 이미 삭제된 댓글 `404`
- 삭제된 글의 댓글은 수정할 수 없고(`409`), 삭제는 할 수 있습니다.

---

## 3. P1 요약

> 경로·주요 파라미터·응답 필드만 정의합니다. 공통 규칙(인증, 에러, 페이지, 공통 객체)은 0장을 따르며, 요청·응답 예시는 구현하면서 채웁니다.
> v2 우선순위 조정으로 P0가 된 `GET /recipes/`(REC-04)와 커뮤니티 COM-01·02·04·07·08도 이 장의 표를 기준으로 하며, 커뮤니티 P0의 요청·응답 예시는 [2.6](#26-커뮤니티-com)에 있습니다.

### 3.1 회원·프로필 (AUTH-03~05)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `PATCH /users/me/` | nickname, profile_image_path(`purpose=profile` 업로드 결과, 빈 문자열이면 사진 삭제), bio, household_size, preferred_cuisines, region_code, is_public 중 바꿀 값만 (하나도 없으면 `400`). region_code·household_size는 null이면 비움. "탈퇴한 사용자"로 시작하는 닉네임은 사용 불가 | 내 정보 (비공개 → 공개 전환 시 대기 중인 팔로우 요청 자동 승인, `auto_accepted_cnt` 포함) |
| `POST /auth/password-reset/send-code/` | email | `200` 회원가입 인증번호와 같은 응답 / `400` 이 이메일로 가입한 계정 없음 (소셜 가입 포함), `429`·`502`는 회원가입 인증번호와 같음 |
| `POST /auth/password-reset/` | email, email_token(`/auth/email/verify-code/` 응답), new_password, new_password_confirm | `204`, 이 계정의 모든 refresh 블랙리스트 / `400` (인증 안 함·30분 지남, 비밀번호 규칙·확인 불일치) |
| `POST /users/me/password/` | current_password, new_password, new_password_confirm | `204`, 이 계정의 모든 refresh 블랙리스트 (모든 기기에서 다시 로그인, 이미 발급된 access는 만료될 때까지 유효) / `400` (현재 비밀번호 불일치, 새 비밀번호 규칙·확인 불일치) |
| `GET /auth/social/` | — | results: provider, authorize_url (키가 있는 서비스만, 화면이 뒤에 `&state=`를 붙임) |
| `POST /auth/social/{provider}/` | code, state | 가입한 사람: is_new=false + 로그인 응답 / 처음: is_new=true, signup_token(10분) / `404` 모르는 서비스, `403` 막힌 계정, `502` 외부 서비스 실패 |
| `POST /auth/social/signup/` | signup_token, nickname, region_code·household_size·preferred_cuisines(선택, 회원가입과 같은 규칙) | `201` 로그인 응답 / `400` 닉네임 중복, `409` 토큰 만료·이미 가입 |
| `POST /users/me/withdraw/` | password (소셜로 가입한 계정은 보내지 않음) | `204`, 이 계정의 모든 refresh 블랙리스트 / `400` (비밀번호 불일치) |
| `GET /users/{user_id}/` | — | id, nickname, profile_image_url, bio, region, is_public, is_withdrawn, can_view(비공개·비승인이면 false), this_week_score(can_view = false면 null), badges[{code, name, icon, count}](프로필에 붙인 업적 뱃지, 최대 3개, can_view = false면 빈 배열), follower_cnt, following_cnt, follow_status, is_me |
| `GET /users/{user_id}/posts/` | board=`feed`(기본)/`share`, cursor | 피드 카드 또는 나눔 목록 항목 (can_view = false면 feed는 빈 목록, 나눔 글은 그대로 보임) |

### 3.2 이미지 업로드

| API | 요청 | 응답 |
| :--- | --- | --- |
| `POST /uploads/images/` | multipart: image(jpg·png·webp), purpose=`post`/`profile`/`recipe_step`/`chat` (profile 5MB, 나머지 10MB 이하) | image_path, url |

### 3.3 재고 (INV-07~09)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `POST /inventory-events/revert/` (P0 API 확장) | event_ids | P0 형식 + score / 점수가 걸린 이벤트도 허용, 조건에 "원래 주 확정 전" 추가 (MIN(처리 + 24시간, 다음 월요일 00:00)) |
| `GET /recipe-completions/recent/` | — | results: completion_id, recipe_id, recipe_name, created_at, revertible_until (최신순) |
| `GET /recipe-completions/{completion_id}/revert/` | — | 취소하면 바뀌는 것 미리 보기, 저장하지 않음 (응답 형식은 아래 POST와 같음) |
| `POST /recipe-completions/{completion_id}/revert/` | delete_posts (연결한 자랑 글이 삭제되는 것을 확인했으면 true, 기본 false) | completion_id, recipe_id, recipe_name, restored_items[] (item_id, group_id, ingredient_name, purchase_date), score (delta = 뱃지 보너스까지 합한 변화, cook_delta = 요리 점수만, current_score), badges_revoked[] (badges_earned와 같은 형식), deleted_posts[] (post_id, content_preview, like_cnt, comment_cnt), revertible_until / `404` 없는 기록·남의 기록, `409 conflict` 자랑 글이 있는데 delete_posts가 false, `409 revert_not_allowed` 시간 경과·이미 취소·확정된 주·이후 재료가 바뀜 |
| `POST /inventory-items/{item_id}/cancel/` | — | item_id, status = `cancelled` / `409 revert_not_allowed` (등록 이후 다른 처리 있음) |
| `POST /inventory-items/{item_id}/check/` | v2 제외 (소비기한 기준 확인 요청 제외) | — |
| `POST /inventory-items/{item_id}/move/` (소분) | v2 제외 (INV-09 드래그 이동 제외) | — |

- 드래그(INV-09) 확인 창: v2에서 제외 (냉장고 그림 없음)
- 칩 끄기·1건 다 씀·빈 칩 추가의 되돌리기는 P0 (`POST /inventory-events/revert/`, 2.3 참고)
- 처리 취소 시 reverted 이벤트와 반대 점수는 원래 이벤트의 날짜·주로 기록됩니다.

### 3.4 레시피·추천 (REC-02·04·06)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `GET /welcome-card/` | v2 제외 (REC-02 오늘의 냉장고 카드 제외) | — |
| `POST /recommendations/` (trigger=`welcome`) | v2 제외 | — |
| `POST /recommendations/{request_id}/next/` | v2 제외 | — |
| `POST /recommendations/{request_id}/dismiss/` | v2 제외 | — |
| `POST /recommendations/` (trigger=`ingredient`) | item_id | 추천 응답과 같음 / 후보 없으면 recipes = [] |
| `GET /recipes/` | q, dish_type, source=`all`/`public`/`user`(최근에 올린 것 먼저)/`favorite`(내가 좋아요를 누른 레시피), sort=`relevance`/`owned_ratio`/`owned_cnt`, page | recipe_id, recipe_name, image_url, dish_type, source, owned_cnt, total_cnt, like_cnt, is_liked (비공개 계정이 공유한 레시피는 본인과 승인된 팔로워에게만) |
| `POST /recipes/{recipe_id}/like/` · `DELETE` | — | is_liked, like_cnt (여러 번 보내도 결과가 같음) / 없거나 삭제된 레시피 `404`, 비공개 계정의 레시피 `403` |
| `GET /recipes/{recipe_id}/share/` | — | results: id, nickname, profile_image_url, is_sent (승인된 팔로워와 팔로잉, 닉네임순) / 없거나 삭제된 레시피 `404`, 볼 수 없는 레시피 `403` |
| `POST /recipes/{recipe_id}/share/` | user_ids (1~20명) | sent_cnt (새로 보낸 사람 수, 이미 보낸 사람은 세지 않음) / 팔로워도 팔로잉도 아닌 사람이 섞이면 `400`, 아무에게도 보내지 않음 |

- `GET /recipes/` (v2, P0): 인증 `선택`, 메인(첫 화면)이자 비회원 기본 화면(레시피 목록)
  - `q`: 메뉴명 포함 또는 유사도 0.3 이상, 재료명 일치, 재료 그룹명 일치 중 하나면 찾음. 띄어 쓴 검색어는 단어마다 찾아 모두 맞는 레시피만
  - `sort=relevance`(기본): 메뉴명에 맞은 레시피 먼저, 그 안에서는 메뉴명이 비슷한 순, 검색어가 없으면 `recipe_id` 순
  - `sort=owned_ratio`: 보유 비율 높은 순, 비율이 같으면 보유 재료가 많은 순, 비회원은 `relevance`로 처리 (`400` 아님)
  - `sort=owned_cnt`: 보유 재료가 많은 순, 같으면 `total_cnt`가 작은(부족한 재료가 적은) 순, 비회원은 `relevance`로 처리. 첫 화면은 검색어가 없을 때 이 정렬을 씀
  - `source=favorite`: 로그인 필요, 비회원은 `401`
  - `like_cnt`는 비회원에게도 보이고, `is_liked`는 비회원이면 `false`
  - `total_cnt`: 양념과 물·육수류를 뺀 재료 수 (그룹 없는 재료도 포함, 같은 그룹은 하나로 셈)
  - `owned_cnt`: 그중 보유한 재료 수, 비회원은 `owned_cnt`·`total_cnt` 모두 `null`
  - **Errors**: `400 validation_error`, `404 not_found` (없는 페이지), `429 too_many_requests` (비회원)

**Response `200`** (`?dish_type=반찬`)

```json
{
  "results": [
    {
      "recipe_id": 2,
      "recipe_name": "새우 두부 계란찜",
      "image_url": "https://www.foodsafetykorea.go.kr/uploadimg/cook/10_00028_2.png",
      "dish_type": "반찬",
      "source": "public",
      "owned_cnt": 3,
      "total_cnt": 6
    }
  ],
  "count": 574,
  "page": 1,
  "next": 2,
  "has_next": true
}
```

- 오늘의 냉장고 카드(REC-02): v2에서 제외, 메인(첫 화면)은 레시피 목록(REC-04) 중심입니다.
- 추천 모달의 "새로 추천 받기" = `trigger=refresh`(LLM 다시 호출), 요청 결과를 보고 있으면 같은 문장으로 `trigger=query` (하루 횟수에 포함)

### 3.5 점수·뱃지·랭킹 (SCR-02·03·04, RPT 제외)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `GET /reports/daily/` | v2 제외 (리포트 제거 → 뱃지로 대체) | — |
| `GET /reports/weekly/` | v2 제외 | — |
| `GET /reports/monthly/` | v2 제외 | — |
| `GET /scores/weekly/` | — | week_start, week_end, is_settling, current_score, gauge(0~100), is_full, daily[{date, score}], recent_events(5개), challenge{cooked_days, target_days} (아래 참고) |
| `GET /users/me/score-events/` | cursor | results[{score_event_id, delta, reason, rule_code, effective_date, created_at}] (지난주까지 전체, 최신순 20개씩) |
| `PUT /badges/equipped/` | codes (받은 업적 뱃지 코드, 0~3개, 보일 순서대로) | equipped(코드 목록) / `400` 받지 않은 뱃지·업적이 아닌 뱃지·3개 초과 |
| `GET /badges/` | — | equipped(지금 프로필에 보이는 뱃지 코드, 고른 적이 없으면 최근에 받은 업적), results[{code, name, description, icon, category(`recipe`/`feature`/`achievement`), badge_type, bonus_points, is_earned, earned_count, last_earned_at, progress{current, target}}] (아래 참고) |
| `GET /rankings/region/` (v2 신규) | week=`this`/`last` (기본 이번 주), region_code (기본 내 활동 지역) | 순위 항목 [rank, user{id, nickname, profile_image_url}, score, is_me], my_rank, my_status (아래 참고) |

- 리포트 금액 규칙: v2 제외
- 뱃지 (v2): `first_capture`, `first_share`, `weekly_cooked_days`, `weekly_use_first`, `streak_80_3weeks` (조건과 점수는 기능 명세서 SCR-03)
  - 못 받은 뱃지도 모두 응답 (사용하지 않는 뱃지는 제외)
  - `is_earned`: 첫 달성 뱃지는 받은 적이 있는지, 주간·연속 뱃지는 이번 주에 받았는지. `earned_count`는 지금까지 받은 횟수, `last_earned_at`은 받은 적이 없으면 `null`
  - `progress`: 지금 값과 목표 (예: 3/4일, 1/3주, 첫 달성 뱃지는 0/1 또는 1/1)
  - `icon`: 그림 키 (`capture`, `share`, `cook`, `use_first`, `streak`), 그림은 화면이 고름
  - 챌린지는 별도 규칙 없이 "이번 주 요리한 날 N/4일" 뱃지 진행 표시로 합침 (`POST /recipe-completions/` 응답의 `challenge`)
- 지역 랭킹: 회원 활동 지역(시·군·구) 기준 주간 점수 순위, 비공개 계정 제외, 상위 50명
- 상단 메뉴: 레시피 · 내 재료 · 커뮤니티 · 랭킹. 뱃지는 마이페이지와 랭킹 화면에서 보여 줍니다.

#### `GET /scores/weekly/`: 이번 주 점수 요약 (SCR-02)

**Response `200`**

```json
{
  "week_start": "2026-12-21",
  "week_end": "2026-12-27",
  "is_settling": false,
  "current_score": 58,
  "gauge": 58,
  "is_full": false,
  "daily": [
    { "date": "2026-12-21", "score": 55 },
    { "date": "2026-12-22", "score": 55 },
    { "date": "2026-12-23", "score": 58 },
    { "date": "2026-12-24", "score": null }
  ],
  "recent_events": [
    {
      "score_event_id": 31,
      "delta": 3,
      "reason": "먼저 쓸 재료 두부 소진",
      "rule_code": "expiring_used",
      "effective_date": "2026-12-23",
      "created_at": "2026-12-23T19:10:00+09:00"
    }
  ],
  "challenge": { "cooked_days": 2, "target_days": 4 }
}
```

- `current_score`: 그 주 점수 기록이 없으면 기본 점수 50 (조회할 때 주간 점수 행을 만들지 않음)
- `gauge`: 0~100으로 자른 값, `is_full`: 100점 이상인지 ("목표 달성")
- `daily`: 월~일 7개 (예시는 4개만 표시). 그날까지의 누적 점수이고, 점수가 없던 날은 전날과 같음. 아직 오지 않은 날은 `null`
- `recent_events`: 그 주 기록만 최신순 5개
- `challenge`: 요리 완료 응답의 `challenge`와 같은 값
- `is_settling`: 점수 집계 시간(월요일 00:00~05:00)이면 `true`이고, 랭킹과 같게 지난주를 응답

#### `GET /rankings/region/`: 지역 랭킹 (SCR-04)

- 같은 시·군·구 회원의 주간 점수 순위입니다. 화면의 "지난주 보기"는 `week=last`로 다시 호출합니다.

| 파라미터 | 기본값 | 규칙 |
| :--- | --- | --- |
| week | `this` | `this`(이번 주) / `last`(지난주) |
| region_code | 내 활동 지역 | `/regions/`의 코드 |

**Response `200`**

```json
{
  "week": "this",
  "week_start": "2026-12-21",
  "week_end": "2026-12-27",
  "is_settling": false,
  "region": { "region_code": "30200", "sido_name": "대전광역시", "sigungu_name": "유성구" },
  "participant_cnt": 23,
  "results": [
    {
      "rank": 1,
      "user": { "id": 2, "nickname": "미나네부엌", "profile_image_url": null },
      "score": 96,
      "is_me": false
    }
  ],
  "my_rank": { "rank": 5, "score": 72, "next_rank": 4, "points_to_next": 8 },
  "my_status": "ranked"
}
```

- `is_settling`: 점수 집계 시간(월요일 00:00~05:00)인지. 이때 `week=this`는 아직 지난주, `week=last`는 지지난주이고 05:00에 새 주로 바뀜
- `results`: 점수 높은 순 상위 50명 (페이지 나누지 않음). 동점은 같은 순위이고 다음 순위는 건너뜀 (90·80·80·70 → 1·2·2·4위), 동점끼리는 닉네임 가나다순
- 제외: 비공개 계정, 탈퇴한 회원, 그 주에 점수 기록이 없는 회원
- `score`: 확정된 주는 확정 점수(`final_score`), 아직이면 현재 점수(`current_score`)
- `my_rank`: 50위 밖이어도 응답, 순위에 없으면 `null`. `next_rank`·`points_to_next`는 바로 위 순위와 그 점수까지 남은 점수 (1위면 `null`)
- `my_status`: `ranked` / `no_region`(활동 지역 없음) / `other_region`(다른 지역을 보는 중) / `private`(비공개 계정) / `no_score`(그 주 점수 기록 없음)
- 활동 지역이 없고 `region_code`도 없으면 `region = null`, `results = []` → 화면에서 지역을 고르게 함
- **Errors**: `400 validation_error` (`week` 값, 없는 지역 코드)

### 3.6 커뮤니티 (COM-01~10)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `GET /posts/feed/` | scope=`all`/`following`, type=`all`/`brag`/`recipe`, cursor | post_id, author{id, nickname, profile_image_url}, feed_type, thumbnail_url, content_preview, completion_badge{use_first_used_cnt}, badge_tags[{code, name}] (v1 `expiring_used_cnt`·`used_value` 대체), recipe{recipe_id, recipe_name}, like_cnt, comment_cnt, is_liked, created_at (볼 권한이 없는 비공개 글은 제외) |
| `POST /posts/feed/brag/` | content, image_paths(1~5), badge_codes(선택, 받은 뱃지 0~5개), completion_id(선택, 최근 7일 내 내 완료) | 게시글 상세 |
| `POST /posts/feed/recipe/` | recipe_name(100자), image_path(완성 사진 1장, 레시피 탭의 대표 사진), image_paths(자유 사진 0~4장, 글에서만 표시), servings(1~20), dish_type(선택), content(선택, 2000자), ingredients 1~50개[{ingredient_name, amount_text, group_id(목록에 없는 재료면 `null`)}], steps 1~20개[{text(500자), image_path(선택, 업로드 용도 `recipe_step`)}] | 게시글 상세. `images`의 첫 장이 완성 사진, `feed.recipe`에 recipe_id. 레시피 탭에도 바로 표시 |
| `GET /posts/{post_id}/` | — | 공통(post_id, board, author, content, images, reaction_cnt, is_reacted, comment_cnt, is_mine, created_at) + feed{feed_type, completion_badge, recipe} 또는 share{title, share_type, region, trade_status, item{item_id, ingredient_name, is_active}} (게시판이 다른 쪽은 `null`, 연결한 재고가 없으면 item이 `null`) / 삭제 글 `404`, 볼 권한이 없는 비공개 글 `403` |
| `PATCH /posts/{post_id}/` | 작성 필드 중 바꿀 값 (자랑 글의 completion_id, 나눔 글의 item_id는 변경 불가). 레시피 공유 글은 작성과 같은 양식 전체 (내 글 상세의 `feed.recipe_form`에 채울 값이 있음, 남의 글·자랑 글이면 `null`) | 게시글 상세 / `403` |
| `DELETE /posts/{post_id}/` | — | `204` (소프트 삭제, 레시피 글은 레시피 비활성화) |
| `GET /posts/share/` | region_code(기본 내 지역, `all`이면 전체), trade_status, share_type, cursor | post_id, title, share_type, thumbnail_url, region, trade_status, interest_cnt, comment_cnt, created_at + 목록과 함께 region(적용된 지역, 전체면 `null`), region_required / 활동 지역 미설정이면 region_required = true와 전체 지역 목록. 최신순이고 완료 글은 아래로, 비공개 계정의 글도 포함 |
| `POST /posts/share/` | title(50자), content(2000자), share_type=`give`/`exchange`, region_code(기본 내 지역, 활동 지역이 없으면 필수), image_paths(0~5), item_id(선택) | 게시글 상세 / `404` (내 재고가 아님), `409` (이미 진행 중인 다른 나눔 글에 연결된 재고, active가 아닌 재고) |
| `POST /posts/{post_id}/trade-status/` | trade_status=`open`/`reserved`/`done` | trade_status, item_status(연결한 재고가 없으면 `null`), score(점수가 없으면 `null`), badges_earned / `409` (done 이후 변경) (done이면 연결 재료 없음 처리 + shared_done) |
| `GET /posts/{post_id}/comments/` | — (나누지 않고 전부) | comment_id, author, content, is_deleted, is_mine, created_at, replies[...] |
| `POST /posts/{post_id}/comments/` | content(1~500자), parent_id(선택, 최상위 댓글만) | 댓글 / `409` (삭제된 게시글) |
| `PATCH /comments/{comment_id}/` | content | 댓글 / `403` |
| `DELETE /comments/{comment_id}/` | — | `204` (is_deleted = TRUE) |
| `POST /posts/{post_id}/reaction/` | — | is_reacted = true, reaction_cnt (이미 눌렀으면 그대로) |
| `DELETE /posts/{post_id}/reaction/` | — | is_reacted = false, reaction_cnt (안 눌렀으면 그대로) |
| `POST /users/{user_id}/follow/` | — | follow_status(`accepted` 또는 `requested`), follower_cnt / 이미 있으면 현재 상태 / 자기 자신 `400` |
| `DELETE /users/{user_id}/follow/` | — | follow_status = `none`, follower_cnt (언팔로우·요청 취소) |
| `GET /users/{user_id}/followers/` · `/followings/` | cursor | id, nickname, profile_image_url, follow_status(보는 사람 기준), is_me / 최신순 20명씩 (accepted만 목록에 포함, 탈퇴한 사용자 제외, 비공개·비승인이면 `403`) |
| `DELETE /users/me/followers/{user_id}/` | — | `204` (내 팔로워 삭제, 팔로워가 아니어도 `204`) |
| `GET /users/me/follow-requests/` | cursor | id, nickname, profile_image_url, requested_at |
| `POST /users/me/follow-requests/{user_id}/accept/` | — | `200` follower_cnt / 요청 없음 `404` |
| `POST /users/me/follow-requests/{user_id}/reject/` | — | `204` / 요청 없음 `404` |
| `POST /posts/{post_id}/chat/` | — | 채팅방 정보 (새로 만들면 `201`, 이미 있으면 `200`) / 나눔 글이 아니거나 삭제된 글 `404`, 내 글·거래가 끝난 글(새로 시작할 때만)·차단한 사이 `409` |
| `GET /chats/` | cursor | room_id, partner, post, last_message(메시지), unread_cnt / 보여 줄 메시지가 있는 채팅방만, 최근에 대화한 순 20개씩 |
| `DELETE /chats/{room_id}/` | — | `204` (내 목록과 지난 대화만 사라지고 상대에게는 남음, 상대가 새 메시지를 보내면 그 메시지부터 다시 보임, 안 읽은 채팅 알림은 읽음 처리) |
| `GET /chats/{room_id}/messages/` | before(선택, 이 번호보다 앞의 메시지) | room(채팅방 정보), results(메시지, 오래된 순 최대 30개), has_more |
| `POST /chats/{room_id}/messages/` | content(500자), image_path(선택, 업로드 용도 `chat`) 중 하나 이상 | `201` 메시지 / 보낼 수 없는 채팅방 `409`, 내가 올린 사진이 아니거나 이미 보낸 사진 `400` |
| `PATCH /chat-messages/{message_id}/` | content | 메시지 / 상대 메시지 `403`, 삭제된 메시지 `404`, 보낼 수 없는 채팅방 `409` |
| `DELETE /chat-messages/{message_id}/` | — | `204` (내용과 사진 파일 삭제) / 상대 메시지 `403` |
| `POST /chats/{room_id}/read/` | message_id(화면에 보인 마지막 메시지) | `204` |
| `POST /chats/{room_id}/block/` · `DELETE` | — | 채팅방 정보 (여러 번 보내도 결과가 같음) |
| `POST /chats/{room_id}/report/` | reason=`abuse`/`fraud`/`sexual`/`spam`/`etc`, detail(선택, 500자), message_id(선택, 없으면 상대를 신고) | `204` / 이미 신고한 대상 `409`, 내 메시지 `404` |

- 채팅 API는 채팅방의 두 사람만 쓸 수 있고, 다른 사람에게는 모두 `404`입니다. (COM-10)
  - 채팅방 정보: room_id, partner{id, nickname, profile_image_url, is_withdrawn}, post{post_id, title, trade_status, thumbnail_url, is_deleted}, partner_last_read_id(상대가 읽은 마지막 메시지 번호, 이 번호까지의 내 메시지가 "읽음"), is_blocked_by_me, closed_reason(보낼 수 없는 이유, 보낼 수 있으면 `null`)
  - 메시지: message_id, content(삭제되면 "삭제된 메시지입니다"), image_url, is_mine, is_edited, is_deleted, created_at
- 추가·취소 API는 응답의 현재 상태(`is_reacted`, `follow_status`)로 화면을 맞추고, 프론트는 요청 중에 버튼을 잠깐 비활성화합니다.

### 3.7 알림 (NOTI-02)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `GET /notifications/unread-count/` | — | unread_count (최근 30일, 페이지 이동 시 + 30초마다 호출) |
| `GET /notifications/` | cursor (최근 30일) | notification_id, notif_type, message, actor{id, nickname, profile_image_url}(시스템 알림은 `null`), target{type=`post`/`user`/`follow_request`/`chat_room`, id, exists(삭제된 글이면 false)}, is_read, created_at |
| `POST /notifications/{notification_id}/read/` | — | `204` |
| `POST /notifications/read-all/` | — | `204` |
| `DELETE /notifications/{notification_id}/` | — | `204` / `404` (남의 알림, 이미 지운 알림) |
| `DELETE /notifications/` | — | `204` (내 알림 전체 삭제) |

- 삭제한 알림은 행을 남기고 `is_deleted`로 숨깁니다. (행을 지우면 `dedup_key`가 사라져 같은 알림이 다시 생김) 안 읽은 알림이면 읽음 처리도 함께 합니다.

- `notif_type`: comment, reply, reaction, follow, follow_request, follow_accepted, trade_status, badge_earned, chat_message, recipe_shared (`expiring_summary`·`expiry_check`·`weekly_report`는 v2 제외)
- 프론트는 `target.type`·`target.id`로 이동 경로를 정하고, `exists = false`면 "삭제된 콘텐츠예요"를 안내합니다. (`follow_request`는 받은 요청 목록으로 이동)

### 3.8 장보기 메모 (REC-08, v2 신규)

> 재료 그룹에 연결(선택)하고, 목록에 없는 물건은 이름을 직접 입력합니다. (2026-12-23 구현 기준)

| API | 요청 | 응답 |
| :--- | --- | --- |
| `GET /shopping-memos/` | — | todo[메모], done[메모], rebuy_groups[{group_id, group_name, last_used_at}] |
| `POST /shopping-memos/` | group_id 또는 name (둘 중 하나) | 메모. 새로 만들면 `201`, 이미 살 것에 있으면 그 메모를 `200` |
| `PATCH /shopping-memos/{memo_id}/` | is_done | 메모 (샀음 표시·해제) / `409 conflict` (해제하려는데 같은 이름이 살 것에 있음) |
| `DELETE /shopping-memos/{memo_id}/` | — | `204` |

메모 형식

```json
{
  "memo_id": 12,
  "group_id": 25,
  "name": "두부",
  "is_done": false,
  "done_at": null,
  "created_at": "2026-12-23T19:10:00+09:00"
}
```

- `todo`: 살 것 전부 (나중에 추가한 순), `done`: 최근에 산 20개
- `group_id`: 직접 입력한 물건이면 `null`. 직접 입력한 이름이 재료 그룹 이름과 같으면 서버가 그 그룹에 연결
- `name`: 1~50자, 이어진 공백은 하나로 줄임
- `rebuy_groups`: 내 재료의 빈 칩(`recently_used`)과 같은 목록에서 이미 살 것에 있는 재료와, 다 쓴 뒤에 이미 산 재료를 뺀 것
- 추가 경로: 요리 완료 결과와 추천의 "장보기에 담기" 버튼(`group_id`), 장보기 화면의 검색(`group_id`)·직접 입력(`name`)·최근에 다 쓴 재료(`group_id`). 자동 추가는 없음
- 쇼핑몰 검색 링크(쿠팡·컬리·네이버쇼핑)는 화면에서 이름으로 만듦 (API 없음)
- 인증: 필요 (내 메모만 조회·수정·삭제, 다른 사용자의 메모는 `404`)

---

## 4. 관리 명령·배치

API 없이 서버에서 실행하는 기능입니다. 명령 이름은 개발 환경 구성 때 확정합니다.
MVP 시연은 명령을 직접 실행하며, 스케줄러(cron 등)는 배포(확장) 시 결정합니다. 웹 프로세스 안에서 도는 스케줄러는 사용하지 않습니다.

| 기능 ID | 실행 방식 | 명령 (예시) | 주기 |
| :--- | --- | --- | --- |
| ADM-01 | 관리 명령 + Django Admin (django-import-export) | `python manage.py seed_reference` (시·군·구, 재료 그룹·표준 재료·그림 키, 상품명 매핑, 시작 화면 칩은 v2 제외), 재료 그룹·표준 재료 시드는 `ingredients/seed_data/` CSV로 관리, 이후 CSV 가져오기 | 최초 1회, 기준값 수정은 Admin |
| ADM-02 | 관리 명령 | `import_recipes` → `split_recipe_ingredients` → `embed_recipes`, 재료 그룹을 추가한 뒤에는 `link_recipe_groups` | 최초 1회, 이후 필요 시 |
| ADM-03 | Django Admin | 매칭 실패 재료 모아 보기, 일괄 그룹 연결 액션 | 수시 |
| ADM-04 | 데이터 마이그레이션 + Django Admin | 점수 규칙: `scores/0002_seed_score_rules` (`migrate` 때 적용), 뱃지: `scores/0007_seed_badges`, `0009_badges_v2` (`migrate` 때 적용) | 최초 1회, 값 조정은 Admin |
| NOTI-01 | 서비스 내부 함수 | 댓글·반응·팔로우·팔로우 요청·승인·거래 상태·뱃지·채팅 처리 안에서 호출 | 이벤트 발생 시 |
| BAT-01 | 관리 명령 | `notify_expiring` — v2 제외 (소비기한 제외) | — |
| BAT-02 | 관리 명령 | `check_expired` (확인 요청·재요청·방치 감점) — v2 제외 (소비기한·감점 제외) | — |
| BAT-03 | 관리 명령 | `finalize_week` (지난주 점수 확정) | 매주 월요일 00:00 |
| BAT-04 | 관리 명령 | `purge_capture_images` (확정 후 7일 지난 원본 삭제) | 매일 00:10 |

- 관리 명령과 배치는 두 번 실행해도 결과가 중복되지 않게 작성합니다. (이미 있으면 갱신, 알림 dedup_key, 확정 여부 확인)
- 날짜에 따라 동작이 바뀌는 배치는 time-machine으로 시각을 고정해 테스트합니다.

---

## 5. 확장 시 변경 예정

| 항목 | 지금 (MVP) | 확장 시 |
| :--- | --- | --- |
| 인증 | JWT, refresh는 localStorage | 소셜 로그인 추가, refresh를 httpOnly 쿠키로 이동 검토 (주소·응답 모양은 유지) |
| 배포 | 로컬 시연, media 폴더, 배치 명령 직접 실행 | 클라우드 배포, django-storages(S3 호환)로 저장소 교체, 배치 스케줄러 설정 |
| 캡처 인식 | 동기 처리 (20초 제한) | 느려지면 비동기(작업 큐 + 폴링)로 전환, 인식 로직은 서비스 함수로 분리해 둠 |
| 추천 | 자동 추천 + 한 문장 요청 추천 | 대화형 챗봇 (`/chat-sessions/` 등 추가, 검색 구조 재사용) |
| 이미지 정리 | 쓰지 않은 업로드 이미지 남음 | 정리 배치 추가 |