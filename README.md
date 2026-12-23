# AI 기반 냉장고 관리·레시피 추천 서비스

> 🚧 개발 진행 중입니다. 이 README는 팀 작업 안내서이며, 서비스 소개는 개발 완료 후 다시 정리합니다.

> 처치곤란 냉장고 속 재료들의 활용방안 추천 서비스

결제내역 캡처 한 장으로 식재료를 등록하고, 먼저 쓰면 좋은 재료("먼저 쓸 재료")를 활용할 수 있는 레시피를 추천하는 1인 가구용 냉장고 관리 웹 서비스입니다.
소비기한·수량·가격은 다루지 않고, 재료를 넣은 순서(선입재고)와 있음/없음만으로 관리합니다. "매콤한 국물 요리"처럼 한 문장으로 원하는 요리를 요청할 수도 있습니다.

- **핵심 흐름**: 캡처 업로드 → 비전 LLM 인식(품목·구매일) → 내 재료 칩 등록 → RAG 레시피 추천(자동·한 문장 요청) → 다 쓴 재료 체크 → 주간 점수 반영
- **AI 활용**: 캡처 인식(비전 LLM), 레시피 후보 검색(임베딩)과 추천 선택·이유 생성(텍스트 LLM). 먼저 쓸 재료 계산과 점수는 규칙과 SQL로 처리합니다.
- **함께 쓰는 기능**: 요리 피드·레시피 공유, 팔로우(비공개 계정 승인), 남는 재료 나눔 게시판, 뱃지, 지역 랭킹, 장보기 메모
- **기술 스택**: Vue 3 · Django + DRF (JWT) · PostgreSQL + pgvector · LLM API (비전·텍스트·임베딩)

자세한 내용은 [문서](#문서)를 참고하세요.

---

## Table of contents

- [문서](#문서)
- [화면 설계](#화면-설계)
- [개발 환경](#개발-환경)
- [역할 분담](#역할-분담)
- [개발 방식](#개발-방식)
- [브랜치 전략](#브랜치-전략)
- [커밋 규칙](#커밋-규칙)
- [PR 규칙](#pr-규칙)
- [코드 규칙](#코드-규칙)
- [진행 현황](#진행-현황)

---

## 문서

| 문서 | 내용 | 상태 |
| :--- | --- | :---: |
| [서비스 기획서](docs/v2/Service_Plan.md) ([v1](docs/Service_Plan.md)) | 문제 정의, MVP 범위, 사용자·시스템 Flow, 기술 스택 | ✅ |
| [데이터 명세서](docs/v2/Data_Specification.md) ([v1](docs/Data_Specification.md)) | 테이블·View 정의, 외부 데이터 수집 기준 | ✅ |
| [기능 명세서](docs/v2/Feature_Specification.md) ([v1](docs/Feature_Specification.md)) | 기능 ID별 동작, 입력, 처리 규칙, 예외, 우선순위 | ✅ |
| [화면 설계](docs/v2/Wireframe.md) ([v1](docs/Wireframe.md)) | 화면 목록과 기능 ID 매핑, 와이어프레임, 핵심 흐름, 설계 변경 메모 | ✅ |
| [API 명세](docs/v2/API_Specification.md) ([v1](docs/API_Specification.md)) | 공통 규칙(인증·에러·페이지·형식·이미지·호출 제한), 엔드포인트, 요청·응답 (P0 상세, P1 요약) | ✅ |

> **v2 (2026-12-19 범위 축소)**: 소비기한·수량·가격·리포트·감점을 빼고 선입재고(넣은 날짜)와 있음/없음 중심으로 바꿨습니다. 기준 문서는 v2이고, v1은 12회차 초기 기획으로 남겨 둡니다. 각 v2 문서 맨 위에 v1 대비 변경점과 이유가 있습니다.
>
> **v2 확정 추가 (2026-12-20 합의)**: 칩 메뉴·되돌리기·빈 칩, 이벤트 이름(consumed / used_up / turned_off), 먼저 쓸 재료 동점 규칙, 양념 처리, 컬럼·v1 코드 삭제를 v2 문서에 반영했습니다. v1 코드는 git 태그 [`v1-final`](https://github.com/LDomeenik/final/tree/v1-final)로 볼 수 있습니다.

> 기능·API·화면·이슈·커밋은 모두 **기능 ID**(예: `INV-01`)로 연결합니다. 기능 ID 목록은 기능 명세서 1장을 참고하세요.
> 2026-12-10 설계 정리로 JWT 인증, 한 문장 요청 추천, 비공개 계정·팔로우 승인, 등록 취소, 캡처 보관 정책 등이 문서에 반영되었습니다.

---

## 화면 설계

데스크톱 기준으로 기능 명세서의 기능 ID에 맞춰 설계했습니다. 첫 화면은 레시피 목록이며, 비로그인 사용자는 레시피 목록·상세만 볼 수 있습니다.

![흐름도](docs/v2/wireframes/00-flow.png)

| 레시피 (첫 화면) | 내 재료 |
| :---: | :---: |
| ![레시피](docs/v2/wireframes/11-recipe-home.png) | ![내 재료](docs/v2/wireframes/12-my-ingredients.png) |
| **추천 결과** | **요리 완료** |
| ![추천](docs/v2/wireframes/13-recommend.png) | ![요리 완료](docs/v2/wireframes/14-cook-done.png) |

- **주요 메뉴**: 레시피 · 내 재료 · 커뮤니티 · 랭킹 (오른쪽 위: 알림 · 마이)
- **내 재료**: 재료 그룹 분류 7개 묶음의 칩 목록. 칩 하나 = 재료 그룹 하나이며, 남은 건 중 가장 오래된 넣은 날짜("N일째")와 건수(×N)를 보여 줍니다. 양념은 "계속 있음"
- **칩 메뉴**: 칩을 누르면 ×1은 "다 썼어요", ×2 이상은 "가장 오래된 1건만 다 씀 / 전부 없음". 처리 직후 토스트에서 되돌릴 수 있고, 최근 14일 안에 다 쓴 재료는 빈 칩으로 다시 넣을 수 있습니다.
- **먼저 쓸 재료**: 넣은 날짜 + 재료별 보관 기준 일수가 빠른 칩 상위 30% (색 강조 없이 순서로만 구분)
- **추천**: 먼저 쓸 재료를 쓰는 레시피 · "지금 바로 만들 수 있어요" · "하나만 더 있으면"
- **요리 완료**: 다 쓴 재료만 체크하면 그 재료의 가장 오래된 건 하나만(얼린 건은 나중에) 없음 처리하고 점수를 바로 보여 줍니다.

화면 목록·흐름·설계 변경 메모는 [화면 설계 v2](docs/v2/Wireframe.md)에 있습니다. v1 화면(냉장고 그림·드래그 이동)은 [화면 설계 v1](docs/Wireframe.md)에 남아 있습니다.

---

## 개발 환경

### 필요한 도구

| 도구 | 버전 | 비고 |
| :--- | --- | --- |
| Python | **3.11** | Windows는 3.11.9 설치 파일 사용 (3.11.10 이후는 설치 파일이 없음) |
| Node.js | 24 | npm 포함 |
| Docker Desktop | 최신 | 로컬 PostgreSQL + pgvector 실행 |
| Git | 최신 | Windows는 Git Bash 기준으로 안내 |

> 컴퓨터에 Python이 여러 버전 있으면 `py -0p`(또는 `py list`)로 3.11이 있는지 확인하고, 가상환경을 `py -3.11`로 만듭니다.

### 주요 라이브러리

| 구분 | 라이브러리 |
| :--- | --- |
| 인증 | djangorestframework-simplejwt (access 30분, refresh 14일, 회전·블랙리스트) |
| 백엔드 | Pydantic(LLM 응답 검증), pgvector-python, django-filter, drf-spectacular(Swagger), django-import-export(기준 데이터 CSV) |
| 테스트 | time-machine(날짜·주 경계), TransactionTestCase(동시 처리) |
| 프론트엔드 | Bootstrap 5.3 (Sass로 서비스 색 테마 적용, JS는 쓰지 않음), Vue Router, Pinia, Axios, VueUse, Chart.js |
| DB 확장 | pgvector, pg_trgm (재료 자동완성·상품명 유사도) |

> MVP는 로컬(docker-compose)에서 시연합니다. 클라우드 배포는 확장 범위입니다.

### 처음 한 번 세팅

**1. 코드 받기**

```bash
git clone https://github.com/LDomeenik/final.git
cd final
git switch develop
```

**2. 환경변수 파일 만들기** (루트)

```bash
cp .env.example .env
```

`.env`에서 `change-me` 세 곳을 채웁니다.
- `DJANGO_SECRET_KEY`는 아래 명령으로 만든 값을 넣습니다. 개발용이라 컴퓨터마다 달라도 됩니다.

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

**3. DB 실행** (루트, Docker Desktop 실행 중이어야 함)

```bash
docker compose up -d
docker compose ps   # STATUS가 (healthy)면 성공
```

**4. 백엔드**

```bash
cd backend
py -3.11 -m venv .venv          # macOS/Linux: python3.11 -m venv .venv
source .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_reference    # 시·군·구, 재료 그룹·표준 재료 기준 데이터 (여러 번 실행해도 중복 없음)
python manage.py loaddata recipes  # 공공 레시피 1,156건과 재료 매칭 결과 (seed_reference 다음에 실행)
python manage.py seed_community    # 커뮤니티 예시 사용자·자랑 글·레시피 공유 글·나눔 글·댓글·좋아요 (loaddata recipes 다음에 실행, 여러 번 실행해도 중복 없음, --email 내이메일을 붙이면 나눔 글을 내 활동 지역에 맞춤)
python manage.py seed_ranking      # 랭킹 예시 점수 (seed_community 다음에 실행, --email 내이메일을 붙이면 내 활동 지역에 맞춤)
python manage.py embed_recipes     # 레시피 임베딩 (.env의 EMBEDDING_API_KEY 필요, 없으면 건너뛰어도 서버는 실행됨)
python manage.py createsuperuser   # 이메일, 닉네임, 비밀번호
python manage.py runserver
```

- http://localhost:8000/api/v1/health/ 에서 `{"status": "ok"}`가 보이면 성공
- 관리자 페이지: http://localhost:8000/admin/

**5. 프론트엔드** (터미널을 하나 더 열어서)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

- http://localhost:5173 에서 화면이 뜨면 성공

### 작업 시작할 때 (매번)

```bash
# 터미널 1: DB + 백엔드
git switch develop && git pull
docker compose up -d
cd backend && source .venv/Scripts/activate
pip install -r requirements.txt   # requirements.txt가 바뀌었을 때
python manage.py migrate          # 다른 사람이 모델을 바꿨을 수 있으므로
python manage.py runserver

# 터미널 2: 프론트엔드
cd frontend
npm install                       # package.json이 바뀌었을 때
npm run dev
```

### 커밋 전 확인

```bash
# 백엔드 (backend/에서)
ruff check .
ruff format .

# 프론트엔드 (frontend/에서)
npm run lint
npm run format
```

### 프로젝트 구조

```
final/
├── docs/                   # 기획·데이터·기능·화면·API 문서
├── backend/                # Django + DRF
│   ├── config/             # 설정(settings), 전체 URL
│   ├── accounts/           # 회원 (커스텀 User, 시·군·구 Region, JWT 로그인)
│   ├── common/             # 공통 에러 형식, 이미지 업로드, health API
│   ├── ingredients/        # 재료 그룹·표준 재료·상품명 매핑, 기준 데이터 시드 (seed_reference)
│   ├── inventory/          # 재고·재고 이벤트 (직접 추가, 내 재료 조회, 칩 끄기·1건 다 씀·되돌리기, 먼저 쓸 재료)
│   ├── recipes/            # 레시피·레시피 재료, 수집·재료 분리·임베딩 명령, 레시피 fixture
│   ├── captures/           # 결제내역 캡처·인식 품목
│   ├── scores/             # 점수 규칙·점수 이벤트·주간 점수
│   ├── community/          # 커뮤니티 게시글·피드·댓글·좋아요, 예시 데이터 fixture (seed_community, 사진 출처: fixtures/IMAGE_CREDITS.md)
│   ├── chat/               # 나눔 글 1:1 채팅·차단·신고
│   ├── shopping/           # 장보기 메모
│   ├── notifications/      # 알림 만들기(create_notification)·목록·읽음 처리
│   ├── requirements.txt
│   └── pyproject.toml      # ruff 설정
├── frontend/               # Vue 3 (Vite, Router, Pinia)
│   └── src/
│       ├── api/            # axios 공통 설정(client), 토큰 저장, 기능별 API 함수
│       ├── assets/styles/  # Bootstrap 테마(bootstrap.scss), 디자인 변수(variables.css), 기본 스타일(main.css)
│       ├── components/
│       │   ├── common/     # 공통 컴포넌트 (BaseButton, BaseModal, AppToast, IngredientIcon)
│       │   ├── fridge/     # 내 재료 화면 컴포넌트 (칩·칩 묶음, 재료 넣기 창)
│       │   └── layout/     # 상단 메뉴 (AppHeader)
│       ├── layouts/        # DefaultLayout(메뉴 있음), BlankLayout(메뉴 없음)
│       ├── router/         # 페이지 주소, 로그인 가드
│       ├── stores/         # Pinia 스토어 (toast, auth)
│       ├── utils/          # 공통 함수 (format: 날짜·금액·조사·오늘 날짜, chips: 칩 묶기·정렬, fridge: 보관 위치 이름)
│       └── views/          # 화면 (기능별 폴더: recipe/, fridge/, ranking/ ...)
├── docker-compose.yml      # PostgreSQL 16 + pgvector
└── .env.example            # 환경변수 예시 (실제 값은 .env, 커밋 금지)
```

- Django 앱은 기능 영역(AUTH, INV, REC, COM, SCR, NOTI, RPT 등)에 맞춰 추가합니다.
- API 주소는 모두 `/api/v1/`로 시작합니다.

### 환경변수

**루트 `.env`** (백엔드·Docker)

| 환경변수 | 설명 |
| :--- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT` | Docker DB 설정 (Django도 같은 값으로 접속) |
| `POSTGRES_HOST` | DB 주소 (로컬 Docker는 `localhost`) |
| `DJANGO_SECRET_KEY` | Django 암호화 키 (배포용은 새로 만들어 따로 관리) |
| `DJANGO_DEBUG` | 개발 중 `True` |
| `DJANGO_ALLOWED_HOSTS` | 접속 허용 주소 |
| `CORS_ALLOWED_ORIGINS` | 백엔드를 호출할 수 있는 프론트 주소 |
| `FOODSAFETY_API_KEY` | 식품안전나라 레시피 DB(COOKRCP01) 인증키 |
| `LLM_API_KEY` | 비전·텍스트 LLM API 키 |
| `EMBEDDING_API_KEY` | 임베딩 API 키 |
| `EMBEDDING_BASE_URL` | 임베딩 API 주소 (GMS) |

**`frontend/.env`**

| 환경변수 | 설명 |
| :--- | --- |
| `VITE_API_BASE_URL` | 백엔드 API 주소 (기본 `http://localhost:8000/api/v1`) |

> 실제 키 값은 `.env`에만 두고 커밋하지 않습니다. 외부 API 키는 팀 내부 채널로 공유합니다.
> 인식 평가용 캡처 원본과 실제 LLM 응답 JSON은 저장소에 올리지 않습니다. (개인정보를 가린 사본을 저장소 밖에 보관, 평가 폴더는 `.gitignore`)

### 자주 막히는 점

| 증상 | 해결 |
| :--- | --- |
| `manage.py`를 못 찾음 | `backend/` 폴더에서 실행 |
| DB 접속 실패 (password authentication failed) | 이미 DB를 만든 뒤 `.env`의 `POSTGRES_PASSWORD`를 바꿨다면 `docker compose down -v`로 DB를 지우고 다시 실행 (데이터 삭제됨) |
| 5432 포트가 이미 사용 중 | 다른 PostgreSQL을 끄거나 `.env`의 `POSTGRES_PORT`를 바꿈 |
| 프론트에서 API 호출 시 CORS 에러 | `.env`의 `CORS_ALLOWED_ORIGINS`에 `http://localhost:5173`이 있는지 확인 |
| 가상환경 Python 버전이 3.11이 아님 | `.venv`를 지우고 `py -3.11 -m venv .venv`로 다시 만들기 |

---

## 역할 분담

둘 다 전체 파이프라인(모델 → API → 화면)을 경험할 수 있도록 **기능 단위**로 나눕니다.
맡은 기능은 백엔드부터 화면까지 한 사람이 끝까지 만들고, 두 사람 코드가 만나는 곳은 공통 함수로 연결합니다.

### P0 (2026-12-20 v2 재분담, 2026-12-22 커뮤니티 담당 변경)

| 영역 | 종윤 | 대영 |
| :--- | --- | --- |
| 공통 | FE-00 프론트 기반 (v2 메뉴로 수정) | |
| 회원 | | AUTH-01·02 ✅ |
| 재고 | INV-01·02 캡처 인식·확인 저장, INV-03·04·06 재작업 (그룹 검색·내 재료 칩·칩 메뉴·되돌리기) | |
| 레시피·추천 | REC-05 요리 완료·다 쓴 재료 처리 | REC-01 RAG 추천 ✅, REC-03 레시피 상세 ✅, REC-04 레시피 목록·검색 ✅ |
| 점수 | SCR-01 점수 반영 (판정 교체) | |
| 커뮤니티 | | COM-01·02·04·07·08 ✅, 이미지 업로드 API ✅ |
| 데이터 | | ADM-01 기준 데이터 (그룹 시드 364개 ✅, 컬럼 정리), ADM-02 레시피 재료 분리·매칭·임베딩 ✅ |
| fixture | | 레시피 ✅ (기준 데이터는 `seed_reference`), 커뮤니티 ✅ |

> 캡처 인식 평가(#60)와 추천 평가(#61)는 P2로 옮겨, P1 기능 구현이 끝난 뒤 종윤이 진행합니다. (2026-12-22)
> P1은 P0가 끝난 뒤 나눕니다. 커뮤니티(COM-03·05·06·09)와 커뮤니티 알림(NOTI)은 대영이 맡습니다.
> 지역 랭킹·뱃지·점수 게이지·장보기 메모(#99~#102)는 종윤, 캡처 재료 분류(#105)도 종윤, 프로필 수정·탈퇴와 재료 데이터 정리(#103·#104)는 대영이 맡습니다.

### 공통 함수·계약 (두 사람 코드가 만나는 곳)

| 함수·계약 | 위치 | 만드는 사람 | 쓰는 사람 | 내용 |
| :--- | --- | --- | --- | --- |
| `get_use_first_group_ids(user, today=None)` | `inventory/services.py` | 종윤 | 대영 (REC-01) | 먼저 쓸 재료 그룹 ID `set[int]` (양념 제외) |
| `get_owned_group_ids(user)` | `inventory/services.py` | 종윤 | 대영 (REC-01·03·04) | active 재고가 있는 그룹 ID `set[int]` (양념 포함), "내 재료 N/M"·보유 여부 |
| `apply_judgement()`, `record_score()` | `scores/services.py` | 종윤 | 종윤 (REC-05) | 점수 판정 결과 반영, 하루 가점 상한·주간 점수 행 잠금 |
| `award_badges()`, `summarize_awarded()` | `scores/badge_services.py` | 종윤 | 종윤 (INV-02, REC-05), 대영 (COM-06) | 조건을 채운 뱃지 지급(점수·알림 포함), 응답의 `badges_earned` 만들기 |
| 요리 완료 화면 진입 | REC-03 상세의 "요리 완료" 버튼 | 대영 | 종윤 (REC-05) | 레시피 ID, impression_id 전달 |
| `recipe_completion` 모델 | REC-05 | 종윤 | 대영 (추천 성과, COM-02) | REC-05와 함께 생성 |
| 추천 로그 형식 | recommendation_request·impression | 대영 | 종윤 (추천 평가) | 후보·LLM 응답 저장 형식 |

- 이름·인자·반환 형식을 먼저 정해 올리고, 구현은 뒤따라 올려 서로 기다리지 않게 합니다.
- 재고와 점수를 함께 바꾸는 처리는 잠금 순서(재고 행 → 주간 점수 행)를 따릅니다.

### 작업 순서 (v2)

| 단계 | 종윤 | 대영 |
| :---: | --- | --- |
| 0 | v2 문서 반영 (#47) → v1 코드 삭제 (#48) → inventory·captures 컬럼 삭제 (#49) | ingredients 컬럼 삭제 (v1 코드 삭제 PR 머지 후) |
| 1 | 공통 함수 2개 (형식 먼저), INV-03·04·06 재작업, SCR-01 판정 교체 | REC-04 |
| 2 | REC-05 요리 완료 | ADM-02 재료 매칭, REC-03 |
| 3 | | REC-01 RAG 추천, 커뮤니티 P0, 이미지 업로드 |
| 4 | INV-01·02 캡처 (밀리면 직접 추가만으로 시연) | 추천 다듬기, fixture |
| 5 | P1 기능 구현 후 추천 평가, 캡처 평가 | P1 기능 구현 |

---

## 개발 방식

- **기능 ID 단위로 작업**합니다. 기능 하나 = 이슈 하나이고, 기능이 끝날 때마다 develop으로 PR을 올립니다.
- **P0 → P1 순서**로 개발합니다. P0(핵심 흐름)이 끝까지 동작하기 전에는 P1을 시작하지 않습니다.
- **API 명세가 기준**입니다. 맡은 기능의 백엔드와 화면을 한 사람이 함께 만들되, 명세를 바꿀 때는 문서를 먼저 고치고 상대에게 알립니다.
- **문서가 기준**입니다. 구현하다가 기획·데이터 구조·화면·API가 바뀌면 해당 문서도 같은 PR에서 함께 수정합니다.
- **이슈 관리**: GitHub Issues에 기능 ID로 이슈를 만들고(제목 `[기능ID] 기능명`), Projects 보드(Todo / In Progress / Done)로 진행 상황을 관리합니다. 새 이슈는 보드에 자동으로 추가되고, PR이 머지되면 Done으로 옮겨집니다.

---

## 브랜치 전략

```
master ← develop ← dev/{이름} (개인 브랜치)
                 ← feature/*, fix/*, docs/*, chore/* (필요할 때만)
```

| 브랜치 | 용도 | 규칙 |
| :--- | --- | --- |
| `master` | 배포 브랜치 | 직접 push 금지, 마일스톤마다 develop에서 병합하고 태그(v0.1.0 등) |
| `develop` | 통합 브랜치 | 직접 push 금지, PR로만 병합 |
| `dev/{이름}` | 개인 작업 브랜치 | 각자 하나씩 계속 사용 (예: `dev/domee`), 기능이 끝날 때마다 develop으로 PR |
| `feature/{기능ID}-{설명}` | 동시 작업용 | 개인 브랜치의 PR이 열려 있는 동안 다른 기능을 해야 할 때만 develop에서 분기 |
| `fix/`, `docs/`, `chore/` | 작은 단독 작업 | 개인 브랜치와 섞이지 않게 따로 올릴 때 사용, 병합 후 삭제 |

- **한 번에 한 기능씩**: 개인 브랜치에 두 기능을 섞어 커밋하면 PR에 반쯤 된 기능이 같이 올라갑니다.
- **PR이 열려 있는 동안** 개인 브랜치에 push한 커밋은 그 PR에 자동으로 추가됩니다. 다른 기능을 시작하려면 `feature/*` 브랜치를 따로 만듭니다.
- **작업 시작 전과 PR 전**에 develop 최신 내용을 개인 브랜치로 받아 충돌을 먼저 해결합니다.

```bash
git switch dev/domee
git pull origin develop    # develop → 내 브랜치로 가져오기
git push origin dev/domee  # 내 브랜치를 GitHub에 올리기 (develop은 PR로만 바뀜)
```

- 브랜치 이름은 영어 소문자와 하이픈 사용
- 문서 단계(개발 환경 구성 전)의 문서 PR은 master로 병합했으며, develop 생성 이후에는 모든 작업을 develop으로 병합합니다.

---

## 커밋 규칙

```
type(scope): 요약 (#이슈번호)

본문 (선택: 무엇을, 왜 바꿨는지)
```

| type | 설명 |
| :--- | --- |
| `feat` | 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 수정 |
| `refactor` | 동작 변경 없는 코드 개선 |
| `style` | 포맷, 세미콜론 등 (로직 변경 없음) |
| `test` | 테스트 추가·수정 |
| `chore` | 설정, 의존성, 빌드 |
| `data` | 시드 데이터, 데이터 수집·적재 스크립트 |

- **scope**: 기능 ID 또는 앱 이름 (예: `INV-01`, `FE-00`, `recipes`)
- **이슈번호**: 관련 이슈가 있으면 끝에 `(#21)`처럼 붙이기 (이슈에 커밋이 자동으로 연결됨)
- **요약**: 한국어, 50자 이내, 마침표 없이, "무엇을 했다"로 작성
- 예시
  - `feat(INV-01): 캡처 업로드 및 비전 LLM 인식 API 추가 (#7)`
  - `fix(REC-05): 절반 선택 시 차감량 반올림 오류 수정 (#15)`
  - `data(recipes): COOKRCP01 수집 명령 추가 (#5)`
  - `chore(FE-00): 공통 버튼 컴포넌트 추가 (#21)`
- 한 커밋에는 한 가지 변경만 담기

---

## PR 규칙

- **제목**: 커밋 규칙과 같은 형식, 이슈 번호 없이 (예: `feat(INV-02): 인식 결과 확인·재고 저장`)
- **본문**: 관련 이슈(`Closes #12`), 변경 내용, 사용 방법(공통 코드라면), 테스트 방법, 화면 변경이 있으면 스크린샷
- **리뷰**: 팀원 1명 승인 후 병합, 리뷰 요청 후 24시간 안에 확인
- **병합 방식**: **Create a merge commit**
  - 개인 브랜치를 계속 쓰기 때문에 Squash·Rebase로 병합하면 다음 PR에 이미 병합한 커밋이 다시 섞입니다.
- **병합 후**: 개인 브랜치(`dev/*`)는 **삭제하지 않습니다.** `feature/*`, `fix/*` 등 한 번 쓰는 브랜치만 삭제합니다.
- **크기**: 리뷰하기 어려울 만큼 크면 나눠서 올리기 (기준: 변경 400줄 안팎)

---

## 코드 규칙

### 공통
- 비밀 값(API 키, DB 비밀번호)은 `.env`에만 두고 절대 커밋하지 않기
- 날짜·시각은 DB에 TIMESTAMPTZ로 저장하고, 일·주 계산은 한국 시간(Asia/Seoul) 기준 (오늘의 냉장고 카드의 하루만 05시 기준)
- 금액은 원 단위 정수

### 백엔드 (Django)
- 포맷·린트: `ruff` (+ `ruff format`)
- **주석**
  - 클래스·함수 위에 한 줄로 무엇인지 적기 (예: `# 시·군·구 기준 목록`)
  - 모델은 docstring에 필드 목록과 설명 적기
  - 모델 안은 `# 필드 정의`, `# 데이터베이스 정의`처럼 구역을 나눠 표시
  - 코드만 봐서 이유를 알기 어려운 줄은 바로 위에 이유를 적기
- 앱은 기능 영역별로 나누고, 테이블·컬럼 이름은 데이터 명세서를 따름
- API 경로·응답·에러 형식은 API 명세를 따름 (`/api/v1/...`, 복수형 명사, 이벤트·점수가 따라오는 동작은 `POST .../동작/`, 켜고 끄는 관계는 `POST`/`DELETE`)
- **마이그레이션**
  - `makemigrations` 전에 develop 최신 반영
  - 이미 develop에 병합된 마이그레이션 파일은 수정하지 않고 새 마이그레이션으로 변경
  - 같은 앱의 모델을 동시에 수정해야 하면 미리 공유
  - 리포트 View는 `RunSQL` 마이그레이션으로 만들고 `managed = False` 모델로 조회
- 재고 이벤트와 점수 반영처럼 함께 바뀌어야 하는 처리는 하나의 트랜잭션으로 묶기
- 재고를 바꾸는 처리는 `select_for_update`로 재고 행을 잠근 뒤 상태·수량을 다시 확인 (여러 건이면 `item_id` 순)
- 외부 API(LLM, 공공 데이터) 호출은 서비스 모듈로 분리하고 시간 제한·예외 처리 필수, LLM 응답은 Pydantic 스키마로 검증
- 파일 저장·삭제는 `default_storage`로만 처리 (직접 경로 조작 금지)
- 배치는 관리 명령으로만 작성하고, 다시 실행해도 결과가 중복되지 않게 작성
- 날짜·주 경계가 있는 로직은 time-machine으로 시각을 고정해 테스트

### 프론트엔드 (Vue 3)
- 포맷·린트: ESLint + oxlint + Prettier (커밋 전 `npm run format`, `npm run lint`)
- 컴포넌트는 PascalCase, Composition API(`<script setup>`) 사용
- **Vue 파일 순서**: `<template>` → `<script setup>` → `<style scoped>`
- **주석**
  - 파일 맨 위에 무엇을 하는 파일인지, 어떻게 쓰는지 2~3줄 (합니다체)
  - 구역·주요 코드 위에 한 줄로 역할 적기, 값 옆에는 짧은 설명
  - 나중에 연결할 부분은 `TODO(기능ID): 설명`
- **스타일은 Bootstrap 클래스 우선**: 레이아웃·간격·글자(`d-flex`, `gap-3`, `mb-0`, `fw-bold`, `text-body-secondary` 등), 폼(`form-control`, `form-select`, `form-label`), 카드(`card`)는 Bootstrap 클래스로 작성하고, Bootstrap에 없는 것만 `<style scoped>`에 씀
- **색·크기**: 대표 색·배경·글자·선·글꼴·모서리·버튼·입력칸·모달은 `assets/styles/bootstrap.scss`의 Sass 변수에서 바꾸고, 그 외 서비스 전용 값은 `variables.css`의 변수(`var(--color-primary-soft)` 등)를 사용 (색 코드를 직접 쓰지 않음)
- **공통 컴포넌트**를 먼저 사용하고, 새로 만들 때는 상대와 공유

  | 컴포넌트 | 사용 예 |
  | :--- | --- |
  | `BaseButton` | `<BaseButton variant="dark">` (primary · dark · outline · soft · danger, size: md · sm, Bootstrap `.btn` 기반) |
  | `BaseModal` | `<BaseModal :open="isOpen" title="..." @close="isOpen = false">` (Bootstrap `.modal` 모양, 본문만 스크롤하려면 `scrollable`, 자동완성처럼 본문 밖으로 펼쳐지는 내용이 있으면 쓰지 않음) |
  | `IngredientIcon` | `<IngredientIcon name="두부" size="sm" />` (재료 첫 글자 동그라미, 그림이 생기면 이 파일만 교체) |
  | 토스트 | `useToastStore().show('+3점 · 먼저 쓸 재료 1개 소진', { type: 'success', action: { label: '되돌리기', onClick } })` (Bootstrap `.toast` 모양, 모달 위에 뜸) |

- **화면 파일**은 `views/{기능 폴더}/`에 두고, 주소는 `router/index.js`에 추가 (로그인 필요 여부는 `meta.requiresAuth`)
- API 호출은 `api/` 모듈에 모아서 관리하고, 토큰 저장·헤더·401 처리(JWT 재발급 포함)는 `api/client.js` 한 곳에서만 처리
- access 토큰은 메모리(Pinia), refresh 토큰은 localStorage (401 처리 규칙은 API 명세 0.1)
- 시각은 `2026-11-27 11:34`, 날짜는 `2026-11-27` 형식으로 표시 (공통 함수 사용)
- **공통 함수**: 날짜·시각·금액·조사는 `utils/format.js` (`formatDate`, `formatDateTime`, `formatPrice`, `withJosa`, `todayString`: 오늘 날짜 `YYYY-MM-DD`, 로컬 시간 기준), 냉장고 칸·보관 위치 이름은 `utils/fridge.js` (`ZONES`, `getZoneLabel`, `getStorageLabel`), 내 재료 칩 묶기·정렬은 utils/chips.js (`buildChips`, `buildEmptyChips`, `buildSections`, `daysSince`: 넣은 날 = 1일째, `isSeasoning`)
- 데스크톱 화면 우선으로 작성하고, 모바일 대응은 이후 확장 (화면 설계 문서 기준)

---

## 진행 현황

> 마지막 업데이트: 2026-12-23 (v2 기준)

### ✅ 완료
- 기획 문서 v1 (12회차): 서비스 기획서, 데이터·기능·API 명세, 화면 설계 22개 화면
- 기획 문서 v2 (2026-12-19 범위 축소): 소비기한·수량·가격·리포트·감점 제외, 선입재고·있음/없음 중심, 와이어프레임 v2
- v2 확정 추가 (2026-12-20): 역할 재분담, 칩 메뉴·되돌리기·빈 칩, 이벤트 이름, 먼저 쓸 재료 동점 규칙, 양념 처리, v1 코드·컬럼 삭제 결정, `v1-final` 태그
- 외부 데이터 확인: 식품안전나라 COOKRCP01 호출 확인 (약 1,156건)
- 개발 환경 구성: Django 5.2 + DRF, Vue 3 + Vite, Docker PostgreSQL 16 + pgvector
- 회원 (AUTH-01·02): 회원가입·로그인·로그아웃·토큰 재발급 API와 화면, JWT 인터셉터
- 점수 기반 (SCR-01 1차): 점수 규칙·점수 이벤트·주간 점수, 하루 가점 상한, 점수 토스트
- 레시피 수집 (ADM-02 1차, 2026-12-18): 레시피·레시피 재료 모델, COOKRCP01 1,156건 수집·정제 명령(`import_recipes`)
- 재료 그룹 시드 (ADM-01 2차, 2026-12-19): 재료 그룹 154개, 그룹마다 대표 표준 재료 자동 생성 (`seed_reference`)
- 레시피 재료 매칭 (ADM-02 2차, 2026-12-20): 재료 원문을 LLM으로 나눠 재료 그룹 154개에 매칭 (`split_recipe_ingredients`), 주재료 절반 이상 미매칭이면 추천 후보 제외
- 레시피 임베딩 (ADM-02 3차, 2026-12-20): 재료 그룹 163개로 확장, 레시피 1,156건 임베딩 (`embed_recipes`), 레시피 fixture (`loaddata recipes`)
- 재료 그룹 확장 (ADM-01, 2026-12-22): 재료 그룹 163개 → 364개, 그룹이 없던 레시피 재료 1,156줄 연결 (`link_recipe_groups`), 레시피 fixture 갱신. 레시피를 이미 넣은 DB는 `loaddata` 대신 `seed_reference` → `link_recipe_groups` 실행
- v1 재고 기능 (INV-03~06, 냉장고 그림·상세 서랍·수량·소비기한): v2에서 교체, `v1-final` 태그로 보존
- 먼저 쓸 재료 공통 함수 (INV-04, 2026-12-21): `select_use_first`·`get_use_first_group_ids`, 비율은 점수 규칙 params
- v2 컬럼 정리 (#49, 2026-12-21): inventory·captures v1 컬럼 삭제 마이그레이션, 점수 규칙 v2 데이터 마이그레이션(`use_first_ratio`, 폐기·방치 끄기), v1 재고 상세 API·다 씀 판정 삭제, 양념 분류 상수 `ingredients.models.SEASONING_CATEGORY`로 통합
- 표준 재료 컬럼 정리 (#104, 2026-12-23): 소비기한·수량·보관 위치 컬럼 9개 삭제 마이그레이션, `/ingredients/` 응답과 시드 CSV `default_storage` 열 정리
- 레시피 목록·검색 (REC-04, 2026-12-21): 메뉴명·재료명·재료 그룹명 검색, 종류·출처 필터, 내 재료 N/M, 보유순 정렬 API와 첫 화면, 비회원 분당 60회 제한
- 레시피 상세 (REC-03, 2026-12-21): 기본 정보·재료·조리 순서·팁, 재료별 보유 표시(보유 / 없음 / 양념)와 내 재료 N/M, 비회원 제한은 목록과 합산, 요리 완료 화면 주소 `recipe-complete`
- 레시피 추천 1차 (REC-01, 2026-12-21): 재료 겹침 검색, 세 묶음(먼저 쓸 재료 / 지금 바로 / 하나만 더), 최근 완료·오늘 보여 준 레시피는 뒤로, 추천 요청·노출 저장
- 레시피 추천 2차 (REC-01, 2026-12-22): LLM이 묶음별 후보에서 최대 3개 선택, 추천 이유·대체 재료 제안, 응답 검증, 15초 제한과 검색 결과 대체
- 레시피 추천 3차 (REC-01, 2026-12-22): 내 재료 화면의 추천 모달(세 묶음, 새로 추천 받기), 상세의 추천 이유와 클릭 기록, 요리 완료 기록에 추천 연결(`impression_id`), 로그인·가입 후 내 재료 화면으로 이동
- 레시피 추천 4차 (REC-01, 2026-12-22): 한 문장 요청 추천(요청 문장 임베딩 유사도 + 보유 비율 → LLM 선택, 최대 6개), 요리와 관계없는 요청 안내, 하루 30회 제한, 추천 모달의 요청 입력란
- 커뮤니티 1차 (COM-01, 2026-12-22): 이미지 업로드 API(`POST /uploads/images/`), 최신순 피드와 글 종류 탭·무한 스크롤 화면, 예시 데이터 (`seed_community`)
- 커뮤니티 2차 (COM-02·04, 2026-12-22): 게시글 상세, 자랑 글 작성·수정·삭제 API와 화면 (사진 1~5장, 완료 기록 연결)
- 커뮤니티 3차 (COM-07·08, 2026-12-22): 좋아요 누르기·취소, 댓글·1단계 답글 작성·수정·삭제 API와 화면
- 자랑 글 완료 기록 고르기 (COM-02, 2026-12-22): 작성 화면에서 최근 7일의 요리 완료 기록을 골라 연결
- 팔로우·비공개 계정 (COM-09, 2026-12-22): 팔로우 요청·승인·거절, 팔로워 목록·삭제, 팔로잉 피드, 사용자 프로필과 마이페이지, 계정 공개 설정. 비공개 계정의 피드 글은 승인된 팔로워에게만 표시
- 레시피 공유 글 (COM-03, 2026-12-22): 양식으로 작성·수정·삭제, 등록하면 레시피 탭에도 추가(공공 / 사용자 필터, 원본 글 링크). 비공개 계정의 레시피는 승인된 팔로워에게만 표시
- 나눔 게시판 (COM-05·06, 2026-12-22): 지역·거래 상태·방식으로 거르는 목록, 작성·수정·삭제, 거래 상태 변경. 완료하면 연결한 재료 없음 처리와 나눔 +3점. 내 재료 칩 메뉴의 "나눔하기". 비공개 계정의 나눔 글도 모두에게 표시
- 커뮤니티 알림 (NOTI-01·02, 2026-12-22): 댓글·답글·좋아요·관심·팔로우·거래 상태 알림, 종 아이콘의 안 읽은 개수(30초마다 확인), 알림 목록·읽음 처리. 종을 누르면 최근 알림을 펼쳐 보여 주고 "알림 전체 보기"로 이동, 알림 삭제·전체 삭제 (2026-12-23)
- 캡처 인식 (INV-01, 2026-12-21): 캡처 업로드·비전 LLM 인식·재시도 API와 업로드 화면, 재료 예측, 원본 삭제 명령(`purge_capture_images`)
- 캡처 확인·저장 (INV-02, 2026-12-22): 구매일·재료 수정과 제외 후 재고 저장, 상품 별칭 누적, 같은 주문 경고와 취소
- 캡처 재료 분류 개선 (INV-01, 2026-12-22): 상품명 글자 비교 대신 비전 LLM이 재료 그룹을 고름 (우유 모닝빵 → 빵), 맞는 재료가 없는 식품은 제외로 시작, 그룹 정답 비교 실험(`eval/capture/recognize.py`)
- 얼린 재료 표시 (INV-06, 2026-12-22): 칩 메뉴의 "얼려 뒀어요"·"녹였어요", 캡처의 냉동 표시 인식과 확인 화면에서 수정, 얼린 재료는 먼저 쓸 재료 순서에서 뒤로
- 지역 랭킹 (SCR-04, 2026-12-22): 같은 시·군·구의 이번 주·지난주 점수 순위와 내 순위, 활동 지역이 없으면 지역 고르기, 예시 데이터 (`seed_ranking`)
- 뱃지·주간 점수 확정 (SCR-03, BAT-03, 2026-12-22): 뱃지 5종을 조건을 채운 순간 지급(보너스 +3~5점), 내 뱃지와 진행, `python manage.py finalize_week`로 매주 월요일 0시 점수 확정, 0~5시 점수 중지와 5시 새 랭킹 시작
- 프로필 수정 (AUTH-03, 2026-12-22): 닉네임·사진·소개·활동 지역·가구 인원·선호 요리 수정 API와 화면, 상단 메뉴와 프로필에 사진 표시
- 비밀번호 변경 (AUTH-03, 2026-12-23): 현재 비밀번호 확인 후 변경, 바꾸면 모든 기기에서 로그아웃
- 회원 탈퇴 (AUTH-04, 2026-12-23): 비밀번호 확인 후 개인정보 삭제, 진행 중인 나눔 글 삭제, 쓴 글과 댓글은 "탈퇴한 사용자"로 유지
- 점수 게이지 (SCR-02, 2026-12-23): 이번 주 점수 요약·점수 내역 API, 레시피 화면의 이번 주 챌린지 카드, 마이페이지의 점수 게이지·요일별 그래프·최근 점수, 점수 내역 화면
- 나눔 1:1 채팅 (COM-10, 2026-12-23): 나눔 글에서 글쓴이와 대화, 채팅 목록, 사진, 읽음 표시, 메시지 수정·삭제, 차단·신고(Admin에서 확인). 웹소켓 없이 3초마다 확인
- 장보기 메모 (REC-08, 2026-12-23): 내 재료의 장보기 탭(검색·직접 입력·최근에 다 쓴 재료, 샀음 표시), 요리 완료와 추천의 "장보기에 담기", 쿠팡·컬리·네이버쇼핑 검색 링크
- 레시피 즐겨찾기 (REC-04, 2026-12-23): 레시피 카드의 좋아요 버튼과 개수, 즐겨찾기 탭, 내 재료가 많은 레시피부터 보여 주는 기본 정렬, 출처 "전체" 탭 제거
- 채팅방 삭제 (COM-10, 2026-12-23): 내 목록과 지난 대화만 지우고, 상대가 새 메시지를 보내면 다시 표시

### 0. 문서·개발 환경 세팅
- [x] 서비스 기획서
- [x] 데이터 명세서
- [x] 기능 명세서
- [x] README (팀 작업 안내서)
- [x] 화면 설계 (화면 목록, 와이어프레임)
- [x] 기능 명세서에 비회원 기능(시작 화면 레시피 보기)·냉장고 드래그 반영
- [x] API 명세
- [x] develop 브랜치 생성, 브랜치 보호 규칙
- [x] Django·Vue 프로젝트 생성, docker-compose(PostgreSQL + pgvector), `.env.example`
- [x] 커스텀 User 모델 설정 (첫 마이그레이션 전)
- [x] DRF 토큰 인증·CORS·공통 에러 형식, health API, 프론트 axios 공통 모듈
- [x] README에 실제 실행 방법·프로젝트 구조 추가
- [x] 이슈·Projects 보드 생성 (P0 이슈 16개, 이슈 템플릿)
- [x] 역할 분담 확정 (기능 단위, 개인 브랜치 방식)
- [x] 설계 정리 반영: DRF 토큰 → simplejwt 전환 (회원가입 응답 포함)
- [x] 설계 정리 반영: users 프로필 공개 여부(`is_public`)
- [x] 설계 정리 반영: pgvector-python, time-machine 설치
- [ ] 설계 정리 반영: 나머지 라이브러리 추가 (각 기능 PR에서 체크)
  - [x] Pydantic
  - [ ] django-filter
  - [ ] drf-spectacular
  - [ ] django-import-export
  - [ ] VueUse
- [x] 설계 정리 반영: pg_trgm 확장 활성화
- [x] 설계 정리 반영: 팔로우 상태 (COM-09)

### 1. 데이터 준비
- [x] 식품안전나라 인증키 발급
- [x] 레시피 수집·정제 (COOKRCP01, `import_recipes`)
- [x] LLM 재료 분리·재료 그룹 매칭
- [ ] 매칭 결과 검수 화면 (ADM-03, P1)
- [x] 재료 그룹 364개 시드, 그룹마다 대표 표준 재료 자동 생성 (v2: 소비기한 기준값 구축은 제외)
- [x] 시·군·구 시드
- [x] 점수 규칙 시드 (데이터 마이그레이션 `scores/0002_seed_score_rules`)
- [x] 뱃지 시드 (데이터 마이그레이션 `scores/0007_seed_badges`)
- [ ] 인식 평가용 결제내역 캡처 20~30장 수집(개인정보 마스킹), 정답 데이터 작성
- [ ] 요청 문장 추천 평가용 요청 문장 20개 안팎 작성
- [x] 비전 LLM 4개 비교 후 모델 선정 (gemini-3.5-flash-lite, 캡처 13장 기준, 정확도 측정은 #60)
- [x] 임베딩 모델 선정 (gemini-embedding-2, 1536차원)

### 2. P0 백엔드
- [x] v1 전용 코드 삭제 (#48), inventory·captures 컬럼 삭제·점수 규칙 마이그레이션 (#49)
- [x] ingredients 컬럼 삭제 (#104)
- [x] INV-04 공통 함수 (`get_use_first_group_ids`, `get_owned_group_ids`, `select_use_first`) (#50)
- [X] INV-04 내 재료 API v2 (`is_use_first`, `category`, `recently_used`) (#50)
- [x] INV-06 칩 끄기·1건 다 씀·되돌리기, 재료 추가 `group_id`·`event_id` (#52)
- [x] INV-03 재료 넣기 창 그룹 검색 (#51)
- [x] INV-01·02 캡처 인식·확인 후 저장 (#11, #12)
- [x] SCR-01 판정 교체: 먼저 쓸 재료 +3 / 다 씀 +2, 규칙 이름 "선입재고 소진" (#7)
- [x] REC-05 요리 완료 (#20)
- [x] REC-01 RAG 추천 (#19)
- [x] REC-03 레시피 상세 (#18)
- [x] REC-04 레시피 목록·검색 (#53)
- [x] ADM-02 레시피 재료 분리·매칭·임베딩 (#10)
- [x] 이미지 업로드 (#54), COM-01 피드 (#55)
- [x] COM-02 자랑 글 (#56), COM-04 게시글 상세 (#57)
- [x] COM-07 댓글 (#58), COM-08 좋아요 (#59)

### 3. P0 프론트엔드
- [x] 프론트 공통 기반 (레이아웃, 라우터, 공통 컴포넌트) — FE-00
- [x] v2 메뉴 (레시피 · 내 재료 · 커뮤니티 · 랭킹), v1 화면 삭제 (#48)
- [x] 로그인·회원가입 화면, JWT 인터셉터
- [x] 레시피 목록 (첫 화면)
- [x] 레시피 상세 (#18)
- [x] 내 재료 칩 화면 (분류별 칩·N일째·×N·빈 칩·먼저 쓸 재료 하단 바) (#50)
- [x] 칩 메뉴·되돌리기 토스트·빈 칩 다시 넣기 (#52)
- [x] 재료 넣기 창 그룹 검색 (#51)
- [x] 캡처 업로드·인식 확인 화면
- [x] 추천 결과(한 문장 요청 입력 포함)·요리 완료 화면
- [x] 피드·자랑 글·게시글 상세·댓글·좋아요
- [x] 점수 변화 토스트 (게이지는 SCR-02 P1)

### 4. P1 기능
- [x] 지역 랭킹 (SCR-04)
- [x] 뱃지, 주간 점수 확정 (SCR-03, BAT-03)
- [x] 장보기 메모, 쇼핑몰 검색 링크 (REC-08)
- [x] 나눔 게시판 (COM-05·06)
- [x] 나눔 1:1 채팅, 채팅방 삭제 (COM-10)
- [x] 레시피 좋아요·즐겨찾기 (REC-04)
- [x] 레시피 공유 글 (COM-03)
- [x] 팔로우·요청 승인 (COM-09)
- [x] 사용자 프로필(점수·글), 계정 공개 여부 (AUTH-05, AUTH-03 일부)
- [x] 프로필 수정 (AUTH-03)
- [x] 비밀번호 변경 (AUTH-03)
- [x] 회원 탈퇴 (AUTH-04)
- [ ] 요리 완료 취소·등록 취소 (INV-07), 특정 재료 추천 (REC-06)
- [x] 점수 게이지·요일별 점수·점수 내역 (SCR-02)
- [x] 알림 (NOTI-01·02)
- [x] 캡처 원본 삭제 배치 (BAT-04, `purge_capture_images`)

### 5. 평가·시연
- [ ] 인식 정확도, 추천 성과(노출 → 클릭 → 완료), 요청 문장 추천의 검색·생성 단계 평가, LLM 검증 오류·대체 비율 측정
- [ ] 로컬 시연 시나리오 준비 (배치 명령 실행 포함)
- [ ] 회고 및 서비스 소개용 README 재작성

### 6. 확장
- [ ] 클라우드 배포 (웹·DB(pgvector)·배치 스케줄러·외부 이미지 저장소)
- [ ] 대화형 챗봇, 소셜 로그인 등 (기획서 8장)