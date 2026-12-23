"""
나눔 게시판(COM-05·06)의 요청 검증과 목록 응답입니다.
"""

from rest_framework import serializers

from accounts.models import Region
from accounts.serializers import region_summary

from .models import Post, ShareDetail
from .serializers import PostUpdateSerializer, get_thumbnail_url


# 사용자 글 목록 query string 검증
class UserPostQuerySerializer(serializers.Serializer):
    """
    - board: 게시판 (feed / share, 기본값: feed)
    """

    board = serializers.ChoiceField(choices=Post.Board.choices, default=Post.Board.FEED)


# 지역 코드 → 지역 (사용하는 지역만)
class RegionCodeField(serializers.PrimaryKeyRelatedField):
    default_error_messages = {
        "required": "지역을 골라 주세요.",
        "null": "지역을 골라 주세요.",
        "does_not_exist": "없는 지역이에요. 지역을 다시 골라 주세요.",
    }

    def __init__(self, **kwargs):
        super().__init__(queryset=Region.objects.filter(is_active=True), **kwargs)


# 나눔 목록 query string 검증
class ShareQuerySerializer(serializers.Serializer):
    """
    - region_code: 지역 (보내지 않으면 내 활동 지역, all이면 전체)
    - trade_status: 거래 상태 (선택)
    - share_type: 거래 방식 (선택)
    cursor는 SharePagination이 확인합니다.
    """

    region_code = serializers.CharField(required=False)
    trade_status = serializers.ChoiceField(choices=ShareDetail.TradeStatus.choices, required=False)
    share_type = serializers.ChoiceField(choices=ShareDetail.ShareType.choices, required=False)

    def validate_region_code(self, code):
        if code == "all":
            return None
        return RegionCodeField().run_validation(code)

    def validate(self, attrs):
        if "region_code" not in attrs:
            attrs["region_code"] = self.context["request"].user.region
        return attrs

    # get_shares에 넘길 조건 (고른 것만)
    def get_filters(self):
        data = self.validated_data
        filters = {}
        if data["region_code"] is not None:
            filters["region"] = data["region_code"]
        for name in ["trade_status", "share_type"]:
            if name in data:
                filters[name] = data[name]
        return filters


# 나눔 글 수정 요청 (PATCH /posts/{post_id}/, 보낸 값만 바꿈)
class ShareUpdateSerializer(PostUpdateSerializer):
    """
    - title: 제목 (1~50자)
    - share_type: 거래 방식 (give / exchange)
    - region_code: 거래 지역
    - image_paths: 사진 경로 0~5개 (나눔 글은 사진 없이도 올릴 수 있음)
    본문과 사진 확인은 PostUpdateSerializer와 같습니다.
    """

    badge_codes = None  # 뱃지 태그는 피드 글에만
    title = serializers.CharField(max_length=50)
    share_type = serializers.ChoiceField(choices=ShareDetail.ShareType.choices)
    region_code = RegionCodeField()
    image_paths = serializers.ListField(
        child=serializers.CharField(max_length=300),
        required=False,
        default=list,
        max_length=5,
        error_messages={"max_length": "사진은 5장까지 올릴 수 있어요."},
    )


# 나눔 글 작성 요청 (POST /posts/share/)
class ShareCreateSerializer(ShareUpdateSerializer):
    """
    - region_code: 보내지 않으면 내 활동 지역 (활동 지역이 없으면 필수)
    - item_id: 연결할 내 재고 (선택, 연결할 수 있는지는 services.lock_shareable_item에서 확인)
    """

    region_code = RegionCodeField(required=False)
    item_id = serializers.IntegerField(required=False, allow_null=True, default=None)

    def validate(self, attrs):
        if "region_code" not in attrs:
            attrs["region_code"] = self.context["request"].user.region
        if attrs["region_code"] is None:
            raise serializers.ValidationError({"region_code": ["지역을 골라 주세요."]})
        return attrs


# 거래 상태 변경 요청 (POST /posts/{post_id}/trade-status/)
class TradeStatusSerializer(serializers.Serializer):
    trade_status = serializers.ChoiceField(choices=ShareDetail.TradeStatus.choices)


# 나눔 목록 한 줄
class ShareRowSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="share_detail.title", read_only=True)
    share_type = serializers.CharField(source="share_detail.share_type", read_only=True)
    trade_status = serializers.CharField(source="share_detail.trade_status", read_only=True)
    thumbnail_url = serializers.SerializerMethodField()
    region = serializers.SerializerMethodField()

    # get_posts가 붙인 값
    interest_cnt = serializers.IntegerField(source="reaction_cnt", read_only=True)
    comment_cnt = serializers.IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = [
            "post_id",
            "title",
            "share_type",
            "thumbnail_url",
            "region",
            "trade_status",
            "interest_cnt",
            "comment_cnt",
            "created_at",
        ]

    def get_thumbnail_url(self, post):
        return get_thumbnail_url(post, self.context.get("request"))

    def get_region(self, post):
        return region_summary(post.share_detail.region)
