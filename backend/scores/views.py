from datetime import timedelta

from rest_framework.decorators import api_view
from rest_framework.response import Response

from common.uploads import get_image_url

from .badge_services import get_badge_list
from .ranking_services import (
    get_my_rank,
    get_my_status,
    get_ranking_rows,
    get_ranking_week_start,
    get_region_scores,
)
from .serializers import RegionRankingQuerySerializer
from .services import is_settling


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
    return Response({"results": get_badge_list(request.user)})
