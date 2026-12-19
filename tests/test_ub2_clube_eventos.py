"""Sincronizar o torneio no calendário não desfaz o que foi editado no evento."""
from __future__ import annotations

from tests.support.core_service_base import CoreServiceTestCase


class SincronizarTorneioTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.torneio = self.db.create_tournament(
            "Aberto", start_date="2999-01-10", location="Salão", rounds_count=3
        )
        self.evento = self.event_service.sync_tournament_event(self.torneio)

    def _editar(self, **campos: object) -> None:
        self.event_service.save_event({**self.db.get_club_event(self.evento), **campos}, self.evento)

    def _mudar_torneio(self, **campos: object) -> None:
        with self.db.connect() as conexao:
            colunas = ", ".join(f"{campo} = ?" for campo in campos)
            conexao.execute(f"UPDATE tournaments SET {colunas} WHERE id = ?", (*campos.values(), self.torneio))

    def _sincronizado(self) -> dict:
        self.assertEqual(self.evento, self.event_service.sync_tournament_event(self.torneio))
        return self.db.get_club_event(self.evento)

    def test_horario_notas_e_cancelamento_ficam(self) -> None:
        self._editar(start_time="09:00", end_time="18:00", notes="Levar relógio", status="canceled")
        self._mudar_torneio(name="Aberto 2999", start_date="2999-02-01", location="Ginásio")
        evento = self._sincronizado()
        self.assertEqual(
            ("09:00", "18:00", "Levar relógio", "canceled"),
            (evento["start_time"], evento["end_time"], evento["notes"], evento["status"]),
        )
        self.assertEqual(
            ("Aberto 2999", "2999-02-01", "Ginásio"), (evento["title"], evento["event_date"], evento["location"])
        )
        self.assertEqual([], self.event_service.upcoming_events())

    def test_torneio_sem_data_nem_local_nao_apaga_os_do_evento(self) -> None:
        self._mudar_torneio(start_date="", location="")
        evento = self._sincronizado()
        self.assertEqual(("2999-01-10", "Salão"), (evento["event_date"], evento["location"]))

    def test_torneio_que_comecou_confirma_so_o_planejado(self) -> None:
        self._mudar_torneio(status="running")
        self.assertEqual("confirmed", self._sincronizado()["status"])
        self._editar(status="done")
        self.assertEqual("done", self._sincronizado()["status"])
