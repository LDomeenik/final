import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from pgvector.django import HnswIndex, VectorField

from ingredients.models import IngredientGroup

# 임베딩 모델(gemini-embedding-2)에 요청하는 차원, 바꾸면 마이그레이션 필요
EMBEDDING_DIMENSIONS = 1536


# 레시피 (공공 / 사용자 공유)
class Recipe(models.Model):
    """
    추천 후보인 공공 레시피와 사용자가 공유한 레시피를 같은 구조로 저장합니다.

    - recipe_id: 레시피 식별자
    - source: 출처 (public: COOKRCP01 / user: 사용자 공유)
    - source_recipe_id: 원본 레시피 일련번호 (RCP_SEQ, 사용자 레시피는 NULL)
    - author: 작성자 (공공 레시피는 NULL, DB 컬럼명: author_id)
    - recipe_name: 메뉴명
    - cooking_method: 조리 방법 (끓이기, 볶기 등)
    - dish_type: 요리 종류 (반찬, 국&찌개, 후식, 일품, 밥 등)
    - steps: 조리 순서 [{order, text, image_url}]
    - image_url: 대표 이미지 (https로 저장)
    - servings: 기준 인분 (기본값: 1)
    - tip: 조리 팁
    - raw_payload: 원본 API 응답 (공공 레시피만)
    - is_recommendable: RAG 추천 후보 여부 (공공 기본 TRUE, 사용자는 MVP에서 FALSE)
    - is_active: 사용 여부 (기본값: True)
    - embedding: 레시피 임베딩 (메뉴명 / 요리 종류 / 재료명 목록)
    - embedding_model: 임베딩 모델명
    - embedding_text_hash: 임베딩한 글의 SHA-256 해시 (바뀐 레시피만 다시 임베딩)
    - created_at: 생성 시각
    - updated_at: 수정 시각
    """

    # 선택지 정의
    class Source(models.TextChoices):
        PUBLIC = "public", "공공"
        USER = "user", "사용자"

    # 필드 정의
    recipe_id = models.BigAutoField(primary_key=True)
    source = models.CharField(max_length=10, choices=Source.choices)

    # 사용자 레시피는 원본 번호가 없어 NULL (데이터 명세서 기준)
    source_recipe_id = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recipes",
    )
    recipe_name = models.CharField(max_length=100)

    # 공공 데이터에 값이 비어 있을 수 있어 NULL 허용
    cooking_method = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    dish_type = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001

    steps = models.JSONField(default=list)
    image_url = models.CharField(max_length=300, null=True, blank=True)  # noqa: DJ001
    servings = models.PositiveSmallIntegerField(default=1)
    tip = models.TextField(null=True, blank=True)  # noqa: DJ001
    raw_payload = models.JSONField(null=True, blank=True)

    # 기본값을 두지 않음 → 적재·작성 코드에서 출처에 맞게 꼭 지정
    is_recommendable = models.BooleanField()
    is_active = models.BooleanField(default=True)

    # 임베딩 전이거나 키가 없는 환경에서는 NULL
    embedding = VectorField(dimensions=EMBEDDING_DIMENSIONS, null=True, blank=True)
    embedding_model = models.CharField(max_length=50, null=True, blank=True)  # noqa: DJ001
    embedding_text_hash = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "recipe"
        ordering = ["recipe_id"]
        indexes = [
            # 레시피 검색(메뉴명 유사도)용, pg_trgm은 ingredients 0003에서 활성화
            GinIndex(
                fields=["recipe_name"],
                opclasses=["gin_trgm_ops"],
                name="idx_recipe_name_trgm",
            ),
            # 요청 문장과 뜻이 가까운 레시피 검색용 (코사인 거리)
            HnswIndex(
                fields=["embedding"],
                opclasses=["vector_cosine_ops"],
                name="idx_recipe_embedding",
            ),
        ]
        constraints = [
            # 공공 레시피만 원본 번호로 중복 방지 (다시 수집하면 갱신)
            models.UniqueConstraint(
                fields=["source", "source_recipe_id"],
                condition=models.Q(source="public"),
                name="uq_recipe_public_source_id",
            ),
        ]

    def __str__(self):
        return self.recipe_name


# 레시피 재료 (레시피 1개의 재료 1개 = 행 1개)
class RecipeIngredient(models.Model):
    """
    레시피 재료를 재료 그룹과 연결해 보유 재료 계산, 추천 후보 검색, 완료 체크에 사용합니다.
    분량은 숫자로 바꾸지 않고 화면 표시용 원문 텍스트로만 보존합니다.

    - recipe_ingredient_id: 레시피 재료 식별자
    - recipe: 레시피 (DB 컬럼명: recipe_id)
    - group: 매칭된 재료 그룹 (매칭 실패 시 NULL, DB 컬럼명: group_id)
    - section: 재료 구분 (주재료, 양념장, 고명 등)
    - raw_text: 원본 재료 문자열 (예: 양파 10g(3×1cm))
    - ingredient_name: 재료명 (예: 양파)
    - amount_text: 분량 텍스트 (예: 10g(3×1cm), 약간)
    - is_seasoning: 양념 여부 (기본값: False)
    - is_optional: 선택 재료 여부 (기본값: False)
    - match_source: 매칭 출처 (llm / manual / user)
    - sort_order: 표시 순서
    """

    # 선택지 정의
    class MatchSource(models.TextChoices):
        LLM = "llm", "LLM 매칭"
        MANUAL = "manual", "관리자 수정"
        USER = "user", "사용자 입력"

    # 필드 정의
    recipe_ingredient_id = models.BigAutoField(primary_key=True)
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="ingredients",
    )
    group = models.ForeignKey(
        IngredientGroup,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recipe_ingredients",
    )
    section = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    raw_text = models.CharField(max_length=100)
    ingredient_name = models.CharField(max_length=50)
    amount_text = models.CharField(max_length=50, null=True, blank=True)  # noqa: DJ001
    is_seasoning = models.BooleanField(default=False)
    is_optional = models.BooleanField(default=False)
    match_source = models.CharField(max_length=10, choices=MatchSource.choices)
    sort_order = models.PositiveSmallIntegerField()

    # 데이터베이스 정의
    class Meta:
        db_table = "recipe_ingredient"
        ordering = ["recipe", "sort_order"]
        indexes = [
            # 재료 그룹 겹침 점수 계산용
            models.Index(
                fields=["group", "recipe"],
                name="idx_recipe_ingredient_group",
            ),
        ]

    def __str__(self):
        return f"{self.recipe_id} · {self.ingredient_name}"


# 레시피 좋아요 (즐겨찾기 탭에 모아 보여 줌, REC-04)
class RecipeLike(models.Model):
    """
    사용자가 레시피에 누른 좋아요를 저장합니다. 취소하면 행을 지웁니다.

    - like_id: 좋아요 식별자
    - recipe: 레시피 (DB 컬럼명: recipe_id)
    - user: 누른 사용자 (DB 컬럼명: user_id)
    - created_at: 누른 시각
    """

    # 필드 정의
    like_id = models.BigAutoField(primary_key=True)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recipe_likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "recipe_like"
        constraints = [
            # 한 사람이 레시피 하나에 한 번만
            models.UniqueConstraint(fields=["recipe", "user"], name="uq_recipe_like_user"),
        ]

    def __str__(self):
        return f"{self.user_id} → {self.recipe_id}"


# 요리 완료 (레시피 1개를 요리한 기록 1회, REC-05)
class RecipeCompletion(models.Model):
    """
    요리 완료를 기록하고 재고 차감(consumed 이벤트)·점수의 기준으로 씁니다.
    피드 자랑 글(COM-02)과 "이번 주 요리한 날 N/4일" 진행이 이 기록을 사용합니다.

    - completion_id: 완료 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - recipe: 완료한 레시피 (DB 컬럼명: recipe_id)
    - request_key: 중복 제출 방지 키 (프론트가 완료 확인 화면을 열 때 만든 UUID)
    - use_first_used_cnt: 소진한 먼저 쓸 재료 수 (점수 사유·피드 배지 표시용)
    - impression: 추천에서 들어와 요리한 경우 그 추천 노출 (DB 컬럼명: impression_id, 아니면 NULL)
    - cancelled_at: 요리 완료를 취소한 시각 (INV-07, 취소하지 않았으면 NULL)
    - created_at: 완료 시각

    취소해도 행은 지우지 않으므로, 완료한 요리를 셀 때는 cancelled_at이 NULL인 행만 씁니다.
    """

    # 필드 정의
    completion_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recipe_completions",
    )
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.PROTECT,  # 레시피가 비활성화되어도 완료 기록은 유지
        related_name="completions",
    )
    request_key = models.UUIDField(unique=True)
    use_first_used_cnt = models.PositiveSmallIntegerField(default=0)
    impression = models.ForeignKey(
        "RecommendationImpression",  # 아래에서 정의하는 모델이라 이름으로 적음
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="completions",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "recipe_completion"
        ordering = ["-created_at"]
        indexes = [
            # 이번 주 요리한 날 계산용
            models.Index(fields=["user", "created_at"], name="idx_completion_user_created"),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.recipe_id} ({self.created_at:%Y-%m-%d})"


# 추천 요청 (RAG 추천 1회의 입력·검색·생성 기록, REC-01)
class RecommendationRequest(models.Model):
    """
    추천 1회의 입력(재고 스냅샷, 요청 문장), 검색 후보, LLM 응답을 함께 남깁니다.

    - request_id: 추천 요청 식별자 (UUID)
    - user: 사용자 (DB 컬럼명: user_id)
    - trigger: 요청 경로 (home / refresh / ingredient / query)
    - meal_slot: 시간대 (한국 시간 기준)
    - query_text: 요청 문장 (query만)
    - input_snapshot: 먼저 쓸 재료·보유 재료 그룹, 최근 완료 레시피
    - inventory_hash: 재고 조합 + 시간대 해시 (캐시 키, 지금은 값만 채움)
    - retrieval_version: 검색 방식 버전 (예: overlap_v1)
    - candidates: 검색 후보 목록
    - llm_model / prompt_version / llm_response / validation_errors: LLM 호출 기록
    - status: 처리 상태 (success / fallback / off_topic / failed)
    - cache_hit / cached_from: 캐시 사용 여부와 재사용한 원래 요청
    - retrieval_ms / llm_ms / input_tokens / output_tokens: 성능 지표
    - created_at: 요청 시각
    """

    # 선택지 정의
    class Trigger(models.TextChoices):
        HOME = "home", "자동 추천"
        REFRESH = "refresh", "새로 추천 받기"
        INGREDIENT = "ingredient", "특정 재료로 추천"
        QUERY = "query", "한 문장 요청"

    class MealSlot(models.TextChoices):
        BREAKFAST = "breakfast", "아침"
        LUNCH = "lunch", "점심"
        SNACK = "snack", "간식"
        DINNER = "dinner", "저녁"
        LATE_NIGHT = "late_night", "야식"

    class Status(models.TextChoices):
        SUCCESS = "success", "성공"
        FALLBACK = "fallback", "검색 결과로 대체"
        OFF_TOPIC = "off_topic", "요리와 무관한 요청"
        FAILED = "failed", "실패"

    # 필드 정의: 식별자·입력
    request_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recommendation_requests",
    )
    trigger = models.CharField(max_length=15, choices=Trigger.choices)
    meal_slot = models.CharField(  # noqa: DJ001
        max_length=10, choices=MealSlot.choices, null=True, blank=True
    )
    query_text = models.CharField(max_length=100, null=True, blank=True)  # noqa: DJ001
    input_snapshot = models.JSONField()
    inventory_hash = models.CharField(max_length=64)

    # 필드 정의: 검색·생성
    retrieval_version = models.CharField(max_length=20)
    candidates = models.JSONField(null=True, blank=True)
    llm_model = models.CharField(max_length=50, null=True, blank=True)  # noqa: DJ001
    prompt_version = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    llm_response = models.JSONField(null=True, blank=True)
    validation_errors = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices)

    # 필드 정의: 캐시·성능
    cache_hit = models.BooleanField(default=False)
    cached_from = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cache_uses",
    )
    retrieval_ms = models.PositiveIntegerField(null=True, blank=True)
    llm_ms = models.PositiveIntegerField(null=True, blank=True)
    input_tokens = models.PositiveIntegerField(null=True, blank=True)
    output_tokens = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "recommendation_request"
        ordering = ["-created_at"]
        indexes = [
            # 사용자별 요청 조회용
            models.Index(fields=["user", "created_at"], name="idx_request_user_time"),
            # 캐시 조회용
            models.Index(fields=["user", "inventory_hash", "created_at"], name="idx_request_cache"),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.trigger} · {self.status}"


# 추천 노출 (추천 요청 1회에서 보여 준 레시피 1개, REC-01)
class RecommendationImpression(models.Model):
    """
    노출 순위와 추천 이유를 남기고, 클릭 여부를 추천 성과 측정에 씁니다.

    - impression_id: 노출 식별자
    - request: 추천 요청 (DB 컬럼명: request_id, 이 FK의 기본 인덱스가 요청 단위 조회용)
    - user: 사용자 (DB 컬럼명: user_id)
    - recipe: 노출된 레시피 (DB 컬럼명: recipe_id)
    - rank: 묶음 안 노출 순위 (1부터)
    - reason: 추천 이유
    - used_items: 쓰이는 먼저 쓸 재료 그룹 ID 목록
    - features: 노출 시점 값 (묶음 section, 보유 수, 부족 재료 그룹 등)
    - is_clicked: 추천 카드에서 상세로 이동했는지
    - created_at: 노출 시각
    """

    # 필드 정의
    impression_id = models.BigAutoField(primary_key=True)
    request = models.ForeignKey(
        RecommendationRequest,
        on_delete=models.PROTECT,
        related_name="impressions",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recommendation_impressions",
    )
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.PROTECT,
        related_name="impressions",
    )
    rank = models.PositiveSmallIntegerField()
    reason = models.TextField(null=True, blank=True)  # noqa: DJ001
    used_items = models.JSONField(null=True, blank=True)
    features = models.JSONField(default=dict)
    is_clicked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "recommendation_impression"
        ordering = ["impression_id"]

    def __str__(self):
        return f"{self.request_id} · {self.rank} · {self.recipe_id}"
