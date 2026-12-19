"""Distribuição de prêmios (spec E4 — Fase C; revisto na ORG-02).

Funções puras, sem banco: recebem a classificação final e a lista de prêmios e
devolvem a alocação por jogador. Trata a repartição entre empatados, a
combinação geral×categoria e a dedução de imposto do organizador.

Prêmios `overall` e `category` são alocados automaticamente a partir da
classificação; `special` e `board` são listados como prêmios manuais (a
definição do ganhador depende de critério externo / dados de equipe).

Duas correções da ORG-02 valem nota:

- **prêmio de categoria casa com TODAS as categorias do jogador**, e não só com
  a principal. Era por isso que o prêmio "Feminino" nunca era alocado sozinho e
  um Sub-12/Sub-1400 concorria a um só;
- **o "Sistema Hort" mudou de lugar.** O que existia aqui combinava geral com
  categoria e não é o Sistema Hort — o Hort é regra de rateio entre EMPATADOS:
  cada um recebe 50% do prêmio da própria posição no desempate mais 50% do bolo
  dividido por igual. Agora ele está onde deveria, e a soma continua fechando
  com o total dos prêmios da faixa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from src.services.categories import categories_of
from src.services.categories.matching import tag_key

PRIZE_KINDS = {
    "overall": "Geral (colocação)",
    "category": "Categoria",
    "special": "Especial (manual)",
    "board": "Tabuleiro (equipes)",
}

# Combinação geral × categoria. O `hort` saiu daqui: ele nunca foi política de
# combinação (ver o cabeçalho do módulo).
PRIZE_POLICIES = {
    "best_only": "Apenas o maior prêmio",
    "cumulative": "Acumular geral + categoria",
}

# Repartição entre jogadores EMPATADOS na faixa premiada.
PRIZE_TIE_SPLITS = {
    "equal": "Dividir por igual entre empatados",
    "hort": "Sistema Hort (50% da posição + 50% do bolo)",
    # RG2-33: o edital que diz "o desempate decide" — cada empatado recebe o
    # prêmio da própria posição na ordem do desempate.
    "tiebreak": "Desempate decide (cada um recebe o da própria posição)",
}

AUTO_KINDS = {"overall", "category"}
MANUAL_KINDS = {"special", "board"}

# Status que não concorrem quando o edital exclui desistentes: só a saída
# DEFINITIVA (desistência) e a expulsão (RGS-35). Avaliado no fim do torneio,
# com o status que o jogador tem quando a premiação é calculada.
WITHDRAWN_STATUSES = {"withdrawn", "desistente", "expelled", "expulso"}

# Status que tiram o jogador do pareamento mas NÃO da premiação: "ausente" é
# quem faltou (glossário, seção 7), não quem desistiu. Como o banco grava
# `active = 0` para todo status diferente de "active", a bandeira sozinha não
# separa os dois — por isso estes status decidem antes dela.
COMPETING_OUT_STATUSES = {"absent", "ausente", "inactive"}


def _prize_band(prize: Mapping[str, Any]) -> tuple[int, int, float]:
    rank_from = int(prize.get("rank_from") or 1)
    rank_to = int(prize.get("rank_to") or rank_from)
    if rank_to < rank_from:
        rank_from, rank_to = rank_to, rank_from
    return max(1, rank_from), max(1, rank_to), float(prize.get("amount") or 0.0)


def is_withdrawn(row: Mapping[str, Any]) -> bool:
    status = str(row.get("player_status") or "").strip().casefold()
    if status in WITHDRAWN_STATUSES:
        return True
    if status in COMPETING_OUT_STATUSES:
        return False
    return not int(row.get("active", 1) or 0)


@dataclass
class _Unit:
    """Um prêmio de UMA posição numa disputa (o geral ou uma categoria)."""

    kind: str
    category: str
    key: str
    position: int
    amount: float
    order: int
    label: str
    priority: float = 0.0


def _competition_key(prize: Mapping[str, Any]) -> str:
    if str(prize.get("kind")) == "overall":
        return "overall"
    return "category:" + tag_key(prize.get("category"))


def _units(prizes: Sequence[Mapping[str, Any]]) -> dict[str, dict[int, _Unit]]:
    """Os prêmios do edital como unidades (disputa, posição), somando sobreposições.

    A prioridade de uma posição é o maior valor dela ou de qualquer posição
    abaixo na mesma disputa: assim a disputa é sempre percorrida de cima para
    baixo, mesmo num edital que pague mais ao 2º que ao 1º.
    """
    competitions: dict[str, dict[int, _Unit]] = {}
    for order, prize in enumerate(prizes):
        key = _competition_key(prize)
        if key == "category:":
            continue
        rank_from, rank_to, amount = _prize_band(prize)
        if amount <= 0:
            continue
        units = competitions.setdefault(key, {})
        for position in range(rank_from, rank_to + 1):
            unit = units.get(position)
            if unit is None:
                units[position] = _Unit(
                    kind=str(prize.get("kind")),
                    category=str(prize.get("category") or "").strip() if key != "overall" else "",
                    key=key,
                    position=position,
                    amount=amount,
                    order=order,
                    label=str(prize.get("label") or ""),
                )
            else:
                unit.amount += amount
    for units in competitions.values():
        best_below = 0.0
        for position in sorted(units, reverse=True):
            best_below = max(best_below, units[position].amount)
            units[position].priority = best_below
    return competitions


def _ranking_of(key: str, ordered: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    if key == "overall":
        return list(ordered)
    wanted = key.split(":", 1)[1]
    return [item for item in ordered if wanted in {tag_key(name) for name in categories_of(item)}]


def _points(row: Mapping[str, Any]) -> float:
    return float(row.get("points") or 0.0)


@dataclass
class _Distribution:
    shares: dict[int, dict[str, float]] = field(default_factory=dict)
    awards: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    undistributed: list[_Unit] = field(default_factory=list)
    announced: float = 0.0


def _split(pooled: float, band: list[float], size: int, tie_split: str) -> list[float]:
    """O bolo de um grupo empatado: por igual, ou Hort (50% da posição + 50% do bolo)."""
    if tie_split == "hort" and size > 1:
        equal_half = (pooled * 0.5) / size
        return [band[offset] * 0.5 + equal_half for offset in range(size)]
    return [pooled / size] * size


def _tied_group(ranked: Sequence[Mapping[str, Any]], index: int, tie_split: str) -> tuple[int, int]:
    """O grupo empatado em pontos em volta de ``index``.

    Quem já ganhou nesta disputa nunca está empatado com quem vem depois dele
    ainda sem prêmio: os dois estavam na fila quando o primeiro ganhou, e o
    empate os teria posto no mesmo grupo. Por isso o grupo não precisa pular
    ninguém. Com "desempate decide" não há grupo: a ordem da classificação já
    é a do desempate, e cada um fica com a própria posição.
    """
    first = last = index
    if tie_split == "tiebreak":
        return first, last
    points = _points(ranked[index])
    while first > 0 and _points(ranked[first - 1]) == points:
        first -= 1
    while last + 1 < len(ranked) and _points(ranked[last + 1]) == points:
        last += 1
    return first, last


def _distribute(
    competitions: dict[str, dict[int, _Unit]],
    ordered: Sequence[Mapping[str, Any]],
    tie_split: str,
    *,
    one_prize_each: bool,
    result: _Distribution,
) -> None:
    """Percorre os prêmios do maior para o menor (D1) e dá cada um ao seu dono.

    Com ``one_prize_each``, quem já recebeu prêmio de OUTRA disputa sai da fila
    desta: o prêmio desce para o próximo. Quem recebeu desta disputa continua
    ocupando a sua posição nela.
    """
    rankings = {key: _ranking_of(key, ordered) for key in competitions}
    queue = sorted(
        (unit for units in competitions.values() for unit in units.values()),
        key=lambda unit: (-unit.priority, unit.order, unit.position),
    )
    result.announced += sum(unit.amount for unit in queue)
    holder: dict[int, str] = {}
    consumed: set[tuple[str, int]] = set()
    for unit in queue:
        if (unit.key, unit.position) in consumed:
            continue
        ranked = [
            row
            for row in rankings[unit.key]
            if not one_prize_each or holder.get(int(row["player_id"]), unit.key) == unit.key
        ]
        index = unit.position - 1
        if index >= len(ranked):
            consumed.add((unit.key, unit.position))
            result.undistributed.append(unit)
            continue
        first, last = _tied_group(ranked, index, tie_split)
        group = ranked[first:last + 1]
        units = competitions[unit.key]
        # As posições do grupo ainda estão livres: a disputa é percorrida de
        # cima para baixo, e quem ganhou nela fica à frente de quem não ganhou.
        band_units = [units.get(first + 1 + offset) for offset in range(len(group))]
        band = [item.amount if item else 0.0 for item in band_units]
        for offset, player in enumerate(group):
            consumed.add((unit.key, first + 1 + offset))
        for offset, (player, share) in enumerate(zip(group, _split(sum(band), band, len(group), tie_split))):
            pid = int(player["player_id"])
            holder[pid] = unit.key
            by_kind = result.shares.setdefault(pid, {})
            by_kind[unit.kind] = by_kind.get(unit.kind, 0.0) + share
            result.awards.setdefault(pid, []).append(
                {
                    "kind": unit.kind,
                    "category": unit.category,
                    "label": (band_units[offset] or unit).label,
                    "position": first + 1 + offset,
                    "amount": round(share, 2),
                }
            )


def _allocation_row(item: Mapping[str, Any], result: _Distribution, tax: float) -> dict[str, Any]:
    """O que um jogador levou: geral, categoria, bruto e líquido."""
    player_id = int(item["player_id"])
    shares = result.shares.get(player_id, {})
    overall = round(shares.get("overall", 0.0), 2)
    category = round(shares.get("category", 0.0), 2)
    gross = round(overall + category, 2)
    return {
        "player_id": player_id,
        "name": item.get("name", ""),
        "position": int(item.get("position") or 0),
        "points": _points(item),
        "category": item.get("category", ""),
        "categories": "; ".join(categories_of(item)),
        "overall": overall,
        "category_prize": category,
        "gross": gross,
        "net": _net(gross, tax),
        "awards": result.awards.get(player_id, []),
    }


def _net(gross: float, tax: float) -> float:
    return round(gross * (1.0 - tax / 100.0), 2)


def _manual_row(prize: Mapping[str, Any]) -> dict[str, Any]:
    return {
        **{campo: str(prize.get(campo) or "") for campo in ("kind", "label", "category", "currency")},
        "amount": round(float(prize.get("amount") or 0.0), 2),
    }


def _undistributed_row(unit: _Unit) -> dict[str, Any]:
    return {
        "kind": unit.kind,
        "category": unit.category,
        "label": unit.label,
        "position": unit.position,
        "amount": round(unit.amount, 2),
    }


def allocate_prizes(
    standings: Sequence[Mapping[str, Any]],
    prizes: Sequence[Mapping[str, Any]],
    policy: str = "best_only",
    tax_percent: float = 0.0,
    *,
    tie_split: str = "equal",
    exclude_withdrawn: bool = False,
) -> dict[str, Any]:
    """Aloca os prêmios sobre a classificação final.

    Retorna alocação por jogador (bruto/líquido), prêmios manuais e os totais.
    """
    policy = policy if policy in PRIZE_POLICIES else "best_only"
    tie_split = tie_split if tie_split in PRIZE_TIE_SPLITS else "equal"
    tax = max(0.0, min(100.0, float(tax_percent or 0.0)))

    ranked = sorted(standings, key=lambda item: int(item.get("position") or 0))
    competing = [item for item in ranked if not (exclude_withdrawn and is_withdrawn(item))]

    # "Apenas o maior" trava um prêmio por jogador, menos no que o edital acumula.
    by_lock: dict[bool, list[Mapping[str, Any]]] = {True: [], False: []}
    for prize in prizes:
        if str(prize.get("kind")) in AUTO_KINDS:
            by_lock[policy == "best_only" and not prize.get("cumulative")].append(prize)
    distribution = _Distribution()
    for locked, group in by_lock.items():
        _distribute(_units(group), competing, tie_split, one_prize_each=locked, result=distribution)

    rows = [_allocation_row(item, distribution, tax) for item in competing]
    allocations = sorted((row for row in rows if row["gross"] > 0), key=lambda row: (-row["net"], row["position"]))
    total_gross = round(sum((row["gross"] for row in allocations), 0.0), 2)
    total_net = _net(total_gross, tax)
    undistributed = sorted(distribution.undistributed, key=lambda unit: (unit.order, unit.position))
    return {
        "policy": policy,
        "tie_split": tie_split,
        "tax_percent": tax,
        "excluded_withdrawn": len(ranked) - len(competing),
        "allocations": allocations,
        "manual_prizes": [_manual_row(prize) for prize in prizes if str(prize.get("kind")) in MANUAL_KINDS],
        "undistributed": [_undistributed_row(unit) for unit in undistributed],
        "total_announced": round(distribution.announced, 2),
        "total_undistributed": round(sum(unit.amount for unit in undistributed), 2),
        "winners": len(allocations),
        "total_gross": total_gross,
        "total_tax": round(total_gross - total_net, 2),
        "total_net": total_net,
    }
