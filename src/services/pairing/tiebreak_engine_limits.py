"""O que o motor FIDE (Gacrux) não faz da sequência de desempates escolhida.

Módulo PURO. Dois limites, e os dois eram silenciosos:

- **critério sem equivalente** (``TiebreakPlan.skipped``): o motor próprio calcula
  e a tabela mostra, mas quem ordena é o motor FIDE, que não o conhece;
- **parâmetro sem equivalente**: o motor só corta os piores (``/C``) ou o mesmo
  tanto nas duas pontas (``/M``), e trata os jogos não disputados pela regra da
  FIDE. Outra combinação virava a mais próxima, sem aviso.

O primeiro é aviso: a tabela continua certa. O segundo é recusa ao gravar e, no
torneio que já foi gravado assim, aviso na faixa do motor.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.services.pairing.gacrux_tiebreak_map import build_team_tiebreak_plan, build_tiebreak_plan
from src.services.pairing.tiebreak_criteria import (
    PLAYER_TIEBREAKS,
    TEAM_TIEBREAKS,
    criterion_param,
    parse_player_tiebreak_sequence,
    parse_team_tiebreak_sequence,
)
from src.services.pairing.tiebreak_engine import ENGINE_GACRUX

# Quebra à mão: a nota mora na linha do critério, e texto longo alarga o painel (B-8).
INFORMATIVE_NOTE = (
    "Só informativo com o motor FIDE (Gacrux): aparece na tabela,\nmas não decide a ordem dos empatados."
)


def informative_notes(*, team: bool = False) -> dict[str, str]:
    """Código do critério → nota da tela de escolha, para os que o motor não ordena."""
    skipped = build_team_tiebreak_plan(list(TEAM_TIEBREAKS)) if team else build_tiebreak_plan(list(PLAYER_TIEBREAKS))
    return dict.fromkeys(skipped.skipped, INFORMATIVE_NOTE)


def unsupported_params(settings: Mapping[str, Any]) -> list[str]:
    """Parâmetros da sequência individual que o motor FIDE não sabe aplicar.

    Vazio com o motor próprio, que aplica todos.
    """
    if str(settings.get("tiebreak_engine") or ENGINE_GACRUX) != ENGINE_GACRUX:
        return []
    problems: list[str] = []
    for item in parse_player_tiebreak_sequence(settings.get("tiebreak_sequence")):
        code, params = item["code"], item["params"]
        label = PLAYER_TIEBREAKS[code].label
        low, high = (criterion_param(code, params, key) for key in ("cut_low", "cut_high"))
        if high and high != low:
            problems.append(f"{label}: descartar {low} piores e {high} melhores")
        if criterion_param(code, params, "unplayed") == "self":
            problems.append(f"{label}: contar não disputados como próprios pontos")
    return problems


def params_refusal(settings: Mapping[str, Any], stored: Mapping[str, Any] | None = None) -> str:
    """Por que estes ajustes não podem ser gravados. ``""`` quando podem.

    O que já estava gravado (``stored``) não trava o salvamento de outro campo:
    o torneio existente segue, com o aviso na faixa do motor.
    """
    known = unsupported_params(stored) if stored is not None else []
    problems = [item for item in unsupported_params(settings) if item not in known]
    if not problems:
        return ""
    return (
        "O motor de desempate FIDE (Gacrux) não calcula esta configuração:\n"
        + "\n".join(f"- {item}" for item in problems)
        + "\n\nEle descarta só os piores ou o mesmo número de piores e melhores, e trata os "
        "jogos não disputados pela regra da FIDE."
    )


def engine_limits_note(settings: Mapping[str, Any], *, team: bool = False) -> str:
    """Aviso da faixa do motor FIDE para a sequência gravada. ``""`` se ele faz tudo."""
    if team:
        sequence = parse_team_tiebreak_sequence(settings.get("team_tiebreak_sequence"))
        registry, plan, params = TEAM_TIEBREAKS, build_team_tiebreak_plan(list(sequence)), []
    else:
        sequence = parse_player_tiebreak_sequence(settings.get("tiebreak_sequence"))
        registry, plan, params = PLAYER_TIEBREAKS, build_tiebreak_plan(list(sequence)), unsupported_params(settings)
    parts: list[str] = []
    if plan.skipped:
        labels = ", ".join(registry[code].label for code in plan.skipped)
        parts.append(f"Só informativo, não decide a ordem dos empatados: {labels}.")
    if params:
        parts.append(
            f"O motor não aplica o que foi configurado ({'; '.join(params)}); vale o cálculo mais próximo dele. "
            "Ajuste os descartes em Configuração do torneio."
        )
    return " ".join(parts)
