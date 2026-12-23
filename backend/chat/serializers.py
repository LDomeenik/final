"""
채팅 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from common.uploads import get_image_url, is_own_image
from community.serializers import AuthorSerializer, get_thumbnail_url

from .models import ChatMessage, ChatReport
from .services import get_partner

# 삭제된 메시지 자리에 보여 줄 문구
DELETED_MESSAGE = "삭제된 메시지입니다"


# 메시지 목록 query string 검증
class MessageQuerySerializer(serializers.Serializer):
    before = serializers.IntegerField(min_value=1, required=False)


# 메시지 보내기 요청 (POST /chats/{room_id}/messages/)
class MessageCreateSerializer(serializers.Serializer):
    """
    - content: 내용 (500자 이하, 사진이 있으면 비워도 됨)
    - image_path: 사진 경로 (선택, 업로드 용도 chat)
    """

    content = serializers.CharField(max_length=500, allow_blank=True, default="")
    image_path = serializers.CharField(max_length=300, allow_blank=True, default="")

    def validate_image_path(self, path):
        if path == "":
            return path
        # 한 사진을 두 메시지가 같이 쓰면, 하나를 지울 때 다른 쪽 사진도 사라짐
        is_used = ChatMessage.objects.filter(image_path=path).exists()
        if is_used or not is_own_image(self.context["request"].user, path, "chat"):
            raise serializers.ValidationError("사진을 다시 올려 주세요.")
        return path

    def validate(self, data):
        if data["content"] == "" and data["image_path"] == "":
            raise serializers.ValidationError({"content": "내용이나 사진을 넣어 주세요."})
        return data


# 메시지 수정 요청 (PATCH /chat-messages/{message_id}/)
class MessageUpdateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=500)


# 읽음 처리 요청 (POST /chats/{room_id}/read/)
class ReadSerializer(serializers.Serializer):
    message_id = serializers.IntegerField(min_value=1)


# 신고 요청 (POST /chats/{room_id}/report/)
class ReportSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=ChatReport.Reason.choices)
    detail = serializers.CharField(max_length=500, allow_blank=True, default="")
    message_id = serializers.IntegerField(
        min_value=1, required=False, allow_null=True, default=None
    )


# 메시지 하나
class MessageSerializer(serializers.ModelSerializer):
    content = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = ChatMessage
        fields = [
            "message_id",
            "content",
            "image_url",
            "is_mine",
            "is_edited",
            "is_deleted",
            "created_at",
        ]

    def get_content(self, message):
        if message.is_deleted:
            return DELETED_MESSAGE
        return message.content

    def get_image_url(self, message):
        return get_image_url(message.image_path, self.context["request"])

    def get_is_mine(self, message):
        return message.sender_id == self.context["request"].user.id


# 채팅 상대
def partner_summary(request, room):
    partner = get_partner(request.user, room)
    data = AuthorSerializer(partner, context={"request": request}).data
    data["is_withdrawn"] = not partner.is_active
    return data


# 채팅방이 연결된 나눔 글
def post_summary(request, room):
    post = room.post
    return {
        "post_id": post.post_id,
        "title": post.share_detail.title,
        "trade_status": post.share_detail.trade_status,
        "thumbnail_url": get_thumbnail_url(post, request),
        "is_deleted": post.is_deleted,
    }
