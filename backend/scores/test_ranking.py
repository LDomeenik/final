"""
지역 랭킹 API 테스트입니다. (SCR-04)
"""

from datetime import date, timedelta
from io import StringIO

import time_machine
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import Region

from .models import ScoreEvent, WeeklyScore

THIS_WEEK = date(2026, 12, 21)  # 월요일
LAST_WEEK = THIS_WEEK - timedelta(days=7)


# 오늘을 2026-12-23(수)로 고정
@time_machine.travel(date(2026, 12, 23), tick=False)
class RegionRankingAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.yuseong = Region.objects.create(
            region_code="30200", sido_name="대전광역시", sigungu_name="유성구"
        )
        cls.seogu = Region.objects.create(
            region_code="30170", sido_name="대전광역시", sigungu_name="서구"
        )
        cls.me = cls.create_user("나")

    def setUp(self):
        self.client.force_authenticate(self.me)

    @classmethod
    def create_user(cls, nickname, score=None, *, week_start=THIS_WEEK, **fields):
        fields.setdefault("region", cls.yuseong)
        user = get_user_model().objects.create_user(
            email=f"{nickname}@example.com", password="pass1234!", nickname=nickname, **fields
        )
        if score is not None:
            cls.add_score(user, score, week_start)
        return user

    @staticmethod
    def add_score(user, score, week_start=THIS_WEEK, **fields):
        return WeeklyScore.objects.create(
            user=user, week_start=week_start, current_score=score, **fields
        )

    def get_ranking(self, **params):
        response = self.client.get(reverse("region_ranking"), params)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def ranks(self, data):
        return [(row["rank"], row["user"]["nickname"], row["score"]) for row in data["results"]]

    def test_점수가_높은_순이고_동점은_같은_순위(self):
        self.create_user("파송송", 80)
        self.create_user("계란말이", 80)
        self.create_user("알뜰한냉장고", 90)
        self.add_score(self.me, 72)

        data = self.get_ranking()

        self.assertEqual(
            self.ranks(data),
            [(1, "알뜰한냉장고", 90), (2, "계란말이", 80), (2, "파송송", 80), (4, "나", 72)],
        )
        self.assertEqual([row["is_me"] for row in data["results"]], [False, False, False, True])
        self.assertEqual(data["participant_cnt"], 4)
        self.assertEqual(data["my_status"], "ranked")
        self.assertEqual(
            data["my_rank"], {"rank": 4, "score": 72, "next_rank": 2, "points_to_next": 8}
        )

    def test_1위는_윗_순위가_없음(self):
        self.add_score(self.me, 72)

        my_rank = self.get_ranking()["my_rank"]

        self.assertEqual(
            my_rank, {"rank": 1, "score": 72, "next_rank": None, "points_to_next": None}
        )

    def test_다른_지역·비공개·탈퇴·점수_없는_회원은_제외(self):
        self.create_user("옆동네", 99, region=self.seogu)
        self.create_user("비공개", 98, is_public=False)
        self.create_user("탈퇴", 97, is_active=False)
        self.create_user("점수없음")
        self.create_user("지난주만", 96, week_start=LAST_WEEK)
        self.add_score(self.me, 50)

        data = self.get_ranking()

        self.assertEqual(self.ranks(data), [(1, "나", 50)])
        self.assertEqual(data["participant_cnt"], 1)

    def test_지난주는_확정_점수가_있으면_그_점수(self):
        self.create_user("확정전", 70, week_start=LAST_WEEK)
        self.add_score(self.me, 60, LAST_WEEK, final_score=75, is_finalized=True)

        data = self.get_ranking(week="last")

        self.assertEqual(data["week_start"], LAST_WEEK)
        self.assertEqual(data["week_end"], date(2026, 12, 20))
        self.assertEqual(self.ranks(data), [(1, "나", 75), (2, "확정전", 70)])

    def test_50줄까지만_보이고_내_순위는_따로_나옴(self):
        for number in range(51):
            self.create_user(f"사람{number:02}", 60 + number)
        self.add_score(self.me, 50)

        data = self.get_ranking()

        self.assertEqual(len(data["results"]), 50)
        self.assertNotIn("나", [row["user"]["nickname"] for row in data["results"]])
        self.assertEqual(data["participant_cnt"], 52)
        self.assertEqual(
            data["my_rank"], {"rank": 52, "score": 50, "next_rank": 51, "points_to_next": 10}
        )

    def test_내가_순위에_없는_이유(self):
        self.assertEqual(self.get_ranking()["my_status"], "no_score")
        self.assertEqual(self.get_ranking(region_code="30170")["my_status"], "other_region")

        private = self.create_user("비공개나", 80, is_public=False)
        self.client.force_authenticate(private)
        data = self.get_ranking()
        self.assertEqual(data["my_status"], "private")
        self.assertIsNone(data["my_rank"])

    def test_활동_지역이_없으면_빈_순위표이고_지역을_골라_볼_수_있음(self):
        self.create_user("알뜰한냉장고", 90)
        self.client.force_authenticate(self.create_user("지역없음", 80, region=None))

        data = self.get_ranking()
        self.assertIsNone(data["region"])
        self.assertEqual(data["results"], [])
        self.assertEqual(data["my_status"], "no_region")

        data = self.get_ranking(region_code="30200")
        self.assertEqual(data["region"]["sigungu_name"], "유성구")
        self.assertEqual(data["my_status"], "no_region")
        self.assertEqual(self.ranks(data), [(1, "알뜰한냉장고", 90)])

    def test_잘못된_값은_400(self):
        for params in ({"week": "2026-12-21"}, {"region_code": "99999"}):
            with self.subTest(params=params):
                response = self.client.get(reverse("region_ranking"), params)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["error"]["code"], "validation_error")

    def test_비회원은_401(self):
        self.client.force_authenticate(None)
        response = self.client.get(reverse("region_ranking"))
        self.assertEqual(response.status_code, 401)

    def test_회원이_늘어도_쿼리_수는_같음(self):
        self.add_score(self.me, 50)
        for number in range(10):
            self.create_user(f"사람{number}", 60 + number)

        # 내 점수 1 + 나보다 높은 사람 1 + 윗 순위 1 + 참여 인원 1 + 순위표 1
        with self.assertNumQueries(5):
            self.get_ranking()


# 랭킹 예시 데이터 명령 (seed_ranking)
@time_machine.travel(date(2026, 12, 23), tick=False)
class SeedRankingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.yuseong = Region.objects.create(
            region_code="30200", sido_name="대전광역시", sigungu_name="유성구"
        )
        cls.seogu = Region.objects.create(
            region_code="30170", sido_name="대전광역시", sigungu_name="서구"
        )

    def create_sample_users(self):
        # seed_community가 넣는 예시 사용자 (활동 지역 없음)
        for name in ("mina", "joonho", "sora", "taeyang"):
            get_user_model().objects.create_user(
                email=f"{name}@fridge.example", password=None, nickname=name
            )

    def seed(self, **options):
        call_command("seed_ranking", stdout=StringIO(), **options)

    def test_두_번_실행해도_같고_점수가_이벤트_합계와_맞음(self):
        self.create_sample_users()
        self.seed()
        scores = list(WeeklyScore.objects.values_list("user", "week_start", "current_score"))
        event_count = ScoreEvent.objects.count()

        self.seed()

        self.assertCountEqual(
            WeeklyScore.objects.values_list("user", "week_start", "current_score"), scores
        )
        self.assertEqual(ScoreEvent.objects.count(), event_count)
        self.assertEqual(len(scores), 8)  # 4명 × 이번 주·지난주
        for weekly in WeeklyScore.objects.all():
            total = ScoreEvent.objects.filter(
                user=weekly.user, week_start=weekly.week_start
            ).aggregate(total=Sum("delta"))["total"]
            self.assertEqual(weekly.current_score, 50 + total)

    def test_오지_않은_날의_점수는_넣지_않음(self):
        self.create_sample_users()
        self.seed()

        latest = ScoreEvent.objects.order_by("-effective_date").first()
        self.assertLessEqual(latest.effective_date, date(2026, 12, 23))

    def test_다른_회원의_점수는_그대로이고_그_회원의_지역에_맞출_수_있음(self):
        self.create_sample_users()
        me = get_user_model().objects.create_user(
            email="me@example.com", password="pass1234!", nickname="나", region=self.seogu
        )
        WeeklyScore.objects.create(user=me, week_start=THIS_WEEK, current_score=61)

        self.seed(email="me@example.com")

        self.assertEqual(WeeklyScore.objects.get(user=me).current_score, 61)
        self.assertEqual(get_user_model().objects.filter(region=self.seogu).count(), 5)

    def test_예시_사용자가_없으면_먼저_할_일을_알려_줌(self):
        with self.assertRaisesMessage(CommandError, "seed_community"):
            self.seed()
