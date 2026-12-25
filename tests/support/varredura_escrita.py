"""Quais métodos de serviço gravam no banco — deduzido do código, sem lista de verbos.

A regra anterior reconhecia a gravação pelo nome (``create_*``, ``update_*``…) e
só no corpo do método público. ``link_guardian_to_member``, ``insert_referee`` e
``record_internal_rating_update`` não têm verbo da lista, e os diplomas gravavam
por um método privado: um ``viewer`` fazia tudo isso sem ser recusado.

Aqui a gravação vem de onde ela acontece: um método do ``Database`` grava quando
traz SQL de escrita ou chama outro que traz. Um método de serviço grava quando
usa um desses pelo ``self.db``, tem SQL de escrita próprio, abre transação, ou
chega a isso por outro método da mesma classe ou por função de módulo que recebe
o banco. O caminho para quando passa por alguém que já checa a permissão.
"""
from __future__ import annotations

import ast
import re
from functools import cached_property
from pathlib import Path

SQL_QUE_GRAVA = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)

# Métodos do ``Database`` com SQL de escrita que não são gravação de quem usa.
NAO_E_GRAVACAO = {
    "__init__": "abrir o banco",
    "initialize": "abrir o banco: migração e valores iniciais",
    "get_tournament_settings": "leitura: cria a linha padrão dos ajustes na primeira consulta",
    "list_round_schedule": "leitura: cria a agenda padrão na primeira consulta",
}
# A trilha registra o que outro gravou: conta só no método que a escreve direto,
# senão uma leitura que audita um aviso no caminho passaria por gravação.
TRILHA = {"create_audit_event", "create_audit_log"}

Metodos = dict[str, ast.FunctionDef]


def _texto(no: ast.AST) -> str:
    """O literal (ou o começo literal da f-string)."""
    partes = no.values if isinstance(no, ast.JoinedStr) else [no]
    return "".join(p.value for p in partes if isinstance(p, ast.Constant) and isinstance(p.value, str))


def tem_sql_de_escrita(funcao: ast.AST) -> bool:
    return any(
        SQL_QUE_GRAVA.match(_texto(no)) for no in ast.walk(funcao) if isinstance(no, (ast.Constant, ast.JoinedStr))
    )


def _atributos_de(funcao: ast.AST, *caminho: str) -> set[str]:
    """Os ``x`` de ``<caminho>.x``, chamados ou só referenciados (passados a um ajudante)."""
    return {no.attr for no in ast.walk(funcao) if isinstance(no, ast.Attribute) and _e(no.value, caminho)}


def _e(no: ast.AST, caminho: tuple[str, ...]) -> bool:
    *antes, ultimo = caminho
    if not antes:
        return isinstance(no, ast.Name) and no.id == ultimo
    return isinstance(no, ast.Attribute) and no.attr == ultimo and _e(no.value, tuple(antes))


def _chamadas(funcao: ast.AST) -> set[str]:
    nomes = set()
    for no in ast.walk(funcao):
        if isinstance(no, ast.Call):
            nomes.add(no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", ""))
    return nomes


def checa_permissao(metodo: ast.FunctionDef) -> bool:
    decorado = any(
        isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id == "requires"
        for d in metodo.decorator_list
    )
    return decorado or "require_permission" in _chamadas(metodo)


def _fecha(diretos: set[str], usa: dict[str, set[str]]) -> set[str]:
    """``diretos`` e todo mundo que chega a eles."""
    gravam = set(diretos)
    while novos := {nome for nome, usados in usa.items() if nome not in gravam and usados & gravam}:
        gravam |= novos
    return gravam


class Varredura:
    def __init__(self, src: Path) -> None:
        self.src = src
        self.servicos = src / "services"

    # ---- O banco ---------------------------------------------------------- #

    @cached_property
    def gravam_no_banco(self) -> frozenset[str]:
        metodos: Metodos = {}
        for arquivo in sorted((self.src / "core").glob("*database*.py")):
            for classe in _classes(ast.parse(arquivo.read_text(encoding="utf-8"))):
                for nome, metodo in _metodos(classe).items():
                    # O contrato dos mixins (``_database_base``) repete o nome com corpo ``...``.
                    if nome not in metodos or tem_sql_de_escrita(metodo):
                        metodos[nome] = metodo
        metodos = {n: m for n, m in metodos.items() if n not in {*NAO_E_GRAVACAO, *TRILHA}}
        return frozenset(
            _fecha(
                {n for n, m in metodos.items() if tem_sql_de_escrita(m)},
                {n: _atributos_de(m, "self") for n, m in metodos.items()},
            )
        ) | {"transaction"}

    # ---- Os serviços ------------------------------------------------------ #

    @cached_property
    def _modulos(self) -> dict[Path, ast.Module]:
        return {
            arquivo: ast.parse(arquivo.read_text(encoding="utf-8"))
            for arquivo in sorted(self.servicos.rglob("*.py"))
            if "gacrux" not in arquivo.parts
        }

    @cached_property
    def _funcoes_que_gravam(self) -> set[str]:
        """Funções de módulo que gravam pelo ``db`` que recebem, com os apelidos de importação."""
        funcoes = {f.name: f for m in self._modulos.values() for f in m.body if isinstance(f, ast.FunctionDef)}
        usa = {n: _chamadas(f) for n, f in funcoes.items() if not checa_permissao(f)}
        for modulo in self._modulos.values():
            for no in ast.walk(modulo):
                if isinstance(no, ast.ImportFrom):
                    usa |= {a.asname: {a.name} for a in no.names if a.asname and a.name in funcoes}
        return _fecha({n for n in usa if n in funcoes and _atributos_de(funcoes[n], "db") & self.gravam_no_banco}, usa)

    def _grava_no_corpo(self, metodo: ast.FunctionDef) -> bool:
        return (
            any(isinstance(d, ast.Name) and d.id == "atomic" for d in metodo.decorator_list)
            or tem_sql_de_escrita(metodo)
            or bool(_atributos_de(metodo, "self", "db") & self.gravam_no_banco)
            or bool(_chamadas(metodo) & self._funcoes_que_gravam)
        )

    def gravam_na_classe(self, classe: ast.ClassDef, herdados: Metodos | None = None) -> set[str]:
        """Os métodos da classe que gravam e não checam a permissão."""
        metodos = {n: m for n, m in ((herdados or {}) | _metodos(classe)).items() if not checa_permissao(m)}
        gravam = _fecha(
            {n for n, m in metodos.items() if self._grava_no_corpo(m)},
            {n: set().union(*(_atributos_de(m, eu) for eu in ("self", "cls", classe.name))) for n, m in metodos.items()},
        )
        return gravam | {n for n, m in metodos.items() if _atributos_de(m, "self", "db") & TRILHA}

    def gravam_sem_checar(self) -> list[str]:
        todas = [(arquivo, classe) for arquivo, m in self._modulos.items() for classe in _classes(m)]
        por_nome = {classe.name: classe for _, classe in todas}

        def herdados(classe: ast.ClassDef) -> Metodos:
            metodos: Metodos = {}
            for base in reversed(classe.bases):
                if isinstance(base, ast.Name) and base.id in por_nome:
                    mae = por_nome[base.id]
                    metodos |= herdados(mae) | _metodos(mae)
            return metodos

        return sorted(
            f"{arquivo.relative_to(self.servicos).as_posix()}::{classe.name}.{nome}"
            for arquivo, classe in todas
            for nome in self.gravam_na_classe(classe, herdados(classe))
            if not nome.startswith("_")
        )


def _classes(modulo: ast.Module) -> list[ast.ClassDef]:
    return [no for no in modulo.body if isinstance(no, ast.ClassDef)]


def _metodos(classe: ast.ClassDef) -> Metodos:
    return {no.name: no for no in classe.body if isinstance(no, ast.FunctionDef)}
