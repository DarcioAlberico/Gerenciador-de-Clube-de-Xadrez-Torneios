"""RG2-41 — o log de falha do Gacrux não leva o TRF com nomes e IDs.

Antes: quando o verificador falhava, ou quando a saída do motor era recusada
(RGS-19), o log recebia o TRF de entrada inteiro — nome, nascimento, FIDE ID de
cada jogador, num arquivo de log que circula em pedido de suporte.

Agora: o TRF fica numa cópia privada, na pasta de dados do usuário, e o log
leva só o hash e o caminho dela. O caso continua reproduzível (RGS-19).
"""
from __future__ import annotations

import ast
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.services.constants import AppError
from src.services.pairing import gacrux_engine
from src.services.pairing.gacrux_engine import GacruxEngine

TRF = "012 Torneio\n001    1 m    Fulano de Tal                     1800 BRA    12345678 2010/01/01\n"


class LogDoVerificadorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pasta = tempfile.TemporaryDirectory()
        self.entrada = Path(self.pasta.name) / "check.trf"
        self.entrada.write_text(TRF, encoding="utf-8")
        self.diagnostico = Path(self.pasta.name) / "diagnostico"

    def tearDown(self) -> None:
        self.pasta.cleanup()

    def test_falha_do_verificador_loga_hash_e_caminho_sem_nomes(self) -> None:
        falha = subprocess.CompletedProcess(args=[], returncode=2, stdout="", stderr="Error reading file")
        with mock.patch.object(gacrux_engine.subprocess, "run", return_value=falha), \
                mock.patch.object(gacrux_engine, "diagnostics_dir", return_value=self.diagnostico), \
                self.assertLogs(gacrux_engine.logger, "ERROR") as log, \
                self.assertRaises(AppError):
            GacruxEngine._run_checker(["x"], Path(self.pasta.name) / "saida.json", 3, self.entrada)

        texto = "\n".join(log.output)
        self.assertNotIn("Fulano", texto)
        self.assertNotIn("12345678", texto)
        resumo = hashlib.sha256(self.entrada.read_bytes()).hexdigest()
        self.assertIn(resumo[:16], texto)
        (copia,) = self.diagnostico.glob("*.trf")
        self.assertIn(str(copia), texto)
        self.assertEqual(self.entrada.read_bytes(), copia.read_bytes(), "o caso continua reproduzível")

    def test_a_pasta_de_diagnostico_nao_cresce_sem_fim(self) -> None:
        with mock.patch.object(gacrux_engine, "diagnostics_dir", return_value=self.diagnostico):
            for indice in range(gacrux_engine.DIAGNOSTIC_TRF_KEEP + 5):
                self.entrada.write_text(TRF + f"# {indice}\n", encoding="utf-8")
                gacrux_engine.keep_trf_for_diagnosis(self.entrada)
        self.assertEqual(gacrux_engine.DIAGNOSTIC_TRF_KEEP, len(list(self.diagnostico.glob("*.trf"))))


class NenhumLogComOTrfTest(unittest.TestCase):
    def test_nenhuma_chamada_de_log_le_o_arquivo(self) -> None:
        arvore = ast.parse(Path(gacrux_engine.__file__).read_text(encoding="utf-8"))
        achados = []
        for no in ast.walk(arvore):
            if (
                isinstance(no, ast.Call)
                and isinstance(no.func, ast.Attribute)
                and isinstance(no.func.value, ast.Name)
                and no.func.value.id == "logger"
            ):
                for dentro in ast.walk(no):
                    if isinstance(dentro, ast.Attribute) and dentro.attr in {"read_text", "read_bytes"}:
                        achados.append(no.lineno)
        self.assertEqual([], achados)


if __name__ == "__main__":
    unittest.main()
