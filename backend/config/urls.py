from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from common.views import health, image_upload

urlpatterns = [
    path("admin/", admin.site.urls),
    # API v1
    path("api/v1/health/", health),
    path("api/v1/uploads/images/", image_upload, name="image_upload"),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("inventory.urls")),
    path("api/v1/", include("ingredients.urls")),
    path("api/v1/", include("recipes.urls")),
    path("api/v1/", include("captures.urls")),
    path("api/v1/", include("community.urls")),
    path("api/v1/", include("chat.urls")),
    path("api/v1/", include("notifications.urls")),
    path("api/v1/", include("scores.urls")),
    path("api/v1/", include("shopping.urls")),
]

# 개발 서버에서 업로드 파일 보여 주기 (DEBUG일 때만, 배포는 웹 서버·외부 저장소가 맡음)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
