# AI 기반 냉장고 관리·레시피 추천 서비스

> 처치곤란 냉장고 속 재료들의 활용방안 추천 서비스

결제내역 캡처 한 장으로 식재료를 등록하고, 먼저 쓰면 좋은 재료로 만들 수 있는 레시피를 추천하는 1인 가구용 웹 서비스입니다.

- **개발 기간**: 2026-11-25 ~ 2026-12 (기획부터 구현까지)
- **개발 인원**: 2명
- **기술 스택**: Vue 3 · Bootstrap 5.3 · Django 5.2 + DRF · PostgreSQL 16 + pgvector · 비전/텍스트 LLM · 임베딩

---

## 목차

1. [서비스 소개](#1-서비스-소개)
2. [팀원과 업무 분담](#2-팀원과-업무-분담)
3. [목표 서비스와 실제 구현 정도](#3-목표-서비스와-실제-구현-정도)
4. [실행 화면](#4-실행-화면)
5. [시스템 구조](#5-시스템-구조)
6. [데이터베이스 모델링 (ERD)](#6-데이터베이스-모델링-erd)
7. [핵심 기능](#7-핵심-기능)
8. [추천 알고리즘](#8-추천-알고리즘)
9. [생성형 AI를 활용한 부분](#9-생성형-ai를-활용한-부분)
10. [API 설계](#10-api-설계)
11. [데이터](#11-데이터)
12. [실행 방법](#12-실행-방법)
13. [협업 방식](#13-협업-방식)
14. [배운 점과 어려웠던 점](#14-배운-점과-어려웠던-점)
15. [한계와 다음 계획](#15-한계와-다음-계획)
16. [문서](#16-문서)

---

## 1. 서비스 소개

### 해결하려는 문제

- 구매처와 구매 시점이 흩어져 있어 냉장고에 무엇이 있는지, 무엇을 먼저 써야 하는지 기억하기 어렵습니다.
- 재료가 있어도 무엇을 만들지 매번 따로 찾아야 합니다.
- 기존 냉장고 앱은 재료를 하나씩 입력하고 사용량을 차감해야 해서 오래 쓰기 어렵습니다.

### 핵심 흐름

```mermaid
flowchart LR
    A[결제내역 캡처] --> B[비전 LLM 인식]
    B --> C[사용자 확인]
    C --> D[내 재료 칩]
    D --> E[레시피 추천]
    E --> F[요리 완료<br/>다 쓴 재료 체크]
    F --> G[점수·뱃지·랭킹]
    F --> H[장보기 메모]
    F --> I[피드에 자랑]
    H --> A
```

### 소비기한과 수량을 다루지 않는 이유

처음에는 소비기한, 수량, 가격까지 관리하는 v1을 만들었지만, 개발 중에 범위를 줄여 v2로 바꿨습니다.

- **소비기한**: 결제내역에는 소비기한이 없어 추정해야 하는데, 추정한 날짜는 실제 재료 상태와 다를 수 있고 그 날짜를 믿고 먹었을 때의 책임도 생깁니다.
- **수량**: 요리할 때마다 사용량을 입력해야 해서 번거롭고, 한 번만 건너뛰어도 실제 냉장고와 달라집니다.

그래서 v2는 **넣은 날짜와 있음/없음만** 관리하고, 요리를 마치면 다 쓴 재료만 체크합니다. v1 코드는 `v1-final` 태그에 남아 있습니다.

---

## 2. 팀원과 업무 분담

한 사람이 맡은 기능을 모델 → API → 화면까지 끝까지 만드는 **기능 단위 분담**을 했습니다. 두 사람의 코드가 만나는 곳은 공통 함수의 이름과 형식을 먼저 정해 연결했습니다.

| 영역 | 이종윤 ([@LDomeenik](https://github.com/LDomeenik)) | 김대영 ([@dang0321](https://github.com/dang0321)) |
| :--- | --- | --- |
| 공통 | 개발 환경, 프론트 공통 기반(레이아웃·라우터·공통 컴포넌트) | 이미지 업로드 API, 전체 화면 디자인과 모바일 대응 |
| 회원 | 가입 이메일 인증, 구글·카카오·네이버 로그인, 비밀번호 찾기 | 회원가입·로그인(JWT), 프로필 수정, 비밀번호 변경, 탈퇴 |
| 재료 | 캡처 인식·확인·저장, 내 재료 칩, 칩 메뉴·되돌리기, 얼림 표시, 먼저 쓸 재료 계산 | 재료 그룹 365개 기준 데이터, 재료 검색 API |
| 레시피 | 요리 완료와 취소, 장보기 메모, 레시피 공유하기 | 공공 레시피 수집·재료 분리·임베딩, 목록·검색·상세, 좋아요·즐겨찾기 |
| 추천 | 추천에 쓰는 보유·먼저 쓸 재료 함수, 고른 재료로 추천 | 자동 추천, 한 문장 요청 추천 |
| 점수 | 점수 규칙·기록, 점수 게이지, 뱃지(도감·프로필 뱃지), 지역 랭킹 | |
| 커뮤니티 | 글의 뱃지 태그 | 피드, 레시피 공유, 댓글, 좋아요, 팔로우, 나눔 게시판, 1:1 채팅 |
| 알림 | 상단 알림 펼쳐 보기, 알림 삭제 | 알림 생성, 목록, 읽음 처리 |

---

## 3. 목표 서비스와 실제 구현 정도

| 목표 | 구현 | 상태 |
| :--- | --- | :---: |
| 입력 부담 줄이기 | 결제내역 캡처 인식, 재료 검색으로 직접 넣기 | ✅ |
| 먼저 쓸 재료 알려 주기 | 넣은 날짜 + 재료별 보관 기준 일수로 계산, 얼린 재료 구분 | ✅ |
| 다음에 만들 요리 추천 | 내 재료 기반 자동 추천, 한 문장 요청 추천, 고른 재료로 추천, 추천 이유와 대체 재료 | ✅ |
| 결과를 바로 확인 | 요리 완료 점수, 요일별 점수, 뱃지 17종, 지역 랭킹 | ✅ |
| 쉽게 시작하기 | 이메일 인증 가입, 구글·카카오·네이버 로그인, 비밀번호 찾기 | ✅ |
| 함께 이어 가기 | 피드, 레시피 공유(앱 안의 사람, 링크, 카카오톡 등), 댓글, 좋아요, 팔로우, 비공개 계정, 나눔 게시판, 1:1 채팅, 알림 | ✅ |
| 다음 장보기로 연결 | 장보기 메모, 쇼핑몰 검색 링크 | ✅ |
| 잘못 완료한 요리 취소 | 재료·점수·뱃지를 함께 되돌림, 연결한 자랑 글은 확인 후 삭제 | ✅ |
| 인식·추천 정확도 평가 | 캡처 13장으로 재료 분류 실험만 함, 정식 평가는 하지 않음 | 🔶 |
| 모바일 화면 | 휴대폰 너비(360px)까지 대응, 하단 탭 | ✅ |
| 클라우드 배포 | 로컬 실행 | ⬜ |

백엔드 자동 테스트 759개가 통과합니다. (2026-12-23)

---

## 4. 실행 화면

예시 데이터로 찍은 화면입니다. (2026-12-23)

| | |
| :---: | :---: |
| **레시피 목록 (첫 화면)** `/recipes`<br>![레시피 목록 (첫 화면)](docs/screenshots/01-recipes.jpg) | **레시피 상세** `/recipes/:id`<br>![레시피 상세](docs/screenshots/02-recipe-detail.jpg) |
| **내 재료** `/fridge`<br>![내 재료](docs/screenshots/03-fridge.jpg) | **캡처 인식 결과 확인** `/captures/:id`<br>![캡처 인식 결과 확인](docs/screenshots/04-capture-review.jpg) |
| **자동 추천** `/fridge?recommend=1`<br>![자동 추천](docs/screenshots/05-recommend-auto.jpg) | **한 문장 요청 추천** `/fridge?recommend=1`<br>![한 문장 요청 추천](docs/screenshots/06-recommend-query.jpg) |
| **요리 완료: 다 쓴 재료 고르기** `/recipes/:id/complete`<br>![요리 완료: 다 쓴 재료 고르기](docs/screenshots/07-complete.jpg) | **요리 완료: 점수와 뱃지** `/recipes/:id/complete`<br>![요리 완료: 점수와 뱃지](docs/screenshots/08-complete-result.jpg) |
| **장보기** `/fridge/shopping`<br>![장보기](docs/screenshots/09-shopping.jpg) | **마이페이지** `/mypage`<br>![마이페이지](docs/screenshots/15-mypage.jpg) |
| **피드** `/community`<br>![피드](docs/screenshots/10-community.jpg) | **게시글 상세** `/community/posts/:id`<br>![게시글 상세](docs/screenshots/11-post-detail.jpg) |
| **나눔 게시판** `/community/share`<br>![나눔 게시판](docs/screenshots/12-share.jpg) | **1:1 채팅** `/community/chats/:id`<br>![1:1 채팅](docs/screenshots/13-chat.jpg) |
| **지역 랭킹, 뱃지** `/ranking`<br>![지역 랭킹, 뱃지](docs/screenshots/14-ranking.jpg) |  |

---

## 5. 시스템 구조

```mermaid
flowchart LR
    subgraph Client
        V[Vue 3 SPA<br/>Router · Pinia · Axios]
    end
    subgraph Server
        D[Django REST Framework<br/>JWT 인증]
        B[관리 명령<br/>수집 · 임베딩 · 주간 확정]
    end
    P[(PostgreSQL 16<br/>pgvector · pg_trgm)]
    V <-->|REST API| D
    D <--> P
    B <--> P
    D --> L1[비전 LLM<br/>캡처 인식]
    D --> L2[텍스트 LLM<br/>추천 선택·이유]
    D --> L3[임베딩 API<br/>요청 문장]
    B --> F[식품안전나라<br/>레시피 DB]
```

| 구분 | 사용 기술 |
| :--- | --- |
| 프론트엔드 | Vue 3, Vue Router, Pinia, Axios, Bootstrap 5.3 (Sass 테마), Vite |
| 백엔드 | Python 3.11, Django 5.2, Django REST Framework, simplejwt, Pydantic |
| 데이터베이스 | PostgreSQL 16, pgvector(벡터 검색), pg_trgm(이름 유사도 검색) |
| AI | gemini-3.5-flash-lite(캡처 인식), claude-haiku-5-5(추천, 레시피 재료 분리), gemini-embedding-2(임베딩, 1536차원) |

백엔드는 기능 영역마다 앱을 나눴습니다: `accounts` `ingredients` `captures` `inventory` `recipes` `scores` `community` `chat` `notifications` `shopping`

---

## 6. 데이터베이스 모델링 (ERD)

테이블은 36개입니다. 한 그림에 담으면 읽기 어려워 핵심 흐름과 영역별로 나눴습니다. 영역별 그림은 회원 인증용 테이블 2개(`email_verification`, `social_account`)와 시각이나 로그 같은 일부 컬럼을 뺐고, 전체 정의는 [데이터 명세서](docs/v2/Data_Specification.md)에 있습니다.

### 핵심 흐름

```mermaid
erDiagram
    users ||--o{ capture : "업로드"
    capture ||--o{ capture_item : "인식 품목"
    capture_item |o--o{ inventory_item : "확인 후 등록"
    users ||--o{ inventory_item : "내 재료"
    ingredient_group ||--o{ ingredient : "묶음"
    ingredient ||--o{ inventory_item : "재료"
    ingredient_group |o--o{ recipe_ingredient : "재료 매칭"
    recipe ||--o{ recipe_ingredient : "구성"
    recommendation_request ||--o{ recommendation_impression : "보여 준 레시피"
    recipe ||--o{ recommendation_impression : "추천"
    recommendation_impression |o--o{ recipe_completion : "추천에서 이어짐"
    recipe ||--o{ recipe_completion : "요리 완료"
    recipe_completion |o--o{ inventory_event : "다 쓴 재료"
    inventory_item ||--o{ inventory_event : "이력"
    inventory_event |o--o{ score_event : "점수"
```

### 영역별 상세

<details>
<summary><b>재고·캡처·장보기</b></summary>

```mermaid
erDiagram
    region |o--o{ users : "region_code"
    users ||--o{ follow : "follower_id"
    users ||--o{ follow : "following_id"
    ingredient_group ||--o{ ingredient : "group_id"
    ingredient ||--o{ product_alias : "ingredient_id"
    users ||--o{ capture : "user_id"
    capture ||--o{ capture_item : "capture_id"
    ingredient |o--o{ capture_item : "predicted_ingredient_id"
    ingredient |o--o{ capture_item : "confirmed_ingredient_id"
    users ||--o{ inventory_item : "user_id"
    ingredient ||--o{ inventory_item : "ingredient_id"
    capture_item |o--o{ inventory_item : "capture_item_id"
    inventory_item ||--o{ inventory_event : "item_id"
    recipe_completion |o--o{ inventory_event : "completion_id"
    inventory_event |o--o{ inventory_event : "reverted_event_id"
    users ||--o{ shopping_memo : "user_id"
    ingredient_group |o--o{ shopping_memo : "group_id"
    users {
        bigint id PK
        boolean is_active
        varchar email UK
        varchar nickname UK
        varchar profile_image_path
        varchar bio
        int household_size
        jsonb preferred_cuisines
        varchar region_code FK
        boolean is_public
        jsonb equipped_badges
    }
    region {
        varchar region_code PK
        varchar sido_name
        varchar sigungu_name
        boolean is_active
    }
    follow {
        bigint follow_id PK
        bigint follower_id FK
        bigint following_id FK
        varchar status
        timestamptz accepted_at
    }
    ingredient_group {
        bigint group_id PK
        varchar group_name UK
        varchar category
        int keep_days
    }
    ingredient {
        bigint ingredient_id PK
        bigint group_id FK
        varchar ingredient_name UK
    }
    product_alias {
        bigint alias_id PK
        varchar alias_text UK
        bigint ingredient_id FK
        varchar source
        int confirmed_count
    }
    capture {
        bigint capture_id PK
        bigint user_id FK
        varchar image_path
        varchar image_hash
        date purchase_date
        varchar status
        varchar llm_model
        timestamptz confirmed_at
    }
    capture_item {
        bigint capture_item_id PK
        bigint capture_id FK
        varchar raw_product_name
        bigint predicted_ingredient_id FK
        boolean predicted_is_food
        boolean predicted_is_frozen
        bigint confirmed_ingredient_id FK
        boolean is_excluded
    }
    inventory_item {
        bigint item_id PK
        bigint user_id FK
        bigint ingredient_id FK
        bigint capture_item_id FK
        date purchase_date
        boolean is_frozen
        varchar status
    }
    inventory_event {
        bigint event_id PK
        bigint item_id FK
        bigint completion_id FK
        bigint reverted_event_id FK
        varchar event_type
        date effective_date
    }
    shopping_memo {
        bigint memo_id PK
        bigint user_id FK
        bigint group_id FK
        varchar name
        boolean is_done
        timestamptz done_at
    }
```

</details>

<details>
<summary><b>레시피·추천</b></summary>

```mermaid
erDiagram
    users |o--o{ recipe : "author_id"
    recipe ||--o{ recipe_ingredient : "recipe_id"
    ingredient_group |o--o{ recipe_ingredient : "group_id"
    recipe ||--o{ recipe_like : "recipe_id"
    users ||--o{ recipe_like : "user_id"
    users ||--o{ recipe_completion : "user_id"
    recipe ||--o{ recipe_completion : "recipe_id"
    recommendation_impression |o--o{ recipe_completion : "impression_id"
    users ||--o{ recommendation_request : "user_id"
    recommendation_request |o--o{ recommendation_request : "cached_from_id"
    recommendation_request ||--o{ recommendation_impression : "request_id"
    users ||--o{ recommendation_impression : "user_id"
    recipe ||--o{ recommendation_impression : "recipe_id"
    recipe {
        bigint recipe_id PK
        varchar source
        varchar source_recipe_id
        bigint author_id FK
        varchar recipe_name
        varchar dish_type
        jsonb steps
        varchar image_url
        boolean is_recommendable
        boolean is_active
        vector embedding
    }
    recipe_ingredient {
        bigint recipe_ingredient_id PK
        bigint recipe_id FK
        bigint group_id FK
        varchar section
        varchar ingredient_name
        varchar amount_text
        boolean is_seasoning
        boolean is_optional
        varchar match_source
    }
    recipe_like {
        bigint like_id PK
        bigint recipe_id FK
        bigint user_id FK
    }
    recipe_completion {
        bigint completion_id PK
        bigint user_id FK
        bigint recipe_id FK
        uuid request_key UK
        int use_first_used_cnt
        bigint impression_id FK
        timestamptz cancelled_at
    }
    recommendation_request {
        uuid request_id PK
        bigint user_id FK
        varchar trigger
        varchar meal_slot
        varchar query_text
        jsonb input_snapshot
        jsonb candidates
        varchar llm_model
        varchar status
    }
    recommendation_impression {
        bigint impression_id PK
        uuid request_id FK
        bigint user_id FK
        bigint recipe_id FK
        int rank
        text reason
        jsonb used_items
        jsonb features
        boolean is_clicked
    }
```

</details>

<details>
<summary><b>점수·뱃지</b></summary>

```mermaid
erDiagram
    users ||--o{ score_event : "user_id"
    score_rule ||--o{ score_event : "rule_id"
    inventory_item |o--o{ score_event : "item_id"
    inventory_event |o--o{ score_event : "inventory_event_id"
    score_event |o--o{ score_event : "reverted_score_event_id"
    users ||--o{ weekly_score : "user_id"
    users ||--o{ user_badge : "user_id"
    badge ||--o{ user_badge : "badge_id"
    recipe_completion |o--o{ score_event : "completion_id"
    recipe_completion |o--o{ user_badge : "completion_id"
    score_rule {
        bigint rule_id PK
        varchar code UK
        varchar name
        int points
        jsonb params
        boolean is_active
    }
    score_event {
        bigint score_event_id PK
        bigint user_id FK
        bigint rule_id FK
        bigint item_id FK
        bigint inventory_event_id FK
        bigint completion_id FK
        date week_start
        date effective_date
        int delta
        varchar reason_text
    }
    weekly_score {
        bigint weekly_score_id PK
        bigint user_id FK
        date week_start
        int base_score
        int current_score
        boolean is_finalized
        int final_score
    }
    badge {
        bigint badge_id PK
        varchar code UK
        varchar name
        varchar description
        varchar category
        varchar badge_type
        jsonb params
        int bonus_points
        boolean is_active
    }
    user_badge {
        bigint user_badge_id PK
        bigint user_id FK
        bigint badge_id FK
        bigint completion_id FK
        date week_start
        timestamptz earned_at
    }
```

</details>

<details>
<summary><b>커뮤니티·채팅·알림</b></summary>

```mermaid
erDiagram
    users ||--o{ post : "author_id"
    post ||--o| feed_detail : "post_id"
    recipe_completion |o--o{ feed_detail : "completion_id"
    recipe |o--o{ feed_detail : "recipe_id"
    feed_detail ||--o{ feed_badge : "post_id"
    user_badge ||--o{ feed_badge : "user_badge_id"
    post ||--o| share_detail : "post_id"
    region ||--o{ share_detail : "region_code"
    inventory_item |o--o{ share_detail : "item_id"
    post ||--o{ post_image : "post_id"
    post ||--o{ post_reaction : "post_id"
    users ||--o{ post_reaction : "user_id"
    post ||--o{ comment : "post_id"
    users ||--o{ comment : "author_id"
    comment |o--o{ comment : "parent_id"
    post ||--o{ chat_room : "post_id"
    users ||--o{ chat_room : "guest_id"
    chat_room ||--o{ chat_message : "room_id"
    users ||--o{ chat_message : "sender_id"
    users ||--o{ chat_block : "blocker_id"
    users ||--o{ chat_block : "blocked_id"
    users ||--o{ chat_report : "reporter_id"
    users ||--o{ chat_report : "reported_id"
    chat_room ||--o{ chat_report : "room_id"
    chat_message |o--o{ chat_report : "message_id"
    users ||--o{ notification : "recipient_id"
    users |o--o{ notification : "actor_id"
    post {
        bigint post_id PK
        bigint author_id FK
        varchar board
        text content
        boolean is_deleted
    }
    feed_detail {
        bigint post_id PK,FK
        varchar feed_type
        bigint completion_id FK
        bigint recipe_id FK
    }
    feed_badge {
        bigint id PK
        bigint feeddetail_id FK
        bigint userbadge_id FK
    }
    share_detail {
        bigint post_id PK,FK
        varchar title
        varchar share_type
        varchar region_code FK
        varchar trade_status
        bigint item_id FK
        timestamptz done_at
    }
    post_image {
        bigint image_id PK
        bigint post_id FK
        varchar image_path
    }
    post_reaction {
        bigint reaction_id PK
        bigint post_id FK
        bigint user_id FK
    }
    comment {
        bigint comment_id PK
        bigint post_id FK
        bigint author_id FK
        bigint parent_id FK
        varchar content
        boolean is_deleted
    }
    chat_room {
        bigint room_id PK
        bigint post_id FK
        bigint guest_id FK
        int author_last_read_id
        int guest_last_read_id
        timestamptz last_message_at
    }
    chat_message {
        bigint message_id PK
        bigint room_id FK
        bigint sender_id FK
        varchar content
        varchar image_path
        boolean is_edited
        boolean is_deleted
    }
    chat_block {
        bigint block_id PK
        bigint blocker_id FK
        bigint blocked_id FK
    }
    chat_report {
        bigint report_id PK
        bigint reporter_id FK
        bigint reported_id FK
        bigint room_id FK
        bigint message_id FK
        varchar reason
    }
    notification {
        bigint notification_id PK
        bigint recipient_id FK
        varchar notif_type
        bigint actor_id FK
        varchar target_type
        int target_id
        varchar message
        varchar dedup_key UK
        boolean is_read
        boolean is_deleted
    }
```

</details>

### 설계에서 신경 쓴 점

- **재료 그룹**: 내 재료와 레시피 재료를 같은 `ingredient_group`에 연결했습니다. "곰곰 국산콩 두부 300g"과 레시피의 "두부"가 여기서 만나 추천이 가능해집니다.
- **이벤트 기록**: 재료 상태를 바꾸면 `inventory_event`를, 점수가 바뀌면 `score_event`를 남깁니다. 언제 왜 바뀌었는지 확인할 수 있고 되돌리기도 기록으로 남습니다.
- **게시판 상세 분리**: 피드와 나눔 글은 공통 내용을 `post`에, 서로 다른 내용을 `feed_detail`·`share_detail`에 나눠 댓글과 좋아요를 함께 씁니다.
- **DB 제약으로 중복 방지**: 요리 완료 요청 키, 좋아요, 채팅방, 주간 뱃지, 장보기 메모는 유니크 제약을 걸어 동시에 두 번 눌러도 하나만 저장됩니다.

---

## 7. 핵심 기능

### 결제내역 캡처로 재료 등록

1. 캡처를 올리면 비전 LLM이 구매일과 품목을 읽고, 품목마다 식품 여부·냉동 여부·재료 그룹을 고릅니다.
2. 서버가 응답 형식과 재료 이름을 검증합니다. 목록에 없는 이름은 비워 둡니다.
3. 사용자가 확인 화면에서 고친 뒤에만 내 재료에 저장됩니다.
4. 확정한 상품명은 `product_alias`에 쌓여, 다음에 같은 상품이 나오면 LLM의 답보다 먼저 사용됩니다.

이미 저장한 이미지를 다시 올리면 해시로 찾아 전에 저장한 결과로 안내하고, 구매일과 품목이 같은 주문은 경고합니다. 이름·주소·연락처·주문번호는 출력하지 않도록 프롬프트에 정했고, 원본 이미지는 확정 7일 뒤 관리 명령으로 지웁니다.

### 내 재료와 먼저 쓸 재료

- 재료를 분류별 칩으로 보여 주고, 칩에는 넣은 지 며칠째인지와 건수를 표시합니다.
- 칩을 눌러 1건만 다 씀, 전부 없음, 얼림 표시를 할 수 있고 바로 되돌릴 수 있습니다.
- 먼저 쓸 재료는 **넣은 날짜 + 재료별 보관 기준 일수**가 빠른 순으로 상위 30%를 고릅니다. 넣은 날짜만 보면 오래가는 김치가 우유보다 항상 먼저 뽑히기 때문입니다. 얼린 재료는 90일로 계산합니다.

### 요리 완료와 점수

- 다 쓴 재료만 체크하면 그 재료의 가장 오래된 1건이 빠집니다. 냉장과 냉동이 섞여 있으면 냉장부터 빠집니다.
- 먼저 쓸 재료를 다 쓰면 +3점, 그 외 재료는 +2점입니다. 등록한 날 바로 쓴 재료는 점수가 없습니다.
- 재료를 다 쓰지 않아도 요리를 완료하면 +2점을 하루 한 번 받습니다. 하루 가점은 10점까지입니다(뱃지 보너스 제외).
- 재료 처리와 점수 기록은 한 트랜잭션으로 묶고 재고 행과 점수 행을 잠가, 동시에 눌러도 어긋나지 않습니다.
- 잘못 완료한 요리는 24시간 안에(그 주가 끝나기 전까지) 취소할 수 있습니다. 재료와 점수를 되돌리고 뱃지 조건을 다시 계산하며, 연결한 자랑 글은 확인을 받은 뒤 함께 삭제합니다.
- 점수는 매주 월요일에 50점으로 새로 시작합니다. 게이지는 100점에서 멈추지만 점수는 계속 오르고, 같은 시·군·구 안에서 순위를 보여 줍니다.

### 뱃지

| 종류 | 개수 | 쓰임 |
| :--- | :---: | --- |
| 레시피 | 4개 | 요리로 받음. 그 요리를 자랑하면 글의 태그로 미리 골라 둠 |
| 기능 | 6개 | 서비스 기능을 처음 써 볼 때 받는 도감 |
| 업적 | 7개 | 꾸준히 쌓아 받음. 프로필의 닉네임 옆에 3개까지 붙임 |

- 받은 뱃지는 종류와 관계없이 피드 글에 해시태그처럼 5개까지 붙일 수 있습니다.
- 점수 보너스는 매주 받는 뱃지 3개에만 있습니다. 요리를 취소해 조건을 채우지 못하면 뱃지도 회수되고, 글에 붙인 태그에서도 사라집니다.

### 회원

- **이메일 가입**: 메일로 받은 6자리 번호를 확인해야 가입할 수 있습니다. 비밀번호 찾기도 같은 방식입니다.
- **소셜 로그인**: 구글·카카오·네이버. 처음이면 닉네임, 가구 인원, 선호 요리를 받은 뒤 가입합니다.

### 커뮤니티

- **피드**: 요리 자랑과 레시피 공유. 요리 완료 기록을 연결하면 소진한 재료 수가 함께 표시되고, 받은 뱃지를 태그로 붙일 수 있습니다.
- **레시피 보내기**: 팔로워와 팔로잉에게 보내거나 링크, 카카오톡, 이메일 등으로 공유합니다.
- **팔로우**: 비공개 계정은 요청을 승인해야 글과 점수를 볼 수 있습니다.
- **나눔 게시판**: 지역별로 남는 재료를 나누고, 거래를 마치면 연결한 재료가 내 재료에서 빠집니다.
- **1:1 채팅**: 나눔 글에서 대화하고 차단·신고할 수 있습니다. 웹소켓 대신 3초마다 새 메시지를 확인합니다.

### 장보기 메모

요리 완료 화면과 추천 카드에서 살 재료를 담고, 쇼핑몰에서 재료 이름으로 검색한 결과를 새 창으로 엽니다.

---

## 8. 추천 알고리즘

공공 레시피를 근거로 하는 **RAG(검색 증강 생성)** 방식입니다. LLM이 레시피를 지어내지 않도록, 후보는 DB 검색으로 정하고 LLM은 그 안에서만 고릅니다.

```mermaid
flowchart TD
    S[내 재료 · 먼저 쓸 재료 · 최근 요리 · 시간대] --> T{추천 방식}
    T -->|자동 추천| A[재료 겹침 검색]
    T -->|고른 재료| I[고른 재료를 쓰는 레시피 상위 20개]
    T -->|한 문장 요청| Q[요청 임베딩 + 재료 보유 비율]
    A --> C[세 묶음으로 나누고 묶음마다 후보 10개]
    Q --> D[점수 상위 후보 30개]
    C --> L[LLM이 후보에서 선택<br/>이유 · 대체 재료 작성]
    D --> L
    I --> L
    L --> V{서버 검증}
    V -->|통과| O[화면 표시]
    V -->|LLM 실패 · 유효한 선택 없음| F[검색 순서 그대로 + 기본 문구]
    F --> O
    O --> R[(요청 · 노출 · 클릭 · 요리 완료 기록)]
```

### 1단계. 먼저 쓸 재료

```
기준일 = 넣은 날짜 + 재료별 보관 기준 일수   (얼린 재료는 90일, 원래 더 길면 그 값)
먼저 쓸 재료 = 기준일이 빠른 순으로 상위 30% (올림, 최소 1개, 양념 제외)
```

경계에서 날짜가 같은 재료는 통째로 빼고, 그래서 하나도 남지 않으면 기준일이 가장 빠른 묶음을 넣습니다. 재료가 2개 이상인데 기준일이 모두 같으면 고르지 않습니다. 기준일은 순서를 정할 때만 쓰며 화면에 소비기한으로 보여 주지 않습니다.

### 2단계. 후보 검색

**자동 추천 (재료 겹침)**

- 레시피마다 보유 재료 수, 부족 재료 수, 먼저 쓸 재료 수를 셉니다. 양념과 물·육수는 세지 않습니다.
- 보유 재료가 1개 이상이고 부족 재료가 1개 이하인 레시피만 남겨 세 묶음으로 나눕니다.

| 묶음 | 조건 |
| :--- | --- |
| 먼저 쓸 재료로 만들어요 | 먼저 쓸 재료를 1개 이상 사용 |
| 지금 바로 만들 수 있어요 | 부족한 재료 없음 |
| 하나만 더 있으면 | 부족한 재료 1개 |

- 정렬: 최근에 만든 레시피는 뒤로 → 먼저 쓸 재료가 많은 순 → 부족한 재료가 적은 순 → 보유 재료가 많은 순

**한 문장 요청 (의미 검색 + 재료 겹침)**

"매콤한 국물 요리" 같은 문장을 임베딩해 레시피 임베딩(메뉴명 / 요리 종류 / 재료명)과 비교합니다.

```
점수 = 코사인 유사도 + 0.1 × (보유 재료 수 / 전체 재료 수)
```

재료 비율을 0.2 이상으로 높이면 요청과 먼 레시피가 앞에 섞여 0.1로 정했습니다. 요청이 우선이고, 비슷하면 가진 재료가 많은 레시피가 앞에 옵니다.

**고른 재료로 추천**

내 재료에서 1~10개를 고르면, 하나라도 쓰는 레시피를 찾아 고른 재료를 많이 쓰는 순 → 부족한 재료가 적은 순으로 상위 20개를 후보로 삼습니다. 고른 재료를 모두 쓰는 레시피는 드물어 거르지 않고 순서로만 구분합니다.

### 3단계. LLM 선택과 이유 작성

- 후보의 이름, 가진 재료, 부족한 재료, 시간대만 넘깁니다. 사용자 정보는 넘기지 않습니다.
- 자동 추천은 묶음마다 3개까지, 한 문장 요청과 고른 재료는 6개까지 고르고 추천 이유와 대체 재료를 씁니다.
- 요리와 관계없는 요청이면 추천하지 않고 안내합니다.
- 요청 문장은 지시가 아닌 데이터로 다루도록 프롬프트에 적었습니다.

### 4단계. 검증과 실패 대비

- 응답을 Pydantic으로 검증하고, **후보에 없는 레시피 ID**, 다른 묶음으로 옮긴 레시피, 중복, 개수 초과를 서버에서 걸러 냅니다.
- LLM은 15초, 요청 임베딩은 5초까지만 기다립니다. LLM이 실패하면 검색 순서 그대로 보여 줍니다.
- 후보, LLM 응답, 검증 오류, 걸린 시간, 토큰 수를 저장하고, 노출 → 클릭 → 요리 완료를 연결해 나중에 추천 성과를 분석할 수 있게 했습니다.

---

## 9. 생성형 AI를 활용한 부분

### 서비스 안에서

| 기능 | 모델 | 하는 일 | 믿지 않고 확인하는 것 |
| :--- | --- | --- | --- |
| 캡처 인식 | gemini-3.5-flash-lite | 구매일·품목 읽기, 식품·냉동 여부, 재료 그룹 고르기 | 형식 검증, 목록에 없는 재료는 비움, 사용자 확인 후 저장 |
| 레시피 추천 | claude-haiku-5-5 | 후보에서 고르기, 추천 이유, 대체 재료 | 후보에 있는 ID인지, 묶음·중복·개수 |
| 요청 문장 검색 | gemini-embedding-2 | 문장과 레시피의 의미 비교 | 실패하면 재료 겹침 검색으로 대체 |
| 레시피 재료 분리 | claude-haiku-5-5 | 재료 원문을 재료명·분량으로 나누고 그룹 연결 (적재할 때 한 번) | 목록에 없는 그룹은 버림, 재료가 절반 이상 연결되지 않으면 추천에서 제외 |

먼저 쓸 재료 계산과 점수는 AI를 쓰지 않고 규칙과 SQL로 처리합니다. 결과가 항상 같아야 하고 이유를 설명할 수 있어야 하기 때문입니다.

### 재료 분류 방식 비교

처음에는 상품명 글자를 재료 이름과 비교했는데 "우유 모닝빵"이 우유로 등록됐습니다. 글자만으로는 상품이 무엇인지 알 수 없어, 캡처를 읽는 LLM이 재료 그룹도 고르게 바꿨습니다.

| 방식 | 재료 그룹 수 | 실제 캡처 13장, 품목 76개 중 맞은 수 |
| :--- | :---: | :---: |
| 상품명 글자 비교 | 163개 | 55개 |
| 비전 LLM이 선택 | 364개 | 75개 |

> 프롬프트를 고칠 때 본 캡처로 잰 값이라 실제 정확도보다 높게 나왔을 수 있습니다. 두 방식의 재료 그룹 수도 다릅니다.

### 개발 과정에서

- 설계 선택지 비교, 코드 초안 작성, 코드 리뷰, 오류 원인 찾기, 테스트 사례 만들기, 문서 정리에 생성형 AI(Claude)를 활용했습니다.
- 무엇을 만들고 뺄지는 팀이 정했고, AI가 만든 코드는 구현 방식을 설명받고 자동 테스트와 실제 화면으로 확인한 뒤 반영했습니다.

---

## 10. API 설계

주소는 80개이고 모두 `/api/v1/` 아래에 있습니다. 전체 목록과 요청·응답 형식은 [API 명세](docs/v2/API_Specification.md)에 있습니다.

| 원칙 | 적용 |
| :--- | --- |
| 자원은 복수형 명사 | `/recipes/`, `/inventory-items/`, `/posts/{id}/comments/` |
| 메서드로 동작 구분 | 조회 `GET`, 생성 `POST`, 일부 수정 `PATCH`, 삭제 `DELETE`. 허용하지 않은 메서드는 `405` |
| 켜고 끄는 관계 | 좋아요·팔로우는 `POST`(추가)와 `DELETE`(취소)로 나눠, 같은 요청을 여러 번 보내도 결과가 같음 |
| 상황에 맞는 상태 코드 | `201` 생성, `204` 내용 없음, `400` 입력 오류, `401` 미인증, `403` 권한 없음, `404` 없음, `409` 상태 충돌, `429` 횟수 초과, `502` 외부 API 실패 |
| 같은 오류 형식 | `{"error": {"code", "message", "fields"}}` |

`/inventory-items/turn-off/`처럼 동사가 들어간 주소도 있습니다. 여러 재료의 상태를 바꾸면서 이력까지 함께 남기는 동작이라, 값 하나를 고치는 `PATCH`와 구분하려고 `POST` 하위 주소로 나눴습니다.

---

## 11. 데이터

| 데이터 | 규모 | 출처 | 넣는 방법 |
| :--- | :---: | --- | --- |
| 레시피 | 1,156건 | [식품안전나라 조리식품 레시피 DB](https://www.foodsafetykorea.go.kr/api/openApiInfo.do?svc_no=COOKRCP01) (COOKRCP01) | `loaddata recipes` (fixture) |
| 레시피 재료 | 13,143줄 | 위 재료 원문을 LLM으로 분리 | `loaddata recipes` (fixture) |
| 재료 그룹 | 365개 | 직접 작성 (CSV) | `seed_reference` |
| 시·군·구 | 256개 | CSV | `seed_reference` |
| 커뮤니티 예시 | 글 18건, 댓글 14개, 좋아요 35개 | 직접 작성 | `seed_community` (fixture) |
| 랭킹 예시 | 사용자 4명 | 직접 작성 | `seed_ranking` |

- **레시피는 모두 실제 공공 데이터**이며 생성한 레시피는 없습니다. 추천에는 재료가 충분히 연결된 1,146건을 사용합니다.
- **이용 조건**: 레시피 DB는 [공공데이터포털](https://www.data.go.kr/data/15060073/openapi.do)에 이용허락범위 "제한 없음"으로 안내되어 있습니다. (2026-12-23 확인)
- **예시 사진**: Wikimedia Commons의 사진이며 작성자와 라이선스는 [IMAGE_CREDITS.md](backend/community/fixtures/IMAGE_CREDITS.md)에 있습니다.

---

## 12. 실행 방법

필요한 도구: Python 3.11, Node.js 24, Docker Desktop

```bash
# 1. 코드와 환경변수
git clone https://github.com/LDomeenik/final.git
cd final
cp .env.example .env          # change-me와 API 키를 채웁니다

# 2. DB (PostgreSQL + pgvector)
docker compose up -d

# 3. 백엔드
cd backend
py -3.11 -m venv .venv        # macOS/Linux: python3.11 -m venv .venv
source .venv/Scripts/activate # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_reference
python manage.py loaddata recipes
python manage.py seed_community
python manage.py seed_ranking
python manage.py embed_recipes   # 한 문장 요청 추천용, EMBEDDING_API_KEY 필요
python manage.py runserver

# 4. 프론트엔드 (새 터미널, 저장소 루트에서)
cd frontend
cp .env.example .env
npm install
npm run dev
```

- http://localhost:5173 에서 화면이 열립니다.
- 데이터 명령은 **위 순서대로** 실행해야 합니다.
- API 키가 없어도 실행됩니다. 이때 자동 추천은 검색 결과로 대신하고, 캡처 인식은 실패로 표시됩니다.
- 메일 설정이 없으면 인증번호를 백엔드 터미널에 출력하고, 소셜 로그인과 카카오톡 공유는 키가 없으면 버튼을 숨깁니다.
- API 키는 `.env`에만 두고 저장소에 올리지 않습니다. 백엔드는 python-dotenv, 프론트는 Vite의 환경변수를 사용합니다.

자세한 세팅과 자주 막히는 점은 [개발 가이드](docs/v2/Development_Guide.md#개발-환경)에 있습니다.

---

## 13. 협업 방식

### 브랜치 원칙

```
master ← develop ← dev/{이름} (개인 브랜치)
                 ← feature/*, fix/*, docs/*, chore/* (필요할 때만)
```

| 브랜치 | 용도 |
| :--- | --- |
| `master` | 마일스톤마다 `develop`을 병합하는 제출·배포용 |
| `develop` | 통합용. 직접 푸시하지 않고 PR로만 병합 |
| `dev/domee` | 이종윤의 작업 브랜치. 하나를 계속 사용 |
| `dev/dang`, `dev/dang-*` | 김대영의 작업 브랜치. 기능마다 나눠 사용 (예: `dev/dang-rec01`, `dev/dang-share-chat`) |

- 기능 하나를 이슈 하나로 만들고, 끝날 때마다 `develop`으로 PR을 올립니다.
- 팀원이 확인하고 승인한 뒤 병합합니다.
- 기능 ID(예: `INV-01`)로 문서, 이슈, 커밋, PR을 연결합니다.

### 커밋 원칙

`type(기능 ID): 요약 (#이슈번호)` 형식으로 한국어로 적고, 한 커밋에는 한 가지 변경만 담습니다.

```
feat(REC-08): 장보기 메모 API 추가 (#102)
fix(INV-06): 시각이 같은 재고 이벤트의 순서 고정
```

`feat` 기능 · `fix` 버그 · `refactor` 구조 개선 · `test` 테스트 · `docs` 문서 · `style` 포맷 · `chore` 설정 · `data` 데이터

### 원칙이 지켜졌는지 점검

- **커밋 형식**: 병합 커밋을 뺀 295개 중 292개가 원칙을 지켰습니다. 나머지는 초기 설정 때의 2개와 `pref`로 잘못 적은 1개입니다. (2026-12-23, `develop` 기준)
- **브랜치 정리**: 한 번 쓰는 브랜치는 병합 뒤 지우기로 했는데, 기능별로 나눈 `dev/dang-*`가 아직 남아 있습니다.

### 겪은 문제와 원인

| 문제 | 원인 | 해결 |
| :--- | --- | --- |
| Squash 병합이 개인 브랜치 방식과 맞지 않음 | Squash는 새 커밋을 만들어, 계속 쓰는 개인 브랜치의 다음 PR에 이미 병합한 커밋이 다시 섞임 | 개인 브랜치 방식으로 바꾸면서 **merge commit**으로 변경 (#26부터) |
| `README.md`에서 충돌이 자주 남 | 두 사람이 같은 진행 현황 목록에 줄을 추가함 | 작업 전과 PR 전에 `develop`을 받아 충돌을 먼저 해결 |
| 작업 중에 상대 PR이 병합됨 | 같은 시기에 가까운 파일을 수정함 | 최신 `develop`과 합친 상태에서 전체 테스트를 다시 실행 |

### 커밋 기록

GitLab에서 본 `develop` 브랜치의 최근 기록입니다. 전체 커밋은 420여 개입니다. (2026-12-23)

**커밋 목록**

![커밋 목록](docs/screenshots/commits.jpg)

**브랜치 그래프**

![브랜치 그래프](docs/screenshots/graph.jpg)

---

## 14. 배운 점과 어려웠던 점

### 단계별 기록

| 단계 | 배운 것 | 어려웠던 점과 해결 |
| :--- | --- | --- |
| 기획·설계 | 기능 ID로 문서, 이슈, 코드를 연결하면 무엇이 바뀌었는지 찾기 쉬움 | 소비기한과 수량을 추정하는 방식은 정확하지도 편하지도 않았음 → 만든 기능을 덜어 내고 v2로 다시 설계 |
| 환경·공통 기반 | 공통 오류 형식을 하나로 두면 화면 처리가 단순해짐 | 설정 이름의 오타를 Django가 알려 주지 않아 오류 형식이 적용되지 않음 → 설정값이 아니라 **응답 모양**을 확인하는 테스트 추가 |
| 재고·점수 | 트랜잭션, 행 잠금, 잠금 순서로 동시 요청 처리 | 서로 다른 재료를 동시에 처리하면 하루 점수 상한이 깨질 수 있음 → 사용자의 주간 점수 행을 잠가 차례로 계산 |
| 먼저 쓸 재료 | 규칙을 DB와 분리한 순수 함수로 두면 사례표를 그대로 테스트할 수 있음 | 넣은 날짜만 보면 김치가 우유보다 먼저 나옴 → 재료별 보관 기준 일수를 더해 비교 |
| 캡처 인식 | LLM 응답은 형식과 값을 서버에서 다시 검증해야 함 | "우유 모닝빵"이 우유로 등록됨 → 글자 비교 대신 상품이 무엇인지 LLM이 판단하게 변경 |
| 요리 완료 | 요청 키로 같은 요청을 두 번 보내도 한 번만 처리 | 테스트는 통과했는데 브라우저에서 404 → 주소를 이름이 아닌 명세의 문자열로 확인하는 테스트 추가 |
| 화면 | 늦게 온 응답 버리기, 여러 화면이 같은 상태를 보게 하는 Pinia 저장소 | 한 화면에서 읽은 알림이 다른 목록에 남음 → 읽음 처리를 저장소 한 곳으로 모음 |
| 알림 | 중복 방지를 저장된 행으로 하면 행을 지울 수 없음 | 알림을 지우면 같은 알림이 다시 올 수 있음 → 지우지 않고 숨김 처리 |
| 소셜 로그인 | 외부 서비스의 오류는 이유까지 기록해야 원인을 찾을 수 있음 | 네이버만 502로 실패했는데 이유가 남지 않음 → 응답의 오류 내용을 로그로 남겨 Client Secret이 틀린 것을 확인 |
| 회원 | 화면이 로그아웃됐는지뿐 아니라 서버에서 토큰이 폐기됐는지도 확인해야 함 | 새로고침 직후 로그아웃하면 토큰이 재발급되면서 새 refresh 토큰이 서버에 유효하게 남음 → access 토큰 없이 refresh 토큰만으로 로그아웃하게 바꾸고 테스트 추가 |
| 레시피 데이터 | 외부 API는 응답 코드뿐 아니라 받은 데이터 개수도 확인해야 함 | 공공 API가 정상 코드와 함께 5건만 보낼 때가 있음 → 받아야 할 개수와 다르면 다시 요청하고, 끝내 실패하면 멈춘 뒤 이어서 수집 |
| 임베딩 | 모델은 평판이 아니라 우리 데이터로 비교해서 골라야 함 | 처음 고려한 모델은 "커리"를 검색하면 치커리샐러드를 찾음 → 기준을 먼저 정하고 모델 3개를 검색어 22개로 비교해 모두 맞힌 `gemini-embedding-2` 선택 (나머지 둘은 81.8%) |
| 추천 | LLM 없이 동작하는 추천을 먼저 만들어 두면 LLM이 실패해도 결과를 보여 줄 수 있음 | 후보가 많아지면 LLM 응답이 15초 제한에 걸림 → 답하기 전의 생각 단계를 꺼서 2.7~4.6초로 줄임 |
| 커뮤니티 | 서비스 규모에 맞는 단순한 방식을 고르면 구성이 복잡해지지 않음 | 나눔 약속을 공개 댓글로 잡기 불편해 1:1 채팅이 필요했음 → 웹소켓과 Redis를 더하지 않고 3초마다 새 메시지를 확인하는 방식으로 추가 |

### 느낀 점

**이종윤**

가장 크게 배운 것은 **만드는 것만큼 덜어 내는 것도 중요하다**는 점입니다. 처음에는 소비기한, 남은 양, 가격까지 관리하는 냉장고를 만들었습니다. 그런데 "입력하기 귀찮고 정확하지도 않다"는 의견을 가장 많이 받았습니다. 이미 동작하는 기능을 지우기는 아까웠지만, 있음과 없음만 관리하도록 다시 설계했습니다. 그 덕분에 쓰는 방법이 단순해졌고, 추천과 캡처 인식에 집중할 수 있었습니다.

먼저 쓸 재료를 고르는 규칙을 만들면서는 **간단해 보이는 규칙도 실제 상황에 넣어 봐야 한다**는 것을 배웠습니다. 넣은 날짜만 비교했더니 오래 두고 먹는 김치가 우유보다 먼저 나왔습니다. 그래서 재료마다 보관 기간을 다르게 두고, 얼린 재료도 따로 계산했습니다. 캡처 인식에서도 "우유 모닝빵"이 우유로 등록되는 것을 보고, 글자가 비슷한지가 아니라 어떤 상품인지 판단하도록 바꿨습니다.

개발 방식도 중간에 달라졌습니다. 초반에는 코드를 직접 쓰면서 트랜잭션과 행 잠금 같은 개념을 익혔고, 후반에는 AI가 쓴 코드를 설명받고 확인하는 방식으로 진행했습니다. 속도는 빨라졌지만 테스트가 모두 통과해도 직접 눌러 보면 문제가 나왔습니다. 제출 전 점검에서도 여러 탭을 동시에 열면 로그아웃되는 문제를 찾아 고쳤습니다. 코드를 누가 쓰든 왜 이렇게 만들었는지 설명할 수 있어야 한다는 것을 느꼈습니다.

**김대영**


가장 크게 배운 것은 **잘 되는 것처럼 보여도 직접 확인해야 한다**는 점입니다. 화면은 로그아웃됐는데 서버에는 토큰이 남아 있었고, 점검 명령은 통과했는데 API를 직접 호출하니 오류가 났습니다. 그 뒤로는 테스트를 통과해도 실제 응답과 DB에 저장된 값까지 확인했습니다.

추천 기능을 만들면서는 **고르는 기준을 먼저 정하는 것**이 중요하다는 것을 배웠습니다. 결과를 본 뒤에 기준을 정하면 어느 쪽으로든 해석할 수 있어, 임베딩 모델을 비교할 때 선택 기준을 먼저 팀원과 공유했습니다. 그 결과 처음 생각했던 모델이 아닌 다른 모델을 골랐습니다.

협업에서는 충돌이 없어도 두 사람의 코드를 합치면 테스트가 깨질 수 있다는 것을 겪었습니다. 그래서 PR을 올리기 전에 최신 `develop`과 합친 상태로 전체 테스트를 돌렸습니다. 후반에는 기능과 규칙을 정하고 구현을 AI에게 맡긴 작업도 많았는데, 그럴수록 무엇을 만들지 분명히 정하고 결과를 직접 확인하는 일이 중요했습니다.

---

## 15. 한계와 다음 계획

- **정확도 평가**: 캡처 인식과 추천 품질을 정답 데이터로 재지 못했습니다. 기록해 둔 노출·클릭·완료 데이터로 추천 성과도 확인할 계획입니다.
- **재료의 남은 양**: 있음/없음만 관리해 "조금 남음"은 알 수 없습니다.
- **먼저 쓸 재료의 기준 일수**: 직접 정한 값이라 실제 사용 기록으로 조정해야 합니다.
- **실시간성**: 채팅과 알림을 주기적으로 확인하는 방식이라, 사용자가 늘면 웹소켓으로 바꿔야 합니다.
- **배포**: 로컬에서만 실행합니다. 휴대폰 화면은 브라우저 너비를 줄여 확인했고, 실제 휴대폰에서는 확인하지 않았습니다.

---

## 16. 문서

| 문서 | 내용 |
| :--- | --- |
| 서비스 기획서 ([v2](docs/v2/Service_Plan.md) · [v1](docs/Service_Plan.md)) | 문제 정의, 범위, 사용자 흐름 |
| 기능 명세서 ([v2](docs/v2/Feature_Specification.md) · [v1](docs/Feature_Specification.md)) | 기능 ID별 동작, 처리 규칙, 예외 |
| 데이터 명세서 ([v2](docs/v2/Data_Specification.md) · [v1](docs/Data_Specification.md)) | 테이블 정의, 외부 데이터 수집 기준 |
| API 명세 ([v2](docs/v2/API_Specification.md) · [v1](docs/API_Specification.md)) | 공통 규칙, 요청·응답 형식 |
| 화면 설계 ([v2](docs/v2/Wireframe.md) · [v1](docs/Wireframe.md)) | 와이어프레임, 화면 흐름, 설계 변경 메모 |
| [개발 가이드](docs/v2/Development_Guide.md) | 환경 세팅, 공통 함수, 코드 규칙, 진행 현황 |

v2가 지금 구현의 기준이고, v1은 범위를 줄이기 전의 초기 기획입니다.