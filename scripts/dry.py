"""Dryer: pares de funções parecidas demais (duplicação), com nota de 0 a 1.

Cada função vira uma sequência de tokens normalizada — nome vira ``N``, texto
vira ``S``, número vira ``0``; palavra-chave e operador ficam —, e o par recebe
a razão de semelhança do ``difflib``. Nota 1,0 é cópia com outros nomes; o
alvo do ub-mode é eliminar o que der 0,8 ou mais.

Uso:
    uv run --extra dev python scripts/dry.py src/services/x.py [...]
        [--contra src] [--limite 0.8] [--min-tokens 40]

Os arquivos dados são comparados entre si e com todas as funções de
``--contra`` (padrão: ``src``, sem o motor Gacrux copiado da FIDE).

``--sql``: o texto que é SQL deixa de ser um ``S`` só e conta pela forma —
palavra-chave fica, nome de tabela ou coluna vira ``N``. Sem isso, todo
método de banco "abre conexão, executa, devolve linhas" dá 1,0 com qualquer
outro, por mais diferente que seja a consulta; com isso, só dá 1,0 a mesma
consulta sobre outra tabela.
"""
from __future__ import annotations

import argparse
import ast
import io
import keyword
import re
import sys
import tokenize
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FORA = ("src/services/pairing/gacrux/",)


@dataclass(frozen=True)
class Funcao:
    origem: str
    nome: str
    tokens: tuple[str, ...]


_SQL = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE)\b")
_PALAVRA_SQL = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|\?|[^\sA-Za-z_0-9]")
_CHAVES_SQL = frozenset(
    "SELECT INSERT INTO VALUES UPDATE SET DELETE FROM WHERE AND OR NOT NULL IS IN AS ON "
    "JOIN LEFT INNER OUTER GROUP BY ORDER HAVING LIMIT OFFSET DISTINCT COUNT SUM MAX MIN "
    "CASE WHEN THEN ELSE END EXISTS UNION ALL ASC DESC COLLATE NOCASE CONFLICT DO EXCLUDED "
    "COALESCE LIKE BETWEEN".split()
)


def _forma_do_sql(texto: str) -> list[str]:
    """Palavra-chave SQL fica (em maiúscula); nome vira N; pontuação e ? ficam."""
    saida: list[str] = []
    for palavra in _PALAVRA_SQL.findall(texto):
        if palavra.upper() in _CHAVES_SQL:
            saida.append(palavra.upper())
        elif palavra[0].isalpha() or palavra[0] == "_":
            saida.append("N")
        else:
            saida.append(palavra)
    return saida


def normalizar(fonte: str, sql: bool = False) -> tuple[str, ...]:
    """Tokens da função sem nomes, textos e números — só a forma."""
    saida: list[str] = []
    for tok in tokenize.generate_tokens(io.StringIO(fonte).readline):
        if tok.type in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            continue
        if tok.type == tokenize.NAME:
            saida.append(tok.string if keyword.iskeyword(tok.string) else "N")
        elif tok.type == tokenize.STRING:
            if sql and _SQL.search(tok.string):
                saida.extend(_forma_do_sql(tok.string))
            else:
                saida.append("S")
        elif tok.type == tokenize.NUMBER:
            saida.append("0")
        elif tok.string:
            saida.append(tok.string)
    return tuple(saida)


def semelhanca(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def funcoes(arquivo: Path, min_tokens: int, sql: bool = False) -> list[Funcao]:
    fonte = arquivo.read_text(encoding="utf-8")
    try:
        arvore = ast.parse(fonte)
    except SyntaxError:
        return []
    nome = arquivo.resolve().relative_to(RAIZ).as_posix() if arquivo.resolve().is_relative_to(RAIZ) else str(arquivo)
    saida: list[Funcao] = []
    for no in ast.walk(arvore):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        corpo = no.body[1:] if ast.get_docstring(no) else no.body
        if not corpo:
            continue
        trecho = "\n".join(ast.unparse(c) for c in corpo)
        try:
            tokens = normalizar(trecho, sql)
        except (tokenize.TokenError, IndentationError):
            continue
        if len(tokens) >= min_tokens:
            saida.append(Funcao(f"{nome}:{no.lineno}", no.name, tokens))
    return saida


def pares(alvos: list[Funcao], universo: list[Funcao], limite: float) -> list[tuple[float, Funcao, Funcao]]:
    achados: list[tuple[float, Funcao, Funcao]] = []
    vistos: set[tuple[str, str]] = set()
    for a in alvos:
        for b in universo:
            if a.origem == b.origem or (b.origem, a.origem) in vistos:
                continue
            curto, longo = sorted((len(a.tokens), len(b.tokens)))
            if curto / longo < limite:
                continue
            matcher = SequenceMatcher(None, a.tokens, b.tokens, autojunk=False)
            if matcher.real_quick_ratio() < limite or matcher.quick_ratio() < limite:
                continue
            nota = matcher.ratio()
            if nota >= limite:
                vistos.add((a.origem, b.origem))
                achados.append((nota, a, b))
    return sorted(achados, key=lambda x: -x[0])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Funções duplicadas (nota de semelhança).")
    parser.add_argument("arquivos", nargs="+")
    parser.add_argument("--contra", default="src")
    parser.add_argument("--limite", type=float, default=0.8)
    parser.add_argument("--min-tokens", type=int, default=40)
    parser.add_argument("--sql", action="store_true", help="o SQL dentro do texto conta pela forma")
    args = parser.parse_args(argv)

    alvos = [f for arq in args.arquivos for f in funcoes(Path(arq), args.min_tokens, args.sql)]
    universo = [
        f
        for arq in sorted((RAIZ / args.contra).rglob("*.py"))
        if not arq.relative_to(RAIZ).as_posix().startswith(FORA)
        for f in funcoes(arq, args.min_tokens, args.sql)
    ]
    achados = pares(alvos, universo, args.limite)
    for nota, a, b in achados:
        print(f"{nota:.2f}  {a.origem} {a.nome}  <->  {b.origem} {b.nome}")
    print(f"\n{len(alvos)} função(ões) conferida(s); {len(achados)} par(es) com nota >= {args.limite:g}.")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
