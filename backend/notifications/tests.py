"""
알림 생성(NOTI-01)과 목록·읽음 처리(NOTI-02) 테스트입니다.
"""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from accounts.follow_services import (
    accept_follow_request,
    change_visibility,
    follow_user,
    unfollow_user,
)
from chat.services import open_room, send_message
from community.models import Post
from community.services import add_reaction, create_comment, delete_comment, remove_reaction
from community.share_services import change_trade_status
from community.test_shares import ShareTestBase

from .models import Notification
from .services import create_notification


class NotificationTestBase(ShareTestBase):
    # 받은 알림 종류 (오래된 순)
    def types_of(self, user):
        rows = Notification.objects.filter(recipient=user).order_by("notification_id")
        return list(rows.values_list("notif_type", flat=True))


class CreateNotificationTests(NotificationTestBase):
    def test_좋아요는_껐다_켜도_한_번만(self):
        post = self.make_post(self.other)
        add_reaction(self.user, post)
        remove_reaction(self.user, post)
        add_reaction(self.user, post)

        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.other)
        self.assertEqual(notification.actor, self.user)
        self.assertEqual(notification.message, "나님이 내 글에 좋아요를 눌렀어요")
        self.assertEqual((notification.target_type, notification.target_id), ("post", post.pk))

    def test_나눔_글은_관심으로_알림(self):
        add_reaction(self.user, self.make_share(self.other))
        self.assertIn("관심을", Notification.objects.get().message)

    def test_내_행동과_탈퇴한_사용자에게는_만들지_않음(self):
        mine = self.make_post()
        add_reaction(self.user, mine)
        create_comment(self.user, mine, "내 댓글")
        post = self.make_post(self.other)
        self.other.is_active = False
        self.other.save()
        add_reaction(self.user, Post.objects.get(pk=post.pk))
        self.assertFalse(Notification.objects.exists())

    def test_댓글은_쓸_때마다_알림(self):
        post = self.make_post(self.other)
        create_comment(self.user, post, "하나")
        create_comment(self.user, post, "둘")
        self.assertEqual(self.types_of(self.other), ["comment", "comment"])

    def test_답글은_댓글_작성자와_글_작성자에게(self):
        post = self.make_post(self.other)
        comment = create_comment(self.user, post, "댓글")
        Notification.objects.all().delete()

        create_comment(self.private, post, "답글", parent_id=comment.pk)

        self.assertEqual(self.types_of(self.user), ["reply"])
        self.assertEqual(self.types_of(self.other), ["comment"])

    def test_글_작성자의_댓글에_답글을_달면_답글_알림_하나만(self):
        post = self.make_post(self.other)
        comment = create_comment(self.other, post, "글쓴이 댓글")
        create_comment(self.user, post, "답글", parent_id=comment.pk)
        self.assertEqual(self.types_of(self.other), ["reply"])

    def test_공개_계정을_팔로우하면_사람마다_한_번만(self):
        follow_user(self.user, self.other.id)
        unfollow_user(self.user, self.other.id)
        follow_user(self.user, self.other.id)
        self.assertEqual(self.types_of(self.other), ["follow"])

        self.private.is_public = True
        self.private.save()
        follow_user(self.user, self.private.id)
        self.assertEqual(self.types_of(self.private), ["follow"])

    def test_비공개_계정은_요청과_승인_알림(self):
        follow_user(self.user, self.private.id)
        self.assertEqual(self.types_of(self.private), ["follow_request"])
        accept_follow_request(self.private, self.user.id)
        self.assertEqual(self.types_of(self.user), ["follow_accepted"])

    def test_공개로_바꿔_자동_승인돼도_승인_알림(self):
        follow_user(self.user, self.private.id)
        follow_user(self.other, self.private.id)
        self.assertEqual(change_visibility(self.private, True), 2)
        self.assertEqual(self.types_of(self.user), ["follow_accepted"])
        self.assertEqual(self.types_of(self.other), ["follow_accepted"])

    def test_거래_상태는_관심이나_댓글을_남긴_사람에게(self):
        post = self.make_share()
        add_reaction(self.other, post)
        create_comment(self.other, post, "저요")
        create_comment(self.user, post, "글쓴이 댓글")
        deleted = create_comment(self.private, post, "지울 댓글")
        delete_comment(deleted)
        Notification.objects.all().delete()

        for trade_status in ["reserved", "reserved", "done"]:
            change_trade_status(post, trade_status)

        self.assertEqual(self.types_of(self.other), ["trade_status", "trade_status"])
        self.assertEqual(self.types_of(self.private), [])
        self.assertEqual(self.types_of(self.user), [])
        last = Notification.objects.order_by("-notification_id").first()
        self.assertEqual(last.message, "'두부 나눔해요' 글이 완료 상태로 바뀌었어요")

    def test_행동한_사람이_없는_시스템_알림(self):
        for _ in range(2):
            create_notification(self.user, "badge_earned", "뱃지를 받았어요", target_id=3)
        notification = Notification.objects.get()
        self.assertIsNone(notification.actor)


class NotificationApiTests(NotificationTestBase):
    def make(self, user=None, number=1, **values):
        return Notification.objects.create(
            recipient=user or self.user, notif_type="comment", message=f"알림 {number}", **values
        )

    def get_count(self):
        return self.client.get(reverse("notification_unread_count")).data["unread_count"]

    def test_목록_한_줄의_모양과_삭제된_글(self):
        post = self.make_post()
        create_comment(self.other, post, "댓글")
        url = reverse("notification_list")

        row = self.client.get(url).data["results"][0]
        self.assertEqual(row["notif_type"], "comment")
        self.assertEqual(row["message"], "이웃님이 내 글에 댓글을 남겼어요")
        self.assertEqual(row["actor"]["nickname"], "이웃")
        self.assertEqual(row["target"], {"type": "post", "id": post.pk, "exists": True})
        self.assertFalse(row["is_read"])

        Post.objects.filter(pk=post.pk).update(is_deleted=True)
        row = self.client.get(url).data["results"][0]
        self.assertFalse(row["target"]["exists"])

    def test_최신순_20개씩_내_알림만(self):
        for number in range(21):
            self.make(number=number)
        self.make(self.other)
        url = reverse("notification_list")

        first = self.client.get(url).data
        second = self.client.get(url, {"cursor": first["next"]}).data

        self.assertEqual(first["results"][0]["message"], "알림 20")
        self.assertEqual(len(first["results"]), 20)
        self.assertEqual(len(second["results"]), 1)
        self.assertFalse(second["has_next"])

    def test_30일이_지난_알림은_목록과_개수에서_빠짐(self):
        old = self.make()
        Notification.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=31)
        )
        self.assertEqual(self.client.get(reverse("notification_list")).data["results"], [])
        self.assertEqual(self.get_count(), 0)

    def test_읽음_처리(self):
        first = self.make()
        self.make(number=2)
        url = reverse("notification_read", args=[first.pk])

        self.assertEqual(self.client.post(url).status_code, 204)
        read_at = Notification.objects.get(pk=first.pk).read_at
        self.assertIsNotNone(read_at)
        self.assertEqual(self.client.post(url).status_code, 204)
        self.assertEqual(Notification.objects.get(pk=first.pk).read_at, read_at)
        self.assertEqual(self.get_count(), 1)

    def test_모두_읽음은_내_알림만(self):
        self.make()
        self.make(number=2)
        others = self.make(self.other)

        self.assertEqual(self.client.post(reverse("notification_read_all")).status_code, 204)

        self.assertEqual(self.get_count(), 0)
        others.refresh_from_db()
        self.assertFalse(others.is_read)

    def test_남의_알림은_404(self):
        others = self.make(self.other)
        url = reverse("notification_read", args=[others.pk])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_비회원은_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(reverse("notification_list")).status_code, 401)

    def test_알림이_늘어도_쿼리_수가_같음(self):
        post = self.make_post()
        for number in range(5):
            create_comment(self.other, post, f"댓글 {number}")
        with self.assertNumQueries(2):  # 알림, 삭제되지 않은 글
            self.client.get(reverse("notification_list"))


# 알림 삭제 (행은 남기고 숨김)
class DeleteNotificationTests(NotificationTestBase):
    def make(self, user=None, number=1):
        return Notification.objects.create(
            recipient=user or self.user, notif_type="comment", message=f"알림 {number}"
        )

    def delete(self, notification):
        return self.client.delete(reverse("notification_detail", args=[notification.pk]))

    def messages(self):
        data = self.client.get(reverse("notification_list")).data
        return [row["message"] for row in data["results"]]

    def get_count(self):
        return self.client.get(reverse("notification_unread_count")).data["unread_count"]

    def test_지운_알림은_목록과_개수에서_빠짐(self):
        first = self.make()
        self.make(number=2)

        self.assertEqual(self.delete(first).status_code, 204)

        self.assertEqual((self.messages(), self.get_count()), (["알림 2"], 1))

    def test_남의_알림과_이미_지운_알림은_404(self):
        others = self.make(self.other)
        self.assertEqual(self.delete(others).status_code, 404)
        others.refresh_from_db()
        self.assertFalse(others.is_deleted)

        mine = self.make()
        self.delete(mine)
        self.assertEqual(self.delete(mine).status_code, 404)

    def test_전체_삭제는_내_알림만(self):
        self.make()
        self.make(number=2)
        others = self.make(self.other)

        self.assertEqual(self.client.delete(reverse("notification_list")).status_code, 204)

        self.assertEqual((self.messages(), self.get_count()), ([], 0))
        others.refresh_from_db()
        self.assertEqual((others.is_deleted, others.is_read), (False, False))

    def test_읽은_알림을_지워도_읽은_시각은_그대로(self):
        notification = self.make()
        self.client.post(reverse("notification_read", args=[notification.pk]))
        notification.refresh_from_db()
        read_at = notification.read_at

        self.delete(notification)

        notification.refresh_from_db()
        self.assertEqual(notification.read_at, read_at)

    def test_지운_좋아요_알림은_껐다_켜도_다시_오지_않음(self):
        post = self.make_post()
        add_reaction(self.other, post)
        self.delete(Notification.objects.get())

        remove_reaction(self.other, post)
        add_reaction(self.other, post)

        self.assertEqual(self.messages(), [])

    def test_안_읽은_채팅_알림을_지워도_다음_메시지는_알림(self):
        room, _ = open_room(self.other, self.make_share().pk)
        send_message(self.other, room, "안녕하세요", "")
        self.delete(Notification.objects.get())

        send_message(self.other, room, "아직 있나요?", "")

        self.assertEqual((len(self.messages()), self.get_count()), (1, 1))

    def test_비회원은_401(self):
        notification = self.make()
        self.client.force_authenticate(user=None)
        self.assertEqual(self.delete(notification).status_code, 401)
        self.assertEqual(self.client.delete(reverse("notification_list")).status_code, 401)
