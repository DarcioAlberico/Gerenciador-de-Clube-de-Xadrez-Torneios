"""Credencial do Google Forms: qual caminho tomar com o token salvo.

``_get_credentials`` (CRAP 80,7) misturava a decisão — usar o token, renovar
ou refazer o login — com as chamadas às bibliotecas Google, que nem estão
instaladas no ambiente de teste. A decisão saiu para ``credentials_step`` e
``obtain_credentials``, que recebem os efeitos de fora; aqui eles são funções
que só anotam o que aconteceu. Nenhum teste fala com o Google.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from src.services.google_forms_service import credentials_step, load_cached_token, obtain_credentials


def _token(*, valid: bool = False, expired: bool = False, refresh_token: str = "") -> SimpleNamespace:
    return SimpleNamespace(valid=valid, expired=expired, refresh_token=refresh_token)


class _Efeitos:
    """Renovar, logar e gravar, só anotados; ``falha_ao_renovar`` imita a recusa do Google."""

    def __init__(self, *, falha_ao_renovar: bool = False) -> None:
        self.falha_ao_renovar = falha_ao_renovar
        self.renovados: list[object] = []
        self.gravados: list[object] = []
        self.novo = _token(valid=True)
        self.logins = 0

    def refresh(self, creds: object) -> None:
        self.renovados.append(creds)
        if self.falha_ao_renovar:
            raise RuntimeError("invalid_grant")

    def login(self) -> object:
        self.logins += 1
        return self.novo

    def save(self, creds: object) -> None:
        self.gravados.append(creds)

    def obter(self, cached: object | None) -> object:
        return obtain_credentials(cached, refresh=self.refresh, login=self.login, save=self.save)


class TestPassoDaCredencial:
    @pytest.mark.parametrize(
        ("token", "passo"),
        [
            (None, "login"),
            (_token(valid=True), "use"),
            (_token(valid=True, expired=True, refresh_token="r"), "use"),
            (_token(expired=True, refresh_token="r"), "refresh"),
            (_token(expired=True), "login"),
            (_token(refresh_token="r"), "login"),
        ],
    )
    def test_decide_pelo_estado_do_token(self, token, passo) -> None:
        assert credentials_step(token) == passo


class TestObterCredencial:
    def test_token_valido_e_usado_sem_gravar_nem_logar(self) -> None:
        efeitos = _Efeitos()
        token = _token(valid=True)

        assert efeitos.obter(token) is token
        assert (efeitos.renovados, efeitos.gravados, efeitos.logins) == ([], [], 0)

    def test_token_vencido_com_refresh_e_renovado_e_gravado(self) -> None:
        efeitos = _Efeitos()
        token = _token(expired=True, refresh_token="r")

        assert efeitos.obter(token) is token
        assert efeitos.renovados == [token]
        assert efeitos.gravados == [token]
        assert efeitos.logins == 0

    def test_renovacao_recusada_cai_no_login_e_grava_o_token_novo(self) -> None:
        efeitos = _Efeitos(falha_ao_renovar=True)

        assert efeitos.obter(_token(expired=True, refresh_token="r")) is efeitos.novo
        assert efeitos.logins == 1
        assert efeitos.gravados == [efeitos.novo]

    @pytest.mark.parametrize("token", [None, _token(expired=True)])
    def test_sem_token_ou_sem_como_renovar_faz_login_e_grava(self, token) -> None:
        efeitos = _Efeitos()

        assert efeitos.obter(token) is efeitos.novo
        assert efeitos.renovados == []
        assert efeitos.gravados == [efeitos.novo]


class TestTokenSalvo:
    def test_sem_arquivo_nao_tenta_ler(self, tmp_path: Path) -> None:
        lidos: list[str] = []

        assert load_cached_token(tmp_path / "token.json", lidos.append) is None
        assert lidos == []

    def test_arquivo_existente_e_lido_pelo_caminho(self, tmp_path: Path) -> None:
        caminho = tmp_path / "token.json"
        caminho.write_text("{}", encoding="utf-8")

        assert load_cached_token(caminho, lambda texto: ("lido", texto)) == ("lido", str(caminho))

    def test_arquivo_ilegivel_vira_novo_login(self, tmp_path: Path) -> None:
        caminho = tmp_path / "token.json"
        caminho.write_text("lixo", encoding="utf-8")

        def recusa(_caminho: str) -> object:
            raise ValueError("token corrompido")

        assert load_cached_token(caminho, recusa) is None
