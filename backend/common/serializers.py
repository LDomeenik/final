"""
공통 API의 입력 검증입니다.
"""

from rest_framework import serializers

from .uploads import MAX_IMAGE_MB


# 이미지 업로드 요청의 용도 (이미지 자체는 uploads.save_image에서 확인)
class ImageUploadSerializer(serializers.Serializer):
    purpose = serializers.ChoiceField(choices=list(MAX_IMAGE_MB))
