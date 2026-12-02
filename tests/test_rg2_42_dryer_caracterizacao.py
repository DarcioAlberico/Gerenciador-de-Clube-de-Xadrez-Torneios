"""RG2-42 — caracterização dos pares do dryer antes de juntá-los.

Cada par de funções quase iguais (nota ≥ 0,8) vira uma só. Antes da troca, o
que cada metade faz fica fixado aqui — o que os testes antigos ainda não
conferiam — e depois da troca este arquivo tem de continuar verde sem mudança.
"""
from __future__ import annotations

import io
import json
import logging
import unittest
from pathlib import Path
from unittest import mock

from src.services.federation_exporters.trf25 import TRF25Exporter
from src.services.federation_exporters.trf25_records import record_240
from src.services.integration_service import IntegrationService
from src.services.rating.history import rating_history_lines
from tests.support.core_service_base import CoreServiceTestCase

URLOPEN = "src.services.integration_service.urllib.request.urlopen"


def _resposta(payload: object) -> mock.MagicMock:
    resposta = mock.MagicMock()
    resposta.__enter__.return_value = io.BytesIO(json.dumps(payload).encode())
    return resposta


class RatingsOnlineTest(unittest.TestCase):
    """``fetch_lichess_ratings`` × ``fetch_chesscom_ratings`` (1,00)."""

    def _pedido(self, metodo: str, usuario: str) -> object:
        with mock.patch(URLOPEN, return_value=_resposta({})) as abrir:
            getattr(IntegrationService(), metodo)(usuario)
        pedido, = abrir.call_args.args
        self.assertEqual(5, abrir.call_args.kwargs["timeout"])
        self.assertIn("Albericus", pedido.get_header("User-agent"))
        return pedido.full_url

    def test_endereco_de_cada_site(self) -> None:
        self.assertEqual("https://lichess.org/api/user/ana", self._pedido("fetch_lichess_ratings", "ana"))
        self.assertEqual("https://api.chess.com/pub/player/bia/stats", self._pedido("fetch_chesscom_ratings", "bia"))

    def test_o_log_diz_o_site_e_o_usuario(self) -> None:
        for metodo, site in (("fetch_lichess_ratings", "Lichess"), ("fetch_chesscom_ratings", "Chess.com")):
            with self.subTest(site=site):
                with mock.patch(URLOPEN, side_effect=ValueError("boom")):
                    with self.assertLogs("src.services.integration_service", level=logging.WARNING) as registro:
                        self.assertEqual({"blitz": 0, "rapid": 0}, getattr(IntegrationService(), metodo)("ana"))
                self.assertIn(f"Falha ao buscar {site} para ana", registro.output[0])

    def test_rating_ausente_numa_modalidade_so(self) -> None:
        com_blitz = {"perfs": {"blitz": {"rating": 1800}}}
        with mock.patch(URLOPEN, return_value=_resposta(com_blitz)):
            self.assertEqual({"blitz": 1800, "rapid": 0}, IntegrationService().fetch_lichess_ratings("ana"))
        com_rapid = {"chess_rapid": {"last": {"rating": 1450}}}
        with mock.patch(URLOPEN, return_value=_resposta(com_rapid)):
            self.assertEqual({"blitz": 0, "rapid": 1450}, IntegrationService().fetch_chesscom_ratings("ana"))


class HistoricoDeRatingTest(unittest.TestCase):
    """``show_rating_history`` do clube × do ranking (0,98).

    As linhas esperadas foram tiradas do formato antigo das telas, rodado sobre
    estes mesmos dados antes da troca.
    """

    HISTORICO = [
        {"created_at": "2026-03-01 10:00", "tournament_name": "Aberto de Março", "old_rating": 1500,
         "new_rating": 1516, "performance": 1720, "games": 5, "points": 3.5},
        {"created_at": "2026-04-02 09:30", "tournament_name": None, "old_rating": 1516,
         "new_rating": 1500, "performance": 1400, "games": 4, "points": 1.0},
        {"created_at": "2026-05-03", "tournament_name": "", "old_rating": None,
         "new_rating": 1200, "performance": 1200, "games": 0, "points": None},
    ]

    def test_linhas_iguais_as_da_tela(self) -> None:
        self.assertEqual(
            [
                "2026-03-01 10:00 - Aberto de Março: 1500 -> 1516 (+16), perf. 1720, 5 partidas, 3.5 pts",
                "2026-04-02 09:30 - Torneio removido: 1516 -> 1500 (-16), perf. 1400, 4 partidas, 1 pts",
                "2026-05-03 - Torneio removido: 0 -> 1200 (+1200), perf. 1200, 0 partidas, 0 pts",
            ],
            rating_history_lines(self.HISTORICO),
        )

    def test_as_duas_telas_usam_o_mesmo_formato(self) -> None:
        raiz = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens"
        # Membros migrou para members/ (B-6); o formato segue o mesmo.
        for tela in ("members/view.py", "admin_calendar_ranking.py"):
            with self.subTest(tela=tela):
                fonte = (raiz / tela).read_text(encoding="utf-8")
                self.assertIn("rating_history_lines(", fonte)
                self.assertNotIn("Torneio removido", fonte)


class ByeSolicitado240Test(unittest.TestCase):
    """``_requested_bye_records_240`` × ``_requested_team_bye_records_240`` (0,91)."""

    # Rodada 1: dois F, um H, um U (alocado, fica fora), uma mesa jogada e um F
    # de quem não tem rank (fica fora). Rodada 2: um Z e um código estranho.
    RODADA_1 = [
        {"is_bye": 1, "result": "F", "white": 30},
        {"is_bye": 1, "result": "f", "white": 10},
        {"is_bye": 1, "result": "H", "white": 20},
        {"is_bye": 1, "result": "U", "white": 40},
        {"is_bye": 0, "result": "F", "white": 50},
        {"is_bye": 1, "result": "F", "white": 99},
    ]
    RODADA_2 = [
        {"is_bye": 1, "result": " z ", "white": 10},
        {"is_bye": 1, "result": "X", "white": 20},
    ]
    RANK = {10: 1, 20: 2, 30: 3, 40: 4, 50: 5}
    #: (tipo, rodada, ranks): por rodada, na ordem F, H, Z, ranks crescentes.
    ESPERADO = [("F", 1, [1, 3]), ("H", 1, [2]), ("Z", 2, [1])]

    def _exportador(self, banco: object) -> TRF25Exporter:
        return TRF25Exporter(mock.Mock(db=banco))

    def _conferir(self, linhas: list[str]) -> None:
        self.assertEqual([record_240(tipo, rodada, ranks) for tipo, rodada, ranks in self.ESPERADO], linhas)

    def test_individual(self) -> None:
        def mesas(rodada: list[dict]) -> list[dict]:
            return [{"is_bye": m["is_bye"], "result": m["result"], "white_player_id": m["white"]} for m in rodada]

        # Fora de ordem de propósito: o registro sai por rodada crescente.
        por_rodada = {2: mesas(self.RODADA_2), 1: mesas(self.RODADA_1)}
        linhas = self._exportador(mock.Mock())._requested_bye_records_240(por_rodada, self.RANK)
        self._conferir(linhas)

    def test_equipes(self) -> None:
        def confrontos(rodada: list[dict]) -> list[dict]:
            return [{"is_bye": m["is_bye"], "result": m["result"], "white_team_id": m["white"]} for m in rodada]

        banco = mock.Mock()
        banco.list_team_matches_for_round.side_effect = {
            101: confrontos(self.RODADA_1),
            102: confrontos(self.RODADA_2),
        }.__getitem__
        rodadas = [{"id": 102, "number": "2"}, {"id": 101, "number": 1}]
        linhas = self._exportador(banco)._requested_team_bye_records_240(rodadas, self.RANK)
        self._conferir(linhas)
        self.assertEqual([mock.call(101), mock.call(102)], banco.list_team_matches_for_round.call_args_list)


class CalendarioFixoTest(CoreServiceTestCase):
    """``_round_robin_round`` × ``_scheveningen_round`` (0,89).

    Um cenário que acende todos os avisos de uma vez — rodadas configuradas
    que não fecham com o calendário, inscrito depois do sorteio e desistente
    com mesa — e fixa a lista inteira, na ordem, mais as mesas da prévia.
    """

    def _cenario(self, metodo: str) -> dict:
        self._set_individual_pairing_method(metodo)
        ids = self._create_players(6)
        with self.db.connect() as conexao:
            conexao.execute("UPDATE tournaments SET rounds_count = 9 WHERE id = ?", (self.tournament_id,))
        rodada = self.service.generate_next_round(self.tournament_id)
        for mesa in self.db.get_pairings_for_round(int(rodada["id"])):
            if not mesa["is_bye"]:
                self.service.update_result(self.tournament_id, int(mesa["id"]), "1-0")
        self.service.close_round(self.tournament_id, int(rodada["id"]))
        self.service.set_player_participation(self.tournament_id, ids[2], "withdrawn", reason="viagem")
        self.db.create_player(self.tournament_id, name="Atrasado", rating=2500, club="Clube", category="Absoluto")
        return self.service.preview_next_round(self.tournament_id)

    @staticmethod
    def _mesas(previa: dict) -> list[tuple[str, str]]:
        return [(str(m["white_name"]), str(m.get("black_name") or "")) for m in previa["pairings"]]

    def _conferir(self, previa: dict, avisos: list[str], mesas: list[tuple[str, str]]) -> None:
        self.assertEqual(avisos, previa["warnings"])
        self.assertEqual(mesas, self._mesas(previa))

    def test_rodizio(self) -> None:
        previa = self._cenario("round_robin")
        self._conferir(previa, RODIZIO_AVISOS, RODIZIO_MESAS)

    def test_scheveningen(self) -> None:
        previa = self._cenario("scheveningen")
        self._conferir(previa, SCHEVENINGEN_AVISOS, SCHEVENINGEN_MESAS)


_CAMPO = "Jogador 3"
RODIZIO_AVISOS = [
    "O rodízio de turno único deste campo tem 5 rodada(s), e o torneio está configurado com 9. "
    "Ajuste as rodadas do torneio para o calendário fechar.",
    "Fora do calendário do rodízio: Atrasado. Os números foram distribuídos quando a primeira rodada foi "
    "gerada e o calendário é fixo — incluir alguém agora mudaria os confrontos de todo mundo. Quem entra "
    "depois joga o próximo torneio, ou o calendário é refeito antes da rodada 1.",
    f"Mesa(s) com jogador fora do torneio: {_CAMPO}. No rodízio o calendário não se recalcula, então a mesa "
    "é gerada e o resultado sai por W.O. (ausência). Lance o W.O. na mesa para fechar a rodada.",
    f"Desistência com menos de metade das partidas jogadas: {_CAMPO} (calendário de 5 rodada(s)). A regra "
    "FIDE do rodízio (C.05) manda anular os resultados de quem desiste antes da metade; o Albericus NÃO "
    "anula sozinho, porque isso reescreve a classificação publicada — a decisão é sua, com o regulamento "
    "do evento.",
]
RODIZIO_MESAS = [("Jogador 6", "Jogador 4"), ("Jogador 5", ""), ("Jogador 1", "Jogador 2")]
SCHEVENINGEN_AVISOS = [
    "O Scheveningen deste campo tem 3 rodada(s), e o torneio está configurado com 9. "
    "Ajuste as rodadas do torneio para o calendário fechar.",
    "Fora do calendário do Scheveningen: Atrasado. Os números foram distribuídos quando a primeira rodada "
    "foi gerada e o calendário é fixo — incluir alguém agora mudaria os confrontos de todo mundo. Quem "
    "entra depois joga o próximo torneio, ou o calendário é refeito antes da rodada 1.",
    f"Mesa(s) com jogador fora do torneio: {_CAMPO}. No Scheveningen o calendário não se recalcula, então a "
    "mesa é gerada e o resultado sai por W.O. (ausência). Lance o W.O. na mesa para fechar a rodada.",
]
SCHEVENINGEN_MESAS = [("Jogador 5", "Jogador 1"), ("Jogador 2", "Jogador 6"), ("Jogador 4", "")]

if __name__ == "__main__":
    unittest.main()
