"""
캡처 인식(INV-01)과 확정(INV-02) 계산·저장 로직입니다.
"""

import hashlib
import re
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError
from rest_framework import serializers

from common.exceptions import ConflictError, DuplicateCapture, InvalidFile
from ingredients.models import Ingredient, ProductAlias
from inventory.models import InventoryItem
from inventory.services import create_inventory_items

from .llm import RecognizeError, call_vision_llm
from .models import Capture, CaptureItem
from .prompts import PROMPT_VERSION
from .schemas import RecognizedCapture

# 상품명 끝의 개수 (쉼표·하이픈 뒤의 "1개", "2팩", "1개입" 등)
# 쿠팡은 상품명 줄 끝에 옵션 개수를 붙여서, 같은 상품도 개수만 다르게 나옴
TRAILING_COUNT = re.compile(r"\s*[,\-]\s*\d+\s*(?:개입|개|팩|봉|입|병|캔|세트|박스|묶음)$")
SPACES = re.compile(r"\s+")

# 업로드 이미지: 최대 용량, 형식별 파일 앞부분(매직 넘버) 확인
MAX_IMAGE_BYTES = 10 * 1024 * 1024
IMAGE_SIGNATURES = [
    ("image/jpeg", ".jpg", lambda data: data[:3] == b"\xff\xd8\xff"),
    ("image/png", ".png", lambda data: data[:8] == b"\x89PNG\r\n\x1a\n"),
    ("image/webp", ".webp", lambda data: data[:4] == b"RIFF" and data[8:12] == b"WEBP"),
]

# 캡처 원본 보관 기간 (확정 후, 기획서 "확정 후 7일 뒤 삭제")
IMAGE_KEEP_DAYS = timedelta(days=7)

# 상품명에 이 말이 있으면 냉동 (LLM이 냉동 표시를 놓쳤을 때 대비)
FROZEN_KEYWORD = "냉동"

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
                predicted_is_frozen=item.is_frozen or FROZEN_KEYWORD in item.product_name,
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


# 업로드 이미지 확인 (jpg·png·webp, 10MB 이하) → (내용, MIME 형식, 확장자)
def read_capture_image(upload):
    """
    - upload: 업로드 파일 (request.FILES["image"]), 없으면 None
    - 반환: (bytes, "image/png", ".png")
    - 형식·용량이 맞지 않으면 InvalidFile (400 invalid_file)

    확장자나 Content-Type은 바꿔 보낼 수 있으므로 파일 앞부분(매직 넘버)으로 형식을 확인
    """

    if upload is None:
        raise InvalidFile("캡처 이미지를 골라 주세요.")
    if upload.size > MAX_IMAGE_BYTES:
        raise InvalidFile("10MB 이하의 이미지만 올릴 수 있어요.")

    data = upload.read()
    for mime, extension, matches in IMAGE_SIGNATURES:
        if matches(data):
            return data, mime, extension
    raise InvalidFile("jpg, png, webp 이미지만 올릴 수 있어요.")


# 같은 이미지로 이미 확정한 캡처 (없으면 None)
def find_confirmed_duplicate(user, image_hash):
    return (
        Capture.objects.filter(user=user, image_hash=image_hash, status=Capture.Status.CONFIRMED)
        .order_by("-confirmed_at")
        .first()
    )


# 캡처 업로드 → 저장 → 인식 (POST /captures/)
def upload_capture(user, upload, allow_duplicate=False, today=None):
    """
    - user: 사용자
    - upload: 업로드 파일
    - allow_duplicate: True면 같은 이미지 경고를 넘기고 진행
    - 반환: 인식까지 마친 캡처 (recognized 또는 failed)
    - 같은 이미지로 확정한 캡처가 있으면 LLM 호출 전에 DuplicateCapture (409)
    """

    data, mime, extension = read_capture_image(upload)
    image_hash = hashlib.sha256(data).hexdigest()

    if not allow_duplicate:
        duplicate = find_confirmed_duplicate(user, image_hash)
        if duplicate:
            raise DuplicateCapture(
                {
                    "capture_id": duplicate.capture_id,
                    "confirmed_at": timezone.localtime(duplicate.confirmed_at).isoformat(),
                }
            )

    # 파일 이름은 추측할 수 없게 (다른 사람의 캡처 주소를 짐작하지 못하게)
    path = default_storage.save(f"captures/{uuid.uuid4().hex}{extension}", ContentFile(data))
    capture = Capture.objects.create(user=user, image_path=path, image_hash=image_hash)
    return recognize_capture(capture, data, mime, today=today)


# 인식 재시도 (POST /captures/{id}/retry/, 실패한 캡처만)
def retry_capture(capture, today=None):
    if capture.status != Capture.Status.FAILED:
        raise ConflictError("인식에 실패한 캡처만 다시 시도할 수 있어요.")
    if not capture.image_path:
        raise ConflictError("원본 이미지가 없어 다시 시도할 수 없어요.")

    with default_storage.open(capture.image_path, "rb") as file:
        data = file.read()
    mime = next(mime for mime, _, matches in IMAGE_SIGNATURES if matches(data))
    return recognize_capture(capture, data, mime, today=today)


# 확정한 상품명 → 표준 재료를 상품 별칭(product_alias)에 누적
@transaction.atomic
def record_alias(raw_product_name, ingredient):
    """
    - raw_product_name: 상품명 원문 (다듬은 상품명으로 저장)
    - ingredient: 사용자가 확정한 표준 재료

    별칭은 모든 사용자가 같이 쓰므로, 한 번의 다른 선택으로 바로 바뀌지 않게 횟수로 정함
    - 처음 보는 상품명: 새로 만들고 1회
    - 같은 재료: +1
    - 다른 재료: -1, 0이 되면 새 재료로 바꾸고 1회
    """

    alias, is_new = ProductAlias.objects.select_for_update().get_or_create(
        alias_text=normalize_product_name(raw_product_name),
        defaults={
            "ingredient": ingredient,
            "source": ProductAlias.Source.USER,
            "confirmed_count": 1,
        },
    )
    if is_new:
        return

    if alias.ingredient_id == ingredient.pk:
        alias.confirmed_count += 1
    elif alias.confirmed_count > 1:
        alias.confirmed_count -= 1
    else:
        alias.ingredient = ingredient
        alias.source = ProductAlias.Source.USER
        alias.confirmed_count = 1
    alias.save(update_fields=["ingredient", "source", "confirmed_count"])


# 캡처 품목 → 재고 저장에 넘길 값 (처음 확정·빠뜨린 품목 추가 공통)
def build_inventory_data(line, purchase_date, is_frozen=None):
    """
    - line: 재료를 확정한 캡처 품목 (CaptureItem)
    - purchase_date: 넣은 날짜
    - is_frozen: 확인 화면에서 고른 냉동 여부 (보내지 않았으면 None → 인식한 값)
    - 반환: create_inventory_items()에 넘길 재고 1건 (dict)
    """
    return {
        "ingredient": line.confirmed_ingredient,
        "purchase_date": purchase_date,
        "capture_item": line,
        "is_frozen": line.predicted_is_frozen if is_frozen is None else is_frozen,
    }


# 인식 결과 확정 → 재고 저장 (POST /captures/{id}/confirm/)
@transaction.atomic
def confirm_capture(capture, purchase_date, items):
    """
    - capture: 내 캡처 (주인 확인은 뷰에서 마침)
    - purchase_date: 사용자가 확인한 구매일 (재고의 넣은 날짜)
    - items: [{capture_item_id, is_excluded, ingredient, (is_frozen)}]
      제외한 품목은 ingredient·is_frozen 없음
    - 반환: 만든 재고 목록 (list[InventoryItem], 제외한 품목은 빠짐)
    - 인식 완료 상태가 아니면 ConflictError (409), 품목이 캡처와 다르면 ValidationError (400)

    하나의 트랜잭션: 중간에 실패하면 재고·별칭·확정값이 모두 저장되지 않음
    """

    # 캡처 행을 잠그면서 다시 읽기 (인자로 받은 capture의 status는 잠그기 전 값이라 믿지 않음)
    locked = Capture.objects.select_for_update().get(pk=capture.pk)
    if locked.status != Capture.Status.RECOGNIZED:
        raise ConflictError("이미 저장했거나 저장할 수 없는 캡처예요.")

    # 캡처의 모든 품목이 한 번씩 왔는지 (정렬한 목록끼리 비교해야 중복도 걸림)
    lines = {line.pk: line for line in locked.items.all()}
    if sorted(row["capture_item_id"] for row in items) != sorted(lines):
        raise serializers.ValidationError(
            {"items": ["캡처의 품목과 맞지 않아요. 새로고침한 뒤 다시 시도해 주세요."]}
        )

    # 품목마다 확정값 저장 (predicted_*는 인식 평가에 쓰므로 고치지 않음)
    included = []
    frozen = {}  # {품목 ID: 확인 화면에서 고른 냉동 여부}
    for row in items:
        line = lines[row["capture_item_id"]]
        line.is_excluded = row["is_excluded"]
        line.confirmed_ingredient = None if line.is_excluded else row["ingredient"]
        line.save(update_fields=["is_excluded", "confirmed_ingredient"])
        if not line.is_excluded:
            included.append(line)
            frozen[line.pk] = row.get("is_frozen")

    # 재고 + created 이벤트 (재료 직접 추가와 같은 함수)
    created_items = create_inventory_items(
        locked.user,
        [build_inventory_data(line, purchase_date, frozen[line.pk]) for line in included],
    )

    # 별칭 누적: 항상 같은 순서로 잠가서 동시에 저장해도 서로 기다리다 멈추지 않게
    for line in sorted(included, key=lambda line: normalize_product_name(line.raw_product_name)):
        record_alias(line.raw_product_name, line.confirmed_ingredient)

    # 캡처 확정 (confirmed_at은 7일 뒤 원본 삭제의 기준)
    locked.status = Capture.Status.CONFIRMED
    locked.purchase_date = purchase_date
    locked.confirmed_at = timezone.now()
    locked.save(update_fields=["status", "purchase_date", "confirmed_at"])
    return created_items


# 확정 후 7일 지난 캡처 원본 삭제 (관리 명령 purge_capture_images, BAT-04)
def purge_capture_images(now=None):
    """
    - now: 기준 시각 (None이면 지금, 테스트용)
    - 반환: 원본을 지운 캡처 수
    인식 기록(품목·LLM 응답)은 남기고 원본 파일만 지움, 두 번 실행해도 결과가 같음
    """

    now = now or timezone.now()
    targets = Capture.objects.filter(
        status=Capture.Status.CONFIRMED,
        confirmed_at__lte=now - IMAGE_KEEP_DAYS,
        image_path__isnull=False,
    )

    purged = 0
    for capture in targets:
        default_storage.delete(capture.image_path)  # 파일이 이미 없어도 에러 없음
        capture.image_path = None
        capture.image_deleted_at = now
        capture.save(update_fields=["image_path", "image_deleted_at"])
        purged += 1
    return purged


# 같은 주문으로 보이는 확정 캡처가 또 있는지 (확정 응답의 possible_duplicate_order 경고)
def has_same_order(capture):
    """
    - capture: 방금 확정한 캡처
    - 반환: 같은 사용자의 다른 확정 캡처 중 구매일과 품목이 모두 같은 것이 있으면 True

    같은 주문을 다시 캡처하면 이미지 해시가 달라서, 구매일 + 다듬은 상품명으로 한 번 더 확인
    제외한 품목은 비교하지 않음 (모두 제외했으면 False)
    """

    def product_names(target):
        return {
            normalize_product_name(item.raw_product_name)
            for item in target.items.all()
            if not item.is_excluded
        }

    capture = Capture.objects.prefetch_related("items").get(pk=capture.pk)
    names = product_names(capture)
    if not names:
        return False

    others = (
        Capture.objects.filter(
            user=capture.user_id,
            status=Capture.Status.CONFIRMED,
            purchase_date=capture.purchase_date,
        )
        .exclude(pk=capture.pk)
        .prefetch_related("items")
    )
    return any(product_names(other) == names for other in others)


# 이미 재고로 등록된 품목 (확인 화면에서 잠글 품목)
def get_registered_item_ids(capture):
    """
    - capture: 캡처
    - 반환: 재고로 넣은 적이 있는 품목 ID (set[int])

    다 쓴 재료도 등록된 것으로 봄 (같은 구매를 두 번 넣지 않게)
    등록 취소(cancelled)한 재료만 다시 넣을 수 있음
    """

    return set(
        InventoryItem.objects.filter(capture_item__capture=capture)
        .exclude(status=InventoryItem.Status.CANCELLED)
        .values_list("capture_item_id", flat=True)
    )


# 확정한 캡처에서 빠뜨린 품목만 추가로 등록 (POST /captures/{id}/add-items/)
@transaction.atomic
def add_capture_items(capture, items):
    """
    - capture: 내 캡처 (주인 확인은 뷰에서 마침)
    - items: 추가할 품목만 [{capture_item_id, ingredient, (is_frozen)}]
    - 반환: 만든 재고 목록 (list[InventoryItem]), 넣은 날짜는 처음 확정한 구매일
    - 확정된 캡처가 아니거나 이미 등록된 품목이 있으면 ConflictError (409)
    - 이 캡처의 품목이 아니거나 같은 품목이 두 번 오면 ValidationError (400)
    """

    # 캡처 행을 잠근 뒤 확인 (두 번 눌러도 두 번째는 이미 등록된 품목으로 걸림)
    locked = Capture.objects.select_for_update().get(pk=capture.pk)
    if locked.status != Capture.Status.CONFIRMED:
        raise ConflictError("먼저 캡처를 확인하고 저장해 주세요.")

    item_ids = [row["capture_item_id"] for row in items]
    lines = {line.pk: line for line in locked.items.filter(pk__in=item_ids)}
    if len(lines) != len(item_ids):
        raise serializers.ValidationError(
            {"items": ["캡처의 품목과 맞지 않아요. 새로고침한 뒤 다시 시도해 주세요."]}
        )
    if get_registered_item_ids(locked) & set(item_ids):
        raise ConflictError("이미 등록된 재료가 있어요. 다시 확인해 주세요.")

    # 확정값을 바꾸고 재고로 저장
    frozen = {}  # {품목 ID: 확인 화면에서 고른 냉동 여부}
    for row in items:
        line = lines[row["capture_item_id"]]
        frozen[line.pk] = row.get("is_frozen")
        line.is_excluded = False
        line.confirmed_ingredient = row["ingredient"]
        line.save(update_fields=["is_excluded", "confirmed_ingredient"])

    added = [lines[item_id] for item_id in item_ids]
    created_items = create_inventory_items(
        locked.user,
        [build_inventory_data(line, locked.purchase_date, frozen[line.pk]) for line in added],
    )

    # 별칭 누적 (confirm_capture와 같은 순서로 잠금)
    for line in sorted(added, key=lambda line: normalize_product_name(line.raw_product_name)):
        record_alias(line.raw_product_name, line.confirmed_ingredient)
    return created_items
