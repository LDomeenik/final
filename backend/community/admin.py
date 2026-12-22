"""
커뮤니티 관리자 화면입니다.
게시글을 조회하며, 피드 정보와 사진을 게시글 화면 안에서 함께 확인합니다.
"""

from django.contrib import admin

from .models import FeedDetail, Post, PostImage


# 게시글 화면 안에서 보여줄 피드 정보
class FeedDetailInline(admin.StackedInline):
    """
    글 종류와 연결된 완료 기록·레시피를 보여줍니다.
    """

    model = FeedDetail
    extra = 0  # 빈 입력 줄을 추가로 띄우지 않음
    raw_id_fields = ("completion", "recipe")


# 게시글 화면 안에서 보여줄 사진 목록
class PostImageInline(admin.TabularInline):
    """
    게시글 상세 화면 아래에 사진 경로를 순서대로 보여줍니다.
    """

    model = PostImage
    extra = 0


# 게시글 관리 화면
@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """
    게시글 목록을 게시판·삭제 여부별로 조회합니다.
    """

    # 목록 화면 설정
    list_display = ("post_id", "board", "author", "content", "is_deleted", "created_at")
    list_filter = ("board", "is_deleted")
    search_fields = ("content", "author__nickname", "author__email")
    list_select_related = ("author",)
    raw_id_fields = ("author",)
    inlines = (FeedDetailInline, PostImageInline)
