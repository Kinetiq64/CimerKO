from django.contrib import admin
from django.urls import path
from django.views.debug import default_urlconf

urlpatterns = [
    path('admin/', admin.site.urls),
    # Djangova privzeta stran "The install worked successfully!" (sicer vidna samo z DEBUG=1).
    path('api/', default_urlconf),
]
