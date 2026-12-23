"""
커뮤니티 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from accounts.serializers import region_summary
from common.uploads import get_image_url, is_own_image
from inventory.models import InventoryItem
from recipes.models import RecipeCompletion

from .badge_tags import BadgeCodesField, get_badge_tags
from .models import Comment, FeedDetail, Post
from .services import get_linkable_completions

# 피드 카드에 보여 줄 본문 길이 (더 길면 …)
PREVIEW_LENGTH = 100

# 본문 최대 길이
CONTENT_MAX_LENGTH = 2000

# 삭제된 댓글 자리에 보여 줄 문구
DELETED_COMMENT = "삭제된 댓글입니다"


# 피드 목록 query string 검증
class FeedQuerySerializer(serializers.Serializer):
    """
    - scope: 범위 (all: 전체 / following: 팔로잉, 기본값: all)
    - type: 글 종류 (all / brag / recipe, 기본값: all)
    cursor는 FeedPagination이 확인합니다.
    """

    scope = serializers.ChoiceField(choices=["all", "following"], default="all")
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


# 연결된 레시피 (없거나 볼 수 없는 비공개 계정의 레시피면 null)
def get_recipe_summary(post):
    if not post.is_recipe_visible:
        return None
    recipe = post.feed_detail.recipe
    return {"recipe_id": recipe.recipe_id, "recipe_name": recipe.recipe_name}


# 대표 사진 (첫 번째 사진, 없으면 null)
def get_thumbnail_url(post, request):
    for image in post.images.all():
        return get_image_url(image.image_path, request)
    return None


# 연결된 재고 (없으면 null, is_active가 false면 이미 처리된 재고)
def get_share_item(share_detail):
    item = share_detail.item
    if item is None:
        return None
    return {
        "item_id": item.item_id,
        "ingredient_name": item.ingredient.ingredient_name,
        "is_active": item.status == InventoryItem.Status.ACTIVE,
    }


# 피드 카드 한 장
class FeedCardSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    feed_type = serializers.CharField(source="feed_detail.feed_type", read_only=True)
    thumbnail_url = serializers.SerializerMethodField()
    content_preview = serializers.SerializerMethodField()
    completion_badge = serializers.SerializerMethodField()
    badge_tags = serializers.SerializerMethodField()
    recipe = serializers.SerializerMethodField()

    # get_posts가 붙인 값
    like_cnt = serializers.IntegerField(source="reaction_cnt", read_only=True)
    is_liked = serializers.BooleanField(source="is_reacted", read_only=True)
    comment_cnt = serializers.IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = [
            "post_id",
            "author",
            "feed_type",
            "thumbnail_url",
            "content_preview",
            "completion_badge",
            "badge_tags",
            "recipe",
            "like_cnt",
            "comment_cnt",
            "is_liked",
            "created_at",
        ]

    def get_thumbnail_url(self, post):
        return get_thumbnail_url(post, self.context.get("request"))

    def get_content_preview(self, post):
        if len(post.content) <= PREVIEW_LENGTH:
            return post.content
        return post.content[:PREVIEW_LENGTH] + "…"

    def get_completion_badge(self, post):
        return get_completion_badge(post.feed_detail)

    def get_badge_tags(self, post):
        return get_badge_tags(post.feed_detail)

    def get_recipe(self, post):
        return get_recipe_summary(post)


# 게시글 상세 (GET /posts/{post_id}/, 작성·수정 응답도 같은 모양)
class PostDetailSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    images = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    feed = serializers.SerializerMethodField()
    share = serializers.SerializerMethodField()

    # get_posts가 붙인 값
    reaction_cnt = serializers.IntegerField(read_only=True)
    is_reacted = serializers.BooleanField(read_only=True)
    comment_cnt = serializers.IntegerField(read_only=True)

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
            "share",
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

    # 게시판에 맞는 쪽만 채우고 다른 쪽은 null
    def get_feed(self, post):
        if post.board != Post.Board.FEED:
            return None
        return {
            "feed_type": post.feed_detail.feed_type,
            "completion_badge": get_completion_badge(post.feed_detail),
            "badge_tags": get_badge_tags(post.feed_detail),
            "recipe": get_recipe_summary(post),
        }

    def get_share(self, post):
        if post.board != Post.Board.SHARE:
            return None
        detail = post.share_detail
        return {
            "title": detail.title,
            "share_type": detail.share_type,
            "region": region_summary(detail.region),
            "trade_status": detail.trade_status,
            "item": get_share_item(detail),
        }


# 글 수정 요청 (PATCH /posts/{post_id}/, 보낸 값만 바꿈)
class PostUpdateSerializer(serializers.Serializer):
    """
    - content: 본문 (1~2000자)
    - image_paths: 사진 경로 1~5개 (남길 사진 포함 전체, 순서대로)
    - badge_codes: 태그로 붙일, 내가 받은 뱃지 (0~5개 전체)
    completion_id는 바꿀 수 없어서 보내도 무시합니다. (API 명세 0.4)

    수정할 때는 context의 post에 이미 붙어 있는 사진도 다시 보낼 수 있습니다.
    """

    content = serializers.CharField(max_length=CONTENT_MAX_LENGTH)
    image_paths = serializers.ListField(
        child=serializers.CharField(max_length=300),
        min_length=1,
        max_length=5,
        error_messages={
            "min_length": "사진을 1장 이상 올려 주세요.",
            "max_length": "사진은 5장까지 올릴 수 있어요.",
        },
    )
    badge_codes = BadgeCodesField()

    def validate_image_paths(self, paths):
        if len(set(paths)) != len(paths):
            raise serializers.ValidationError("같은 사진이 두 번 들어 있어요.")

        # 이미 이 글에 붙어 있는 사진
        current_paths = set()
        post = self.context.get("post")
        if post is not None:
            for image in post.images.all():
                current_paths.add(image.image_path)

        user = self.context["request"].user
        for path in paths:
            if path not in current_paths and not is_own_image(user, path, "post"):
                raise serializers.ValidationError("사진을 다시 올려 주세요.")
        return paths


# 자랑 글에 연결할 완료 기록 한 줄 (GET /posts/feed/completions/)
class LinkableCompletionSerializer(serializers.ModelSerializer):
    """
    - badge_codes: 그 요리로 받은 레시피 뱃지 (화면이 태그로 미리 골라 둠)
    """

    recipe_name = serializers.CharField(source="recipe.recipe_name", read_only=True)
    badge_codes = serializers.SerializerMethodField()

    class Meta:
        model = RecipeCompletion
        fields = [
            "completion_id",
            "recipe_id",
            "recipe_name",
            "use_first_used_cnt",
            "badge_codes",
            "created_at",
        ]

    def get_badge_codes(self, completion):
        return [row.badge.code for row in completion.earned_badges.all()]


# 자랑 글 작성 요청 (POST /posts/feed/brag/)
class BragCreateSerializer(PostUpdateSerializer):
    """
    - completion_id: 연결할 요리 완료 기록 (선택, 최근 7일 안의 내 기록)
    """

    completion_id = serializers.IntegerField(required=False, allow_null=True, default=None)

    # 번호를 완료 기록으로 바꿈 (남의 기록인지, 7일이 지났는지는 구분해서 알려 주지 않음)
    def validate_completion_id(self, completion_id):
        if completion_id is None:
            return None
        completions = get_linkable_completions(self.context["request"].user)
        completion = completions.filter(completion_id=completion_id).first()
        if completion is None:
            raise serializers.ValidationError("최근 7일 안에 내가 완료한 요리만 연결할 수 있어요.")
        return completion


# 댓글 작성 요청 (POST /posts/{post_id}/comments/)
class CommentCreateSerializer(serializers.Serializer):
    """
    - content: 내용 (1~500자)
    - parent_id: 답글을 달 댓글 번호 (선택, 최상위 댓글인지는 services.create_comment에서 확인)
    """

    content = serializers.CharField(max_length=500)
    parent_id = serializers.IntegerField(required=False, allow_null=True, default=None)


# 댓글 수정 요청 (PATCH /comments/{comment_id}/)
class CommentUpdateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=500)


# 댓글·답글 하나
class CommentSerializer(serializers.ModelSerializer):
    """
    삭제된 댓글은 작성자와 원래 내용을 응답에 담지 않습니다. (화면에서 숨겨도 응답에는 보이므로)
    """

    author = serializers.SerializerMethodField()
    content = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = [
            "comment_id",
            "parent_id",
            "author",
            "content",
            "is_deleted",
            "is_mine",
            "created_at",
        ]

    def get_author(self, comment):
        if comment.is_deleted:
            return None
        return AuthorSerializer(comment.author, context=self.context).data

    def get_content(self, comment):
        if comment.is_deleted:
            return DELETED_COMMENT
        return comment.content

    def get_is_mine(self, comment):
        if comment.is_deleted:
            return False
        return comment.author_id == self.context["request"].user.id


# 댓글 목록의 최상위 댓글 (답글 포함)
class CommentTreeSerializer(CommentSerializer):
    replies = CommentSerializer(source="reply_list", many=True, read_only=True)

    class Meta(CommentSerializer.Meta):
        fields = [*CommentSerializer.Meta.fields, "replies"]
