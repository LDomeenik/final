"""
점수 API입니다. (SCR-02~04)
계산은 ranking_services, badge_services, weekly_services에 맡깁니다.
"""

from datetime import timedelta

from rest_framework.decorators import api_view
from rest_framework.response import Response

from common.pagination import ApiCursorPagination
from common.uploads import get_image_url

from .badge_services import equip_badges, get_badge_list, get_equipped_badges
from .ranking_services import (
    get_my_rank,
    get_my_status,
    get_ranking_rows,
    get_ranking_week_start,
    get_region_scores,
)
from .serializers import (
    EquipBadgesSerializer,
    RegionRankingQuerySerializer,
    ScoreEventSerializer,
)
from .services import is_settling
from .weekly_services import get_score_events, get_weekly_summary


# 점수 내역: 최신순 20개씩
class ScoreEventPagination(ApiCursorPagination):
    page_size = 20
    ordering = ("-created_at", "-score_event_id")


# 지역 랭킹 (SCR-04)
@api_view(["GET"])
def region_ranking(request):
    """
    같은 시·군·구 회원의 주간 점수 순위를 반환합니다.

    - 요청: ?week=this|last&region_code=30200 (둘 다 선택)
    - 활동 지역이 없고 region_code도 없으면 region이 null이고 순위표가 비어 있음
    """

    # 1. 어느 주, 어느 지역인지 확인
    query = RegionRankingQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    week_start = get_ranking_week_start(query.validated_data["week"])
    region = query.validated_data.get("region_code") or request.user.region

    data = {
        "week": query.validated_data["week"],
        "week_start": week_start,
        "week_end": week_start + timedelta(days=6),
        "is_settling": is_settling(),
        "region": None,
        "participant_cnt": 0,
        "results": [],
        "my_rank": None,
        "my_status": "no_region",
    }
    if region is None:
        return Response(data)

    # 2. 순위표와 내 순위 (같은 조건의 점수 행을 함께 사용)
    scores = get_region_scores(region, week_start)
    my_rank = get_my_rank(scores, request.user)

    data["region"] = {
        "region_code": region.region_code,
        "sido_name": region.sido_name,
        "sigungu_name": region.sigungu_name,
    }
    data["participant_cnt"] = scores.count()
    data["results"] = [
        {
            "rank": row.rank,
            "user": {
                "id": row.user.id,
                "nickname": row.user.nickname,
                "profile_image_url": get_image_url(row.user.profile_image_path, request),
            },
            "score": row.score,
            "is_me": row.user_id == request.user.id,
        }
        for row in get_ranking_rows(scores)
    ]
    data["my_rank"] = my_rank
    data["my_status"] = get_my_status(request.user, region, my_rank)

    return Response(data)


# 내 뱃지 목록 (SCR-03, 못 받은 뱃지도 진행과 함께)
@api_view(["GET"])
def badge_list(request):
    return Response(
        {"results": get_badge_list(request.user), "equipped": equipped_codes(request.user)}
    )


# 프로필에 붙일 업적 뱃지 고르기 (PUT, 고른 목록 전체를 보냄)
@api_view(["PUT"])
def badge_equip(request):
    serializer = EquipBadgesSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    equip_badges(request.user, serializer.validated_data["codes"])
    return Response({"equipped": equipped_codes(request.user)})


# 지금 프로필에 보이는 뱃지 코드 (순서대로)
def equipped_codes(user):
    return [badge["code"] for badge in get_equipped_badges(user)]


# 이번 주 점수 요약 (SCR-02, 게이지·요일별 점수·최근 기록·요리한 날 진행)
@api_view(["GET"])
def weekly_score(request):
    summary = get_weekly_summary(request.user)
    summary["recent_events"] = ScoreEventSerializer(summary["recent_events"], many=True).data
    return Response(summary)


# 내 점수 내역 (SCR-02, 지난주 기록까지 전체)
@api_view(["GET"])
def score_event_list(request):
    paginator = ScoreEventPagination()
    page = paginator.paginate_queryset(get_score_events(request.user), request)
    return paginator.get_paginated_response(ScoreEventSerializer(page, many=True).data)
