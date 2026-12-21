"""
점수 규칙을 v2 기준으로 바꾸는 데이터 마이그레이션입니다.
먼저 쓸 재료 비율을 넣고, v2에서 쓰지 않는 감점 규칙(폐기·방치)을 끕니다.
"""

from django.db import migrations

# 먼저 쓸 재료 비율 (inventory.services.DEFAULT_USE_FIRST_RATIO와 같은 값)
USE_FIRST_RATIO = 0.3

# v2에서 끄는 규칙 (행은 남겨 두고 is_active만 바꿈)
INACTIVE_CODES = ["discarded", "neglected"]


# v2 적용: 비율은 없을 때만 넣음 (Admin에서 바꾼 값을 덮어쓰지 않음)
def apply_v2(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")

    rule = ScoreRule.objects.filter(code="expiring_used").first()
    if rule and "use_first_ratio" not in rule.params:
        rule.params = {**rule.params, "use_first_ratio": USE_FIRST_RATIO}
        rule.save(update_fields=["params"])

    ScoreRule.objects.filter(code__in=INACTIVE_CODES).update(is_active=False)


# 되돌리기: 비율 키 삭제, 끈 규칙 다시 켜기
def revert_v2(apps, schema_editor):
    ScoreRule = apps.get_model("scores", "ScoreRule")

    rule = ScoreRule.objects.filter(code="expiring_used").first()
    if rule and "use_first_ratio" in rule.params:
        rule.params = {k: v for k, v in rule.params.items() if k != "use_first_ratio"}
        rule.save(update_fields=["params"])

    ScoreRule.objects.filter(code__in=INACTIVE_CODES).update(is_active=True)


class Migration(migrations.Migration):
    dependencies = [
        ("scores", "0002_seed_score_rules"),
    ]

    operations = [
        migrations.RunPython(apply_v2, revert_v2),
    ]