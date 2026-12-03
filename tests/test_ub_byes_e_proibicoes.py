"""Bye solicitado e proibição de pareamento: jogador e equipe se comportam igual.

Caracterização antes de juntar as duas cópias (jogador × equipe) num lugar só
(ub-mode, dryer 1,00). Cada teste roda para os dois alvos.
"""
from __future__ import annotations

from tests.support.core_service_base import CoreServiceTestCase


class _Alvos(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tid = self.db.create_tournament("Teste", competition_type="team")
        self.jogadores = (
            self.db.create_player(self.tid, name="Ana", rating=1800),
            self.db.create_player(self.tid, name="Bia", rating=1700),
        )
        self.equipes = (
            self.db.create_team(self.tid, "Leões"),
            self.db.create_team(self.tid, "Tigres"),
        )

    def _api(self, alvo: str):
        if alvo == "jogador":
            return {
                "ids": self.jogadores,
                "nome": "player_name",
                "chave": "player_id",
                "nomes": ("Ana", "Bia"),
                "add_bye": self.db.add_requested_bye,
                "list_byes": self.db.list_requested_byes,
                "list_round": self.db.list_requested_byes_for_round,
                "del_bye": self.db.delete_requested_bye,
                "add_proib": self.db.add_prohibited_pairing,
                "list_proib": self.db.list_prohibited_pairings,
                "del_proib": self.db.delete_prohibited_pairing,
            }
        return {
            "ids": self.equipes,
            "nome": "team_name",
            "chave": "team_id",
            "nomes": ("Leões", "Tigres"),
            "add_bye": self.db.add_requested_team_bye,
            "list_byes": self.db.list_requested_team_byes,
            "list_round": self.db.list_requested_team_byes_for_round,
            "del_bye": self.db.delete_requested_team_bye,
            "add_proib": self.db.add_prohibited_team_pairing,
            "list_proib": self.db.list_prohibited_team_pairings,
            "del_proib": self.db.delete_prohibited_team_pairing,
        }


class ByeSolicitadoTest(_Alvos):
    def test_grava_normaliza_o_tipo_e_lista_por_rodada(self) -> None:
        for alvo in ("jogador", "equipe"):
            with self.subTest(alvo=alvo):
                api = self._api(alvo)
                a, b = api["ids"]
                api["add_bye"](self.tid, a, 2, " z ", reason="  viagem  ")
                api["add_bye"](self.tid, b, 3)
                rodada2 = api["list_round"](self.tid, 2)
                self.assertEqual(
                    [(r[api["chave"]], r["bye_type"], r["reason"], r[api["nome"]]) for r in rodada2],
                    [(a, "Z", "viagem", api["nomes"][0])],
                )
                todos = api["list_byes"](self.tid)
                self.assertEqual([(r["round_number"], r["bye_type"]) for r in todos], [(2, "Z"), (3, "H")])

    def test_segundo_pedido_na_mesma_rodada_sobrescreve(self) -> None:
        for alvo in ("jogador", "equipe"):
            with self.subTest(alvo=alvo):
                api = self._api(alvo)
                a, _b = api["ids"]
                api["add_bye"](self.tid, a, 4, "H", reason="primeiro")
                api["add_bye"](self.tid, a, 4, "f", reason="segundo")
                rodada = api["list_round"](self.tid, 4)
                self.assertEqual([(r["bye_type"], r["reason"]) for r in rodada], [("F", "segundo")])

    def test_tipo_invalido_e_recusado(self) -> None:
        for alvo in ("jogador", "equipe"):
            with self.subTest(alvo=alvo):
                api = self._api(alvo)
                with self.assertRaisesRegex(ValueError, "Tipo de bye inválido"):
                    api["add_bye"](self.tid, api["ids"][0], 1, "X")
                self.assertEqual(api["list_byes"](self.tid), [])

    def test_tipo_vazio_vira_meio_ponto(self) -> None:
        for alvo in ("jogador", "equipe"):
            with self.subTest(alvo=alvo):
                api = self._api(alvo)
                api["add_bye"](self.tid, api["ids"][1], 5, "")
                self.assertEqual(api["list_round"](self.tid, 5)[0]["bye_type"], "H")

    def test_apagar_tira_so_o_pedido_dado(self) -> None:
        for alvo in ("jogador", "equipe"):
            with self.subTest(alvo=alvo):
                api = self._api(alvo)
                a, b = api["ids"]
                primeiro = api["add_bye"](self.tid, a, 6)
                api["add_bye"](self.tid, b, 6)
                api["del_bye"](primeiro)
                self.assertEqual([r[api["chave"]] for r in api["list_round"](self.tid, 6)], [b])


class ProibicaoTest(_Alvos):
    def test_grava_lista_e_apaga(self) -> None:
        for alvo in ("jogador", "equipe"):
            with self.subTest(alvo=alvo):
                api = self._api(alvo)
                a, b = api["ids"]
                pid = api["add_proib"](self.tid, a, b, first_round=0, last_round=None, reason="  irmãos ")
                linhas = api["list_proib"](self.tid)
                self.assertEqual(len(linhas), 1)
                linha = linhas[0]
                lado = "player" if alvo == "jogador" else "team"
                self.assertEqual(
                    (linha["id"], linha[f"{lado}_a_id"], linha[f"{lado}_b_id"]),
                    (pid, a, b),
                )
                self.assertEqual(
                    (linha["first_round"], linha["last_round"], linha["reason"]), (1, 0, "irmãos")
                )
                api["del_proib"](pid)
                self.assertEqual(api["list_proib"](self.tid), [])
