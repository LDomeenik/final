import anthropic
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from recipes.models import Recipe, RecipeIngredient
from recipes.services import (
    RecipeSplitError,
    build_group_map,
    build_group_text,
    save_recipe_ingredients,
    split_recipe_text,
)

# 진행 상황을 찍는 간격 (전체 실행이 1시간 넘게 걸림)
PROGRESS_EVERY = 50


class Command(BaseCommand):
    help = "공공 레시피의 재료 원문을 LLM으로 나눠 recipe_ingredient에 저장합니다."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, help="LLM을 호출할 레시피 수 (시범 실행용)")
        parser.add_argument("--force", action="store_true", help="이미 나눈 레시피도 다시 나눔")

    def handle(self, *args, **options):
        api_key = settings.LLM_API_KEY
        if not api_key:
            raise CommandError("LLM_API_KEY가 .env에 없습니다.")

        client = anthropic.Anthropic(api_key=api_key)
        group_text = build_group_text()
        group_map = build_group_map()

        counts = {
            "done": 0,
            "skipped": 0,
            "edited": 0,
            "empty": 0,
            "failed": 0,
            "rows": 0,
        }
        recipes = Recipe.objects.filter(source=Recipe.Source.PUBLIC).order_by("recipe_id")
        for recipe in recipes:
            called = counts["done"] + counts["failed"]
            if options["limit"] is not None and called >= options["limit"]:
                break

            # 사람이 고친 행이 있는 레시피는 건드리지 않음
            llm = RecipeIngredient.MatchSource.LLM
            if recipe.ingredients.exclude(match_source=llm).exists():
                counts["edited"] += 1
                continue

            # 이미 나눈 레시피는 건너뜀 (LLM 답이 실행마다 조금씩 달라 검수 결과를 지키기 위함)
            if not options["force"] and recipe.ingredients.exists():
                counts["skipped"] += 1
                continue

            parts_text = (recipe.raw_payload or {}).get("RCP_PARTS_DTLS") or ""
            if not parts_text.strip():
                counts["empty"] += 1
                continue

            try:
                rows = split_recipe_text(client, group_text, recipe.recipe_name, parts_text)
            except (RecipeSplitError, anthropic.APIError) as error:
                # 한 건이 실패해도 나머지는 계속 진행 (다시 실행하면 실패한 건만 재시도됨)
                counts["failed"] += 1
                self.stderr.write(f"{recipe.recipe_id} {recipe.recipe_name}: {error}")
                continue

            counts["rows"] += save_recipe_ingredients(recipe, rows, group_map)
            counts["done"] += 1
            if counts["done"] % PROGRESS_EVERY == 0:
                self.stdout.write(f"... {counts['done']}건 처리")

        self.stdout.write(self.style.SUCCESS(self.summary(counts)))

    # 실행 결과 요약 (기능 명세 ADM-02)
    def summary(self, counts):
        return (
            f"재료 분리 {counts['done']}건 (재료 {counts['rows']}줄), "
            f"건너뜀 {counts['skipped']}건, 관리자 수정 보존 {counts['edited']}건, "
            f"원문 없음 {counts['empty']}건, 실패 {counts['failed']}건"
        )
