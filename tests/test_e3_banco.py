"""Etapa 3 da ub-mode: o que o banco faz ao ler, ao abrir e ao apagar."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from unittest import mock

from src.core.database import Database
from src.domain.dates import DateError
from src.services.dashboard_service import CommunicationService
from src.services.date_review import dates_to_review, normalize_legacy_dates
from src.services.library import LibraryService
from tests.support.core_service_base import CoreServiceTestCase


class _Caso(CoreServiceTestCase):
    def _reabrir(self) -> Database:
        return Database(self.db.db_path, backup_dir=self.backup_dir)

    def _executar(self, sql: str, *params: object) -> None:
        with self.db.connect() as conexao:
            conexao.execute(sql, params)


class LeituraNaoEsperaEscritaTest(_Caso):
    """RGS-08: durante uma importação longa, abrir o torneio não pode dar "database is locked"."""

    def setUp(self) -> None:
        super().setUp()
        self.escritor = sqlite3.connect(self.db.db_path, isolation_level=None)

    def tearDown(self) -> None:
        self.escritor.close()
        super().tearDown()

    def _ocupar_o_banco(self) -> None:
        self.escritor.execute("BEGIN IMMEDIATE")

    def test_ajustes_do_torneio(self) -> None:
        self._ocupar_o_banco()
        ajustes = self.db.get_tournament_settings(self.tournament_id)
        self.assertEqual(self.tournament_id, ajustes["tournament_id"])

    def test_agenda_das_rodadas(self) -> None:
        self._ocupar_o_banco()
        agenda = self.db.list_round_schedule(self.tournament_id)
        self.assertEqual([1, 2, 3, 4, 5], [linha["round_number"] for linha in agenda])

    def test_o_que_falta_ainda_e_criado(self) -> None:
        self._executar("DELETE FROM tournament_settings WHERE tournament_id = ?", self.tournament_id)
        self._executar("DELETE FROM round_schedule WHERE round_number IN (2, 5)")
        self.assertIsNotNone(self.db.get_tournament_settings(self.tournament_id))
        self.assertEqual(5, len(self.db.list_round_schedule(self.tournament_id)))


class DatasDoClubeTest(_Caso):
    """Data gravada por versão antiga em dd/mm/aaaa vira ISO, ou aparece em "Datas a revisar"."""

    def test_despesa_antiga_volta_ao_resumo_do_mes(self) -> None:
        agora = self.db.now()
        for data, valor in (("05/11/2026", 800.0), ("31/02/2026", 10.0)):
            self.db._insert(
                "financial_transactions",
                {
                    "type": "expense", "amount": valor, "transaction_date": data, "description": "Aluguel",
                    "created_at": agora, "updated_at": agora,
                },
            )
        resultado = normalize_legacy_dates(self.db)
        self.assertEqual(1, resultado.converted)
        novembro = self.finance_service.list_transactions("2026-11-01", "2026-11-30")
        self.assertEqual([800.0], [linha["amount"] for linha in novembro])
        self.assertEqual(["31/02/2026"], [item.value for item in dates_to_review(self.db)])

    def test_presenca_titulo_e_saida(self) -> None:
        socio = self.db.create_member("Ana")
        self._executar("UPDATE members SET departure_date = '01/02/2026' WHERE id = ?", socio)
        self.db.create_member_presence(socio, "03/02/2026", "aula")
        self.db.create_member_title(socio, "MF", "04/02/2026", "FIDE")
        self.assertEqual(3, normalize_legacy_dates(self.db).converted)
        self.assertEqual("2026-02-01", self.db.get_member(socio)["departure_date"])
        self.assertEqual("2026-02-03", self.db.list_member_presences(socio)[0]["presence_date"])
        self.assertEqual("2026-02-04", self.db.list_member_titles(socio)[0]["date_earned"])


class DataNovaGravadaEmIsoTest(_Caso):
    """As telas que ordenam ou filtram por data recebem ISO, não o texto digitado."""

    def test_presenca_e_titulo(self) -> None:
        socio = self.db.create_member("Ana")
        self.member_service.register_presence(socio, "03/02/2026", "aula")
        self.member_service.add_title(socio, "MF", "2019", "FIDE")
        self.assertEqual("2026-02-03", self.member_service.list_presences(socio)[0]["presence_date"])
        self.assertEqual("2019", self.member_service.list_titles(socio)[0]["date_earned"])

    def test_o_que_nao_e_data_e_recusado(self) -> None:
        socio = self.db.create_member("Ana")
        with self.assertRaises(DateError):
            self.member_service.register_presence(socio, "31/02/2026", "aula")


class AvisoDoMuralTest(_Caso):
    def setUp(self) -> None:
        super().setUp()
        self.mural = CommunicationService(self.db)

    def _publicar(self, validade: str) -> None:
        self.mural.save_announcement({"title": "Simultânea", "content": "Sábado", "expiration_date": validade})

    def test_validade_brasileira(self) -> None:
        amanha, ontem = date.today() + timedelta(days=1), date.today() - timedelta(days=1)
        self._publicar(ontem.strftime("%d/%m/%Y"))
        self.assertEqual([], self.mural.get_active_announcements())
        self._publicar(amanha.strftime("%d/%m/%Y"))
        self.assertEqual([amanha.isoformat()], [a["expiration_date"] for a in self.mural.get_active_announcements()])

    def test_validade_que_nao_e_data_e_recusada(self) -> None:
        with self.assertRaises(DateError):
            self._publicar("semana que vem")
        self.assertEqual([], self.mural.get_active_announcements())


    def test_validade_antiga_em_iso_e_a_ilegivel_nao_vira_pendencia_sem_saida(self) -> None:
        with self.db.connect() as conexao:
            for validade in ("05/11/2026", "10/2026"):
                conexao.execute(
                    "INSERT INTO announcements (title, content, expiration_date, created_at, updated_at) "
                    "VALUES ('Aviso', '', ?, '', '')",
                    (validade,),
                )
        # O mural não edita aviso: pedir a correção seria uma cobrança eterna.
        self.assertEqual([], dates_to_review(self.db))
        normalize_legacy_dates(self.db)
        with self.db.connect() as conexao:
            validades = {linha[0] for linha in conexao.execute("SELECT expiration_date FROM announcements")}
        self.assertEqual({"2026-11-05", "10/2026"}, validades)


class EventosIguaisNoMesmoInstanteTest(_Caso):
    """O relógio do Windows repete a hora por vários instantes: ela não distingue dois eventos."""

    def test_correcao_e_relogio_repetidos_gravam_os_dois(self) -> None:
        torneio = self.db.create_tournament("Torneio")
        agora = datetime(2026, 12, 25, 10, 0, 0)
        with mock.patch(
            "src.core.database_sync_audit.datetime", create=True
        ) as relogio, mock.patch.object(
            self.db, "now", return_value="2026-12-25 10:00:00"
        ):
            relogio.now.return_value = agora
            for _ in range(2):
                self.db.create_audit_event("result_corrected", tournament_id=torneio, after={"r": "1-0"})
                self.db.create_clock_event(torneio, "time_warning", board_number=1)
        self.assertEqual(2, len(self.db.list_audit_events(torneio, action="result_corrected")))
        self.assertEqual(2, len(self.db.list_clock_events(torneio)))


class ApagarApostilaTest(_Caso):
    def test_a_turma_continua_com_o_registro_do_que_recebeu(self) -> None:
        biblioteca = LibraryService(self.db)
        turma = self.db.create_class(1, "Turma A")
        item = biblioteca.save_item({"title": "Mate em 2"})
        for nome in ("Apostila 1", "Apostila 2"):
            biblioteca.save_collection({"name": nome, "items": [item]})
        ids = {c["name"]: c["id"] for c in biblioteca.list_collections()}
        biblioteca.record_history(turma, collection_id=ids["Apostila 1"], notes="Entregue impresso")

        biblioteca.delete_collection(ids["Apostila 1"])

        self.assertEqual(["Mate em 2"], biblioteca.check_repetition(turma, collection_id=ids["Apostila 2"]))
        [envio] = biblioteca.list_history()
        self.assertEqual(("Turma A", "Mate em 2"), (envio["class_name"], envio["item_name"]))
        self.assertIn("Apostila 1", envio["notes"])
        self.assertIn("Entregue impresso", envio["notes"])


class ReabrirOProgramaTest(_Caso):
    """Abrir o programa não desfaz o que o usuário mudou, nem mexe em torneio encerrado."""

    def test_padrao_renomeado_nao_volta(self) -> None:
        niveis = {n["name"]: n["id"] for n in self.db.list_learning_levels()}
        self._executar("UPDATE learning_levels SET name = 'Peão' WHERE id = ?", niveis["Iniciante"])
        modelo = self.db.list_certificate_templates()[0]
        self._executar("UPDATE certificate_templates SET name = 'Do clube' WHERE id = ?", modelo["id"])
        antes = (len(niveis), len(self.db.list_certificate_templates()))
        reaberto = self._reabrir()
        self.assertEqual(antes, (len(reaberto.list_learning_levels()), len(reaberto.list_certificate_templates())))

    def test_padrao_novo_da_versao_ainda_chega(self) -> None:
        """Um banco que nunca recebeu certo padrão o recebe ao abrir."""
        self._executar("DELETE FROM learning_levels WHERE name = 'Iniciante'")
        self._executar("DELETE FROM app_settings")
        self.assertIn("Iniciante", [n["name"] for n in self._reabrir().list_learning_levels()])

    def test_torneio_encerrado_fica_como_estava(self) -> None:
        socia = self.db.create_member("Ana", member_type="socio", rating=1500)
        self.db.create_player_from_member(self.tournament_id, socia)
        antes = self.db.list_players(self.tournament_id)
        self.db.update_member(socia, member_type="visitante")
        self.assertEqual(antes, self._reabrir().list_players(self.tournament_id))
