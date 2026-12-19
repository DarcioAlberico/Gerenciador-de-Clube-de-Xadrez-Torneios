"""Gravar um cadastro (criar ou editar) e ativar/inativar — a regra mora aqui.

Nove serviços repetiam a mesma sequência: editar exige que o id exista (senão
recusa com o nome do cadastro), criar devolve o id novo, e ativar/inativar só
inverte o ``active`` do que existe. O serviço valida os dados na fronteira e
mantém o ``@requires``; aqui entram só os dados já validados e as operações do
banco daquele cadastro.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Mapping

from src.services.constants import AppError

logger = logging.getLogger(__name__)

Getter = Callable[[int], Mapping[str, Any] | None]


def save_record(
    payload: Mapping[str, Any],
    record_id: int | None,
    *,
    get: Getter,
    create: Callable[..., int],
    update: Callable[..., None],
    not_found: str,
    label: str,
) -> int:
    """Edita ``record_id`` (que precisa existir) ou, sem id, cria; devolve o id gravado."""
    if record_id:
        if not get(record_id):
            raise AppError(not_found)
        update(record_id, **payload)
        logger.info("Cadastro %s atualizado: %s", label, record_id)
        return record_id
    saved_id = create(**payload)
    logger.info("Cadastro %s criado: %s", label, saved_id)
    return saved_id


def toggle_active(
    record_id: int,
    *,
    get: Getter,
    set_active: Callable[[int, int], None],
    not_found: str,
    label: str,
    before_deactivate: Callable[[Mapping[str, Any]], None] | None = None,
) -> int:
    """Inverte o ``active`` do cadastro e devolve o novo valor (0 ou 1).

    ``before_deactivate`` recebe a linha e recusa (levantando ``AppError``)
    quando o cadastro não pode ficar inativo; reativar nunca passa por ele.
    """
    row = get(record_id)
    if not row:
        raise AppError(not_found)
    next_active = 0 if row["active"] else 1
    if not next_active and before_deactivate is not None:
        before_deactivate(row)
    set_active(record_id, next_active)
    logger.info("Cadastro %s %s alterado para active=%s", label, record_id, next_active)
    return next_active
