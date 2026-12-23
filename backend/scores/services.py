"""
점수 판정·기록과 주간 점수 확정 로직을 모아 둔 파일입니다. (SCR-01, BAT-03)
판정 함수가 "어느 규칙의 몇 점인지" 정하고, record_score()가 잠금·상한·저장을 맡습니다.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from .models import ScoreEvent, ScoreRule, WeeklyScore

# 하루 가점 합계 상한 (가점 규칙 전체 합산, 감점과 뱃지 보너스는 제외)
DAILY_BONUS_CAP = 10

# 주간 점수 행이 없을 때의 기본 점수 (WeeklyScore.base_score 기본값과 같게)
BASE_SCORE = 50

# 월요일 0시부터 이 시각 전까지는 지난주 점수를 집계하는 시간 (점수를 바꾸지 않음)
SETTLE_END_HOUR = 5
SETTLING_REASON = "월요일 0시~5시는 점수를 집계하는 시간이라 점수가 없어요"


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


# 지금이 점수 집계 시간인지 (월요일 0시~5시, 한국 시간)
def is_settling(now=None):
    """
    - now: 확인할 시각 (None이면 지금)
    """
    local = timezone.localtime(now)
    return local.weekday() == 0 and local.hour < SETTLE_END_HOUR


# 화면에 "이번 주"로 보여 줄 주의 시작일
def get_shown_week_start(now=None):
    """
    집계 시간에는 아직 지난주를 이번 주로 보여 주고, 월요일 5시에 새 주로 넘어갑니다.
    """
    now = now or timezone.now()
    return get_week_start(timezone.localdate(now - timedelta(hours=SETTLE_END_HOUR)))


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
    week_start = get_shown_week_start() if is_settling() else get_week_start(today)
    weekly = WeeklyScore.objects.filter(user=user, week_start=week_start).first()

    return {
        "delta": 0,
        "reason": reason,
        "current_score": weekly.current_score if weekly else BASE_SCORE,
        "capped": False,
    }


# 이번 주 점수 행을 잠그면서 가져옴 (없으면 기본 50점으로 생성, 트랜잭션 안에서 사용)
def lock_weekly_score(user, today):
    # 동시에 둘 다 만들려 하면 유니크 제약으로 하나가 실패하고, get_or_create가 다시 조회함
    weekly, _ = WeeklyScore.objects.select_for_update().get_or_create(
        user=user, week_start=get_week_start(today)
    )
    return weekly


# 점수 기록 (잠금 → 하루 상한 → 점수 이벤트 → 주간 점수)
@transaction.atomic
def record_score(
    user,
    rule_code,
    points,
    reason,
    *,
    item=None,
    inventory_event=None,
    completion=None,
    today=None,
    use_daily_cap=True,
):
    """
    이번 주 점수 행을 잠근 뒤 점수를 반영합니다.
    같은 사용자의 점수 처리는 이 행에서 줄을 서므로, 동시에 처리해도 하루 상한이 깨지지 않습니다.

    - points: 판정 함수가 계산한 점수 (상한 적용 전)
    - item, inventory_event: 출처 (재고 이벤트에서 온 점수면 둘 다)
    - completion: 출처 (요리 완료 점수면 그 완료 기록)
    - use_daily_cap: 하루 상한을 적용할지 (뱃지 보너스는 적용하지 않음)
    - 반환: {"delta": 실제 반영 점수, "reason", "current_score", "capped"}
    """
    today = today or timezone.localdate()

    # 월요일 0시~5시에는 점수를 바꾸지 않음
    if is_settling():
        return no_score(user, SETTLING_REASON, today)

    rule = get_rule(rule_code)

    # 꺼진 규칙은 점수 없음
    if not rule.is_active:
        return no_score(user, reason, today)

    # 이미 확정된 주는 바꾸지 않음 (일요일 자정 직전에 시작한 요청이 확정보다 늦게 도착한 경우)
    weekly = lock_weekly_score(user, today)
    if weekly.is_finalized:
        return no_score(user, SETTLING_REASON, today)

    # 가점이면 오늘 받은 가점 합계로 상한 적용 (감점은 상한과 무관, 취소한 가점은 빼고 셈)
    delta, capped = points, False
    if points > 0 and use_daily_cap:
        today_bonus = (
            ScoreEvent.objects.filter(
                user=user, effective_date=today, delta__gt=0, reverts__isnull=True
            )
            .exclude(rule__code=ScoreRule.Code.BADGE_BONUS)
            .aggregate(total=Sum("delta"))["total"]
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
            completion=completion,
        )
        weekly.current_score += delta
        weekly.save(update_fields=["current_score", "updated_at"])

    return {
        "delta": delta,
        "reason": reason,
        "current_score": weekly.current_score,
        "capped": capped,
    }


# 점수 취소 (INV-07: 원래 기록은 남기고 반대 점수를 원래 주·날짜에 기록)
def reverse_score_events(weekly, events):
    """
    - weekly: 점수를 받은 주의 점수 행 (트랜잭션 안에서 잠근 것)
    - events: 취소할 점수 이벤트 (그 주의 것, 아직 취소하지 않은 것)
    - 반환: 바뀐 점수 (가점을 취소하면 음수)
    """
    total = 0
    for event in events:
        ScoreEvent.objects.create(
            user_id=event.user_id,
            week_start=event.week_start,
            effective_date=event.effective_date,
            rule_id=event.rule_id,
            delta=-event.delta,
            reason_text=f"취소: {event.reason_text}"[:100],
            item_id=event.item_id,
            inventory_event_id=event.inventory_event_id,
            completion_id=event.completion_id,
            reverted_score_event=event,
        )
        total -= event.delta

    if total != 0:
        weekly.current_score += total
        weekly.save(update_fields=["current_score", "updated_at"])
    return total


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


# 요리 완료 점수 (하루 한 번, 재료를 체크하지 않아도 받음)
def score_cooked(user, completion, today):
    """
    같은 날 두 번째 요리부터는 점수가 없습니다. 취소한 요리의 점수는 받은 것으로 치지 않습니다.
    재고 행을 잠근 뒤에 부릅니다. (잠금 순서: 재고 행 → 점수 행)
    """
    rule = get_rule(ScoreRule.Code.COOKED)
    if is_settling() or not rule.is_active:
        return

    # 점수 행을 잠근 뒤에 확인해야 요리 두 건이 동시에 와도 한 번만 받음
    lock_weekly_score(user, today)
    is_scored = ScoreEvent.objects.filter(
        user=user,
        rule=rule,
        effective_date=today,
        reverted_score_event__isnull=True,
        reverts__isnull=True,
    ).exists()
    if not is_scored:
        record_score(user, rule.code, rule.points, "요리 완료", completion=completion, today=today)


# 요리 완료 다 씀 판정 (SCR-01 v2: 먼저 쓸 재료 +3 / 그 외 +2, 겹치면 큰 쪽만)
def judge_completion_use(item, is_use_first, today):
    """
    요리 완료(REC-05)에서 다 쓴 재료 1건이 어느 규칙에 해당하는지 판정합니다.
    칩 끄기·1건 다 씀은 점수가 없어서 이 함수를 쓰지 않습니다.

    - item: 다 쓴 재고 (ingredient를 함께 불러온 것)
    - is_use_first: 먼저 쓸 재료 그룹인지 (요리 완료에서 잠금 직후 한 번 계산한 결과)
    - today: 처리 날짜
    - 반환: Judgement (rule_code가 None이면 점수 없음)
    """
    expiring_rule = get_rule(ScoreRule.Code.EXPIRING_USED)
    used_up_rule = get_rule(ScoreRule.Code.USED_UP)
    name = item.ingredient.ingredient_name

    # 등록 다음 날부터 가점 (같은 날 넣고 바로 쓴 걸로 점수를 쌓지 못하게)
    created_date = timezone.localdate(item.created_at)
    min_days = used_up_rule.params.get("min_days_after_created", 1)
    if (today - created_date).days < min_days:
        return Judgement(None, 0, "등록 당일 처리는 점수가 없어요")

    # 해당하는 규칙 후보 (꺼진 규칙은 빼고, 먼저 쓸 재료를 앞에 둬 점수가 같으면 그쪽)
    candidates = []
    if is_use_first and expiring_rule.is_active:
        candidates.append(
            Judgement(
                ScoreRule.Code.EXPIRING_USED, expiring_rule.points, f"먼저 쓸 재료 {name} 소진"
            )
        )
    if used_up_rule.is_active:
        candidates.append(Judgement(ScoreRule.Code.USED_UP, used_up_rule.points, f"{name} 다 씀"))

    if not candidates:
        return Judgement(None, 0, "지금은 점수를 주지 않는 처리예요")

    # 겹치면 큰 쪽만 (max는 같은 값이면 앞의 것)
    return max(candidates, key=lambda judgement: judgement.points)


# 끝난 주의 점수 확정 (BAT-03, finalize_week 명령)
def finalize_past_weeks(now=None):
    """
    이번 주(월요일 0시 기준)보다 앞선 주 중 아직 확정하지 않은 점수를 확정합니다.
    한 번 거른 주가 있어도 다음 실행 때 함께 확정하고, 이미 확정한 주는 건드리지 않습니다.

    - 반환: 확정한 주간 점수 수
    """
    now = now or timezone.now()
    return WeeklyScore.objects.filter(
        is_finalized=False, week_start__lt=get_week_start(timezone.localdate(now))
    ).update(final_score=F("current_score"), is_finalized=True, finalized_at=now, updated_at=now)
