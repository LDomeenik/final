"""
커뮤니티 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from common.uploads import get_image_url

from .models import FeedDetail, Post

# 피드 카드에 보여 줄 본문 길이 (더 길면 …)
PREVIEW_LENGTH = 100


# 피드 목록 query string 검증
class FeedQuerySerializer(serializers.Serializer):
    """
    - scope: 범위 (지금은 all만, following은 팔로우 기능 COM-09에서 추가)
    - type: 글 종류 (all / brag / recipe, 기본값: all)
    cursor는 FeedPagination이 확인합니다.
    """

    scope = serializers.ChoiceField(choices=["all"], default="all")
    type = serializers.ChoiceField(choices=["all", *FeedDetail.FeedType.values], default="all")


# 작성자 (글·댓글 공통)
class AuthorSerializer(serializers.Serializer):
    def to_representation(self, user):
        return {
            "id": user.id,
            "nickname": user.nickname,
            "profile_image_url": get_image_url(
                user.profile_image_path, self.context.get("request")
            ),
        }


# 소진 배지 (연결된 완료 기록이 없으면 null)
def get_completion_badge(feed_detail):
    if feed_detail.completion is None:
        return None
    return {"use_first_used_cnt": feed_detail.completion.use_first_used_cnt}


# 연결된 레시피 (없으면 null)
def get_recipe_summary(feed_detail):
    if feed_detail.recipe is None:
        return None
    return {
        "recipe_id": feed_detail.recipe.recipe_id,
        "recipe_name": feed_detail.recipe.recipe_name,
    }


# 피드 카드 한 장
class FeedCardSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    feed_type = serializers.CharField(source="feed_detail.feed_type", read_only=True)
    thumbnail_url = serializers.SerializerMethodField()
    content_preview = serializers.SerializerMethodField()
    completion_badge = serializers.SerializerMethodField()
    recipe = serializers.SerializerMethodField()

    # 아직 연결 전이라 항상 0과 false (like: COM-08, comment: COM-07)
    like_cnt = serializers.IntegerField(read_only=True, default=0)
    comment_cnt = serializers.IntegerField(read_only=True, default=0)
    is_liked = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = Post
        fields = [
            "post_id",
            "author",
            "feed_type",
            "thumbnail_url",
            "content_preview",
            "completion_badge",
            "recipe",
            "like_cnt",
            "comment_cnt",
            "is_liked",
            "created_at",
        ]

    # 대표 사진 (첫 번째 사진)
    def get_thumbnail_url(self, post):
        for image in post.images.all():
            return get_image_url(image.image_path, self.context.get("request"))
        return None

    def get_content_preview(self, post):
        if len(post.content) <= PREVIEW_LENGTH:
            return post.content
        return post.content[:PREVIEW_LENGTH] + "…"

    def get_completion_badge(self, post):
        return get_completion_badge(post.feed_detail)

    def get_recipe(self, post):
        return get_recipe_summary(post.feed_detail)


# 게시글 상세 (GET /posts/{post_id}/, 작성·수정 응답도 같은 모양)
class PostDetailSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    images = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    feed = serializers.SerializerMethodField()

    # 아직 연결 전이라 항상 0과 false (reaction: COM-08, comment: COM-07)
    reaction_cnt = serializers.IntegerField(read_only=True, default=0)
    is_reacted = serializers.BooleanField(read_only=True, default=False)
    comment_cnt = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Post
        fields = [
            "post_id",
            "board",
            "author",
            "content",
            "images",
            "reaction_cnt",
            "is_reacted",
            "comment_cnt",
            "is_mine",
            "created_at",
            "feed",
        ]

    # image_path는 수정 화면에서 남길 사진을 다시 보낼 때 사용
    def get_images(self, post):
        images = []
        for image in post.images.all():
            images.append(
                {
                    "image_path": image.image_path,
                    "url": get_image_url(image.image_path, self.context["request"]),
                }
            )
        return images

    def get_is_mine(self, post):
        return post.author_id == self.context["request"].user.id

    def get_feed(self, post):
        return {
            "feed_type": post.feed_detail.feed_type,
            "completion_badge": get_completion_badge(post.feed_detail),
            "recipe": get_recipe_summary(post.feed_detail),
        }
