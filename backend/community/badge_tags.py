"""
피드 글의 뱃지 태그입니다. (SCR-03, 예: #한번에재료3개소진)
작성자가 받은 뱃지 중에서 고르고, 받은 기록(UserBadge)에 연결합니다.
요리 취소로 뱃지를 회수하면 받은 기록이 지워지면서 글의 태그도 함께 사라집니다.
"""

from rest_framework import serializers

from scores.models import Badge, UserBadge

MAX_TAGS = 5

# 글을 쓰면서 받는 뱃지 (그 글에 자동으로 붙음)
WRITING_BADGE_CODES = [Badge.Code.FIRST_BRAG, Badge.Code.FIRST_RECIPE_POST]


# 요청의 뱃지 코드 목록 → 받은 뱃지 목록
class BadgeCodesField(serializers.ListField):
    """
    받지 않은 뱃지가 있으면 오류입니다. 여러 번 받은 뱃지는 가장 최근 기록을 씁니다.
    보내지 않으면 검증 결과에도 없습니다. (작성은 태그 없음, 수정은 그대로)
    """

    def __init__(self, **kwargs):
        super().__init__(
            child=serializers.CharField(max_length=30),
            required=False,
            max_length=MAX_TAGS,
            error_messages={"max_length": "뱃지는 {max_length}개까지 붙일 수 있어요."},
            **kwargs,
        )

    def to_internal_value(self, data):
        codes = set(super().to_internal_value(data))
        rows = UserBadge.objects.filter(
            user=self.context["request"].user, badge__code__in=codes
        ).select_related("badge")
        latest = {row.badge.code: row for row in rows.order_by("earned_at")}
        if set(latest) != codes:
            raise serializers.ValidationError("받은 뱃지만 붙일 수 있어요.")
        return list(latest.values())


# 글을 쓰면서 받은 뱃지를 그 글에 붙임
def add_writing_badges(post, badges):
    """
    - badges: 글을 저장한 직후 받은 뱃지 [Badge, ...] (award_badges 결과)
    """
    written = [badge for badge in badges if badge.code in WRITING_BADGE_CODES]
    if written:
        post.feed_detail.badges.add(
            *UserBadge.objects.filter(user_id=post.author_id, badge__in=written)
        )


# 응답의 badge_tags (도감과 같은 순서)
def get_badge_tags(feed_detail):
    badges = sorted((row.badge for row in feed_detail.badges.all()), key=lambda b: b.sort_order)
    return [{"code": badge.code, "name": badge.name} for badge in badges]
