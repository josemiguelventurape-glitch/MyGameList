"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
1. Add an import:  from my_app import views
2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
1. Add an import:  from other_app.views import Home
2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
1. Import the include() function: from django.urls import include, path
2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from paginas import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.Start, name="Start"),
    path('Games/', views.Game, name="Games"),
    path('New_Console/', views.New_Console, name="New_Console"),
    path('New_Game/', views.New_Game, name="New_Game"),
    path('Detail_Game/<int:id>/', views.Detail_Game, name="Detail_Game"),
    path('Edit_Game/<int:id>/', views.Edit_Game, name="Edit_Game"),
    path('Delete_Game/<int:id>/', views.Delete_Game, name="Delete_Game"),

    # ordem dos consoles e perfil do usuário
    path('api/consoles/ordem/', views.Salvar_Ordem_Consoles, name="Salvar_Ordem_Consoles"),
    path('Perfil/', views.Perfil, name="Perfil"),

    # login, logout e cadastro de usuários
    path('Login/', auth_views.LoginView.as_view(template_name="09_Login.html"), name="Login"),
    path('Logout/', auth_views.LogoutView.as_view(), name="Logout"),
    path('Register/', views.Register, name="Register"),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)