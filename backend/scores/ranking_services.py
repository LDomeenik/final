"""
지역 랭킹을 계산하는 파일입니다. (SCR-04)
같은 시·군·구 회원의 주간 점수를 높은 순으로 줄 세우고, 내 순위를 함께 구합니다.
"""

from datetime import timedelta

from django.db.models import Count, F, Min, Window
from django.db.models.functions import Coalesce, Collate, Rank
from django.utils import timezone

from .models import WeeklyScore
from .services import get_week_start

# 순위표에 보여 줄 줄 수 (내 순위는 이 밖이어도 따로 응답)
RANKING_LIMIT = 50


# 조회할 주의 시작일 (이번 주 / 지난주)
def get_ranking_week_start(week, today=None):
    """
    - week: "this"(이번 주) 또는 "last"(지난주)
    - 반환: 그 주 월요일 (date)
    """
    week_start = get_week_start(today or timezone.localdate())
    return week_start - timedelta(days=7) if week == "last" else week_start


# 순위에 들어가는 주간 점수
def get_region_scores(region, week_start):
    """
    그 지역·그 주의 점수 행만 고릅니다.
    순위표·내 순위·참여 인원이 모두 이 조건을 써서 숫자가 어긋나지 않습니다.

    - 비공개 계정과 탈퇴 회원은 제외
    - 점수 기록이 없는 회원은 주간 점수 행이 없어서 자연히 빠짐
    - score: 확정된 주는 확정 점수, 아직이면 현재 점수
    """
    return WeeklyScore.objects.filter(
        week_start=week_start,
        user__region=region,
        user__is_public=True,
        user__is_active=True,
    ).annotate(score=Coalesce("final_score", "current_score"))


# 순위표 (상위 50줄)
def get_ranking_rows(scores):
    """
    동점은 같은 순위이고 다음 순위는 건너뜁니다. (90, 80, 80, 70 → 1, 2, 2, 4위)
    동점끼리는 닉네임 가나다순입니다. (글자 코드 순서 C로 정렬)
    """
    return (
        scores.select_related("user")
        .annotate(rank=Window(expression=Rank(), order_by=F("score").desc()))
        .order_by("-score", Collate("user__nickname", "C"))[:RANKING_LIMIT]
    )


# 내 순위
def get_my_rank(scores, user):
    """
    - scores: get_region_scores() 결과
    - 반환: {"rank", "score", "next_rank", "points_to_next"} (순위에 없으면 None)
      next_rank·points_to_next: 바로 위 순위와 그 점수까지 남은 점수 (1위면 None)
    """
    mine = scores.filter(user=user).first()
    if mine is None:
        return None

    # 나보다 점수가 높은 사람 수 + 1 = 내 순위, 그중 가장 낮은 점수 = 바로 위 순위의 점수
    above = scores.filter(score__gt=mine.score).aggregate(cnt=Count("pk"), closest=Min("score"))

    next_rank = points_to_next = None
    if above["cnt"] > 0:
        next_rank = scores.filter(score__gt=above["closest"]).count() + 1
        points_to_next = above["closest"] - mine.score

    return {
        "rank": above["cnt"] + 1,
        "score": mine.score,
        "next_rank": next_rank,
        "points_to_next": points_to_next,
    }


# 내가 순위에 없는 이유 (화면 안내용)
def get_my_status(user, region, my_rank):
    """
    - ranked: 순위 있음
    - no_region: 활동 지역을 설정하지 않음
    - other_region: 내 활동 지역이 아닌 곳을 보는 중
    - private: 비공개 계정
    - no_score: 그 주에 점수 기록이 없음
    """
    if my_rank is not None:
        return "ranked"
    if user.region_id is None:
        return "no_region"
    if user.region_id != region.pk:
        return "other_region"
    if not user.is_public:
        return "private"
    return "no_score"
