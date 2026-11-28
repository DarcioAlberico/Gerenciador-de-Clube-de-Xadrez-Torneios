"""RG2-40 — o nome de quem enviou pelo QR tem teto de 80 caracteres.

O campo vem do formulário público do celular, sem limite: um envio podia
gravar megabytes no banco e na auditoria.
"""
from __future__ import annotations

from src.services.qr_result_service import SUBMITTER_MAX_LENGTH
from tests.support.core_service_base import CoreServiceTestCase


class NomeDeQuemEnviouTest(CoreServiceTestCase):
    def test_nome_comprido_e_cortado_em_80(self) -> None:
        self._create_players(2)
        rodada = self.service.generate_next_round(self.tournament_id)
        mesa = self.db.get_pairings_for_round(int(rodada["id"]))[0]
        token = self.qr_result_service.result_url_for_pairing(self.tournament_id, int(mesa["id"]))["token"]

        envio = self.qr_result_service.submit_result(token, "1-0", submitter="x" * 5000)

        self.assertEqual(80, SUBMITTER_MAX_LENGTH)
        self.assertEqual("x" * SUBMITTER_MAX_LENGTH, envio["submitter"])
        (evento,) = self.db.list_audit_events(self.tournament_id, action="result_submitted")
        self.assertNotIn("x" * 81, str(evento))
