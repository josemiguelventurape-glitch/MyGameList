from django.contrib import admin

from .models import Consoles, Games, Amizade, Perfil


@admin.register(Consoles)
class ConsolesAdmin(admin.ModelAdmin):
    list_display = ("nome", "usuario", "ordem")
    list_editable = ("ordem",)  # edita a ordem direto na lista
    list_filter = ("usuario",)
    ordering = ("usuario", "ordem", "id")


@admin.register(Games)
class GamesAdmin(admin.ModelAdmin):
    list_display = ("titulo", "usuario", "console", "status", "regiao", "data_zerado")
    list_filter = ("usuario", "status", "console", "regiao")
    search_fields = ("titulo",)


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "codigo", "criado_em")
    search_fields = ("usuario__username", "codigo")


@admin.register(Amizade)
class AmizadeAdmin(admin.ModelAdmin):
    list_display = ("de_usuario", "para_usuario", "status", "criado_em")
    list_filter = ("status",)
