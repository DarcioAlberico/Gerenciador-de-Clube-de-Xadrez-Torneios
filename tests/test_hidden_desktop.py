"""O executor em área de trabalho oculta: nada do que ele roda aparece na tela."""
from __future__ import annotations

import subprocess
import sys
import textwrap
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EXECUTOR = RAIZ / "scripts" / "hidden_desktop.py"

_DIZ_A_AREA = """
    import win32api, win32con, win32service
    area = win32service.GetThreadDesktop(win32api.GetCurrentThreadId())
    print(win32service.GetUserObjectInformation(area, win32con.UOI_NAME))
"""


def _rodar(codigo: str, *opcoes: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EXECUTOR), *opcoes, sys.executable, "-c", textwrap.dedent(codigo)],
        capture_output=True,
        text=True,
        timeout=60,
    )


@unittest.skipUnless(sys.platform == "win32", "área de trabalho oculta só existe no Windows")
class HiddenDesktopTest(unittest.TestCase):
    def test_comando_roda_fora_da_area_do_usuario(self) -> None:
        saida = _rodar(_DIZ_A_AREA)

        self.assertEqual(saida.returncode, 0, saida.stderr)
        self.assertTrue(saida.stdout.strip().startswith("albericus_oculta_"), saida.stdout)

    def test_processo_filho_herda_a_area_oculta(self) -> None:
        neto = textwrap.dedent(_DIZ_A_AREA)
        saida = _rodar(f"import subprocess, sys; subprocess.run([sys.executable, '-c', {neto!r}], check=True)")

        self.assertTrue(saida.stdout.strip().startswith("albericus_oculta_"), saida.stdout + saida.stderr)

    def test_devolve_o_codigo_e_o_erro_do_comando(self) -> None:
        saida = _rodar("import sys; print('quebrou', file=sys.stderr); sys.exit(7)")

        self.assertEqual(saida.returncode, 7)
        self.assertIn("quebrou", saida.stderr)

    def test_tempo_esgotado_mata_o_comando(self) -> None:
        inicio = time.monotonic()
        saida = _rodar("import time; time.sleep(45)", "--timeout", "2")

        self.assertEqual(saida.returncode, 124)
        self.assertLess(time.monotonic() - inicio, 30)


if __name__ == "__main__":
    unittest.main()
