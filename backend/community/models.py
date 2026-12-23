from django.conf import settings
from django.db import models

from accounts.models import Region
from inventory.models import InventoryItem
from recipes.models import Recipe, RecipeCompletion


# 공통 게시글 (피드·나눔 게시판이 같이 씀)
class Post(models.Model):
    """
    게시판 공통 정보를 저장합니다.
    게시판 전용 정보는 상세 테이블(FeedDetail, ShareDetail)에 1:1로 둡니다.
    삭제해도 행은 지우지 않고 is_deleted만 바꿉니다. (댓글 보존)

    - post_id: 게시글 식별자
    - author: 작성자 (DB 컬럼명: author_id)
    - board: 게시판 (feed: 피드 / share: 나눔)
    - content: 본문
    - is_deleted: 삭제 여부 (기본값: False)
    - deleted_at: 삭제 시각
    - created_at: 작성 시각
    - updated_at: 수정 시각
    """

    # 게시판
    class Board(models.TextChoices):
        FEED = "feed", "피드"
        SHARE = "share", "나눔"

    # 필드 정의
    post_id = models.BigAutoField(primary_key=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="posts",
    )
    board = models.CharField(max_length=10, choices=Board.choices)
    content = models.TextField()
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "post"
        ordering = ["-created_at", "-post_id"]
        indexes = [
            # 게시판별 최신순 목록용
            models.Index(fields=["board", "is_deleted", "created_at"], name="idx_post_board_time"),
            # 작성자별 목록용 (프로필, 팔로우 피드)
            models.Index(fields=["author", "created_at"], name="idx_post_author_time"),
        ]

    def __str__(self):
        return f"{self.post_id} · {self.content[:20]}"


# 피드 전용 정보 (자랑 / 레시피 공유)
class FeedDetail(models.Model):
    """
    피드 글의 종류와 연결된 요리 완료 기록·레시피를 저장합니다.

    - post: 게시글 (기본 키, DB 컬럼명: post_id)
    - feed_type: 글 종류 (brag: 자랑 / recipe: 레시피 공유, 레시피 공유는 COM-03에서 사용)
    - completion: 연결된 요리 완료 기록 (자랑 글의 선택 값, DB 컬럼명: completion_id)
    - recipe: 연결된 레시피 (완료 기록을 연결하면 그 레시피, DB 컬럼명: recipe_id)
    - badges: 글에 태그로 붙인, 작성자가 받은 뱃지 (중간 테이블 feed_badge)
    """

    # 글 종류
    class FeedType(models.TextChoices):
        BRAG = "brag", "자랑"
        RECIPE = "recipe", "레시피"

    # 필드 정의
    post = models.OneToOneField(
        Post,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="feed_detail",
    )
    feed_type = models.CharField(max_length=10, choices=FeedType.choices)
    completion = models.ForeignKey(
        RecipeCompletion,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="feed_details",
    )
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.PROTECT,  # 레시피가 비활성화되어도 글은 유지
        null=True,
        blank=True,
        related_name="feed_details",
    )
    badges = models.ManyToManyField(
        "scores.UserBadge", blank=True, related_name="feed_details", db_table="feed_badge"
    )

    # 데이터베이스 정의
    class Meta:
        db_table = "feed_detail"

    def __str__(self):
        return f"{self.post_id} · {self.get_feed_type_display()}"


# 나눔 전용 정보 (나눔 / 교환)
class ShareDetail(models.Model):
    """
    나눔 글의 제목·지역·거래 상태와 연결된 내 재고를 저장합니다.

    - post: 게시글 (기본 키, DB 컬럼명: post_id)
    - title: 제목
    - share_type: 거래 방식 (give: 나눔 / exchange: 교환)
    - region: 거래 지역 (DB 컬럼명: region_code)
    - trade_status: 거래 상태 (open: 나눔중 ↔ reserved: 예약중 → done: 완료)
    - item: 연결된 재고 (선택, DB 컬럼명: item_id)
    - done_at: 거래 완료 시각
    """

    # 거래 방식
    class ShareType(models.TextChoices):
        GIVE = "give", "나눔"
        EXCHANGE = "exchange", "교환"

    # 거래 상태
    class TradeStatus(models.TextChoices):
        OPEN = "open", "나눔중"
        RESERVED = "reserved", "예약중"
        DONE = "done", "완료"

    # 필드 정의
    post = models.OneToOneField(
        Post,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="share_detail",
    )
    title = models.CharField(max_length=50)
    share_type = models.CharField(max_length=10, choices=ShareType.choices)
    region = models.ForeignKey(
        Region,
        on_delete=models.PROTECT,
        db_column="region_code",
        related_name="share_details",
    )
    trade_status = models.CharField(
        max_length=10, choices=TradeStatus.choices, default=TradeStatus.OPEN
    )
    item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="share_details",
    )
    done_at = models.DateTimeField(null=True, blank=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "share_detail"
        indexes = [
            # 지역·거래 상태별 목록용
            models.Index(fields=["region", "trade_status"], name="idx_share_region_status"),
        ]

    def __str__(self):
        return f"{self.post_id} · {self.title}"


# 게시글 이미지 (글 하나에 최대 5장, 개수는 작성 API에서 확인)
class PostImage(models.Model):
    """
    업로드 API로 먼저 저장한 이미지의 경로를 순서대로 저장합니다.

    - image_id: 이미지 식별자
    - post: 게시글 (DB 컬럼명: post_id)
    - image_path: 이미지 경로
    - sort_order: 표시 순서 (1부터 시작, 1번이 대표 사진)
    - created_at: 저장 시각
    """

    # 필드 정의
    image_id = models.BigAutoField(primary_key=True)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="images")
    image_path = models.CharField(max_length=300)
    sort_order = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "post_image"
        ordering = ["sort_order"]
        constraints = [
            models.UniqueConstraint(fields=["post", "sort_order"], name="uq_post_image_order"),
        ]

    def __str__(self):
        return f"{self.post_id} · {self.sort_order}번 사진"


# 게시글 반응 (피드: 좋아요 / 나눔: 관심)
class PostReaction(models.Model):
    """
    사용자가 글에 누른 반응을 저장합니다. 취소하면 행을 지웁니다. (이력이 필요 없는 데이터)

    - reaction_id: 반응 식별자
    - post: 게시글 (DB 컬럼명: post_id)
    - user: 반응한 사용자 (DB 컬럼명: user_id)
    - created_at: 반응 시각
    """

    # 필드 정의
    reaction_id = models.BigAutoField(primary_key=True)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_reactions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "post_reaction"
        constraints = [
            # 한 사람이 글 하나에 한 번만
            models.UniqueConstraint(fields=["post", "user"], name="uq_post_reaction_user"),
        ]

    def __str__(self):
        return f"{self.user_id} → {self.post_id}"


# 댓글과 1단계 답글
class Comment(models.Model):
    """
    게시글의 댓글을 저장합니다. 답글은 최상위 댓글에만 달 수 있습니다. (작성 API에서 확인)
    삭제해도 행은 지우지 않고 is_deleted만 바꿉니다. (답글 보존)

    - comment_id: 댓글 식별자
    - post: 게시글 (DB 컬럼명: post_id)
    - author: 작성자 (DB 컬럼명: author_id)
    - parent: 부모 댓글 (답글일 때만, DB 컬럼명: parent_id)
    - content: 내용 (500자 이하)
    - is_deleted: 삭제 여부 (기본값: False)
    - created_at: 작성 시각
    - updated_at: 수정 시각
    """

    # 필드 정의
    comment_id = models.BigAutoField(primary_key=True)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="comments",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
    )
    content = models.CharField(max_length=500)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "comment"
        ordering = ["created_at", "comment_id"]
        indexes = [
            # 게시글별 댓글 목록용
            models.Index(fields=["post", "created_at"], name="idx_comment_post_time"),
        ]

    def __str__(self):
        return f"{self.comment_id} · {self.content[:20]}"
