"""O que o motor FIDE não faz do desempate escolhido é dito, e não trocado calado.

O progressivo dos adversários aparece na tabela e não ordena; corte com
descartes diferentes nas duas pontas e "contar não disputados como próprios
pontos" viravam outro Buchholz sem aviso nenhum.
"""

from __future__ import annotations

import json
import unittest

from src.services import pairing_service
from src.services.constants import AppError
from src.services.pairing import serialize_tiebreak_sequence
from src.services.pairing.tiebreak_engine_limits import (
    engine_limits_note,
    informative_notes,
    unsupported_params,
)
from src.services.tournament_configuration import PerfilTorneio
from tests.support.core_service_base import CoreServiceTestCase


def _sequencia(code: str, **params: object) -> str:
    return serialize_tiebreak_sequence([{"code": code, "params": params}])


def _ajustes(code: str, motor: str = "gacrux", **params: object) -> dict:
    return {"tiebreak_engine": motor, "tiebreak_sequence": _sequencia(code, **params)}


class RegrasPurasTest(unittest.TestCase):
    def test_parametros_que_o_motor_fide_faz_e_os_que_nao_faz(self) -> None:
        for params, aceito in (
            ({"cut_low": 3}, True),
            ({"cut_low": 2, "cut_high": 2}, True),
            ({"cut_low": 0, "cut_high": 0}, True),
            ({"cut_low": 1, "cut_high": 2}, False),
            ({"cut_low": 0, "cut_high": 1}, False),
            ({"cut_low": 1, "unplayed": "self"}, False),
        ):
            for code in ("buchholz_cut1", "buchholz_cut2"):
                with self.subTest(code=code, params=params):
                    self.assertEqual(aceito, not unsupported_params(_ajustes(code, **params)))
                    self.assertEqual([], unsupported_params(_ajustes(code, "albericus", **params)))

    def test_criterio_que_o_motor_nao_ordena_tem_nota_na_escolha_e_na_faixa(self) -> None:
        self.assertEqual({"cumulative_opp"}, set(informative_notes()))
        self.assertEqual({}, informative_notes(team=True))
        nota = engine_limits_note(_ajustes("cumulative_opp"))
        self.assertIn("Só informativo", nota)
        self.assertIn("Progressivo dos adversários", nota)
        self.assertEqual("", engine_limits_note(_ajustes("buchholz_cut1", cut_low=2)))
        self.assertEqual("", engine_limits_note({}))


class GravacaoEFaixaTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        # O retrato do último cálculo é por id de torneio, e o id se repete entre bancos de teste.
        pairing_service._LAST_TIEBREAK_ENGINE.clear()

    def _salvar(self, ajustes: dict) -> None:
        torneio = self.db.get_tournament(self.tournament_id)
        self.tournament_service.save_tournament_configuration(
            self.tournament_id, PerfilTorneio(torneio=torneio, ajustes=ajustes), [], [], ["rank", "name"]
        )

    def test_gravar_recusa_o_que_o_motor_nao_faz(self) -> None:
        with self.assertRaisesRegex(AppError, "descartar 1 piores e 2 melhores"):
            self._salvar(_ajustes("buchholz_cut1", cut_low=1, cut_high=2))
        with self.assertRaisesRegex(AppError, "próprios pontos"):
            self._salvar(_ajustes("buchholz_cut1", unplayed="self"))
        self._salvar(_ajustes("buchholz_cut1", "albericus", cut_low=1, cut_high=2))
        # Voltar ao motor FIDE com a mesma sequência é escolher o que ele não faz.
        with self.assertRaisesRegex(AppError, "Gacrux"):
            self._salvar({"tiebreak_engine": "gacrux"})

    def test_torneio_ja_gravado_assim_segue_e_a_faixa_avisa(self) -> None:
        self.db.save_tournament_settings(
            self.tournament_id, _ajustes("buchholz_cut1", cut_low=1, cut_high=2)
        )
        self._salvar({**_ajustes("buchholz_cut1", cut_low=1, cut_high=2), "late_tolerance_minutes": 15})
        gravado = self.db.get_tournament_settings(self.tournament_id)
        self.assertEqual(15, gravado["late_tolerance_minutes"])
        self.assertEqual(2, json.loads(gravado["tiebreak_sequence"])[0]["params"]["cut_high"])

        faixa = self.service.tiebreak_engine_badge(self.tournament_id)
        self.assertEqual("warning", faixa["tone"])
        self.assertIn("descartar 1 piores e 2 melhores", faixa["detail"])

    def test_faixa_avisa_do_criterio_so_informativo(self) -> None:
        self.db.save_tournament_settings(self.tournament_id, _ajustes("cumulative_opp"))
        faixa = self.service.tiebreak_engine_badge(self.tournament_id)
        self.assertEqual("warning", faixa["tone"])
        self.assertIn("Só informativo", faixa["detail"])


if __name__ == "__main__":
    unittest.main()
