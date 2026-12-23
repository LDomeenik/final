# 데이터 명세서

### v1 대비 변경점

| 변경 | 이유 | 영향 받는 테이블·컬럼 |
| :--- | --- | --- |
| 비로그인은 레시피 목록·상세만, 비회원 시작 화면(재료 칩 골라 추천 받기) 제외 | 접근 권한 합의: 재고·추천·커뮤니티·점수·뱃지는 로그인 후 사용 | ingredient_group.is_featured (v2 미사용), 비회원 매칭 경로 (v2 제외) |
| 소비기한 기능 전부 제외 (예상 소비기한 계산·표시·수정, 개봉·보관 위치 변경 재계산, 임박 표시, 기한 경과 확인, 임박 알림, 방치 감점) | 범위 축소: 선입재고(넣은 날짜)와 있음/없음만 관리 | ingredient.fridge_days·freezer_days·room_days·opened_days·thawed_days·expiry_basis, inventory_item.expected_expiry_date·expiry_source·is_opened·opened_at·check_requested_at·last_checked_at, inventory_event.expiry_before·expiry_after·days_left·response, notification(expiring_summary·expiry_check) |
| 수량·단위·사용량 입력과 재고 차감 계산 제외 → 모든 재료 quantity_mode = presence | 범위 축소: 있음/없음만 관리 | ingredient.quantity_mode·default_unit, capture_item.*_quantity·*_unit, inventory_item.initial_quantity·remaining_quantity·unit, inventory_event.usage_level·quantity_delta, split 이벤트, 부록 C unit_conversion |
| 가격 제외 (캡처는 품목·구매일만 인식, 직접 추가에서 가격 입력 제외, 나눔 글 금액 항목 제외) | 범위 축소 | capture.order_total_amount·order_discount_amount·delivery_fee·food_discount_amount·food_delivery_fee, capture_item.predicted_price·confirmed_price, inventory_item.purchase_price, inventory_event.value_delta, recipe_completion.used_value |
| 리포트(오늘의 변화·주간 리포트·월간 가계부·활용률) 제거 → 뱃지로 대체 | 리포트 제거 합의 | vw_daily_summary·vw_weekly_report·vw_monthly_ledger·vw_ingredient_utilization (v2 미사용), notification(weekly_report) |
| 재고는 선입 기준: 넣은 날짜 = purchase_date, 같은 재료 재구매는 별도 행, 요리 완료 "다 씀"은 가장 오래된 건 하나만 없음 처리 | 기존 재고 모델(구매 건 단위)을 그대로 쓰고 기준만 소비기한 → 넣은 날짜로 변경 | inventory_item.purchase_date·status, recipe_completion |
| 버림(폐기)은 별도 처리 없이 칩 끄기·다 씀으로 없음 처리 | 감점 제거 합의 | inventory_item.status(discarded), inventory_event(discarded) (v2 미사용) |
| 냉장고 그림(칸 배치)·드래그 이동·소분 제외, 보관 위치는 저장만 하고 화면에서 쓰지 않음 | 와이어프레임 v2 "내 재료" 화면이 분류별 칩 목록 | inventory_item.storage·parent_item_id, inventory_event(storage_changed·split·opened), capture_item.confirmed_storage |
| 칩 하나 = 재료 그룹 하나, 표준 재료는 그룹마다 같은 이름으로 하나씩 자동 생성(presence) | 칩·검색 합의 | ingredient, ingredient_group |
| 재료 그룹에 기본 보관 위치 정보 추가 (시드 CSV 열), 보관 일수는 기본 위치에만 형식값 → 2026-12-20 보관 위치·일수 컬럼 삭제로 변경 (아래 v2 확정 추가) | 표준 재료 자동 생성에 기본 보관 위치가 필요 | ingredient_group (시드 CSV ingredient_groups.csv), ingredient.default_storage·*_days |
| 그룹 분류 7개로 정리 (수산물·곡류·가루 신규) | 칩 묶음 제목 = 그룹 분류 | ingredient_group.category |
| 재료 추가 검색은 그룹 검색 (pg_trgm 유사도) | 칩 화면에서 표준 재료 자동완성을 쓰지 않음 | ingredient_group (idx_group_name_trgm) |
| 임박 소진(expiring_used) → 선입재고 소진 점수로 판정 기준 변경 (+3 고정, used_up과 겹치면 큰 쪽만), 먼저 쓸 재료 비율(상위 30%)은 params로 관리, 다 씀 점수는 요리 완료의 다 쓴 재료 체크에만 (칩 끄기는 점수 없음) | 소비기한 제외에 따른 대체 | score_rule(expiring_used).params, recipe_completion.expiring_used_cnt, recommendation_impression.used_items |
| 감점 규칙(discarded·neglected) is_active = FALSE | 감점 제거 합의 | score_rule, score_event (배치 감점 유니크) |
| 기한·폐기 기준 뱃지 2개 교체 (이번 주 먼저 쓸 재료 소진, 이번 주 요리한 날 4일), 뱃지 획득 시 추가 점수 (+3~5, 뱃지별 고정값) | 리포트를 뱃지로 대체 | badge, user_badge, score_rule |
| 지역 랭킹 신규 (시·군·구 기준 주간 점수, 비공개 계정 제외) | v1 확장 기능 '동네 랭킹'을 지역 기준으로 당겨옴 | weekly_score, users.region_code·is_public, region |
| 장보기 메모 신규 (REC-08, 재료 그룹 연결(선택) + 직접 입력) | 와이어프레임 v2 | shopping_memo (12장) |
| 오늘의 냉장고 카드(REC-02) 제외 | 메인(첫 화면)은 레시피 목록 중심 | recommendation_request.trigger(welcome)·dismissed, idx_request_welcome (v2 미사용) |
| 챌린지는 별도 규칙·테이블 없이 "이번 주 요리한 날 N/4일" 뱃지 진행 표시로 합침 | 챌린지 규칙을 따로 두지 않기로 합의 | badge, recipe_completion (조회로 계산) |
| 칩 정렬 규칙 확정 (분류 묶음 안에서 오래된 순 → 가나다순, 양념은 가나다순), 색 강조 제외 | 화면 표시 합의 | 5장 선입재고 규칙 |

**v2 확정 추가** (2026-12-19 v2 개발 전 결정, 2026-12-20 팀 합의)

| 변경 | 이유 | 영향 받는 테이블·컬럼 |
| :--- | --- | --- |
| v2에서 쓰지 않는 컬럼은 남기지 않고 앱별 삭제 마이그레이션으로 지움, 아직 만들지 않은 테이블은 v2에서 쓰는 컬럼만 만듦 (v1은 `v1-final` 태그로 보존) | "v2 미사용" 컬럼이 코드·테스트와 문서를 어긋나게 함, 다시 필요하면 컬럼 추가 마이그레이션 한 번이면 됨 | ingredient, ingredient_group, capture, capture_item, inventory_item, inventory_event, recipe_completion, recommendation_request |
| 보관 위치 저장 안 함 (재고·인식 품목·표준 재료·시드 CSV) | 화면에서 보관 위치를 쓰지 않음 | inventory_item.storage, capture_item.confirmed_storage, ingredient.default_storage, 시드 CSV default_storage 열 |
| 이벤트 타입 확정: 요리 완료 consumed, 칩 메뉴 1건 다 씀 used_up, 칩 끄기 turned_off(신규) | 칩 끄기는 다 먹은 경우와 버린 경우가 섞여 있어 레시피 소비와 구분 | inventory_event.event_type |
| 칩 처리(칩 끄기·1건 다 씀·빈 칩 추가) 되돌리기 P0, 빈 칩(최근 14일 안에 다 쓴 그룹) | 칩을 누르는 즉시 반영하므로 실수 복구가 필요 | inventory_event(reverted), 5장 선입재고 규칙 |
| 먼저 쓸 재료 동점 처리 확정, 비율은 score_rule(expiring_used).params.use_first_ratio | 결정 사항 | score_rule.params, 5장 |
| 양념은 넣은 날짜를 저장하고 화면에서만 숨김, 분류 이름 '소스·양념', 음료는 유제품·계란·가공식품으로 이동 | 다른 재료와 같은 처리로 단순하게, 양념 판정에 음료가 섞이지 않게 | ingredient_group.category, inventory_item.purchase_date |
| 표준 재료는 시드 명령에서 그룹과 함께 생성, Admin에서 그룹을 추가할 때도 같은 함수 호출 (signal 없음) | 그룹 = 칩 하나, 표준 재료 1개 | ingredient, ingredient_group |
| recipe_completion의 소진 재료 수 컬럼 이름을 use_first_used_cnt로 (아직 만들지 않은 테이블) | API 응답 이름과 맞춤 | recipe_completion |
| 리포트 View 4개 명세 삭제 (vw_weekly_score_check만 유지) | 리포트 제거, v1 명세는 v1 문서에 남음 | 10장 |

v1: ../Data_Specification.md (12회차 초기 기획, 2026-12-19 범위 축소 전), v1 코드는 `v1-final` 태그

> **v2 표시 규칙** (2026-12-20 변경): v2에서 쓰지 않는 컬럼은 문서와 DB에서 모두 지웁니다. 이미 만든 테이블은 각 테이블 아래 "삭제한 컬럼 (v2)"에 지운 컬럼을 적고,
> 아직 만들지 않은 테이블은 v2에서 쓰는 컬럼만 적습니다. v1에서만 쓰던 규칙은 이 문서에서 빼고 v1 문서에 남깁니다.
> 값 자체는 남기는 코드(예: status의 discarded, score_rule의 discarded·neglected 행)는 "v2에서 새로 만들지 않음"으로 표시합니다.

```
본 프로젝트는 이미지 입력부터 재고·가격 관리, RAG 레시피 추천, 소비·폐기 기록, 점수, 커뮤니티까지의 흐름을
데이터 관점에서 일관되게 관리하기 위해 테이블을 9개 영역과 리포트 View로 나누어 설계하였습니다.

- 회원 데이터: 사용자(커스텀 User)와 활동 지역 기준값
- 기준 데이터: 표준 재료, 재료 그룹, 상품명 매핑 등 서비스 전체의 기준값
- 레시피 데이터: 공공 레시피 DB와 사용자 레시피, 레시피 재료, RAG 검색용 임베딩
- 입력 데이터: 캡처 이미지와 인식 결과(LLM 원본 / 사용자 확정본, 가격 포함)
- 재고 데이터: 사용자별 재고(구매 가격 포함)와 재고 변경 이력(금액 포함)
- 추천 데이터: RAG 추천 요청, 추천 노출, 레시피 완료 이력
- 커뮤니티 데이터: 게시글(피드·나눔), 이미지, 댓글, 반응, 팔로우
- 점수 데이터: 점수 규칙, 점수 이벤트, 주간 점수, 뱃지
- 알림 데이터: 서비스 내 알림
- 리포트 View: 오늘의 변화, 주간 리포트, 월간 가계부, 재료별 활용률

데이터베이스는 PostgreSQL(+ pgvector, pg_trgm)을 사용하며, 사용자 테이블은 Django 커스텀 User 모델을 사용합니다.
pgvector는 pgvector-python(pgvector.django)으로, pg_trgm은 django.contrib.postgres로 ORM에서 사용합니다.
확장 기능에서 사용할 테이블은 문서 마지막의 부록에 정리합니다.

v2 (2026-12-19 범위 축소, 2026-12-20 컬럼 정리 합의):
- 소비기한·수량·가격·보관 위치·리포트 View는 v2에서 쓰지 않으며, 관련 컬럼은 삭제 마이그레이션으로 지움
- 재고는 선입재고(넣은 날짜)와 있음/없음만 관리
- 지역 랭킹과 장보기 메모를 추가 (12장)
```

> **확정 범위**: P0 테이블(회원, 기준 데이터, 레시피, 입력, 재고, 추천, 점수의 기본 구조)은 첫 모델 PR에서 확정합니다.
> 추천 로그의 JSONB 내용, 점수 규칙 값, 리포트 View, 인덱스, P1 테이블(커뮤니티·알림)은 구현하면서 조정하며, 바뀌면 같은 PR에서 이 문서를 함께 수정합니다.

**설계 원칙**

- **사용자는 처음부터 커스텀 User로 관리**
  - Django는 프로젝트 중간에 User 모델을 바꾸기 어려우므로 첫 마이그레이션 전에 커스텀 User(AbstractUser)를 설정
  - 이메일로 로그인하고, 화면에는 중복 불가 닉네임을 표시
  - 소셜 계정 정보는 User에 넣지 않고 별도 테이블(social_account)로 연결
- **재료는 2단계로 관리**
  - 재료 그룹(ingredient_group): 레시피 매칭 단위이자 화면의 칩 하나 (예: 우유 그룹)
  - 표준 재료(ingredient): 재고가 참조하는 재료. v2는 그룹마다 같은 이름으로 하나씩 시드 명령에서 함께 생성
- **재고는 구매 건(lot) 단위로 저장**
  - 같은 재료를 다시 사면 별도 행으로 저장하고(선입재고), 화면은 칩 하나 + 남은 건 중 가장 오래된 넣은 날짜(purchase_date) + ×N으로 표시
- **레시피 분량은 텍스트로 보존하고, 완료 체크는 다 쓴 재료만**
  - 레시피 재료는 재료명·재료 그룹 매칭까지만 구조화하고 분량은 원문 텍스트로 저장
  - 완료 체크는 다 쓴 재료만 체크하고, 체크한 재료 그룹의 가장 오래된 건 하나만 없음 처리 (선입선출, 새로 산 건 유지)
- **인식 결과와 외부 데이터는 원본을 보존 (개인정보는 받지 않음)**
  - LLM 인식 원본과 사용자 수정 결과, 공공 레시피 API 원본 응답, RAG 추천의 LLM 응답 원본을 함께 저장
  - LLM 응답은 Pydantic 스키마로 검증한 뒤 저장하며, 캡처 인식 스키마에는 이름·주소·연락처 필드를 두지 않음
  - 캡처 원본 이미지는 확정 후 7일이 지나면 삭제 (인식 결과는 유지)
- **이력은 삭제하지 않고 이벤트로 기록**
  - 재고 변경, 추천 노출, 점수 변화를 모두 이벤트로 남기고, 잘못된 처리는 반대 방향의 취소 이벤트로 바로잡음
  - 취소 이벤트는 원래 이벤트의 반영일(effective_date)과 주(week_start)로 기록하여, 점수에서 처리가 없었던 것과 같게 함
  - 잘못 등록한 재고는 등록 취소(status = cancelled)로 남기고 점수·추천에서 제외
  - 게시글·댓글은 소프트 삭제, 회원 탈퇴는 비활성화 방식
- **재고 변경은 잠금과 제약으로 보호**
  - 재고를 바꾸는 처리는 트랜잭션 안에서 select_for_update로 재고 행을 잠근 뒤 상태를 다시 확인 (여러 건이면 item_id 순으로 잠금)
- **점수는 이벤트 합계로 계산하고 주간 점수에 캐시**
  - 점수 변화는 score_event에 사유와 함께 기록하고, 홈 화면용 현재 점수는 weekly_score에 함께 갱신
- **게시글은 공통 테이블 + 게시판별 상세 테이블**
  - 댓글·이미지·반응은 공통 게시글(post)에 연결하고, 피드와 나눔 전용 정보는 각 상세 테이블에 저장
- **날짜 기준은 한국 시간**
  - 시각은 TIMESTAMPTZ로 저장하고, 일·주 단위 집계와 주간 점수는 Asia/Seoul 기준으로 계산 (한 주 = 월요일 00:00 ~ 일요일 23:59)
- **접근 권한 (v2)**
  - 비로그인은 레시피 목록·레시피 상세만 조회, 재고·추천·커뮤니티·점수·뱃지·랭킹은 로그인 후 사용 (비회원 데이터는 저장하지 않음)

---

## 1. 회원 데이터

```
회원 데이터는 로그인 정보와 프로필을 하나의 커스텀 User 테이블로 관리하고,
활동 지역은 시·군·구 기준 테이블을 참조합니다.

프로필 정보 중 가구 인원과 선호 요리 종류는 RAG 추천 프롬프트에,
활동 지역은 나눔 게시글의 기본 지역과 이후 동네 랭킹에 활용합니다.
(v2: 동네 랭킹은 지역 랭킹으로 본 범위에 포함, 12장 참고)
```

### 회원 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| users | 커스텀 User (로그인 정보 + 프로필) |
| region | 시·군·구 기준 목록 |

### 회원 데이터 테이블 명세

#### users

```
테이블명: users (Django 커스텀 User, AbstractUser 상속, `user`는 PostgreSQL 예약어라 복수형 사용)

Primary Key: id

Foreign Key: region_code → region.region_code (NULL 허용)

Unique: email, nickname

설계 목적:
	- 로그인 정보와 프로필을 한 테이블에서 관리하여 조회를 단순화
	- 이메일 로그인(USERNAME_FIELD = email), 화면 표시는 닉네임

적재 규칙:
	- AbstractUser의 username 필드는 사용하지 않음
	- 비밀번호는 Django 해시로 저장 (소셜 가입자는 사용할 수 없는 비밀번호로 설정, 이메일은 NULL)
	- 로그인은 JWT(simplejwt)로 처리하며 토큰은 DB에 저장하지 않음
	  (로그아웃·refresh 회전으로 무효화된 refresh 토큰은 simplejwt의 token_blacklist 테이블에 기록)
	- 탈퇴 시 행을 삭제하지 않고 is_active = FALSE, withdrawn_at 기록,
	  닉네임은 "탈퇴한 사용자#{id}"로 변경, 이메일은 NULL, 프로필 이미지·소개는 빈 문자열로 비움
	  활동 지역·가구 인원은 NULL, 선호 요리는 [], 비밀번호는 사용할 수 없는 값으로 변경
	- 비공개(is_public = FALSE)이면 피드 게시글·점수·뱃지는 승인된 팔로워(follow.status = accepted)와 본인에게만 노출 (나눔 게시글은 항상 공개)
	- 비공개 계정에 대한 팔로우는 요청(requested) 후 승인해야 accepted가 됨
	- 공개 → 비공개로 바꾸면 기존 팔로워는 유지, 비공개 → 공개로 바꾸면 대기 중인 요청을 모두 자동 승인
	- preferred_cuisines 값은 공공 레시피의 요리 종류(recipe.dish_type)와 같은 값을 사용 (밥 / 국&찌개 / 반찬 / 일품 / 후식)
	- 점수·뱃지는 이 테이블에 저장하지 않고 weekly_score, user_badge에서 조회
	- v2: 지역 랭킹은 region_code가 있는 회원만 대상, 비공개(is_public = FALSE) 계정은 랭킹에서 제외
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **id** | BIGSERIAL | N | PK | 사용자 식별자 | |
| **email** | VARCHAR(254) | Y | UQ | 로그인 이메일 | 탈퇴 시 NULL |
| **password** | VARCHAR(128) | N | | 비밀번호 해시 | Django 기본 |
| **nickname** | VARCHAR(20) | N | UQ | 닉네임 | |
| **profile_image_path** | VARCHAR(300) | N | | 프로필 이미지 경로 | default_storage 기준 경로, 없으면 빈 문자열 (기본값 '') |
| **bio** | VARCHAR(100) | N | | 한 줄 소개 | 없으면 빈 문자열 (기본값 '') |
| **household_size** | SMALLINT | Y | | 가구 인원 | 추천 인분 참고 |
| **preferred_cuisines** | JSONB | N | | 선호 요리 종류 | 예: ["국&찌개", "반찬"], 기본값 [] |
| **equipped_badges** | JSONB | Y | | 프로필에 붙인 업적 뱃지 코드 | 순서대로 3개까지, 고른 적이 없으면 NULL |
| **region_code** | VARCHAR(5) | Y | FK | 활동 지역 (시·군·구) | v2: 지역 랭킹 기준 |
| **is_public** | BOOLEAN | N | | 프로필 공개 여부 | 기본값 TRUE, FALSE면 팔로우 승인 필요 |
| **is_active** | BOOLEAN | N | | 활성 여부 | 탈퇴 시 FALSE |
| **is_staff** | BOOLEAN | N | | 관리자 화면 접근 | Django 기본 |
| **is_superuser** | BOOLEAN | N | | 최고 관리자 | Django 기본 |
| **date_joined** | TIMESTAMPTZ | N | | 가입 시각 | |
| **last_login** | TIMESTAMPTZ | Y | | 마지막 로그인 | |
| **withdrawn_at** | TIMESTAMPTZ | Y | | 탈퇴 시각 | |

#### email_verification

```
테이블명: email_verification (이메일 인증번호, 2026-12-23 추가)

Primary Key: email_verification_id

Unique: email

설계 목적:
	- 가입하거나 비밀번호를 찾을 때 본인의 이메일인지 확인 (AUTH-01·07)

적재 규칙:
	- 이메일마다 한 행, 다시 보내면 같은 행을 새 번호로 바꿈
	- 인증번호는 그대로 저장하지 않고 해시만 저장
	- 확인을 마치면 행을 삭제 (인증 결과는 서명한 토큰으로 전달)
	- 아직 가입하지 않은 사람의 이메일도 있어 users와 연결하지 않음
```

| 컬럼명 | 데이터 타입 | NULL 허용 | 키 | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **email_verification_id** | BIGINT | N | PK | 식별자 | |
| **email** | VARCHAR(254) | N | UK | 인증할 이메일 | 소문자 |
| **code_hash** | VARCHAR(64) | N | | 인증번호 해시 | |
| **attempt_cnt** | SMALLINT | N | | 확인을 시도한 횟수 | 최대 5 |
| **sent_at** | TIMESTAMPTZ | N | | 보낸 시각 | 만료·재전송 기준 |

#### social_account

```
테이블명: social_account (소셜 로그인 계정 연결, 2026-12-23 추가)

Primary Key: social_account_id

Foreign Key: user_id → users.id (ON DELETE CASCADE)

Unique: (provider, provider_uid)

설계 목적:
	- 구글·카카오·네이버의 회원번호와 사용자를 연결 (AUTH-06)

적재 규칙:
	- 이메일·이름·access token은 저장하지 않음
	- 소셜로 가입한 users 행은 email이 NULL, 비밀번호는 사용할 수 없는 값
	- 탈퇴하면 행을 삭제
```

| 컬럼명 | 데이터 타입 | NULL 허용 | 키 | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **social_account_id** | BIGINT | N | PK | 연결 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **provider** | VARCHAR(10) | N | | 서비스 | google / kakao / naver |
| **provider_uid** | VARCHAR(255) | N | | 그 서비스의 회원번호 | |
| **created_at** | TIMESTAMPTZ | N | | 연결한 시각 | |

#### region

```
테이블명: region

Primary Key: region_code

설계 목적:
	- 활동 지역을 자유 텍스트가 아닌 코드로 관리하여 지역별 집계(동네 랭킹 등)가 가능하도록 함
	- 동 단위는 너무 세분화되어 사용자가 적을 때 의미가 없으므로 시·군·구 단위로 관리

적재 규칙:
	- 공공데이터포털의 행정구역(시·군·구) 코드 파일을 한 번 받아 시드 데이터로 적재 (실시간 API 호출 없음)
	- 행정구역 개편으로 사라진 지역은 삭제하지 않고 is_active = FALSE
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **region_code** | VARCHAR(5) | N | PK | 시·군·구 코드 | |
| **sido_name** | VARCHAR(20) | N | | 시·도명 | 예: 대전광역시 |
| **sigungu_name** | VARCHAR(20) | N | | 시·군·구명 | 예: 유성구 |
| **is_active** | BOOLEAN | N | | 사용 여부 | 기본값 TRUE |

---

## 2. 기준 데이터

```
기준 데이터는 서비스 전체에서 공통으로 참조하는 마스터 데이터입니다.
재료 정규화, 칩 표시, 레시피 매칭이 모두 이 테이블을 기준으로 동작합니다.

재료 그룹 365개를 시드 CSV(ingredients/seed_data/ingredient_groups.csv)로 관리하고,
표준 재료는 그룹마다 같은 이름으로 하나씩 시드 명령(seed_reference)에서 함께 만듭니다.
Admin은 django-import-export로 가져오기·내보내기를 지원합니다.
(v1의 소비기한 기준값 LLM 초안·검수는 v2에서 제외)
```

### 기준 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| ingredient_group | 레시피 매칭 단위의 재료 그룹 |
| ingredient | 재고가 참조하는 표준 재료 (v2: 그룹마다 1개) |
| product_alias | 상품명 → 표준 재료 매핑 사전 |

### 기준 데이터 테이블 명세

#### ingredient_group

```
테이블명: ingredient_group

Primary Key: group_id

Unique: group_name

Indexes:
	- idx_group_name_trgm (group_name, GIN trigram): 재료 추가 검색(그룹 검색)용

설계 목적:
	- 레시피 재료가 참조하는 매칭 단위
	- 같은 그룹에 속한 표준 재료는 레시피에서 서로 대체 가능한 것으로 간주
	- 화면의 재료 칩 하나 = 재료 그룹 하나, category는 칩 묶음 제목

적재 규칙:
	- 시드는 seed_data CSV(ingredient_groups.csv)로 관리 (현재 365개), 시드 명령(seed_reference)이 그룹마다 같은 이름의 표준 재료를 함께 생성
	- Admin에서 그룹을 추가할 때도 같은 함수로 대표 표준 재료를 생성 (signal은 쓰지 않음)
	- 레시피에서 부르는 일반적인 이름을 그룹명으로 사용 (예: 우유, 계란, 양파), 그룹명 '계란' 유지 (와이어프레임의 '달걀'도 '계란'으로 표시)
	- 그룹은 장보기에서 흔히 사는 식재료를 넓게 두되, 부위·품종은 나누지 않고 상위 재료로 묶음 (살치살 → 소고기, 모닝빵·베이글 → 빵). 과자·디저트처럼 요리에 쓰지 않는 완제품은 그룹을 만들지 않음 (#105)
	- 치즈는 종류별 그룹 (치즈·모짜렐라치즈·파마산치즈·크림치즈), 고기는 부위 이름이 있으면 따로 (닭가슴살 등)
	- category는 7개: 채소·과일 / 육류 / 수산물 / 유제품·계란 / 가공식품 / 곡류·가루 / 소스·양념
	  (음료는 유제품·계란(우유·두유 등)이나 가공식품(주스·탄산·커피 등)으로 분류)
	- 분류가 '소스·양념'인 그룹(양념)은 화면에서 날짜 없이 "계속 있음"으로 표시하고, 먼저 쓸 재료와 추천의 "지금 바로"·"하나만 더" 계산에서 제외
	- 그룹 간 대체(버터 ↔ 마가린 등)는 MVP 범위에서 제외
	- icon은 프론트 재료 그림의 키 (예: tofu, milk), 없으면 NULL로 두고 분류 기본 그림 사용
	- 검색: GET /ingredient-groups/?q= (group_name pg_trgm 유사도)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **group_id** | BIGSERIAL | N | PK | 재료 그룹 식별자 | |
| **group_name** | VARCHAR(50) | N | UQ | 그룹명 | 예: 우유 |
| **category** | VARCHAR(30) | N | | 상위 분류 | 채소·과일 / 육류 / 수산물 / 유제품·계란 / 가공식품 / 곡류·가루 / 소스·양념 |
| **icon** | VARCHAR(30) | Y | | 재료 그림 키 | 예: tofu, milk |
| **keep_days** | SMALLINT | N | | 보관 기준 일수 | 기본값 14, 먼저 쓸 재료 순서에만 사용 (소비기한 아님) |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |

- **삭제한 컬럼 (v2)**: is_featured (비회원 시작 화면 제외)

- **시드 CSV 열 (ingredients/seed_data/ingredient_groups.csv)**

| 열 | 설명 | 비고 |
| :--- | --- | --- |
| **group_name** | 그룹명 | |
| **category** | 상위 분류 | 위 7개 중 하나 |
| **icon** | 재료 그림 키 | 없으면 빈 값 |
| **keep_days** | 보관 기준 일수 | 1 이상, 양념은 빈 값. 값을 바꿀 때는 이 CSV를 고침 (Admin에서만 고치면 seed_reference를 다시 실행할 때 돌아감) |

- **keep_days를 정한 기준 (2026-12-22)**
	- 뜻: 사 와서 기본 보관 위치에 평소처럼 뒀을 때 맛과 상태가 보통 유지되는 기간
	- 포장 제품은 뜯은 뒤, 낱개로 쓰는 재료는 자르지 않은 상태 기준, 기간이 범위면 짧은 쪽, 6개월이 넘으면 180일로 통일
	- 양념을 뺀 301개 중 73개는 외부 자료의 같거나 비슷한 항목을 참고하고, 228개는 비슷한 재료를 보고 팀이 정함
	  (자료를 참고한 것 중 대파 7일, 버섯 5종 5일은 자료보다 길게 조정)
	- 참고 자료: 네브래스카 대학 식품 보관 표(food.unl.edu/food-storage), 플로리다 대학 신선식품 보관 표, 식약처 소비기한 참고값(김치)

- **삭제한 열 (v2)**: is_featured, default_storage

#### ingredient

```
테이블명: ingredient

Primary Key: ingredient_id

Foreign Key: group_id → ingredient_group.group_id

Unique: ingredient_name

Indexes:
	- idx_ingredient_name_trgm (ingredient_name, GIN trigram): 자동완성·유사도 검색용

설계 목적:
	- 재고(inventory_item)와 인식 품목(capture_item)이 참조하는 재료 단위
	- 재고에서 재료 그룹(칩)으로 이어지는 연결 고리

적재 규칙:
	- 재료 그룹마다 그룹명과 같은 이름으로 하나씩 생성 (예: 그룹 '우유' → 표준 재료 '우유')
	- 모든 재료를 있음/없음(presence)으로 다루므로 수량 관리 방식·단위 컬럼을 두지 않음
	- 기존 DB에만 남은 그룹명과 다른 재료(예: 저지방우유)는 별도로 정리
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **ingredient_id** | BIGSERIAL | N | PK | 표준 재료 식별자 | |
| **group_id** | BIGINT | N | FK | 재료 그룹 | 레시피 매칭·칩 묶기에 사용 |
| **ingredient_name** | VARCHAR(50) | N | UQ | 표준 재료명 | v2: 그룹명과 같음 |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

- **삭제한 컬럼 (v2)**: default_storage, fridge_days, freezer_days, room_days, opened_days, thawed_days, expiry_basis, quantity_mode, default_unit (소비기한·수량·보관 위치 제외, ingredients 컬럼 삭제 PR)

#### product_alias

```
테이블명: product_alias

Primary Key: alias_id

Foreign Key: ingredient_id → ingredient.ingredient_id

Unique: alias_text

Indexes:
	- idx_alias_text_trgm (alias_text, GIN trigram): 정확 일치가 없을 때 유사 상품명 검색용

설계 목적:
	- 캡처에서 인식된 상품명을 표준 재료로 매핑하는 사전
	- 사용자가 확인 화면에서 확정한 매핑을 누적하여 정규화 정확도를 점진적으로 개선
	- 이후 임베딩 유사도 기반 정규화의 학습·평가 데이터로 활용

적재 규칙:
	- alias_text는 공백 정리 및 소문자 처리 후 저장
	- 정규화 순서: alias_text 정확 일치 → LLM이 고른 재료 그룹의 대표 재료 (pg_trgm 유사도와 상품명 글자 비교는 완제품을 생재료로 잘못 골라 쓰지 않음)
	- source로 매핑 출처를 구분 (seed: 초기 구축 / llm: LLM 제안 / user: 사용자 확정)
	- 동일 상품명이 다시 확정되면 confirmed_count를 증가
	- v2: 표준 재료가 그룹마다 하나이므로 상품명은 그룹의 대표 표준 재료로 매핑
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **alias_id** | BIGSERIAL | N | PK | 매핑 식별자 | |
| **alias_text** | VARCHAR(200) | N | UQ | 정제된 상품명 | 예: 곰곰 무항생제 대란 30구 |
| **ingredient_id** | BIGINT | N | FK | 매핑된 표준 재료 | |
| **source** | VARCHAR(10) | N | | 매핑 출처 | seed / llm / user |
| **confirmed_count** | INT | N | | 사용자 확정 횟수 | 기본값 0 |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |

---

## 3. 레시피 데이터

```
레시피 데이터는 식품안전나라 조리식품 레시피 DB(COOKRCP01, 약 1,150건)와
사용자가 피드에 공유한 레시피를 같은 구조로 저장하는 영역입니다.

공공 레시피의 재료 정보는 하나의 문자열로 제공되고 형식이 레시피마다 다르므로
(예: "●양념장 :", "[1인분]", 첫 줄의 메뉴명 반복),
적재 시 LLM으로 재료를 한 줄씩 분리하고 재료 그룹에 매칭한 뒤 Admin에서 검수합니다.
분량은 숫자로 변환하지 않고 원문 텍스트로 보존합니다.

한 문장 요청 추천의 의미 검색을 위해 메뉴명·요리 종류·재료명을 임베딩하여 pgvector 컬럼에 저장합니다.
자동 추천은 재료 그룹 겹침 점수로 후보를 찾으므로 임베딩을 사용하지 않습니다.
```

### 외부 데이터 수집 기준 (COOKRCP01)

| 항목 | 내용 |
| :--- | --- |
| 제공처 | 식품의약품안전처, 식품안전나라 오픈API |
| 호출 형식 | `/api/{인증키}/COOKRCP01/json/{시작}/{끝}` (요리 종류 필터: `/RCP_PAT2={값}`) |
| 인증 | 식품안전나라 인증키 발급 필요 (sample 키는 최대 5건) |
| 수집 범위 | 전체 약 1,156건, 1회 최대 1,000건이므로 2회 호출로 전체 수집 |
| 갱신 | 상시 갱신 데이터이므로 주기적 재수집 시 source_recipe_id 기준으로 변경분만 반영 |
| 주의 사항 | 이미지 URL은 http로 제공되므로 https로 변환하여 저장, 조리 순서 끝의 잔여 문자(a, b, c 등) 정제, 요리 종류 분류는 거칠어 강한 필터가 아닌 참고값으로 사용 |

| 원본 필드 | 저장 위치 | 비고 |
| :--- | --- | --- |
| RCP_SEQ | recipe.source_recipe_id | |
| RCP_NM | recipe.recipe_name | |
| RCP_WAY2 | recipe.cooking_method | 끓이기, 찌기, 굽기 등 |
| RCP_PAT2 | recipe.dish_type | 반찬, 국&찌개, 후식, 일품, 밥 등 (users.preferred_cuisines와 같은 값) |
| RCP_PARTS_DTLS | recipe_ingredient.raw_text (LLM 분리) | 원문 전체는 raw_payload에 보존 |
| MANUAL01~20, MANUAL_IMG01~20 | recipe.steps | 빈 단계 제외, 순서대로 배열 |
| ATT_FILE_NO_MAIN | recipe.image_url | https 변환 |
| RCP_NA_TIP | recipe.tip | 저감 조리법 팁 |
| INFO_ENG 등 영양 정보 | recipe.raw_payload | MVP에서는 사용하지 않음 |

### 레시피 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| recipe | 레시피 기본 정보 및 임베딩 (공공 / 사용자) |
| recipe_ingredient | 레시피별 재료 (재료명, 재료 그룹, 분량 텍스트) |
| recipe_like | 레시피 좋아요 (즐겨찾기) |

### 레시피 데이터 테이블 명세

#### recipe

```
테이블명: recipe

Primary Key: recipe_id

Foreign Key: author_id → users.id (NULL 허용)

Unique: (source, source_recipe_id) — source = public인 행에만 적용 (부분 유니크 인덱스)

Indexes:
	- idx_recipe_embedding (embedding): pgvector 유사도 검색용 (HnswIndex, 코사인 거리)
	- idx_recipe_name_trgm (recipe_name, GIN trigram): 레시피 검색용

설계 목적:
	- 추천 후보와 사용자 공유 레시피를 같은 구조로 저장하여 상세 화면, 완료 체크, 피드 연결을 공통으로 처리
	- 원본 API 응답을 JSONB로 보존하여 재파싱 및 컬럼 추가에 대응
	- 임베딩 원문 해시를 저장하여 레시피 수정·모델 변경 시 필요한 행만 재임베딩

적재 규칙:
	- source로 출처를 구분 (public: COOKRCP01 / user: 사용자 공유)
	- 공공 레시피는 author_id를 NULL, 사용자 레시피는 source_recipe_id와 raw_payload를 NULL로 둠
	- 조리 순서는 단계별 배열(JSONB)로 저장: [{order, text, image_url}]
	- is_recommendable: RAG 추천 후보 포함 여부 (공공 레시피 기본 TRUE, 사용자 레시피는 MVP에서 FALSE)
	- is_active: 사용 여부 (재료 매칭이 부실한 공공 레시피, 삭제된 게시글의 사용자 레시피는 FALSE)
	- 레시피가 비활성화되어도 이미 완료한 기록(recipe_completion)은 그대로 유지
	- embedding_text = 메뉴명 + 요리 종류 + 재료명 목록, 이 텍스트의 SHA-256 해시를 embedding_text_hash에 저장
	- 맛·식감·특징 문구(LLM 생성)를 embedding_text에 더할지는 요청 문장 평가 결과로 결정
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **recipe_id** | BIGSERIAL | N | PK | 레시피 식별자 | |
| **source** | VARCHAR(10) | N | UQ | 출처 | public / user |
| **source_recipe_id** | VARCHAR(20) | Y | UQ | 원본 레시피 일련번호 | RCP_SEQ, 사용자 레시피는 NULL |
| **author_id** | BIGINT | Y | FK | 작성자 | 공공 레시피는 NULL |
| **recipe_name** | VARCHAR(100) | N | | 메뉴명 | |
| **cooking_method** | VARCHAR(20) | Y | | 조리 방법 | 끓이기, 볶기 등 |
| **dish_type** | VARCHAR(20) | Y | | 요리 종류 | 반찬, 국&찌개, 후식, 일품, 밥 등 |
| **steps** | JSONB | N | | 조리 순서 | [{order, text, image_url}] |
| **image_url** | VARCHAR(300) | Y | | 대표 이미지 | https로 저장 |
| **servings** | SMALLINT | N | | 기준 인분 | 기본값 1 |
| **tip** | TEXT | Y | | 조리 팁 | |
| **raw_payload** | JSONB | Y | | 원본 API 응답 | 공공 레시피만 |
| **is_recommendable** | BOOLEAN | N | | RAG 추천 후보 여부 | |
| **is_active** | BOOLEAN | N | | 사용 여부 | 기본값 TRUE |
| **embedding** | VECTOR(1536) | Y | | 레시피 임베딩 | gemini-embedding-2 |
| **embedding_model** | VARCHAR(50) | Y | | 임베딩 모델명 | |
| **embedding_text_hash** | CHAR(64) | Y | | 임베딩 원문 해시 | 재임베딩 판단용 |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

#### recipe_ingredient

```
테이블명: recipe_ingredient

Primary Key: recipe_ingredient_id

Foreign Key:
	- recipe_id → recipe.recipe_id
	- group_id → ingredient_group.group_id (NULL 허용)

그레인(1행 정의): 1 row = 1 레시피의 재료 1개

Indexes:
	- idx_recipe_ingredient_group (group_id, recipe_id): 재료 그룹 겹침 점수 계산용

설계 목적:
	- 레시피 재료를 재료 그룹과 연결하여 보유 재료 표시("5개 중 4개 보유"), 자동 추천 후보 검색(재료 그룹 겹침 점수), 완료 체크 대상 재료 판별, 비회원 레시피 매칭에 사용 (v2: 비회원 레시피 매칭 미사용)
	- 분량은 화면 표시용 원문 텍스트로만 보존 (차감량은 완료 체크 시 사용자가 선택)

적재 규칙:
	- 공공 레시피: LLM이 원문 재료 문자열을 재료 단위로 분리하고 재료명·분량 텍스트·구분(주재료/양념 등)·재료 그룹을 제안, Admin에서 검수
	- 사용자 레시피: 작성 화면에서 "재료명 + 분량 텍스트"를 한 줄씩 입력, 재료명은 자동완성으로 재료 그룹에 연결 (목록에 없는 재료는 그룹 NULL)
	- 그룹 매칭에 실패한 재료는 group_id를 NULL로 두고 보유 재료 계산에서 제외
	- 양념류 등 보유 여부 계산에서 비중을 낮출 재료는 is_seasoning으로 구분
	- match_source로 매칭 출처를 구분 (llm / manual / user)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **recipe_ingredient_id** | BIGSERIAL | N | PK | 레시피 재료 식별자 | |
| **recipe_id** | BIGINT | N | FK | 레시피 | |
| **group_id** | BIGINT | Y | FK | 매칭된 재료 그룹 | 매칭 실패 시 NULL |
| **section** | VARCHAR(20) | Y | | 재료 구분 | 주재료, 양념장, 고명 등 |
| **raw_text** | VARCHAR(100) | N | | 원본 재료 문자열 | 예: 양파 10g(3×1cm) |
| **ingredient_name** | VARCHAR(50) | N | | 재료명 | 예: 양파 |
| **amount_text** | VARCHAR(50) | Y | | 분량 텍스트 | 예: 10g(3×1cm), 약간 |
| **is_seasoning** | BOOLEAN | N | | 양념 여부 | 기본값 FALSE |
| **is_optional** | BOOLEAN | N | | 선택 재료 여부 | 기본값 FALSE |
| **match_source** | VARCHAR(10) | N | | 매칭 출처 | llm / manual / user |
| **sort_order** | SMALLINT | N | | 표시 순서 | |

#### recipe_like

```
테이블명: recipe_like

Primary Key: like_id

Foreign Key:
	- recipe_id → recipe.recipe_id
	- user_id → users.id

Unique: (recipe_id, user_id)

적재 규칙 (2026-12-23 추가):
	- 좋아요와 즐겨찾기를 겸함 (누른 레시피가 즐겨찾기 탭에 모임)
	- 추가는 POST(이미 있으면 그대로), 취소는 DELETE로 행을 삭제 (post_reaction과 같음)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **like_id** | BIGSERIAL | N | PK | 좋아요 식별자 | |
| **recipe_id** | BIGINT | N | FK, UQ | 레시피 | |
| **user_id** | BIGINT | N | FK, UQ | 누른 사용자 | |
| **created_at** | TIMESTAMPTZ | N | | 누른 시각 | |

---

## 4. 입력 데이터

```
입력 데이터는 사용자가 업로드한 캡처 이미지와 인식 결과를 저장하는 영역입니다.

인식 결과는 LLM이 추출한 원본 값과, 사용자가 확인 화면에서 수정한 확정 값을
같은 행에 함께 저장합니다.
두 값의 차이를 비교하여 인식 정확도와 정규화 정확도를 측정합니다.

캡처 이미지는 외부 AI API로 전송되며, 확정 후 7일이 지나면 원본을 삭제합니다.
인식 스키마에는 이름·주소·연락처 필드를 두지 않아 개인정보를 받지 않습니다.

v2: 캡처는 품목과 구매일만 인식합니다. 수량·가격 컬럼은 삭제했습니다.
```

### 입력 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| capture | 캡처 이미지 및 인식 처리 상태 |
| capture_item | 캡처에서 인식된 품목 (원본 / 확정본) |

### 입력 데이터 테이블 명세

#### capture

```
테이블명: capture

Primary Key: capture_id

Foreign Key: user_id → users.id

Indexes:
	- idx_capture_user_hash (user_id, image_hash): 같은 이미지 재업로드 확인용

설계 목적:
	- 캡처 이미지 원본 경로와 인식 처리 상태를 관리
	- LLM 응답 원본과 모델 정보를 보존하여 프롬프트·모델 변경 시 비교에 활용
	- 같은 캡처의 중복 등록을 경고 (같은 주문 판정 기준은 INV-01·02 시작 전에 정함)

적재 규칙:
	- 이미지 파일은 default_storage에 저장하고 경로만 저장 (개발·시연은 media 폴더)
	- 업로드 시 이미지의 SHA-256을 image_hash에 저장, 같은 사용자의 확정된 캡처와 해시가 같으면 LLM 호출 전에 중복 경고
	- 인식은 업로드 요청 안에서 동기로 처리 (서버 시간 제한 20초)
	- LLM 응답은 Pydantic 스키마로 검증한 뒤 llm_response에 저장 (스키마에 없는 필드는 버림)
	- status 흐름: uploaded → recognized → confirmed (실패 시 failed)
	- 인식 실패 시 error_message를 저장하고 재처리 가능하도록 이미지는 보존
	- 확인 화면의 수정 내용은 저장 시 한 번에 반영 (확정 전 중간 저장 없음)
	- purchase_date는 재고의 넣은 날짜(inventory_item.purchase_date)로 사용
	- 확정 후 7일이 지나면 매일 배치에서 원본 이미지를 삭제하고 image_path = NULL, image_deleted_at 기록
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **capture_id** | BIGSERIAL | N | PK | 캡처 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **image_path** | VARCHAR(300) | Y | | 이미지 저장 경로 | 삭제 후 NULL |
| **image_hash** | CHAR(64) | N | | 이미지 SHA-256 | 중복 업로드 확인용 |
| **image_deleted_at** | TIMESTAMPTZ | Y | | 원본 삭제 시각 | |
| **platform** | VARCHAR(20) | Y | | 인식된 구매처 | coupang, kurly 등 |
| **purchase_date** | DATE | Y | | 인식된 구매일 | 주문일 기준, 인식 실패 시 업로드일로 대체 가능 |
| **status** | VARCHAR(10) | N | | 처리 상태 | uploaded / recognized / confirmed / failed |
| **llm_model** | VARCHAR(50) | Y | | 사용한 모델명 | |
| **prompt_version** | VARCHAR(20) | Y | | 프롬프트 버전 | |
| **llm_response** | JSONB | Y | | LLM 응답 원본 (스키마 검증 후) | |
| **error_message** | TEXT | Y | | 실패 사유 | |
| **created_at** | TIMESTAMPTZ | N | | 업로드 시각 | |
| **confirmed_at** | TIMESTAMPTZ | Y | | 사용자 확정 시각 | |

- **삭제한 컬럼 (v2)**: order_total_amount, order_discount_amount, delivery_fee, food_discount_amount, food_delivery_fee, 인덱스 idx_capture_user_order

#### capture_item

```
테이블명: capture_item

Primary Key: capture_item_id

Foreign Key:
	- capture_id → capture.capture_id
	- predicted_ingredient_id → ingredient.ingredient_id
	- confirmed_ingredient_id → ingredient.ingredient_id

그레인(1행 정의): 1 row = 캡처 1장에서 인식된 상품 1개

설계 목적:
	- 인식 원본(predicted_*)과 사용자 확정값(confirmed_*)을 함께 저장
	- 상품명 인식 정확도, 재료 정규화 정확도, 비식재료 제외 정확도를 행 단위로 측정

적재 규칙:
	- predicted_* 컬럼은 인식 직후 저장하고 이후 수정하지 않음
	- confirmed_* 컬럼은 사용자가 확인 화면에서 저장할 때 채움
	- 사용자가 식재료가 아니라고 제외한 상품은 is_excluded = TRUE로 남김 (삭제하지 않음)
	- 확정된 품목은 inventory_item으로 생성되며, 확정 상품명은 product_alias에 누적
	- 생성된 재고를 등록 취소해도 capture_item은 그대로 둠 (인식 평가 데이터)
	- 품목(표준 재료)만 인식·확정 (수량·가격·보관 위치 없음)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **capture_item_id** | BIGSERIAL | N | PK | 인식 품목 식별자 | |
| **capture_id** | BIGINT | N | FK | 캡처 | |
| **raw_product_name** | VARCHAR(200) | N | | 인식된 상품명 원문 | |
| **predicted_ingredient_id** | BIGINT | Y | FK | 예측 표준 재료 | 맞는 재료를 찾지 못하면 NULL, 확인 화면에서 제외로 시작 |
| **predicted_is_food** | BOOLEAN | N | | LLM이 판단한 식재료 여부 | 기본값 TRUE, FALSE면 확인 화면에서 제외로 시작 |
| **predicted_is_frozen** | BOOLEAN | N | | 캡처에 냉동 표시가 있었는지 | 기본값 FALSE, 상품명에 "냉동"이 있어도 TRUE, 확인 화면의 "냉동" 기본값 |
| **confirmed_ingredient_id** | BIGINT | Y | FK | 확정 표준 재료 | |
| **is_excluded** | BOOLEAN | N | | 식재료 아님으로 제외 | 기본값 FALSE |

- **삭제한 컬럼 (v2)**: raw_quantity_text, predicted_quantity, predicted_unit, predicted_price, confirmed_quantity, confirmed_unit, confirmed_price, confirmed_storage

- **파생 지표 (평가용, 쿼리로 계산)**

| 지표명 | 설명 | 계산 기준 |
| :--- | --- | --- |
| **normalization_accuracy** | 재료 정규화 정확도 | predicted_ingredient_id = confirmed_ingredient_id 비율 (제외 품목 제외) |
| **exclusion_rate** | 비식재료 오인식 비율 | is_excluded = TRUE 비율 |
| **food_judgement_accuracy** | 식재료 판단 정확도 | predicted_is_food = NOT is_excluded 비율 (식품이지만 재료를 찾지 못해 제외한 품목은 빼고 계산) |

---

## 5. 재고 데이터

```
재고 데이터는 서비스의 핵심 계층으로, 추천·점수·나눔의 단일 데이터 소스입니다.

재고는 구매 건(lot) 단위로 저장하며, 현재 상태는 inventory_item에,
모든 변경 내역은 inventory_event에 기록합니다.
현재 상태 테이블과 이벤트 테이블을 분리함으로써,
재고 조회는 빠르게 유지하면서 소비 패턴 분석과 점수 산정에 필요한 이력을 보존합니다.

v2: 재고는 선입재고(넣은 날짜 = purchase_date)와 있음/없음만 관리합니다.
소비기한·수량·가격·보관 위치 관련 컬럼은 삭제했습니다.
```

### 선입재고 규칙 (v2)

| 항목 | 규칙 |
| :--- | --- |
| 넣은 날짜 | inventory_item.purchase_date (캡처 인식 구매일 또는 직접 추가 시 입력한 날짜) |
| 같은 재료 재구매 | 구매 건을 별도 행으로 저장 (양념 포함) |
| 화면 표시 | 재료 그룹별 칩 하나 + active 건 중 가장 오래된 purchase_date("N일째" 표기) + ×N (N = active 건 수), 색 강조 없이 순서로만 구분 |
| 칩 정렬 | 분류 묶음 안에서 N일째 큰 순 (= 남은 건 중 가장 오래된 purchase_date가 오래된 순), 같으면 가나다순. 양념은 날짜 표시 없이 가나다순 |
| 칩 메뉴 | 칩을 누르면 항상 메뉴: ×1 "다 썼어요(없음 처리)" → 칩 끄기 / ×2 이상 "가장 오래된 1건만 다 씀" → 1건 다 씀, "전부 없음" → 칩 끄기 / "얼려 뒀어요"·"녹였어요" → 얼림 표시 (양념 제외) |
| 얼림 표시 | 그 재료 그룹의 active 건 모두 is_frozen 변경, 이벤트·점수 없음, 칩에 "냉동"(일부만 얼렸으면 "냉동 1건") 표시. 캡처 저장 때는 확인 화면에서 고른 냉동 여부로 시작 |
| 칩 끄기 | 그 재료 그룹의 active 건 모두 used_up, 이벤트 turned_off, 점수 없음 (버린 경우도 포함되므로) |
| 1건 다 씀 | 그 그룹의 active 건 중 첫 건(is_frozen FALSE 먼저 → purchase_date → item_id 순) 하나만 used_up, 이벤트 used_up, 점수 없음 |
| 요리 완료 "다 씀" | 체크한 재료 그룹의 active 건 하나만 used_up, 이벤트 consumed (1건 다 씀과 같은 함수), 남은 건이 있으면 "1건 더 있음" 표시 |
| 빈 칩 | active 건이 없고 최근 14일 안에 마지막 건이 없음 처리된 그룹을 흐리게 표시, 누르면 오늘 날짜로 새 행 추가 |
| 되돌리기 (P0) | 칩 끄기·1건 다 씀·빈 칩 추가 직후 24시간 안에 되돌림, 같은 행이 원래 날짜 그대로 active로 돌아옴 (빈 칩 추가는 cancelled) |
| 버림 | 별도 처리 없이 칩 끄기로 없음 처리 (discarded는 v2에서 새로 만들지 않음, 감점 없음) |
| 양념 | 분류가 '소스·양념'인 그룹은 넣은 날짜를 저장하되 화면에는 "계속 있음"으로 표시, 요리 완료에서 체크 불가, 먼저 쓸 재료와 추천의 "지금 바로"·"하나만 더" 계산에서 제외 |
| 먼저 쓸 재료 | 아래 규칙 |

**먼저 쓸 재료 규칙**

- 양념을 뺀 칩을 그룹별 기준일(active 건의 넣은 날짜 + ingredient_group.keep_days, 여러 건이면 가장 빠른 날짜)이 빠른 순으로 세우고 상위 30%(올림, 최소 1개)를 고름
- 얼린 건(is_frozen)은 keep_days 대신 90일로 계산 (keep_days가 90보다 길면 그대로, inventory/services.py의 `FROZEN_KEEP_DAYS`)
- 기준일은 저장하지 않고 매번 계산하며, 화면·API에 내보내지 않음 (keep_days를 고치면 바로 반영)
- 경계에 걸친 날짜는 통째로 뺌 (30%를 넘지 않게), 그 결과가 0개면 기준일이 가장 빠른 묶음은 넣음, 모든 칩의 기준일이 같으면 먼저 쓸 재료 없음
- 비율은 score_rule(expiring_used).params.use_first_ratio (기본 0.3), Admin에서 조정
- 함수 (inventory/services.py): `select_use_first(group_dates, ratio)` (DB 없는 순수 함수), `get_use_first_group_ids(user)` (그룹별 기준일 계산 후 앞 함수 호출), 보유 그룹 `get_owned_group_ids(user)`
- 추천(REC-01)과 점수(SCR-01)가 같은 함수를 쓰며, 요리 완료는 재고를 잠근 직후 처리 전에 한 번만 계산 (완료 시점 기준)

| 입력 (그룹별 N일째) | 뽑을 수 | 결과 | 이유 |
| :--- | :---: | --- | --- |
| [5] | 1 | 5 | 칩이 하나면 그게 먼저 쓸 재료 |
| [7, 3] | 1 | 7 | 기본 |
| [10, 10, 3] | 1 | 10, 10 | 동점으로 0개가 되어 1위 날짜 묶음 포함 |
| [4, 4, 4] | 1 | 없음 | 모두 같은 날 |
| [10, 10, 5, 5, 3, 1, 1, 1, 1, 1] | 3 | 10, 10 | 경계(5) 동점 제외, 결과가 0이 아님 |
| [9, 8, 7, 6, 5, 4, 3, 2, 1, 0] | 3 | 9, 8, 7 | 동점 없음 |
| 양념만 있음 | 0 | 없음 | 양념 제외 후 칩 없음 |

### 재고 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| inventory_item | 사용자별 재고 현재 상태 (구매 건 단위) |
| inventory_event | 재고 변경 이력 (등록, 요리 완료, 1건 다 씀, 칩 끄기, 나눔, 취소) |

### 재고 데이터 테이블 명세

#### inventory_item

```
테이블명: inventory_item

Primary Key: item_id

Foreign Key:
	- user_id → users.id
	- ingredient_id → ingredient.ingredient_id
	- capture_item_id → capture_item.capture_item_id (NULL 허용)

그레인(1행 정의): 1 row = 사용자 1명의 재료 구매 1건

Indexes:
	- idx_inv_user_status_date (user_id, status, purchase_date): 내 재료·먼저 쓸 재료 조회용 (기존 소비기한 인덱스 대체)

설계 목적:
	- 재료별 넣은 날짜와 있음/없음을 관리

적재 규칙:
	- 캡처 확정 또는 직접 추가 시 생성 (직접 추가한 재료는 capture_item_id가 NULL)
	- purchase_date = 넣은 날짜 (선입 기준), 미래 날짜 불가, 같은 재료를 다시 사면 새 행 (양념 포함)
	- 양념은 직접 추가 화면에서 날짜 입력을 숨기고 오늘 날짜로 저장
	- 상태(status)는 active / used_up / shared / cancelled 중 하나이며, 행은 삭제하지 않음 (discarded 값은 남기되 v2에서 새로 만들지 않음)
	- 칩 끄기·1건 다 씀·요리 완료는 모두 status = used_up이고, 어떤 처리였는지는 inventory_event.event_type으로 구분
	- 나눔 게시글의 거래 상태가 완료되면 status를 shared로 변경 (P1)
	- 등록 취소: created 이후 다른 이벤트가 없는 재고만 가능 (시간 제한 없음), status = cancelled, 점수·추천·내 재료 화면에서 제외 (P1)
	- 재고를 바꾸는 모든 처리는 트랜잭션 안에서 이 행을 select_for_update로 잠근 뒤 상태를 다시 확인 (여러 건이면 item_id 순)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **item_id** | BIGSERIAL | N | PK | 재고 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **ingredient_id** | BIGINT | N | FK | 표준 재료 | 그룹의 대표 표준 재료 |
| **capture_item_id** | BIGINT | Y | FK | 원본 인식 품목 | 직접 추가 시 NULL |
| **purchase_date** | DATE | N | | 넣은 날짜 | 미래 날짜 불가, 선입 기준 |
| **is_frozen** | BOOLEAN | N | | 얼림 여부 | 기본값 FALSE, 먼저 쓸 재료 순서와 칩의 "냉동" 표시에 사용 |
| **status** | VARCHAR(10) | N | | 재고 상태 | active / used_up / shared / cancelled (discarded는 새로 만들지 않음) |
| **created_at** | TIMESTAMPTZ | N | | 등록 시각 | 가점 조건(등록 다음 날부터) 판단 |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

- **삭제한 컬럼 (v2)**: parent_item_id, initial_quantity, remaining_quantity, unit, purchase_price, storage, is_opened, opened_at, expected_expiry_date, expiry_source, check_requested_at, last_checked_at, CHECK 제약(remaining_quantity ≥ 0), 인덱스 idx_inv_user_status_expiry

#### inventory_event

```
테이블명: inventory_event

Primary Key: event_id

Foreign Key:
	- item_id → inventory_item.item_id
	- completion_id → recipe_completion.completion_id (NULL 허용)
	- post_id → post.post_id (NULL 허용)
	- reverted_event_id → inventory_event.event_id (NULL 허용)

그레인(1행 정의): 1 row = 재고 1건에 발생한 변경 1회

Indexes:
	- idx_inventory_event_item (item_id, created_at): 재고별 이력 조회용
	- idx_inventory_event_type_date (event_type, effective_date): 빈 칩(최근 14일)·뱃지 판정 조회용

설계 목적:
	- 재고의 모든 변경을 이벤트로 기록하여 재고 정합성 추적
	- 레시피 소비(consumed)와 그냥 없앤 것(turned_off)을 구분해 점수·뱃지·분석의 원천 데이터로 사용

적재 규칙:
	- event_type별 기록 내용

| 동작 | event_type | 재고 status | 점수 |
| :--- | --- | --- | --- |
| 직접 추가·캡처 저장·빈 칩 다시 추가 | created | active | 없음 |
| 요리 완료에서 다 쓴 재료 체크 | consumed (completion_id 연결) | used_up | 먼저 쓸 재료 +3, 그 외 +2 |
| 칩 메뉴 "가장 오래된 1건만 다 씀" | used_up | used_up | 없음 |
| 칩 끄기 | turned_off (v2 신규, 구매 건마다) | used_up | 없음 |
| 나눔 완료 (P1) | shared (post_id 연결) | shared | +3 |
| 처리 취소·등록 취소 | reverted (reverted_event_id로 원래 이벤트 연결) | 원래대로 / cancelled | 반대 점수 (점수가 있던 경우) |

	- discarded 등 v1 이벤트 타입 값은 남기되 v2에서 새로 만들지 않음
	- effective_date: 점수·집계 날짜 (한국 시간)
		· 일반 이벤트는 발생일
		· reverted는 원래 이벤트의 effective_date (취소가 원래 날짜에 반영되도록)
	- reverted 규칙
		· P0 (칩 처리 되돌리기): turned_off·used_up·created(직접·빈 칩 추가), 처리 후 24시간 이내, 점수 없는 이벤트만, 여러 건은 한 트랜잭션으로 전부 되돌리거나 전부 실패
		· turned_off·used_up을 되돌리면 같은 행이 원래 purchase_date 그대로 active, created를 되돌리면 cancelled
		· P1 (INV-07): consumed(요리 완료 취소, 24시간 이내 + 원래 주가 확정되기 전), 등록 취소(created, 이후 다른 이벤트가 없을 때만, 시간 제한 없음)
		· 그 재고에 이후 다른 처리가 있으면 되돌릴 수 없음
	- 끄고 되돌리면 재고 행은 그대로이고 이벤트만 2줄 늘어남 (한 줄이 수백 바이트라 MVP 규모에서는 문제없음)
	- 이벤트는 수정·삭제하지 않음
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **event_id** | BIGSERIAL | N | PK | 이벤트 식별자 | |
| **item_id** | BIGINT | N | FK | 재고 | |
| **event_type** | VARCHAR(20) | N | | 이벤트 유형 | created / consumed / used_up / turned_off / shared / reverted |
| **completion_id** | BIGINT | Y | FK | 연결된 레시피 완료 | consumed 시 |
| **post_id** | BIGINT | Y | FK | 연결된 나눔 게시글 | shared 시 (아직 만들지 않음, share_detail.item_id로 찾음) |
| **reverted_event_id** | BIGINT | Y | FK | 취소 대상 이벤트 | reverted 시 |
| **effective_date** | DATE | N | | 점수·집계 날짜 | reverted는 원래 이벤트 날짜 |
| **created_at** | TIMESTAMPTZ | N | | 발생 시각 | |

- **삭제한 컬럼 (v2)**: usage_level, quantity_delta, value_delta, storage_before, storage_after, expiry_before, expiry_after, days_left, response, related_item_id

---

## 6. 추천 데이터

```
추천 데이터는 RAG 레시피 추천의 요청·검색·생성 과정과
추천 결과의 노출·클릭·완료를 기록하는 영역입니다.

추천은 두 가지 방식입니다.
- 자동 추천: 임박·보유 재료 그룹과 레시피 재료 그룹의 겹침 점수로 후보를 검색
- 한 문장 요청 추천: 요청 문장 임베딩 유사도에 보유 비율을 조금 더한 점수로 후보를 선정 (임베딩 실패 시 재료 겹침)
두 방식 모두 LLM이 후보 중에서 고르고 이유를 생성합니다.

추천 요청 1회마다 입력 스냅샷, 요청 문장, 검색 후보, LLM 응답 원본, 성능 지표를 저장하여
검색 품질, 추천 성과, LLM 신뢰성, 비용·속도를 측정합니다.
노출 시점의 정보는 이후 재현할 수 없으므로 MVP 단계부터 저장하며,
이후 개인화 랭킹 모델(CatBoost)의 학습 데이터로도 사용합니다.

접속 시 띄우는 "오늘의 냉장고" 카드의 추천도 같은 테이블에 기록합니다. (v2: 오늘의 냉장고 카드 제외)
비회원 레시피 보기(시작 화면)는 키워드 매칭만 사용하며 기록을 남기지 않습니다. (v2: 비회원 레시피 보기 제외, 비로그인은 레시피 목록·상세만)

v2: 추천은 내 재료(칩 = 재료 그룹) 기준입니다. "임박 재료" 대신 "먼저 쓸 재료"(5장 선입재고 규칙)를 쓰는 레시피를 위로 올리고,
"지금 바로 만들 수 있어요", "하나만 더 있으면"(부족 재료 1개, 장보기 메모에 추가 버튼)으로 나누어 보여 줍니다.
"지금 바로 만들 수 있어요"·"하나만 더 있으면"은 양념(분류 '소스·양념')을 제외하고 셉니다.
한 문장 요청(임베딩) 추천은 유지합니다.
```

### 추천 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| recommendation_request | RAG 추천 요청 1회의 입력·검색·생성 기록 |
| recommendation_impression | 추천 노출 로그 (노출 1회 = 레시피 1개) |
| recipe_completion | 레시피 완료 체크 로그 |

### 추천 데이터 테이블 명세

#### recommendation_request

```
테이블명: recommendation_request

Primary Key: request_id

Foreign Key:
	- user_id → users.id
	- cached_from → recommendation_request.request_id (NULL 허용)

Indexes:
	- idx_request_user_time (user_id, created_at): 사용자별 요청 조회용
	- idx_request_cache (user_id, inventory_hash, created_at): 캐시 조회용

설계 목적:
	- RAG 추천 1회의 입력(재고 스냅샷, 요청 문장), 검색 결과(후보), 생성 결과(LLM 응답)를 함께 보존
	- 검색 품질, LLM 검증 오류, 대체 추천 비율, 응답 시간, 토큰 사용량을 측정

적재 규칙:
	- trigger로 요청 경로를 구분
		· home: 내 재료 화면의 "이 재료로 추천받기"
		· refresh: 새로 추천 받기 (캐시 사용 안 함, 이전 노출 레시피 후순위)
		· ingredient: 특정 재료로 추천
		· query: 한 문장 요청 추천 (query_text 필수)
	- meal_slot은 한국 시간 기준 시간대
	  (breakfast 05~10시 / lunch 10~14시 / snack 14~17시 / dinner 17~22시 / late_night 22~05시)
	- input_snapshot: 먼저 쓸 재료 그룹, 보유 재료 그룹 목록 (get_use_first_group_ids·get_owned_group_ids 결과, 세부 항목은 구현 시 결정)
	- query_text: 사용자가 입력한 요청 문장 (100자 이내), 프롬프트에는 지시가 아닌 데이터로 전달
	- inventory_hash: 먼저 쓸 재료·보유 재료 그룹 조합 + meal_slot의 해시,
	  같은 날 같은 해시의 성공 요청이 있으면 결과를 재사용 (cache_hit = TRUE, cached_from 연결)
	- query·refresh 요청은 캐시를 쓰지 않음
	- candidates: 검색 후보 [{recipe_id, section, rank, overlap_score, similarity, score}] (similarity·score는 query만)
	- LLM 응답은 Pydantic 스키마로 검증하고, 후보 밖 recipe_id가 있으면 validation_errors에 기록하고 해당 항목은 제외
	- LLM 호출 실패 또는 유효 항목이 없으면 검색 상위 후보로 대체 추천하고 status = fallback
	- query 요청에서 LLM이 요리와 무관한 요청으로 판단하면 status = off_topic (노출 없음)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **request_id** | UUID | N | PK | 추천 요청 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **trigger** | VARCHAR(15) | N | | 요청 경로 | home / refresh / ingredient / query |
| **meal_slot** | VARCHAR(10) | Y | | 시간대 | breakfast / lunch / snack / dinner / late_night |
| **query_text** | VARCHAR(100) | Y | | 요청 문장 | query만 |
| **input_snapshot** | JSONB | N | | 입력 재고 스냅샷 | |
| **inventory_hash** | CHAR(64) | N | | 재고 조합 + 시간대 해시 | 캐시 키 |
| **retrieval_version** | VARCHAR(20) | N | | 검색 방식 버전 | 예: overlap_v1, hybrid_v1 |
| **candidates** | JSONB | Y | | 검색 후보 목록 | |
| **llm_model** | VARCHAR(50) | Y | | LLM 모델명 | |
| **prompt_version** | VARCHAR(20) | Y | | 프롬프트 버전 | |
| **llm_response** | JSONB | Y | | LLM 응답 원본 | |
| **validation_errors** | JSONB | Y | | 검증 오류 | 후보 밖 ID, 스키마 오류, 임베딩 실패(embedding_error) 등 |
| **status** | VARCHAR(10) | N | | 처리 상태 | success / fallback / off_topic / failed |
| **cache_hit** | BOOLEAN | N | | 캐시 사용 여부 | 기본값 FALSE |
| **cached_from** | UUID | Y | FK | 재사용한 원래 요청 | |
| **retrieval_ms** | INT | Y | | 검색 소요 시간 (ms) | |
| **llm_ms** | INT | Y | | LLM 응답 시간 (ms) | |
| **input_tokens** | INT | Y | | 입력 토큰 수 | |
| **output_tokens** | INT | Y | | 출력 토큰 수 | |
| **created_at** | TIMESTAMPTZ | N | | 요청 시각 | |

#### recommendation_impression

```
테이블명: recommendation_impression

Primary Key: impression_id

Foreign Key:
	- request_id → recommendation_request.request_id
	- user_id → users.id
	- recipe_id → recipe.recipe_id

그레인(1행 정의): 1 row = 1회 추천 요청에서 노출된 레시피 1개

Indexes:
	- idx_impression_request (request_id): 요청 단위 조회용

설계 목적:
	- 최종 노출 순위, 추천 이유, 사용될 먼저 쓸 재료를 저장하여 추천 화면 표시와 성과 측정에 사용
	- 클릭·완료 여부를 라벨로 사용 (선택되지 않은 노출 = 부정 샘플)

적재 규칙:
	- rank는 LLM이 정한 최종 순서 (fallback이면 검색 순서)
	- features에는 노출 시점의 매칭 재료 수, 먼저 쓸 재료 수, 겹침 점수, 검색 유사도 등을 저장
	- 사용자가 추천 카드에서 레시피 상세로 이동하면 is_clicked = TRUE (클릭 기록 API)
	- 완료 여부는 recipe_completion과 조인하여 판단
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **impression_id** | BIGSERIAL | N | PK | 노출 식별자 | |
| **request_id** | UUID | N | FK | 추천 요청 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **recipe_id** | BIGINT | N | FK | 노출된 레시피 | |
| **rank** | SMALLINT | N | | 노출 순위 | 1부터 시작 |
| **reason** | TEXT | Y | | 추천 이유 | LLM 생성 문구 |
| **used_items** | JSONB | Y | | 사용될 먼저 쓸 재료 | [group_id] |
| **features** | JSONB | N | | 노출 시점 피처 | |
| **is_clicked** | BOOLEAN | N | | 상세 조회 여부 | 기본값 FALSE |
| **created_at** | TIMESTAMPTZ | N | | 노출 시각 | |

#### recipe_completion

```
테이블명: recipe_completion

Primary Key: completion_id

Foreign Key:
	- user_id → users.id
	- recipe_id → recipe.recipe_id
	- impression_id → recommendation_impression.impression_id (NULL 허용)

Unique: request_key

설계 목적:
	- 레시피 완료 체크를 기록하고 재고 차감·점수 산정의 기준으로 사용
	- 추천 노출과 연결하여 추천 성과(노출 대비 완료율)를 측정
	- 피드 자랑 글과 연결하여 "먼저 쓸 재료 N개 소진" 배지를 표시

적재 규칙:
	- 완료 확인 화면에서 레시피 재료 중 내 재료 그룹만 표시 (양념은 "계속 있음"으로 표시만, 체크 불가)
	- request_key: 프론트가 완료 확인 화면을 열 때 만든 UUID, 같은 키로 다시 요청하면 새로 만들지 않고 처음 결과를 응답 (중복 제출 방지)
	- 다 쓴 재료만 체크, 체크한 그룹의 첫 건(얼리지 않은 건 먼저, 오래된 순) 1개에 inventory_event(consumed)를 생성하고 completion_id로 연결 (체크 안 한 재료는 그대로)
	- 차감할 재고는 item_id 순으로 select_for_update로 잠근 뒤 처리
	- 먼저 쓸 재료는 재고를 잠근 직후 처리 전에 한 번만 계산하고, 소진한 먼저 쓸 재료 수를 use_first_used_cnt에 저장 (피드 배지·점수 사유 표시용)
	- 추천을 거치지 않고 검색·피드에서 완료한 경우 impression_id는 NULL (내 노출이 아니거나 레시피가 다른 번호도 NULL)
	- v2: 다 쓴 재료는 사용자가 "장보기에 담기"를 누를 때만 장보기 메모(shopping_memo, 12장)에 추가
	- v2: 완료 후 점수와 "이번 주 요리한 날 N/4일" 뱃지 진행을 표시하고 "피드에 자랑하기"로 feed_detail(brag)에 연결
	  (챌린지는 별도 규칙·테이블 없이 이 뱃지 진행 표시로 합침, 요리한 날은 이번 주 완료 기록의 날짜 수로 세며 하루 여러 번 요리해도 1일)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **completion_id** | BIGSERIAL | N | PK | 완료 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **recipe_id** | BIGINT | N | FK | 완료한 레시피 | |
| **impression_id** | BIGINT | Y | FK | 연결된 추천 노출 | |
| **request_key** | UUID | N | UQ | 중복 제출 방지 키 | 프론트 생성 |
| **use_first_used_cnt** | SMALLINT | N | | 소진한 먼저 쓸 재료 수 | 기본값 0 |
| **cancelled_at** | TIMESTAMPTZ | Y | | 요리 완료를 취소한 시각 (INV-07) | 취소하지 않았으면 NULL. 완료한 요리를 셀 때는 NULL인 행만 사용 |
| **created_at** | TIMESTAMPTZ | N | | 완료 시각 | |

- v1에 있던 servings·used_value·expiring_used_cnt는 v2에서 만들지 않음 (사용량·금액 제외, 컬럼 이름은 use_first_used_cnt로)

---

## 7. 커뮤니티 데이터

```
커뮤니티 데이터는 피드(인스타그램형)와 나눔 게시판(당근마켓형)을 하나의 공통 게시글 구조로 관리합니다.

화면은 게시판별로 완전히 분리하되, 댓글·이미지·반응·삭제·알림 같은 공통 기능은
공통 게시글(post)에 한 번만 구현하고,
게시판 전용 정보는 feed_detail, share_detail에 1:1로 저장합니다.
이후 Q&A 등 게시판을 추가할 때도 상세 테이블만 추가합니다.

비공개 계정의 피드 게시글은 승인된 팔로워와 본인에게만 보이며,
팔로우는 요청·승인 상태를 가집니다.
```

### 커뮤니티 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| post | 공통 게시글 |
| feed_detail | 피드 전용 정보 (자랑 / 레시피 공유) |
| share_detail | 나눔·교환 전용 정보 |
| post_image | 게시글 이미지 (최대 5장) |
| comment | 댓글 및 1단계 대댓글 |
| post_reaction | 반응 (피드: 좋아요 / 나눔: 관심) |
| follow | 팔로우 관계 (요청 / 승인) |
| chat_room | 나눔 1:1 채팅방 |
| chat_message | 채팅 메시지 |
| chat_block | 채팅 차단 |
| chat_report | 채팅 신고 |

### 커뮤니티 데이터 테이블 명세

#### post

```
테이블명: post

Primary Key: post_id

Foreign Key: author_id → users.id

Indexes:
	- idx_post_board_time (board, is_deleted, created_at): 게시판별 최신순 목록 조회용
	- idx_post_author_time (author_id, created_at): 팔로우 피드·프로필 조회용

설계 목적:
	- 게시판 공통 정보와 공통 기능(댓글, 이미지, 반응, 알림)의 기준 테이블

적재 규칙:
	- board로 게시판을 구분 (feed / share)
	- 게시글 1건마다 board에 맞는 상세 테이블 1행을 함께 생성
	- 삭제 시 행을 지우지 않고 is_deleted = TRUE, deleted_at 기록 (목록·상세에서 제외, 댓글은 보존)
	- 피드 게시글의 공개 범위는 작성자의 users.is_public을 따름
	  (비공개면 follow.status = accepted인 팔로워와 본인만, 나눔 게시글은 항상 공개)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **post_id** | BIGSERIAL | N | PK | 게시글 식별자 | |
| **author_id** | BIGINT | N | FK | 작성자 | |
| **board** | VARCHAR(10) | N | | 게시판 | feed / share |
| **content** | TEXT | N | | 본문 | |
| **is_deleted** | BOOLEAN | N | | 삭제 여부 | 기본값 FALSE |
| **deleted_at** | TIMESTAMPTZ | Y | | 삭제 시각 | |
| **created_at** | TIMESTAMPTZ | N | | 작성 시각 | |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

#### feed_detail

```
테이블명: feed_detail

Primary Key: post_id (post.post_id와 1:1)

Foreign Key:
	- post_id → post.post_id
	- completion_id → recipe_completion.completion_id (NULL 허용)
	- recipe_id → recipe.recipe_id (NULL 허용)

설계 목적:
	- 피드 글 종류(자랑 / 레시피 공유)와 서비스 데이터(요리 완료, 레시피)를 연결

적재 규칙:
	- feed_type = brag: 사진 1장 이상 필수, completion_id 선택 연결
	  (연결 시 recipe_id는 완료한 레시피로 자동 설정, 화면에 "임박 재료 N개 · N원어치 소진" 표시)
  (v2: 금액 제외, 임박 재료 → 먼저 쓸 재료)
	- feed_type = recipe: 사용자가 작성한 레시피(recipe.source = user)를 recipe_id로 필수 연결
	- 레시피 공유 게시글이 삭제되면 연결된 사용자 레시피는 is_active = FALSE
	- 피드 화면에서는 feed_type으로 탭(전체 / 자랑 / 레시피)을 구분
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **post_id** | BIGINT | N | PK, FK | 게시글 | |
| **feed_type** | VARCHAR(10) | N | | 글 종류 | brag / recipe |
| **completion_id** | BIGINT | Y | FK | 연결된 요리 완료 기록 | brag 선택 |
| **recipe_id** | BIGINT | Y | FK | 연결된 레시피 | recipe 필수 |

#### share_detail

```
테이블명: share_detail

Primary Key: post_id (post.post_id와 1:1)

Foreign Key:
	- post_id → post.post_id
	- region_code → region.region_code
	- item_id → inventory_item.item_id (NULL 허용)

Indexes:
	- idx_share_region_status (region_code, trade_status): 지역·거래 상태별 목록 조회용

설계 목적:
	- 나눔·교환 게시판 전용 정보(제목, 지역, 거래 상태)와 내 재고를 연결

적재 규칙:
	- region_code 기본값은 작성자의 활동 지역
	- 재고 목록에서 나눔 글을 등록하면 item_id를 연결 (active 재고만, 한 재고는 진행 중인 나눔 글 1개에만)
	- trade_status 흐름: open(나눔중) ↔ reserved(예약중) → done(완료), 완료 전에는 되돌릴 수 있고 완료 후에는 바꿀 수 없음
	- done으로 변경되면 연결된 재고가 active일 때만 inventory_event(shared)를 생성하고 status = shared로 변경, 점수 반영
	- 연결된 재고가 거래 완료 전에 다른 처리(다 씀·버림·요리 완료 등)로 active가 아니게 되면,
	  item_id는 유지하되 화면에 "연결된 재고가 이미 처리됐어요"로 표시하고 done이 되어도 재고·점수 변화 없음
	- 1:1 채팅은 chat_room·chat_message로 저장 (2026-12-23 추가), 위치 인증, 거래 후기는 확장 범위
	- v2: 나눔 게시판은 커뮤니티에 붙여 유지, 나눔 완료 시 연결 재료를 없음 처리(shared) + shared_done 점수, 금액 관련 항목은 제외
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **post_id** | BIGINT | N | PK, FK | 게시글 | |
| **title** | VARCHAR(50) | N | | 제목 | |
| **share_type** | VARCHAR(10) | N | | 거래 방식 | give(나눔) / exchange(교환) |
| **region_code** | VARCHAR(5) | N | FK | 거래 지역 | |
| **trade_status** | VARCHAR(10) | N | | 거래 상태 | open / reserved / done |
| **item_id** | BIGINT | Y | FK | 연결된 재고 | |
| **done_at** | TIMESTAMPTZ | Y | | 거래 완료 시각 | |

#### post_image

```
테이블명: post_image

Primary Key: image_id

Foreign Key: post_id → post.post_id

Unique: (post_id, sort_order)

적재 규칙:
	- 게시글당 최대 5장 (애플리케이션에서 검증)
	- 이미지는 업로드 API로 먼저 저장하고, 게시글 작성 시 받은 경로만 저장
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **image_id** | BIGSERIAL | N | PK | 이미지 식별자 | |
| **post_id** | BIGINT | N | FK, UQ | 게시글 | |
| **image_path** | VARCHAR(300) | N | | 이미지 경로 | |
| **sort_order** | SMALLINT | N | UQ | 표시 순서 | 1부터 시작 |
| **created_at** | TIMESTAMPTZ | N | | 업로드 시각 | |

#### comment

```
테이블명: comment

Primary Key: comment_id

Foreign Key:
	- post_id → post.post_id
	- author_id → users.id
	- parent_id → comment.comment_id (NULL 허용)

Indexes:
	- idx_comment_post_time (post_id, created_at): 게시글별 댓글 조회용

적재 규칙:
	- 대댓글은 1단계만 허용 (parent_id가 있는 댓글에는 다시 답글을 달 수 없음, 애플리케이션에서 검증)
	- 삭제 시 is_deleted = TRUE로 두고 "삭제된 댓글입니다"로 표시 (대댓글 보존)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **comment_id** | BIGSERIAL | N | PK | 댓글 식별자 | |
| **post_id** | BIGINT | N | FK | 게시글 | |
| **author_id** | BIGINT | N | FK | 작성자 | |
| **parent_id** | BIGINT | Y | FK | 부모 댓글 | 대댓글일 때 |
| **content** | VARCHAR(500) | N | | 내용 | |
| **is_deleted** | BOOLEAN | N | | 삭제 여부 | 기본값 FALSE |
| **created_at** | TIMESTAMPTZ | N | | 작성 시각 | |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

#### post_reaction

```
테이블명: post_reaction

Primary Key: reaction_id

Foreign Key:
	- post_id → post.post_id
	- user_id → users.id

Unique: (post_id, user_id)

적재 규칙:
	- 게시판에 따라 화면 표시만 다름 (feed: 좋아요 / share: 관심)
	- 추가는 POST(이미 있으면 그대로), 취소는 DELETE로 나누어 중복 요청에도 결과가 같게 함
	- 취소 시 행을 삭제 (반응은 이력 분석 대상이 아니므로 예외적으로 물리 삭제)
	- 댓글 반응은 범위에서 제외
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **reaction_id** | BIGSERIAL | N | PK | 반응 식별자 | |
| **post_id** | BIGINT | N | FK, UQ | 게시글 | |
| **user_id** | BIGINT | N | FK, UQ | 반응한 사용자 | |
| **created_at** | TIMESTAMPTZ | N | | 반응 시각 | |

#### follow

```
테이블명: follow

Primary Key: follow_id

Foreign Key:
	- follower_id → users.id
	- following_id → users.id

Unique: (follower_id, following_id)

Constraints:
	- CHECK (follower_id <> following_id)

Indexes:
	- idx_follow_following_status (following_id, status): 팔로워 목록·받은 요청 조회용

적재 규칙:
	- 공개 계정을 팔로우하면 status = accepted, 비공개 계정이면 status = requested
	- 팔로우 요청은 POST(이미 있으면 현재 상태 그대로 응답), 언팔로우·요청 취소는 DELETE로 행 삭제
	- 받은 사람이 승인하면 status = accepted, accepted_at 기록 / 거절하면 행 삭제 (다시 요청 가능, 알림은 dedup_key로 반복 방지)
	- 팔로워 삭제: 받은 사람이 accepted 행을 삭제
	- 공개 → 비공개 전환 시 기존 accepted 유지, 비공개 → 공개 전환 시 requested를 모두 accepted로 변경
	- 팔로잉 피드와 팔로워·팔로잉 수는 accepted만 대상
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **follow_id** | BIGSERIAL | N | PK | 팔로우 식별자 | |
| **follower_id** | BIGINT | N | FK, UQ | 팔로우하는 사용자 | |
| **following_id** | BIGINT | N | FK, UQ | 팔로우 대상 | |
| **status** | VARCHAR(10) | N | | 상태 | requested / accepted |
| **accepted_at** | TIMESTAMPTZ | Y | | 승인 시각 | 공개 계정은 요청 시각과 같음 |
| **created_at** | TIMESTAMPTZ | N | | 요청 시각 | |

#### chat_room

```
테이블명: chat_room

Primary Key: room_id

Foreign Key:
	- post_id → post.post_id
	- guest_id → users.id

Unique: (post_id, guest_id)

적재 규칙 (2026-12-23 추가):
	- 나눔 글 하나에 채팅을 건 사람마다 방 하나, 글쓴이는 post.author_id라서 따로 저장하지 않음
	- 읽은 위치는 메시지 번호로 저장하고 뒤로 돌아가지 않음 (상대의 읽은 위치까지가 "읽음")
	- 메시지가 없는 방은 목록에 표시하지 않음
	- 채팅방 삭제는 행을 지우지 않고 그때의 마지막 메시지 번호만 저장, 삭제한 사람에게는 그 번호까지의 메시지를 보여 주지 않음
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **room_id** | BIGSERIAL | N | PK | 채팅방 식별자 |  |
| **post_id** | BIGINT | N | FK, UQ | 나눔 글 |  |
| **guest_id** | BIGINT | N | FK, UQ | 채팅을 건 사용자 |  |
| **author_cleared_id** | BIGINT | N |  | 글쓴이가 채팅방을 삭제할 때의 마지막 메시지 번호 | 기본값 0 |
| **guest_cleared_id** | BIGINT | N |  | 채팅을 건 사람이 채팅방을 삭제할 때의 마지막 메시지 번호 | 기본값 0 |
| **author_last_read_id** | BIGINT | N |  | 글쓴이가 읽은 마지막 메시지 번호 | 기본값 0 |
| **guest_last_read_id** | BIGINT | N |  | 채팅을 건 사람이 읽은 마지막 메시지 번호 | 기본값 0 |
| **last_message_at** | TIMESTAMPTZ | Y |  | 마지막 메시지 시각 | 목록 정렬용 |
| **created_at** | TIMESTAMPTZ | N |  | 생성 시각 |  |

#### chat_message

```
테이블명: chat_message

Primary Key: message_id

Foreign Key:
	- room_id → chat_room.room_id
	- sender_id → users.id

Indexes:
	- idx_chat_message_room (room_id, message_id): 채팅방의 최근 메시지 조회용

적재 규칙:
	- 내용과 사진 중 하나 이상
	- 삭제하면 행은 남기고 내용과 사진 경로를 비움, 사진 파일도 삭제 (신고된 사진 파일은 남김)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **message_id** | BIGSERIAL | N | PK | 메시지 식별자 |  |
| **room_id** | BIGINT | N | FK | 채팅방 |  |
| **sender_id** | BIGINT | N | FK | 보낸 사용자 |  |
| **content** | VARCHAR(500) | N |  | 내용 | 사진만 보내면 빈 글자 |
| **image_path** | VARCHAR(300) | N |  | 사진 경로 | 없으면 빈 글자 |
| **is_edited** | BOOLEAN | N |  | 수정 여부 | 기본값 FALSE |
| **is_deleted** | BOOLEAN | N |  | 삭제 여부 | 기본값 FALSE |
| **created_at** | TIMESTAMPTZ | N |  | 보낸 시각 |  |

#### chat_block

```
테이블명: chat_block

Primary Key: block_id

Foreign Key:
	- blocker_id → users.id
	- blocked_id → users.id

Unique: (blocker_id, blocked_id)

적재 규칙:
	- 채팅에만 적용, 어느 한쪽이라도 차단하면 두 사람은 모든 나눔 글에서 메시지를 보낼 수 없음
	- 해제하면 행을 삭제
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **block_id** | BIGSERIAL | N | PK | 차단 식별자 |  |
| **blocker_id** | BIGINT | N | FK, UQ | 차단한 사용자 |  |
| **blocked_id** | BIGINT | N | FK, UQ | 차단당한 사용자 |  |
| **created_at** | TIMESTAMPTZ | N |  | 차단 시각 |  |

#### chat_report

```
테이블명: chat_report

Primary Key: report_id

Foreign Key:
	- reporter_id → users.id
	- reported_id → users.id
	- room_id → chat_room.room_id
	- message_id → chat_message.message_id (NULL 허용)

Unique: (reporter_id, room_id, message_id), NULL도 같은 값으로 봄 (NULLS NOT DISTINCT, PostgreSQL 15 이상)

적재 규칙:
	- message_id가 NULL이면 상대 전체를 신고
	- 신고할 때의 내용과 사진 경로를 복사해, 나중에 고치거나 지워도 관리자가 확인
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **report_id** | BIGSERIAL | N | PK | 신고 식별자 |  |
| **reporter_id** | BIGINT | N | FK, UQ | 신고한 사용자 |  |
| **reported_id** | BIGINT | N | FK | 신고당한 사용자 |  |
| **room_id** | BIGINT | N | FK, UQ | 채팅방 |  |
| **message_id** | BIGINT | Y | FK, UQ | 신고한 메시지 | NULL이면 상대 신고 |
| **reason** | VARCHAR(10) | N |  | 신고 이유 | abuse, fraud, sexual, spam, etc |
| **detail** | VARCHAR(500) | N |  | 자세한 내용 | 선택, 없으면 빈 글자 |
| **message_content** | VARCHAR(500) | N |  | 신고할 때의 내용 |  |
| **message_image_path** | VARCHAR(300) | N |  | 신고할 때의 사진 경로 |  |
| **is_handled** | BOOLEAN | N |  | 관리자 처리 여부 | 기본값 FALSE |
| **created_at** | TIMESTAMPTZ | N |  | 신고 시각 |  |

---

## 8. 점수 데이터

```
점수 데이터는 주간 냉장고 관리 점수와 뱃지를 관리하는 영역입니다.

점수 변화는 재고 이벤트·나눔 완료·배치 감점이 발생할 때 score_event에 사유와 함께 기록하고,
같은 트랜잭션에서 weekly_score의 현재 점수를 갱신하여 홈 화면 게이지에 즉시 반영합니다.

점수 규칙과 뱃지 조건의 값은 테이블로 관리하여 Django Admin에서 조정하고,
판정 로직은 코드로 구현합니다. 초기 값은 시드 데이터로 적재합니다.
규칙 값을 바꿔도 과거 점수는 score_event에 기록된 값 그대로 유지됩니다.

v2: 감점(폐기·방치)을 없애고, 임박 소진 점수를 선입재고 소진 점수로 바꿉니다.
리포트를 없애는 대신 뱃지 획득 시 추가 점수를 주고, 주간 점수로 지역 랭킹(12장)을 보여 줍니다.
```

### 점수 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| score_rule | 점수 규칙 (가감 점수, 조건 값, 하루 상한) |
| score_event | 점수 변화 기록 |
| weekly_score | 사용자 × 주 점수 |
| badge | 뱃지 정의 |
| user_badge | 뱃지 획득 기록 |

### 점수 데이터 테이블 명세

#### score_rule

```
테이블명: score_rule

Primary Key: rule_id

Unique: code

설계 목적:
	- 점수 규칙의 값(점수, 조건, 상한)을 코드 수정 없이 조정

초기 규칙 (규칙별 점수·공식은 데이터 준비 단계에서 정하고, 테스트 후 조정):
	- expiring_used: 임박 재료(남은 일수 ≤ 3일) 소진, 남은 일수가 적을수록 가중 **(v2: 판정 기준 변경, 아래 v2 규칙)**
		· 조건: 등록 다음 날 이후 처리 + 등록 시점(created 이벤트의 days_left)에 임박이 아니었던 재고
		· 등록할 때부터 임박이었던 재고는 used_up 조건으로 판정
	- used_up: 재료 다 씀 (임박이 아닌 재료, 요리 완료로 남은 수량이 0이 된 경우 포함)
		· 조건: 등록 다음 날 이후 처리 (등록 당일 처리는 가점 없음)
	- shared_done: 나눔 완료
	- discarded: 폐기 (폐기 금액 비례 감점, 가격 미입력 재료는 기본 감점, 등록일과 관계없이 적용) **(v2: is_active = FALSE, 새로 적용하지 않음)**
	- neglected: 기한 경과 후 미확인 방치 (일 단위 감점, 재료 1건당 최대 3일) **(v2: is_active = FALSE, 새로 적용하지 않음)**
	- 공통: 하루 가점 상한 (+10점, 서비스 상수)
	- 남은 양 수정(adjusted), 보관 위치 변경·소분, 등록 취소에는 점수 없음
	- 가점 조건을 채우지 못하면 score_event를 만들지 않고, API 응답에 delta 0과 사유만 표시

v2 규칙 (기존 규칙 틀(code·params)을 재사용하고 판정 기준만 변경):
	- expiring_used → 선입재고 소진: 먼저 쓸 재료(5장 선입재고 규칙)를 다 쓰면 +3 고정 (오래된 정도로 차등 없음, 묵히기 유도 방지)
		· 조건: 등록 다음 날 이후 처리 (min_days_after_created 유지)
		· used_up(+2)과 겹치면 큰 쪽만 반영 (+3)
		· 먼저 쓸 재료 비율은 params의 use_first_ratio (기본 0.3, 데이터 마이그레이션으로 추가), Admin에서 조정
		· 요리 완료에서 여러 재료를 체크하면 재고 잠금 직후 처리 전에 먼저 쓸 재료를 한 번만 계산 (체크 순서와 무관)
		· max_days_left 등 남은 일수 조건은 v2에서 쓰지 않음
	- used_up(다 씀 +2), shared_done(나눔 +3) 유지
	- 다 씀 점수(expiring_used·used_up 규칙)는 요리 완료의 다 쓴 재료 체크(consumed 이벤트)에만 적용, 칩 끄기(turned_off)·1건 다 씀(used_up 이벤트)은 점수 없음
	- discarded, neglected → is_active = FALSE (행은 남김)
	- 하루 가점 상한 유지
	- 하루 가점 상한에는 뱃지 보너스를 넣지 않음
	- cooked(요리 완료 +2) 규칙 추가: 하루 한 번, 다 쓴 재료를 체크하지 않아도 받음 (scores/0009_badges_v2)
	- badge_bonus(뱃지 획득 보너스) 규칙 추가: 점수 값은 뱃지마다 달라 badge.bonus_points를 쓰고, 이 규칙의 points는 사용하지 않음 (is_active로 끄고 켬)
	- 챌린지: 별도 규칙 없음, "이번 주 요리한 날 N/4일" 뱃지 진행 표시로 합침 (badge 참고)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **rule_id** | BIGSERIAL | N | PK | 규칙 식별자 | |
| **code** | VARCHAR(30) | N | UQ | 규칙 코드 | 코드의 판정 로직과 연결 |
| **name** | VARCHAR(50) | N | | 규칙 이름 | 화면 표시용 (v2: expiring_used는 선입재고 소진) |
| **points** | SMALLINT | N | | 기본 점수 | 감점은 음수 |
| **params** | JSONB | N | | 조건 값 | 예: {"max_days_left": 3, "max_days": 3, "min_days_after_created": 1}, v2: expiring_used에 use_first_ratio (기본 0.3) 추가 |
| **daily_cap** | SMALLINT | Y | | 하루 상한 | |
| **is_active** | BOOLEAN | N | | 사용 여부 | v2: discarded·neglected는 FALSE |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

#### score_event

```
테이블명: score_event

Primary Key: score_event_id

Foreign Key:
	- user_id → users.id
	- rule_id → score_rule.rule_id
	- item_id → inventory_item.item_id (NULL 허용)
	- inventory_event_id → inventory_event.event_id (NULL 허용)
	- completion_id → recipe_completion.completion_id (NULL 허용)
	- post_id → post.post_id (NULL 허용)
	- reverted_score_event_id → score_event.score_event_id (NULL 허용)

그레인(1행 정의): 1 row = 점수 변화 1회

Unique:
	- (item_id, rule_id, effective_date) WHERE inventory_event_id IS NULL AND post_id IS NULL
	  — 배치 감점(neglected)은 재료 1건당 하루 1회만 (부분 유니크 인덱스, 배치 재실행 시 중복 방지) (v2: neglected 비활성으로 해당 행 없음, 제약은 유지)

Indexes:
	- idx_score_event_user_week (user_id, week_start, created_at): 주간 점수 추이·검증용

설계 목적:
	- 점수가 언제, 얼마나, 왜 바뀌었는지 기록하여 즉시 피드백("+5점 · 임박 재료 2개 소진")과 요일별 추이 그래프에 사용
	- 규칙 변경이나 재계산이 필요할 때 근거 데이터로 사용

적재 규칙:
	- 출처에 따라 연결 컬럼을 채움
		· 재고 이벤트: inventory_event_id + item_id
		· 나눔 완료: post_id + item_id(연결된 재고가 있으면)
		· 요리 완료 점수(cooked): completion_id. 요리를 취소했는데 같은 날 다른 요리가 남아 있으면 그 요리로 바꿔 연결
		· 뱃지 보너스: 출처 컬럼 없이 rule = badge_bonus, 사유에 뱃지 이름
	- week_start는 이벤트가 반영되는 주의 월요일, effective_date는 반영 날짜 (한국 시간)
	- delta는 규칙 적용 후 실제 반영된 점수 (하루 상한으로 잘린 경우 잘린 값)
	- 재고 이벤트가 reverted로 취소되면 반대 부호의 score_event를 생성하고 reverted_score_event_id로 연결,
	  week_start·effective_date는 원래 점수 이벤트의 값을 그대로 사용 (원래 주가 확정됐으면 취소 불가)
	- 행은 수정·삭제하지 않음
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **score_event_id** | BIGSERIAL | N | PK | 점수 이벤트 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **week_start** | DATE | N | | 해당 주 (월요일) | 취소는 원래 주 |
| **effective_date** | DATE | N | | 반영 날짜 | 취소는 원래 날짜 |
| **rule_id** | BIGINT | N | FK | 적용 규칙 | |
| **delta** | SMALLINT | N | | 가감 점수 | |
| **reason_text** | VARCHAR(100) | N | | 표시 사유 | 예: 임박 재료 2개 소진 (v2 예: 먼저 쓸 재료 2개 소진) |
| **item_id** | BIGINT | Y | FK | 관련 재고 | 방치 감점 추적 (v2: 방치 감점 미사용) |
| **inventory_event_id** | BIGINT | Y | FK | 출처 재고 이벤트 | |
| **completion_id** | BIGINT | Y | FK | 출처 요리 완료 | cooked 점수만 |
| **post_id** | BIGINT | Y | FK | 출처 나눔 게시글 | 아직 만들지 않음 (inventory_event의 재고로 찾음) |
| **reverted_score_event_id** | BIGINT | Y | FK | 취소 대상 점수 이벤트 | |
| **created_at** | TIMESTAMPTZ | N | | 발생 시각 | |

#### weekly_score

```
테이블명: weekly_score

Primary Key: weekly_score_id

Foreign Key: user_id → users.id

Unique: (user_id, week_start)

설계 목적:
	- 홈 화면 게이지와 프로필에 표시할 이번 주 점수를 빠르게 조회
	- 주간 확정 점수를 보존하여 연속 달성 뱃지와 주간 리포트에 사용 (v2: 주간 리포트 대신 지역 랭킹에 사용)

적재 규칙:
	- 사용자의 그 주 첫 점수 이벤트에서 생성 (base_score = 50, 활동 없는 사용자의 빈 행은 만들지 않음)
	- current_score = base_score + 그 주 score_event.delta 합계 (점수 이벤트 저장과 같은 트랜잭션에서 갱신)
	- DB에는 실제 합계를 저장하고, 화면 게이지는 0~100으로 잘라서 표시 (100 초과 시 "만점 달성" 표시)
	- 매주 월요일 00:00 배치에서 지난주 행을 확정 (is_finalized = TRUE, final_score 기록)
	- 월요일 00:00~05:00에는 점수 이벤트를 만들지 않고, 확정된 주에는 새 점수 이벤트가 들어오지 않음 (점수 기록 함수에서 확인)
	- 이벤트 합계와 current_score의 일치 여부는 검증용 View로 확인
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **weekly_score_id** | BIGSERIAL | N | PK | 주간 점수 식별자 | |
| **user_id** | BIGINT | N | FK, UQ | 사용자 | |
| **week_start** | DATE | N | UQ | 주 시작일 (월요일) | |
| **base_score** | SMALLINT | N | | 기본 점수 | 기본값 50 |
| **current_score** | INT | N | | 현재 점수 | |
| **is_finalized** | BOOLEAN | N | | 확정 여부 | 기본값 FALSE |
| **final_score** | INT | Y | | 확정 점수 | |
| **finalized_at** | TIMESTAMPTZ | Y | | 확정 시각 | |
| **updated_at** | TIMESTAMPTZ | N | | 수정 시각 | |

#### badge

```
테이블명: badge

Primary Key: badge_id

Unique: code

초기 뱃지 (시드 데이터, 조건은 기능 명세 SCR-03):
	- recipe: weekly_cooked_days(+3), weekly_use_first(+5), use_many_at_once, use_first_at_once
	- feature: first_capture, first_cook, first_shopping, first_brag, first_recipe_post, first_share
	- achievement: cook_10, cook_30, cook_50, use_first_10, use_first_50, share_5, streak_80_3weeks(+5)

적재 규칙:
	- 데이터 마이그레이션(scores/0007_seed_badges, 0009_badges_v2)으로 추가, 조건 값과 보너스는 Admin에서 조정
	- v1의 weekly_zero_waste, weekly_all_expiring_used는 기한·폐기 기준이라 만들지 않음 (코드에 넣은 적 없음)
	- 챌린지는 별도 규칙 없이 "이번 주 요리한 날 N/4일" 뱃지의 진행 표시로 합침 (진행 값은 저장하지 않고 recipe_completion에서 계산)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **badge_id** | BIGSERIAL | N | PK | 뱃지 식별자 | |
| **code** | VARCHAR(30) | N | UQ | 뱃지 코드 | 코드의 판정 로직과 연결 |
| **name** | VARCHAR(50) | N | | 뱃지 이름 | |
| **description** | VARCHAR(200) | N | | 획득 조건 설명 | |
| **icon** | VARCHAR(100) | N | | 그림 키 | 기본값 '', 그림은 BadgeIcon.vue |
| **category** | VARCHAR(15) | N | | 종류 | recipe / feature / achievement |
| **badge_type** | VARCHAR(10) | N | | 받는 방식 | weekly / streak / first |
| **params** | JSONB | N | | 조건 값 | {"days": 4} / {"count": 3} / {"min_score": 80, "weeks": 3} |
| **bonus_points** | SMALLINT | N | | 받을 때 주는 점수 | 기본값 3 |
| **sort_order** | SMALLINT | N | | 화면 표시 순서 | 기본값 0 |
| **is_active** | BOOLEAN | N | | 사용 여부 | 기본값 TRUE |

#### user_badge

```
테이블명: user_badge

Primary Key: user_badge_id

Foreign Key:
	- user_id → users.id
	- badge_id → badge.badge_id

Unique:
	- (user_id, badge_id, week_start) — 주간·연속 뱃지는 주마다 다시 획득 가능
	- (user_id, badge_id) WHERE week_start IS NULL — 첫 달성 뱃지는 1회만 (부분 유니크 인덱스)

적재 규칙:
	- 모든 뱃지는 조건을 채운 순간 생성 (캡처 저장·요리 완료·장보기 체크·피드 글 작성·나눔 거래 완료 직후 판정, 월요일 00:00~05:00 제외)
	- 레시피 뱃지는 받게 한 요리를 completion_id에 연결 (그 요리로 자랑 글을 쓸 때 태그로 미리 골라 둠)
	- 글에 붙인 태그는 feed_badge(feed_detail ↔ user_badge)에 저장, 받은 기록을 지우면(회수) 함께 삭제
	- 프로필에는 users.equipped_badges로 고른 업적 뱃지만 표시, 비공개 계정은 승인된 팔로워와 본인에게만 표시
	- 획득 시 notification(badge_earned) 생성
	- 같은 트랜잭션에서 뱃지 보너스 점수(score_event, rule = badge_bonus)를 함께 반영
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **user_badge_id** | BIGSERIAL | N | PK | 획득 식별자 | |
| **user_id** | BIGINT | N | FK, UQ | 사용자 | |
| **badge_id** | BIGINT | N | FK, UQ | 뱃지 | |
| **week_start** | DATE | Y | UQ | 획득 주 | 한 번만 받는 뱃지는 NULL |
| **completion_id** | BIGINT | Y | FK | 받게 한 요리 완료 | 레시피 뱃지만 |
| **earned_at** | TIMESTAMPTZ | N | | 획득 시각 | |

---

## 9. 알림 데이터

```
알림 데이터는 서비스 내 알림을 저장하는 영역입니다.

알림은 프론트엔드가 페이지 이동 시와 30초마다 안 읽은 개수를 조회하는
폴링 방식으로 전달합니다. 나눔 1:1 채팅도 폴링으로 동작하고, 실시간 전달(웹소켓)은 확장 범위로 둡니다.

내 행동에 대한 즉시 피드백(점수 변화 등)은 알림이 아니라 해당 API 응답으로 전달하며,
접속 시 표시하는 "오늘의 냉장고" 카드도 알림이 아닌 recommendation_request(trigger = welcome)로 관리합니다.
(v2: 오늘의 냉장고 카드 제외)
```

### 알림 데이터 테이블 목록

| 테이블명 | 설명 |
| :--- | --- |
| notification | 서비스 내 알림 |

### 알림 데이터 테이블 명세

#### notification

```
테이블명: notification

Primary Key: notification_id

Foreign Key:
	- recipient_id → users.id
	- actor_id → users.id (NULL 허용)

Unique: dedup_key (NULL 허용)

Indexes:
	- idx_notification_recipient (recipient_id, is_read, created_at): 안 읽은 개수·목록 조회용

설계 목적:
	- 재고·커뮤니티·점수 알림을 하나의 테이블로 관리하고, 클릭 시 이동할 대상을 함께 저장

적재 규칙:
	- notif_type
		· 커뮤니티: comment, reply, reaction, follow(공개 계정 팔로우), follow_request(비공개 계정 팔로우 요청),
		  follow_accepted(내 요청 승인), trade_status, chat_message(방마다 안 읽은 알림 하나, 구분 값은 message_id)
		· 점수: badge_earned
		· 레시피: recipe_shared(팔로워·팔로잉에게 레시피 보내기)
	- 커뮤니티 알림은 dedup_key = {notif_type}:{actor_id}:{recipient_id}:{target_id}:{구분 값}으로 같은 사람 × 같은 대상 × 같은 종류는 1회만 생성
	  (거래 상태 알림은 여러 사람이 받으므로 recipient_id 포함, 구분 값은 댓글·답글이면 comment_id, 거래 상태면 trade_status, 그 외는 빈 값)
	- 배치 알림은 dedup_key = {notif_type}:{recipient_id}:{대상 id}:{날짜}로 배치 재실행 시 중복 방지
	- 자기 자신의 행동에는 알림을 만들지 않음
	- 사용자가 지운 알림은 행을 남기고 is_deleted = TRUE로 숨김 (행을 지우면 dedup_key가 사라져 같은 알림이 다시 생김)
	  안 읽은 알림을 지우면 is_read도 TRUE (채팅은 안 읽은 알림이 있으면 새 알림을 만들지 않으므로)
	- 알림 목록에는 지우지 않은 최근 30일만 표시 (탈퇴한 사용자가 보낸 알림만 탈퇴할 때 삭제)
	- 알림 종류별 끄기 설정, "○○님 외 N명" 묶음 표시는 확장 범위
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **notification_id** | BIGSERIAL | N | PK | 알림 식별자 | |
| **recipient_id** | BIGINT | N | FK | 받는 사용자 | |
| **notif_type** | VARCHAR(20) | N | | 알림 종류 | 적재 규칙 참고 |
| **actor_id** | BIGINT | Y | FK | 행동한 사용자 | 시스템 알림은 NULL |
| **target_type** | VARCHAR(20) | Y | | 이동 대상 종류 | post, user, follow_request, badge, chat_room |
| **target_id** | BIGINT | Y | | 이동 대상 식별자 | |
| **message** | VARCHAR(200) | N | | 표시 문구 | |
| **dedup_key** | VARCHAR(100) | Y | UQ | 중복 방지 키 | 커뮤니티·배치 알림 |
| **is_read** | BOOLEAN | N | | 읽음 여부 | 기본값 FALSE |
| **read_at** | TIMESTAMPTZ | Y | | 읽은 시각 | |
| **is_deleted** | BOOLEAN | N | | 받은 사용자가 지웠는지 여부 | 기본값 FALSE |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |

---

## 10. 리포트 View

> v2: 리포트(RPT-01~03)는 제거하고 뱃지(8장)로 대체했습니다. v1의 vw_daily_summary·vw_weekly_report·vw_monthly_ledger·vw_ingredient_utilization 명세는
> v1 문서(../Data_Specification.md 10장)에 남기고 이 문서에서는 뺍니다. 점수 검증용 vw_weekly_score_check만 유지합니다.

```
View는 RunSQL 마이그레이션으로 만들고, Django에서는 managed = False 모델로 조회합니다.
```

### 리포트 View 목록

| View명 | 설명 | 그레인 |
| :--- | --- | --- |
| vw_weekly_score_check | 주간 점수 검증 | 사용자 × 주 |

### 리포트 View 명세

#### vw_weekly_score_check

```
설계 목적:
	- weekly_score.current_score에 캐시한 값이 score_event 합계와 일치하는지 검증

계산 기준:
	- source: weekly_score, score_event
	- event_sum = base_score + SUM(score_event.delta) (같은 사용자·week_start)
	- is_consistent = (event_sum = current_score)
```

| 컬럼명 | 설명 |
| :--- | --- |
| **user_id** | 사용자 |
| **week_start** | 주 시작일 |
| **current_score** | 캐시된 현재 점수 |
| **event_sum** | 이벤트 기준 점수 |
| **is_consistent** | 일치 여부 |

---

## 11. 테이블 관계 요약

```
region ─< users ─┬─< capture ─< capture_item ── inventory_item
                 │                                   │
                 ├─< inventory_item ─< inventory_event ─────────┐
                 │        │  └─(parent_item_id: 소분)          │
                 │        │                └─< score_event >─ score_rule
                 │        │                        │
                 │        │                  weekly_score
                 │        │
ingredient_group ─< ingredient ─< product_alias
       │                 └─< inventory_item
       │
recipe ─< recipe_ingredient
   │
   ├─< recipe_like >── users
   ├─< recommendation_impression >── recommendation_request ── users
   │            │
   ├─< recipe_completion ─< inventory_event (consumed)
   │            │
   └──── feed_detail ── post ─┬─ share_detail ── inventory_item
                              ├─< post_image
                              ├─< comment
                              └─< post_reaction

users ─< follow(status: requested / accepted) >─ users
users ─< user_badge >─ badge
users ─< notification

post(share) ─< chat_room ─< chat_message
chat_room ─< chat_report
users ─< chat_block >─ users

(v2) region ─< users ── weekly_score  → 지역 랭킹 (조회로 계산)
(v2) users ─< shopping_memo >─ ingredient_group  (group_id NULL 허용)

(─< : 1 대 N 관계)
```

- **재료 매칭 경로**: inventory_item → ingredient → ingredient_group ← recipe_ingredient
- **자동 추천 경로**: inventory_item(먼저 쓸 재료·보유) → ingredient_group 겹침 점수(recipe_ingredient) → recommendation_request(candidates) → recommendation_impression
- **요청 문장 추천 경로**: query_text 임베딩 ↔ recipe.embedding 유사도 + 재료 겹침 점수 → recommendation_request(query_text, candidates) → recommendation_impression
- **요리 완료 경로**: recipe_completion(request_key) → (다 쓴 재료 체크) → 그룹별 첫 inventory_item 1건(is_frozen FALSE 먼저 → purchase_date 순, 행 잠금) → inventory_event(consumed) → status = used_up
- **칩 처리 경로 (v2)**: 칩 메뉴 → inventory_item(그룹의 active 건 전부 / 첫 1건(얼리지 않은 건 먼저), 행 잠금) → inventory_event(turned_off / used_up) → 되돌리기 시 inventory_event(reverted)
- **얼림 표시 경로 (v2)**: 칩 메뉴 → inventory_item(그룹의 active 건 전부, 행 잠금).is_frozen (이벤트 없음)
- **선입 표시 경로 (v2)**: inventory_item(active) → ingredient → ingredient_group(칩) → MIN(purchase_date) + 건 수
- **등록 취소 경로**: inventory_event(created) → inventory_event(reverted) → inventory_item(status = cancelled)
- **점수 경로**: inventory_event(consumed) / share_detail(done) → score_event(score_rule 적용) → weekly_score → user_badge
- **지역 랭킹 경로 (v2)**: weekly_score(week_start) → users(region_code, is_public = TRUE) → 시·군·구별 순위 (조회로 계산)
- **나눔 경로**: inventory_item → share_detail(item_id) → done → inventory_event(shared)
- **피드 연결 경로**: recipe_completion → feed_detail(brag) / recipe(source = user) → feed_detail(recipe)
- **공개 범위 경로**: post(feed) → users.is_public → follow(status = accepted)
- **인식 평가 경로**: capture_item의 predicted_* ↔ confirmed_* 비교
- **추천 평가 경로**: recommendation_request(candidates, status, query_text) + recommendation_impression(is_clicked) + recipe_completion
- **장보기 메모 경로 (v2)**: recipe_completion(다 쓴 재료) / 추천 "하나만 더 있으면"(부족 재료) / 직접 입력 → shopping_memo (같은 재료가 미완료로 있으면 추가하지 않음)

---

## 12. v2 신규 데이터

```
v2에서 새로 생긴 기능(지역 랭킹, 장보기 메모)의 데이터 기준입니다.
지역 랭킹은 기존 테이블 조회로 계산하고, 장보기 메모는 shopping_memo 테이블로 관리합니다.
```

### 지역 랭킹

```
설계 목적:
	- 회원 활동 지역(시·군·구) 기준 주간 점수 순위 제공
	  (v1 확장 기능 '동네 랭킹·친구 점수 비교'를 지역 기준으로 당겨옴)

계산 기준:
	- source: weekly_score, users, region
	- 같은 users.region_code의 회원을 weekly_score.current_score(확정 주는 final_score) 순으로 정렬
	- region_code가 NULL인 회원, 비공개 계정(users.is_public = FALSE), 탈퇴 회원(is_active = FALSE)은 제외
	- 활동이 없어 weekly_score 행이 없는 회원은 순위에 나오지 않음
	- 동점은 같은 순위이고 다음 순위는 건너뜀 (SQL의 RANK), 이번 주와 지난주만 조회

저장 방식:
	- 새 테이블이나 View 없이 API에서 조회로 계산 (scores/ranking_services.py)
```

| 컬럼명 | 설명 |
| :--- | --- |
| **region_code** | 시·군·구 |
| **week_start** | 주 시작일 (월요일) |
| **user_id** | 사용자 |
| **score** | 주간 점수 (current_score 또는 final_score) |
| **rank** | 지역 내 순위 |

### 장보기 메모 (REC-08)

#### shopping_memo

```
테이블명: shopping_memo

Primary Key: memo_id

Foreign Key:
	- user_id → users.id
	- group_id → ingredient_group.group_id (NULL 허용)

그레인(1행 정의): 1 row = 사용자 1명의 장보기 메모 항목 1개

설계 목적:
	- 다 쓴 재료와 "하나만 더 있으면"의 부족 재료를 다음 장보기 목록으로 모음 (와이어프레임 v2)

적재 규칙:
	- 재료 그룹에 연결(선택)하고, 목록에 없는 재료는 group_id를 NULL로 두고 name에 직접 입력
	- 추가 경로: 요리 완료 결과와 추천 "하나만 더 있으면"의 버튼, 장보기 화면의 검색·직접 입력·최근에 다 쓴 재료 (자동 추가 없음)
	- 살 것(is_done = FALSE)에는 같은 사용자 × 같은 이름이 하나만 (부분 유니크 제약 uq_shopping_memo_todo_name)
	  직접 입력한 이름이 재료 그룹 이름과 같으면 그 그룹에 연결하므로, 이름 하나로 두 경우를 함께 막음
	- 완료(is_done = TRUE)와 삭제 가능
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **memo_id** | BIGSERIAL | N | PK | 메모 항목 식별자 | |
| **user_id** | BIGINT | N | FK | 사용자 | |
| **group_id** | BIGINT | Y | FK | 재료 그룹 (칩 단위) | 직접 입력한 재료는 NULL |
| **name** | VARCHAR(50) | N | | 재료 이름 | 그룹 연결 시 그룹명, 아니면 직접 입력한 이름 |
| **is_done** | BOOLEAN | N | | 완료(구매) 여부 | 기본값 FALSE |
| **done_at** | TIMESTAMPTZ | Y | | 산 것으로 표시한 시각 | 살 것이면 NULL |
| **created_at** | TIMESTAMPTZ | N | | 추가 시각 | |

---

## 부록. 확장 시 추가 테이블

```
아래 테이블은 MVP 범위에서 제외하고, 확장 기능을 구현할 때 추가합니다.
소진 플래너, 부족 재료 안내, 단위 변환은 이미 설계한 내용을 보존하고,
나머지는 추가 방향만 기록합니다.
```

### A. 소진 플래너

#### meal_plan

```
테이블명: meal_plan

Primary Key: plan_id

Foreign Key: user_id → users.id

Unique: (user_id, week_start_date, version)

설계 목적:
	- 사용자별 주간 소진 계획의 기준 기간과 기대 효과를 저장
	- 계획 생성 방식(strategy)을 기록하여 탐욕 알고리즘과 최적화 모델의 성과를 비교

적재 규칙:
	- week_start_date는 계획 주의 월요일
	- 새 재료 등록 등으로 계획을 다시 생성하면 version을 증가시키고 이전 계획은 status = replaced로 변경
	- target_value: 계획 기간 내 소비기한이 도래하는 재고의 남은 가치 합계 (계획 생성 시점 스냅샷)
	- planned_saved_value: 계획의 레시피를 모두 완료할 경우 소진되는 임박 재고 가치 합계
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **plan_id** | BIGSERIAL | N | PK | 계획 식별자 | |
| **user_id** | BIGINT | N | FK, UQ | 사용자 | |
| **week_start_date** | DATE | N | UQ | 계획 시작일 (월요일) | |
| **version** | SMALLINT | N | UQ | 계획 버전 | 재생성 시 증가 |
| **strategy** | VARCHAR(20) | N | | 계획 생성 방식 | greedy_v1 / ilp_v1 등 |
| **target_value** | INT | N | | 기간 내 임박 재고 가치 (원) | 생성 시점 스냅샷 |
| **planned_saved_value** | INT | N | | 계획상 소진 예정 가치 (원) | 생성 시점 스냅샷 |
| **status** | VARCHAR(10) | N | | 계획 상태 | active / replaced / closed |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |

#### meal_plan_item

```
테이블명: meal_plan_item

Primary Key: plan_item_id

Foreign Key:
	- plan_id → meal_plan.plan_id
	- recipe_id → recipe.recipe_id

그레인(1행 정의): 1 row = 계획에 포함된 레시피 1개

적재 규칙:
	- target_items에는 이 레시피로 소진될 재고(item_id)와 예상 소진 수량·가치를 JSONB 배열로 저장
	- 사용자가 레시피를 교체하면 기존 행은 status = swapped로 남기고 새 행을 추가
	- 완료 시 recipe_completion에 plan_item_id 컬럼을 추가하여 연결하고 status = done으로 변경
	- 예정일이 지나도 완료되지 않으면 status = skipped (주간 배치에서 갱신)
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **plan_item_id** | BIGSERIAL | N | PK | 계획 항목 식별자 | |
| **plan_id** | BIGINT | N | FK | 계획 | |
| **recipe_id** | BIGINT | N | FK | 레시피 | |
| **planned_date** | DATE | N | | 예정일 | |
| **sequence** | SMALLINT | N | | 계획 내 순서 | |
| **planned_value** | INT | N | | 이 레시피로 소진할 예정 가치 (원) | |
| **target_items** | JSONB | N | | 소진 대상 재고 목록 | [{item_id, quantity, value}] |
| **status** | VARCHAR(10) | N | | 항목 상태 | planned / done / skipped / swapped |
| **created_at** | TIMESTAMPTZ | N | | 생성 시각 | |

#### vw_plan_performance

```
계산 기준:
	- source: meal_plan, meal_plan_item, recipe_completion, inventory_event
	- done_rate = 완료 항목 수 / 계획 항목 수 (swapped 제외)
	- actual_saved_value = 계획 기간 내 target 재고의 consumed 이벤트 value_delta 합계
	- achieved_rate = actual_saved_value / planned_saved_value
```

| 컬럼명 | 설명 |
| :--- | --- |
| **plan_id** | 계획 |
| **user_id** | 사용자 |
| **strategy** | 계획 방식 |
| **target_value** | 기간 내 임박 재고 가치 |
| **planned_saved_value** | 계획상 소진 예정 가치 |
| **actual_saved_value** | 실제 소진 가치 |
| **done_rate** | 계획 이행률 |
| **achieved_rate** | 계획 대비 소진 달성률 |

### B. 부족 재료 안내

#### vw_restock_candidates

```
후보 산출 기준 (reason):
	- plan_needed: 활성 소진 계획의 레시피에 필요하지만 active 재고가 없는 재료 그룹
	- regular_out: 최근 90일 2회 이상 구매하고 utilization_rate ≥ 0.8인 재료 중,
	  active 재고가 없거나 남은 비율이 30% 미만인 재료
	- regular_due: 위 조건의 재료 중 마지막 구매일 + avg_days_to_use_up이 조회 기간 내에 도래하는 재료
	- buy_less: waste_rate ≥ 0.3인 재료 (소용량 구매 권장 표시용)

조회 기간:
	- API 파라미터로 7일(주간) 또는 30일(월간)을 받아 regular_due 판단에 사용
```

| 컬럼명 | 설명 |
| :--- | --- |
| **user_id** | 사용자 |
| **ingredient_id** | 표준 재료 (plan_needed는 그룹의 대표 재료) |
| **group_id** | 재료 그룹 |
| **reason** | 후보 사유 (plan_needed / regular_out / regular_due / buy_less) |
| **expected_date** | 소진 예상일 (regular_due) |
| **related_plan_item_id** | 관련 계획 항목 (plan_needed) |

### C. 레시피 분량 자동 제안

#### unit_conversion

```
테이블명: unit_conversion

Primary Key: conversion_id

Foreign Key: ingredient_id → ingredient.ingredient_id (NULL 허용)

Unique: (from_unit, ingredient_id)

설계 목적:
	- 레시피 분량 텍스트(컵, 큰술, 작은술, 개 등)를 표준 단위로 변환하여
	  완료 확인 화면의 사용량 기본값을 자동 제안

적재 규칙:
	- recipe_ingredient에 amount(NUMERIC), unit 컬럼을 추가하고 LLM으로 분량 텍스트를 일괄 파싱
	- ingredient_id가 NULL이면 모든 재료에 적용되는 공통 변환 (예: 1컵 = 200ml, 1큰술 = 15ml)
	- 재료별 변환이 있으면 공통 변환보다 우선 적용
	- "약간", "적당량" 등 수량화할 수 없는 표기는 변환 대상에서 제외
```

| 컬럼명 | 타입 | NULL | Key | 설명 | 비고 |
| :--- | --- | --- | --- | --- | --- |
| **conversion_id** | BIGSERIAL | N | PK | 변환 식별자 | |
| **from_unit** | VARCHAR(10) | N | UQ | 원본 단위 | 컵, 큰술, 작은술, 개 등 |
| **ingredient_id** | BIGINT | Y | UQ, FK | 적용 재료 | NULL이면 공통 변환 |
| **to_unit** | VARCHAR(5) | N | | 표준 단위 | 개 / g / ml |
| **factor** | NUMERIC(10,2) | N | | 변환 계수 | 1 from_unit = factor to_unit |

### D. 기타 확장 (추가 방향만 기록)

| 기능 | 추가 내용 |
| :--- | --- |
| 대화형 챗봇 | chat_session(user, 시작 시각, 요약), chat_message(session, role, content, 추천 request_id 연결) 테이블 추가, 한 문장 요청 추천의 검색 구조 재사용 |
| 레시피 포크 | recipe.parent_recipe_id(NULL 허용 FK) 추가, 상세 화면에 원본 레시피 표시 |
| 사용자 레시피 추천 포함 | 좋아요·완료 수 기준을 정해 recipe.is_recommendable = TRUE로 전환 후 임베딩 |
| 실시간 채팅·알림 | Django Channels + Redis 기반 웹소켓 도입, 나눔 채팅과 알림 전달을 폴링에서 웹소켓으로 전환 |
| 보관·손질 Q&A 게시판 | post.board에 qna 추가, qna_detail(채택 답변 등) 테이블, 전문가 뱃지 |
| 동네 랭킹 | users.region_code × weekly_score 집계 View (v2: 지역 랭킹으로 본 범위에 포함, 12장 참고) |
| 알림 설정·묶음 표시 | notification_setting(user × notif_type) 테이블, 반응 알림 묶음 처리 |
| 클라우드 배포 | 이미지 경로는 default_storage 기준이므로 django-storages(S3 호환) 설정만 교체, 배포 DB의 pgvector·pg_trgm 지원 확인 |
| 개인화 랭킹 모델 | recommendation_impression.features + 클릭·완료 라벨로 CatBoost 학습 |