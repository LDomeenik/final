"""
뱃지 판정·지급·조회 로직입니다. (SCR-03)
조건은 이미 저장된 기록(캡처, 장보기, 글, 나눔, 요리 완료, 주간 점수)으로 매번 계산하고,
채운 순간 바로 줍니다.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from captures.models import Capture, CaptureItem
from community.models import FeedDetail, ShareDetail
from inventory.models import InventoryEvent
from notifications.models import Notification
from notifications.services import create_notification, withdraw_notification
from recipes.completion_services import count_cooked_days
from recipes.models import RecipeCompletion
from shopping.models import ShoppingMemo

from .models import Badge, ScoreEvent, ScoreRule, UserBadge, WeeklyScore
from .services import (
    BASE_SCORE,
    get_shown_week_start,
    get_week_start,
    is_settling,
    lock_weekly_score,
    record_score,
    reverse_score_events,
)

# 프로필에 붙일 수 있는 뱃지 수
MAX_EQUIPPED = 3


# 취소하지 않은 요리 완료 (week_start를 주면 그 주만)
def get_completions(user, week_start=None):
    completions = RecipeCompletion.objects.filter(user=user, cancelled_at__isnull=True)
    if week_start is not None:
        completions = completions.filter(
            created_at__date__gte=week_start, created_at__date__lt=week_start + timedelta(days=7)
        )
    return completions


# 요리마다 다 쓴 재료 수(used_cnt)를 붙임
def annotate_used_cnt(completions):
    return completions.annotate(
        used_cnt=Count("events", filter=Q(events__event_type=InventoryEvent.EventType.CONSUMED))
    )


# ----- 레시피 뱃지 -----
# 이번 주 요리한 날 수 (하루에 여러 번 요리해도 1일)
def count_cooked(user, week_start, params):
    return count_cooked_days(user, week_start), params.get("days", 4)


# 이번 주 요리로 다 쓴 먼저 쓸 재료 수
def count_use_first(user, week_start, params):
    total = get_completions(user, week_start).aggregate(total=Sum("use_first_used_cnt"))["total"]
    return total or 0, params.get("count", 3)


# 이번 주 요리 한 번에 다 쓴 재료 수 (가장 많이 쓴 요리)
def count_used_at_once(user, week_start, params):
    completions = annotate_used_cnt(get_completions(user, week_start))
    return completions.aggregate(most=Max("used_cnt"))["most"] or 0, params.get("count", 3)


# 이번 주 요리 한 번에 다 쓴 먼저 쓸 재료 수 (가장 많이 쓴 요리)
def count_use_first_at_once(user, week_start, params):
    most = get_completions(user, week_start).aggregate(most=Max("use_first_used_cnt"))["most"]
    return most or 0, params.get("count", 2)


# ----- 기능 뱃지 (한 번이라도 했으면 1) -----
# 재료를 하나라도 넣은 캡처
def count_first_capture(user, week_start, params):
    captured = CaptureItem.objects.filter(
        capture__user=user, capture__status=Capture.Status.CONFIRMED, is_excluded=False
    )
    return int(captured.exists()), 1


# 산 것으로 체크한 장보기 메모
def count_first_shopping(user, week_start, params):
    return int(ShoppingMemo.objects.filter(user=user, is_done=True).exists()), 1


# 피드에 쓴 글 (자랑 글 / 레시피 공유 글)
def count_first_brag(user, week_start, params):
    return has_feed_post(user, FeedDetail.FeedType.BRAG), 1


def count_first_recipe_post(user, week_start, params):
    return has_feed_post(user, FeedDetail.FeedType.RECIPE), 1


def has_feed_post(user, feed_type):
    posts = FeedDetail.objects.filter(
        post__author=user, post__is_deleted=False, feed_type=feed_type
    )
    return int(posts.exists())


# ----- 업적 뱃지 (지금까지의 누적) -----
# 요리 완료 횟수 (첫 요리 완료 뱃지도 같이 씀)
def count_cook_total(user, week_start, params):
    return get_completions(user).count(), params.get("count", 1)


# 요리로 다 쓴 먼저 쓸 재료 수
def count_use_first_total(user, week_start, params):
    total = get_completions(user).aggregate(total=Sum("use_first_used_cnt"))["total"]
    return total or 0, params.get("count", 10)


# 거래를 완료한 나눔 수 (첫 나눔 완료 뱃지도 같이 씀)
def count_share_total(user, week_start, params):
    done = ShareDetail.objects.filter(post__author=user, trade_status=ShareDetail.TradeStatus.DONE)
    return done.count(), params.get("count", 1)


# 연속으로 목표 점수를 넘긴 주 수
def count_streak(user, week_start, params):
    """
    이번 주가 목표를 넘겼으면 이번 주까지, 아직이면 지난주까지 이어진 주를 셉니다.
    아직 못 넘긴 주에는 목표보다 1 작은 수까지만 세어, 이번 주를 채워야 뱃지를 받습니다.
    """
    min_score, weeks = params.get("min_score", 80), params.get("weeks", 3)
    first_week = week_start - timedelta(days=7 * (weeks - 1))
    passed = set(
        WeeklyScore.objects.filter(user=user, week_start__range=(first_week, week_start))
        .annotate(score=Coalesce("final_score", "current_score"))
        .filter(score__gte=min_score)
        .values_list("week_start", flat=True)
    )

    streak = 0
    week = week_start - timedelta(days=7)
    while week in passed:
        streak += 1
        week -= timedelta(days=7)
    if week_start in passed:
        streak += 1
    return streak, weeks


# 뱃지 코드 → 진행을 세는 함수 (반환: 지금 값, 목표 값)
# 연속 점수는 다른 뱃지의 보너스까지 더한 점수로 봐야 해서 맨 뒤
PROGRESS_COUNTERS = {
    Badge.Code.WEEKLY_COOKED_DAYS: count_cooked,
    Badge.Code.WEEKLY_USE_FIRST: count_use_first,
    Badge.Code.USE_MANY: count_used_at_once,
    Badge.Code.USE_FIRST_MANY: count_use_first_at_once,
    Badge.Code.FIRST_CAPTURE: count_first_capture,
    Badge.Code.FIRST_COOK: count_cook_total,
    Badge.Code.FIRST_SHOPPING: count_first_shopping,
    Badge.Code.FIRST_BRAG: count_first_brag,
    Badge.Code.FIRST_RECIPE_POST: count_first_recipe_post,
    Badge.Code.FIRST_SHARE: count_share_total,
    Badge.Code.COOK_10: count_cook_total,
    Badge.Code.COOK_30: count_cook_total,
    Badge.Code.COOK_50: count_cook_total,
    Badge.Code.USE_FIRST_10: count_use_first_total,
    Badge.Code.USE_FIRST_50: count_use_first_total,
    Badge.Code.SHARE_5: count_share_total,
    Badge.Code.STREAK_SCORE: count_streak,
}

# 한 번만 받지만 요리를 취소하면 다시 판정할 뱃지 (나머지 한 번만 받는 뱃지는 요리와 관계없음)
COOKING_TOTAL_CODES = {
    code
    for code, counter in PROGRESS_COUNTERS.items()
    if counter in (count_cook_total, count_use_first_total)
}


# 레시피 뱃지를 받게 한 요리 (그 요리를 연결한 글에 뱃지를 보여 줌)
def find_badge_completion(user, code, week_start):
    completions = annotate_used_cnt(get_completions(user, week_start))
    order = ["-created_at", "-completion_id"]
    if code == Badge.Code.USE_MANY:
        order.insert(0, "-used_cnt")
    elif code == Badge.Code.USE_FIRST_MANY:
        order.insert(0, "-use_first_used_cnt")
    return completions.order_by(*order).first()


# 뱃지 보너스 점수의 사유 (회수할 때 이 문구로 그 점수 기록을 찾음)
def get_bonus_reason(badge):
    return f"{badge.name} 뱃지"


# 이 주에 이미 받은 뱃지 (한 번만 받는 뱃지는 주와 관계없이)
def get_earned_badge_ids(user, week_start):
    earned = UserBadge.objects.filter(user=user).filter(
        Q(week_start=week_start) | Q(week_start__isnull=True)
    )
    return set(earned.values_list("badge_id", flat=True))


# 조건을 채운 뱃지 주기 (캡처 저장·요리 완료·장보기 체크·글 작성·나눔 완료 직후에 부름)
@transaction.atomic
def award_badges(user):
    """
    아직 받지 않은 뱃지 중 조건을 채운 것을 모두 주고, 보너스 점수와 알림을 남깁니다.
    저장된 기록으로 판정하므로 여러 번 불러도 한 번만 받습니다.
    월요일 0시~5시에는 주지 않습니다. (점수를 바꾸지 않는 시간, 5시 이후 다음 행동 때 받음)

    - 반환: 이번에 받은 뱃지 목록 [Badge, ...]
    """

    if is_settling():
        return []

    today = timezone.localdate()
    week_start = get_week_start(today)
    badges = {badge.code: badge for badge in Badge.objects.filter(is_active=True)}
    earned_ids = get_earned_badge_ids(user, week_start)

    awarded = []
    for code, count_progress in PROGRESS_COUNTERS.items():
        badge = badges.get(code)
        if badge is None or badge.badge_id in earned_ids:
            continue
        current, target = count_progress(user, week_start, badge.params)
        if current < target:
            continue

        # 잠금 순서를 주간 점수 → 뱃지로 고정 (같은 사용자의 요청이 동시에 와도 서로 기다리지 않게)
        # 점수가 없는 뱃지는 점수 행을 만들지 않음 (50점으로 랭킹에 끼어들지 않게)
        if badge.bonus_points > 0:
            lock_weekly_score(user, today)
        is_first = badge.badge_type == Badge.BadgeType.FIRST
        completion = None
        if badge.category == Badge.Category.RECIPE:
            completion = find_badge_completion(user, code, week_start)
        _, created = UserBadge.objects.get_or_create(
            user=user,
            badge=badge,
            week_start=None if is_first else week_start,
            defaults={"completion": completion},
        )
        if not created:
            continue

        if badge.bonus_points > 0:
            record_score(
                user,
                ScoreRule.Code.BADGE_BONUS,
                badge.bonus_points,
                get_bonus_reason(badge),
                today=today,
                use_daily_cap=False,
            )
        create_notification(
            user,
            Notification.NotifType.BADGE_EARNED,
            f"'{badge.name}' 뱃지를 받았어요",
            target_type="badge",
            target_id=badge.badge_id,
            extra_key="" if is_first else week_start.isoformat(),
        )
        awarded.append(badge)
    return awarded


# 조건을 더 이상 채우지 못하는 뱃지 회수 (요리 완료 취소 직후에 부름, INV-07)
def revoke_badges(user, week_start, weekly):
    """
    그 주에 받은 주간·연속 뱃지와 요리 누적 뱃지를 지금 남은 기록으로 다시 판정해, 조건에
    못 미치면 뱃지와 보너스 점수, 알림을 되돌립니다. 다른 요리로도 조건을 채우고 있으면
    그대로 두고, 레시피 뱃지는 남은 요리에 다시 연결합니다.
    요리와 관계없는 뱃지(첫 캡처, 나눔 등)는 보지 않습니다.

    - week_start: 취소한 요리를 한 주
    - weekly: 그 주의 점수 행 (잠근 것, 요리 점수를 이미 되돌린 상태, 점수 기록이 없으면 None)
    - 반환: 회수한 뱃지 목록 [Badge, ...]
    """

    rows = UserBadge.objects.filter(user=user).filter(
        Q(week_start=week_start) | Q(week_start__isnull=True, badge__code__in=COOKING_TOTAL_CODES)
    )
    earned = {row.badge.code: row for row in rows.select_related("badge")}

    # 연속 점수가 맨 뒤라서, 앞에서 회수한 보너스까지 빠진 점수로 판정함
    revoked = []
    for code, count_progress in PROGRESS_COUNTERS.items():
        if code not in earned:
            continue
        badge = earned[code].badge
        bonus_events = list(
            ScoreEvent.objects.filter(
                user=user,
                week_start=week_start,
                rule__code=ScoreRule.Code.BADGE_BONUS,
                reason_text=get_bonus_reason(badge),
                reverted_score_event__isnull=True,
                reverts__isnull=True,
            )
        )

        if code == Badge.Code.STREAK_SCORE:
            # 이 뱃지의 보너스 덕분에 목표를 넘긴 것은 치지 않음 (지난주까지의 점수는 바뀌지 않음)
            bonus = sum(event.delta for event in bonus_events)
            score = weekly.current_score if weekly else BASE_SCORE
            is_kept = score - bonus >= badge.params.get("min_score", 80)
        else:
            current, target = count_progress(user, week_start, badge.params)
            is_kept = current >= target
        if is_kept:
            if badge.category == Badge.Category.RECIPE:
                earned[code].completion = find_badge_completion(user, code, week_start)
                earned[code].save(update_fields=["completion"])
            continue

        if bonus_events:
            reverse_score_events(weekly, bonus_events)
        earned_week = earned[code].week_start  # 한 번만 받는 뱃지는 None
        earned[code].delete()
        withdraw_notification(
            user,
            Notification.NotifType.BADGE_EARNED,
            target_id=badge.badge_id,
            extra_key=earned_week.isoformat() if earned_week else "",
        )
        revoked.append(badge)
    return revoked


# 받은 뱃지 응답 (badges_earned)
def summarize_awarded(badges):
    return [
        {
            "code": badge.code,
            "name": badge.name,
            "icon": badge.icon,
            "category": badge.category,
            "bonus_points": badge.bonus_points,
        }
        for badge in badges
    ]


# 내 뱃지 목록 (GET /badges/, 못 받은 뱃지도 진행과 함께)
def get_badge_list(user):
    """
    is_earned: 한 번만 받는 뱃지는 받은 적이 있는지, 주마다 받는 뱃지는 이번 주에 받았는지
    (한 번이라도 받았는지는 earned_count로 확인)
    """

    week_start = get_shown_week_start()
    earned_ids = get_earned_badge_ids(user, week_start)
    totals = {
        row["badge_id"]: row
        for row in UserBadge.objects.filter(user=user)
        .values("badge_id")
        .annotate(count=Count("pk"), last=Max("earned_at"))
        .order_by()
    }

    results = []
    for badge in Badge.objects.filter(is_active=True):
        current, target = PROGRESS_COUNTERS[badge.code](user, week_start, badge.params)
        total = totals.get(badge.badge_id, {"count": 0, "last": None})
        results.append(
            {
                "code": badge.code,
                "name": badge.name,
                "description": badge.description,
                "icon": badge.icon,
                "category": badge.category,
                "badge_type": badge.badge_type,
                "bonus_points": badge.bonus_points,
                "is_earned": badge.badge_id in earned_ids,
                "earned_count": total["count"],
                "last_earned_at": timezone.localtime(total["last"]) if total["last"] else None,
                "progress": {"current": min(current, target), "target": target},
            }
        )
    return results


# 받은 업적 뱃지와 횟수 (최근에 받은 순서)
def get_earned_achievements(user):
    return list(
        UserBadge.objects.filter(
            user=user, badge__category=Badge.Category.ACHIEVEMENT, badge__is_active=True
        )
        .values(code=F("badge__code"), name=F("badge__name"), icon=F("badge__icon"))
        .annotate(count=Count("pk"), last=Max("earned_at"))
        .order_by("-last", "-badge__sort_order")
    )


# 프로필에 붙은 업적 뱃지 (3개까지)
def get_equipped_badges(user):
    """
    고른 적이 있으면 고른 순서대로, 없으면 최근에 받은 업적을 보여 줍니다.
    요리 취소로 회수된 뱃지는 고른 목록에 남아 있어도 보여 주지 않습니다.
    """
    earned = {row["code"]: row for row in get_earned_achievements(user)}
    codes = user.equipped_badges
    if codes is None:
        codes = list(earned)
    return [
        {key: earned[code][key] for key in ("code", "name", "icon", "count")}
        for code in codes
        if code in earned
    ][:MAX_EQUIPPED]


# 프로필에 붙일 뱃지 고르기 (받은 업적 뱃지만, 빈 목록이면 아무것도 붙이지 않음)
def equip_badges(user, codes):
    earned_codes = {row["code"] for row in get_earned_achievements(user)}
    if not set(codes) <= earned_codes:
        raise ValidationError({"codes": ["받은 업적 뱃지만 붙일 수 있어요."]})
    user.equipped_badges = codes
    user.save(update_fields=["equipped_badges"])
