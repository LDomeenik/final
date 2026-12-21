"""
캡처 인식(INV-01) 계산·저장 로직입니다.
"""

import re

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError

from .llm import RecognizeError, call_vision_llm
from .models import Capture, CaptureItem
from .prompts import PROMPT_VERSION
from .schemas import RecognizedCapture

# 상품명 끝의 개수 (쉼표·하이픈 뒤의 "1개", "2팩", "1개입" 등)
# 쿠팡은 상품명 줄 끝에 옵션 개수를 붙여서, 같은 상품도 개수만 다르게 나옴
TRAILING_COUNT = re.compile(r"\s*[,\-]\s*\d+\s*(?:개입|개|팩|봉|입|병|캔|세트|박스|묶음)$")
SPACES = re.compile(r"\s+")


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

    with transaction.atomic():
        capture.items.all().delete()  # 재시도면 이전 결과를 지움
        CaptureItem.objects.bulk_create(
            CaptureItem(
                capture=capture,
                raw_product_name=item.product_name,
                predicted_is_food=item.is_food,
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