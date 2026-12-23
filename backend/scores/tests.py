"""
점수 기능 테스트입니다. (SCR-01)
"""

from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import time_machine
from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import ScoreEvent, ScoreRule, WeeklyScore
from .services import (
    DAILY_BONUS_CAP,
    get_week_start,
    judge_completion_use,
    no_score,
    record_score,
)

KST = ZoneInfo("Asia/Seoul")


# 주 시작일
class GetWeekStartTests(TestCase):
    def test_월요일은_그대로(self):
        self.assertEqual(get_week_start(date(2026, 12, 7)), date(2026, 12, 7))

    def test_일요일은_그_주_월요일(self):
        self.assertEqual(get_week_start(date(2026, 12, 13)), date(2026, 12, 7))


# 점수 기록 (잠금·하루 상한·주간 점수)
@time_machine.travel(date(2026, 12, 11), tick=False)
class RecordScoreTests(TestCase):
    """
    오늘을 2026-12-11(금)로 고정합니다. 규칙은 시드 마이그레이션 값을 사용합니다.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="score@example.com", password="pass1234!", nickname="점수사람"
        )
        cls.today = date(2026, 12, 11)
        cls.used_up = ScoreRule.objects.get(code="used_up")

    def add_event(self, delta, day=None):
        # 테스트 준비용 점수 이벤트 (record_score를 쓰지 않고 직접 넣음)
        day = day or self.today
        ScoreEvent.objects.create(
            user=self.user,
            week_start=get_week_start(day),
            effective_date=day,
            rule=self.used_up,
            delta=delta,
            reason_text="준비",
        )

    def test_이번_주_첫_점수면_50점으로_만들고_반영(self):
        result = record_score(self.user, "used_up", 3, "두부 다 씀")

        weekly = WeeklyScore.objects.get(user=self.user)
        self.assertEqual(weekly.week_start, date(2026, 12, 7))
        self.assertEqual(weekly.current_score, 53)
        self.assertEqual(ScoreEvent.objects.count(), 1)
        self.assertEqual(
            result, {"delta": 3, "reason": "두부 다 씀", "current_score": 53, "capped": False}
        )

    def test_상한에_걸리면_남은_만큼만_반영(self):
        self.add_event(DAILY_BONUS_CAP - 2)

        result = record_score(self.user, "used_up", 3, "두부 다 씀")

        self.assertEqual(result["delta"], 2)
        self.assertTrue(result["capped"])
        self.assertIn("오늘 가점 상한 도달", result["reason"])

    def test_상한에_도달했으면_이벤트를_만들지_않음(self):
        self.add_event(DAILY_BONUS_CAP)

        result = record_score(self.user, "used_up", 3, "두부 다 씀")

        self.assertEqual(result["delta"], 0)
        self.assertTrue(result["capped"])
        self.assertEqual(ScoreEvent.objects.count(), 1)  # 준비한 것만

    def test_감점은_상한과_관계없음(self):
        # v2에서 끈 감점 규칙을 이 테스트에서만 켜서 record_score의 감점 처리 확인
        ScoreRule.objects.filter(code="discarded").update(is_active=True)
        self.add_event(DAILY_BONUS_CAP)

        result = record_score(self.user, "discarded", -4, "두부 폐기")

        self.assertEqual(result["delta"], -4)
        self.assertFalse(result["capped"])

    def test_감점이_있어도_가점_한도는_늘지_않음(self):
        self.add_event(-5)
        self.add_event(DAILY_BONUS_CAP - 2)

        result = record_score(self.user, "used_up", 3, "두부 다 씀")

        self.assertEqual(result["delta"], 2)

    def test_어제_가점은_오늘_상한에_들어가지_않음(self):
        self.add_event(DAILY_BONUS_CAP, day=date(2026, 12, 10))

        result = record_score(self.user, "used_up", 3, "두부 다 씀")

        self.assertEqual(result["delta"], 3)

    def test_주가_바뀌면_새_주간_점수(self):
        with time_machine.travel(date(2026, 12, 13), tick=False):  # 일요일
            record_score(self.user, "used_up", 3, "두부 다 씀")
        with time_machine.travel(date(2026, 12, 14), tick=False):  # 월요일
            record_score(self.user, "used_up", 3, "우유 다 씀")

        scores = list(
            WeeklyScore.objects.order_by("week_start").values_list("week_start", "current_score")
        )
        self.assertEqual(scores, [(date(2026, 12, 7), 53), (date(2026, 12, 14), 53)])

    def test_꺼진_규칙은_점수_없음(self):
        ScoreRule.objects.filter(code="used_up").update(is_active=False)

        result = record_score(self.user, "used_up", 3, "두부 다 씀")

        self.assertEqual(result["delta"], 0)
        self.assertFalse(ScoreEvent.objects.exists())

    def test_점수_없음이면_현재_점수만_응답(self):
        self.assertEqual(no_score(self.user, "사유")["current_score"], 50)

        record_score(self.user, "used_up", 3, "두부 다 씀")

        self.assertEqual(no_score(self.user, "사유")["current_score"], 53)


# 요리 완료 다 씀 판정 (SCR-01 v2)
class JudgeCompletionUseTests(TestCase):
    """
    DB의 재고 없이 필요한 속성만 가진 가짜 재고로 판정만 확인합니다.
    규칙은 시드·v2 마이그레이션 값 (선입재고 소진 +3, 재료 다 씀 +2)을 사용합니다.
    오늘은 2026-12-21, 등록일은 기본 2026-12-19입니다.
    """

    today = date(2026, 12, 21)

    def make_item(self, created=date(2026, 12, 19)):
        return SimpleNamespace(
            ingredient=SimpleNamespace(ingredient_name="두부"),
            created_at=datetime(created.year, created.month, created.day, 10, tzinfo=KST),
        )

    def test_먼저_쓸_재료면_선입재고_소진_3점(self):
        result = judge_completion_use(self.make_item(), True, self.today)

        self.assertEqual((result.rule_code, result.points), ("expiring_used", 3))
        self.assertEqual(result.reason, "먼저 쓸 재료 두부 소진")

    def test_먼저_쓸_재료가_아니면_다_씀_2점(self):
        result = judge_completion_use(self.make_item(), False, self.today)

        self.assertEqual((result.rule_code, result.points), ("used_up", 2))
        self.assertEqual(result.reason, "두부 다 씀")

    def test_등록_당일이면_점수_없음(self):
        result = judge_completion_use(self.make_item(created=self.today), True, self.today)

        self.assertIsNone(result.rule_code)
        self.assertEqual(result.reason, "등록 당일 처리는 점수가 없어요")

    def test_등록_다음_날이면_점수(self):
        result = judge_completion_use(self.make_item(created=date(2026, 12, 20)), False, self.today)

        self.assertEqual(result.rule_code, "used_up")

    def test_겹치면_큰_쪽만(self):
        # Admin에서 다 씀을 5점으로 올리면 먼저 쓸 재료여도 다 씀(5점)이 큰 쪽
        ScoreRule.objects.filter(code="used_up").update(points=5)

        result = judge_completion_use(self.make_item(), True, self.today)

        self.assertEqual((result.rule_code, result.points), ("used_up", 5))

    def test_선입재고_규칙이_꺼지면_다_씀으로(self):
        ScoreRule.objects.filter(code="expiring_used").update(is_active=False)

        result = judge_completion_use(self.make_item(), True, self.today)

        self.assertEqual((result.rule_code, result.points), ("used_up", 2))

    def test_두_규칙이_모두_꺼지면_점수_없음(self):
        ScoreRule.objects.filter(code__in=["expiring_used", "used_up"]).update(is_active=False)

        result = judge_completion_use(self.make_item(), True, self.today)

        self.assertIsNone(result.rule_code)


# 점수 규칙 v2 데이터 (마이그레이션 결과)
class ScoreRuleV2DataTests(TestCase):
    def test_선입재고_소진은_이름이_바뀌고_v1_조건_값이_없음(self):
        rule = ScoreRule.objects.get(code="expiring_used")

        self.assertEqual(rule.name, "선입재고 소진")
        self.assertEqual(rule.points, 3)
        self.assertNotIn("max_days_left", rule.params)
        self.assertNotIn("bonus_per_day", rule.params)
        self.assertEqual(rule.params["use_first_ratio"], 0.3)
