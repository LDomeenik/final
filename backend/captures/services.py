"""
캡처 인식(INV-01) 계산·저장 로직입니다.
"""

import re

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
