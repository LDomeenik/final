"""
뱃지를 세 종류(레시피·기능·업적) 17개로 늘리고, 요리 완료 점수 규칙을 넣는 마이그레이션입니다.
점수는 주마다 받는 뱃지 3개에만 주어, 한 주 최대 점수가 일정하게 유지됩니다. (SCR-01, SCR-03)
"""

from django.db import migrations

# (코드, 이름, 조건 설명, 그림 키, 받는 방식, 조건 값), 화면에 보여 줄 순서
# 원래 있던 뱃지의 이름은 바꾸지 않음 (요리 취소 때 점수 기록을 이름으로 찾음)
BADGES = {
    "recipe": [
        ("weekly_cooked_days", None, None, "cook", "weekly", None),
        ("weekly_use_first", None, None, "use_first", "weekly", None),
        (
            "use_many_at_once",
            "한 번에 재료 3개 소진",
            "요리 한 번에 재료를 3개 이상 다 쓰면 받아요",
            "empty_plate",
            "weekly",
            {"count": 3},
        ),
        (
            "use_first_at_once",
            "한 번에 먼저 쓸 재료 2개 소진",
            "요리 한 번에 먼저 쓸 재료를 2개 이상 다 쓰면 받아요",
            "double_leaf",
            "weekly",
            {"count": 2},
        ),
    ],
    "feature": [
        ("first_capture", None, None, "capture", "first", None),
        (
            "first_cook",
            "첫 요리 완료",
            "요리를 처음 완료하면 받아요",
            "chef",
            "first",
            {"count": 1},
        ),
        (
            "first_shopping",
            "첫 장보기 완료",
            "장보기에서 산 재료를 처음 체크하면 받아요",
            "cart",
            "first",
            {},
        ),
        ("first_brag", "첫 자랑 글", "피드에 요리를 처음 자랑하면 받아요", "photo", "first", {}),
        (
            "first_recipe_post",
            "첫 레시피 공유 글",
            "내 레시피를 피드에 처음 공유하면 받아요",
            "book",
            "first",
            {},
        ),
        ("first_share", None, None, "share", "first", None),
    ],
    "achievement": [
        ("cook_10", "요리 10회", "요리를 10번 완료하면 받아요", "medal", "first", {"count": 10}),
        ("cook_30", "요리 30회", "요리를 30번 완료하면 받아요", "trophy", "first", {"count": 30}),
        ("cook_50", "요리 50회", "요리를 50번 완료하면 받아요", "crown", "first", {"count": 50}),
        (
            "use_first_10",
            "먼저 쓸 재료 10개 소진",
            "먼저 쓸 재료를 요리로 모두 10개 다 쓰면 받아요",
            "sprout",
            "first",
            {"count": 10},
        ),
        (
            "use_first_50",
            "먼저 쓸 재료 50개 소진",
            "먼저 쓸 재료를 요리로 모두 50개 다 쓰면 받아요",
            "tree",
            "first",
            {"count": 50},
        ),
        ("share_5", "나눔 5회", "나눔 거래를 5번 완료하면 받아요", "heart", "first", {"count": 5}),
        ("streak_80_3weeks", None, None, "streak", "streak", None),
    ],
}

# 이제 점수를 주지 않는 뱃지 (한 번만 받는 뱃지)
NO_BONUS_CODES = ["first_capture", "first_share"]


# 규칙과 뱃지 넣기
def add_badges(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")
    Badge = apps.get_model("scores", "Badge")

    ScoreRule.objects.get_or_create(
        code="cooked", defaults={"name": "요리 완료", "points": 2, "params": {}}
    )

    order = 0
    for category, rows in BADGES.items():
        for code, name, description, icon, badge_type, params in rows:
            order += 1
            # 원래 있던 뱃지: 종류와 순서만 정하고 이름·조건 값·점수는 그대로 둠
            if name is None:
                Badge.objects.filter(code=code).update(category=category, sort_order=order)
                continue
            Badge.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "description": description,
                    "icon": icon,
                    "category": category,
                    "badge_type": badge_type,
                    "params": params,
                    "bonus_points": 0,
                    "sort_order": order,
                },
            )
    Badge.objects.filter(code__in=NO_BONUS_CODES).update(bonus_points=0)


# 되돌리기 (받은 기록이 있으면 PROTECT로 막힘)
def remove_badges(apps, schema_editor):
    Badge = apps.get_model("scores", "Badge")
    new_codes = [row[0] for rows in BADGES.values() for row in rows if row[1] is not None]
    Badge.objects.filter(code__in=new_codes).delete()
    Badge.objects.filter(code__in=NO_BONUS_CODES).update(bonus_points=3)
    apps.get_model("scores", "ScoreRule").objects.filter(code="cooked").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("scores", "0008_badge_category"),
    ]

    operations = [
        migrations.RunPython(add_badges, remove_badges),
    ]
