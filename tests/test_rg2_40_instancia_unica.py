"""RG2-40 — dois Albericus abertos no mesmo banco: o segundo é recusado com mensagem clara.

Antes: nada impedia abrir o programa duas vezes. As duas janelas gravavam no
mesmo arquivo, cada uma com a sua tela desatualizada — e o ``BEGIN IMMEDIATE``
de uma fazia a outra esbarrar no ``busy_timeout``.

Agora: o programa trava ``<banco>.lock`` ao abrir, com uma trava do sistema
operacional (``msvcrt.locking`` no Windows). A trava some com o processo: uma
trava deixada por um processo que morreu é retomada sem pergunta.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from src.core.instance_lock import InstanceLock, InstanceLockedError

RAIZ = Path(__file__).resolve().parents[1]


def _segurar_em_outro_processo(banco: Path) -> tuple[subprocess.Popen, int]:
    """Outro processo segura a trava; devolve o processo e o PID que ele gravou."""
    codigo = textwrap.dedent(
        f"""
        import os, sys, time
        sys.path.insert(0, {str(RAIZ)!r})
        from src.core.instance_lock import InstanceLock
        trava = InstanceLock({str(banco)!r})
        trava.acquire()
        print(os.getpid(), flush=True)
        time.sleep(30)
        """
    )
    # O python.exe do venv é só um lançador: matá-lo deixa o interpretador vivo
    # mais um instante, com o arquivo da trava aberto, e a pasta não apagava.
    interpretador = getattr(sys, "_base_executable", sys.executable)
    processo = subprocess.Popen([interpretador, "-c", codigo], stdout=subprocess.PIPE, text=True)
    assert processo.stdout is not None
    with processo.stdout:
        pid = int(processo.stdout.readline().strip())
    assert pid == processo.pid, "o processo morto tem de ser o que segura a trava"
    return processo, pid


class InstanciaUnicaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pasta = tempfile.TemporaryDirectory()
        self.banco = Path(self.pasta.name) / "albericus.db"

    def tearDown(self) -> None:
        self.pasta.cleanup()

    def test_segunda_instancia_recebe_mensagem_clara(self) -> None:
        outro, pid = _segurar_em_outro_processo(self.banco)
        try:
            with self.assertRaises(InstanceLockedError) as erro:
                InstanceLock(self.banco).acquire()
            self.assertIn("já está aberto", str(erro.exception))
            self.assertIn(str(pid), str(erro.exception))
        finally:
            outro.kill()
            outro.wait(10)

    def test_trava_de_processo_morto_e_retomada(self) -> None:
        outro, _pid = _segurar_em_outro_processo(self.banco)
        outro.kill()
        outro.wait(10)
        self.assertTrue(Path(f"{self.banco}.lock").exists(), "o processo morto deixou o arquivo")
        trava = InstanceLock(self.banco)
        trava.acquire()
        trava.release()

    def test_soltar_e_pegar_de_novo(self) -> None:
        trava = InstanceLock(self.banco)
        trava.acquire()
        trava.release()
        outra = InstanceLock(self.banco)
        outra.acquire()
        try:
            with self.assertRaises(InstanceLockedError, msg="depois de pegar de novo, a trava vale"):
                InstanceLock(self.banco).acquire()
        finally:
            outra.release()


class AberturaDaJanelaTest(unittest.TestCase):
    def test_com_outra_janela_aberta_avisa_e_nao_abre(self) -> None:
        import app

        erro = InstanceLockedError("O Albericus já está aberto com este banco de dados (processo 1).")
        with mock.patch.object(InstanceLock, "acquire", side_effect=erro),                 mock.patch.object(app, "_show_already_open") as aviso,                 mock.patch("src.ui.app.AlbericusApp") as janela:
            self.assertEqual(1, app.main([]))
        aviso.assert_called_once_with(str(erro))
        janela.assert_not_called()

    def test_a_trava_e_solta_quando_a_janela_fecha(self) -> None:
        import app

        with mock.patch.object(InstanceLock, "acquire"),                 mock.patch.object(InstanceLock, "release") as soltar,                 mock.patch("src.ui.app.AlbericusApp"):
            self.assertEqual(0, app.main([]))
        soltar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
