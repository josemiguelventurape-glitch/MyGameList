from collections import Counter
import json

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Case, Count, IntegerField, Q, When
from django.db.models.functions import ExtractYear
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import ConsolesForm, GamesForm, RegisterForm
from .models import Consoles, Games

# Ordem de exibição dos grupos na listagem
ORDEM_EXIBICAO = [
    Games.Status.EM_ANDAMENTO,
    Games.Status.ZERADO,
    Games.Status.DROPADO,
    Games.Status.LISTA_DESEJO,
]


def Start(request):
    # Visitante deslogado não vê estatísticas
    if not request.user.is_authenticated:
        return render(request, "01_Start.html")

    meus_jogos = Games.objects.filter(usuario=request.user)
    zerados = meus_jogos.filter(status=Games.Status.ZERADO)

    # Zerados com data informada
    com_data = zerados.filter(data_zerado__isnull=False)

    # Zerados por ano em que foram zerados
    por_ano = list(
        com_data.annotate(ano_zerado=ExtractYear("data_zerado"))
        .values("ano_zerado")
        .annotate(total=Count("id"))
        .order_by("ano_zerado")
    )
    # Zerados sem data informada (aparecem como 20XX)
    sem_data = zerados.filter(data_zerado__isnull=True).count()

    # Recorde: dia em que mais jogos foram zerados
    recorde = (
        com_data.values("data_zerado")
        .annotate(total=Count("id"))
        .order_by("-total", "data_zerado")
        .first()
    )

    # Zerados por console, incluindo os que estão com 0
    por_console = Consoles.objects.filter(usuario=request.user).annotate(
        total=Count("games", filter=Q(games__status=Games.Status.ZERADO))
    ).order_by("ordem", "id")
    sem_console = zerados.filter(console__isnull=True).count()

    dados = {
        "total_zerados": zerados.count(),
        "total_jogos": meus_jogos.count(),
        "por_ano": por_ano,
        "sem_data": sem_data,
        "recorde": recorde,
        "por_console": por_console,
        "sem_console": sem_console,
        "total_100": meus_jogos.filter(cem_porcento=True).count(),
        "total_platinados": meus_jogos.filter(platinado=True).count(),
    }
    return render(request, "01_Start.html", dados)


@login_required
def Game(request):
    console_selecionado = request.GET.get("console", "")
    status_selecionado = request.GET.get("status", "")
    busca = request.GET.get("q", "").strip()

    # Ordem de cadastro (por id) dentro de cada status, com uma única query
    contador = Counter()
    ordem_cadastro = {}
    for jogo_id, status in (
        Games.objects.filter(usuario=request.user)
        .order_by("id")
        .values_list("id", "status")
    ):
        contador[status] += 1
        ordem_cadastro[jogo_id] = contador[status]

    # Ordena pelos grupos definidos em ORDEM_EXIBICAO e depois por título
    prioridade = Case(
        *[When(status=s, then=i) for i, s in enumerate(ORDEM_EXIBICAO)],
        default=len(ORDEM_EXIBICAO),
        output_field=IntegerField(),
    )
    jogos_qs = (
        Games.objects.filter(usuario=request.user)
        .select_related("console")
        .annotate(prioridade=prioridade)
        .order_by("prioridade", "titulo")
    )

    if console_selecionado.isdigit():
        jogos_qs = jogos_qs.filter(console_id=console_selecionado)
    if status_selecionado in Games.Status.values:
        jogos_qs = jogos_qs.filter(status=status_selecionado)
    if busca:
        jogos_qs = jogos_qs.filter(titulo__icontains=busca)

    jogos = list(jogos_qs)
    for jogo in jogos:
        jogo.ordem_status = ordem_cadastro.get(jogo.id)

    totais = Counter(j.status for j in jogos)

    dados = {
        "games": jogos,
        "consoles": Consoles.objects.filter(usuario=request.user).order_by("ordem", "id"),
        "console_selecionado": console_selecionado,
        "status_selecionado": status_selecionado,
        "busca": busca,
        "status_choices": Games.Status.choices,
        "total": len(jogos),
        "total_zerados": totais[Games.Status.ZERADO],
        "total_dropados": totais[Games.Status.DROPADO],
        "total_em_andamento": totais[Games.Status.EM_ANDAMENTO],
        "total_lista_desejo": totais[Games.Status.LISTA_DESEJO],
    }
    return render(request, "03_Games.html", dados)


@login_required
def New_Console(request):
    if request.method == "POST":
        form = ConsolesForm(request.POST)
        if form.is_valid():
            console = form.save(commit=False)
            console.usuario = request.user
            console.save()
            return redirect("New_Console")
    else:
        form = ConsolesForm()
    return render(request, "04_New_Console.html", {"form": form})


@login_required
def New_Game(request):
    if request.method == "POST":
        form = GamesForm(request.POST, user=request.user)
        if form.is_valid():
            jogo = form.save(commit=False)
            jogo.usuario = request.user
            jogo.save()
            return redirect("Games")
    else:
        form = GamesForm(user=request.user)
    return render(request, "05_New_Game.html", {"form": form})


@login_required
def Detail_Game(request, id):
    game = get_object_or_404(Games, id=id, usuario=request.user)
    return render(request, "06_Detail_Game.html", {"game": game})


@login_required
def Edit_Game(request, id):
    game = get_object_or_404(Games, id=id, usuario=request.user)
    if request.method == "POST":
        form = GamesForm(request.POST, instance=game, user=request.user)
        if form.is_valid():
            form.save()
            return redirect("Games")
    else:
        form = GamesForm(instance=game, user=request.user)
    return render(request, "07_Edit_Game.html", {"form": form, "game": game})


@login_required
def Delete_Game(request, id):
    game = get_object_or_404(Games, id=id, usuario=request.user)
    if request.method == "POST":
        game.delete()
        return redirect("Games")
    return render(request, "08_Delete_Game.html", {"game": game})


def Register(request):
    if request.user.is_authenticated:
        return redirect("Games")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("Games")
    else:
        form = RegisterForm()
    return render(request, "10_Register.html", {"form": form})


@login_required
@require_POST
def Salvar_Ordem_Consoles(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "erro": "JSON inválido"}, status=400)

    ordem_nomes = payload.get("ordem")
    if not isinstance(ordem_nomes, list):
        return JsonResponse({"ok": False, "erro": "Lista 'ordem' obrigatória"}, status=400)

    consoles_usuario = {
        c.nome: c for c in Consoles.objects.filter(usuario=request.user)
    }

    atualizados = []
    for idx, nome in enumerate(ordem_nomes):
        console = consoles_usuario.get(nome)
        if console and console.ordem != idx:
            console.ordem = idx
            atualizados.append(console)

    if atualizados:
        Consoles.objects.bulk_update(atualizados, ["ordem"])

    return JsonResponse({"ok": True})


@login_required
def Perfil(request):
    consoles = Consoles.objects.filter(usuario=request.user).order_by("ordem", "id")
    meus_jogos = Games.objects.filter(usuario=request.user)

    dados = {
        "consoles": consoles,
        "total_consoles": consoles.count(),
        "total_jogos": meus_jogos.count(),
        "total_zerados": meus_jogos.filter(status=Games.Status.ZERADO).count(),
    }
    return render(request, "11_Perfil.html", dados)