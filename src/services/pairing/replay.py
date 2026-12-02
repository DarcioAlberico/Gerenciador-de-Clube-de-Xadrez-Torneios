"""Replay de torneio (RGS F0.3, ESPEC_REVISAO_GERAL_SUICO.md §11) — a lógica, sem interface.

Para cada TRF (o do árbitro, F0.6, e os de ``exports/``), rodada a rodada:

- **Pareamento:** o holandês regenera a rodada *k* a partir das rodadas 1..k−1 e
  o resultado é comparado com o que foi jogado — primeiro pelo Gacrux
  (``pairingchecker -c``) e depois pelo ``bbpPairings`` (``-c``), que são duas
  implementações independentes do C.04.3.
- **Classificação:** os pontos e a posição publicados no TRF (colunas 81–84 e
  86–89 da linha 001) contra o que o Gacrux calcula (``tiebreakchecker``). O bbp
  não calcula desempate. A posição só é conferida com a lista de desempates do
  torneio; sem ela, só os pontos.

O critério da spec é zero divergência, ou divergência justificada; a linha de
base (``docs/REPLAY_BASELINE.md``) registra as atuais e **só pode encolher**:
divergência que não está nela é nova, e o replay reprova.

Os motores rodam em subprocesso; o resto (ler as saídas, montar e comparar a
linha de base) é função pura, testada sem motor.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.services.pairing import gacrux_runner
from src.services.pairing.pairing_check import checker_round

Par = tuple[int, int]  # (brancas, pretas) em número inicial; pretas 0 = PAB

TEMPO_LIMITE = 300  # segundos por chamada de motor
INICIO_LINHA_DE_BASE = "<!-- linha-de-base:início -->"
FIM_LINHA_DE_BASE = "<!-- linha-de-base:fim -->"


@dataclass(frozen=True, order=True)
class Divergencia:
    """Uma diferença entre o torneio e o motor. A chave é o próprio registro."""

    arquivo: str  # nome do arquivo (sem a pasta), para a linha de base valer em outra máquina
    tipo: str  # "pareamento" | "pontos" | "posicao" | "nao_verificado"
    motor: str  # "gacrux" | "bbp"
    rodada: int  # 0 quando não se aplica
    detalhe: str

    def linha(self) -> str:
        rodada = f" rodada {self.rodada}" if self.rodada else ""
        return f"{self.arquivo} · {self.tipo} · {self.motor}{rodada}: {self.detalhe}"


@dataclass
class Resultado:
    arquivo: str
    rodadas: int = 0
    divergencias: list[Divergencia] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)  # o que não foi verificado (não é divergência)


# ---------------------------------------------------------------- TRF


def linhas_do_trf(texto: str) -> list[str]:
    """Linhas do TRF, aceitando CRLF, LF ou só CR (o gerador do bbp usa CR)."""
    return [linha for linha in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n") if linha.strip()]


def publicado(texto: str) -> dict[int, tuple[str, int]]:
    """{número inicial: (pontos como escritos, posição)} das linhas 001."""
    resultado: dict[int, tuple[str, int]] = {}
    for linha in linhas_do_trf(texto):
        if not linha.startswith("001") or not linha[4:8].strip().isdigit():
            continue
        posicao = linha[85:89].strip()
        resultado[int(linha[4:8])] = (linha[80:84].strip(), int(posicao) if posicao.isdigit() else 0)
    return resultado


def rodadas_no_trf(texto: str) -> int:
    rodadas = 0
    for linha in linhas_do_trf(texto):
        if linha.startswith("001"):
            rodadas = max(rodadas, (len(linha.rstrip()) - 91 + 9) // 10)
    return max(rodadas, 0)


def para_o_bbp(texto: str) -> str:
    """O mesmo TRF no dialeto que o bbp lê: CRLF e ``XXR`` (total de rodadas) se faltar.

    Sistema de pontos fora do padrão (1 / ½ / PAB = 1) precisa vir declarado no
    próprio arquivo (``BBW``/``BBD``/``BBU``); este script não inventa.
    """
    linhas = linhas_do_trf(texto)
    if not any(linha.startswith("XXR") for linha in linhas):
        linhas.append(f"XXR {rodadas_no_trf(texto)}")
    return "\r\n".join(linhas) + "\r\n"


# ---------------------------------------------------------------- saídas dos motores


def _par(valores: Sequence[Any]) -> Par:
    brancas, pretas = (int(v) for v in valores)
    if not brancas:  # o checker às vezes escreve o PAB como [0, n]
        brancas, pretas = pretas, 0
    return brancas, pretas


def _rotulo(par: Par) -> str:
    return f"{par[0]}-PAB" if par[1] == 0 else f"{par[0]}-{par[1]}"


def _detalhe(so_no_torneio: Iterable[Par], so_no_motor: Iterable[Par]) -> str:
    torneio = ", ".join(_rotulo(p) for p in sorted(so_no_torneio)) or "—"
    motor = ", ".join(_rotulo(p) for p in sorted(so_no_motor)) or "—"
    return f"jogado {torneio} | motor {motor}"


def pareamento_gacrux(dados: Mapping[str, Any], arquivo: str, rodadas: int) -> list[Divergencia]:
    """Divergências do JSON do ``pairingchecker -c`` (todas as rodadas numa chamada)."""
    achados = []
    for rodada in range(1, rodadas + 1):
        bloco = checker_round(dados, rodada)
        if bloco is None:
            achados.append(Divergencia(arquivo, "nao_verificado", "gacrux", rodada, "o verificador não devolveu a rodada"))
            continue
        jogado = {_par(p) for p in bloco.get("current") or [] if any(p)}
        motor = {_par(p) for p in bloco.get("pairs") or [] if any(p)}
        if jogado != motor:
            achados.append(Divergencia(arquivo, "pareamento", "gacrux", rodada, _detalhe(jogado - motor, motor - jogado)))
    return achados


_RODADA_BBP = re.compile(r"Round #(\d+)")
_PARES_BBP = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s*$")


def ler_saida_bbp(texto: str) -> dict[int, tuple[set[Par], set[Par]]]:
    """{rodada: (pares do motor, pares do torneio)} — o bbp só lista os pares que diferem.

    Formato do ``bbpPairings -c``: uma linha ``<arquivo>: Round #k`` por rodada
    e, quando há diferença, a tabela "Checker pairings / Tournament pairings".
    """
    resultado: dict[int, tuple[set[Par], set[Par]]] = {}
    rodada = 0
    for linha in texto.splitlines():
        achou = _RODADA_BBP.search(linha)
        if achou:
            rodada = int(achou.group(1))
            resultado[rodada] = (set(), set())
            continue
        pares = _PARES_BBP.match(linha)
        if pares and rodada:
            a, b, c, d = (int(x) for x in pares.groups())
            resultado[rodada][0].add(_par((a, b)))
            resultado[rodada][1].add(_par((c, d)))
    return resultado


def pareamento_bbp(texto: str, arquivo: str) -> list[Divergencia]:
    return [
        Divergencia(arquivo, "pareamento", "bbp", rodada, _detalhe(torneio - motor, motor - torneio))
        for rodada, (motor, torneio) in sorted(ler_saida_bbp(texto).items())
        if motor != torneio
    ]


def _pontos(texto: str) -> float | None:
    try:
        return float(texto.replace(",", "."))
    except ValueError:  # silencioso: coluna de pontos ilegível não se compara (o pontos publicado fica sem conferência)
        return None


def classificacao_gacrux(
    dados: Mapping[str, Any], publicados: Mapping[int, tuple[str, int]], arquivo: str, com_posicao: bool
) -> list[Divergencia]:
    """Pontos (e posição, com a lista de desempates) publicados contra o ``tiebreakchecker``."""
    achados = []
    for competidor in (dados.get("tiebreakResult") or {}).get("competitors") or []:
        numero = int(competidor["cid"])
        if numero not in publicados:
            continue
        pontos_publicados, posicao_publicada = publicados[numero]
        calculado = _pontos(str((competidor.get("tiebreakScore") or ["0"])[0]))
        if calculado is not None and _pontos(pontos_publicados) != calculado:
            achados.append(Divergencia(
                arquivo, "pontos", "gacrux", 0, f"jogador {numero}: publicado {pontos_publicados}, calculado {calculado:g}"
            ))
        if com_posicao and posicao_publicada and int(competidor["rank"]) != posicao_publicada:
            achados.append(Divergencia(
                arquivo, "posicao", "gacrux", 0,
                f"jogador {numero}: publicado {posicao_publicada}º, calculado {int(competidor['rank'])}º",
            ))
    return achados


# ---------------------------------------------------------------- motores


def _rodar_gacrux(tipo: str, argumentos: Sequence[str]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="replay-") as pasta:
        saida = Path(pasta) / "saida.json"
        comando = gacrux_runner.gacrux_command(tipo, [*argumentos, "-o", str(saida), "-F", "JSON"])
        ambiente = os.environ.copy()
        raiz = Path(__file__).resolve().parents[3]
        ambiente["PYTHONPATH"] = str(raiz)
        processo = subprocess.run(
            comando, capture_output=True, text=True, check=False, cwd=str(raiz), env=ambiente, timeout=TEMPO_LIMITE
        )
        # Modo -c: código 1 = "difere", que é resposta, não erro.
        if processo.returncode not in (0, 1) or not saida.exists():
            raise RuntimeError((processo.stderr or processo.stdout or "erro desconhecido").strip()[-500:])
        dados = json.loads(saida.read_text(encoding="utf-8"))
    if (dados.get("status") or {}).get("code") not in (0, 1):
        raise RuntimeError("; ".join((dados.get("status") or {}).get("error") or ["erro interno do Gacrux"]))
    return dados


def _rodar_bbp(executavel: Path, texto: str) -> str:
    with tempfile.TemporaryDirectory(prefix="replay-bbp-") as pasta:
        arquivo = Path(pasta) / "torneio.trf"
        arquivo.write_text(para_o_bbp(texto), encoding="utf-8", newline="")
        processo = subprocess.run(
            [str(executavel), "--dutch", str(arquivo), "-c"],
            capture_output=True, text=True, check=False, timeout=TEMPO_LIMITE,
        )  # fmt: skip
    if processo.returncode != 0:
        raise RuntimeError((processo.stderr or processo.stdout or f"código {processo.returncode}").strip()[-500:])
    return processo.stdout


def replay(
    caminho: Path, *, bbp: Path | None = None, desempates: Sequence[str] = ()
) -> Resultado:
    """Replay de um TRF. Falha de motor vira aviso ("não verificado"), não exceção."""
    texto = caminho.read_text(encoding="utf-8-sig", errors="replace")
    nome = caminho.name
    resultado = Resultado(nome, rodadas_no_trf(texto))
    with tempfile.TemporaryDirectory(prefix="replay-trf-") as pasta:
        entrada = Path(pasta) / "torneio.trf"
        entrada.write_text("\r\n".join(linhas_do_trf(texto)) + "\r\n", encoding="utf-8", newline="")

        try:
            dados = _rodar_gacrux("pairing", ["-i", str(entrada), "-b", "utf-8", "-c", "-m", "dutch"])
            resultado.divergencias += pareamento_gacrux(dados, nome, resultado.rodadas)
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as erro:
            resultado.avisos.append(f"pareamento pelo Gacrux não verificado: {erro}")

        if bbp is None:
            resultado.avisos.append("pareamento pelo bbpPairings não verificado: executável não informado")
        else:
            try:
                resultado.divergencias += pareamento_bbp(_rodar_bbp(bbp, texto), nome)
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as erro:
                resultado.avisos.append(f"pareamento pelo bbpPairings não verificado: {erro}")

        try:
            lista = ["PTS", *desempates]
            dados = _rodar_gacrux("tiebreak", ["-i", str(entrada), "-b", "utf-8", "-c", "-s", "-t", *lista])
            resultado.divergencias += classificacao_gacrux(dados, publicado(texto), nome, com_posicao=bool(desempates))
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as erro:
            resultado.avisos.append(f"classificação pelo Gacrux não verificada: {erro}")
        if not desempates:
            resultado.avisos.append("posição não conferida: informe a lista de desempates do torneio")
    resultado.divergencias.sort()
    return resultado


# ---------------------------------------------------------------- linha de base


def ler_linha_de_base(texto: str) -> set[Divergencia]:
    """As divergências registradas no bloco JSON entre os marcadores do ``REPLAY_BASELINE.md``."""
    inicio, fim = texto.find(INICIO_LINHA_DE_BASE), texto.find(FIM_LINHA_DE_BASE)
    if inicio < 0 or fim < inicio:
        return set()
    bloco = texto[inicio + len(INICIO_LINHA_DE_BASE) : fim].strip().strip("`").removeprefix("json").strip()
    return {Divergencia(**item) for item in json.loads(bloco or "[]")}


def comparar(atual: Iterable[Divergencia], base: Iterable[Divergencia]) -> tuple[list[Divergencia], list[Divergencia]]:
    """(novas, resolvidas) em relação à linha de base."""
    atual, base = set(atual), set(base)
    return sorted(atual - base), sorted(base - atual)


def gerar_linha_de_base(
    resultados: Sequence[Resultado], data: str, comando: str, mantidas: Iterable[Divergencia] = ()
) -> str:
    """O ``docs/REPLAY_BASELINE.md``: tabela legível e o bloco JSON que o script lê de volta.

    ``mantidas``: divergências de torneios que não entraram neste replay — ficam como estavam.
    """
    divergencias = sorted({d for r in resultados for d in r.divergencias} | set(mantidas))
    partes = [
        "# Linha de base do replay (RGS F0.3)",
        "",
        "> Gerado por `scripts/replay_torneio.py` — não editar à mão. Spec: "
        "`ESPEC_REVISAO_GERAL_SUICO.md` §11. A linha de base **só pode encolher**: "
        "divergência fora dela reprova o replay.",
        "",
        f"- **Data:** {data}",
        f"- **Comando:** `{comando}`",
        f"- **Torneios:** {len(resultados)}",
        f"- **Divergências registradas:** {len(divergencias)}",
        "",
    ]
    if resultados:
        partes += ["| Arquivo | Rodadas | Divergências | Não verificado |", "|---|---|---|---|"]
        for r in resultados:
            avisos = "; ".join(r.avisos) or "—"
            partes.append(f"| `{r.arquivo}` | {r.rodadas} | {len(r.divergencias)} | {avisos} |")
        partes.append("")
    else:
        partes += [
            "Nenhum torneio no replay ainda: `exports/` não tem TRF e o arquivo do árbitro (F0.6) "
            "não chegou. Quando chegar: `python scripts/replay_torneio.py <arquivo.trf> --gravar`.",
            "",
        ]
    if divergencias:
        partes += ["## Divergências", ""] + [f"- {d.linha()}" for d in divergencias] + [""]
    partes += [
        "## Dados (lidos pelo script)",
        "",
        INICIO_LINHA_DE_BASE,
        "```json",
        json.dumps([d.__dict__ for d in divergencias], ensure_ascii=False, indent=1),
        "```",
        FIM_LINHA_DE_BASE,
        "",
    ]
    return "\n".join(partes)
