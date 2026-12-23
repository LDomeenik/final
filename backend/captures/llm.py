"""
캡처 인식(INV-01) 비전 LLM 호출입니다. (GMS의 Gemini generateContent)
호출만 맡고, 응답 검증·저장은 services.py가 합니다. 테스트에서는 이 함수를 가짜로 바꿉니다.
"""

import base64
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .prompts import build_user_text

# 업로드 요청 안에서 동기로 처리하므로 서버 시간 제한(20초)보다 짧게
TIMEOUT_SECONDS = 15


class RecognizeError(Exception):
    """인식 실패 (호출 실패·응답 형식 오류). 메시지는 capture.error_message에 저장"""


# 이미지 1장 → LLM 응답 글자
def call_vision_llm(image_bytes, mime, today, system_prompt):
    """
    - image_bytes: 이미지 파일 내용 (bytes)
    - mime: image/jpeg · image/png · image/webp
    - today: 오늘 날짜 (연도 없는 주문일 처리용)
    - system_prompt: 재료 그룹 목록까지 넣은 시스템 프롬프트
    - 반환: 응답 글자 (JSON이어야 하지만 검증은 하지 않음)
    """

    if not settings.CAPTURE_LLM_API_KEY or not settings.CAPTURE_LLM_BASE_URL:
        raise RecognizeError("캡처 인식 API 키 또는 주소가 .env에 없어요.")

    body = {
        "contents": [
            {
                "parts": [
                    {"text": build_user_text(today)},
                    {
                        "inline_data": {
                            "mime_type": mime,
                            "data": base64.b64encode(image_bytes).decode(),
                        }
                    },
                ]
            }
        ],
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    request = Request(
        f"{settings.CAPTURE_LLM_BASE_URL}/models/{settings.CAPTURE_LLM_MODEL}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": settings.CAPTURE_LLM_API_KEY,
        },
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300]
        raise RecognizeError(f"LLM 호출 실패: HTTP {error.code} {detail}") from error
    except (URLError, TimeoutError) as error:
        raise RecognizeError(f"LLM 호출 실패: {error}") from error
    except (ValueError, KeyError, IndexError) as error:
        raise RecognizeError(f"LLM 응답 형식이 달라요: {error}") from error
