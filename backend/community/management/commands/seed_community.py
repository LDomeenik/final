"""
커뮤니티 예시 데이터(COM-01)를 넣는 관리 명령입니다.
seed_reference와 loaddata recipes 다음에 실행합니다. (글에 연결된 레시피가 있어야 함)
"""

from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from community.models import PostImage, ShareDetail
from scores.management.commands.seed_ranking import DEFAULT_REGION_CODE
from scores.management.commands.seed_ranking import Command as RankingCommand

# 저장소에 있는 예시 사진과, 업로드 폴더(media)에서 쓰는 위치 (fixture의 image_path와 같아야 함)
# 사진 출처와 라이선스: fixtures/IMAGE_CREDITS.md
IMAGE_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "images"
MEDIA_DIR = "uploads/post/seed"


class Command(BaseCommand):
    """
    fixture(community.json)를 넣고 예시 사진을 media로 복사합니다.
    media 폴더는 git에 없어서 loaddata만으로는 사진이 보이지 않기 때문입니다.

    - 여러 번 실행해도 중복되지 않음 (예시 글은 8001~9010번이라 직접 쓴 글을 덮어쓰지 않음)
    - 나눔 글은 내 지역 글이 먼저 보이므로, --email을 주면 그 계정의 활동 지역으로 맞춤
    - 예시 사용자는 비밀번호가 없어 로그인할 수 없음
    """

    help = "커뮤니티 예시 데이터(사용자·자랑 글·레시피 공유 글·나눔 글·댓글·좋아요)를 넣습니다."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email", help="나눔 글을 이 계정의 활동 지역으로 맞춤 (없으면 대전광역시 유성구)"
        )

    def handle(self, *args, **options):
        region = RankingCommand().get_region(options["email"])
        with transaction.atomic():
            # 사진 수나 순서가 바뀌면 예전 행이 남거나 겹치므로 예시 사진 행만 먼저 지움
            PostImage.objects.filter(image_path__startswith=f"{MEDIA_DIR}/").delete()
            call_command("loaddata", "community", verbosity=0)
            # 직접 쓴 나눔 글은 그대로 두고, 예시 글(8001~8999번) 중 기본 지역의 글만 옮김
            ShareDetail.objects.filter(
                post__post_id__range=(8001, 8999), region_id=DEFAULT_REGION_CODE
            ).update(region=region)

        copied = 0
        for source in sorted(IMAGE_DIR.iterdir()):
            path = f"{MEDIA_DIR}/{source.name}"
            # 같은 이름이 있으면 새 이름으로 저장되므로 먼저 지움 (사진을 바꿨을 때도 반영)
            default_storage.delete(path)
            default_storage.save(path, ContentFile(source.read_bytes()))
            copied += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"커뮤니티 예시 데이터를 넣었습니다. "
                f"(나눔 지역 {region.sido_name} {region.sigungu_name}, 사진 {copied}장)"
            )
        )
