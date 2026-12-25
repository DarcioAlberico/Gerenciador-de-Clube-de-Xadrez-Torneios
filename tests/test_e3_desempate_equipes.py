"""Desempate FIDE de equipes com elenco incompleto e em rodada já passada.

O Gacrux parava ("Erro desconhecido") em três torneios legítimos, e a
classificação inteira caía no motor próprio: equipe com menos jogadores do que
tabuleiros, jogador inscrito e ainda sem equipe, e classificação de rodada
antiga depois que uma reserva jogou ou um confronto foi todo por W.O.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from src.services.federation_exporters.trf25 import TRF25Exporter
from src.services.pairing.gacrux_tiebreak_engine import GacruxTiebreakEngine
from src.services.pairing.team_tiebreak_trf import (
    VACANCY_NAME,
    vacancy_line,
    with_complete_rosters,
    without_teamless_players,
)
from src.services.trf_layout import TEAM_310_RANKS_START, cell_blocks
from tests.support.core_service_base import CoreServiceTestCase
from tests.support.equipes_sorteadas import CRITERIOS, desempates, jogar_torneio


def _jogador(numero: int, celulas: str = "   2 w 1  0000 - Z") -> str:
    return f"001 {numero:4d}".ljust(91) + celulas


def _equipe(numero: int, *jogadores: int) -> str:
    return f"310 {numero:3d}".ljust(TEAM_310_RANKS_START) + " ".join(f"{j:4d}" for j in jogadores)


class ElencosNoTrfTest(CoreServiceTestCase):
    def test_vaga_vira_jogador_ausente_no_fim_do_elenco(self) -> None:
        linhas = [_jogador(1), _jogador(2), _jogador(3), _equipe(1, 1, 2), _equipe(2, 3), "162 fim"]
        saida = with_complete_rosters(linhas, 2)
        self.assertEqual([linha[:8] for linha in saida], [
            "001    1", "001    2", "001    3", "001    4", "310   1 ", "310   2 ", "162 fim",
        ])
        self.assertEqual(saida[5], _equipe(2, 3, 4))
        self.assertIn(VACANCY_NAME, saida[3])
        self.assertEqual([celula.strip() for celula in cell_blocks(saida[3])], ["0000 - Z", "0000 - Z"])

    def test_elenco_completo_nao_muda_nada(self) -> None:
        linhas = [_jogador(1), _jogador(2), _jogador(3), _equipe(1, 1, 2, 3)]
        self.assertEqual(with_complete_rosters(linhas, 2), linhas)
        self.assertEqual(without_teamless_players(linhas), linhas)

    def test_jogador_sem_equipe_fica_fora(self) -> None:
        linhas = [_jogador(1), _jogador(2), _equipe(1, 1)]
        self.assertEqual(without_teamless_players(linhas), [_jogador(1), _equipe(1, 1)])

    def test_linha_da_vaga_tem_uma_celula_por_rodada(self) -> None:
        self.assertEqual(len(cell_blocks(vacancy_line(7, 5))), 5)

    def test_arquivo_da_federacao_nao_leva_jogador_ficticio(self) -> None:
        tid, _tabuleiros = jogar_torneio(self.db, self.service, 1, rodadas=1)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "federacao.trf"
            TRF25Exporter(self.export_service).export(tid, caminho)
            arquivo = caminho.read_text(encoding="utf-8")
        motor = GacruxTiebreakEngine(self.db).prepare_teams(tid, list(CRITERIOS))
        self.assertNotIn(VACANCY_NAME, arquivo)
        self.assertIn(VACANCY_NAME, motor.trf.decode("utf-8"))

    def test_registros_de_confronto_param_na_rodada_pedida(self) -> None:
        """300 (reserva fora da ordem) e 330 (W.O. inteiro) de rodada futura não entram."""
        tid, _tabuleiros = jogar_torneio(self.db, self.service, 5)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "t.trf"
            por_corte = {}
            for corte in (1, 2, None):
                TRF25Exporter(self.export_service).export(tid, caminho, up_to_round=corte)
                linhas = caminho.read_text(encoding="utf-8").splitlines()
                por_corte[corte] = {
                    "300": sorted(int(linha[4:7]) for linha in linhas if linha.startswith("300")),
                    "330": sorted(int(linha.split()[2]) for linha in linhas if linha.startswith("330")),
                }
        for registro in ("300", "330"):
            completo = por_corte[None][registro]
            self.assertGreater(max(completo), 1, "o torneio sorteado precisa do registro depois da R1")
            for corte in (1, 2):
                self.assertEqual(por_corte[corte][registro], [n for n in completo if n <= corte])


@pytest.mark.gacrux
class GacruxRealTest(CoreServiceTestCase):
    def _conferir(self, tid: int, rodadas: int, tabuleiros: int) -> None:
        motor = GacruxTiebreakEngine(self.db)
        for corte in range(1, rodadas + 1):
            recebido = motor.compute_teams(tid, list(CRITERIOS), current_round=corte)
            esperado = desempates(self.db, tid, corte, tabuleiros)
            self.assertEqual(set(recebido), set(esperado))
            for equipe, linha in recebido.items():
                for criterio in CRITERIOS:
                    self.assertAlmostEqual(
                        linha["scores"][criterio], esperado[equipe][criterio], delta=0.011,
                        msg=f"{criterio} da equipe {equipe} na rodada {corte}",
                    )

    def test_elencos_curtos_wo_inteiro_e_reserva_em_toda_rodada(self) -> None:
        for semente in (1, 5):
            with self.subTest(semente=semente):
                tid, tabuleiros = jogar_torneio(self.db, self.service, semente)
                self._conferir(tid, 3, tabuleiros)

    def test_elencos_completos(self) -> None:
        tid, tabuleiros = jogar_torneio(self.db, self.service, 3, elencos_curtos=False)
        self._conferir(tid, 3, tabuleiros)

    def test_jogador_ainda_sem_equipe(self) -> None:
        tid, tabuleiros = jogar_torneio(self.db, self.service, 2, rodadas=1)
        self.db.create_player(tid, name="Sem equipe", rating=1500)
        self._conferir(tid, 1, tabuleiros)
