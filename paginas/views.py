import json
from collections import Counter

from django.contrib import messages
from django.contrib.auth import login, get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Case, Count, IntegerField, Q, When
from django.db.models.functions import ExtractYear
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone

from .forms import ConsolesForm, GamesForm, RegisterForm, PerfilForm
from .models import Consoles, Games, Amizade, Perfil
from .jogos import jogos_do_dono

User = get_user_model()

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
    # O form recebe o usuário para barrar nome repetido só na lista dele
    if request.method == "POST":
        form = ConsolesForm(request.POST, user=request.user)
        if form.is_valid():
            console = form.save(commit=False)
            console.usuario = request.user
            console.save()
            return redirect("New_Console")
    else:
        form = ConsolesForm(user=request.user)

    consoles = (
        Consoles.objects.filter(usuario=request.user)
        # "jogos" = quantos jogos usam o console (aparece na confirmação de exclusão)
        .annotate(jogos=Count("games"))
        .order_by("ordem", "id")
    )
    return render(request, "04_New_Console.html", {"form": form, "consoles": consoles})


@login_required
@require_POST
def Delete_Console(request, id):
    # Filtra por usuario: ninguém exclui console de outra pessoa.
    # Os jogos do console ficam sem console (on_delete=SET_NULL).
    console = get_object_or_404(Consoles, id=id, usuario=request.user)
    console.delete()
    return redirect("New_Console")


@login_required
@require_POST
def Reorder_Consoles(request):
    try:
        ids = [int(i) for i in json.loads(request.body)["order"]]
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ok": False}, status=400)

    with transaction.atomic():
        for posicao, console_id in enumerate(ids, start=1):
            Consoles.objects.filter(id=console_id, usuario=request.user).update(
                ordem=posicao
            )
    return JsonResponse({"ok": True})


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
            user = form.save()  # o signal cria o Perfil (e o ID) automaticamente
            login(request, user)
            return redirect("Games")
    else:
        form = RegisterForm()
    return render(request, "10_Register.html", {"form": form})


# ======================= AMIGOS E PERFIL =======================


@login_required
def amigos_home(request):
    eu = request.user
    meu_perfil, _ = Perfil.objects.get_or_create(usuario=eu)
    q = request.GET.get("q", "").strip()
    resultados = []
    if q:
        # Procura por nome de usuário OU pelo ID do perfil (aceita "#k7p2qx")
        codigo = q.lstrip("#").upper()
        resultados = (
            User.objects.filter(Q(username__icontains=q) | Q(perfil__codigo=codigo))
            .exclude(pk=eu.pk)
            .distinct()[:20]
        )

    return render(
        request,
        "amigos/amigos.html",
        {
            "meu_perfil": meu_perfil,
            "amigos": Amizade.objects.amigos_de(eu)
            .select_related("perfil")
            .defer("perfil__foto"),
            "recebidas": Amizade.objects.filter(
                para_usuario=eu, status=Amizade.Status.PENDENTE
            ).select_related("de_usuario"),
            "enviadas": Amizade.objects.filter(
                de_usuario=eu, status=Amizade.Status.PENDENTE
            ).select_related("para_usuario"),
            "q": q,
            "resultados": resultados,
        },
    )


@login_required
def perfil(request, username):
    alvo = get_object_or_404(User, username=username)
    perfil_obj, _ = Perfil.objects.get_or_create(usuario=alvo)

    relacao, pendente = "nenhuma", None
    if alvo == request.user:
        relacao = "eu"
    else:
        amizade = Amizade.objects.entre(request.user, alvo).first()
        if amizade:
            if amizade.status == Amizade.Status.ACEITA:
                relacao = "amigos"
            elif amizade.de_usuario == request.user:
                relacao = "enviada"
            else:
                relacao, pendente = "recebida", amizade

    return render(
        request,
        "amigos/perfil.html",
        {
            "alvo": alvo,
            "perfil": perfil_obj,
            "relacao": relacao,
            "pendente": pendente,
            "total_amigos": Amizade.objects.amigos_de(alvo).count(),
        },
    )


@login_required
def editar_perfil(request):
    perfil_obj, _ = Perfil.objects.get_or_create(usuario=request.user)
    form = PerfilForm(request.POST or None, request.FILES or None, instance=perfil_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Perfil atualizado.")
        return redirect("amigos:perfil", username=request.user.username)
    return render(
        request, "amigos/editar_perfil.html", {"form": form, "perfil": perfil_obj}
    )


@login_required
@require_GET
def foto_perfil(request, username):
    """Entrega a foto de perfil (só para usuários logados)."""
    perfil_obj = get_object_or_404(Perfil, usuario__username=username)
    if not perfil_obj.foto:
        raise Http404("Sem foto.")
    resposta = HttpResponse(bytes(perfil_obj.foto), content_type="image/jpeg")
    # A URL leva ?v=<data da foto>, então o cache pode ser longo.
    resposta["Cache-Control"] = "private, max-age=86400"
    return resposta


@login_required
@require_POST
def enviar_solicitacao(request, username):
    eu = request.user
    alvo = get_object_or_404(User, username=username)

    if alvo == eu:
        messages.error(request, "Você não pode adicionar a si mesmo.")
        return redirect("amigos:perfil", username=username)

    existente = Amizade.objects.entre(eu, alvo).first()
    if existente is None:
        Amizade.objects.create(de_usuario=eu, para_usuario=alvo)
        messages.success(request, f"Solicitação enviada para {alvo.username}.")
    elif existente.status == Amizade.Status.ACEITA:
        messages.info(request, "Vocês já são amigos.")
    elif existente.de_usuario == eu:
        messages.info(request, "Você já enviou uma solicitação para este usuário.")
    else:
        # A outra pessoa já tinha te adicionado: aceitar direto.
        existente.status = Amizade.Status.ACEITA
        existente.respondido_em = timezone.now()
        existente.save(update_fields=["status", "respondido_em"])
        messages.success(request, f"Você e {alvo.username} agora são amigos!")
    return redirect("amigos:perfil", username=username)


@login_required
@require_POST
def adicionar_por_codigo(request):
    """Adiciona um amigo digitando o ID do perfil dele."""
    codigo = request.POST.get("codigo", "").strip().lstrip("#").upper()
    alvo = (
        Perfil.objects.select_related("usuario").filter(codigo=codigo).first()
        if codigo
        else None
    )
    if alvo is None:
        messages.error(request, "Nenhum perfil encontrado com esse ID.")
        return redirect("amigos:home")
    # Reaproveita toda a lógica de solicitação (autoadição, duplicadas, cruzadas)
    return enviar_solicitacao(request, alvo.usuario.username)


@login_required
@require_POST
def responder_solicitacao(request, pk):
    # Só o destinatário pode responder, e só enquanto estiver pendente.
    amizade = get_object_or_404(
        Amizade,
        pk=pk,
        para_usuario=request.user,
        status=Amizade.Status.PENDENTE,
    )
    if request.POST.get("acao") == "aceitar":
        amizade.status = Amizade.Status.ACEITA
        amizade.respondido_em = timezone.now()
        amizade.save(update_fields=["status", "respondido_em"])
        messages.success(request, f"Agora você é amigo de {amizade.de_usuario.username}.")
    else:
        amizade.delete()
        messages.info(request, "Solicitação recusada.")
    return redirect("amigos:home")


@login_required
@require_POST
def remover(request, username):
    """Desfaz amizade ou cancela solicitação enviada."""
    alvo = get_object_or_404(User, username=username)
    Amizade.objects.entre(request.user, alvo).delete()
    messages.info(request, "Pronto.")
    return redirect("amigos:home")


@login_required
@require_GET  # somente leitura: qualquer POST/PUT/DELETE recebe 405
def lista_do_amigo(request, username):
    dono = get_object_or_404(User, username=username)
    if dono != request.user and not Amizade.objects.sao_amigos(request.user, dono):
        raise PermissionDenied("Só amigos podem ver esta lista.")

    dados = jogos_do_dono(
        dono,
        console=request.GET.get("console", ""),
        status=request.GET.get("status", ""),
        busca=request.GET.get("q", "").strip(),
    )
    dados["dono"] = dono
    return render(request, "amigos/lista_amigo.html", dados)
