"""
점수 판정·기록 로직을 모아 둔 파일입니다. (SCR-01)
판정 함수가 "어느 규칙의 몇 점인지" 정하고, record_score()가 잠금·상한·저장을 맡습니다.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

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
