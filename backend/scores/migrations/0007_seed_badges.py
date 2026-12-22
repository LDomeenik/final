"""
뱃지 5종과 뱃지 보너스 점수 규칙을 넣는 마이그레이션입니다. (SCR-03)
"""

from django.db import migrations

# (코드, 이름, 조건 설명, 그림 키, 종류, 조건 값, 보너스 점수)
BADGES = [
    (
        "first_capture",
        "첫 캡처 등록",
        "캡처로 재료를 처음 넣으면 받아요",
        "capture",
        "first",
        {},
        3,
    ),
    (
        "first_share",
        "첫 나눔 완료",
        "나눔 거래를 처음 완료하면 받아요",
        "share",
        "first",
        {},
        3,
    ),
    (
        "weekly_cooked_days",
        "이번 주 요리한 날 4일",
        "한 주에 4일 요리하면 받아요",
        "cook",
        "weekly",
        {"days": 4},
        3,
    ),
    (
        "weekly_use_first",
        "이번 주 먼저 쓸 재료 소진",
        "한 주에 먼저 쓸 재료를 요리로 3개 다 쓰면 받아요",
        "use_first",
        "weekly",
        {"count": 3},
        5,
    ),
    (
        "streak_80_3weeks",
        "3주 연속 80점",
        "3주 연속으로 80점 이상이면 받아요",
        "streak",
        "streak",
        {"min_score": 80, "weeks": 3},
        5,
    ),
]


# 뱃지와 보너스 규칙 넣기 (이미 있으면 Admin에서 바꾼 값을 그대로 둠)
def add_badges(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")
    Badge = apps.get_model("scores", "Badge")

    # 점수 값은 뱃지마다 달라서 badge.bonus_points를 쓰고, 규칙의 points는 사용하지 않음
    ScoreRule.objects.get_or_create(
        code="badge_bonus", defaults={"name": "뱃지 획득 보너스", "points": 0, "params": {}}
    )
    for order, (code, name, description, icon, badge_type, params, bonus) in enumerate(BADGES, 1):
        Badge.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "description": description,
                "icon": icon,
                "badge_type": badge_type,
                "params": params,
                "bonus_points": bonus,
                "sort_order": order,
            },
        )


# 되돌리기
def remove_badges(apps, schema_editor):
    apps.get_model("scores", "Badge").objects.all().delete()
    apps.get_model("scores", "ScoreRule").objects.filter(code="badge_bonus").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("scores", "0006_badge_userbadge"),
    ]

    operations = [
        migrations.RunPython(add_badges, remove_badges),
    ]
