"""Documentos da rodada: boletim, fichas individuais e árbitros da ata.

- O boletim da rodada N trazia a classificação de hoje.
- A coluna "Pts acum." da ficha não somava o ajuste do árbitro, e a última
  linha não batia com o total.
- Ata e relatório de norma quebravam "Silva, João" em dois árbitros.
"""
from __future__ import annotations

import csv
import unittest
from pathlib import Path

from src.domain.arbiters import split_arbiters
from tests.support.core_service_base import CoreServiceTestCase


def _ler(caminho: Path) -> list[list[str]]:
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.reader(arquivo, delimiter=";"))


def _secao(linhas: list[list[str]], titulo: str) -> list[list[str]]:
    """Linhas de dados da seção (sem título nem cabeçalho)."""
    inicio = linhas.index([titulo]) + 2
    fim = next((i for i in range(inicio, len(linhas)) if not linhas[i]), len(linhas))
    return linhas[inicio:fim]


class _Rodadas(CoreServiceTestCase):
    def _arquivo(self, nome: str) -> Path:
        return Path(self.temp_dir.name) / nome

    def _jogar(self, resultados: list[str]) -> int:
        self.service.generate_next_round(self.tournament_id)
        rodada = max(self.db.list_rounds(self.tournament_id), key=lambda r: r["number"])["id"]
        for indice, mesa in enumerate(self.db.get_pairings_for_round(rodada)):
            if not mesa["is_bye"]:
                self.service.update_result(self.tournament_id, mesa["id"], resultados[indice % len(resultados)])
        self.service.close_round(self.tournament_id, rodada)
        return int(rodada)


class BoletimDeRodadaPassadaTest(_Rodadas):
    def test_boletim_da_r1_nao_muda_quando_o_torneio_anda(self) -> None:
        self._create_players(6)
        rodada = self._jogar(["1-0", "1/2-1/2", "0-1"])
        na_epoca, depois = self._arquivo("na_epoca.csv"), self._arquivo("depois.csv")
        self.export_service.export_round_bulletin(rodada, na_epoca)
        self._jogar(["0-1"])
        self._jogar(["0-1"])
        self.export_service.export_round_bulletin(rodada, depois)
        self.assertEqual(_ler(depois), _ler(na_epoca))

    def test_boletim_por_equipes_tambem_e_o_da_rodada(self) -> None:
        tournament_id, _ = self._create_team_tournament(4, 2)

        def jogar() -> int:
            self.service.generate_next_round(tournament_id)
            rodada = max(self.db.list_rounds(tournament_id), key=lambda r: r["number"])["id"]
            for confronto in self.db.list_team_matches_for_round(rodada):
                for mesa in self.db.list_team_boards(confronto["id"]):
                    codigo = "1-0" if mesa["board_number"] == 1 else "1/2-1/2"
                    self.service.update_result(tournament_id, mesa["id"], codigo)
            self.service.close_round(tournament_id, rodada)
            return int(rodada)

        rodada = jogar()
        na_epoca, depois = self._arquivo("equipes1.csv"), self._arquivo("equipes2.csv")
        self.export_service.export_round_bulletin(rodada, na_epoca)
        jogar()
        self.export_service.export_round_bulletin(rodada, depois)
        self.assertEqual(_ler(depois), _ler(na_epoca))


class FichaComAjusteTest(_Rodadas):
    def test_ultimo_acumulado_bate_com_o_total(self) -> None:
        ids = self._create_players(4)
        self._jogar(["1-0"])
        self._jogar(["1-0"])
        self.db.add_point_adjustment(
            self.tournament_id, player_id=ids[0], game_points=-0.5, reason="Celular tocou", round_number=1
        )
        # Ajuste geral, sem rodada.
        self.db.add_point_adjustment(self.tournament_id, player_id=ids[1], game_points=1.0, reason="Recurso")
        caminho = self._arquivo("fichas.csv")
        self.export_service.export_player_cards(self.tournament_id, caminho)
        linhas = _ler(caminho)

        jogos = _secao(linhas, "Resultados rodada a rodada")
        for resumo in _secao(linhas, "Resumo por jogador"):
            with self.subTest(jogador=resumo[1]):
                acumulados = [linha[6] for linha in jogos if linha[1] == resumo[1]]
                self.assertEqual(acumulados[-1], resumo[4])
        ajustes = sorted((linha for linha in jogos if linha[3] == "Ajuste"), key=lambda linha: linha[1])
        self.assertEqual(
            [(linha[1], linha[2], linha[4], linha[5]) for linha in ajustes],
            [("Jogador 1", "1", "Celular tocou", "'-0,5"), ("Jogador 2", "", "Recurso", "'+1")],
        )


class ArbitrosTest(_Rodadas):
    ARBITROS = "Silva, João\nLima, Bia; Reis, Caio"

    def test_um_arbitro_por_linha_ou_ponto_e_virgula(self) -> None:
        self.assertEqual(split_arbiters(self.ARBITROS), ["Silva, João", "Lima, Bia", "Reis, Caio"])
        self.assertEqual(split_arbiters(" ;\n "), [])
        self.assertEqual(split_arbiters(None), [])

    def test_ata_e_norma_de_arbitro_trazem_o_nome_inteiro(self) -> None:
        self._create_players(4)
        self._jogar(["1-0"])
        ajustes = self.db.get_tournament_settings(self.tournament_id) or {}
        ajustes.update({"chief_arbiter": "Souza, Ana", "arbiters": self.ARBITROS})
        self.db.save_tournament_settings(self.tournament_id, ajustes)
        esperado = ["Souza, Ana", "Silva, João", "Lima, Bia", "Reis, Caio"]
        for exportar, titulo in (
            (self.export_service.export_tournament_minutes, "Árbitros e assinaturas"),
            (self.export_service.export_arbiter_norm_report, "Árbitros designados"),
        ):
            with self.subTest(documento=titulo):
                caminho = self._arquivo("arbitros.csv")
                exportar(self.tournament_id, caminho)
                self.assertEqual([linha[0] for linha in _secao(_ler(caminho), titulo)], esperado)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
