"""RGS-32 + RG2-32: nenhum ``except`` engole erro em silêncio sem dizer por quê.

Havia ~67 ``except Exception: pass`` em ``src/``. O RGS-32 fez cada um virar
``logger.debug(..., exc_info=True)`` ou ficar com o ``pass`` e um comentário.
O RG2-32 achou o que esse teste não pegava: o ``except`` que devolve um valor
"normal" (``return None/[]/{}/0/False/""``) ou pula o item (``continue``) é o
mesmo silêncio — e "um comentário qualquer" (``# pragma: no cover``) passava.

A regra: um ``except`` cujo corpo é só ``pass``, ``continue`` ou ``return`` de
valor vazio precisa, na linha do ``except``, na do corpo ou entre as duas, da
justificativa de forma fixa::

    except ValueError:  # silencioso: <por quê> (<quem trata>)

``src/services/pairing/gacrux/`` é código vendorizado e fica de fora.
"""
from __future__ import annotations

import ast
import io
import re
import tokenize
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src"
VENDORIZADO = SRC / "services" / "pairing" / "gacrux"

# `silencioso: <por quê> (<quem trata>)` — o parêntese final é obrigatório e
# não pode ser vazio: é ele que diz quem lida com a consequência do silêncio.
JUSTIFICATIVA = re.compile(r"silencioso:\s*\S.*\(\s*[^()\s][^()]*\)\s*$")


def _comentarios(fonte: str) -> dict[int, str]:
    return {
        token.start[0]: token.string
        for token in tokenize.generate_tokens(io.StringIO(fonte).readline)
        if token.type == tokenize.COMMENT
    }


def _vazio(valor: ast.expr | None) -> bool:
    if valor is None:
        return True
    if isinstance(valor, ast.Constant):
        return valor.value is None or (valor.value in (0, False, "") and not isinstance(valor.value, float))
    if isinstance(valor, (ast.List, ast.Tuple, ast.Set)):
        return not valor.elts
    if isinstance(valor, ast.Dict):
        return not valor.keys
    return False


def corpo_silencioso(corpo: list[ast.stmt]) -> bool:
    """Só ``pass``, só ``continue`` ou só ``return`` de valor vazio."""
    if len(corpo) != 1:
        return False
    unico = corpo[0]
    if isinstance(unico, (ast.Pass, ast.Continue)):
        return True
    return isinstance(unico, ast.Return) and _vazio(unico.value)


def silencios_sem_justificativa(fonte: str, nome: str) -> list[str]:
    """``nome:linha`` de cada ``except`` silencioso sem a justificativa de forma fixa."""
    comentarios = _comentarios(fonte)
    achados: list[str] = []
    for no in ast.walk(ast.parse(fonte)):
        if not isinstance(no, ast.ExceptHandler) or not corpo_silencioso(no.body):
            continue
        faixa = range(no.lineno, no.body[0].lineno + 1)
        if not any(JUSTIFICATIVA.search(comentarios.get(linha, "")) for linha in faixa):
            achados.append(f"{nome}:{no.lineno}")
    return achados


def _arquivos() -> list[Path]:
    return [p for p in sorted(SRC.rglob("*.py")) if VENDORIZADO not in p.parents]


class SemFalhaSilenciosaTest(unittest.TestCase):
    def test_src_nao_tem_except_silencioso_sem_justificativa(self) -> None:
        achados: list[str] = []
        for arquivo in _arquivos():
            nome = arquivo.relative_to(RAIZ).as_posix()
            achados.extend(silencios_sem_justificativa(arquivo.read_text(encoding="utf-8"), nome))
        self.assertEqual(
            [],
            achados,
            f"{len(achados)} except silencioso sem '# silencioso: <por quê> (<quem trata>)':\n" + "\n".join(achados),
        )

    def test_varre_src_e_pula_o_vendorizado(self) -> None:
        arquivos = _arquivos()
        self.assertGreater(len(arquivos), 100)
        self.assertFalse([p for p in arquivos if "gacrux" in p.parent.name])


class RegraTest(unittest.TestCase):
    OK = "  # silencioso: arquivo some no shutdown (nada a tratar)"

    def _achados(self, fonte: str) -> list[str]:
        return silencios_sem_justificativa(fonte, "x.py")

    def test_pass_sem_comentario_reprova(self) -> None:
        self.assertEqual(["x.py:3"], self._achados("try:\n    f()\nexcept Exception:\n    pass\n"))

    def test_except_nu_numa_linha_reprova(self) -> None:
        self.assertEqual(["x.py:3"], self._achados("try:\n    f()\nexcept: pass\n"))

    def test_return_vazio_e_continue_reprovam(self) -> None:
        corpos = ("return", "return None", "return []", "return {}", "return 0", "return False", 'return ""', "continue")
        for corpo in corpos:
            with self.subTest(corpo=corpo):
                fonte = f"for x in y:\n    try:\n        f()\n    except ValueError:\n        {corpo}\n"
                self.assertEqual(["x.py:4"], self._achados(fonte))

    def test_return_com_valor_nao_e_silencio(self) -> None:
        for corpo in ("return default", "return 1", "return [x]", "return 0.5"):
            with self.subTest(corpo=corpo):
                self.assertEqual([], self._achados(f"try:\n    f()\nexcept ValueError:\n    {corpo}\n"))

    def test_forma_fixa_na_linha_do_except_passa(self) -> None:
        self.assertEqual([], self._achados(f"try:\n    f()\nexcept OSError:{self.OK}\n    pass\n"))

    def test_forma_fixa_na_linha_do_corpo_passa(self) -> None:
        self.assertEqual([], self._achados(f"try:\n    f()\nexcept OSError:\n    return None{self.OK}\n"))

    def test_forma_fixa_acima_do_corpo_passa(self) -> None:
        fonte = f"for x in y:\n    try:\n        f()\n    except OSError:\n      {self.OK}\n        continue\n"
        self.assertEqual([], self._achados(fonte))

    def test_forma_fixa_depois_de_pragma_passa(self) -> None:
        fonte = "try:\n    f()\nexcept OSError:  # pragma: no cover - silencioso: raro (nada a tratar)\n    pass\n"
        self.assertEqual([], self._achados(fonte))

    def test_comentario_qualquer_nao_justifica(self) -> None:
        comentarios = ("# arquivo some no shutdown", "# pragma: no cover", "# silencioso: sem quem trata", "# silencioso: x ()")
        for comentario in comentarios:
            with self.subTest(comentario=comentario):
                fonte = f"try:\n    f()\nexcept OSError:\n    pass  {comentario}\n"
                self.assertEqual(["x.py:3"], self._achados(fonte))

    def test_comentario_longe_nao_justifica(self) -> None:
        fonte = f"#{self.OK}\ntry:\n    f()\nexcept OSError:\n    pass\n"
        self.assertEqual(["x.py:4"], self._achados(fonte))

    def test_corpo_com_log_passa(self) -> None:
        fonte = "try:\n    f()\nexcept OSError:\n    logger.debug('x', exc_info=True)\n"
        self.assertEqual([], self._achados(fonte))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
