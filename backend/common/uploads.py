"""
이미지 업로드 공통 로직입니다. (API 명세 0.6)
게시글·프로필·레시피 단계·채팅 사진은 먼저 업로드하고, 작성 API에는 받은 image_path만 보냅니다.
"""

import re
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from .exceptions import InvalidFile

# 용도별 최대 용량 (MB)
MAX_IMAGE_MB = {
    "post": 10,
    "profile": 5,
    "recipe_step": 10,
    "chat": 10,
}


# 파일 앞부분(매직 넘버)으로 형식 확인 → 확장자 (지원하지 않는 형식이면 None)
def get_image_extension(data):
    """
    파일 이름이나 Content-Type은 바꿔 보낼 수 있어서 내용으로 확인합니다.
    """

    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


# 이미지 확인 후 저장 (POST /uploads/images/)
def save_image(user, upload, purpose):
    """
    - user: 올린 사용자
    - upload: 업로드 파일 (request.FILES["image"]), 없으면 None
    - purpose: 용도 (post / profile / recipe_step / chat)
    - 반환: 저장한 경로 (예: uploads/post/3/0f3a….png)
    - 형식·용량이 맞지 않으면 InvalidFile (400 invalid_file)
    """

    if upload is None:
        raise InvalidFile("이미지를 골라 주세요.")

    # 용량은 읽기 전에 확인 (큰 파일을 메모리에 올리지 않게)
    max_mb = MAX_IMAGE_MB[purpose]
    if upload.size > max_mb * 1024 * 1024:
        raise InvalidFile(f"{max_mb}MB 이하의 이미지만 올릴 수 있어요.")

    data = upload.read()
    extension = get_image_extension(data)
    if extension is None:
        raise InvalidFile("jpg, png, webp 이미지만 올릴 수 있어요.")

    # 경로에 사용자 번호를 넣어, 작성 API에서 본인이 올린 이미지인지 확인할 수 있게 함
    path = f"uploads/{purpose}/{user.id}/{uuid.uuid4().hex}{extension}"
    return default_storage.save(path, ContentFile(data))


# 작성 API에 온 경로가 본인이 그 용도로 올린 이미지인지 확인
def is_own_image(user, path, purpose):
    """
    다른 사람의 이미지나 캡처 원본(captures/…) 경로를 보내 글에 붙이는 것을 막습니다.

    - 반환: 본인이 올렸고 파일이 있으면 True
    """

    pattern = rf"uploads/{purpose}/{user.id}/[0-9a-f]{{32}}\.(jpg|png|webp)"
    if re.fullmatch(pattern, path) is None:
        return False
    return default_storage.exists(path)


# 저장 경로 → 화면에서 쓰는 전체 주소 (경로가 비어 있으면 None)
def get_image_url(path, request=None):
    """
    개발 서버 주소가 프론트와 달라서 전체 주소로 바꿉니다.
    """

    if not path:
        return None
    url = default_storage.url(path)
    if request is None:
        return url
    return request.build_absolute_uri(url)
