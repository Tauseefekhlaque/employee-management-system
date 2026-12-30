from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from employees import views as employee_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(
        template_name="registration/login.html",
        redirect_authenticated_user=True,
    ), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/register/", employee_views.register, name="register"),
    path("api/", include("employees.api_urls")),
    path("", include("employees.urls")),
]
