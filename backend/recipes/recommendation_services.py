"""
레시피 추천(REC-01)의 검색, 묶음 나누기, 저장, 응답입니다.
내 재료와 레시피 재료의 겹침으로 후보를 고르고, LLM이 그중에서 골라 이유를 씁니다.
LLM을 쓸 수 없으면 검색 순서 그대로 응답합니다.
한 문장 요청(trigger = query)은 요청 문장과 뜻이 가까운 레시피를 후보로 씁니다.
고른 재료로 추천(trigger = ingredient, REC-06)은 고른 재료가 들어가는 레시피만 후보로 씁니다.
"""

import json
import time

from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Min, Q
from django.utils import timezone
from pgvector.django import CosineDistance
from rest_framework.exceptions import Throttled

from common.exceptions import ExternalAPIError
from inventory.models import InventoryItem
from inventory.services import get_owned_group_ids, get_use_first_group_ids

from .models import (
    Recipe,
    RecipeCompletion,
    RecipeIngredient,
    RecommendationImpression,
    RecommendationRequest,
)
from .recommendation_llm import (
    INGREDIENT_PROMPT_VERSION,
    PROMPT_VERSION,
    QUERY_PROMPT_VERSION,
    build_llm_input,
    request_picks,
    validate_picks,
)
from .services import (
    LLM_MODEL,
    NOT_COUNTED_NAMES,
    EmbeddingError,
    annotate_owned,
    embed_text,
    get_text_hash,
)

# 검색 방식 버전 (recommendation_request.retrieval_version)
RETRIEVAL_VERSION = "overlap_v1"
QUERY_RETRIEVAL_VERSION = "hybrid_v1"
INGREDIENT_RETRIEVAL_VERSION = "ingredient_v1"

# 묶음마다 남길 후보 수
CANDIDATE_LIMIT = 10

# 뒤로 미룰 최근 완료 기록 수
RECENT_COMPLETION_COUNT = 5


# 묶음마다 화면에 보여 줄 레시피 수
SECTION_LIMIT = 3

# 한 문장 요청: LLM에 넘길 후보 수, 화면에 보여 줄 수, 하루 횟수
QUERY_CANDIDATE_LIMIT = 30
QUERY_LIMIT = 6
QUERY_DAILY_LIMIT = 30

# 고른 재료로 추천: LLM에 넘길 후보 수, 화면에 보여 줄 수
INGREDIENT_CANDIDATE_LIMIT = 20
INGREDIENT_LIMIT = 6

# 요청 점수 = 유사도 + 보유 비율 x 0.1 (0.2부터는 요청과 먼 레시피가 앞에 섞임)
OVERLAP_WEIGHT = 0.1

# 요청 문장 임베딩을 기다리는 시간 (LLM 15초와 합쳐 20초)
QUERY_EMBED_SECONDS = 5

# 요청 추천을 아예 할 수 없을 때의 안내
FAILED_MESSAGE = "추천을 불러오지 못했어요. 잠시 후 다시 시도해 주세요."

# LLM 없이 응답할 때 쓰는 추천 이유
DEFAULT_REASONS = {
    "use_first": "먼저 쓸 재료를 쓸 수 있는 레시피예요.",
    "ready_now": "지금 있는 재료로 바로 만들 수 있어요.",
    "one_more": "재료 하나만 더 있으면 만들 수 있어요.",
    "query": "요청과 비슷한 레시피예요.",
    "ingredient": "고른 재료가 들어가는 레시피예요.",
}


# 최근 완료한 레시피 (추천에서 뒤로 미룸)
def get_recent_completed_recipe_ids(user):
    """
    - user: 사용자 (User)
    - 반환: 최근 완료 기록 5건의 레시피 ID 집합 (set[int])
    """
    completions = RecipeCompletion.objects.filter(user=user, cancelled_at__isnull=True)
    completions = completions.order_by("-created_at")

    recipe_ids = set()
    for completion in completions[:RECENT_COMPLETION_COUNT]:
        recipe_ids.add(completion.recipe_id)
    return recipe_ids


# 레시피 하나가 들어갈 묶음 (한 레시피는 한 묶음에만)
def get_section(recipe):
    if recipe.use_first_used_cnt >= 1:
        return "use_first"
    if recipe.missing_cnt == 0:
        return "ready_now"
    return "one_more"


# 추천할 수 있는 레시피 전체에 보유·부족·먼저 쓸 재료 수를 붙임
def get_counted_recipes(owned_group_ids, use_first_group_ids):
    # 임베딩·원본 응답은 추천에 필요 없는 큰 컬럼이라 빼고 조회
    recipes = Recipe.objects.filter(is_recommendable=True, is_active=True)
    recipes = recipes.defer("embedding", "raw_payload")
    recipes = annotate_owned(recipes, owned_group_ids)
    return recipes.annotate(
        missing_cnt=F("total_cnt") - F("owned_cnt"),
        use_first_used_cnt=Count(
            "ingredients__group_id",
            filter=Q(ingredients__group_id__in=use_first_group_ids),
            distinct=True,
        ),
    )


# 재료 겹침 검색 + 세 묶음 나누기
def search_candidates(owned_group_ids, use_first_group_ids, pushed_back_ids):
    """
    보유 재료가 1개 이상이고 부족 재료가 1개 이하인 레시피를 세 묶음으로 나눕니다.
    부족 재료는 annotate_owned와 같은 기준(양념·물류 제외)으로 셉니다.

    - owned_group_ids: 보유 재료 그룹 ID 집합 (get_owned_group_ids 결과)
    - use_first_group_ids: 먼저 쓸 재료 그룹 ID 집합 (get_use_first_group_ids 결과)
    - pushed_back_ids: 뒤로 미룰 레시피 ID 집합 (최근 완료, 이전에 보여 준 레시피)
    - 반환: {"use_first": [레시피], "ready_now": [레시피], "one_more": [레시피]}
      레시피에는 owned_cnt, total_cnt, missing_cnt, use_first_used_cnt가 붙어 있음
    """
    recipes = get_counted_recipes(owned_group_ids, use_first_group_ids)
    recipes = recipes.filter(owned_cnt__gte=1, missing_cnt__lte=1)

    # 정렬 기준: 뒤로 미룰 레시피는 뒤 → 먼저 쓸 재료 많은 순 → 부족 적은 순 → 보유 많은 순
    # 튜플은 앞 값부터 비교하고 recipe_id가 겹치지 않아 맨 뒤의 레시피까지 비교하지 않음
    rows = []
    for recipe in recipes:
        row = (
            recipe.recipe_id in pushed_back_ids,
            -recipe.use_first_used_cnt,
            recipe.missing_cnt,
            -recipe.owned_cnt,
            recipe.recipe_id,
            recipe,
        )
        rows.append(row)
    rows.sort()

    sections = {
        "use_first": [],
        "ready_now": [],
        "one_more": [],
    }
    for row in rows:
        recipe = row[-1]
        section = get_section(recipe)
        if len(sections[section]) < CANDIDATE_LIMIT:
            sections[section].append(recipe)
    return sections


# 요청 문장 임베딩 (실패하면 None → 재료 겹침만으로 후보를 고름)
def get_query_vector(query):
    try:
        return embed_text(query, timeout=QUERY_EMBED_SECONDS)
    except EmbeddingError:
        return None


# 한 문장 요청 검색: 요청과의 유사도 + 재료 겹침
def search_query_candidates(query_vector, owned_group_ids, use_first_group_ids, pushed_back_ids):
    """
    부족 재료 수로 거르지 않습니다. (요청에 맞는 레시피는 대부분 2개 이상 부족함)

    - query_vector: 요청 문장 임베딩 (None이면 유사도를 0으로 보고 재료 겹침만 씀)
    - pushed_back_ids: 뒤로 미룰 레시피 ID 집합 (오늘 같은 요청에 보여 준 레시피)
    - 반환: 점수 높은 순 레시피 목록, similarity와 score가 붙어 있음
    """
    recipes = get_counted_recipes(owned_group_ids, use_first_group_ids)
    if query_vector is not None:
        recipes = recipes.annotate(distance=CosineDistance("embedding", query_vector))

    rows = []
    for recipe in recipes:
        # 임베딩이 없는 레시피는 distance가 None
        recipe.similarity = 0
        if query_vector is not None and recipe.distance is not None:
            recipe.similarity = 1 - recipe.distance
        recipe.score = recipe.similarity + OVERLAP_WEIGHT * (recipe.owned_ratio or 0)

        row = (
            recipe.recipe_id in pushed_back_ids,
            -recipe.score,
            recipe.recipe_id,
            recipe,
        )
        rows.append(row)
    rows.sort()

    candidates = []
    for row in rows[:QUERY_CANDIDATE_LIMIT]:
        candidates.append(row[-1])
    return candidates


# 고른 재료로 추천 검색: 고른 재료를 많이 쓰는 레시피부터 (REC-06)
def search_ingredient_candidates(
    picked_group_ids, owned_group_ids, use_first_group_ids, pushed_back_ids
):
    """
    고른 재료를 모두 쓰는 레시피는 드물어서, 하나라도 쓰면 후보에 넣고 많이 쓰는 순서로 보여 줍니다.
    부족 재료 수로도 거르지 않습니다. (재료가 몇 개 없어도 결과가 나오게)

    - picked_group_ids: 고른 재료 그룹 ID 목록
    - pushed_back_ids: 뒤로 미룰 레시피 ID 집합 (최근 완료, 오늘 같은 재료로 보여 준 레시피)
    - 반환: 고른 재료 많이 쓰는 순 → 부족 재료 적은 순 → 먼저 쓸 재료 많은 순 → 보유 많은 순
    """
    recipes = get_counted_recipes(owned_group_ids, use_first_group_ids)
    recipes = recipes.annotate(
        picked_cnt=Count(
            "ingredients__group_id",
            filter=Q(ingredients__group_id__in=picked_group_ids),
            distinct=True,
        )
    ).filter(picked_cnt__gte=1, total_cnt__gte=1)

    def sort_key(recipe):
        return (
            recipe.recipe_id in pushed_back_ids,
            -recipe.picked_cnt,
            recipe.missing_cnt,
            -recipe.use_first_used_cnt,
            -recipe.owned_cnt,
            recipe.recipe_id,
        )

    return sorted(recipes, key=sort_key)[:INGREDIENT_CANDIDATE_LIMIT]


# 한 문장 요청의 하루 횟수 확인 (저장된 기록을 세므로 서버를 다시 켜도 유지됨)
def check_query_limit(user):
    used_cnt = RecommendationRequest.objects.filter(
        user=user,
        trigger=RecommendationRequest.Trigger.QUERY,
        created_at__date=timezone.localdate(),
    ).count()
    if used_cnt >= QUERY_DAILY_LIMIT:
        raise Throttled(detail="오늘 요청 추천을 모두 사용했어요")


# 요청 시각의 시간대 (한국 시간)
def get_meal_slot(now=None):
    """
    - now: 기준 시각 (None이면 지금, 테스트용)
    - 반환: breakfast 05~10시 / lunch 10~14시 / snack 14~17시 / dinner 17~22시 / late_night 22~05시
    """
    if now is None:
        now = timezone.localtime()

    hour = now.hour
    if 5 <= hour < 10:
        return "breakfast"
    if 10 <= hour < 14:
        return "lunch"
    if 14 <= hour < 17:
        return "snack"
    if 17 <= hour < 22:
        return "dinner"
    return "late_night"


# 오늘 이미 보여 준 레시피 (새로 추천 받기에서 뒤로 미룸)
def get_shown_recipe_ids(user, query=None, picked_group_ids=None):
    """
    - query: 요청 문장 (있으면 같은 문장으로 보여 준 레시피만)
    - picked_group_ids: 고른 재료 그룹 ID 목록 (있으면 같은 재료로 보여 준 레시피만)
    """
    impressions = RecommendationImpression.objects.filter(
        user=user, created_at__date=timezone.localdate()
    )
    if query is not None:
        impressions = impressions.filter(request__query_text=query)
    if picked_group_ids is not None:
        impressions = impressions.filter(
            request__input_snapshot__picked_group_ids=sorted(picked_group_ids)
        )
    return set(impressions.values_list("recipe_id", flat=True))


# 먼저 쓸 재료 그룹과 가장 오래된 넣은 날짜 (응답의 use_first_groups)
def get_use_first_groups(user, use_first_group_ids):
    """
    - 반환: [{group_id, group_name, purchase_date}, ...] 오래된 날짜 순
    """
    rows = (
        InventoryItem.objects.filter(
            user=user,
            status=InventoryItem.Status.ACTIVE,
            ingredient__group_id__in=use_first_group_ids,
        )
        .values("ingredient__group_id", "ingredient__group__group_name")
        .annotate(oldest=Min("purchase_date"))
        .order_by("oldest", "ingredient__group__group_name")
    )

    groups = []
    for row in rows:
        group = {
            "group_id": row["ingredient__group_id"],
            "group_name": row["ingredient__group__group_name"],
            "purchase_date": row["oldest"].isoformat(),
        }
        groups.append(group)
    return groups


# 레시피 재료를 쓰이는 내 재료와 부족 재료로 나눔
def build_group_lists(ingredients, owned_group_ids, use_first_group_ids):
    """
    annotate_owned와 같은 기준입니다. (양념·물류 제외, 같은 그룹은 한 번만)

    - ingredients: 레시피 한 개의 재료 목록 (group을 같이 조회한 RecipeIngredient)
    - 반환: (used_groups, missing_groups)
      그룹이 없는 부족 재료는 group_id가 None이고 재료 이름을 씀
    """
    used_groups = []
    missing_groups = []
    seen = set()

    for item in ingredients:
        if item.is_seasoning or item.ingredient_name in NOT_COUNTED_NAMES:
            continue

        key = item.group_id or item.ingredient_name
        if key in seen:
            continue
        seen.add(key)

        if item.group_id in owned_group_ids:
            used = {
                "group_id": item.group_id,
                "group_name": item.group.group_name,
                "is_use_first": item.group_id in use_first_group_ids,
            }
            used_groups.append(used)
        else:
            name = item.ingredient_name
            if item.group is not None:
                name = item.group.group_name
            missing = {
                "group_id": item.group_id,
                "group_name": name,
            }
            missing_groups.append(missing)

    return used_groups, missing_groups


# 화면에 보여 줄 레시피: LLM이 고른 순서 → 모자라면 검색 순서로 채움
# 한 문장 요청은 LLM이 하나라도 골랐으면 채우지 않음 (요청과 안 맞는 레시피가 섞이지 않게)
def build_shown(cards_by_section, picks_by_section):
    """
    - cards_by_section: {묶음: [{"recipe", "used_groups", "missing_groups"}, ...]} 검색 순서
    - picks_by_section: {묶음: [{"recipe_id", "reason", "substitutes"}, ...]} 검증을 통과한 LLM 선택
      (LLM을 부르지 않았거나 실패했으면 빈 딕셔너리 → 검색 순서와 기본 문구 그대로)
    - 반환: [{"section", "rank", "card", "reason", "substitutes"}, ...] 묶음마다 SECTION_LIMIT개까지
      (한 문장 요청은 QUERY_LIMIT개, 고른 재료로 추천은 INGREDIENT_LIMIT개까지)
    """
    shown = []
    for section, cards in cards_by_section.items():
        card_by_recipe = {}
        for card in cards:
            card_by_recipe[card["recipe"].recipe_id] = card

        rows = []
        picked_ids = set()
        for pick in picks_by_section.get(section, []):
            row = {
                "card": card_by_recipe[pick["recipe_id"]],
                "reason": pick["reason"] or DEFAULT_REASONS[section],
                "substitutes": pick["substitutes"],
            }
            rows.append(row)
            picked_ids.add(pick["recipe_id"])

        # LLM이 덜 골랐으면 검색 순서로 채움 (이유는 기본 문구)
        limit = SECTION_LIMIT
        if section == "query":
            limit = len(rows) or QUERY_LIMIT
        elif section == "ingredient":
            limit = INGREDIENT_LIMIT
        for card in cards:
            if len(rows) >= limit:
                break
            if card["recipe"].recipe_id in picked_ids:
                continue
            row = {
                "card": card,
                "reason": DEFAULT_REASONS[section],
                "substitutes": [],
            }
            rows.append(row)

        for index, row in enumerate(rows):
            row["section"] = section
            row["rank"] = index + 1
            shown.append(row)
    return shown


# 추천 1회: 검색 → LLM 선택 → 요청·노출 저장
def create_recommendation(user, trigger, query=None, picked_groups=None):
    """
    LLM 호출(최대 15초)은 DB 트랜잭션 밖에서 하고, 저장만 한 트랜잭션으로 묶습니다.

    - user: 사용자 (User)
    - trigger: home(자동 추천) / refresh(새로 추천 받기, 오늘 보여 준 레시피는 뒤로)
      / query(한 문장 요청) / ingredient(고른 재료로 추천)
    - query: 요청 문장 (trigger가 query일 때만, 오늘 같은 문장으로 보여 준 레시피는 뒤로)
    - picked_groups: 고른 재료 그룹 목록 (ingredient일 때만, 오늘 같은 재료로 보여 준 레시피는 뒤로)
    - 반환: (추천 요청, 노출 목록)
    """
    is_query = trigger == RecommendationRequest.Trigger.QUERY
    if is_query:
        check_query_limit(user)

    started = time.monotonic()

    owned_group_ids = get_owned_group_ids(user)
    use_first_group_ids = get_use_first_group_ids(user)
    recent_recipe_ids = get_recent_completed_recipe_ids(user)
    meal_slot = get_meal_slot()

    is_embedding_failed = False
    if is_query:
        query_vector = get_query_vector(query)
        is_embedding_failed = query_vector is None
        # 요청 문장도 재고도 쓸 수 없으면 고를 근거가 없음
        if is_embedding_failed and not owned_group_ids:
            raise ExternalAPIError(FAILED_MESSAGE)
        recipes = search_query_candidates(
            query_vector,
            owned_group_ids,
            use_first_group_ids,
            get_shown_recipe_ids(user, query),
        )
        sections = {"query": recipes}
    elif picked_groups is not None:
        picked_group_ids = [group.group_id for group in picked_groups]
        recipes = search_ingredient_candidates(
            picked_group_ids,
            owned_group_ids,
            use_first_group_ids,
            recent_recipe_ids | get_shown_recipe_ids(user, picked_group_ids=picked_group_ids),
        )
        sections = {"ingredient": recipes}
    else:
        pushed_back_ids = set(recent_recipe_ids)
        if trigger == RecommendationRequest.Trigger.REFRESH:
            pushed_back_ids.update(get_shown_recipe_ids(user))
        sections = search_candidates(owned_group_ids, use_first_group_ids, pushed_back_ids)
    retrieval_ms = int((time.monotonic() - started) * 1000)

    # 추천 기준: 요청 문장 / 고른 재료 / 재고 없음 / 먼저 쓸 재료 기준 / 보유 재료 기준
    if is_query:
        basis = "query"
    elif picked_groups is not None:
        basis = "ingredient"
    elif not owned_group_ids:
        basis = "empty"
    elif use_first_group_ids:
        basis = "use_first"
    else:
        basis = "owned"

    # 후보 전체의 재료를 한 번에 조회해 레시피별로 모음
    candidate_ids = []
    for recipes in sections.values():
        for recipe in recipes:
            candidate_ids.append(recipe.recipe_id)

    ingredients_by_recipe = {}
    rows = RecipeIngredient.objects.filter(recipe_id__in=candidate_ids).select_related("group")
    for item in rows.order_by("sort_order"):
        ingredients_by_recipe.setdefault(item.recipe_id, []).append(item)

    # 후보마다 쓰이는 내 재료와 부족 재료를 붙임 (LLM 입력과 노출 저장에 같이 씀)
    # candidates는 검색 후보 기록 (묶음별 순서 그대로)
    cards_by_section = {}
    candidates = []
    for section, recipes in sections.items():
        cards = []
        for index, recipe in enumerate(recipes):
            used_groups, missing_groups = build_group_lists(
                ingredients_by_recipe.get(recipe.recipe_id, []),
                owned_group_ids,
                use_first_group_ids,
            )
            card = {
                "recipe": recipe,
                "used_groups": used_groups,
                "missing_groups": missing_groups,
            }
            if picked_groups is not None:
                # 이 레시피에 들어가는 고른 재료 (양념은 used_groups에 없어서 따로 셈)
                recipe_group_ids = {
                    item.group_id for item in ingredients_by_recipe.get(recipe.recipe_id, [])
                }
                card["picked_names"] = [
                    group.group_name
                    for group in picked_groups
                    if group.group_id in recipe_group_ids
                ]
            cards.append(card)

            candidate = {
                "recipe_id": recipe.recipe_id,
                "section": section,
                "rank": index + 1,
                "overlap_score": round(recipe.owned_cnt / recipe.total_cnt, 3),
            }
            if is_query:
                candidate["similarity"] = round(recipe.similarity, 3)
                candidate["score"] = round(recipe.score, 3)
            candidates.append(candidate)
        cards_by_section[section] = cards

    use_first_groups = get_use_first_groups(user, use_first_group_ids)

    # LLM 선택. 키가 없거나 후보가 0개(재고 없음 포함)면 부르지 않음
    llm_log = None
    picks_by_section = {}
    validation_errors = []
    if settings.LLM_API_KEY and candidates:
        is_home = not is_query and picked_groups is None
        llm_input = build_llm_input(
            meal_slot,
            use_first_groups,
            cards_by_section,
            query,
            picked_groups,
            section_limit=SECTION_LIMIT if is_home else None,
        )
        llm_log = request_picks(llm_input)
        if llm_log["picks"] is None:
            error = {
                "type": "llm_error",
                "message": llm_log["error"],
            }
            validation_errors.append(error)
        else:
            limit = SECTION_LIMIT
            if is_query:
                limit = QUERY_LIMIT
            elif picked_groups is not None:
                limit = INGREDIENT_LIMIT
            picks_by_section, validation_errors = validate_picks(llm_log["picks"], llm_input, limit)

    # 유효한 LLM 선택이 하나라도 있으면 success, 없으면 검색 결과 그대로 fallback
    status = RecommendationRequest.Status.FALLBACK
    for picks in picks_by_section.values():
        if picks:
            status = RecommendationRequest.Status.SUCCESS

    # 요리와 관계없는 요청이면 기록만 남기고 보여 주지 않음
    if llm_log is not None and llm_log["is_off_topic"]:
        status = RecommendationRequest.Status.OFF_TOPIC
        shown = []
    elif is_embedding_failed and status == RecommendationRequest.Status.FALLBACK:
        # 임베딩도 LLM도 못 쓰면 요청과 상관없는 레시피만 남음
        raise ExternalAPIError(FAILED_MESSAGE)
    else:
        shown = build_shown(cards_by_section, picks_by_section)

    if is_embedding_failed:
        validation_errors.append({"type": "embedding_error"})

    hash_source = {
        "use_first": sorted(use_first_group_ids),
        "owned": sorted(owned_group_ids),
        "meal_slot": meal_slot,
    }
    input_snapshot = {
        "basis": basis,
        "use_first_groups": use_first_groups,
        "owned_group_ids": sorted(owned_group_ids),
        "recent_completed_recipe_ids": sorted(recent_recipe_ids),
    }
    if picked_groups is not None:
        input_snapshot["picked_group_ids"] = sorted(picked_group_ids)  # 같은 재료인지 비교할 때 씀
        input_snapshot["picked_groups"] = [
            {"group_id": group.group_id, "group_name": group.group_name} for group in picked_groups
        ]

    # 요청 경로마다 다른 검색 방식과 프롬프트 버전
    retrieval_version, prompt_version = RETRIEVAL_VERSION, PROMPT_VERSION
    if is_query:
        retrieval_version, prompt_version = QUERY_RETRIEVAL_VERSION, QUERY_PROMPT_VERSION
    elif picked_groups is not None:
        retrieval_version = INGREDIENT_RETRIEVAL_VERSION
        prompt_version = INGREDIENT_PROMPT_VERSION

    recommendation = RecommendationRequest(
        user=user,
        trigger=trigger,
        meal_slot=meal_slot,
        query_text=query,
        input_snapshot=input_snapshot,
        inventory_hash=get_text_hash(json.dumps(hash_source)),
        retrieval_version=retrieval_version,
        candidates=candidates,
        status=status,
        retrieval_ms=retrieval_ms,
    )
    if validation_errors:
        recommendation.validation_errors = validation_errors
    if llm_log is not None:
        recommendation.llm_model = LLM_MODEL
        recommendation.prompt_version = prompt_version
        recommendation.llm_response = llm_log["response"]
        recommendation.llm_ms = llm_log["llm_ms"]
        recommendation.input_tokens = llm_log["input_tokens"]
        recommendation.output_tokens = llm_log["output_tokens"]

    # 요청과 노출은 함께 저장 (하나라도 실패하면 모두 취소)
    impressions = []
    with transaction.atomic():
        recommendation.save()

        for row in shown:
            recipe = row["card"]["recipe"]
            used_groups = row["card"]["used_groups"]

            used_items = []
            for group in used_groups:
                if group["is_use_first"]:
                    used_items.append(group["group_id"])

            features = {
                "section": row["section"],
                "owned_cnt": recipe.owned_cnt,
                "total_cnt": recipe.total_cnt,
                "use_first_used_cnt": recipe.use_first_used_cnt,
                "used_groups": used_groups,
                "missing_groups": row["card"]["missing_groups"],
                "substitutes": row["substitutes"],
                "picked_names": row["card"].get("picked_names", []),
            }
            impression = RecommendationImpression.objects.create(
                request=recommendation,
                user=user,
                recipe=recipe,
                rank=row["rank"],
                reason=row["reason"],
                used_items=used_items,
                features=features,
            )
            impressions.append(impression)

    return recommendation, impressions


# 추천에서 들어온 노출 찾기 (상세의 추천 이유, 요리 완료 연결에 같이 씀)
def find_impression(user, impression_id, recipe):
    """
    - impression_id: 화면이 보낸 노출 번호
    - recipe: 지금 보고 있는 레시피 (Recipe)
    - 반환: 내 노출이고 레시피도 같으면 그 노출, 아니면 None
    """
    return RecommendationImpression.objects.filter(
        impression_id=impression_id, user=user, recipe=recipe
    ).first()


# 추천 응답 (API 명세의 POST /recommendations/ 응답 모양)
def build_recommendation_result(recommendation, impressions):
    recipes = []
    for impression in impressions:
        recipe = impression.recipe
        features = impression.features
        card = {
            "impression_id": impression.impression_id,
            "rank": impression.rank,
            "section": features["section"],
            "recipe": {
                "recipe_id": recipe.recipe_id,
                "recipe_name": recipe.recipe_name,
                "image_url": recipe.image_url,
                "dish_type": recipe.dish_type,
                "source": recipe.source,
            },
            "reason": impression.reason,
            "used_groups": features["used_groups"],
            "use_first_used_cnt": features["use_first_used_cnt"],
            "owned_cnt": features["owned_cnt"],
            "total_cnt": features["total_cnt"],
            "missing_groups": features["missing_groups"],
            "substitutes": features.get("substitutes", []),
            "picked_names": features.get("picked_names", []),
        }
        recipes.append(card)

    return {
        "request_id": str(recommendation.request_id),
        "status": recommendation.status,
        "cache_hit": recommendation.cache_hit,
        "meal_slot": recommendation.meal_slot,
        "basis": recommendation.input_snapshot["basis"],
        "query": recommendation.query_text,
        "picked_groups": recommendation.input_snapshot.get("picked_groups", []),
        "use_first_groups": recommendation.input_snapshot["use_first_groups"],
        "recipes": recipes,
    }
