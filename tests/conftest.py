"""Configuração global da suíte de testes.

Em produção os motores padrão de pareamento E de desempate são o Gacrux
(subprocess, motor FIDE oficial). Nos testes forçamos os motores próprios
(in-process): determinísticos e rápidos, sem rodar um subprocesso a cada rodada
ou a cada cálculo de classificação. Os testes do Gacrux ativam-no
explicitamente (ver tests/test_pairing_gacrux.py e
tests/test_pairing_gacrux_tiebreak.py).

As variáveis são lidas em runtime por
src.core.database_tournament_core.default_pairing_system /
default_tiebreak_engine, então basta defini-las aqui, antes de qualquer torneio
ser criado.
"""
import atexit
import logging
import os
import shutil
import tempfile

# Antes de importar o programa: as pastas padrão (banco, backups, logs) nascem
# daqui. Sem isto, todo teste que cria um Database sem dizer a pasta de backups
# gravava as cópias na pasta REAL de quem roda a suíte (19 mil arquivos, 17 GB).
_DADOS = tempfile.mkdtemp(prefix="albericus_testes_")
os.environ["ALBERICUS_DATA_DIR"] = _DADOS


def _apagar_dados() -> None:
    logging.shutdown()  # o app.log aberto prenderia a pasta no Windows
    shutil.rmtree(_DADOS, ignore_errors=True)


atexit.register(_apagar_dados)

os.environ.setdefault("ALBERICUS_DEFAULT_PAIRING_SYSTEM", "fide_dutch")
os.environ.setdefault("ALBERICUS_DEFAULT_TIEBREAK_ENGINE", "albericus")
# Cor inicial sorteada na criação do torneio (RGS-14): fixa em brancas nos
# testes, que era o que o motor reserva fazia antes do sorteio. Os testes do
# RGS-14 trocam a variável quando precisam do outro lado.
os.environ.setdefault("ALBERICUS_INITIAL_COLOR", "W")

# Nota: manter aqui uma raiz Tk "ancora" viva pela sessão parece resolver os
# skips de criação de raiz (ver cancel_pending_callbacks), mas NÃO funciona: a
# âncora vira o _default_root do tkinter e os menus da AlbericusApp passam a ser
# criados no interpretador errado, quebrando ~6 testes de layout. Já tentado.


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _diagnostico_do_gacrux_no_temporario(tmp_path, monkeypatch):
    """O TRF de uma falha do Gacrux (RG2-41) vai para a pasta do teste, não para o AppData do usuário."""
    from src.services.pairing import gacrux_engine

    monkeypatch.setattr(gacrux_engine, "diagnostics_dir", lambda: tmp_path / "diagnostico")
