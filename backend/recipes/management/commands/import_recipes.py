from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from recipes.services import RecipeApiError, fetch_recipe_page, save_recipe

# COOKRCP01은 한 번에 최대 1,000건
PAGE_SIZE = 1000


class Command(BaseCommand):
    help = "식품안전나라 COOKRCP01 레시피를 수집·정제해 저장합니다. (있으면 갱신, 없으면 추가)"

    def handle(self, *args, **options):
        api_key = settings.FOODSAFETY_API_KEY
        if not api_key:
            raise CommandError("FOODSAFETY_API_KEY가 .env에 없습니다.")

        counts = {
            "created": 0,
            "updated": 0,
            "unchanged": 0,
        }
        fetched = 0
        total_count = None
        start = 1

        # 첫 응답의 total_count를 보고 끝까지 1,000건씩 요청
        while total_count is None or start <= total_count:
            end = start + PAGE_SIZE - 1
            try:
                total_count, rows = fetch_recipe_page(api_key, start, end)
            except RecipeApiError as error:
                # 이미 저장한 구간은 그대로 두고 중단
                self.stdout.write(self.summary(fetched, total_count, counts))
                raise CommandError(f"{start}~{end}번 수집 실패: {error}") from error

            for row in rows:
                result = save_recipe(row)
                counts[result] += 1
            fetched += len(rows)
            start = end + 1

        self.stdout.write(self.style.SUCCESS(self.summary(fetched, total_count, counts)))

    # 실행 결과 요약 (기능 명세 ADM-02)
    def summary(self, fetched, total_count, counts):
        return (
            f"수집 {fetched}건 / 전체 {total_count}건: "
            f"신규 {counts['created']}건, 갱신 {counts['updated']}건, "
            f"변경 없음 {counts['unchanged']}건"
        )
