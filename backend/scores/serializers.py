"""
점수 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from accounts.models import Region

from .badge_services import MAX_EQUIPPED
from .models import ScoreEvent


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


# 프로필에 붙일 뱃지 입력 검증 (SCR-03)
class EquipBadgesSerializer(serializers.Serializer):
    codes = serializers.ListField(
        child=serializers.CharField(max_length=30),
        max_length=MAX_EQUIPPED,
        error_messages={"max_length": "뱃지는 {max_length}개까지 붙일 수 있어요."},
    )

    # 같은 뱃지는 한 번만
    def validate_codes(self, value):
        return list(dict.fromkeys(value))


# 점수 기록 한 줄 (SCR-02, 점수 요약의 최근 기록과 점수 내역에서 사용)
class ScoreEventSerializer(serializers.ModelSerializer):
    """
    - reason: 화면 표시 사유 (예: 먼저 쓸 재료 두부 소진)
    - rule_code: 규칙 코드 (rule을 함께 불러온 쿼리셋으로 사용)
    - effective_date: 점수가 반영된 날짜
    """

    reason = serializers.CharField(source="reason_text")
    rule_code = serializers.CharField(source="rule.code")

    class Meta:
        model = ScoreEvent
        fields = [
            "score_event_id",
            "delta",
            "reason",
            "rule_code",
            "effective_date",
            "created_at",
        ]
