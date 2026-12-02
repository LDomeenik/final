import csv
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Region
from ingredients.models import Ingredient, IngredientGroup

# 시·군·구 시드: 국토교통부_법정동코드_20260929 (공공데이터포털)에서 현존 시·군·구만 추려 만든 파일
# 거르기 규칙: 코드 뒤 5자리 00000(시·도 제외), 폐지 제외,
# 일반구가 있는 시는 구만 남김, 세종은 시·도명을 그대로 사용
REGION_CSV = Path(__file__).resolve().parents[2] / "seed_data" / "regions.csv"


# 재료 그룹: (그룹명, 분류, 시작 화면 칩 여부)
GROUPS = [
    ("우유", "유제품·계란", True),
    ("계란", "유제품·계란", True),
    ("대파", "채소·과일", True),
    ("양파", "채소·과일", True),
    ("감자", "채소·과일", True),
    ("돼지고기", "육류", True),
    ("닭고기", "육류", False),
    ("두부", "가공식품", True),
    ("김치", "가공식품", True),
    ("간장", "음료·소스·양념", False),
    ("고추장", "음료·소스·양념", False),
]

# shortcut: 1차 테스트용 임시 일수(일반 보관 기준, 짧은 쪽), 2차에서 검수한 기준값으로 교체
# 표준 재료: (재료명, 그룹명, 기본 보관, 냉장, 냉동, 실온, 개봉 후, 수량 방식, 단위)
# 일수가 None이면 그 보관 방식으로 둘 수 없음 (예: 계란 냉동)
INGREDIENTS = [
    ("우유", "우유", "fridge", 10, None, None, 3, "amount", "ml"),
    ("저지방우유", "우유", "fridge", 10, None, None, 3, "amount", "ml"),
    ("계란", "계란", "fridge", 21, None, None, None, "count", "개"),
    ("대파", "대파", "fridge", 7, 30, 3, None, "amount", "g"),
    ("양파", "양파", "room", 30, None, 30, None, "count", "개"),
    ("감자", "감자", "room", None, None, 21, None, "count", "개"),
    ("돼지고기", "돼지고기", "fridge", 2, 30, None, None, "amount", "g"),
    ("닭고기", "닭고기", "fridge", 1, 30, None, None, "amount", "g"),
    ("두부", "두부", "fridge", 7, None, None, 2, "count", "개"),
    ("김치", "김치", "fridge", 30, None, None, None, "amount", "g"),
    ("간장", "간장", "room", 365, None, 365, 180, "presence", None),
    ("고추장", "고추장", "fridge", 180, None, None, None, "presence", None),
]


# 재료 그룹·표준 재료 1차 시드 적재
class Command(BaseCommand):
    help = "시·군·구, 재료 그룹, 표준 재료 시드를 적재합니다. 여러 번 실행해도 중복되지 않습니다."

    # 하나라도 실패하면 전부 되돌리도록 트랜잭션으로 묶음
    @transaction.atomic
    def handle(self, *args, **options):
        # 시·군·구: 파일에 있으면 생성·수정, 파일에서 사라진 지역은 비활성화
        with REGION_CSV.open(encoding="utf-8") as f:
            regions = list(csv.DictReader(f))

        for row in regions:
            Region.objects.update_or_create(
                region_code=row["region_code"],
                defaults={
                    "sido_name": row["sido_name"],
                    "sigungu_name": row["sigungu_name"],
                    "is_active": True,
                },
            )
        codes = [row["region_code"] for row in regions]
        inactive_count = Region.objects.exclude(region_code__in=codes).update(is_active=False)

        # 재료 그룹: 그룹명으로 찾아서 있으면 수정, 없으면 생성
        groups = {}
        for group_name, category, is_featured in GROUPS:
            group, _ = IngredientGroup.objects.update_or_create(
                group_name=group_name, defaults={"category": category, "is_featured": is_featured}
            )
            groups[group_name] = group

        # 표준 재료 : 재료명으로 찾아서 있으면 수정, 없으면 생성
        created_count = 0
        for name, group_name, storage, fridge, freezer, room, opened, mode, unit in INGREDIENTS:
            _, created = Ingredient.objects.update_or_create(
                ingredient_name=name,
                defaults={
                    "group": groups[group_name],
                    "default_storage": storage,
                    "fridge_days": fridge,
                    "freezer_days": freezer,
                    "room_days": room,
                    "opened_days": opened,
                    "expiry_basis": Ingredient.ExpiryBasis.GENERAL,
                    "quantity_mode": mode,
                    "default_unit": unit,
                },
            )
            created_count += created

        self.stdout.write(
            self.style.SUCCESS(
                f"시·군·구 {len(regions)}개 (비활성화 {inactive_count}개), "
                f"재료 그룹 {len(groups)}개, 표준 재료 {len(INGREDIENTS)}개 적재 "
                f"(신규 재료 {created_count}개)"
            )
        )
