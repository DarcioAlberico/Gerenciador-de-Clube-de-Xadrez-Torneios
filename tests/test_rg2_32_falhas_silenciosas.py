"""RG2-32 — falhas silenciosas que o teste do RGS-32 não pegava.

Cada caso aqui era um ``except`` que trocava o erro por um valor "normal" —
uma rodada a menos no pacote, o padrão no lugar da escolha do árbitro, um
zero no lugar do rating — sem que ninguém visse. O aceite de cada linha da
espec observa o aviso: ``assertLogs``, ``warnings`` do retorno ou ``AppError``.
"""
from __future__ import annotations

import io
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from src.services import access_export
from src.services.constants import AppError
from src.services.pairing.arbitration import issue_matches_round
from src.services.pairing.tiebreak_criteria import read_player_tiebreak_sequence, read_team_tiebreak_sequence
from src.services.rating import regulation_for
from src.services.rating.kfactor import DEFAULT, OVERRIDE, k_factor
from tests.support.core_service_base import CoreServiceTestCase
from tests.test_core_fed05 import CABECALHO, _linha


class PacoteAccessTest(CoreServiceTestCase):
    """``export_access`` tirava a rodada que falhava do pacote, calado."""

    def test_rodada_que_falha_vira_aviso_e_log(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)

        def falha_na_primeira(round_id: int):
            raise AppError("Rodada não encontrada.")

        with mock.patch.object(self.export_service, "_pairings_section", side_effect=falha_na_primeira):
            with self.assertLogs("src.services.export_federation", level="WARNING") as logs:
                resultado = self.export_service.export_access(self.tournament_id, self.temp_dir.name)
        self.assertIn("Rodada 1", " ".join(resultado["warnings"]))
        self.assertIn("Rodada não encontrada", " ".join(resultado["warnings"]))
        self.assertTrue(any("rodada 1" in linha.lower() for linha in logs.output))

    def test_erro_inesperado_nao_e_engolido(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        with mock.patch.object(self.export_service, "_pairings_section", side_effect=KeyError("number")):
            with self.assertRaises(KeyError):
                self.export_service.export_access(self.tournament_id, self.temp_dir.name)

    def test_sem_falha_nao_ha_aviso(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        resultado = self.export_service.export_access(self.tournament_id, self.temp_dir.name)
        self.assertEqual([], resultado["warnings"])
        self.assertIn("Emparceiramentos", resultado["tables"])


class AccdbParcialTest(unittest.TestCase):
    """``write_accdb`` deixava o ``.accdb`` pela metade no disco e a conexão aberta."""

    def setUp(self) -> None:
        self.pasta = tempfile.TemporaryDirectory()
        self.destino = Path(self.pasta.name) / "torneio_access.accdb"
        self.conexao = mock.Mock()
        self.conexao.cursor.return_value.execute.side_effect = RuntimeError("disco cheio")
        destino = self.destino

        class Catalogo:
            def Create(self, _texto: str) -> None:  # noqa: N802 - nome da API ADOX
                destino.write_bytes(b"parcial")

        pyodbc = types.SimpleNamespace(
            drivers=lambda: ["Microsoft Access Driver (*.mdb, *.accdb)"],
            connect=lambda _texto: self.conexao,
        )
        win32com = types.ModuleType("win32com")
        client = types.ModuleType("win32com.client")
        client.Dispatch = lambda _nome: Catalogo()  # type: ignore[attr-defined]
        win32com.client = client  # type: ignore[attr-defined]
        self.modulos = mock.patch.dict(
            sys.modules, {"pyodbc": pyodbc, "win32com": win32com, "win32com.client": client}
        )
        self.modulos.start()

    def tearDown(self) -> None:
        self.modulos.stop()
        self.pasta.cleanup()

    def test_falha_no_meio_apaga_o_parcial_fecha_e_avisa(self) -> None:
        tabelas = {"Jogadores": (["Nome"], [["Ana"]])}
        with self.assertLogs("src.services.access_export", level="WARNING") as logs:
            gerado = access_export.write_accdb(tabelas, self.destino)
        self.assertFalse(gerado)
        self.assertFalse(self.destino.exists(), "o .accdb pela metade ficou no disco")
        self.conexao.close.assert_called_once()
        self.assertIn("disco cheio", " ".join(logs.output))

    def test_sem_driver_nao_avisa_nem_cria(self) -> None:
        with mock.patch.object(access_export, "access_driver_available", return_value=False):
            self.assertFalse(access_export.write_accdb({}, self.destino))
        self.assertFalse(self.destino.exists())


class SequenciaDeDesempateTest(CoreServiceTestCase):
    """Sequência gravada corrompida, ou com código desconhecido, virava o padrão calada."""

    def test_json_corrompido_devolve_o_descarte(self) -> None:
        leitura = read_player_tiebreak_sequence('["buchholz", ')
        self.assertEqual([], leitura.sequence)
        self.assertEqual(1, len(leitura.discards))
        self.assertIn("ilegível", leitura.discards[0])

    def test_codigo_desconhecido_e_repetido_sao_nomeados(self) -> None:
        leitura = read_player_tiebreak_sequence(["buchholz", "xyz", "buchholz", 7])
        self.assertEqual(["buchholz"], [item["code"] for item in leitura.sequence])
        texto = " | ".join(leitura.discards)
        self.assertIn("xyz", texto)
        self.assertIn("repetido", texto)
        self.assertEqual(3, len(leitura.discards))

    def test_pontos_tirados_de_proposito_nao_sao_descarte(self) -> None:
        self.assertEqual([], read_player_tiebreak_sequence(["points", "buchholz"]).discards)
        self.assertEqual([], read_team_tiebreak_sequence(["match_points"]).discards)
        self.assertEqual([], read_player_tiebreak_sequence("").discards)

    def test_classificacao_avisa_e_audita_uma_vez(self) -> None:
        self._create_players(4)
        self.db.save_tournament_settings(self.tournament_id, {"tiebreak_sequence": '["buchholz", "xyz"]'})
        with self.assertLogs("src.services.pairing_service", level="WARNING") as logs:
            self.service.standings(self.tournament_id)
            self.service.standings(self.tournament_id)
        self.assertIn("xyz", " ".join(logs.output))
        eventos = self.db.list_audit_events(self.tournament_id, action="tiebreak_sequence_discarded")
        self.assertEqual(1, len(eventos), "uma vez por sequência gravada, não a cada classificação")
        self.assertIn("xyz", str(eventos[0]))

    def test_classificacao_de_equipes_tambem_avisa(self) -> None:
        self.db.save_tournament_settings(self.tournament_id, {"team_tiebreak_sequence": "{quebrado"})
        with self.assertLogs("src.services.pairing_service", level="WARNING"):
            self.service.team_standings(self.tournament_id)
        self.assertTrue(self.db.list_audit_events(self.tournament_id, action="tiebreak_sequence_discarded"))


class FederacoesEstrangeirasTest(CoreServiceTestCase):
    """JSON das federações corrompido sumia, e o próximo ``add`` sobrescrevia o que havia."""

    CHAVE = "foreign_rating_federations"
    CORROMPIDO = '{"POR": {"name": "Portugal"'

    def test_add_recusa_e_nao_sobrescreve(self) -> None:
        self.db.save_app_settings({self.CHAVE: self.CORROMPIDO})
        with self.assertRaisesRegex(AppError, "federações"):
            self.official_rating_service.add_foreign_federation("ESP", "Espanha")
        self.assertEqual(self.CORROMPIDO, self.db.get_app_settings()[self.CHAVE])

    def test_listar_avisa_e_segue_com_a_semente(self) -> None:
        self.db.save_app_settings({self.CHAVE: self.CORROMPIDO})
        with self.assertLogs("src.services.rating_service", level="WARNING"):
            registro = self.official_rating_service.list_foreign_federations()
        self.assertTrue(registro, "a semente continua valendo")

    def test_registro_limpo_continua_somando(self) -> None:
        self.official_rating_service.add_foreign_federation("ESP", "Espanha")
        self.official_rating_service.add_foreign_federation("AND", "Andorra")
        registro = self.official_rating_service.list_foreign_federations()
        self.assertEqual("Espanha", registro["ESP"]["name"])
        self.assertEqual("Andorra", registro["AND"]["name"])


FIDE_STANDARD = regulation_for("fide", "standard")


class FatorKDoCadastroTest(unittest.TestCase):
    """K do cadastro inválido voltava ao regulamento calado — e K negativo passava."""

    def test_k_ilegivel_avisa_na_origem(self) -> None:
        k, origem = k_factor(FIDE_STANDARD, 1800, k_override="quarenta")
        self.assertEqual(20, k)
        self.assertIn("inválido", origem)
        self.assertIn("quarenta", origem)

    def test_k_negativo_ou_absurdo_nao_vale(self) -> None:
        for valor in (-5, 0.5, 500):
            with self.subTest(valor=valor):
                k, origem = k_factor(FIDE_STANDARD, 1800, k_override=valor)
                self.assertEqual(20, k)
                self.assertIn("inválido", origem)

    def test_k_valido_continua_valendo(self) -> None:
        self.assertEqual((40, OVERRIDE), k_factor(FIDE_STANDARD, 1800, k_override=40))
        self.assertEqual((20, DEFAULT), k_factor(FIDE_STANDARD, 1800, k_override=None))
        self.assertEqual((20, DEFAULT), k_factor(FIDE_STANDARD, 1800, k_override=0))


class PendenciaComRodadaIlegivelTest(unittest.TestCase):
    """Pendência com ``round_id`` ilegível bloqueava todas as rodadas, sem log."""

    def test_vale_para_todas_mas_avisa(self) -> None:
        pendencia = {"round_id": "R3?", "source": "qr", "kind": "conflict"}
        with self.assertLogs("src.services.pairing.arbitration", level="WARNING") as logs:
            self.assertTrue(issue_matches_round(pendencia, 3))
        self.assertIn("R3?", " ".join(logs.output))

    def test_rodada_legivel_nao_avisa(self) -> None:
        with self.assertNoLogs("src.services.pairing.arbitration", level="WARNING"):
            self.assertTrue(issue_matches_round({"round_id": "3"}, 3))
            self.assertFalse(issue_matches_round({"round_id": 4}, 3))
            self.assertTrue(issue_matches_round({"round_id": None}, 3))


class QrDoSiteTest(CoreServiceTestCase):
    """O QR que não se gerava sumia do site: ``<img src=''>`` quebrado, sem aviso."""

    def test_qr_indisponivel_aparece_na_pagina_e_no_log(self) -> None:
        self._create_players(4)
        self.service.generate_next_round(self.tournament_id)
        qrcode = types.ModuleType("qrcode")
        qrcode.make = mock.Mock(side_effect=RuntimeError("sem PIL"))  # type: ignore[attr-defined]
        with mock.patch.dict(sys.modules, {"qrcode": qrcode}):
            with self.assertLogs("src.services.export_web", level="WARNING") as logs:
                indice = self.export_service.export_site(self.tournament_id, Path(self.temp_dir.name) / "site")
        html = indice.read_text(encoding="utf-8")
        self.assertIn("QR indisponível", html)
        self.assertNotIn("src=''", html)
        self.assertEqual(1, sum("QR" in linha for linha in logs.output), "um aviso por exportação, não por mesa")


class ListaFideComBytesIlegiveisTest(CoreServiceTestCase):
    """``errors="replace"`` trocava bytes ilegíveis por � no nome, calado."""

    def _zip(self, conteudo: bytes) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as arquivo:
            arquivo.writestr("players_list.txt", conteudo)
        return buffer.getvalue()

    def _importar(self, conteudo: bytes) -> dict:
        resposta = mock.MagicMock()
        resposta.__enter__.return_value.read.return_value = self._zip(conteudo)
        with mock.patch("urllib.request.urlopen", return_value=resposta):
            return self.official_rating_service.import_fide_list_from_url()

    def test_nome_com_byte_ilegivel_vira_aviso(self) -> None:
        linhas = [CABECALHO, _linha(nome="Silva, Joao"), _linha(fide_id="2900002", nome="Mu#ller, Ana")]
        conteudo = "\n".join(linhas).encode("utf-8").replace(b"#", bytes([0xFC]))  # ü em Latin-1: inválido em UTF-8
        resultado = self._importar(conteudo)
        self.assertEqual(2, resultado["imported"])
        self.assertTrue(any("ilegív" in erro for erro in resultado["errors"]), resultado["errors"])

    def test_lista_limpa_sem_aviso(self) -> None:
        conteudo = "\n".join([CABECALHO, _linha(nome="Müller, Ana")]).encode("utf-8")
        resultado = self._importar(conteudo)
        self.assertEqual([], resultado["errors"])


class NivelDoMembroImportadoTest(CoreServiceTestCase):
    """Nível de aprendizagem inexistente virava ``None`` calado na importação de membros."""

    def test_nivel_inexistente_importa_sem_nivel_e_avisa(self) -> None:
        resultado = self.import_service._import_member_rows(
            [(2, {"nome": "Ana Souza", "nivel": "Faixa Roxa"}), (3, {"nome": "Bia Lima", "nivel_id": "999"})]
        )
        self.assertEqual(2, resultado["imported"])
        texto = " | ".join(resultado["errors"])
        self.assertIn("Linha 2", texto)
        self.assertIn("Faixa Roxa", texto)
        self.assertIn("Linha 3", texto)
        self.assertIn("999", texto)


class RatingOnlineDoMembroTest(CoreServiceTestCase):
    """Rating online digitado inválido virava 0 calado no cadastro de membro."""

    def test_rating_online_ilegivel_e_recusado(self) -> None:
        for campo in ("online_blitz_rating", "online_rapid_rating"):
            with self.subTest(campo=campo), self.assertRaisesRegex(AppError, "online"):
                self.member_service.create_member({"name": "Ana", campo: "mil e duzentos"})

    def test_rating_online_valido_e_gravado(self) -> None:
        membro_id = self.member_service.create_member({"name": "Ana", "online_blitz_rating": "1450"})
        self.assertEqual(1450, self.db.get_member(membro_id)["online_blitz_rating"])


class PerfisDeMapeamentoTest(CoreServiceTestCase):
    """Achado no caminho, mesma forma do RG2-32: perfis ilegíveis sumiam e o próximo salvar apagava."""

    CHAVE = "import_mapping_profiles"
    CORROMPIDO = '{"Forms 2025": {"name": "NOME"'

    def test_salvar_e_excluir_recusam_e_nao_sobrescrevem(self) -> None:
        self.db.save_app_settings({self.CHAVE: self.CORROMPIDO})
        with self.assertRaisesRegex(AppError, "perfis"):
            self.import_service.save_mapping_profile("Forms 2026", {"name": "NOME"})
        with self.assertRaisesRegex(AppError, "perfis"):
            self.import_service.delete_mapping_profile("Forms 2025")
        self.assertEqual(self.CORROMPIDO, self.db.get_app_settings()[self.CHAVE])

    def test_listar_avisa(self) -> None:
        self.db.save_app_settings({self.CHAVE: self.CORROMPIDO})
        with self.assertLogs("src.services.import_service", level="WARNING"):
            self.assertEqual({}, self.import_service.list_mapping_profiles())


if __name__ == "__main__":
    unittest.main()
