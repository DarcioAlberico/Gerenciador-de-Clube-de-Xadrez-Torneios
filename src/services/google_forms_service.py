"""Criação ao vivo de formulários de inscrição no Google Forms (REG-01).

As dependências Google (``google-api-python-client`` e ``google-auth-oauthlib``)
e a credencial OAuth do árbitro são opcionais: quando faltam, o gerador de
formulário cai no script Apps Script (``ExportService.export_registration_form``).
Por isso todos os imports da Google ficam dentro dos métodos (lazy), e o módulo
importa sem essas bibliotecas instaladas.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Callable, TYPE_CHECKING

from src.core.database import BASE_DIR, app_data_dir
from src.services.constants import AppError
from src.services.export_service import REGISTRATION_FORM_QUESTIONS

if TYPE_CHECKING:
    from src.core.database import Database

logger = logging.getLogger(__name__)

# Escopo mínimo para criar e editar o corpo do formulário.
FORMS_SCOPES = ["https://www.googleapis.com/auth/forms.body"]

FORM_DESCRIPTION = "Inscrição gerada pelo Albericus. Preencha os dados do jogador."


def load_cached_token(token_path: Path, load: Callable[[str], Any]) -> Any | None:
    """O token do login anterior; arquivo ausente ou ilegível é ``None`` (refaz o login)."""
    if not token_path.exists():
        return None
    try:
        return load(str(token_path))
    except Exception:
        logger.warning("Token Google invalido em %s; refazendo login", token_path)
        return None


def credentials_step(creds: Any | None) -> str:
    """O que fazer com o token salvo: ``"use"`` (vale), ``"refresh"`` (venceu e dá para renovar) ou ``"login"``."""
    if creds is None:
        return "login"
    if creds.valid:
        return "use"
    if creds.expired and creds.refresh_token:
        return "refresh"
    return "login"


def obtain_credentials(
    cached: Any | None,
    *,
    refresh: Callable[[Any], None],
    login: Callable[[], Any],
    save: Callable[[Any], None],
) -> Any:
    """Credencial pronta para a API, a partir do token salvo.

    Os efeitos (renovar no Google, abrir o login no navegador, gravar o token)
    chegam de fora, então a decisão é testável sem rede. Token renovado ou novo
    é gravado; renovação que falha (inclusive ao gravar) cai no login.
    """
    step = credentials_step(cached)
    if step == "use":
        return cached
    if step == "refresh":
        try:
            refresh(cached)
            save(cached)
            return cached
        except Exception:
            logger.warning("Falha ao renovar token Google; refazendo login")
    creds = login()
    save(creds)
    return creds


class GoogleFormsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- localização de credencial/token ---------------------------------

    def _config_dir(self) -> Path:
        path = app_data_dir() / "config"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def client_secret_path(self) -> Path:
        """Resolve a credencial OAuth por ordem de precedência:
        1) caminho explicito em app_settings; 2) credencial do próprio usuário
        em config/; 3) credencial embarcada na distribuição (assets/). Se nada
        existir, devolve o caminho padrão do usuário (para mensagens de erro)."""
        configured = str(
            self.db.get_app_settings().get("google_oauth_client_secret_path") or ""
        ).strip()
        if configured:
            return Path(configured).expanduser()
        user_path = self._config_dir() / "google_client_secret.json"
        if user_path.exists():
            return user_path
        bundled = self._bundled_client_secret_path()
        if bundled.exists():
            return bundled
        return user_path

    @staticmethod
    def _bundled_client_secret_path() -> Path:
        """Credencial OAuth opcional embarcada na distribuição (em ``assets/``),
        usada quando o usuário não tem uma credencial própria. Permite o app
        verificado oferecer 'Entrar com o Google' a toda a comunidade sem
        configuração por usuário. Resolve tanto no executável PyInstaller quanto
        em desenvolvimento."""
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            return Path(sys._MEIPASS) / "assets" / "google_client_secret.json"
        return BASE_DIR / "assets" / "google_client_secret.json"

    def _token_path(self) -> Path:
        return self._config_dir() / "google_forms_token.json"

    # --- disponibilidade --------------------------------------------------

    @staticmethod
    def libraries_available() -> bool:
        try:
            import google.oauth2.credentials  # noqa: F401
            import google_auth_oauthlib.flow  # noqa: F401
            import googleapiclient.discovery  # noqa: F401
        except ImportError:  # silencioso: bibliotecas do Google ausentes (a tela oferece o formulário por script)
            return False
        return True

    def is_configured(self) -> bool:
        return self.libraries_available() and self.client_secret_path().exists()

    def unavailable_reason(self) -> str:
        if not self.libraries_available():
            return (
                "Bibliotecas Google ausentes. Instale com: pip install "
                "google-api-python-client google-auth-oauthlib"
            )
        if not self.client_secret_path().exists():
            return (
                "Credencial OAuth não encontrada em "
                f"{self.client_secret_path()}. Veja docs/GUIA_GOOGLE_FORMS.md."
            )
        return ""

    # --- criação ----------------------------------------------------------

    def create_registration_form(
        self, title: str, questions: list[dict[str, Any]] | None = None
    ) -> dict[str, str]:
        reason = self.unavailable_reason()
        if reason:
            raise AppError(reason)
        questions = questions if questions is not None else REGISTRATION_FORM_QUESTIONS
        credentials = self._get_credentials(self.client_secret_path())
        service = self._build_service(credentials)
        return self._create_form(service, title, questions)

    def _get_credentials(self, secret_path: Path) -> Any:
        """Casca do OAuth: só liga as bibliotecas Google a ``obtain_credentials``."""
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        token_path = self._token_path()
        return obtain_credentials(
            load_cached_token(
                token_path, lambda path: Credentials.from_authorized_user_file(path, FORMS_SCOPES)
            ),
            refresh=lambda creds: creds.refresh(Request()),
            login=lambda: InstalledAppFlow.from_client_secrets_file(
                str(secret_path), FORMS_SCOPES
            ).run_local_server(port=0),
            save=lambda creds: token_path.write_text(creds.to_json(), encoding="utf-8"),
        )

    @staticmethod
    def _build_service(credentials: Any) -> Any:
        from googleapiclient.discovery import build

        return build("forms", "v1", credentials=credentials, cache_discovery=False)

    def _create_form(
        self, service: Any, title: str, questions: list[dict[str, Any]]
    ) -> dict[str, str]:
        created = (
            service.forms()
            .create(body={"info": {"title": title, "documentTitle": title}})
            .execute()
        )
        form_id = created["formId"]
        requests = self.build_form_requests(questions)
        if requests:
            service.forms().batchUpdate(
                formId=form_id, body={"requests": requests}
            ).execute()
        form = service.forms().get(formId=form_id).execute()
        responder_url = form.get("responderUri", "")
        edit_url = f"https://docs.google.com/forms/d/{form_id}/edit"
        logger.info("Formulario Google Forms criado ao vivo: %s", form_id)
        return {"form_id": form_id, "responder_url": responder_url, "edit_url": edit_url}

    @staticmethod
    def build_form_requests(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Monta os requests do ``batchUpdate`` (descrição + perguntas).

        Função pura: não depende das bibliotecas Google, o que permite testar o
        payload sem credencial nem rede.
        """
        requests: list[dict[str, Any]] = [
            {
                "updateFormInfo": {
                    "info": {"description": FORM_DESCRIPTION},
                    "updateMask": "description",
                }
            }
        ]
        for index, question in enumerate(questions):
            item_question: dict[str, Any] = {"required": bool(question.get("required"))}
            qtype = question.get("type")
            if qtype == "date":
                item_question["dateQuestion"] = {"includeYear": True}
            elif qtype == "choice":
                item_question["choiceQuestion"] = {
                    "type": "RADIO",
                    "options": [{"value": str(choice)} for choice in question.get("choices", [])],
                }
            else:
                item_question["textQuestion"] = {"paragraph": False}
            requests.append(
                {
                    "createItem": {
                        "item": {
                            "title": str(question["title"]),
                            "questionItem": {"question": item_question},
                        },
                        "location": {"index": index},
                    }
                }
            )
        return requests
