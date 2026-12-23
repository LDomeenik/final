"""
요리 완료 취소(INV-07) 테스트입니다.
재료·점수·뱃지가 함께 되돌아오고 자랑 글이 삭제되는지, 취소할 수 없는 경우를 확인합니다.
"""

import uuid
from datetime import date, timedelta
from unittest import mock

import time_machine

from common.exceptions import ConflictError
from community.models import FeedDetail, Post
from community.services import create_brag_post, get_linkable_completions
from inventory.models import InventoryEvent, InventoryItem
from notifications.models import Notification
from scores.badge_services import award_badges
from scores.models import Badge, ScoreEvent, UserBadge, WeeklyScore

from .completion_services import count_cooked_days
from .models import RecipeCompletion
from .recommendation_services import get_recent_completed_recipe_ids
from .test_completions import CompletionTestBase

MONDAY = date(2026, 12, 21)


class CancelTestBase(CompletionTestBase):
    # 요리 완료 API로 완료 (when: "2026-12-23 12:00", 한국 시간)
    def cook(self, when, *ingredients):
        with time_machine.travel(f"{when} +0900", tick=False):
            response = self.client.post(
                "/api/v1/recipe-completions/",
                {
                    "request_key": str(uuid.uuid4()),
                    "recipe_id": self.recipe.pk,
                    "used_up_group_ids": [ingredient.group_id for ingredient in ingredients],
                    "confirm_without_inventory": not ingredients,
                },
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def cancel(self, completion_id, when="2026-12-23 13:00", **body):
        with time_machine.travel(f"{when} +0900", tick=False):
            return self.client.post(
                f"/api/v1/recipe-completions/{completion_id}/revert/", body, format="json"
            )

    def preview(self, completion_id, when="2026-12-23 13:00"):
        with time_machine.travel(f"{when} +0900", tick=False):
            return self.client.get(f"/api/v1/recipe-completions/{completion_id}/revert/")

    def score(self):
        return WeeklyScore.objects.get(user=self.user, week_start=MONDAY).current_score


# 재료와 점수 되돌리기
class CancelItemAndScoreTests(CancelTestBase):
    def test_재료가_원래_넣은_날짜로_돌아오고_점수가_빠짐(self):
        tofu = self.make_item(self.tofu, date(2026, 12, 10))
        onion = self.make_item(self.onion, date(2026, 12, 20))
        result = self.cook("2026-12-23 12:00", self.tofu, self.onion)
        self.assertEqual((result["score"]["delta"], self.score()), (7, 57))

        response = self.cancel(result["completion_id"])

        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(
            [(row["ingredient_name"], row["purchase_date"]) for row in data["restored_items"]],
            [("두부", "2026-12-10"), ("양파", "2026-12-20")],
        )
        self.assertEqual((data["score"]["delta"], data["score"]["current_score"]), (-7, 50))
        for item in (tofu, onion):
            item.refresh_from_db()
            self.assertEqual(item.status, InventoryItem.Status.ACTIVE)

        # 원래 기록은 남고 반대 기록이 원래 날짜로 하나씩
        reverted = InventoryEvent.objects.filter(event_type="reverted")
        self.assertEqual({event.effective_date for event in reverted}, {date(2026, 12, 23)})
        self.assertEqual(reverted.count(), 2)
        self.assertEqual(
            sorted(ScoreEvent.objects.values_list("delta", flat=True)), [-3, -2, -2, 2, 2, 3]
        )
        self.assertEqual(self.score(), 50)

    # 다음 날 취소해도 점수는 요리한 날짜에서 빠짐
    def test_다음_날_취소하면_요리한_날의_점수에서_빠짐(self):
        self.make_item(self.tofu, date(2026, 12, 10))
        result = self.cook("2026-12-22 18:00", self.tofu)
        self.cancel(result["completion_id"], "2026-12-23 09:00")
        events = ScoreEvent.objects.filter(delta__lt=0)
        self.assertEqual(len(events), 2)
        for event in events:
            self.assertEqual((event.effective_date, event.week_start), (date(2026, 12, 22), MONDAY))
            self.assertTrue(event.reason_text.startswith("취소: "))

    # 같은 재고를 하루에 두 번 완료·취소해도 점수 기록의 유니크 제약에 걸리지 않음
    def test_같은_재료로_두_번_완료하고_취소(self):
        self.make_item(self.tofu, date(2026, 12, 10))
        for hour in (12, 14):
            result = self.cook(f"2026-12-23 {hour}:00", self.tofu)
            self.assertEqual(result["score"]["delta"], 5)
            response = self.cancel(result["completion_id"], f"2026-12-23 {hour}:30")
            self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.score(), 50)

    # 취소한 가점은 하루 상한에서 빠져서, 다시 요리하면 점수를 받을 수 있음
    def test_취소한_점수는_하루_상한에서_빠짐(self):
        self.make_item(self.tofu, date(2026, 12, 10))
        self.make_item(self.onion, date(2026, 12, 20))
        with mock.patch("scores.services.DAILY_BONUS_CAP", 3):
            first = self.cook("2026-12-23 12:00", self.tofu)
            self.cancel(first["completion_id"])
            second = self.cook("2026-12-23 14:00", self.tofu)
        self.assertEqual(second["score"]["delta"], 3)

    def test_재료_없이_완료한_것도_취소(self):
        result = self.cook("2026-12-23 12:00")
        response = self.cancel(result["completion_id"])
        self.assertEqual(response.json()["score"]["delta"], -2)
        self.assertEqual(self.score(), 50)

    # 점수가 없던 완료는 주간 점수 행을 새로 만들지 않음 (랭킹에 끼어들지 않게)
    def test_집계_시간에_한_요리도_취소하고_뱃지는_회수(self):
        result = self.cook("2026-12-21 03:00")
        with time_machine.travel("2026-12-21 06:00 +0900", tick=False):
            self.assertEqual([badge.code for badge in award_badges(self.user)], ["first_cook"])
        response = self.cancel(result["completion_id"], "2026-12-21 07:00")
        self.assertEqual(response.json()["score"]["delta"], 0)
        self.assertFalse(WeeklyScore.objects.exists())
        self.assertFalse(UserBadge.objects.exists())

    # 하루 한 번 받는 요리 점수: 그날 다른 요리가 남아 있으면 유지, 마지막 요리까지 취소하면 빠짐
    def test_같은_날_다른_요리가_있으면_요리_점수는_유지(self):
        first = self.cook("2026-12-23 12:00")
        second = self.cook("2026-12-23 12:30")
        self.assertEqual((first["score"]["delta"], second["score"]["delta"]), (2, 0))
        response = self.cancel(first["completion_id"])
        self.assertEqual((response.json()["score"]["delta"], self.score()), (0, 52))
        response = self.cancel(second["completion_id"])
        self.assertEqual((response.json()["score"]["delta"], self.score()), (-2, 50))


# 취소한 요리는 어디에서도 세지 않음
class CancelledCompletionTests(CancelTestBase):
    def test_요리한_날_최근_요리_자랑_글_후보에서_빠짐(self):
        result = self.cook("2026-12-23 12:00")
        self.cancel(result["completion_id"])
        with time_machine.travel("2026-12-23 14:00 +0900", tick=False):
            self.assertEqual(count_cooked_days(self.user), 0)
            self.assertEqual(get_recent_completed_recipe_ids(self.user), set())
            self.assertFalse(get_linkable_completions(self.user).exists())

    # 자랑 글을 쓰는 사이 취소됐으면 연결하지 않음 (serializer 확인 뒤에 취소된 경우)
    def test_취소한_기록에는_자랑_글을_연결할_수_없음(self):
        result = self.cook("2026-12-23 12:00")
        stale = RecipeCompletion.objects.get(pk=result["completion_id"])
        self.cancel(stale.pk)
        with self.assertRaises(ConflictError):
            create_brag_post(self.user, "맛있다", ["posts/a.jpg"], completion=stale)
        self.assertFalse(Post.objects.exists())

    def test_취소한_요청_키로_다시_보내면_409(self):
        result = self.cook("2026-12-23 12:00")
        completion = RecipeCompletion.objects.get(pk=result["completion_id"])
        self.cancel(completion.pk)
        response = self.client.post(
            "/api/v1/recipe-completions/",
            {
                "request_key": str(completion.request_key),
                "recipe_id": self.recipe.pk,
                "confirm_without_inventory": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 409)


# 뱃지 회수
class CancelBadgeTests(CancelTestBase):
    def cook_four_days(self):
        for day in (21, 22, 23):
            self.cook(f"2026-12-{day} 19:00")
        return self.cook("2026-12-24 19:00")

    def test_이_요리로_받은_뱃지와_보너스와_알림이_사라짐(self):
        result = self.cook_four_days()
        self.assertEqual([b["code"] for b in result["badges_earned"]], ["weekly_cooked_days"])
        self.assertEqual(self.score(), 61)  # 요리 4일 +8, 뱃지 +3

        data = self.cancel(result["completion_id"], "2026-12-24 20:00").json()

        self.assertEqual([b["code"] for b in data["badges_revoked"]], ["weekly_cooked_days"])
        self.assertEqual(data["score"]["delta"], -5)
        self.assertEqual(self.score(), 56)
        badges = UserBadge.objects.filter(badge__code="weekly_cooked_days")
        self.assertFalse(badges.exists())
        self.assertEqual(Notification.objects.filter(notif_type="badge_earned").count(), 1)

        # 다시 요리하면 뱃지와 알림을 다시 받음
        again = self.cook("2026-12-24 21:00")
        self.assertEqual([b["code"] for b in again["badges_earned"]], ["weekly_cooked_days"])
        self.assertEqual(Notification.objects.filter(notif_type="badge_earned").count(), 2)
        self.assertEqual(self.score(), 61)

    def test_다른_요리로도_조건을_채우면_그대로(self):
        self.cook_four_days()
        extra = self.cook("2026-12-24 20:00")  # 같은 날 한 번 더 요리
        data = self.cancel(extra["completion_id"], "2026-12-24 21:00").json()
        self.assertEqual(data["badges_revoked"], [])
        self.assertEqual(self.score(), 61)

    # 레시피 뱃지는 글에 보이므로, 받게 한 요리를 취소하면 남은 요리에 다시 연결
    def test_남은_요리로_조건을_채우면_뱃지를_그_요리에_연결(self):
        fourth = self.cook_four_days()
        extra = self.cook("2026-12-24 20:00")
        badge = UserBadge.objects.get(badge__code="weekly_cooked_days")
        self.assertEqual(badge.completion_id, fourth["completion_id"])
        self.cancel(fourth["completion_id"], "2026-12-24 21:00")
        badge.refresh_from_db()
        self.assertEqual(badge.completion_id, extra["completion_id"])

    # 횟수가 모자라게 되면 누적 뱃지도 회수, 다른 요리로 채우고 있으면 유지
    def test_요리_누적_뱃지도_다시_판정(self):
        Badge.objects.filter(code="cook_10").update(params={"count": 2})
        first = self.cook("2026-12-23 12:00")
        second = self.cook("2026-12-23 12:10")
        self.assertEqual([b["code"] for b in second["badges_earned"]], ["cook_10"])
        data = self.cancel(second["completion_id"]).json()
        self.assertEqual([b["code"] for b in data["badges_revoked"]], ["cook_10"])
        data = self.cancel(first["completion_id"]).json()
        self.assertEqual([b["code"] for b in data["badges_revoked"]], ["first_cook"])
        self.assertFalse(Notification.objects.filter(notif_type="badge_earned").exists())

    # 뱃지를 받게 한 요리가 아니어도, 빠지면 조건이 깨지는 요리면 회수
    def test_먼저_한_요리를_취소해도_조건이_깨지면_회수(self):
        for day in (21, 22):
            self.cook(f"2026-12-{day} 19:00")
        third = self.cook("2026-12-23 23:00")
        self.cook("2026-12-24 19:00")
        data = self.cancel(third["completion_id"], "2026-12-24 20:00").json()
        self.assertEqual(len(data["badges_revoked"]), 1)

    # 76점 + 요리 2점 + 두부 3점 = 81점으로 받은 연속 뱃지: 보너스 5점을 빼고 다시 판정해야 회수됨
    def make_streak(self, score):
        for days in (14, 7):
            WeeklyScore.objects.create(
                user=self.user, week_start=MONDAY - timedelta(days=days), current_score=90
            )
        WeeklyScore.objects.create(user=self.user, week_start=MONDAY, current_score=score)
        self.make_item(self.tofu, date(2026, 12, 10))
        result = self.cook("2026-12-23 12:00", self.tofu)
        self.assertEqual(
            [b["code"] for b in result["badges_earned"]], ["first_cook", "streak_80_3weeks"]
        )
        return result

    def test_연속_뱃지는_자기_보너스를_빼고_판정(self):
        result = self.make_streak(76)
        self.assertEqual(self.score(), 86)
        data = self.cancel(result["completion_id"]).json()
        self.assertEqual(
            [b["code"] for b in data["badges_revoked"]], ["first_cook", "streak_80_3weeks"]
        )
        self.assertEqual(self.score(), 76)

    def test_요리를_빼도_80점이면_연속_뱃지_유지(self):
        result = self.make_streak(80)
        data = self.cancel(result["completion_id"]).json()
        self.assertEqual([b["code"] for b in data["badges_revoked"]], ["first_cook"])
        self.assertEqual(self.score(), 85)

    # 첫 캡처·첫 나눔은 요리와 관계없는 뱃지
    def test_첫_달성_뱃지는_건드리지_않음(self):
        badge = Badge.objects.get(code=Badge.Code.FIRST_CAPTURE)
        UserBadge.objects.create(user=self.user, badge=badge)
        result = self.cook("2026-12-23 12:00")
        self.cancel(result["completion_id"])
        self.assertTrue(UserBadge.objects.filter(badge=badge).exists())
        with time_machine.travel("2026-12-23 14:00 +0900", tick=False):
            self.assertEqual(award_badges(self.user), [])


# 자랑 글 삭제
class CancelPostTests(CancelTestBase):
    def setUp(self):
        super().setUp()
        self.make_item(self.tofu, date(2026, 12, 10))
        self.result = self.cook("2026-12-23 12:00", self.tofu)
        completion = RecipeCompletion.objects.get(pk=self.result["completion_id"])
        self.post = create_brag_post(self.user, "두부조림 성공", ["posts/a.jpg"], completion)
        self.other_post = create_brag_post(self.user, "그냥 자랑", ["posts/b.jpg"])
        self.post.reactions.create(user=self.other)
        self.post.comments.create(author=self.other, content="맛있겠다")
        self.post.comments.create(author=self.other, content="지운 댓글", is_deleted=True)

    def test_확인하지_않으면_409이고_아무것도_바뀌지_않음(self):
        response = self.cancel(self.result["completion_id"])
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "conflict")
        self.assertEqual(self.score(), 55)
        self.assertFalse(Post.objects.filter(is_deleted=True).exists())

    def test_확인하면_연결한_글만_삭제(self):
        data = self.cancel(self.result["completion_id"], delete_posts=True).json()
        self.assertEqual([row["post_id"] for row in data["deleted_posts"]], [self.post.pk])
        self.post.refresh_from_db()
        self.other_post.refresh_from_db()
        self.assertTrue(self.post.is_deleted)
        self.assertIsNotNone(self.post.deleted_at)
        self.assertFalse(self.other_post.is_deleted)
        self.assertEqual(self.client.get(f"/api/v1/posts/{self.post.pk}/").status_code, 404)

    def test_미리_보기는_결과가_같고_저장하지_않음(self):
        preview = self.preview(self.result["completion_id"])
        self.assertEqual(preview.status_code, 200)
        data = preview.json()
        [row] = data["deleted_posts"]
        self.assertEqual((row["like_cnt"], row["comment_cnt"]), (1, 1))

        self.assertEqual(self.score(), 55)
        self.assertFalse(Post.objects.filter(is_deleted=True).exists())
        self.assertFalse(InventoryEvent.objects.filter(event_type="reverted").exists())
        self.assertIsNone(RecipeCompletion.objects.get().cancelled_at)

        result = self.cancel(self.result["completion_id"], delete_posts=True).json()
        self.assertEqual(result, data)

    def test_이미_삭제한_글은_확인이_필요_없음(self):
        Post.objects.filter(pk=self.post.pk).update(is_deleted=True)
        self.assertEqual(self.cancel(self.result["completion_id"]).status_code, 200)
        self.assertEqual(FeedDetail.objects.count(), 2)


# 취소할 수 없는 경우
class CancelNotAllowedTests(CancelTestBase):
    def assert_not_allowed(self, response):
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "revert_not_allowed")

    def test_24시간이_지나면_안_됨(self):
        result = self.cook("2026-12-22 12:00")
        self.assertEqual(self.cancel(result["completion_id"], "2026-12-23 11:59").status_code, 200)
        result = self.cook("2026-12-22 12:00")
        self.assert_not_allowed(self.cancel(result["completion_id"], "2026-12-23 12:00"))

    # 일요일에 한 요리는 월요일 0시까지만 (주간 점수가 확정되므로)
    def test_주가_바뀌면_안_됨(self):
        result = self.cook("2026-12-27 20:00")
        self.assert_not_allowed(self.cancel(result["completion_id"], "2026-12-28 00:00"))

    def test_점수가_확정됐으면_전부_그대로(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        result = self.cook("2026-12-23 12:00", self.tofu)
        WeeklyScore.objects.update(is_finalized=True, final_score=53)
        self.assert_not_allowed(self.cancel(result["completion_id"]))
        item.refresh_from_db()
        self.assertEqual(item.status, InventoryItem.Status.USED_UP)
        self.assertIsNone(RecipeCompletion.objects.get().cancelled_at)

    def test_두_번_취소는_안_됨(self):
        result = self.cook("2026-12-23 12:00")
        self.cancel(result["completion_id"])
        self.assert_not_allowed(self.cancel(result["completion_id"]))

    def test_쓴_재료가_이후에_바뀌었으면_안_됨(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        result = self.cook("2026-12-23 12:00", self.tofu)
        InventoryEvent.objects.create(
            item=item, event_type="reverted", effective_date=date(2026, 12, 23)
        )
        self.assert_not_allowed(self.cancel(result["completion_id"]))

    def test_남의_요리는_404_비회원은_401(self):
        result = self.cook("2026-12-23 12:00")
        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.cancel(result["completion_id"]).status_code, 404)
        self.assertEqual(self.preview(result["completion_id"]).status_code, 404)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.cancel(result["completion_id"]).status_code, 401)


# 취소할 수 있는 요리 목록
class CancellableListTests(CancelTestBase):
    def test_시간이_남은_내_요리만_최신순(self):
        self.cook("2026-12-22 09:00")  # 24시간 지남
        second = self.cook("2026-12-22 19:00")
        third = self.cook("2026-12-23 08:00")
        cancelled = self.cook("2026-12-23 09:00")
        self.cancel(cancelled["completion_id"], "2026-12-23 09:30")

        with time_machine.travel("2026-12-23 10:00 +0900", tick=False):
            response = self.client.get("/api/v1/recipe-completions/recent/")
        rows = response.json()["results"]
        self.assertEqual(
            [row["completion_id"] for row in rows],
            [third["completion_id"], second["completion_id"]],
        )
        self.assertEqual(rows[0]["recipe_name"], "두부조림")
        self.assertEqual(rows[1]["revertible_until"], "2026-12-23T19:00:00+09:00")
