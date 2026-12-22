import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Region
from ingredients.models import (
    DEFAULT_KEEP_DAYS,
    SEASONING_CATEGORY,
    Ingredient,
    IngredientGroup,
)

SEED_DIR = Path(__file__).resolve().parents[2] / "seed_data"

# 시·군·구 시드: 국토교통부_법정동코드_20260929 (공공데이터포털)에서 현존 시·군·구만 추려 만든 파일
# 거르기 규칙: 코드 뒤 5자리 00000(시·도 제외), 폐지 제외,
# 일반구가 있는 시는 구만 남김, 세종은 시·도명을 그대로 사용
REGION_CSV = SEED_DIR / "regions.csv"

# 재료 그룹 시드 (표준 재료는 그룹마다 같은 이름으로 자동 생성)
# keep_days는 이 CSV가 기준 (Admin에서만 고치면 다시 실행할 때 CSV 값으로 돌아감)
GROUP_CSV = SEED_DIR / "ingredient_groups.csv"

# v2는 소비기한을 쓰지 않아서 기본 보관 위치 일수에 넣는 형식값
# 기존 계산(구매일 + 일수)이 남아 있어 임박·경과로 잡히지 않게 길게 둠
FORMAL_DAYS = 365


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


def to_keep_days(row):
    """보관 기준 일수를 정수로 바꿉니다. 양념은 먼저 쓸 재료에서 빠지므로 비워 둘 수 있습니다."""
    value = row["keep_days"]
    if value == "" and row["category"] == SEASONING_CATEGORY:
        return DEFAULT_KEEP_DAYS
    if not value.isdecimal() or int(value) < 1:
        raise CommandError(f"{row['group_name']}의 keep_days는 1 이상의 숫자여야 합니다: {value!r}")
    return int(value)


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
        # 대표 표준 재료: 그룹과 같은 이름으로 하나씩 (v2에서는 모든 재료가 presence)
        group_rows = read_csv(GROUP_CSV)
        created_count = 0
        for row in group_rows:
            storage = check_choice(
                row["default_storage"], Ingredient.Storage.values, "default_storage"
            )

            group, _ = IngredientGroup.objects.update_or_create(
                group_name=row["group_name"],
                defaults={
                    "category": row["category"],
                    "icon": blank_to_none(row["icon"]),
                    "is_featured": to_bool(row["is_featured"]),
                    "keep_days": to_keep_days(row),
                },
            )

            defaults = {
                "group": group,
                "default_storage": storage,
                "fridge_days": None,
                "freezer_days": None,
                "room_days": None,
                "opened_days": None,
                "thawed_days": None,
                "expiry_basis": Ingredient.ExpiryBasis.GENERAL,
                "quantity_mode": Ingredient.QuantityMode.PRESENCE,
                "default_unit": None,
            }
            # 일수가 None인 위치는 보관할 수 없는 곳으로 보기 때문에 기본 위치에만 형식값을 넣음
            defaults[f"{storage}_days"] = FORMAL_DAYS

            _, created = Ingredient.objects.update_or_create(
                ingredient_name=row["group_name"],
                defaults=defaults,
            )
            created_count += created

        self.stdout.write(
            self.style.SUCCESS(
                f"시·군·구 {len(regions)}개 (비활성화 {inactive_count}개), "
                f"재료 그룹 {len(group_rows)}개, 대표 표준 재료 신규 {created_count}개"
            )
        )
