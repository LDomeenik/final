"""
나눔 글 1:1 채팅(COM-10) 테스트입니다.
"""

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.services import withdraw_user
from common.test_uploads import make_file
from community.services import delete_post
from community.test_shares import ShareTestBase
from notifications.models import Notification

from .models import ChatBlock, ChatMessage, ChatReport, ChatRoom


# 나눔 글은 other가 쓰고, user가 채팅을 걺 (stranger는 관계없는 사람)
class ChatTestBase(ShareTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.stranger = get_user_model().objects.create_user(
            email="stranger@example.com", password="pass1234!", nickname="낯선이"
        )

    def setUp(self):
        super().setUp()
        self.post = self.make_share(self.other)

    def open(self, user=None, post=None):
        post = post or self.post
        return self.client_of(user or self.user).post(reverse("chat_open", args=[post.pk]))

    def make_room(self, user=None, post=None):
        response = self.open(user, post)
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["room_id"]

    def send(self, room_id, user=None, content="안녕하세요", **extra):
        return self.client_of(user or self.user).post(
            reverse("chat_message_list", args=[room_id]),
            {"content": content, **extra},
            format="json",
        )

    def send_ok(self, room_id, user=None, content="안녕하세요", **extra):
        response = self.send(room_id, user, content, **extra)
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["message_id"]

    def messages(self, room_id, user=None, **params):
        return self.client_of(user or self.user).get(
            reverse("chat_message_list", args=[room_id]), params
        )

    def read(self, room_id, user, message_id):
        return self.client_of(user).post(
            reverse("chat_read", args=[room_id]), {"message_id": message_id}, format="json"
        )

    def edit(self, message_id, content="고친 내용", user=None):
        return self.client_of(user or self.user).patch(
            reverse("chat_message_detail", args=[message_id]), {"content": content}, format="json"
        )

    def delete(self, message_id, user=None):
        # 사진 파일은 DB 저장이 확정된 뒤에 지워지므로, 테스트에서도 실행되게 함
        with self.captureOnCommitCallbacks(execute=True):
            return self.client_of(user or self.user).delete(
                reverse("chat_message_detail", args=[message_id])
            )

    def block(self, room_id, user=None):
        return self.client_of(user or self.user).post(reverse("chat_block", args=[room_id]))

    def unblock(self, room_id, user=None):
        return self.client_of(user or self.user).delete(reverse("chat_block", args=[room_id]))

    def report(self, room_id, user=None, **body):
        body = {"reason": "abuse", **body}
        return self.client_of(user or self.user).post(
            reverse("chat_report", args=[room_id]), body, format="json"
        )

    def list_rooms(self, user=None):
        response = self.client_of(user or self.user).get(reverse("chat_list"))
        self.assertEqual(response.status_code, 200)
        return response.data["results"]

    def upload(self, user=None, purpose="chat"):
        response = self.client_of(user or self.user).post(
            reverse("image_upload"),
            {"image": make_file(), "purpose": purpose},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["image_path"]


class ChatOpenTests(ChatTestBase):
    def test_처음이면_만들고_다시_누르면_같은_방(self):
        first = self.open()
        second = self.open()

        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.data["room_id"], second.data["room_id"])
        self.assertEqual(first.data["partner"]["id"], self.other.id)
        self.assertEqual(first.data["post"]["title"], "두부 나눔해요")
        self.assertIsNone(first.data["closed_reason"])

    def test_같은_글이라도_사람마다_다른_방(self):
        self.assertNotEqual(self.make_room(), self.make_room(self.stranger))

    def test_내_글과_피드_글과_삭제된_글에는_걸_수_없음(self):
        self.assertEqual(self.open(self.other).status_code, 409)
        self.assertEqual(self.open(post=self.make_post(self.other)).status_code, 404)
        delete_post(self.post)
        self.assertEqual(self.open().status_code, 404)
        self.assertFalse(ChatRoom.objects.exists())

    def test_거래가_끝난_글은_새로_시작할_수_없고_하던_대화는_이어짐(self):
        room_id = self.make_room()
        self.assertEqual(self.change_status(self.post, "done", self.other).status_code, 200)

        self.assertEqual(self.open(self.stranger).status_code, 409)
        self.assertEqual(self.open().status_code, 200)
        self.send_ok(room_id)

    def test_비회원은_401(self):
        client = APIClient()
        self.assertEqual(client.post(reverse("chat_open", args=[self.post.pk])).status_code, 401)
        self.assertEqual(client.get(reverse("chat_list")).status_code, 401)


class ChatAccessTests(ChatTestBase):
    def test_참여하지_않은_사람에게는_모두_404(self):
        room_id = self.make_room()
        message_id = self.send_ok(room_id)
        user = self.stranger

        responses = [
            self.messages(room_id, user),
            self.send(room_id, user),
            self.read(room_id, user, message_id),
            self.edit(message_id, user=user),
            self.delete(message_id, user),
            self.block(room_id, user),
            self.unblock(room_id, user),
            self.report(room_id, user),
        ]
        for response in responses:
            self.assertEqual(response.status_code, 404)
        self.assertEqual(self.list_rooms(user), [])


class ChatMessageTests(ChatTestBase):
    def test_두_사람이_주고받은_메시지를_오래된_순으로(self):
        room_id = self.make_room()
        self.send_ok(room_id, content="아직 있나요?")
        self.send_ok(room_id, self.other, "네, 있어요")

        response = self.messages(room_id, self.other)
        rows = []
        for row in response.data["results"]:
            rows.append((row["content"], row["is_mine"]))
        self.assertEqual(rows, [("아직 있나요?", False), ("네, 있어요", True)])
        self.assertEqual(response.data["room"]["partner"]["id"], self.user.id)

    def test_내용_길이와_빈_메시지(self):
        room_id = self.make_room()
        cases = [("가" * 500, 201), ("가" * 501, 400), ("", 400), ("   ", 400)]
        for content, expected in cases:
            with self.subTest(length=len(content)):
                self.assertEqual(self.send(room_id, content=content).status_code, expected)

    def test_최근_30개씩_이전_메시지를_이어서(self):
        room_id = self.make_room()
        ids = []
        for number in range(31):
            ids.append(self.send_ok(room_id, content=str(number)))

        latest = self.messages(room_id).data
        self.assertEqual(len(latest["results"]), 30)
        self.assertTrue(latest["has_more"])

        older = self.messages(room_id, before=latest["results"][0]["message_id"]).data
        self.assertEqual(older["results"][0]["message_id"], ids[0])
        self.assertEqual(len(older["results"]), 1)
        self.assertFalse(older["has_more"])
        self.assertEqual(self.messages(room_id, before="abc").status_code, 400)

    def test_상대가_탈퇴하거나_글이_삭제되면_지난_대화만_보임(self):
        room_id = self.make_room()
        message_id = self.send_ok(room_id)
        delete_post(self.post)
        self.assertEqual(self.send(room_id).status_code, 409)
        self.assertEqual(self.edit(message_id).status_code, 409)

        withdraw_user(self.other)
        response = self.messages(room_id)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertTrue(response.data["room"]["partner"]["is_withdrawn"])
        self.assertIn("탈퇴", response.data["room"]["closed_reason"])
        self.assertEqual(len(self.list_rooms()), 1)


class ChatImageTests(ChatTestBase):
    def test_사진만_보낼_수_있음(self):
        room_id = self.make_room()
        self.send_ok(room_id, content="", image_path=self.upload())
        row = self.messages(room_id, self.other).data["results"][0]
        self.assertIn("/media/uploads/chat/", row["image_url"])
        self.assertEqual(row["content"], "")

    def test_남의_사진과_다른_용도와_이미_보낸_사진은_400(self):
        room_id = self.make_room()
        used = self.upload()
        self.send_ok(room_id, image_path=used)
        paths = [self.upload(self.other), self.upload(purpose="post"), used, "captures/1.png"]
        for path in paths:
            with self.subTest(path=path):
                response = self.send(room_id, image_path=path)
                self.assertEqual(response.status_code, 400)
                self.assertIn("image_path", response.data["error"]["fields"])


class ChatReadTests(ChatTestBase):
    def test_상대가_읽으면_읽은_위치가_바뀌고_안_읽은_수가_줄어듦(self):
        room_id = self.make_room()
        first = self.send_ok(room_id)
        second = self.send_ok(room_id)
        self.assertEqual(self.list_rooms(self.other)[0]["unread_cnt"], 2)
        self.assertEqual(self.list_rooms()[0]["unread_cnt"], 0)
        self.assertEqual(self.messages(room_id).data["room"]["partner_last_read_id"], 0)

        self.assertEqual(self.read(room_id, self.other, first).status_code, 204)
        self.assertEqual(self.list_rooms(self.other)[0]["unread_cnt"], 1)

        # 늦게 도착한 예전 요청이 읽은 위치를 뒤로 돌리지 않음
        self.read(room_id, self.other, second)
        self.read(room_id, self.other, first)
        self.assertEqual(self.messages(room_id).data["room"]["partner_last_read_id"], second)
        self.assertEqual(self.list_rooms(self.other)[0]["unread_cnt"], 0)

    def test_다른_방의_메시지_번호로는_읽을_수_없음(self):
        room_id = self.make_room()
        other_message = self.send_ok(self.make_room(self.stranger), self.stranger)
        self.assertEqual(self.read(room_id, self.user, other_message).status_code, 404)
        self.assertEqual(self.read(room_id, self.user, 99999999).status_code, 404)

    def test_삭제한_메시지는_안_읽은_수에서_빠짐(self):
        room_id = self.make_room()
        message_id = self.send_ok(room_id)
        self.delete(message_id)
        self.assertEqual(self.list_rooms(self.other)[0]["unread_cnt"], 0)


class ChatEditTests(ChatTestBase):
    def test_내_메시지를_고치면_수정됨으로_표시(self):
        room_id = self.make_room()
        message_id = self.send_ok(room_id, content="오늘 6시")

        self.assertFalse(self.edit(message_id, "오늘 6시").data["is_edited"])
        self.assertTrue(self.edit(message_id, "오늘 7시").data["is_edited"])
        row = self.messages(room_id, self.other).data["results"][0]
        self.assertEqual((row["content"], row["is_edited"]), ("오늘 7시", True))
        self.assertEqual(self.edit(message_id, "").status_code, 400)

    def test_상대_메시지는_고치거나_지울_수_없음(self):
        message_id = self.send_ok(self.make_room())
        self.assertEqual(self.edit(message_id, user=self.other).status_code, 403)
        self.assertEqual(self.delete(message_id, self.other).status_code, 403)

    def test_지우면_내용과_사진_파일까지_삭제하고_자리만_남김(self):
        room_id = self.make_room()
        path = self.upload()
        message_id = self.send_ok(room_id, content="비밀", image_path=path)

        self.assertEqual(self.delete(message_id).status_code, 204)

        message = ChatMessage.objects.get()
        self.assertEqual((message.content, message.image_path), ("", ""))
        self.assertFalse(default_storage.exists(path))
        row = self.messages(room_id, self.other).data["results"][0]
        self.assertEqual(row["content"], "삭제된 메시지입니다")
        self.assertIsNone(row["image_url"])
        self.assertEqual(self.delete(message_id).status_code, 404)
        self.assertEqual(self.edit(message_id).status_code, 404)


class ChatBlockTests(ChatTestBase):
    def test_차단하면_서로_보낼_수_없고_풀면_다시_가능(self):
        room_id = self.make_room()
        message_id = self.send_ok(room_id)
        self.assertTrue(self.block(room_id).data["is_blocked_by_me"])
        self.assertEqual(self.block(room_id).status_code, 200)
        self.assertEqual(ChatBlock.objects.count(), 1)

        self.assertEqual(self.send(room_id).status_code, 409)
        self.assertEqual(self.send(room_id, self.other).status_code, 409)
        self.assertEqual(self.edit(message_id).status_code, 409)
        # 차단한 뒤에도 내 메시지는 지울 수 있음
        self.assertEqual(self.delete(message_id).status_code, 204)

        self.assertIsNone(self.unblock(room_id).data["closed_reason"])
        self.send_ok(room_id, self.other)

    def test_차단당한_쪽에는_차단_사실을_드러내지_않음(self):
        room_id = self.make_room()
        self.block(room_id)
        room = self.messages(room_id, self.other).data["room"]
        self.assertFalse(room["is_blocked_by_me"])
        self.assertNotIn("차단", room["closed_reason"])

    def test_차단한_상대의_다른_글에도_새로_걸_수_없음(self):
        self.block(self.make_room())
        other_post = self.make_share(self.other)
        self.assertEqual(self.open(post=other_post).status_code, 409)

        my_post = self.make_share(self.user)
        self.assertEqual(self.open(self.other, my_post).status_code, 409)

    def test_상대가_한_차단은_내가_풀_수_없음(self):
        room_id = self.make_room()
        self.block(room_id, self.other)
        self.unblock(room_id)
        self.assertEqual(self.send(room_id).status_code, 409)


class ChatReportTests(ChatTestBase):
    def test_신고한_메시지는_고치거나_지워도_내용과_사진이_남음(self):
        room_id = self.make_room()
        path = self.upload()
        message_id = self.send_ok(room_id, content="욕설", image_path=path)
        response = self.report(room_id, self.other, message_id=message_id, detail="심한 말")
        self.assertEqual(response.status_code, 204)

        self.edit(message_id, "안녕하세요")
        self.delete(message_id)

        report = ChatReport.objects.get()
        self.assertEqual((report.reporter, report.reported), (self.other, self.user))
        self.assertEqual((report.message_content, report.message_image_path), ("욕설", path))
        self.assertTrue(default_storage.exists(path))

    def test_상대와_메시지를_따로_신고하고_같은_대상은_한_번만(self):
        room_id = self.make_room()
        message_id = self.send_ok(room_id, self.other)
        self.assertEqual(self.report(room_id).status_code, 204)
        self.assertEqual(self.report(room_id, message_id=message_id).status_code, 204)
        self.assertEqual(self.report(room_id).status_code, 409)
        self.assertEqual(self.report(room_id, message_id=message_id).status_code, 409)
        self.assertEqual(ChatReport.objects.count(), 2)

    def test_내_메시지와_다른_방의_메시지는_404_모르는_이유는_400(self):
        room_id = self.make_room()
        mine = self.send_ok(room_id)
        elsewhere = self.send_ok(self.make_room(self.stranger), self.stranger)
        self.assertEqual(self.report(room_id, message_id=mine).status_code, 404)
        self.assertEqual(self.report(room_id, message_id=elsewhere).status_code, 404)
        self.assertEqual(self.report(room_id, reason="unknown").status_code, 400)


class ChatListTests(ChatTestBase):
    def test_메시지가_있는_방만_최근_대화순으로(self):
        first = self.make_room()
        second = self.make_room(self.stranger)
        self.assertEqual(self.list_rooms(self.other), [])

        self.send_ok(first)
        self.send_ok(second, self.stranger, "저도요")
        self.send_ok(first, content="마지막")

        # 메시지 시각이 똑같이 찍혀도 순서가 바뀌지 않음
        ChatRoom.objects.update(last_message_at=timezone.now())

        rows = self.list_rooms(self.other)
        self.assertEqual([rows[0]["room_id"], rows[1]["room_id"]], [first, second])
        self.assertEqual(rows[0]["last_message"]["content"], "마지막")
        self.assertEqual(rows[0]["unread_cnt"], 2)
        self.assertEqual(rows[1]["partner"]["nickname"], "낯선이")

    def test_방이_늘어도_쿼리_수는_같음(self):
        self.send_ok(self.make_room())
        client = self.client_of(self.other)
        with self.assertNumQueries(3):  # 방, 글 사진, 마지막 메시지
            client.get(reverse("chat_list"))

        self.send_ok(self.make_room(self.stranger), self.stranger)
        with self.assertNumQueries(3):
            client.get(reverse("chat_list"))


class ChatDeleteRoomTests(ChatTestBase):
    def delete_room(self, room_id, user=None):
        return self.client_of(user or self.user).delete(reverse("chat_detail", args=[room_id]))

    def test_내_화면에서만_사라지고_새_메시지부터_다시_보임(self):
        room_id = self.make_room()
        self.send_ok(room_id, content="지난 대화")
        self.send_ok(room_id, self.other, "안 읽은 메시지")

        self.assertEqual(self.delete_room(room_id).status_code, 204)

        self.assertEqual(self.list_rooms(), [])
        self.assertEqual(self.messages(room_id).data["results"], [])
        self.assertFalse(Notification.objects.filter(recipient=self.user, is_read=False).exists())
        # 상대에게는 그대로 남음
        self.assertEqual(len(self.list_rooms(self.other)), 1)
        self.assertEqual(len(self.messages(room_id, self.other).data["results"]), 2)

        self.send_ok(room_id, self.other, "새 메시지")
        rows = self.list_rooms()
        self.assertEqual(rows[0]["last_message"]["content"], "새 메시지")
        self.assertEqual(rows[0]["unread_cnt"], 1)
        results = self.messages(room_id).data["results"]
        self.assertEqual(len(results), 1)
        # 이전 메시지 보기로도 지운 대화는 나오지 않음
        before = self.messages(room_id, before=results[0]["message_id"]).data
        self.assertEqual((before["results"], before["has_more"]), ([], False))

    def test_글쓴이가_지워도_채팅을_건_사람에게는_남음(self):
        room_id = self.make_room()
        self.send_ok(room_id)

        self.delete_room(room_id, self.other)

        self.assertEqual(self.list_rooms(self.other), [])
        self.assertEqual(len(self.list_rooms()), 1)

    def test_메시지가_없는_방도_지울_수_있고_남의_방은_404(self):
        room_id = self.make_room()

        self.assertEqual(self.delete_room(room_id, self.stranger).status_code, 404)
        self.assertEqual(self.delete_room(room_id).status_code, 204)


class ChatNotificationTests(ChatTestBase):
    def chat_notifications(self):
        return Notification.objects.filter(recipient=self.other, notif_type="chat_message")

    def test_방마다_안_읽은_알림은_하나이고_읽으면_다시_만듦(self):
        room_id = self.make_room()
        self.send_ok(room_id, content="비밀 약속")
        message_id = self.send_ok(room_id)

        notification = self.chat_notifications().get()
        self.assertEqual((notification.target_type, notification.target_id), ("chat_room", room_id))
        self.assertNotIn("비밀 약속", notification.message)

        self.read(room_id, self.other, message_id)
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

        self.send_ok(room_id)
        self.assertEqual(self.chat_notifications().count(), 2)

    def test_알림_목록에서_채팅방으로_이동할_수_있음(self):
        room_id = self.make_room()
        self.send_ok(room_id)
        response = self.client_of(self.other).get(reverse("notification_list"))
        target = response.data["results"][0]["target"]
        self.assertEqual(target, {"type": "chat_room", "id": room_id, "exists": True})
