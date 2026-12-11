"""
점수 판정·기록 로직을 모아 둔 파일입니다. (SCR-01)
판정 함수가 "어느 규칙의 몇 점인지" 정하고, record_score()가 잠금·상한·저장을 맡습니다.
"""

import math
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from inventory.models import InventoryItem

from .models import ScoreEvent, ScoreRule, WeeklyScore

# 하루 가점 합계 상한 (가점 규칙 전체 합산, 감점은 제외)
DAILY_BONUS_CAP = 20

# 주간 점수 행이 없을 때의 기본 점수 (WeeklyScore.base_score 기본값과 같게)
BASE_SCORE = 50


# 판정 결과 (rule_code가 None이면 점수 없음, reason만 응답에 표시)
@dataclass(frozen=True)
class Judgement:
    """
    - rule_code: 적용할 규칙 코드 (None이면 점수 없음)
    - points: 상한 적용 전 점수 (가점 양수, 감점 음수)
    - reason: 화면 표시 사유
    """

    rule_code: str | None
    points: int
    reason: str


# 주 시작일 (월요일)
def get_week_start(day):
    """
    - day: 날짜 (date)
    - 반환: 그 날짜가 속한 주의 월요일 (date)
    """
    return day - timedelta(days=day.weekday())


# 규칙 한 건
def get_rule(code):
    return ScoreRule.objects.get(code=code)


# 점수 변화 없이 응답할 때 (가점 조건 미충족 등)
def no_score(user, reason, today=None):
    """
    점수 이벤트를 만들지 않고, 지금 이번 주 점수와 사유만 돌려줍니다.

    - 반환: {"delta": 0, "reason", "current_score", "capped": False}
    """
    today = today or timezone.localdate()
    weekly = WeeklyScore.objects.filter(user=user, week_start=get_week_start(today)).first()

    return {
        "delta": 0,
        "reason": reason,
        "current_score": weekly.current_score if weekly else BASE_SCORE,
        "capped": False,
    }


# 점수 기록 (잠금 → 하루 상한 → 점수 이벤트 → 주간 점수)
@transaction.atomic
def record_score(user, rule_code, points, reason, *, item=None, inventory_event=None, today=None):
    """
    이번 주 점수 행을 잠근 뒤 점수를 반영합니다.
    같은 사용자의 점수 처리는 이 행에서 줄을 서므로, 동시에 처리해도 하루 상한이 깨지지 않습니다.

    - points: 판정 함수가 계산한 점수 (상한 적용 전)
    - item, inventory_event: 출처 (재고 이벤트에서 온 점수면 둘 다)
    - 반환: {"delta": 실제 반영 점수, "reason", "current_score", "capped"}
    """
    today = today or timezone.localdate()
    rule = get_rule(rule_code)

    # 꺼진 규칙은 점수 없음
    if not rule.is_active:
        return no_score(user, reason, today)

    # 이번 주 행을 잠그면서 가져옴 (없으면 기본 50점으로 생성)
    # 동시에 둘 다 만들려 하면 유니크 제약으로 하나가 실패하고, get_or_create가 다시 조회함
    weekly, _ = WeeklyScore.objects.select_for_update().get_or_create(
        user=user, week_start=get_week_start(today)
    )

    # 가점이면 오늘 받은 가점 합계로 상한 적용 (감점은 상한과 무관)
    delta, capped = points, False
    if points > 0:
        today_bonus = (
            ScoreEvent.objects.filter(user=user, effective_date=today, delta__gt=0).aggregate(
                total=Sum("delta")
            )["total"]
            or 0
        )
        remaining = max(DAILY_BONUS_CAP - today_bonus, 0)
        if points > remaining:
            delta, capped = remaining, True
            reason = f"{reason} (오늘 가점 상한 도달)"

    # 0점이면 이벤트를 만들지 않음
    if delta != 0:
        ScoreEvent.objects.create(
            user=user,
            week_start=weekly.week_start,
            effective_date=today,
            rule=rule,
            delta=delta,
            reason_text=reason[:100],
            item=item,
            inventory_event=inventory_event,
        )
        weekly.current_score += delta
        weekly.save(update_fields=["current_score", "updated_at"])

    return {
        "delta": delta,
        "reason": reason,
        "current_score": weekly.current_score,
        "capped": capped,
    }


# 판정 결과 적용 (점수 없음이면 이벤트 없이 응답만)
def apply_judgement(user, judgement, *, item=None, inventory_event=None, today=None):
    if judgement.rule_code is None:
        return no_score(user, judgement.reason, today)

    return record_score(
        user,
        judgement.rule_code,
        judgement.points,
        judgement.reason,
        item=item,
        inventory_event=inventory_event,
        today=today,
    )


# 다 씀 판정 (expiring_used / used_up / 점수 없음)
def judge_use_up(item, days_left, created_days_left, today):
    """
    다 씀 처리가 어느 규칙에 해당하는지 판정합니다. (기능 명세 SCR-01)

    - item: 재고 (ingredient를 함께 불러온 것)
    - days_left: 처리 시점의 남은 일수
    - created_days_left: 등록 시점의 남은 일수 (created 이벤트 값, 없으면 None)
    - today: 처리 날짜
    - 반환: Judgement
    """
    expiring_rule = get_rule(ScoreRule.Code.EXPIRING_USED)
    used_up_rule = get_rule(ScoreRule.Code.USED_UP)
    name = item.ingredient.ingredient_name

    # 등록 다음 날부터 가점
    created_date = timezone.localdate(item.created_at)
    min_days = used_up_rule.params.get("min_days_after_created", 1)
    if (today - created_date).days < min_days:
        return Judgement(None, 0, "등록 당일 처리는 점수가 없어요")

    # 임박 가점 조건: 지금 0~3일 남음 + 등록할 때는 임박이 아니었음 + 직접 수정한 기한이 아님
    max_left = expiring_rule.params.get("max_days_left", 3)
    is_expiring_now = 0 <= days_left <= max_left
    was_expiring = created_days_left is not None and created_days_left <= max_left
    is_manual = item.expiry_source == InventoryItem.ExpirySource.MANUAL

    if expiring_rule.is_active and is_expiring_now and not was_expiring and not is_manual:
        # 남은 일수가 하루 적을수록 가중 (D-3 기본 점수 ~ D-day 기본 + 3)
        bonus = expiring_rule.params.get("bonus_per_day", 1) * (max_left - days_left)
        return Judgement(
            ScoreRule.Code.EXPIRING_USED, expiring_rule.points + bonus, f"임박 재료 {name} 소진"
        )

    return Judgement(ScoreRule.Code.USED_UP, used_up_rule.points, f"{name} 다 씀")


# 버림 판정 (폐기 금액 비례 감점)
def judge_discard(item, value):
    """
    버림 처리의 감점을 계산합니다. 등록일과 관계없이 적용합니다.

    - item: 재고 (ingredient를 함께 불러온 것)
    - value: 버린 금액 (원, 가격 미입력이면 None)
    - 반환: Judgement
    """
    rule = get_rule(ScoreRule.Code.DISCARDED)
    params = rule.params
    name = item.ingredient.ingredient_name

    # 가격 미입력: 기본 감점
    if value is None:
        return Judgement(
            ScoreRule.Code.DISCARDED, params.get("no_price_points", -3), f"{name} 폐기"
        )

    # 1,000원당 기본 점수(-1), 올림, 최소 1단위·최대 max_penalty 단위
    units = math.ceil(value / params.get("won_per_point", 1000))
    units = min(max(units, 1), params.get("max_penalty", 10))

    return Judgement(ScoreRule.Code.DISCARDED, rule.points * units, f"{name} {value:,}원어치 폐기")
