from django.db import models

# 양념 분류 이름 (먼저 쓸 재료·추천 계산에서 빼고, 내 재료에서는 "계속 있음"으로 표시)
# 분류 이름이 '소스·양념'으로 바뀌면 여기만 고침 (inventory·recipes가 이 값을 씀)
SEASONING_CATEGORY = "음료·소스·양념"


# fixture에서 재료 그룹을 이름으로 찾음 (DB마다 그룹 번호가 달라서)
class IngredientGroupManager(models.Manager):
    def get_by_natural_key(self, group_name):
        return self.get(group_name=group_name)


# 보관 기준 일수 기본값 (시드에 값이 없는 그룹용)
DEFAULT_KEEP_DAYS = 14


# 재료 그룹 (레시피 매칭 단위)
class IngredientGroup(models.Model):
    """
    레시피에서 서로 대체 가능한 재료를 묶는 단위입니다.

    - group_id: 재료 그룹 식별자
    - group_name: 그룹명 (예: 우유)
    - category: 상위 분류 (예: 채소·과일, 육류, 유제품·계란, 음료·소스·양념)
    - icon: 재료 그림 키 (예: milk, 없으면 NULL → 분류 기본 그림)
    - is_featured: 비회원 시작 화면 기본 칩 여부 (기본값: False)
    - keep_days: 보관 기준 일수 (먼저 쓸 재료 순서를 정할 때만 사용)
      소비기한이 아니므로 화면과 API에 내보내지 않음
    - created_at: 생성 시각
    """

    # 필드 정의
    group_id = models.BigAutoField(primary_key=True)
    group_name = models.CharField(max_length=50, unique=True)
    category = models.CharField(max_length=30)

    # 그림이 없으면 NULL로 두고 분류 기본 그림을 사용 (데이터 명세서 기준)
    icon = models.CharField(max_length=30, null=True, blank=True)  # noqa: DJ001

    is_featured = models.BooleanField(default=False)
    keep_days = models.PositiveSmallIntegerField(default=DEFAULT_KEEP_DAYS)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = IngredientGroupManager()

    # 데이터베이스 정의
    class Meta:
        db_table = "ingredient_group"
        ordering = ["category", "group_name"]

    def __str__(self):
        return self.group_name

    # fixture에 번호 대신 그룹명으로 저장
    def natural_key(self):
        return (self.group_name,)


# 표준 재료 (소비기한 관리 단위)
class Ingredient(models.Model):
    """
    재고에 등록되는 실제 재료이자 소비기한 기준값의 단위입니다.
    소비기한이나 기본 보관 위치가 다르면 다른 재료로 나눕니다 (예: 우유 / 저지방우유 / 멸균우유).

    - ingredient_id: 표준 재료 식별자
    - group: 재료 그룹 (레시피 매칭에 사용, DB 컬럼명: group_id)
    - ingredient_name: 표준 재료명 (예: 저지방우유)
    - default_storage: 기본 보관 위치 (fridge / freezer / room)
    - fridge_days: 냉장 보관 시 소비기한 일수 (NULL이면 냉장 보관 불가)
    - freezer_days: 냉동 보관 시 소비기한 일수 (NULL이면 냉동 보관 불가)
    - room_days: 실온 보관 시 소비기한 일수 (NULL이면 실온 보관 불가)
    - opened_days: 개봉 후 소비기한 일수 (개봉 개념이 없으면 NULL)
    - thawed_days: 냉동에서 꺼낸 뒤(해동) 냉장·실온 소비기한 일수 (NULL이면 1일)
    - expiry_basis: 기준값 출처 (mfds_ref / general / adjusted)
    - quantity_mode: 수량 관리 방식 (count / amount / presence)
    - default_unit: 표준 단위 (개 / g / ml, presence 재료는 NULL)
    - created_at: 생성 시각
    - updated_at: 수정 시각 (기준값 보정 추적용)
    """

    # 선택지 정의
    class Storage(models.TextChoices):
        FRIDGE = "fridge", "냉장"
        FREEZER = "freezer", "냉동"
        ROOM = "room", "실온"

    class ExpiryBasis(models.TextChoices):
        MFDS_REF = "mfds_ref", "식약처 참고값"
        GENERAL = "general", "일반 보관 기준"
        ADJUSTED = "adjusted", "사용 이력으로 보정"

    class QuantityMode(models.TextChoices):
        COUNT = "count", "개수"
        AMOUNT = "amount", "양"
        PRESENCE = "presence", "있음/없음"

    # 필드 정의
    ingredient_id = models.BigAutoField(primary_key=True)
    group = models.ForeignKey(
        IngredientGroup,
        on_delete=models.PROTECT,
        related_name="ingredients",
    )
    ingredient_name = models.CharField(max_length=50, unique=True)
    default_storage = models.CharField(max_length=10, choices=Storage.choices)

    # 보관방식이 맞지 않으면 NULL (예 : 계란 냉동) -> 그 보관 위치로 옮길 수 없음
    fridge_days = models.PositiveSmallIntegerField(null=True, blank=True)
    freezer_days = models.PositiveSmallIntegerField(null=True, blank=True)
    room_days = models.PositiveSmallIntegerField(null=True, blank=True)
    opened_days = models.PositiveSmallIntegerField(null=True, blank=True)
    thawed_days = models.PositiveSmallIntegerField(null=True, blank=True)

    expiry_basis = models.CharField(max_length=10, choices=ExpiryBasis.choices)
    quantity_mode = models.CharField(max_length=10, choices=QuantityMode.choices)

    # presence 재료(양념류)는 단위가 없어 NULL (데이터 명세서 기준)
    default_unit = models.CharField(max_length=5, null=True, blank=True)  # noqa: DJ001

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "ingredient"
        ordering = ["ingredient_name"]

    def __str__(self):
        return self.ingredient_name


# 상품명 → 표준 재료 매핑 사전
class ProductAlias(models.Model):
    """
    캡처에서 인식된 상품명을 표준 재료로 매핑하는 사전입니다.
    사용자가 확인 화면에서 확정한 매핑을 누적하여 정규화 정확도를 점진적으로 개선합니다.
    이후 임베딩 유사도 기반 정규화의 학습 및 평가 데이터로 활용합니다.

    - alias_id: 매핑 식별자
    - alias_text: 정제된 상품명 (예: 곰곰 무항생제 대란 30구)
    - ingredient: 매핑된 표준 재료 (DB 컬럼명: ingredient_id)
    - source: 매핑 출처 (seed: 초기 구축 / llm: LLM 제안 / user: 사용자 확정)
    - confirmed_count: 사용자 확정 횟수 (기본값: 0)
    - created_at: 생성 시각
    """

    # 선택지 정의
    class Source(models.TextChoices):
        SEED = "seed", "초기 구축"
        LLM = "llm", "llm 제안"
        USER = "user", "사용자 확정"

    # 필드 정의
    alias_id = models.BigAutoField(primary_key=True)
    alias_text = models.CharField(max_length=200, unique=True)
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="aliases",
    )
    source = models.CharField(max_length=10, choices=Source.choices)
    confirmed_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "product_alias"
        ordering = ["alias_text"]

    def __str__(self):
        return f"{self.alias_text} -> {self.ingredient}"
