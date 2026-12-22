"""
캡처 인식(INV-01) LLM 응답 스키마입니다. (Pydantic)
스키마에 없는 필드는 버리고, 형식이 다르면 ValidationError가 납니다.
"""

from datetime import date

from pydantic import BaseModel, Field, field_validator

# 저장하는 구매처 값 (목록 밖이면 other)
PLATFORMS = {"coupang", "kurly", "emart", "naver", "other"}


class RecognizedItem(BaseModel):
    product_name: str = Field(min_length=1, max_length=200)
    is_food: bool
    is_frozen: bool = False  # 없으면 냉동 표시를 못 본 것으로 (품목 전체를 실패로 만들지 않음)

    @field_validator("product_name")
    @classmethod
    def strip_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("상품명이 비어 있어요.")
        return value


class RecognizedCapture(BaseModel):
    platform: str | None = None
    purchase_date: date | None = None
    items: list[RecognizedItem]

    @field_validator("platform")
    @classmethod
    def normalize_platform(cls, value):
        if value is None:
            return None
        value = value.strip().lower()
        return value if value in PLATFORMS else "other"
