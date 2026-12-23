"""
레시피를 앱 안의 사람에게 보내기(REC-09) 테스트입니다.
"""

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Follow, User
from notifications.models import Notification
from notifications.services import hide_notifications

from .models import Recipe


class RecipeShareTests(APITestCase):
    def setUp(self):
        self.me = self.make_user("나")
        self.fan = self.make_user("가팔로워")
        self.fan2 = self.make_user("나팔로워")
        self.stranger = self.make_user("모르는사람")
        self.follow(self.fan, self.me)
        self.follow(self.fan2, self.me)
        self.recipe = Recipe.objects.create(
            source=Recipe.Source.PUBLIC, recipe_name="두부조림", is_recommendable=True
        )
        self.client.force_authenticate(self.me)

    def make_user(self, nickname, **extra):
        email = f"u{User.objects.count()}@example.com"
        return User.objects.create_user(email, "pass1234!", nickname=nickname, **extra)

    def follow(self, follower, following, status=Follow.Status.ACCEPTED):
        Follow.objects.create(
            follower=follower, following=following, status=status, accepted_at=timezone.now()
        )

    def url(self, recipe=None):
        return f"/api/v1/recipes/{(recipe or self.recipe).pk}/share/"

    def send(self, *users, recipe=None):
        return self.client.post(
            self.url(recipe), {"user_ids": [user.id for user in users]}, format="json"
        )

    def targets(self, recipe=None):
        rows = self.client.get(self.url(recipe)).json()["results"]
        return [(row["nickname"], row["is_sent"]) for row in rows]

    def test_받을_수_있는_사람은_승인된_팔로워와_팔로잉(self):
        self.follow(self.me, self.make_user("다팔로잉"))
        self.follow(self.me, self.fan)  # 서로 팔로우해도 한 번만 나옴
        self.follow(self.make_user("나에게요청"), self.me, Follow.Status.REQUESTED)
        self.follow(self.me, self.make_user("내가요청"), Follow.Status.REQUESTED)
        self.follow(self.make_user("탈퇴한팔로워", is_active=False), self.me)
        self.follow(self.me, self.make_user("탈퇴한팔로잉", is_active=False))
        self.assertEqual(
            self.targets(), [("가팔로워", False), ("나팔로워", False), ("다팔로잉", False)]
        )

    def test_내가_팔로우하는_사람에게도_보내짐(self):
        following = self.make_user("다팔로잉")
        self.follow(self.me, following)
        self.assertEqual(self.send(following, self.fan).json(), {"sent_cnt": 2})
        self.assertTrue(Notification.objects.filter(recipient=following).exists())

    def test_보내면_알림이_가고_누르면_레시피로(self):
        response = self.send(self.fan)
        self.assertEqual((response.status_code, response.json()), (200, {"sent_cnt": 1}))
        self.client.force_authenticate(self.fan)
        [row] = self.client.get("/api/v1/notifications/").json()["results"]
        self.assertEqual(row["message"], "나님이 '두부조림' 레시피를 공유했어요")
        self.assertEqual(row["actor"]["id"], self.me.id)
        self.assertEqual(row["target"], {"type": "recipe", "id": self.recipe.pk, "exists": True})

        Recipe.objects.update(is_active=False)
        [row] = self.client.get("/api/v1/notifications/").json()["results"]
        self.assertFalse(row["target"]["exists"])

    def test_같은_레시피는_한_번만(self):
        self.send(self.fan)
        hide_notifications(Notification.objects.all())  # 받은 사람이 알림을 지워도 다시 가지 않음
        self.assertEqual(self.targets(), [("가팔로워", True), ("나팔로워", False)])
        self.assertEqual(self.send(self.fan, self.fan2, self.fan2).json()["sent_cnt"], 1)
        self.assertEqual(Notification.objects.count(), 2)

    def test_팔로우_관계가_없는_사람이_섞이면_아무에게도_안_감(self):
        response = self.send(self.fan, self.stranger)
        self.assertEqual(response.status_code, 400)
        self.assertIn("user_ids", response.json()["error"]["fields"])
        self.assertFalse(Notification.objects.exists())

    def test_비공개_계정의_레시피는_볼_수_있는_사람에게만(self):
        author = self.make_user("비공개", is_public=False)
        recipe = Recipe.objects.create(
            source=Recipe.Source.USER, recipe_name="비법", is_recommendable=False, author=author
        )
        self.assertEqual(self.client.get(self.url(recipe)).status_code, 403)
        self.follow(self.me, author)
        self.follow(self.fan, author)
        self.assertEqual(self.targets(recipe), [("가팔로워", False), ("비공개", False)])
        self.assertEqual(self.send(self.fan2, recipe=recipe).status_code, 400)

    def test_잘못된_요청(self):
        self.assertEqual(self.send().status_code, 400)
        many = self.client.post(self.url(), {"user_ids": list(range(1, 22))}, format="json")
        self.assertEqual(many.status_code, 400)
        Recipe.objects.update(is_active=False)
        self.assertEqual(self.send(self.fan).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url()).status_code, 401)
