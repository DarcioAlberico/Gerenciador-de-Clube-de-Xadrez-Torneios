"""Registro 260 (proibição arbitral) — jogador e equipe por uma regra só."""
from __future__ import annotations

import unittest

from src.services.federation_exporters.trf25 import prohibited_pairing_records_260
from src.services.federation_exporters.trf25_records import record_260


class Registro260Test(unittest.TestCase):
    def test_jogador_e_equipe_viram_o_mesmo_registro(self) -> None:
        numeros = {10: 3, 20: 1, 30: 2}
        for prefixo in ("player", "team"):
            with self.subTest(prefixo=prefixo):
                proibicoes = [
                    {f"{prefixo}_a_id": 10, f"{prefixo}_b_id": 20, "first_round": 2, "last_round": 4},
                    # last_round 0 = até a última rodada; first_round ausente = 1
                    {f"{prefixo}_a_id": 30, f"{prefixo}_b_id": 10, "last_round": 0},
                ]
                self.assertEqual(
                    [record_260(2, 4, [1, 3]), record_260(1, 7, [2, 3])],
                    prohibited_pairing_records_260(proibicoes, numeros, prefixo, 7),
                )

    def test_par_fora_do_export_ou_com_numero_repetido_fica_fora(self) -> None:
        numeros = {10: 3, 20: 3, 30: 2}
        proibicoes = [
            {"player_a_id": 10, "player_b_id": 99},  # 99 não está no export
            {"player_a_id": 10, "player_b_id": 20},  # mesmo número
        ]
        self.assertEqual([], prohibited_pairing_records_260(proibicoes, numeros, "player", 5))

    def test_sem_proibicao_sem_registro(self) -> None:
        self.assertEqual([], prohibited_pairing_records_260([], {1: 1}, "team", 5))
