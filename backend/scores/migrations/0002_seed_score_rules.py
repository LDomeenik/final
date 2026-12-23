"""
점수 규칙 초기값을 넣는 데이터 마이그레이션입니다.
값은 처음 기준이며, 운영 중에는 Admin(ADM-04)에서 조정합니다.
"""

from django.db import migrations

# 초기 규칙: (코드, 이름, 기본 점수, 조건 값)
RULES = [
    # 임박 재료 소진: 기본 +3, 남은 일수가 하루 적을수록 +1 (D-3 +3 ~ D-day +6)
    (
        "expiring_used",
        "임박 재료 소진",
        3,
        {"max_days_left": 3, "bonus_per_day": 1, "min_days_after_created": 1},
    ),
    # 재료 다 씀: 등록 다음 날부터
    ("used_up", "재료 다 씀", 2, {"min_days_after_created": 1}),
    # 나눔 완료 (COM-06에서 사용)
    ("shared_done", "나눔 완료", 3, {}),
    # 폐기: 1,000원당 -1점 (올림), 최대 -10점, 가격이 없으면 -3점
    ("discarded", "폐기", -1, {"won_per_point": 1000, "max_penalty": 10, "no_price_points": -3}),
    # 기한 경과 방치: 하루 -1점, 재료 1건당 최대 3일 (BAT-02에서 사용)
    ("neglected", "기한 경과 방치", -1, {"max_days": 3}),
]


# 규칙 넣기 (이미 있으면 건너뜀 → Admin에서 바꾼 값을 덮어쓰지 않음)
def seed_rules(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")
    for code, name, points, params in RULES:
        ScoreRule.objects.get_or_create(
            code=code,
            defaults={"name": name, "points": points, "params": params},
        )


# 되돌리기 (마이그레이션 취소 시 규칙 삭제)
def remove_rules(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")
    ScoreRule.objects.filter(code__in=[rule[0] for rule in RULES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("scores", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_rules, remove_rules),
    ]