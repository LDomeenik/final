"""
레시피 관련 수집·정제·저장 로직을 모아 둔 파일입니다.
import_recipes 명령이 이 함수들을 불러서 사용합니다.
"""

import json
import re
import time
from urllib.error import URLError
from urllib.request import urlopen

from .models import Recipe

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
