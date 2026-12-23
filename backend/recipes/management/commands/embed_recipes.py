from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from recipes.models import Recipe
from recipes.services import (
    EMBEDDING_MODEL,
    EmbeddingError,
    build_embedding_text,
    embed_text_with_retry,
    get_text_hash,
)

# 진행 상황을 찍는 간격
PROGRESS_EVERY = 50


class Command(BaseCommand):
    help = "공공 레시피를 임베딩해 저장합니다. 글이나 모델이 바뀐 레시피만 다시 임베딩합니다."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, help="임베딩할 레시피 수 (시범 실행용)")

    def handle(self, *args, **options):
        if not settings.EMBEDDING_API_KEY or not settings.EMBEDDING_BASE_URL:
            raise CommandError("EMBEDDING_API_KEY 또는 EMBEDDING_BASE_URL이 .env에 없습니다.")

        done = 0
        skipped = 0
        recipes = Recipe.objects.filter(source=Recipe.Source.PUBLIC).order_by("recipe_id")
        for recipe in recipes.prefetch_related("ingredients"):
            if options["limit"] is not None and done >= options["limit"]:
                break

            text = build_embedding_text(recipe)
            text_hash = get_text_hash(text)
            same_text = recipe.embedding_text_hash == text_hash
            if same_text and recipe.embedding_model == EMBEDDING_MODEL:
                skipped += 1
                continue

            try:
                recipe.embedding = embed_text_with_retry(text)
            except EmbeddingError as error:
                # 한 건씩 저장해 둬서 다시 실행하면 남은 레시피부터 이어짐
                raise CommandError(
                    f"{recipe.recipe_id} {recipe.recipe_name}에서 중단 (저장 {done}건): {error}"
                ) from error

            recipe.embedding_model = EMBEDDING_MODEL
            recipe.embedding_text_hash = text_hash
            # 레시피 내용은 그대로라 updated_at은 바꾸지 않음
            recipe.save(update_fields=["embedding", "embedding_model", "embedding_text_hash"])
            done += 1
            if done % PROGRESS_EVERY == 0:
                self.stdout.write(f"... {done}건 처리")

        total = Recipe.objects.filter(source=Recipe.Source.PUBLIC).count()
        embedded = Recipe.objects.filter(
            source=Recipe.Source.PUBLIC, embedding__isnull=False
        ).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"임베딩 {done}건, 건너뜀 {skipped}건\n"
                f"공공 레시피 {total}건 중 임베딩 있음 {embedded}건"
            )
        )
