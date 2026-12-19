"""O que o recibo diz — puro, sem banco nem PDF.

Lançamento isento não é recibo: ninguém recebeu nada. Sai como declaração de
isenção, com o valor dispensado.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from src.domain.numbers import format_brl
from src.services.constants import player_full_name
from src.services.norms.it3 import format_date


@dataclass(frozen=True)
class PaymentReceipt:
    number: str
    document: str
    lines: tuple[str, ...]
    closing: str
    club: str
    fields: tuple[tuple[str, str], ...]  # campo e valor, para a planilha


def _text(payment: Mapping[str, Any], campo: str) -> str:
    return str(payment.get(campo) or "").strip()


def build_receipt(payment: Mapping[str, Any]) -> PaymentReceipt:
    """Recibo do lançamento pago, ou declaração do isento (`effective_status`)."""
    isento = payment["effective_status"] == "exempt"
    membro = player_full_name({"name": payment.get("member_name"), "surname": payment.get("member_surname")}) or "N/A"
    valor = format_brl(payment.get("amount"))
    data = format_date(payment.get("payment_date"))
    clube = _text(payment, "club_name")
    descricao, referencia = _text(payment, "description"), _text(payment, "reference_period")
    referente = " - Ref: ".join(parte for parte in (descricao, referencia) if parte)

    if isento:
        documento, fecho = "Declaração de isenção", "Por ser verdade, firmamos a presente declaração."
        linhas = [f"Declaramos que {membro} está isento(a) deste pagamento.", f"Valor dispensado: {valor}"]
    else:
        documento, fecho = "Recibo de pagamento", "Por ser verdade, firmamos o presente recibo."
        linhas = [f"Recebemos de: {membro}", f"A quantia de: {valor}"]
    linhas.append(f"Referente a: {referente}")
    if data and not isento:
        linhas.append(f"Data do pagamento: {data}")

    numero = f"REC-{int(payment['id']):06d}"
    return PaymentReceipt(
        number=numero,
        document=documento,
        lines=tuple(linhas),
        closing=fecho,
        club=clube,
        fields=(
            ("Documento", documento),
            ("Recibo", numero),
            ("Membro", membro),
            ("Clube/Escola", clube),
            ("Plano", _text(payment, "plan_name")),
            ("Descrição", descricao),
            ("Referência", referencia),
            ("Valor", valor),
            ("Pagamento", data),
        ),
    )
