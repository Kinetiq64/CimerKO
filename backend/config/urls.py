from django.contrib import admin
from django.urls import include, path
from django.views.debug import default_urlconf

from chores.views import chores_dev_preview

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/chores/', include('chores.urls')),
    path('preview/opravila/', chores_dev_preview, name='chores-dev-preview'),
    # Djangova privzeta stran "The install worked successfully!" (sicer vidna samo z DEBUG=1).
    path('api/', default_urlconf),
]
