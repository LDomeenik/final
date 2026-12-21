"""
캡처 인식(INV-01) 계산·저장 로직입니다.
"""

import re

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError

from ingredients.models import Ingredient, ProductAlias

from .llm import RecognizeError, call_vision_llm
from .models import Capture, CaptureItem
from .prompts import PROMPT_VERSION
from .schemas import RecognizedCapture

# 상품명 끝의 개수 (쉼표·하이픈 뒤의 "1개", "2팩", "1개입" 등)
# 쿠팡은 상품명 줄 끝에 옵션 개수를 붙여서, 같은 상품도 개수만 다르게 나옴
TRAILING_COUNT = re.compile(r"\s*[,\-]\s*\d+\s*(?:개입|개|팩|봉|입|병|캔|세트|박스|묶음)$")
SPACES = re.compile(r"\s+")

# 재료 이름 찾기용: 브랜드 괄호, 단어 경계 글자
BRAND = re.compile(r"\[[^\]]*\]")
WORD_EDGE = re.compile(r"[\s,()/·]")


# 상품명 다듬기: 상품 별칭(product_alias) 비교와 중복 판정에 쓰는 값
def normalize_product_name(raw):
    """
    - raw: LLM이 옮긴 상품명 원문
    - 반환: 띄어쓰기를 한 칸으로 줄이고, 끝의 개수를 (여러 번이면 모두) 뗀 상품명
            다 떼고 나면 빈 글자가 되는 경우는 띄어쓰기만 정리한 값
    """

    name = SPACES.sub(" ", raw).strip()
    trimmed = name
    while True:
        shorter = TRAILING_COUNT.sub("", trimmed)
        if shorter == trimmed:
            break
        trimmed = shorter
    return trimmed or name


# 상품명 → 표준 재료 이름 (상품명 안에 들어 있는 재료 이름 중 하나, 없으면 None)
def match_ingredient_name(product_name, ingredient_names):
    """
    - product_name: 상품명 원문
    - ingredient_names: 표준 재료 이름 목록
    - 반환: 고른 재료 이름 또는 None

    규칙 (실험 캡처 13장의 상품명으로 정함)
    - pg_trgm 유사도는 "무항생제 → 무", "떡갈비 → 떡"처럼 잘못 골라서 쓰지 않음
    - 브랜드 괄호([풀무원] 등)는 지우고 봄
    - 긴 이름 먼저 (소고기등심 > 소고기), 길이가 같으면 뒤에 나온 이름 (우유 듬뿍 식빵 → 식빵)
    - 한 글자 이름(무·밤·떡 등)은 앞뒤가 띄어쓰기·쉼표·괄호인 따로 떨어진 단어일 때만
    """

    text = f" {BRAND.sub(' ', product_name)} "
    best = None  # ((이름 길이, 위치), 이름)
    for name in ingredient_names:
        if not name:
            continue
        for found in re.finditer(re.escape(name), text):
            if len(name) == 1 and not (
                WORD_EDGE.match(text[found.start() - 1]) and WORD_EDGE.match(text[found.end()])
            ):
                continue
            key = (len(name), found.start())
            if best is None or key > best[0]:
                best = (key, name)
    return best[1] if best else None


# 상품명 목록 → 표준 재료 목록 (같은 순서, 못 찾으면 None)
def predict_ingredients(product_names):
    """
    1. 상품 별칭(product_alias)에 다듬은 상품명이 있으면 그 재료 (사용자가 확정한 매핑)
    2. 없으면 상품명에 들어 있는 재료 이름 (match_ingredient_name)
    쿼리는 품목 수와 상관없이 2번 (별칭 1번, 표준 재료 1번)
    """

    normalized = [normalize_product_name(name) for name in product_names]
    aliases = {
        alias.alias_text: alias.ingredient
        for alias in ProductAlias.objects.filter(alias_text__in=normalized).select_related(
            "ingredient"
        )
    }
    ingredients = {item.ingredient_name: item for item in Ingredient.objects.all()}

    predicted = []
    for raw, key in zip(product_names, normalized, strict=True):
        if key in aliases:
            predicted.append(aliases[key])
        else:
            name = match_ingredient_name(raw, ingredients)
            predicted.append(ingredients[name] if name else None)
    return predicted


# LLM 응답 글자 → 검증된 인식 결과 (코드 블록으로 감싸 오면 벗겨 냄)
def parse_recognition(text, today):
    """
    - text: LLM 응답 글자
    - today: 오늘 날짜 (미래 구매일은 비움)
    - 반환: RecognizedCapture (형식이 다르면 RecognizeError)
    """

    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        result = RecognizedCapture.model_validate_json(cleaned)
    except ValidationError as error:
        raise RecognizeError(f"LLM 응답 형식이 맞지 않아요: {error.errors()[:3]}") from error

    # 오늘 이후 날짜는 잘못 읽은 것 → 비워서 확인 화면에서 오늘로 시작
    if result.purchase_date and result.purchase_date > today:
        result.purchase_date = None
    return result


# 캡처 인식: LLM 호출 → 검증 → 품목 저장 (실패하면 failed + 사유, 다시 부르면 재시도)
def recognize_capture(capture, image_bytes, mime, today=None):
    """
    - capture: 업로드된 캡처 (uploaded 또는 failed)
    - image_bytes, mime: 이미지 내용과 형식
    - today: 오늘 날짜 (None이면 오늘, 테스트용)
    - 반환: 저장한 캡처 (status = recognized 또는 failed)
    """

    today = today or timezone.localdate()
    capture.llm_model = settings.CAPTURE_LLM_MODEL
    capture.prompt_version = PROMPT_VERSION

    # LLM 호출은 트랜잭션 밖에서 (응답을 기다리는 몇 초 동안 DB를 잡고 있지 않게)
    try:
        result = parse_recognition(call_vision_llm(image_bytes, mime, today), today)
    except RecognizeError as error:
        with transaction.atomic():
            capture.items.all().delete()
            capture.status = Capture.Status.FAILED
            capture.error_message = str(error)
            capture.llm_response = None
            capture.platform = None
            capture.purchase_date = None
            capture.save()
        return capture

    # 식재료만 재료를 예측 (식재료가 아닌 품목은 확인 화면에서 제외로 시작)
    food_names = [item.product_name for item in result.items if item.is_food]
    predicted = iter(predict_ingredients(food_names))

    with transaction.atomic():
        capture.items.all().delete()  # 재시도면 이전 결과를 지움
        CaptureItem.objects.bulk_create(
            CaptureItem(
                capture=capture,
                raw_product_name=item.product_name,
                predicted_is_food=item.is_food,
                predicted_ingredient=next(predicted) if item.is_food else None,
            )
            for item in result.items
        )
        capture.status = Capture.Status.RECOGNIZED
        capture.error_message = None
        capture.llm_response = result.model_dump(mode="json")
        capture.platform = result.platform
        capture.purchase_date = result.purchase_date
        capture.save()
    return capture
