from io import BytesIO

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.templatetags.static import static
from django.utils import timezone
from django.utils.html import format_html
from PIL import Image, ImageOps

from .models import Consoles, Games, Perfil


class ConsolesForm(forms.ModelForm):
    class Meta:
        model = Consoles
        # "ordem" saiu do formulário: agora é definida automaticamente
        # (novo console vai pro fim) e alterada arrastando na lista.
        fields = ["nome"]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_nome(self):
        # "  Super   Nintendo " -> "Super Nintendo"
        nome = " ".join(self.cleaned_data["nome"].split())

        # Compara ignorando maiúsculas/minúsculas, só entre os consoles
        # do próprio usuário (cada usuário tem a sua lista).
        existentes = Consoles.objects.filter(usuario=self.user, nome__iexact=nome)
        if self.instance.pk:
            existentes = existentes.exclude(pk=self.instance.pk)
        if existentes.exists():
            raise forms.ValidationError(f'O console "{nome}" já está cadastrado.')
        return nome


NOMES_REGIAO = dict(Games.Regiao.choices)


def opcoes_regiao():
    """Cada opção do radio mostra a imagem da bandeira da região."""
    opcoes = []
    for valor, nome in Games.Regiao.choices:
        arquivo = Games.BANDEIRAS.get(valor)
        if arquivo:
            rotulo = format_html(
                '<img src="{}" alt="{}" style="height:20px;width:auto;'
                'vertical-align:middle;border:1px solid rgba(255,255,255,.35);'
                'border-radius:2px">',
                static(arquivo),
                nome,
            )
        else:
            rotulo = nome
        opcoes.append((valor, rotulo))
    return opcoes


class RegiaoRadio(forms.RadioSelect):
    """Radio que mostra só a bandeira; o nome por extenso fica no title/aria-label."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(
            name, value, label, selected, index, subindex=subindex, attrs=attrs
        )
        nome = NOMES_REGIAO.get(value)
        if nome:
            option["attrs"]["title"] = nome
            option["attrs"]["aria-label"] = nome
        return option


class GamesForm(forms.ModelForm):
    # Radio: só uma região pode ser marcada. Declarado aqui para não
    # aparecer a opção em branco "---------" que o Django cria por padrão.
    # O texto de cada opção é a imagem da bandeira (Games.BANDEIRAS).
    regiao = forms.ChoiceField(
        label="Região",
        choices=opcoes_regiao,  # função: só roda quando o form é exibido
        widget=RegiaoRadio,
        required=False,
    )

    class Meta:
        model = Games
        fields = [
            "titulo",
            "ano",
            "estudio",
            "genero",
            "status",
            "data_zerado",
            "console",
            "capa",
            "regiao",
            "regiao_outra",
            "cem_porcento",
            "platinado",
        ]
        widgets = {
            "data_zerado": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "regiao_outra": forms.TextInput(attrs={"placeholder": "Ex.: Coreana"}),
        }

    def clean(self):
        dados = super().clean()
        if dados.get("regiao") == Games.Regiao.OUTRA:
            outra = " ".join((dados.get("regiao_outra") or "").split())
            if not outra:
                self.add_error("regiao_outra", "Escreva qual é a região.")
            dados["regiao_outra"] = outra
        else:
            # Outra região só vale quando "Outra" está marcado
            dados["regiao_outra"] = ""
        return dados

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["console"].empty_label = "- Select an option -"
        # Só mostra os consoles do próprio usuário
        if user is not None:
            self.fields["console"].queryset = Consoles.objects.filter(
                usuario=user
            ).order_by("ordem", "id")


class RegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuário"
        self.fields["password1"].label = "Senha"
        self.fields["password2"].label = "Confirmar senha"


LADO_FOTO = 256                    # a foto vira um quadrado 256x256
LIMITE_FOTO = 5 * 1024 * 1024      # tamanho máximo do upload: 5 MB


def preparar_foto(arquivo):
    """Corta no centro, redimensiona e devolve os bytes de um JPEG pequeno."""
    arquivo.seek(0)
    img = ImageOps.exif_transpose(Image.open(arquivo))
    # PNG/GIF com transparência: coloca sobre fundo branco
    img = img.convert("RGBA")
    fundo = Image.new("RGB", img.size, (255, 255, 255))
    fundo.paste(img, mask=img.split()[3])
    fundo = ImageOps.fit(fundo, (LADO_FOTO, LADO_FOTO), Image.LANCZOS)
    saida = BytesIO()
    fundo.save(saida, format="JPEG", quality=85, optimize=True)
    return saida.getvalue()


class PerfilForm(forms.ModelForm):
    nova_foto = forms.ImageField(
        label="Foto de perfil",
        required=False,
        widget=forms.FileInput(attrs={"accept": "image/*"}),
    )
    remover_foto = forms.BooleanField(label="Remover foto atual", required=False)

    class Meta:
        model = Perfil
        fields = ["bio"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 4})}

    def clean_nova_foto(self):
        foto = self.cleaned_data.get("nova_foto")
        if foto and foto.size > LIMITE_FOTO:
            raise forms.ValidationError("A imagem deve ter no máximo 5 MB.")
        return foto

    def save(self, commit=True):
        perfil = super().save(commit=False)
        nova = self.cleaned_data.get("nova_foto")
        if nova:
            perfil.foto = preparar_foto(nova)
            perfil.foto_em = timezone.now()
        elif self.cleaned_data.get("remover_foto"):
            perfil.foto = None
            perfil.foto_em = None
        if commit:
            perfil.save()
        return perfil
