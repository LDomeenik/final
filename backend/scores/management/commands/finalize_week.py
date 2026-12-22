"""
지난주 점수를 확정하는 관리 명령입니다. (BAT-03, 매주 월요일 0시에 실행)
"""

from django.core.management.base import BaseCommand

from scores.services import finalize_past_weeks


class Command(BaseCommand):
    """
    끝난 주의 현재 점수를 확정 점수로 저장합니다.
    뱃지는 조건을 채운 순간 주므로 여기서 다루지 않습니다.

    - 여러 번 실행해도 결과가 같음 (이미 확정한 주는 건너뜀)
    - 월요일 0시~5시에는 점수가 바뀌지 않고, 새 랭킹은 이 명령과 관계없이 5시에 시작함
    """

    help = "끝난 주의 점수를 확정합니다. (매주 월요일 0시)"

    def handle(self, *args, **options):
        count = finalize_past_weeks()
        self.stdout.write(self.style.SUCCESS(f"주간 점수 {count}건을 확정했습니다."))
