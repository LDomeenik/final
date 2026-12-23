"""
레시피 관련 수집·정제·저장 로직을 모아 둔 파일입니다.
import_recipes 명령이 이 함수들을 불러서 사용합니다.
"""

import hashlib
import json
import re
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.postgres.search import TrigramSimilarity
from django.db import transaction
from django.db.models import (
    Case,
    Count,
    Exists,
    F,
    FloatField,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Cast, Coalesce, NullIf
from pydantic import BaseModel
from rest_framework.exceptions import PermissionDenied

from accounts.follow_services import can_view_user, visible_author_condition
from ingredients.models import SEASONING_CATEGORY, IngredientGroup

from .models import EMBEDDING_DIMENSIONS, Recipe, RecipeIngredient, RecipeLike

API_URL = "https://openapi.foodsafetykorea.go.kr/api/{key}/COOKRCP01/json/{start}/{end}"
TIMEOUT_SECONDS = 30
RETRY_COUNT = 5
RETRY_WAIT_SECONDS = 3

STEP_COUNT = 20


# 이미지 주소를 https로 바꿈 (비어 있으면 None)
def to_https(url):
    url = url.strip()
    if not url:
        return None
    if url.startswith("http://"):
        return "https://" + url[len("http://") :]
    return url


# 조리 단계 문장 정리
def clean_step_text(text):
    # 원본 줄바꿈은 대부분 단어 사이라 공백으로 바꾸고, 겹친 공백은 하나로
    text = text.replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()

    # 앞의 번호 "1. " 제거 (순서는 order에 따로 저장)
    text = re.sub(r"^\d+\.\s*", "", text)

    # 끝에 붙은 잔여 문자 제거 ("건진다.a" → "건진다.")
    text = re.sub(r"\.[a-z]$", ".", text)
    return text


# MANUAL01~20을 [{order, text, image_url}] 배열로 (빈 단계 제외)
def build_steps(row):
    steps = []
    for number in range(1, STEP_COUNT + 1):
        text = clean_step_text(row.get(f"MANUAL{number:02d}", ""))
        if not text:
            continue

        image_url = to_https(row.get(f"MANUAL_IMG{number:02d}", ""))
        steps.append(
            {
                "order": len(steps) + 1,
                "text": text,
                "image_url": image_url,
            }
        )
    return steps


# API 한 행 → Recipe에 저장할 값
def build_recipe_fields(row):
    return {
        "recipe_name": row["RCP_NM"].strip(),
        "cooking_method": row["RCP_WAY2"].strip() or None,
        "dish_type": row["RCP_PAT2"].strip() or None,
        "steps": build_steps(row),
        "image_url": to_https(row["ATT_FILE_NO_MAIN"]),
        "tip": row["RCP_NA_TIP"].strip() or None,
        "raw_payload": row,
    }


# COOKRCP01 호출이 실패했거나 정상 응답이 아닐 때
class RecipeApiError(Exception):
    pass


# 응답 코드가 정상이 아닐 때 (인증키 오류처럼 다시 해도 같은 결과라 재시도하지 않음)
class RecipeApiCodeError(RecipeApiError):
    pass


# 주소를 요청해 JSON으로 읽음
def request_json(url):
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError) as error:
        # 주소에 인증키가 들어 있어 메시지에 url은 넣지 않음
        raise RecipeApiError(f"요청 실패: {error}") from error


# 응답에서 전체 건수와 행 목록을 꺼냄 (요청한 개수만큼 왔는지 확인)
def read_page(data, start, end):
    body = data.get("COOKRCP01", {})
    # 오류 응답은 RESULT가 서비스 이름 아래에 오지만, 맨 위에 올 때도 대비
    result = body.get("RESULT") or data.get("RESULT", {})
    if result.get("CODE") != "INFO-000":
        raise RecipeApiCodeError(f"{result.get('CODE')} {result.get('MSG')}")

    total_count = int(body["total_count"])
    rows = body.get("row", [])

    # 서버가 가끔 요청보다 적은 행(5건)만 돌려줘서 개수를 확인
    expected = min(end, total_count) - start + 1
    if len(rows) != expected:
        raise RecipeApiError(f"{expected}건을 요청했는데 {len(rows)}건만 받았습니다")
    return total_count, rows


# 한 구간(start~end) 수집, 실패하면 정해진 횟수만큼 다시 시도
def fetch_recipe_page(api_key, start, end):
    url = API_URL.format(key=api_key, start=start, end=end)
    last_error = None
    for _ in range(RETRY_COUNT):
        try:
            return read_page(request_json(url), start, end)
        except RecipeApiCodeError:
            raise
        except RecipeApiError as error:
            last_error = error
            time.sleep(RETRY_WAIT_SECONDS)
    raise RecipeApiError(f"{RETRY_COUNT}번 시도했지만 실패했습니다: {last_error}")


# 한 행 저장: 없으면 추가, 바뀐 값이 있을 때만 갱신
# 반환값: "created" / "updated" / "unchanged"
def save_recipe(row):
    fields = build_recipe_fields(row)
    recipe = Recipe.objects.filter(
        source=Recipe.Source.PUBLIC,
        source_recipe_id=row["RCP_SEQ"],
    ).first()

    if recipe is None:
        # 추천 후보 여부는 새로 만들 때만 정함 (재료 매칭 결과로 바꾼 값을 덮어쓰지 않도록)
        Recipe.objects.create(
            source=Recipe.Source.PUBLIC,
            source_recipe_id=row["RCP_SEQ"],
            is_recommendable=True,
            **fields,
        )
        return "created"

    changed = False
    for name, value in fields.items():
        if getattr(recipe, name) != value:
            setattr(recipe, name, value)
            changed = True

    if not changed:
        return "unchanged"
    recipe.save()
    return "updated"


LLM_MODEL = "claude-haiku-5-5"
LLM_MAX_TOKENS = 8000

SPLIT_SYSTEM_PROMPT = """식품안전나라 레시피의 재료 원문을 재료 하나씩으로 나눕니다.

규칙
- 원문에 나온 순서대로, 재료 하나에 항목 하나를 만듭니다. 원문에 없는 재료는 만들지 않습니다.
- section: 재료가 속한 구분 제목 (예: 재료, 양념, 소스, 고명).
제목이 없으면 빈 문자열, 20자 이내.
- raw_text: 그 재료에 해당하는 원문 조각 그대로.
- ingredient_name: 분량과 괄호 설명을 뺀 재료 이름.
- amount_text: 분량 표기 그대로 (예: 100g(1/2개)). 없으면 빈 문자열.
- group_name: 아래 재료 그룹 목록에서 고른 이름 하나를 글자 그대로.
이름이 같으면 반드시 그 그룹을 고릅니다 (참기름 → 참기름).
같은 재료의 다른 이름·형태·손질 상태도 그 그룹입니다
(달걀 → 계란, 매실액 → 매실청, 튀김기름 → 식용유, 다진 양파 → 양파,
청주 → 맛술, 정종 → 맛술, 조청 → 올리고당, 영콘 → 옥수수).
여러 재료를 묶은 그룹도 있습니다
(호두 → 견과류, 아몬드 → 견과류, 호박씨 → 견과류, 크랜베리 → 건과일, 파 → 대파).
가루·기름으로 가공된 양념은 원재료 그룹에 넣지 않습니다
(파프리카 가루, 고추기름).
이름이 비슷해도 다른 재료로 보고 빈 문자열로 둡니다
(발사믹식초, 두부면, 무순, 아몬드가루, 생강청).
물·육수·쌀뜨물 같은 국물 재료는 빈 문자열.
목록에 해당하는 재료가 전혀 없을 때만 빈 문자열.
- is_seasoning: 소금·간장·설탕·식용유·후추처럼 맛을 내는
양념이면 true, 요리의 주재료면 false.

재료 그룹 목록
"""


# LLM이 돌려줄 재료 한 줄
class SplitIngredient(BaseModel):
    section: str
    raw_text: str
    ingredient_name: str
    amount_text: str
    group_name: str
    is_seasoning: bool


# LLM 응답 전체
class SplitResult(BaseModel):
    ingredients: list[SplitIngredient]


# 재료 분리 호출이 끝까지 가지 못했을 때
class RecipeSplitError(Exception):
    pass


# 프롬프트에 붙일 그룹 이름 목록 (한 줄에 하나)
def build_group_text():
    names = IngredientGroup.objects.order_by("group_name").values_list("group_name", flat=True)
    return "\n".join(names)


# 레시피 한 건의 재료 원문을 LLM으로 재료별로 나눔
def split_recipe_text(client, group_text, recipe_name, parts_text):
    response = client.messages.parse(
        model=LLM_MODEL,
        max_tokens=LLM_MAX_TOKENS,
        system=SPLIT_SYSTEM_PROMPT + group_text,
        messages=[
            {
                "role": "user",
                "content": f"메뉴명: {recipe_name}\n재료 원문:\n{parts_text}",
            }
        ],
        output_format=SplitResult,
    )
    # 응답이 중간에 끊기거나 거절되면 일부만 저장하지 않도록 오류로 처리
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise RecipeSplitError(f"분리 실패: {response.stop_reason}")
    return response.parsed_output.ingredients


# 그룹 이름 → 그룹 (저장할 때 이름으로 찾기 위함)
def build_group_map():
    group_map = {}
    for group in IngredientGroup.objects.all():
        group_map[group.group_name] = group
    return group_map


# LLM이 나눈 재료를 recipe_ingredient에 저장 (LLM이 만든 기존 행은 지우고 다시 넣음)
# 반환값: 저장한 행 수
def save_recipe_ingredients(recipe, rows, group_map):
    saved = 0
    with transaction.atomic():
        recipe.ingredients.filter(match_source=RecipeIngredient.MatchSource.LLM).delete()
        for row in rows:
            name = row.ingredient_name.strip()
            if not name:
                continue

            # 목록에 없는 그룹명은 버리고, 비웠어도 재료명이 그룹명과 같으면 그 그룹
            group = group_map.get(row.group_name) or group_map.get(name)

            # 양념 여부는 그룹 분류로 정하고, 그룹이 없을 때만 LLM 판단을 씀
            if group is None:
                is_seasoning = row.is_seasoning
            else:
                is_seasoning = group.category == SEASONING_CATEGORY

            saved += 1
            RecipeIngredient.objects.create(
                recipe=recipe,
                group=group,
                section=row.section.strip()[:20] or None,
                raw_text=row.raw_text.strip()[:100],
                ingredient_name=name[:50],
                amount_text=row.amount_text.strip()[:50] or None,
                is_seasoning=is_seasoning,
                match_source=RecipeIngredient.MatchSource.LLM,
                sort_order=saved,
            )
    return saved


# 보유 여부를 따지지 않는 재료 (집에 늘 있거나 따로 만드는 국물)
NOT_COUNTED_NAMES = {
    "물",
    "얼음",
    "육수",
    "닭육수",
    "다시마국물",
    "탄산수",
}


# 추천 후보 여부를 다시 계산해 저장
# 주재료(양념과 물 등을 뺀 재료) 중 그룹을 못 찾은 것이 절반 이상이거나, 주재료가 없으면 후보에서 뺌
def update_recommendable(recipe):
    main_total = 0
    main_unmatched = 0
    for item in recipe.ingredients.all():
        if item.is_seasoning or item.ingredient_name in NOT_COUNTED_NAMES:
            continue
        main_total += 1
        if item.group_id is None:
            main_unmatched += 1

    recommendable = main_total > 0 and main_unmatched * 2 < main_total
    if recipe.is_recommendable != recommendable:
        recipe.is_recommendable = recommendable
        recipe.save(update_fields=["is_recommendable", "updated_at"])
    return recommendable


EMBEDDING_MODEL = "gemini-embedding-2"


# 임베딩을 만들지 못했을 때 (키가 없는 환경 포함)
class EmbeddingError(Exception):
    pass


# 임베딩할 글: 메뉴명 / 요리 종류 / 재료명 목록
def build_embedding_text(recipe):
    parts = [recipe.recipe_name]
    if recipe.dish_type:
        parts.append(recipe.dish_type)

    names = []
    for item in recipe.ingredients.all():
        names.append(item.ingredient_name)
    if names:
        parts.append(", ".join(names))
    return " / ".join(parts)


# 글이 바뀌었는지 비교할 해시
def get_text_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# 글 하나를 임베딩 (레시피와 요청 문장에 같이 씀)
def embed_text(text, timeout=TIMEOUT_SECONDS):
    if not settings.EMBEDDING_API_KEY or not settings.EMBEDDING_BASE_URL:
        raise EmbeddingError("EMBEDDING_API_KEY 또는 EMBEDDING_BASE_URL이 .env에 없습니다.")

    body = {
        "content": {
            "parts": [
                {
                    "text": text,
                }
            ],
        },
        "outputDimensionality": EMBEDDING_DIMENSIONS,
    }
    request = Request(
        f"{settings.EMBEDDING_BASE_URL}/models/{EMBEDDING_MODEL}:embedContent",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": settings.EMBEDDING_API_KEY,
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            values = json.loads(response.read().decode("utf-8"))["embedding"]["values"]
    except (OSError, ValueError, KeyError) as error:
        raise EmbeddingError(f"임베딩 호출 실패: {error}") from error

    if len(values) != EMBEDDING_DIMENSIONS:
        raise EmbeddingError(f"{EMBEDDING_DIMENSIONS}차원이 아닙니다: {len(values)}차원")
    return values


# 실패하면 정해진 횟수만큼 다시 시도 (레시피를 한꺼번에 임베딩할 때)
def embed_text_with_retry(text):
    last_error = None
    for _ in range(RETRY_COUNT):
        try:
            return embed_text(text)
        except EmbeddingError as error:
            last_error = error
            time.sleep(RETRY_WAIT_SECONDS)
    raise EmbeddingError(f"{RETRY_COUNT}번 시도했지만 실패했습니다: {last_error}")


# 비공개 계정이 공유한 레시피를 뺀 조회 조건 (공공 레시피는 작성자가 없어 모두에게 보임)
def visible_recipe_condition(user):
    return Q(author__isnull=True) | visible_author_condition(user)


# 레시피 한 건을 볼 수 있는지 확인 (위 조건과 같은 기준, 볼 수 없으면 403)
def check_recipe_visible(user, recipe):
    if recipe.author is not None and not can_view_user(user, recipe.author):
        raise PermissionDenied("비공개 계정의 레시피예요")


# 레시피 검색 (메뉴명 + 재료명 + 재료 그룹명)
def search_recipes(recipes, q):
    """
    띄어 쓴 단어마다 찾아 모두 맞는 레시피만 남깁니다.

    - recipes: 검색할 레시피 (QuerySet)
    - q: 검색어 (예: "돼지고기 김치")
    - 반환: 메뉴명에 맞은 레시피 먼저, 그 안에서는 메뉴명이 비슷한 순 (QuerySet)
    """
    name_match = Q()
    all_match = Q()
    for word in q.split():
        # trigram_similar는 pg_trgm 기본 기준값(유사도 0.3 이상)을 씀
        in_name = Q(recipe_name__icontains=word) | Q(recipe_name__trigram_similar=word)

        # 재료는 포함 검색이면 "파"에 파프리카까지 걸려서 이름이 같은 것만
        matched_ingredients = RecipeIngredient.objects.filter(
            Q(ingredient_name=word) | Q(group__group_name=word)
        )
        in_ingredients = Q(recipe_id__in=matched_ingredients.values("recipe_id"))

        name_match &= in_name
        all_match &= in_name | in_ingredients

    return (
        recipes.filter(all_match)
        .annotate(
            name_rank=Case(When(name_match, then=Value(0)), default=Value(1)),
            similarity=TrigramSimilarity("recipe_name", q),
        )
        .order_by("name_rank", "-similarity", "recipe_id")
    )


# 레시피마다 "내 재료 N/M" 계산
def annotate_owned(recipes, owned_group_ids):
    """
    양념과 물·육수류를 뺀 재료로 보유 수를 셉니다. 같은 그룹이 여러 번 나와도 하나로 셉니다.

    - recipes: 계산할 레시피 (QuerySet)
    - owned_group_ids: 보유한 재료 그룹 ID 집합 (get_owned_group_ids 결과)
    - 반환: owned_cnt(N), total_cnt(M), owned_ratio(N/M, M이 0이면 NULL)를 붙인 QuerySet
    """
    counted = Q(ingredients__is_seasoning=False) & ~Q(
        ingredients__ingredient_name__in=NOT_COUNTED_NAMES
    )
    owned = counted & Q(ingredients__group_id__in=owned_group_ids)
    no_group = counted & Q(ingredients__group_id__isnull=True)

    recipes = recipes.annotate(
        owned_cnt=Count("ingredients__group_id", filter=owned, distinct=True),
        # 그룹이 있는 재료는 그룹으로, 없는 재료는 이름으로 셈
        total_cnt=Count("ingredients__group_id", filter=counted, distinct=True)
        + Count("ingredients__ingredient_name", filter=no_group, distinct=True),
    )
    return recipes.annotate(
        owned_ratio=Cast(F("owned_cnt"), FloatField()) / NullIf(F("total_cnt"), 0),
    )


# 레시피마다 좋아요 수와 내가 눌렀는지
def annotate_likes(recipes, user):
    """
    재료를 세는 조인과 곱해지지 않도록 서브쿼리로 따로 셉니다.

    - recipes: 계산할 레시피 (QuerySet)
    - user: 보는 사람 (비회원이면 is_liked는 모두 False)
    - 반환: like_cnt, is_liked를 붙인 QuerySet
    """
    likes = RecipeLike.objects.filter(recipe=OuterRef("pk"))
    counts = likes.order_by().values("recipe").annotate(cnt=Count("pk")).values("cnt")
    return recipes.annotate(
        like_cnt=Coalesce(Subquery(counts), 0, output_field=IntegerField()),
        is_liked=Exists(likes.filter(user_id=user.pk)),
    )


# 레시피 상세의 재료마다 보유 여부를 붙임
def set_owned_status(ingredients, owned_group_ids):
    """
    annotate_owned와 같은 기준이라 "없음" 수와 "내 재료 N/M"이 맞습니다.

    - ingredients: 레시피 재료 목록 (이 객체들에 owned_status를 붙임)
    - owned_group_ids: 보유한 재료 그룹 ID 집합 (get_owned_group_ids 결과)
    - owned_status: unknown(물·육수류) / owned(보유) / missing(없음, 그룹 없는 재료 포함)
    """
    for item in ingredients:
        if item.ingredient_name in NOT_COUNTED_NAMES:
            item.owned_status = "unknown"
        elif item.group_id in owned_group_ids:
            item.owned_status = "owned"
        else:
            item.owned_status = "missing"
