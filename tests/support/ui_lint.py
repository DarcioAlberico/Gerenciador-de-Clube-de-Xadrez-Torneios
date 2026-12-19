"""Uma cópia das telas para o teste de lint estragar à vontade.

Os testes que provam que o lint reprova uma regressão escreviam o defeito no
``home.py`` de verdade e o desfaziam depois. Com a suíte em paralelo, outro
teste importava a tela no meio do caminho e caía; interrompido, o defeito
ficava no código; e o fim de linha do arquivo voltava trocado no Windows.
"""
from __future__ import annotations

import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from unittest import mock


@contextmanager
def copied_screens(lint: ModuleType) -> Iterator[Path]:
    """Aponta o lint para uma cópia de ``src/ui``; devolve a pasta das telas."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        ui = root / "src" / "ui"
        shutil.copytree(lint.UI, ui, ignore=shutil.ignore_patterns("__pycache__"))
        paths = {"RAIZ": root, "UI": ui, "TELAS": ui / "screens"}
        with mock.patch.multiple(lint, **{name: path for name, path in paths.items() if hasattr(lint, name)}):
            yield ui / "screens"
