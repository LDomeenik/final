from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.views import exception_handler
from rest_framework_simplejwt.exceptions import InvalidToken


# API 명세의 에러 코드용 예외
class ConflictError(APIException):
    """상태가 맞지 않는 요청 (이미 처리된 재고, 확정된 캡처 등)"""

    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "지금은 처리할 수 없는 요청이에요."


class RevertNotAllowed(APIException):
    """취소 불가 (24시간 경과, 이미 취소됨, 이후 다른 처리 있음)"""

    status_code = status.HTTP_409_CONFLICT
    default_code = "revert_not_allowed"
    default_detail = "취소할 수 없는 처리예요."


class InvalidCredentials(APIException):
    """로그인 실패 (이메일·비밀번호 중 어느 쪽인지 구분하지 않음)"""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "invalid_credentials"
    default_detail = "이메일 또는 비밀번호를 확인해 주세요."


class InvalidFile(APIException):
    """파일 형식·용량 위반"""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_file"
    default_detail = "파일 형식이나 용량을 확인해 주세요."


class DuplicateCapture(APIException):
    """이미 확정한 캡처와 같은 이미지 (allow_duplicate=true로 다시 요청하면 진행)"""

    status_code = status.HTTP_409_CONFLICT
    default_code = "duplicate_capture"
    default_detail = "이미 등록한 캡처예요. 빠뜨린 재료만 추가로 넣을 수 있어요."

    def __init__(self, extra):
        super().__init__()
        self.extra = extra  # 화면 처리에 필요한 값 → 응답의 error.detail


class ExternalAPIError(APIException):
    """LLM·외부 API 실패로 대체 결과도 없음"""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "external_api_error"
    default_detail = "외부 서비스 응답을 받지 못했어요. 잠시 후 다시 시도해 주세요."


# DRF 기본 예외의 코드·문구를 API 명세에 맞춤
DEFAULT_ERRORS = {
    ValidationError: ("validation_error", "입력값을 확인해 주세요."),
    NotAuthenticated: ("not_authenticated", "로그인이 필요해요."),
    InvalidToken: ("token_invalid", "로그인이 만료됐어요. 다시 로그인해 주세요."),
    AuthenticationFailed: ("not_authenticated", "로그인이 필요해요."),
    PermissionDenied: ("permission_denied", "권한이 없어요."),
    NotFound: ("not_found", "요청한 정보를 찾을 수 없어요."),
    Throttled: ("too_many_requests", "요청이 너무 많아요. 잠시 후 다시 시도해 주세요."),
}


# 중첩된 입력값 오류를 "items.1.quantity" 같은 한 단계 키로 펼침
def flatten_errors(data, prefix=""):
    """
    serializer 오류를 API 명세 형식으로 펼칩니다.

    - data: serializer.errors (dict / list / 오류 메시지 목록이 섞인 구조)
    - prefix: 앞에 붙일 위치 (재귀 호출용)
    - 반환: {"items.1.quantity": ["..."], "nickname": ["..."]}

    예) {"items": {1: {"quantity": ["..."]}}} → {"items.1.quantity": ["..."]}
        {"items": ["..."]}                    → {"items": ["..."]}  (목록 자체의 오류)
    """
    flat = {}

    # 딕셔너리: 키를 위치에 이어 붙이며 안으로 들어감 (리스트 항목 번호는 정수 키로 옴)
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            flat.update(flatten_errors(value, path))
        return flat

    # 리스트: 메시지 목록이면 그 위치의 오류, 항목별 오류 목록이면 번호를 붙여 들어감
    if isinstance(data, list):
        if all(not isinstance(item, (dict, list)) for item in data):
            return {prefix or "non_field_errors": [str(item) for item in data]}
        for index, item in enumerate(data):
            if item:  # 오류 없는 항목({})은 건너뜀
                flat.update(flatten_errors(item, f"{prefix}.{index}"))
        return flat

    # 메시지 하나
    return {prefix or "non_field_errors": [str(data)]}


# 공통 에러 응답 처리기
def custom_exception_handler(exc, context):
    """
    모든 에러 응답을 아래 형식으로 통일합니다.

    {"error": {"code": "...", "message": "...", "fields": {...}}}

    - fields: 입력값 오류(validation_error)일 때만 포함
    - 처리하지 못한 예외(서버 오류 500)는 DRF·Django 기본 처리에 맡김
    """

    # Django 예외를 DRF 예외로 바꿈 (get_object_or_404 등이 Http404를 던짐)
    if isinstance(exc, Http404):
        exc = NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = PermissionDenied()

    # DRF 기본 처리기로 먼저 응답을 만듦 (Http404 → NotFound 변환 등 포함)
    response = exception_handler(exc, context)
    if response is None:
        return None

    # 코드와 문구 결정: 우리 예외 → 명세 매핑 → DRF 기본값 순서
    code, message = getattr(exc, "default_code", "error"), None
    for exc_class, (mapped_code, mapped_message) in DEFAULT_ERRORS.items():
        if isinstance(exc, exc_class):
            code, message = mapped_code, mapped_message
            break

    error = {"code": code}

    if isinstance(exc, ValidationError):
        # 필드별 오류를 "items.1.quantity"처럼 펼쳐 fields에 담음
        # (필드가 없는 오류는 non_field_errors로)
        error["message"] = message
        error["fields"] = flatten_errors(response.data)
    else:
        # raise ConflictError("이미 처리된 재료예요.")처럼 직접 넘긴 문구가 있으면 그 문구를 사용
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        has_custom_detail = detail is not None and str(detail) != str(exc.default_detail)
        # simplejwt는 항상 자체 문구를 detail에 담아 보내므로 명세 문구를 사용
        if isinstance(exc, InvalidToken):
            has_custom_detail = False
        error["message"] = str(detail) if has_custom_detail else (message or str(detail))

    # 화면 처리에 필요한 값 (예: duplicate_capture의 기존 캡처 ID)
    if getattr(exc, "extra", None):
        error["detail"] = exc.extra

    response.data = {"error": error}
    return response
