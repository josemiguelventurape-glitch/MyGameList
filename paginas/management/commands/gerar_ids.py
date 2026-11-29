from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from paginas.models import Perfil


class Command(BaseCommand):
    help = "Cria o perfil de quem ainda não tem e dá um ID a todo perfil sem ID."

    def handle(self, *args, **options):
        criados = 0
        for usuario in get_user_model().objects.filter(perfil__isnull=True):
            Perfil.objects.create(usuario=usuario)  # o save() gera o ID
            criados += 1

        preenchidos = 0
        for perfil in Perfil.objects.filter(codigo__isnull=True):
            perfil.save()  # o save() gera o ID
            preenchidos += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Perfis criados: {criados} | IDs gerados para perfis antigos: {preenchidos}"
            )
        )
