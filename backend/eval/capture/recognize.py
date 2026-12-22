"""
캡처 인식 실험 스크립트입니다. (INV-01)
samples/ 폴더의 결제내역 캡처를 비전 LLM에 보내고, 응답을 스키마로 검증해 results/에 저장합니다.
모델을 여러 개 넘기면 같은 캡처로 모델별 결과·응답 시간을 비교합니다. (평가 #60의 준비 단계)
프롬프트·응답 스키마는 앱(captures/prompts.py, captures/schemas.py)과 같은 것을 씁니다.
재료 그룹 목록은 DB에서 읽으므로 DB가 켜져 있고 seed_reference를 실행한 상태여야 합니다.
LLM이 고른 재료 그룹은 group_answers.csv의 정답과 비교해 틀린 것만 보여 줍니다.

실행 (backend 폴더에서):
    python eval/capture/recognize.py --model gemini-3.5-flash-lite
    python eval/capture/recognize.py --model gemini-3.5-flash-lite --model gpt-5.4-mini
    python eval/capture/recognize.py --model gemini-3.5-flash-lite --add-group 떡갈비
        (아직 DB에 없는 그룹을 목록에 더해서 시험)

모델 이름이 gemini로 시작하면 Gemini 형식, claude로 시작하면 Anthropic 형식,
나머지는 OpenAI 형식으로 GMS에 요청합니다.
필요한 .env 값 (저장소 루트의 .env, 주소 끝에 / 없이):
    GMS_API_KEY               GMS 키 (없으면 EMBEDDING_API_KEY)
    GMS_GEMINI_BASE_URL       Gemini 주소 (없으면 EMBEDDING_BASE_URL, 임베딩과 같은 GMS 주소)
    GMS_OPENAI_BASE_URL       OpenAI 주소 (OpenAI 모델을 비교할 때만)
    GMS_ANTHROPIC_BASE_URL    Anthropic 주소 (Claude 모델을 비교할 때만)
"""

import argparse
import base64
import csv
import hashlib
import json
import os
import re
import sys
import time
from datetime import date
from difflib import get_close_matches
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import django
from dotenv import load_dotenv
from pydantic import ValidationError

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parents[2] / ".env")  # 저장소 루트의 .env (settings.py와 같은 파일)

# 앱과 같은 프롬프트·스키마로 실험 (backend 폴더를 import 경로에 추가)
sys.path.insert(0, str(HERE.parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from captures.prompts import PROMPT_VERSION, build_system_prompt, build_user_text  # noqa: E402
from captures.schemas import RecognizedCapture  # noqa: E402
from captures.services import get_group_choices  # noqa: E402

SAMPLES_DIR = HERE / "samples"
RESULTS_DIR = HERE / "results"
ANSWERS_PATH = HERE / "group_answers.csv"
NO_GROUP = "없음"  # 정답 파일에서 "재료 그룹 없음"(null)을 뜻하는 말
IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
TIMEOUT_SECONDS = 60


class RecognizeError(Exception):
    pass


# 이미지 파일 → (MIME 형식, base64 글자, SHA-256)
def read_image(path):
    data = path.read_bytes()
    mime = IMAGE_TYPES[path.suffix.lower()]
    return mime, base64.b64encode(data).decode(), hashlib.sha256(data).hexdigest()


# JSON 요청 (실패하면 RecognizeError)
def post_json(url, body, headers):
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300]
        raise RecognizeError(f"HTTP {error.code}: {detail}") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise RecognizeError(f"요청 실패: {error}") from error


def get_api_key():
    key = os.getenv("GMS_API_KEY") or os.getenv("EMBEDDING_API_KEY")
    if not key:
        raise RecognizeError(".env에 GMS_API_KEY(또는 EMBEDDING_API_KEY)가 없어요.")
    return key


# Gemini 형식 (generateContent) → (응답 글자, 토큰 사용량)
def call_gemini(model, mime, image_b64, system_prompt):
    base_url = os.getenv("GMS_GEMINI_BASE_URL") or os.getenv("EMBEDDING_BASE_URL")
    if not base_url:
        raise RecognizeError(".env에 GMS_GEMINI_BASE_URL(또는 EMBEDDING_BASE_URL)이 없어요.")
    body = {
        "contents": [
            {
                "parts": [
                    {"text": build_user_text(date.today())},
                    {"inline_data": {"mime_type": mime, "data": image_b64}},
                ]
            }
        ],
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    data = post_json(
        f"{base_url}/models/{model}:generateContent", body, {"x-goog-api-key": get_api_key()}
    )
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as error:
        raise RecognizeError(f"응답 형식이 달라요: {str(data)[:300]}") from error
    usage = data.get("usageMetadata", {})
    tokens = {"input": usage.get("promptTokenCount"), "output": usage.get("candidatesTokenCount")}
    return text, tokens


# OpenAI 형식 (chat/completions) → (응답 글자, 토큰 사용량)
def call_openai(model, mime, image_b64, system_prompt):
    base_url = os.getenv("GMS_OPENAI_BASE_URL")
    if not base_url:
        raise RecognizeError(".env에 GMS_OPENAI_BASE_URL이 없어요.")
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": build_user_text(date.today())},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_b64}"}},
                ],
            },
        ],
        "response_format": {"type": "json_object"},
    }
    data = post_json(
        f"{base_url}/chat/completions", body, {"Authorization": f"Bearer {get_api_key()}"}
    )
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as error:
        raise RecognizeError(f"응답 형식이 달라요: {str(data)[:300]}") from error
    usage = data.get("usage", {})
    return text, {"input": usage.get("prompt_tokens"), "output": usage.get("completion_tokens")}


# Anthropic 형식 (messages) → (응답 글자, 토큰 사용량)
def call_anthropic(model, mime, image_b64, system_prompt):
    base_url = os.getenv("GMS_ANTHROPIC_BASE_URL")
    if not base_url:
        raise RecognizeError(".env에 GMS_ANTHROPIC_BASE_URL이 없어요.")
    body = {
        "model": model,
        "max_tokens": 2048,
        "system": system_prompt,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": mime, "data": image_b64},
                    },
                    {"type": "text", "text": build_user_text(date.today())},
                ],
            }
        ],
    }
    headers = {"x-api-key": get_api_key(), "anthropic-version": "2023-06-01"}
    data = post_json(f"{base_url}/messages", body, headers)
    try:
        text = next(block["text"] for block in data["content"] if block["type"] == "text")
    except (KeyError, StopIteration) as error:
        raise RecognizeError(f"응답 형식이 달라요: {str(data)[:300]}") from error
    usage = data.get("usage", {})
    return text, {"input": usage.get("input_tokens"), "output": usage.get("output_tokens")}


# 모델 이름으로 호출 형식 고르기
def get_caller(model):
    if model.startswith("gemini"):
        return call_gemini
    if model.startswith("claude"):
        return call_anthropic
    return call_openai


# 응답 글자 → 검증된 결과 (코드 블록으로 감싸 오면 벗겨 냄)
def parse_response(text):
    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return RecognizedCapture.model_validate_json(cleaned)
    except ValidationError as error:
        raise RecognizeError(f"스키마 검증 실패: {error.errors()[:3]}") from error


# 캡처 1장 × 모델 1개
def recognize(path, model, system_prompt):
    mime, image_b64, image_hash = read_image(path)
    call = get_caller(model)
    record = {
        "image": path.name,
        "sha256": image_hash,
        "model": model,
        "prompt_version": PROMPT_VERSION,
    }

    started = time.perf_counter()
    try:
        text, usage = call(model, mime, image_b64, system_prompt)
        record["raw_text"] = text
        result = parse_response(text)
        record.update(status="ok", result=result.model_dump(mode="json"), usage=usage)
    except RecognizeError as error:
        record.update(status="failed", error=str(error))
    record["seconds"] = round(time.perf_counter() - started, 2)
    return record


# 상품명 비교용: 띄어쓰기와 기호를 뺀 글자
def simplify(name):
    return re.sub(r"[^0-9a-z가-힣]", "", name.lower())


# 정답 파일 읽기 → {비교용 상품명: 맞는 그룹 이름들}
def load_answers():
    with ANSWERS_PATH.open(encoding="utf-8") as file:
        return {
            simplify(row["product_name"]): set(row["groups"].split("|"))
            for row in csv.DictReader(file)
        }


# 상품명에 맞는 정답 찾기
# 용량·개수가 더 붙어 나와도 찾도록 앞부분이 같은 것 중 가장 긴 것, 없으면 글자가 거의 같은 것
def find_answer(product_name, answers):
    name = simplify(product_name)
    matched = [key for key in answers if name.startswith(key)]
    if matched:
        return answers[max(matched, key=len)]

    # 한두 글자 잘못 읽은 상품명: 정답과 같은 길이만큼 잘라서 비교
    for key in answers:
        if len(key) >= 8 and get_close_matches(key, [name[: len(key)]], n=1, cutoff=0.85):
            return answers[key]
    return None


# LLM이 고른 그룹 채점 (인식에 실패한 캡처는 세지 않음)
def check_groups(records, answers):
    """
    - 식재료가 아니라고 한 품목은 그룹 없음으로 봄 (앱도 예측하지 않음)
    - 정답 파일에 없는 상품명은 따로 보여 줌 (잘못 읽었거나 정답을 아직 안 적은 상품)
    """

    correct, wrong, unknown = 0, [], []
    for record in records:
        for item in (record.get("result") or {}).get("items", []):
            group = (item["group"] if item["is_food"] else None) or NO_GROUP
            expected = find_answer(item["product_name"], answers)
            line = f"{record['image']}  {item['product_name']} → {group}"
            if expected is None:
                unknown.append(line)
            elif group in expected:
                correct += 1
            else:
                wrong.append(f"{line} (정답: {' 또는 '.join(sorted(expected))})")

    print(f"\n재료 그룹: {correct + len(wrong)}개 중 {correct}개 맞음")
    for line in wrong:
        print(f"  틀림  {line}")
    for line in unknown:
        print(f"  정답 없음  {line}")


def main():
    parser = argparse.ArgumentParser(description="캡처 인식 실험 (samples/ → results/)")
    parser.add_argument("--model", action="append", required=True, help="모델 이름 (여러 번 가능)")
    parser.add_argument("--samples", type=Path, default=SAMPLES_DIR, help="캡처 폴더")
    parser.add_argument(
        "--add-group", default="", help="DB에 없는 재료 그룹을 목록에 더하기 (쉼표로 구분)"
    )
    args = parser.parse_args()

    images = sorted(p for p in args.samples.iterdir() if p.suffix.lower() in IMAGE_TYPES)
    if not images:
        raise SystemExit(f"{args.samples}에 jpg·png·webp 캡처가 없어요.")

    groups = get_group_choices()
    added = [name.strip() for name in args.add_group.split(",") if name.strip()]
    known = {name for _, name in groups}
    groups += [("추가", name) for name in added if name not in known]
    system_prompt = build_system_prompt(groups)
    answers = load_answers()

    print(f"{'캡처':<24}{'모델':<22}{'상태':<8}{'구매일':<12}{'품목':>4}{'식재료':>6}{'초':>7}")
    for model in args.model:
        out_dir = RESULTS_DIR / model
        out_dir.mkdir(parents=True, exist_ok=True)
        records = []
        for path in images:
            record = recognize(path, model, system_prompt)
            records.append(record)
            (out_dir / f"{path.stem}.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            result = record.get("result") or {}
            items = result.get("items", [])
            print(
                f"{path.name[:22]:<24}{model[:20]:<22}{record['status']:<8}"
                f"{str(result.get('purchase_date') or '-'):<12}{len(items):>4}"
                f"{sum(item['is_food'] for item in items):>6}{record['seconds']:>7}"
            )
            if record["status"] == "failed":
                print(f"    └ {record['error']}")
        check_groups(records, answers)

    print(f"\n결과: {RESULTS_DIR} (모델별 폴더, 캡처마다 JSON)")


if __name__ == "__main__":
    main()
