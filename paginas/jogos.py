from collections import Counter

from django.db.models import Case, IntegerField, When

from .models import Consoles, Games

# Mesma ordem de exibição da tela Games
ORDEM_EXIBICAO = [
    Games.Status.EM_ANDAMENTO,
    Games.Status.ZERADO,
    Games.Status.DROPADO,
    Games.Status.LISTA_DESEJO,
]


def jogos_do_dono(dono, console="", status="", busca=""):
    """
    Dados da lista de jogos de `dono`, no mesmo formato da tela Games.
    Só leitura: nunca grava nada.
    """
    # Ordem de cadastro (por id) dentro de cada status, com uma única query
    contador = Counter()
    ordem_cadastro = {}
    for jogo_id, st in (
        Games.objects.filter(usuario=dono)
        .order_by("id")
        .values_list("id", "status")
    ):
        contador[st] += 1
        ordem_cadastro[jogo_id] = contador[st]

    prioridade = Case(
        *[When(status=s, then=i) for i, s in enumerate(ORDEM_EXIBICAO)],
        default=len(ORDEM_EXIBICAO),
        output_field=IntegerField(),
    )
    jogos_qs = (
        Games.objects.filter(usuario=dono)
        .select_related("console")
        .annotate(prioridade=prioridade)
        .order_by("prioridade", "titulo")
    )

    if console.isdigit():
        jogos_qs = jogos_qs.filter(console_id=console)
    if status in Games.Status.values:
        jogos_qs = jogos_qs.filter(status=status)
    if busca:
        jogos_qs = jogos_qs.filter(titulo__icontains=busca)

    jogos = list(jogos_qs)
    for jogo in jogos:
        jogo.ordem_status = ordem_cadastro.get(jogo.id)

    totais = Counter(j.status for j in jogos)

    return {
        "games": jogos,
        "consoles": Consoles.objects.filter(usuario=dono).order_by("ordem", "id"),
        "console_selecionado": console,
        "status_selecionado": status,
        "busca": busca,
        "status_choices": Games.Status.choices,
        "total": len(jogos),
        "total_zerados": totais[Games.Status.ZERADO],
        "total_dropados": totais[Games.Status.DROPADO],
        "total_em_andamento": totais[Games.Status.EM_ANDAMENTO],
        "total_lista_desejo": totais[Games.Status.LISTA_DESEJO],
    }
