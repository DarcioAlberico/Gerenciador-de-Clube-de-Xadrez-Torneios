"""Membro: categoria acompanha o rating novo, e o bye pedido vale o que a classificação deu."""
from __future__ import annotations

from tests.support.core_service_base import CoreServiceTestCase


class CategoriaAcompanhaORatingTest(CoreServiceTestCase):
    def _campeao(self, **campos: object) -> int:
        membro = self.member_service.create_member({"name": "Ana", "rating": "1390", **campos})
        inscrito = self.member_service.register_member_in_tournament(self.tournament_id, membro)
        self.db.create_player(self.tournament_id, name="Oponente", rating=1800)
        rodada = self.service.generate_next_round(self.tournament_id)
        (mesa,) = self.db.get_pairings_for_round(rodada["id"])
        vitoria = "1-0" if mesa["white_player_id"] == inscrito else "0-1"
        self.service.update_result(self.tournament_id, mesa["id"], vitoria)
        self.service.close_round(self.tournament_id, rodada["id"])
        return membro

    def test_passou_de_faixa_muda_a_categoria(self) -> None:
        membro = self._campeao()
        self.assertEqual("Sub-1400", self.db.get_member(membro)["rating_category"])
        self.internal_rating_service.apply_tournament_ratings(self.tournament_id)
        atual = self.db.get_member(membro)
        self.assertGreater(atual["rating"], 1400)
        self.assertEqual(("Sub-1800", "Sub-1800"), (atual["rating_category"], atual["category"]))
        self.assertEqual(["Ana"], [m["name"] for m in self.internal_rating_service.ranking(category="Sub-1800")])

    def test_categoria_escrita_a_mao_fica(self) -> None:
        membro = self._campeao(category="Veteranos do clube")
        self.internal_rating_service.apply_tournament_ratings(self.tournament_id)
        atual = self.db.get_member(membro)
        self.assertEqual(("Veteranos do clube", "Sub-1800"), (atual["category"], atual["rating_category"]))


class ByeNoHistoricoDoMembroTest(CoreServiceTestCase):
    def test_bye_vale_o_mesmo_da_classificacao(self) -> None:
        membro_do_inscrito = {}
        for indice, nome in enumerate(("Ana", "Bia", "Caio", "Davi", "Eva")):
            membro = self.member_service.create_member({"name": nome, "rating": str(1800 - indice * 50)})
            membro_do_inscrito[self.member_service.register_member_in_tournament(self.tournament_id, membro)] = membro
        davi, eva = list(membro_do_inscrito)[3:]
        self.service.request_bye(self.tournament_id, davi, 1, "H", "viagem")
        self.service.request_bye(self.tournament_id, eva, 1, "Z", "viagem")
        rodada = self.service.generate_next_round(self.tournament_id)
        for mesa in self.db.get_pairings_for_round(rodada["id"]):
            if not mesa["is_bye"]:
                self.service.update_result(self.tournament_id, mesa["id"], "1-0")
        self.service.close_round(self.tournament_id, rodada["id"])
        byes = {m["result"]: m["white_player_id"] for m in self.db.get_pairings_for_round(rodada["id"]) if m["is_bye"]}
        self.assertEqual((davi, eva), (byes["H"], byes["Z"]))

        for tipo, pontos in (("H", 0.5), ("Z", 0.0), ("BYE", 1.0)):
            with self.subTest(tipo):
                membro = membro_do_inscrito[byes[tipo]]
                (historico,) = self.member_service.tournament_history(membro)
                (linha,) = self.member_service.tournament_results(membro, self.tournament_id)
                self.assertEqual((pontos, pontos), (historico["points"], linha["points"]))
                self.assertEqual(("Bye", 1), (linha["outcome"], historico["byes"]))
