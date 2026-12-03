"""Exportação PGN das partidas de um torneio individual (relatório "PGN (Partidas)").

O usuário escolhe o relatório na tela de exportação e recebe um arquivo que
outro programa de xadrez vai ler. Por isso os testes conferem o TEXTO do
arquivo e, no escape, leem a tag de volta pela gramática do padrão (PGN 8.1).
O leitor do python-chess não serve de oráculo aqui: ele não desfaz o escape e
aceita aspas soltas no meio do valor.
"""
from __future__ import annotations

import re
from pathlib import Path

from src.services.constants import AppError
from tests.support.core_service_base import CoreServiceTestCase

# PGN 8.1: tag = `[` nome string `]`; dentro da string, `\\` e `\"` são os escapes.
_TAG = re.compile(r'^\[([A-Za-z0-9_]+) "((?:[^"\\]|\\.)*)"\]$')


def _tags(texto: str) -> dict[str, str]:
    """Lê as tags da primeira partida como um leitor fiel ao padrão leria."""
    tags = {}
    for linha in texto.split("\n\n")[0].splitlines():
        casou = _TAG.match(linha)
        assert casou, f"tag malformada: {linha!r}"
        tags[casou.group(1)] = re.sub(r"\\(.)", r"\1", casou.group(2))
    return tags


def _jogo(event: str, site: str, date: str, rodada: int, brancas: str, pretas: str, resultado: str) -> str:
    return (
        f'[Event "{event}"]\n'
        f'[Site "{site}"]\n'
        f'[Date "{date}"]\n'
        f'[Round "{rodada}"]\n'
        f'[White "{brancas}"]\n'
        f'[Black "{pretas}"]\n'
        f'[Result "{resultado}"]\n'
        f"\n{resultado}\n\n"
    )


class ExportacaoPgnTest(CoreServiceTestCase):
    """Cinco jogadores: a rodada 1 é Ana×Carla, Davi×Bruno e bye da Eva."""

    def _torneio(self, nome: str = "Aberto de Março", local: str = "Porto Alegre", data: str = "2026-03-14") -> int:
        tournament_id = self.tournament_service.create_tournament(
            {"name": nome, "rounds_count": "3", "location": local, "start_date": data}
        )
        for indice, jogador in enumerate(["Ana", "Bruno", "Carla", "Davi", "Eva"]):
            self.db.create_player(tournament_id, name=jogador, rating=2000 - 50 * indice)
        return tournament_id

    def _rodada(self, tournament_id: int, *resultados: str) -> int:
        """Gera a próxima rodada e lança os resultados, mesa a mesa (o bye fica de fora)."""
        rodada = self.service.generate_next_round(tournament_id)
        mesas = [p for p in self.db.get_pairings_for_round(rodada["id"]) if not p["is_bye"]]
        for mesa, resultado in zip(mesas, resultados):
            self.db.update_pairing_result(mesa["id"], resultado)
        return int(rodada["id"])

    def _exportar(self, tournament_id: int) -> str:
        caminho = Path(self.temp_dir.name) / "partidas.pgn"
        self.export_service.export_pgn(tournament_id, caminho)
        return caminho.read_text(encoding="utf-8")

    def test_torneio_inexistente_e_recusado(self) -> None:
        with self.assertRaisesRegex(AppError, "Selecione um torneio válido."):
            self.export_service.export_pgn(999_999, Path(self.temp_dir.name) / "nada.pgn")

    def test_texto_completo_em_ordem_de_rodada_e_mesa_sem_o_bye(self) -> None:
        tournament_id = self._torneio()
        primeira = self._rodada(tournament_id, "1-0", "1/2-1/2")
        self.service.close_round(tournament_id, primeira)
        self._rodada(tournament_id, "0-1")  # rodada 2: Bruno×Ana 0-1; Eva×Davi sem resultado

        esperado = "".join(
            [
                _jogo("Aberto de Março", "Porto Alegre", "2026.03.14", 1, "Ana", "Carla", "1-0"),
                _jogo("Aberto de Março", "Porto Alegre", "2026.03.14", 1, "Davi", "Bruno", "1/2-1/2"),
                _jogo("Aberto de Março", "Porto Alegre", "2026.03.14", 2, "Bruno", "Ana", "0-1"),
                _jogo("Aberto de Março", "Porto Alegre", "2026.03.14", 2, "Eva", "Davi", "*"),
            ]
        )
        self.assertEqual(esperado, self._exportar(tournament_id))

    def test_resultado_que_nao_saiu_do_tabuleiro_vira_asterisco(self) -> None:
        """Só 1-0, 0-1 e 1/2-1/2 têm marcador próprio no PGN; o resto sai `*`.

        Comportamento atual, fixado: decisão do árbitro e W.O. também saem `*`.
        """
        casos = {
            "1-0": "1-0",
            "0-1": "0-1",
            "1/2-1/2": "1/2-1/2",
            "": "*",
            "1U-0U": "*",
            "1/2U-1/2U": "*",
            "1F-0F": "*",
            "0F-0F": "*",
        }
        for codigo, esperado in casos.items():
            with self.subTest(codigo=codigo):
                tournament_id = self._torneio()
                self._rodada(tournament_id, codigo)
                texto = self._exportar(tournament_id)
                mesa_1 = texto.split("[Event")[1]  # Ana×Carla; a mesa 2 ficou sem resultado
                self.assertIn('[White "Ana"]', mesa_1)
                self.assertIn(f'[Result "{esperado}"]\n\n{esperado}\n', mesa_1)

    def test_aspas_e_barra_no_nome_sao_escapadas(self) -> None:
        """PGN 8.1: dentro da tag, `"` vira `\\"` e `\\` vira `\\\\`.

        Sem o escape, `[Event "Aberto "Rei""]` termina a string no meio e o
        leitor do outro lado perde a tag (ou o arquivo inteiro).
        """
        tournament_id = self._torneio(nome='Aberto "Rei" C:\\clube')
        self._rodada(tournament_id, "1-0")

        texto = self._exportar(tournament_id)

        self.assertIn('[Event "Aberto \\"Rei\\" C:\\\\clube"]\n', texto)
        tags = _tags(texto)
        self.assertEqual('Aberto "Rei" C:\\clube', tags["Event"])
        self.assertEqual(["Event", "Site", "Date", "Round", "White", "Black", "Result"], list(tags))

    def test_data_sai_no_formato_pgn(self) -> None:
        """PGN 8.1.1.3: a data é `AAAA.MM.DD`; o banco guarda ISO (`AAAA-MM-DD`)."""
        tournament_id = self._torneio(data="14/03/2026")
        self._rodada(tournament_id, "1-0")

        self.assertIn('[Date "2026.03.14"]\n', self._exportar(tournament_id))

    def test_local_e_data_ausentes_usam_o_marcador_de_desconhecido(self) -> None:
        """PGN 8.1.1.2/8.1.1.3: `?` para local e `????.??.??` para data desconhecidos."""
        tournament_id = self._torneio(local="", data="")
        self._rodada(tournament_id, "1-0")

        texto = self._exportar(tournament_id)

        self.assertIn('[Site "?"]\n[Date "????.??.??"]\n', texto)

    def test_torneio_sem_rodada_gera_arquivo_vazio(self) -> None:
        tournament_id = self._torneio()
        self.assertEqual("", self._exportar(tournament_id))
