"""
소셜 로그인 서비스(구글·카카오·네이버)와 통신하는 파일입니다. (AUTH-06)
세 서비스 모두 OAuth 2.0 인가 코드 방식이라, 주소와 회원번호의 위치만 다릅니다.
서비스를 더하려면 PROVIDERS와 settings.SOCIAL_LOGIN_KEYS, SocialAccount.Provider에 추가합니다.
"""

import json
import logging
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from rest_framework.exceptions import NotFound

from common.exceptions import ExternalAPIError

from .models import SocialAccount

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 5  # 서비스 하나의 응답을 기다리는 시간


@dataclass(frozen=True)
class Provider:
    """
    - authorize_url: 사용자를 보낼 로그인 화면
    - token_url: 인가 코드를 access token으로 바꾸는 주소
    - profile_url: 회원번호를 조회하는 주소
    - uid_path: 조회 응답에서 회원번호까지의 키
    - scope: 요청할 정보 (빈 문자열이면 보내지 않음)
    """

    authorize_url: str
    token_url: str
    profile_url: str
    uid_path: tuple
    scope: str = ""


# 이메일·이름은 요청하지 않음 (회원번호만 있으면 로그인할 수 있음)
PROVIDERS = {
    SocialAccount.Provider.GOOGLE: Provider(
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        profile_url="https://openidconnect.googleapis.com/v1/userinfo",
        uid_path=("sub",),
        scope="openid",
    ),
    SocialAccount.Provider.KAKAO: Provider(
        authorize_url="https://kauth.kakao.com/oauth/authorize",
        token_url="https://kauth.kakao.com/oauth/token",
        profile_url="https://kapi.kakao.com/v2/user/me",
        uid_path=("id",),
    ),
    SocialAccount.Provider.NAVER: Provider(
        authorize_url="https://nid.naver.com/oauth2.0/authorize",
        token_url="https://nid.naver.com/oauth2.0/token",
        profile_url="https://openapi.naver.com/v1/nid/me",
        uid_path=("response", "id"),
    ),
}


# 키가 .env에 있는 서비스 (없는 서비스는 화면에 버튼을 보여 주지 않음)
def get_enabled_providers():
    return [name for name in PROVIDERS if all(settings.SOCIAL_LOGIN_KEYS[name])]


# 로그인한 뒤 돌아올 화면 주소 (각 서비스에 등록한 주소와 글자까지 같아야 함)
def get_redirect_uri(name):
    return f"{settings.FRONTEND_URL}/auth/{name}"


# 로그인 화면 주소 (state는 화면이 만들어 뒤에 붙임)
def get_authorize_url(name):
    params = {
        "response_type": "code",
        "client_id": settings.SOCIAL_LOGIN_KEYS[name][0],
        "redirect_uri": get_redirect_uri(name),
    }
    if PROVIDERS[name].scope:
        params["scope"] = PROVIDERS[name].scope
    return f"{PROVIDERS[name].authorize_url}?{urlencode(params)}"


# 서비스가 알려 준 실패 이유 (토큰·회원번호는 로그에 남기지 않도록 정해진 키만)
def describe_error(data):
    keys = ("error", "error_description", "error_code", "resultcode", "message", "errorMessage")
    if not isinstance(data, dict):
        return "알 수 없는 응답"
    return {key: data[key] for key in keys if key in data} or "이유 없음"


# 실패한 응답의 본문 (JSON이 아니면 None)
def read_error_body(error):
    try:
        return json.loads(error.read())
    except (OSError, ValueError):
        return None


# 요청을 보내고 JSON 응답을 받음 (실패는 모두 502, 테스트에서는 이 함수를 가짜로 바꿈)
def request_json(url, *, form=None, access_token=None):
    headers = {"Accept": "application/json"}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    body = urlencode(form).encode() if form else None
    try:
        with urlopen(Request(url, data=body, headers=headers), timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read())
    except HTTPError as error:
        reason = describe_error(read_error_body(error))
        logger.warning("소셜 로그인 실패: %s → %s %s", url, error.code, reason)
        raise ExternalAPIError("로그인 정보를 확인하지 못했어요. 다시 로그인해 주세요.") from error
    except (URLError, TimeoutError, ValueError) as error:
        logger.warning("소셜 로그인 실패: %s → %s", url, error)
        raise ExternalAPIError("로그인 정보를 확인하지 못했어요. 다시 로그인해 주세요.") from error


# 인가 코드 → 그 서비스의 회원번호 (글자)
def fetch_provider_uid(name, code, state):
    """
    - name: google / kakao / naver (모르는 이름이거나 키가 없으면 404)
    - code: 로그인 화면에서 돌아올 때 받은 인가 코드 (한 번만 쓸 수 있음)
    - state: 로그인 화면으로 보낸 값 (네이버는 토큰 요청에도 필요)

    client_secret이 필요해서 화면이 아니라 서버가 요청합니다.
    받은 access token은 회원번호를 조회하는 데만 쓰고 저장하지 않습니다.
    """

    if name not in get_enabled_providers():
        raise NotFound("지원하지 않는 로그인이에요.")

    provider = PROVIDERS[name]
    client_id, client_secret = settings.SOCIAL_LOGIN_KEYS[name]
    token = request_json(
        provider.token_url,
        form={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": get_redirect_uri(name),
            "code": code,
            "state": state,
        },
    )

    # 200으로 오류를 돌려주는 서비스도 있어서 값이 있는지 직접 확인
    value = profile = None
    if isinstance(token, dict) and token.get("access_token"):
        value = profile = request_json(provider.profile_url, access_token=token["access_token"])
        for key in provider.uid_path:
            value = value.get(key) if isinstance(value, dict) else None
    if not value:
        step, answer = ("회원번호 조회", profile) if profile else ("토큰 받기", token)
        logger.warning("소셜 로그인 실패: %s %s → %s", name, step, describe_error(answer))
        raise ExternalAPIError("로그인 정보를 확인하지 못했어요. 다시 로그인해 주세요.")
    return str(value)
