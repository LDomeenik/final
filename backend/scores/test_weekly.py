"""
이번 주 점수 요약·점수 내역 API 테스트입니다. (SCR-02)
"""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import time_machine
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase

from recipes.models import Recipe, RecipeCompletion

from .models import ScoreEvent, ScoreRule, WeeklyScore
from .services import record_score

WEEKLY_URL = "/api/v1/scores/weekly/"
EVENTS_URL = "/api/v1/users/me/score-events/"


# 한국 시간 문자열 -> 시각
def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo("Asia/Seoul"))


class WeeklyScoreTestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.me = cls.create_user("나")
        cls.recipe = Recipe.objects.create(
            source=Recipe.Source.PUBLIC, recipe_name="두부조림", is_recommendable=False
        )

    def setUp(self):
        self.client.force_authenticate(self.me)

    @staticmethod
    def create_user(nickname):
        return get_user_model().objects.create_user(
            email=f"{nickname}@example.com", password="pass1234!", nickname=nickname
        )

    # 그 시각에 점수를 받음 (실제 기록 함수를 써서 이벤트와 주간 점수를 같이 만듦)
    def score(self, text, points, reason="두부 다 씀", user=None):
        with time_machine.travel(at(text), tick=False):
            record_score(user or self.me, ScoreRule.Code.USED_UP, points, reason)

    # 그 시각에 요리 완료
    def cook(self, text):
        with time_machine.travel(at(text), tick=False):
            RecipeCompletion.objects.create(
                user=self.me, recipe=self.recipe, request_key=uuid.uuid4()
            )

    def get_weekly(self, now="2026-12-23 12:00"):
        with time_machine.travel(at(now), tick=False):
            response = self.client.get(WEEKLY_URL)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data


# 기준 주: 2026-12-21(월) ~ 12-27(일), 따로 적지 않으면 지금은 12-23(수) 낮 12시
class WeeklyScoreAPITests(WeeklyScoreTestBase):
    def daily_scores(self, data):
        return [row["score"] for row in data["daily"]]

    def test_점수_기록이_없으면_50점이고_행을_만들지_않음(self):
        data = self.get_weekly()

        self.assertEqual((data["current_score"], data["gauge"], data["is_full"]), (50, 50, False))
        self.assertEqual(self.daily_scores(data), [50, 50, 50, None, None, None, None])
        self.assertEqual(data["recent_events"], [])
        self.assertEqual(data["challenge"], {"cooked_days": 0, "target_days": 4})
        self.assertFalse(WeeklyScore.objects.exists())

    def test_요일별_점수는_누적이고_쉰_날은_전날과_같음(self):
        self.score("2026-12-21 19:00", 3)
        self.score("2026-12-21 20:00", 2)
        self.score("2026-12-23 09:00", 3)

        data = self.get_weekly()

        self.assertEqual(self.daily_scores(data), [55, 55, 58, None, None, None, None])
        self.assertEqual(data["daily"][0]["date"], date(2026, 12, 21))
        self.assertEqual(data["daily"][6]["date"], date(2026, 12, 27))
        # 오늘 칸과 현재 점수가 어긋나지 않음
        self.assertEqual(data["current_score"], 58)

    def test_100점이_넘으면_게이지는_100에서_멈춤(self):
        WeeklyScore.objects.create(user=self.me, week_start=date(2026, 12, 21), current_score=112)

        data = self.get_weekly()

        self.assertEqual((data["current_score"], data["gauge"], data["is_full"]), (112, 100, True))

    def test_만점_달성은_100점부터(self):
        weekly = WeeklyScore.objects.create(
            user=self.me, week_start=date(2026, 12, 21), current_score=99
        )
        self.assertFalse(self.get_weekly()["is_full"])

        weekly.current_score = 100
        weekly.save()
        self.assertTrue(self.get_weekly()["is_full"])

    def test_최근_기록은_이번_주_것만_최신순_5개(self):
        self.score("2026-12-20 19:00", 2, "지난주 기록")
        for hour in range(10, 16):
            self.score(f"2026-12-22 {hour}:00", 2, f"{hour}시 기록")

        events = self.get_weekly()["recent_events"]

        self.assertEqual(
            [event["reason"] for event in events],
            ["15시 기록", "14시 기록", "13시 기록", "12시 기록", "11시 기록"],
        )
        self.assertEqual((events[0]["delta"], events[0]["rule_code"]), (2, "used_up"))

    def test_지난주와_다른_사용자의_점수는_섞이지_않음(self):
        self.score("2026-12-20 19:00", 10)
        self.score("2026-12-22 19:00", 10, user=self.create_user("남"))

        data = self.get_weekly()

        self.assertEqual(self.daily_scores(data)[:3], [50, 50, 50])
        self.assertEqual(data["recent_events"], [])

    def test_요리한_날은_날짜로_셈(self):
        self.cook("2026-12-20 19:00")  # 지난주
        self.cook("2026-12-21 08:00")
        self.cook("2026-12-21 19:00")
        self.cook("2026-12-22 19:00")

        self.assertEqual(self.get_weekly()["challenge"], {"cooked_days": 2, "target_days": 4})

    def test_집계_시간에는_지난주를_보여_주고_5시에_새_주(self):
        self.score("2026-12-21 19:00", 3)
        self.score("2026-12-27 19:00", 2)
        self.cook("2026-12-27 19:00")

        settling = self.get_weekly("2026-12-28 04:59")
        self.assertTrue(settling["is_settling"])
        self.assertEqual(settling["week_start"], date(2026, 12, 21))
        self.assertEqual(settling["current_score"], 55)
        self.assertEqual(self.daily_scores(settling), [53, 53, 53, 53, 53, 53, 55])
        self.assertEqual(settling["challenge"]["cooked_days"], 1)

        started = self.get_weekly("2026-12-28 05:00")
        self.assertFalse(started["is_settling"])
        self.assertEqual(started["week_start"], date(2026, 12, 28))
        self.assertEqual(started["current_score"], 50)
        self.assertEqual(started["challenge"]["cooked_days"], 0)

    def test_로그인_필요(self):
        self.assertEqual(APIClient().get(WEEKLY_URL).status_code, 401)


class ScoreEventListAPITests(WeeklyScoreTestBase):
    def test_지난주까지_최신순이고_내_것만(self):
        self.score("2026-12-20 19:00", 2, "지난주")
        self.score("2026-12-22 19:00", 3, "이번 주")
        self.score("2026-12-22 20:00", 3, "남의 기록", user=self.create_user("남"))

        data = self.client.get(EVENTS_URL).data

        self.assertEqual([row["reason"] for row in data["results"]], ["이번 주", "지난주"])
        self.assertEqual(
            set(data["results"][0]),
            {"score_event_id", "delta", "reason", "rule_code", "effective_date", "created_at"},
        )
        self.assertEqual((data["next"], data["has_next"]), (None, False))

    def test_20개씩_이어_받으면_빠지거나_겹치지_않음(self):
        rule = ScoreRule.objects.get(code=ScoreRule.Code.USED_UP)
        day = date(2026, 12, 21)
        # 같은 시각의 기록이 쪽 경계에 걸리게 25개를 한꺼번에 만듦
        with time_machine.travel(at("2026-12-22 12:00"), tick=False):
            ScoreEvent.objects.bulk_create(
                ScoreEvent(
                    user=self.me,
                    rule=rule,
                    week_start=day,
                    effective_date=day + timedelta(days=1),
                    delta=2,
                    reason_text=f"{number}번",
                )
                for number in range(25)
            )

        first = self.client.get(EVENTS_URL).data
        # 목록 한 쪽은 쿼리 1번 (규칙을 줄마다 따로 부르지 않음)
        with self.assertNumQueries(1):
            second = self.client.get(EVENTS_URL, {"cursor": first["next"]}).data

        self.assertEqual((len(first["results"]), first["has_next"]), (20, True))
        self.assertEqual((len(second["results"]), second["has_next"]), (5, False))
        ids = [row["score_event_id"] for row in first["results"] + second["results"]]
        self.assertEqual(len(set(ids)), 25)
        self.assertEqual(ids, sorted(ids, reverse=True))

    def test_로그인_필요(self):
        self.assertEqual(APIClient().get(EVENTS_URL).status_code, 401)
