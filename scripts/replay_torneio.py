"""Replay de torneio (RGS F0.3): o portão de toda fase da Revisão Geral Suíço.

Refaz, rodada a rodada, o pareamento de cada TRF pelo holandês do Gacrux e do
bbpPairings e confere pontos e posição publicados contra o Gacrux. Compara com a
linha de base em ``docs/REPLAY_BASELINE.md``, que só pode encolher.

Uso:
    python scripts/replay_torneio.py [ARQUIVO.trf ...] [--desempates "BH/C1 BH SB"]
    python scripts/replay_torneio.py ARQUIVO.trf --gravar        # registra a linha de base

Sem arquivos, usa ``exports/*.trf``. O bbp é procurado em
``bbpPairings-6.0.0/.bin`` (``scripts/run_bbp_reference_tests.py`` baixa e
confere o binário); sem ele, o pareamento pelo bbp fica "não verificado".

Saída: 0 = nenhuma divergência nova; 1 = divergência nova (ou gravação recusada
porque a linha de base cresceria); 2 = nada para verificar ou erro de uso.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src.services.pairing.replay import (  # noqa: E402 - depois de ajustar o sys.path
    comparar,
    gerar_linha_de_base,
    ler_linha_de_base,
    replay,
)

LINHA_DE_BASE = RAIZ / "docs" / "REPLAY_BASELINE.md"
BBP_PADRAO = RAIZ / "bbpPairings-6.0.0" / ".bin" / "v6.0.0" / "extract" / "bbpPairings-v6.0.0" / "bbpPairings.exe"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("arquivos", nargs="*", type=Path, help="TRFs do replay (padrão: exports/*.trf)")
    parser.add_argument("--desempates", default="", help='lista do torneio, no formato do Gacrux: "BH/C1 BH SB"')
    parser.add_argument("--bbp", type=Path, default=BBP_PADRAO if BBP_PADRAO.exists() else None)
    parser.add_argument("--sem-bbp", action="store_true", help="não roda o bbpPairings")
    parser.add_argument("--linha-de-base", type=Path, default=LINHA_DE_BASE)
    parser.add_argument("--gravar", action="store_true", help="grava a linha de base com o resultado atual")
    parser.add_argument("--forcar", action="store_true", help="com --gravar: aceita que a linha de base cresça")
    args = parser.parse_args(argv)

    arquivos = sorted(args.arquivos) or sorted((RAIZ / "exports").glob("*.trf"))
    if not arquivos and not args.gravar:
        print("Nenhum TRF para o replay (exports/ está sem .trf). Informe os arquivos.", file=sys.stderr)
        return 2
    faltando = [a for a in arquivos if not a.is_file()]
    if faltando:
        print("Arquivo não encontrado: " + ", ".join(map(str, faltando)), file=sys.stderr)
        return 2

    bbp = None if args.sem_bbp else args.bbp
    desempates = args.desempates.split()
    resultados = []
    for arquivo in arquivos:
        resultado = replay(arquivo, bbp=bbp, desempates=desempates)
        resultados.append(resultado)
        print(f"\n== {resultado.arquivo} ({resultado.rodadas} rodadas)")
        for divergencia in resultado.divergencias:
            print(f"  DIVERGE  {divergencia.linha()}")
        for aviso in resultado.avisos:
            print(f"  aviso    {aviso}")
        if not resultado.divergencias:
            print("  ok       nenhuma divergência")

    base_texto = args.linha_de_base.read_text(encoding="utf-8") if args.linha_de_base.exists() else ""
    base = ler_linha_de_base(base_texto)
    # A linha de base é de todos os torneios; só se comparam os arquivos deste replay.
    nomes = {r.arquivo for r in resultados}
    atual = [d for r in resultados for d in r.divergencias]
    novas, resolvidas = comparar(atual, [d for d in base if d.arquivo in nomes])

    print(f"\nNovas em relação à linha de base: {len(novas)} · resolvidas: {len(resolvidas)}")
    for divergencia in novas:
        print(f"  NOVA      {divergencia.linha()}")
    for divergencia in resolvidas:
        print(f"  RESOLVIDA {divergencia.linha()}")

    if args.gravar:
        if novas and base_texto and not args.forcar:
            print("Gravação recusada: a linha de base só encolhe (use --forcar para aceitar as novas).", file=sys.stderr)
            return 1
        comando = "python scripts/replay_torneio.py " + " ".join(
            [str(a.relative_to(RAIZ)) if a.is_relative_to(RAIZ) else a.name for a in arquivos]
            + ([f'--desempates "{args.desempates}"'] if desempates else [])
        )
        args.linha_de_base.parent.mkdir(parents=True, exist_ok=True)
        mantidas = [d for d in base if d.arquivo not in nomes]  # torneios fora deste replay
        args.linha_de_base.write_text(
            gerar_linha_de_base(resultados, date.today().isoformat(), comando.strip(), mantidas), encoding="utf-8"
        )
        print(f"Linha de base gravada em {args.linha_de_base}")
        return 0
    return 1 if novas else 0


if __name__ == "__main__":
    raise SystemExit(main())
