from django.contrib import admin

from .models import Consoles, Games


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