"""
확정 후 7일 지난 캡처 원본 이미지를 지웁니다. (BAT-04, 매일 00:10 실행 예정)

실행:
    python manage.py purge_capture_images
"""

from django.core.management.base import BaseCommand

from captures.services import purge_capture_images


class Command(BaseCommand):
    help = "확정 후 7일 지난 캡처 원본 이미지를 지웁니다."

    def handle(self, *args, **options):
        purged = purge_capture_images()
        self.stdout.write(self.style.SUCCESS(f"캡처 원본 {purged}개를 지웠어요."))
