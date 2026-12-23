"""
이번 주 점수 요약을 계산하는 파일입니다. (SCR-02)
점수 게이지, 요일별 누적 점수, 최근 점수 기록, 이번 주 요리한 날 진행을 한 번에 구합니다.
새로 저장하는 값은 없고 점수 이벤트와 주간 점수를 읽기만 합니다.
"""

from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from recipes.completion_services import count_cooked_days, get_cooked_days_target

from .models import ScoreEvent, WeeklyScore
from .services import BASE_SCORE, get_shown_week_start, is_settling

# 게이지의 끝 점수 (점수는 이보다 커질 수 있고, 게이지만 여기서 멈춤)
GAUGE_MAX = 100

# 요약에 함께 보여 줄 최근 점수 기록 수 (전체는 점수 내역에서)
RECENT_EVENT_LIMIT = 5


# 내 점수 기록 (최신순, 요약의 최근 기록과 점수 내역이 같이 사용)
def get_score_events(user):
    return (
        ScoreEvent.objects.filter(user=user)
        .select_related("rule")
        .order_by("-created_at", "-score_event_id")
    )


# 요일별 누적 점수 (월~일 7칸)
def get_daily_scores(user, week_start, base_score):
    """
    기본 점수에서 시작해 날마다 그날의 점수 변화를 더합니다. 점수가 없던 날은 전날과 같습니다.

    - week_start: 조회할 주의 월요일 (date)
    - base_score: 그 주의 시작 점수
    - 반환: [{"date", "score"}, ...] 7개, 아직 오지 않은 날의 score는 None
    """

    # 날짜별 점수 변화 합계 (쿼리 1번)
    delta_by_date = dict(
        ScoreEvent.objects.filter(user=user, week_start=week_start)
        .values("effective_date")
        .annotate(total=Sum("delta"))
        .values_list("effective_date", "total")
    )

    today = timezone.localdate()
    score = base_score
    daily = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        score += delta_by_date.get(day, 0)
        daily.append({"date": day, "score": score if day <= today else None})
    return daily


# 이번 주 점수 요약 (GET /scores/weekly/)
def get_weekly_summary(user):
    """
    월요일 0시~5시(점수 집계 시간)에는 랭킹·뱃지와 같게 아직 지난주를 보여 줍니다.
    주간 점수 행은 그 주 첫 점수 때 생기므로, 없으면 기본 50점으로 봅니다. (조회할 때 만들지 않음)

    - 반환: 응답 형식의 dict (recent_events만 ScoreEvent 쿼리셋)
    """

    week_start = get_shown_week_start()
    weekly = WeeklyScore.objects.filter(user=user, week_start=week_start).first()
    current_score = weekly.current_score if weekly else BASE_SCORE
    base_score = weekly.base_score if weekly else BASE_SCORE

    return {
        "week_start": week_start,
        "week_end": week_start + timedelta(days=6),
        "is_settling": is_settling(),
        "current_score": current_score,
        "gauge": min(max(current_score, 0), GAUGE_MAX),
        "is_full": current_score >= GAUGE_MAX,
        "daily": get_daily_scores(user, week_start, base_score),
        "recent_events": get_score_events(user).filter(week_start=week_start)[:RECENT_EVENT_LIMIT],
        "challenge": {
            "cooked_days": count_cooked_days(user, week_start),
            "target_days": get_cooked_days_target(),
        },
    }
