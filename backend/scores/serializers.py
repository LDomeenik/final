"""
점수 API의 요청 검증입니다.
"""

from rest_framework import serializers

from accounts.models import Region


# 지역 랭킹 query string 검증 (SCR-04)
class RegionRankingQuerySerializer(serializers.Serializer):
    """
    - week: this(이번 주) / last(지난주), 기본값: this
    - region_code: 시·군·구 코드, 없으면 내 활동 지역
    통과하면 region_code는 Region 객체로 바뀝니다.
    """

    week = serializers.ChoiceField(choices=["this", "last"], default="this")
    region_code = serializers.CharField(required=False)

    def validate_region_code(self, value):
        region = Region.objects.filter(region_code=value, is_active=True).first()
        if region is None:
            raise serializers.ValidationError("지역을 다시 선택해 주세요.")
        return region
