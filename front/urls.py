from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'front'

urlpatterns = [
    path('', views.partidos_list, name='partidos_list'),
    path('partidos/nuevo/', views.partido_create, name='partido_create'),
    path('registro/', views.registro, name='registro'),
    path('login/', auth_views.LoginView.as_view(
        template_name='front/login.html',
        redirect_authenticated_user=True,
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
]
