from django.conf import settings
from django.db import models


class Consoles(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="consoles",
        verbose_name="Usuário",
    )
    nome = models.CharField("Nome", max_length=100)
    ordem = models.PositiveIntegerField(
        "Ordem",
        default=0,
        help_text="Posição na lista de estatísticas. Menor número aparece primeiro.",
    )

    def __str__(self):
        return self.nome


class Games(models.Model):
    class Status(models.TextChoices):
        ZERADO = "zerado", "Zerados"
        DROPADO = "dropado", "Dropados"
        EM_ANDAMENTO = "em_andamento", "Em andamento"
        LISTA_DESEJO = "lista_desejo", "Lista de desejo"

    class Regiao(models.TextChoices):
        AMERICANA = "americana", "Americana"
        EUROPEIA = "europeia", "Europeia"
        JAPONESA = "japonesa", "Japonesa"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="jogos",
        verbose_name="Usuário",
    )
    titulo = models.CharField("Título", max_length=100)
    ano = models.IntegerField("Ano")
    estudio = models.CharField("Estúdio", max_length=100)
    genero = models.CharField("Gênero", max_length=100)
    status = models.CharField(
        "Status",
        max_length=20,
        choices=Status.choices,
        default=Status.EM_ANDAMENTO,
    )
    capa = models.URLField("Link da capa", max_length=500, blank=True)
    console = models.ForeignKey(
        Consoles,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Console",
    )
    regiao = models.CharField(
        "Região",
        max_length=10,
        choices=Regiao.choices,
        blank=True,
        default="",
    )
    cem_porcento = models.BooleanField("100% zerado", default=False)
    platinado = models.BooleanField("Platinado", default=False)
    data_zerado = models.DateField("Data em que zerou", null=True, blank=True)

    def __str__(self):
        return self.titulo