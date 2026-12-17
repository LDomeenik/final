import re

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
