"""
선입재고 소진(expiring_used) 규칙을 v2 기준으로 바꾸는 데이터 마이그레이션입니다.
이름을 바꾸고, v1 임박 가중치 조건 값(max_days_left, bonus_per_day)을 지웁니다. (+3 고정)
"""

from django.db import migrations

# v1에서만 쓰던 조건 값 (남은 일수가 적을수록 가중)
V1_PARAMS = {"max_days_left": 3, "bonus_per_day": 1}


# v2 적용: 이름 변경, v1 조건 값 삭제 (점수·다른 조건 값은 Admin 값 유지)
def apply_v2(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")

    rule = ScoreRule.objects.filter(code="expiring_used").first()
    if rule:
        rule.name = "선입재고 소진"
        rule.params = {k: v for k, v in rule.params.items() if k not in V1_PARAMS}
        rule.save(update_fields=["name", "params", "updated_at"])


# 되돌리기: 이름과 v1 조건 값 복구
def revert_v2(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")

    rule = ScoreRule.objects.filter(code="expiring_used").first()
    if rule:
        rule.name = "임박 재료 소진"
        rule.params = {**V1_PARAMS, **rule.params}
        rule.save(update_fields=["name", "params", "updated_at"])


class Migration(migrations.Migration):
    dependencies = [
        ("scores", "0004_expiring_used_label"),
    ]

    operations = [
        migrations.RunPython(apply_v2, revert_v2),
    ]