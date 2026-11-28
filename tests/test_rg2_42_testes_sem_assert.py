"""RG2-42 — teste que não confere nada não é teste.

Três testes (``test_column_layouts``, ``test_core_org04``,
``test_ui_rgs28_scaling``) só chamavam o código: passariam com qualquer função
que não levantasse. Esta varredura reprova a função ``test_*`` que não tem
``assert``, ``self.assert*``, ``pytest.raises``/``fail``/``skip`` nem
``self.fail``/``skipTest`` — direto ou num auxiliar do mesmo módulo que ela
chama (``self._recusa(...)``, ``_conferir(...)``).

Isentos: nenhum. Se um teste precisar ficar sem conferência explícita, entra em
``ISENTOS`` com o motivo, e a lista só encolhe.
"""
from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

PASTA = Path(__file__).resolve().parent

#: ``arquivo::função`` → motivo.
ISENTOS: dict[str, str] = {}

_CONFERENCIAS = {"fail", "skipTest", "raises", "warns", "skip", "deprecated_call"}


def _nome_chamado(no: ast.Call) -> str:
    alvo = no.func
    if isinstance(alvo, ast.Attribute):
        return alvo.attr
    if isinstance(alvo, ast.Name):
        return alvo.id
    return ""


def _confere_direto(funcao: ast.AST) -> bool:
    for no in ast.walk(funcao):
        if isinstance(no, ast.Assert):
            return True
        if isinstance(no, ast.Call):
            nome = _nome_chamado(no)
            if nome.startswith("assert") or nome in _CONFERENCIAS:
                return True
    return False


def _chamados(funcao: ast.AST) -> set[str]:
    return {_nome_chamado(no) for no in ast.walk(funcao) if isinstance(no, ast.Call)}


def achar_testes_sem_conferencia(caminho: Path) -> list[str]:
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    funcoes = [no for no in ast.walk(arvore) if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))]
    conferem: set[str] = {f.name for f in funcoes if _confere_direto(f)}
    mudou = True
    while mudou:  # auxiliar que chama auxiliar que confere também confere
        mudou = False
        for funcao in funcoes:
            if funcao.name not in conferem and _chamados(funcao) & conferem:
                conferem.add(funcao.name)
                mudou = True

    return sorted(
        f"{caminho.name}::{funcao.name}"
        for funcao in funcoes
        if funcao.name.startswith("test") and funcao.name not in conferem
    )


class TestesSemConferenciaTest(unittest.TestCase):
    def test_todo_teste_confere_alguma_coisa(self) -> None:
        achados = [
            achado
            for caminho in sorted(PASTA.glob("test_*.py"))
            for achado in achar_testes_sem_conferencia(caminho)
            if achado not in ISENTOS
        ]
        self.assertEqual([], achados)

    def test_a_varredura_pega_o_teste_que_so_chama(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "test_falso.py"
            arquivo.write_text(
                "class T:\n"
                "    def _ajuda(self):\n        assert True\n"
                "    def test_chama_ajuda(self):\n        self._ajuda()\n"
                "    def test_so_chama(self):\n        print(1)\n",
                encoding="utf-8",
            )
            self.assertEqual(["test_falso.py::test_so_chama"], achar_testes_sem_conferencia(arquivo))

    def test_isentos_ainda_existem(self) -> None:
        """A lista só encolhe: isento que sumiu ou passou a conferir sai dela."""
        presentes = {
            achado for caminho in sorted(PASTA.glob("test_*.py")) for achado in achar_testes_sem_conferencia(caminho)
        }
        self.assertEqual(set(), set(ISENTOS) - presentes)


if __name__ == "__main__":
    unittest.main()
