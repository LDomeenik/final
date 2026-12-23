"""
랭킹 예시 데이터(SCR-04)를 넣는 관리 명령입니다.
seed_reference, seed_community 다음에 실행합니다. (커뮤니티 예시 사용자 4명을 함께 씀)
"""

from datetime import timedelta
from itertools import cycle

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Region
from scores.models import ScoreEvent, ScoreRule, WeeklyScore
from scores.services import BASE_SCORE, get_rule, get_week_start

# 예시 사용자의 기본 활동 지역 (대전광역시 유성구)
DEFAULT_REGION_CODE = "30200"

# 예시 사용자가 요일마다(월~일) 다 쓴 재료
# E: 먼저 쓸 재료 소진(expiring_used), U: 그 외 다 씀(used_up), 빈 칸: 요리하지 않은 날
LAST_WEEK = {
    "mina@fridge.example": ["EU", "E", "", "EE", "U", "EEU", ""],
    "joonho@fridge.example": ["", "U", "", "E", "", "U", "E"],
    "sora@fridge.example": ["EE", "EU", "E", "", "EE", "U", "EE"],
    "taeyang@fridge.example": ["", "", "", "", "", "EEU", "U"],
}
THIS_WEEK = {
    "mina@fridge.example": ["EEU", "EE", "U", "E", "EU", "EE", "E"],
    "joonho@fridge.example": ["U", "E", "", "U", "", "E", ""],
    "sora@fridge.example": ["EE", "EU", "EE", "", "E", "EEU", "U"],
    "taeyang@fridge.example": ["U", "E", "", "", "", "EEE", "EE"],
}

# 점수 사유에 쓰는 재료 이름 (순서대로 돌려 씀)
INGREDIENTS = ["두부", "양파", "대파", "우유", "계란", "버섯", "애호박"]


class Command(BaseCommand):
    """
    주간 점수는 매주 새로 시작해서, 날짜가 고정된 fixture 대신 실행한 날을 기준으로 만듭니다.
    지난주는 7일 모두, 이번 주는 오늘까지의 점수를 넣습니다.

    - 여러 번 실행해도 중복되지 않음 (예시 사용자의 이번 주·지난주 점수를 지우고 다시 넣음)
    - 직접 가입한 사용자의 점수는 건드리지 않음
    """

    help = "랭킹 예시 데이터(커뮤니티 예시 사용자의 활동 지역·이번 주와 지난주 점수)를 넣습니다."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email", help="이 계정과 같은 활동 지역으로 맞춤 (없으면 대전광역시 유성구)"
        )

    @transaction.atomic
    def handle(self, *args, **options):
        region = self.get_region(options["email"])
        users = {user.email: user for user in get_user_model().objects.filter(email__in=THIS_WEEK)}
        if len(users) < len(THIS_WEEK):
            raise CommandError("예시 사용자가 없습니다. seed_community를 먼저 실행해 주세요.")

        today = timezone.localdate()
        this_week = get_week_start(today)
        last_week = this_week - timedelta(days=7)

        for user in users.values():
            user.region = region
            user.save(update_fields=["region"])
            self.add_scores(user, last_week, LAST_WEEK[user.email], today)
            self.add_scores(user, this_week, THIS_WEEK[user.email], today)

        self.stdout.write(
            self.style.SUCCESS(
                f"랭킹 예시 데이터를 넣었습니다. ({region.sido_name} {region.sigungu_name}, "
                f"{len(users)}명, {last_week} ~ {today})"
            )
        )

    # 예시 사용자를 넣을 지역
    def get_region(self, email):
        if email:
            user = get_user_model().objects.filter(email__iexact=email).first()
            if user is None:
                raise CommandError(f"{email} 계정이 없습니다.")
            if user.region is None:
                raise CommandError(f"{email} 계정에 활동 지역이 없습니다.")
            return user.region

        region = Region.objects.filter(region_code=DEFAULT_REGION_CODE).first()
        if region is None:
            raise CommandError("지역 데이터가 없습니다. seed_reference를 먼저 실행해 주세요.")
        return region

    # 한 사람의 한 주 점수 (점수 이벤트 합계와 주간 점수를 맞춤)
    def add_scores(self, user, week_start, days, today):
        ScoreEvent.objects.filter(user=user, week_start=week_start).delete()
        WeeklyScore.objects.filter(user=user, week_start=week_start).delete()

        expiring_rule = get_rule(ScoreRule.Code.EXPIRING_USED)
        used_up_rule = get_rule(ScoreRule.Code.USED_UP)
        names = cycle(INGREDIENTS)

        events = []
        for offset, uses in enumerate(days):
            day = week_start + timedelta(days=offset)
            if day > today:
                break  # 아직 오지 않은 날
            for use in uses:
                name = next(names)
                rule, reason = used_up_rule, f"{name} 다 씀"
                if use == "E":
                    rule, reason = expiring_rule, f"먼저 쓸 재료 {name} 소진"
                events.append(
                    ScoreEvent(
                        user=user,
                        week_start=week_start,
                        effective_date=day,
                        rule=rule,
                        delta=rule.points,
                        reason_text=reason,
                    )
                )

        # 점수가 하나도 없는 주는 실제와 같게 주간 점수 행을 만들지 않음
        if not events:
            return
        ScoreEvent.objects.bulk_create(events)
        WeeklyScore.objects.create(
            user=user,
            week_start=week_start,
            current_score=BASE_SCORE + sum(event.delta for event in events),
        )
