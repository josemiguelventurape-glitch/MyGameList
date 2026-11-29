import secrets

from django.conf import settings
from django.db import models
from django.db.models import Max, F, Q
from django.db.models.functions import Lower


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

    class Meta:
        ordering = ["ordem", "id"]
        constraints = [
            # O banco também impede nome repetido (sem diferenciar maiúsculas)
            # dentro da lista de um mesmo usuário.
            models.UniqueConstraint(
                Lower("nome"), "usuario", name="unique_console_nome_por_usuario"
            ),
        ]

    def save(self, *args, **kwargs):
        # Console novo entra no fim da lista do usuário
        if self._state.adding and not self.ordem:
            ultimo = Consoles.objects.filter(usuario=self.usuario).aggregate(
                m=Max("ordem")
            )["m"]
            self.ordem = (ultimo or 0) + 1
        super().save(*args, **kwargs)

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
        OUTRA = "outra", "Outra"

    # Imagem da bandeira de cada região (arquivos em static/flags/).
    # "Outra" usa a bandeira da Terra; o nome digitado fica em regiao_outra.
    BANDEIRAS = {
        "americana": "flags/us.png",
        "europeia": "flags/eu.png",
        "japonesa": "flags/jp.png",
        "outra": "flags/outra.png",
    }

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
    regiao_outra = models.CharField(
        "Qual região?", max_length=50, blank=True, default=""
    )
    cem_porcento = models.BooleanField("100% zerado", default=False)
    platinado = models.BooleanField("Platinado", default=False)
    data_zerado = models.DateField("Data em que zerou", null=True, blank=True)

    @property
    def bandeira(self):
        """Caminho static da imagem da bandeira ('' se não houver região)."""
        return self.BANDEIRAS.get(self.regiao, "")

    def __str__(self):
        return self.titulo


# Sem letras/números que se confundem (O/0, I/1)
CODIGO_ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODIGO_TAMANHO = 6


def gerar_codigo():
    """Gera um ID curto que ainda não pertence a nenhum perfil."""
    while True:
        codigo = "".join(
            secrets.choice(CODIGO_ALFABETO) for _ in range(CODIGO_TAMANHO)
        )
        if not Perfil.objects.filter(codigo=codigo).exists():
            return codigo


class Perfil(models.Model):
    """Dados públicos do usuário (a conta em si continua sendo o User do Django)."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil"
    )
    codigo = models.CharField(
        "ID", max_length=8, unique=True, null=True, blank=True, editable=False
    )
    bio = models.TextField("Sobre mim", max_length=300, blank=True)
    # Foto já redimensionada (JPEG 256x256), guardada no banco para não
    # depender de disco de hospedagem. foto_em serve para saber se há foto
    # (sem carregar os bytes) e para renovar o cache do navegador.
    foto = models.BinaryField("Foto", null=True, blank=True, editable=False)
    foto_em = models.DateTimeField(null=True, blank=True, editable=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = gerar_codigo()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Perfil de {self.usuario}"


class AmizadeQuerySet(models.QuerySet):
    def entre(self, a, b):
        """Amizade/solicitação entre dois usuários, em qualquer direção."""
        return self.filter(
            Q(de_usuario=a, para_usuario=b) | Q(de_usuario=b, para_usuario=a)
        )

    def sao_amigos(self, a, b):
        return self.entre(a, b).filter(status=Amizade.Status.ACEITA).exists()

    def amigos_de(self, usuario):
        """Retorna um queryset de usuários que são amigos de `usuario`."""
        from django.contrib.auth import get_user_model

        aceitas = self.filter(status=Amizade.Status.ACEITA)
        ids_a = aceitas.filter(de_usuario=usuario).values("para_usuario_id")
        ids_b = aceitas.filter(para_usuario=usuario).values("de_usuario_id")
        return get_user_model().objects.filter(
            Q(pk__in=ids_a) | Q(pk__in=ids_b)
        ).order_by("username")


class Amizade(models.Model):
    class Status(models.TextChoices):
        PENDENTE = "P", "Pendente"
        ACEITA = "A", "Aceita"

    de_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="solicitacoes_enviadas",
    )
    para_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="solicitacoes_recebidas",
    )
    status = models.CharField(
        max_length=1, choices=Status.choices, default=Status.PENDENTE
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    respondido_em = models.DateTimeField(null=True, blank=True)

    objects = AmizadeQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["de_usuario", "para_usuario"], name="amizade_unica"
            ),
            models.CheckConstraint(
                condition=~Q(de_usuario=F("para_usuario")),
                name="amizade_sem_autoamizade",
            ),
        ]

    def __str__(self):
        return f"{self.de_usuario} -> {self.para_usuario} ({self.get_status_display()})"
