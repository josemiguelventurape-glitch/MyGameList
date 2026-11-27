from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Consoles, Games


class ConsolesForm(forms.ModelForm):
    class Meta:
        model = Consoles
        fields = ["nome", "ordem"]


class GamesForm(forms.ModelForm):
    # Radio: só uma região pode ser marcada. Declarado aqui para não
    # aparecer a opção em branco "---------" que o Django cria por padrão.
    regiao = forms.ChoiceField(
        label="Região",
        choices=Games.Regiao.choices,
        widget=forms.RadioSelect,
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
            "cem_porcento",
            "platinado",
        ]
        widgets = {
            "data_zerado": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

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