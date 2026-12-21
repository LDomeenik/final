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
    - created_at: 완료 시각

    (impression_id는 recommendation_impression 테이블이 생길 때 추가, REC-01)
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
