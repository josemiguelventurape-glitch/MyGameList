"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from paginas import views

# Rotas do sistema de amigos (namespace "amigos", prefixo /amigos/)
amigos_urls = [
    path("", views.amigos_home, name="home"),
    path("adicionar/", views.adicionar_por_codigo, name="adicionar_por_codigo"),
    path("foto/<str:username>/", views.foto_perfil, name="foto"),
    path("perfil/editar/", views.editar_perfil, name="editar_perfil"),
    path("perfil/<str:username>/", views.perfil, name="perfil"),
    path("perfil/<str:username>/lista/", views.lista_do_amigo, name="lista_do_amigo"),
    path("solicitar/<str:username>/", views.enviar_solicitacao, name="solicitar"),
    path("responder/<int:pk>/", views.responder_solicitacao, name="responder"),
    path("remover/<str:username>/", views.remover, name="remover"),
]

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.Start, name="Start"),
    path('Games/', views.Game, name="Games"),
    path('New_Console/', views.New_Console, name="New_Console"),
    path('Delete_Console/<int:id>/', views.Delete_Console, name="Delete_Console"),
    path('Reorder_Consoles/', views.Reorder_Consoles, name="Reorder_Consoles"),
    path('New_Game/', views.New_Game, name="New_Game"),
    path('Detail_Game/<int:id>/', views.Detail_Game, name="Detail_Game"),
    path('Edit_Game/<int:id>/', views.Edit_Game, name="Edit_Game"),
    path('Delete_Game/<int:id>/', views.Delete_Game, name="Delete_Game"),

    # login, logout e cadastro de usuários
    path('Login/', auth_views.LoginView.as_view(template_name="09_Login.html"), name="Login"),
    path('Logout/', auth_views.LogoutView.as_view(), name="Logout"),
    path('Register/', views.Register, name="Register"),

    # amigos e perfil
    path("amigos/", include((amigos_urls, "amigos"))),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
