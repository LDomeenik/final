"""
뱃지(SCR-03)와 주간 점수 확정·집계 시간(BAT-03) 테스트입니다.
"""

import uuid
from datetime import date, datetime, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

import time_machine
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Region
from captures.models import Capture, CaptureItem
from captures.test_confirm_api import ConfirmApiTestBase
from community.models import Post, ShareDetail
from notifications.models import Notification
from recipes.models import Recipe, RecipeCompletion

from .badge_services import PROGRESS_COUNTERS, award_badges
from .models import Badge, ScoreEvent, ScoreRule, UserBadge, WeeklyScore
from .services import DAILY_BONUS_CAP, is_settling, record_score, score_cooked

SEOUL = ZoneInfo("Asia/Seoul")
MONDAY = date(2026, 12, 21)


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=SEOUL)


class BadgeTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="badge@example.com", password="pass1234!", nickname="뱃지왕"
        )
        cls.recipe = Recipe.objects.create(
            source=Recipe.Source.PUBLIC, recipe_name="두부조림", is_recommendable=False
        )
        # 요리할 때마다 함께 받는 뱃지는 따로 시험 (NewBadgeTests에서 다시 켬)
        Badge.objects.filter(code__in=["first_cook", "use_first_at_once"]).update(is_active=False)

    def cook(self, when, use_first=0):
        with time_machine.travel(at(when), tick=False):
            return RecipeCompletion.objects.create(
                user=self.user,
                recipe=self.recipe,
                request_key=uuid.uuid4(),
                use_first_used_cnt=use_first,
            )

    def award(self, when):
        with time_machine.travel(at(when), tick=False):
            return [badge.code for badge in award_badges(self.user)]

    def add_week(self, week_start, score, **fields):
        return WeeklyScore.objects.create(
            user=self.user, week_start=week_start, current_score=score, **fields
        )


class AwardTests(BadgeTestBase):
    def test_요리한_날은_날짜로_세고_4일째에_바로_받음(self):
        for when in ["2026-12-21 08:00", "2026-12-21 19:00", "2026-12-22 19:00"]:
            self.cook(when)
        self.cook("2026-12-23 19:00")
        self.assertEqual(self.award("2026-12-23 20:00"), [])

        self.cook("2026-12-24 19:00")
        self.assertEqual(self.award("2026-12-24 19:00"), ["weekly_cooked_days"])

        event = ScoreEvent.objects.get()
        self.assertEqual((event.rule.code, event.delta), ("badge_bonus", 3))
        self.assertEqual(event.reason_text, "이번 주 요리한 날 4일 뱃지")
        self.assertEqual(WeeklyScore.objects.get().current_score, 53)

    def test_같은_주에는_한_번_다음_주에는_다시(self):
        self.cook("2026-12-22 19:00", use_first=2)
        self.assertEqual(self.award("2026-12-22 19:00"), [])
        self.cook("2026-12-23 19:00", use_first=1)
        self.assertEqual(self.award("2026-12-23 19:00"), ["weekly_use_first"])
        self.cook("2026-12-24 19:00", use_first=3)
        self.assertEqual(self.award("2026-12-24 19:00"), [])

        self.cook("2026-12-28 19:00", use_first=3)
        self.assertEqual(self.award("2026-12-28 19:00"), ["weekly_use_first"])
        self.assertEqual(
            list(UserBadge.objects.order_by("week_start").values_list("week_start", flat=True)),
            [MONDAY, MONDAY + timedelta(days=7)],
        )
        # 알림도 주마다 한 건씩
        self.assertEqual(Notification.objects.filter(notif_type="badge_earned").count(), 2)

    def test_3주_연속은_이번_주가_80점이_되는_순간(self):
        self.add_week(MONDAY - timedelta(days=14), 90, is_finalized=True, final_score=80)
        self.add_week(MONDAY - timedelta(days=7), 85)
        weekly = self.add_week(MONDAY, 79)
        self.assertEqual(self.award("2026-12-23 12:00"), [])

        weekly.current_score = 80
        weekly.save()
        self.assertEqual(self.award("2026-12-23 12:00"), ["streak_80_3weeks"])
        self.assertEqual(WeeklyScore.objects.get(week_start=MONDAY).current_score, 85)

    def test_중간에_끊기면_연속이_아님(self):
        self.add_week(MONDAY - timedelta(days=21), 90)
        self.add_week(MONDAY - timedelta(days=14), 90)
        self.add_week(MONDAY - timedelta(days=7), 79)
        self.add_week(MONDAY, 90)
        self.assertEqual(self.award("2026-12-23 12:00"), [])

    def test_다른_뱃지_보너스로_80점이_되면_연속_뱃지도_함께(self):
        self.add_week(MONDAY - timedelta(days=14), 80)
        self.add_week(MONDAY - timedelta(days=7), 80)
        self.add_week(MONDAY, 75)
        self.cook("2026-12-22 19:00", use_first=3)
        self.assertEqual(self.award("2026-12-22 19:00"), ["weekly_use_first", "streak_80_3weeks"])
        self.assertEqual(WeeklyScore.objects.get(week_start=MONDAY).current_score, 85)

    def test_보너스는_하루_상한과_따로(self):
        with time_machine.travel(at("2026-12-22 12:00"), tick=False):
            record_score(self.user, "shared_done", DAILY_BONUS_CAP, "상한까지")
            self.cook("2026-12-22 12:00", use_first=3)
            award_badges(self.user)
            self.assertEqual(WeeklyScore.objects.get().current_score, 65)  # 50 + 10 + 5

        # 보너스를 먼저 받아도 그날 받을 수 있는 점수가 줄지 않음
        with time_machine.travel(at("2026-12-23 12:00"), tick=False):
            record_score(self.user, "badge_bonus", 5, "보너스", use_daily_cap=False)
            score = record_score(self.user, "shared_done", DAILY_BONUS_CAP, "상한까지")
            self.assertEqual((score["delta"], score["capped"]), (DAILY_BONUS_CAP, False))

    def test_끈_뱃지는_주지_않음(self):
        Badge.objects.filter(code="weekly_use_first").update(is_active=False)
        self.cook("2026-12-22 19:00", use_first=3)
        self.assertEqual(self.award("2026-12-22 19:00"), [])

    def test_첫_달성_뱃지는_DB에서도_한_번만(self):
        badge = Badge.objects.get(code="first_share")
        UserBadge.objects.create(user=self.user, badge=badge)
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserBadge.objects.create(user=self.user, badge=badge)


class SettlingTests(BadgeTestBase):
    def test_집계_시간은_월요일_0시부터_5시_전까지(self):
        for when, expected in [
            ("2026-12-20 23:59:59", False),
            ("2026-12-21 00:00:00", True),
            ("2026-12-21 04:59:59", True),
            ("2026-12-21 05:00:00", False),
            ("2026-12-22 01:00:00", False),
        ]:
            with self.subTest(when=when):
                self.assertEqual(is_settling(at(when)), expected)

    @time_machine.travel(at("2026-12-21 02:00"), tick=False)
    def test_집계_시간에는_점수도_뱃지도_없음(self):
        self.add_week(MONDAY - timedelta(days=7), 72)
        self.cook("2026-12-21 02:00", use_first=3)

        score = record_score(self.user, "shared_done", 3, "나눔")

        self.assertEqual((score["delta"], score["current_score"]), (0, 72))
        self.assertIn("집계", score["reason"])
        self.assertEqual(award_badges(self.user), [])
        self.assertFalse(ScoreEvent.objects.exists())
        self.assertFalse(WeeklyScore.objects.filter(week_start=MONDAY).exists())

    def test_집계_시간에_채운_조건은_5시_이후_다음_행동에서_받음(self):
        self.cook("2026-12-21 02:00", use_first=3)
        self.assertEqual(self.award("2026-12-21 04:59"), [])
        self.assertEqual(self.award("2026-12-21 05:00"), ["weekly_use_first"])

    def test_랭킹은_5시에_새_주로(self):
        region = Region.objects.create(
            region_code="30200", sido_name="대전광역시", sigungu_name="유성구"
        )
        get_user_model().objects.filter(pk=self.user.pk).update(region=region)
        self.user.refresh_from_db()
        self.add_week(MONDAY - timedelta(days=7), 72)
        client = APIClient()
        client.force_authenticate(self.user)

        with time_machine.travel(at("2026-12-21 04:59"), tick=False):
            data = client.get(reverse("region_ranking")).data
            self.assertEqual(data["week_start"], MONDAY - timedelta(days=7))
            self.assertEqual((data["is_settling"], data["my_rank"]["score"]), (True, 72))

        with time_machine.travel(at("2026-12-21 05:00"), tick=False):
            data = client.get(reverse("region_ranking")).data
            self.assertEqual((data["week_start"], data["is_settling"]), (MONDAY, False))
            data = client.get(reverse("region_ranking"), {"week": "last"}).data
            self.assertEqual(data["my_rank"]["score"], 72)


class FinalizeWeekTests(BadgeTestBase):
    def finalize(self, when):
        out = StringIO()
        with time_machine.travel(at(when), tick=False):
            call_command("finalize_week", stdout=out)
        return out.getvalue()

    def test_끝난_주만_확정하고_다시_실행해도_그대로(self):
        missed = self.add_week(MONDAY - timedelta(days=14), 66)
        last = self.add_week(MONDAY - timedelta(days=7), 72)
        current = self.add_week(MONDAY, 55)

        self.assertIn("2건", self.finalize("2026-12-21 00:00"))
        for weekly, final in [(missed, 66), (last, 72)]:
            weekly.refresh_from_db()
            self.assertEqual((weekly.is_finalized, weekly.final_score), (True, final))
            self.assertEqual(weekly.finalized_at, at("2026-12-21 00:00"))
        current.refresh_from_db()
        self.assertFalse(current.is_finalized)

        self.assertIn("0건", self.finalize("2026-12-21 03:00"))

    def test_일요일에는_이번_주를_확정하지_않음(self):
        self.add_week(MONDAY, 55)
        self.assertIn("0건", self.finalize("2026-12-27 23:59"))

    def test_확정한_주에는_늦게_온_점수를_더하지_않음(self):
        weekly = self.add_week(MONDAY, 70, is_finalized=True, final_score=70)
        with time_machine.travel(at("2026-12-28 05:00"), tick=False):
            score = record_score(self.user, "shared_done", 3, "나눔", today=date(2026, 12, 27))
        weekly.refresh_from_db()
        self.assertEqual((score["delta"], weekly.current_score), (0, 70))


class BadgeAPITests(BadgeTestBase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @time_machine.travel(at("2026-12-23 12:00"), tick=False)
    def test_뱃지_목록과_진행(self):
        self.add_week(MONDAY - timedelta(days=7), 80)
        self.cook("2026-12-14 19:00", use_first=3)
        self.award("2026-12-14 19:00")  # 지난주에 받음
        self.cook("2026-12-22 19:00", use_first=1)

        response = self.client.get("/api/v1/badges/")
        self.assertEqual(response.status_code, 200)
        rows = {row["code"]: row for row in response.json()["results"]}
        self.assertEqual(
            list(rows),
            [
                "weekly_cooked_days",
                "weekly_use_first",
                "use_many_at_once",
                "first_capture",
                "first_shopping",
                "first_brag",
                "first_recipe_post",
                "first_share",
                "cook_10",
                "cook_30",
                "cook_50",
                "use_first_10",
                "use_first_50",
                "share_5",
                "streak_80_3weeks",
            ],
        )
        self.assertEqual(rows["cook_10"]["category"], "achievement")
        self.assertEqual(rows["cook_10"]["progress"], {"current": 2, "target": 10})
        self.assertEqual(rows["use_first_10"]["progress"], {"current": 4, "target": 10})
        use_first = rows["weekly_use_first"]
        self.assertEqual(use_first["progress"], {"current": 1, "target": 3})
        self.assertEqual((use_first["is_earned"], use_first["earned_count"]), (False, 1))
        self.assertEqual(rows["weekly_cooked_days"]["progress"], {"current": 1, "target": 4})
        self.assertEqual(rows["streak_80_3weeks"]["progress"], {"current": 1, "target": 3})
        self.assertIsNone(rows["first_share"]["last_earned_at"])

    def test_로그인_필요(self):
        self.assertEqual(APIClient().get("/api/v1/badges/").status_code, 401)

    @time_machine.travel(at("2026-12-23 12:00"), tick=False)
    def test_요리_완료_응답과_같은_키_재요청(self):
        self.cook("2026-12-21 19:00", use_first=3)
        body = {
            "request_key": str(uuid.uuid4()),
            "recipe_id": self.recipe.pk,
            "used_up_group_ids": [],
            "confirm_without_inventory": True,
        }
        first = self.client.post("/api/v1/recipe-completions/", body, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(
            first.json()["badges_earned"],
            [
                {
                    "code": "weekly_use_first",
                    "name": "이번 주 먼저 쓸 재료 소진",
                    "icon": "use_first",
                    "category": "recipe",
                    "bonus_points": 5,
                }
            ],
        )
        again = self.client.post("/api/v1/recipe-completions/", body, format="json")
        self.assertEqual((again.status_code, again.json()["badges_earned"]), (200, []))
        self.assertEqual(UserBadge.objects.count(), 1)

    @time_machine.travel(at("2026-12-23 12:00"), tick=False)
    def test_나눔_완료_응답과_프로필(self):
        region = Region.objects.create(
            region_code="30200", sido_name="대전광역시", sigungu_name="유성구"
        )
        post = Post.objects.create(author=self.user, board=Post.Board.SHARE, content="나눠요")
        ShareDetail.objects.create(post=post, title="대파", region=region, share_type="free")

        response = self.client.post(
            f"/api/v1/posts/{post.pk}/trade-status/", {"trade_status": "done"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        # 연결한 재고가 없어 나눔 점수는 없어도 뱃지는 받음
        self.assertIsNone(response.json()["score"])
        self.assertEqual([b["code"] for b in response.json()["badges_earned"]], ["first_share"])

        # 기능 뱃지는 프로필에 보이지 않고 업적 뱃지만 보임
        url = f"/api/v1/users/{self.user.pk}/"
        self.assertEqual(self.client.get(url).json()["badges"], [])
        UserBadge.objects.create(user=self.user, badge=Badge.objects.get(code="share_5"))
        expected = [{"code": "share_5", "name": "나눔 5회", "icon": "heart", "count": 1}]
        self.assertEqual(self.client.get(url).json()["badges"], expected)

        # 비공개 계정이면 다른 사람에게 보이지 않음
        get_user_model().objects.filter(pk=self.user.pk).update(is_public=False)
        other = get_user_model().objects.create_user(
            email="other@example.com", password="pass1234!", nickname="다른사람"
        )
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(url).json()["badges"], [])


@time_machine.travel(at("2026-12-22 12:00"), tick=False)
class CaptureBadgeTests(ConfirmApiTestBase):
    def test_첫_캡처만_받음(self):
        response = self.confirm()
        self.assertEqual([b["code"] for b in response.json()["badges_earned"]], ["first_capture"])

    def test_모두_제외한_캡처는_받지_않음(self):
        body = self.body()
        body["items"] = [
            {"capture_item_id": line.pk, "is_excluded": True}
            for line in (self.onion_line, self.zucchini_line, self.towel_line)
        ]
        response = self.confirm(body)
        self.assertEqual((response.status_code, response.json()["badges_earned"]), (201, []))
        self.assertTrue(Capture.objects.filter(status="confirmed").exists())
        self.assertFalse(CaptureItem.objects.filter(is_excluded=False).exists())


# 새로 넣은 뱃지와 종류별 규칙
class NewBadgeTests(BadgeTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Badge.objects.update(is_active=True)

    def set_target(self, code, count):
        Badge.objects.filter(code=code).update(params={"count": count})

    def test_요리_횟수는_날짜와_관계없이_누적(self):
        self.set_target("cook_10", 3)
        self.cook("2026-12-01 19:00")
        self.assertEqual(self.award("2026-12-01 19:00"), ["first_cook"])
        self.cook("2026-12-22 08:00")
        self.assertEqual(self.award("2026-12-22 08:00"), [])
        self.cook("2026-12-22 19:00")
        self.assertEqual(self.award("2026-12-22 19:00"), ["cook_10"])
        # 점수가 없는 뱃지만 받았으면 점수 행을 만들지 않음 (랭킹에 50점으로 끼어들지 않게)
        self.assertFalse(WeeklyScore.objects.exists())
        self.assertFalse(ScoreEvent.objects.exists())

    def test_먼저_쓸_재료_누적과_한_번에_쓰기(self):
        self.set_target("use_first_10", 3)
        for when in ("2026-12-14 19:00", "2026-12-21 19:00"):
            self.cook(when, use_first=1)
        self.assertEqual(self.award("2026-12-21 19:00"), ["first_cook"])
        # 이번 주 합계가 2개여도 한 번에 쓴 것이 아니면 받지 않음
        self.cook("2026-12-22 19:00", use_first=1)
        self.assertEqual(self.award("2026-12-22 19:00"), ["use_first_10"])
        completion = self.cook("2026-12-23 19:00", use_first=2)
        self.cook("2026-12-24 19:00")
        self.assertCountEqual(
            self.award("2026-12-24 19:00"),
            ["use_first_at_once", "weekly_cooked_days", "weekly_use_first"],
        )
        # 조건을 채운 요리에 연결 (가장 최근 요리가 아님)
        self.assertEqual(
            UserBadge.objects.get(badge__code="use_first_at_once").completion, completion
        )

    def test_나눔_횟수(self):
        region = Region.objects.create(
            region_code="30200", sido_name="대전광역시", sigungu_name="유성구"
        )
        self.set_target("share_5", 2)
        for number in range(2):
            post = Post.objects.create(author=self.user, board=Post.Board.SHARE, content="나눔")
            ShareDetail.objects.create(
                post=post, title="대파", region=region, share_type="free", trade_status="done"
            )
            expected = ["first_share"] if number == 0 else ["share_5"]
            self.assertEqual(self.award("2026-12-22 19:00"), expected)


# 요리 완료 점수 (하루 한 번)
class CookedScoreTests(BadgeTestBase):
    def cook_scored(self, when):
        completion = self.cook(when)
        with time_machine.travel(at(when), tick=False):
            score_cooked(self.user, completion, timezone.localdate())

    def test_하루에_한_번이고_다음_날_다시(self):
        for when in ("2026-12-22 08:00", "2026-12-22 19:00", "2026-12-23 08:00"):
            self.cook_scored(when)
        self.assertEqual(list(ScoreEvent.objects.values_list("delta", flat=True)), [2, 2])
        self.assertEqual(WeeklyScore.objects.get().current_score, 54)

    def test_집계_시간이거나_규칙을_끄면_점수와_점수_행이_없음(self):
        self.cook_scored("2026-12-21 04:00")
        ScoreRule.objects.filter(code="cooked").update(is_active=False)
        self.cook_scored("2026-12-22 19:00")
        self.assertFalse(WeeklyScore.objects.exists())


# 프로필에 붙일 업적 뱃지 고르기
class EquipBadgeTests(BadgeTestBase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        for day, code in enumerate(["cook_10", "use_first_10", "cook_30", "share_5"], 1):
            with time_machine.travel(at(f"2026-12-0{day} 12:00"), tick=False):
                UserBadge.objects.create(user=self.user, badge=Badge.objects.get(code=code))

    def equip(self, codes):
        return self.client.put("/api/v1/badges/equipped/", {"codes": codes}, format="json")

    def profile_codes(self):
        data = self.client.get(f"/api/v1/users/{self.user.pk}/").json()
        return [badge["code"] for badge in data["badges"]]

    def test_고르기_전에는_최근에_받은_업적_3개(self):
        self.assertEqual(self.profile_codes(), ["share_5", "cook_30", "use_first_10"])
        self.assertEqual(
            self.client.get("/api/v1/badges/").json()["equipped"], self.profile_codes()
        )

    def test_고른_순서대로_보이고_모두_뺄_수도_있음(self):
        response = self.equip(["cook_10", "share_5", "cook_10"])
        self.assertEqual(response.json(), {"equipped": ["cook_10", "share_5"]})
        self.assertEqual(self.profile_codes(), ["cook_10", "share_5"])
        self.assertEqual(self.equip([]).status_code, 200)
        self.assertEqual(self.profile_codes(), [])

    def test_받지_않았거나_업적이_아니거나_3개가_넘으면_400(self):
        UserBadge.objects.create(user=self.user, badge=Badge.objects.get(code="first_capture"))
        for codes in (
            ["cook_50"],
            ["first_capture"],
            ["없는뱃지"],
            ["cook_10", "use_first_10", "cook_30", "share_5"],
            None,
        ):
            with self.subTest(codes=codes):
                self.assertEqual(self.equip(codes).status_code, 400)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.equipped_badges)

    def test_회수된_뱃지는_고른_목록에_있어도_보이지_않음(self):
        self.equip(["cook_10", "cook_30"])
        UserBadge.objects.filter(badge__code="cook_30").delete()
        self.assertEqual(self.profile_codes(), ["cook_10"])

    def test_로그인_필요(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.equip([]).status_code, 401)


class RuleSeedTests(TestCase):
    def test_점수_규칙과_뱃지_17종(self):
        self.assertTrue(ScoreRule.objects.filter(code="badge_bonus", is_active=True).exists())
        self.assertEqual(ScoreRule.objects.get(code="cooked").points, 2)
        self.assertEqual(
            set(Badge.objects.values_list("code", flat=True)), {code for code in Badge.Code.values}
        )
        self.assertEqual(set(PROGRESS_COUNTERS), set(Badge.Code.values))
        # 점수는 주마다 받는 뱃지에만 (한 번만 받는 뱃지가 순위를 흔들지 않게)
        self.assertEqual(
            dict(Badge.objects.filter(bonus_points__gt=0).values_list("code", "bonus_points")),
            {"weekly_cooked_days": 3, "weekly_use_first": 5, "streak_80_3weeks": 5},
        )
