"""RG2-41 — a lista CBX baixada não é versionada.

``Listas Jogadores CBX/ListaJogadoresEmDiaCBX.xls`` tem nome, nascimento e ID
de milhares de jogadores e estava no repositório, que é público. Agora ela é
ignorada e saiu do índice; o arquivo continua no disco de quem o baixou.

O histórico antigo ainda contém o arquivo: limpá-lo reescreve a ``main`` de um
repositório público — decisão **D6**, do dono.
"""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git") and (RAIZ / ".git").exists(), "sem checkout git")
class ListaCbxForaDoGitTest(unittest.TestCase):
    def _git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True).stdout

    def test_nenhuma_lista_cbx_no_indice(self) -> None:
        self.assertEqual("", self._git("ls-files", "Listas Jogadores CBX").strip())

    def test_a_lista_baixada_e_ignorada(self) -> None:
        resultado = subprocess.run(
            ["git", "check-ignore", "-q", "Listas Jogadores CBX/ListaJogadoresEmDiaCBX.xls"], cwd=RAIZ
        )
        self.assertEqual(0, resultado.returncode)


if __name__ == "__main__":
    unittest.main()
