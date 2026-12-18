import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Region
from ingredients.models import Ingredient, IngredientGroup

SEED_DIR = Path(__file__).resolve().parents[2] / "seed_data"

# 시·군·구 시드: 국토교통부_법정동코드_20260929 (공공데이터포털)에서 현존 시·군·구만 추려 만든 파일
# 거르기 규칙: 코드 뒤 5자리 00000(시·도 제외), 폐지 제외,
# 일반구가 있는 시는 구만 남김, 세종은 시·도명을 그대로 사용
REGION_CSV = SEED_DIR / "regions.csv"

# 재료 그룹·표준 재료 시드 (그룹은 대영, 표준 재료·기준값은 종윤이 관리)
GROUP_CSV = SEED_DIR / "ingredient_groups.csv"
INGREDIENT_CSV = SEED_DIR / "ingredients.csv"


def read_csv(path):
    """CSV를 한 줄씩 딕셔너리 목록으로 읽습니다."""
    # 엑셀에서 저장하면 파일 앞에 BOM이 붙어서 utf-8-sig로 읽음
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def blank_to_none(value):
    """빈 칸이면 None, 아니면 그대로 돌려줍니다."""
    if value == "":
        return None
    return value


def to_days(value):
    """일수 칸: 빈 칸이면 None(그 보관 방식 불가), 아니면 정수."""
    if value == "":
        return None
    return int(value)


def to_bool(value):
    """TRUE / FALSE 칸을 True / False로 바꿉니다."""
    if value == "TRUE":
        return True
    if value == "FALSE":
        return False
    raise CommandError(f"TRUE 또는 FALSE만 쓸 수 있습니다: {value!r}")


def check_choice(value, choices, column):
    """선택지 칸에 정해진 값만 들어왔는지 확인합니다."""
    # update_or_create는 choices를 검사하지 않아서 오타가 그대로 저장됨
    if value not in choices:
        raise CommandError(f"{column}에 쓸 수 없는 값입니다: {value!r}")
    return value


# 시·군·구, 재료 그룹, 표준 재료 시드 적재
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
        for row in read_csv(GROUP_CSV):
            group, _ = IngredientGroup.objects.update_or_create(
                group_name=row["group_name"],
                defaults={
                    "category": row["category"],
                    "icon": blank_to_none(row["icon"]),
                    "is_featured": to_bool(row["is_featured"]),
                },
            )
            groups[row["group_name"]] = group

        # 표준 재료: 재료명으로 찾아서 있으면 수정, 없으면 생성
        ingredients = read_csv(INGREDIENT_CSV)
        created_count = 0
        for row in ingredients:
            group_name = row["group_name"]
            if group_name not in groups:
                raise CommandError(
                    f"{row['ingredient_name']}: 재료 그룹 CSV에 없는 그룹입니다 ({group_name})"
                )

            _, created = Ingredient.objects.update_or_create(
                ingredient_name=row["ingredient_name"],
                defaults={
                    "group": groups[group_name],
                    "default_storage": check_choice(
                        row["default_storage"], Ingredient.Storage.values, "default_storage"
                    ),
                    "fridge_days": to_days(row["fridge_days"]),
                    "freezer_days": to_days(row["freezer_days"]),
                    "room_days": to_days(row["room_days"]),
                    "opened_days": to_days(row["opened_days"]),
                    "thawed_days": to_days(row["thawed_days"]),
                    "expiry_basis": check_choice(
                        row["expiry_basis"], Ingredient.ExpiryBasis.values, "expiry_basis"
                    ),
                    "quantity_mode": check_choice(
                        row["quantity_mode"], Ingredient.QuantityMode.values, "quantity_mode"
                    ),
                    "default_unit": blank_to_none(row["default_unit"]),
                },
            )
            created_count += created

        self.stdout.write(
            self.style.SUCCESS(
                f"시·군·구 {len(regions)}개 (비활성화 {inactive_count}개), "
                f"재료 그룹 {len(groups)}개, 표준 재료 {len(ingredients)}개 적재 "
                f"(신규 재료 {created_count}개)"
            )
        )
