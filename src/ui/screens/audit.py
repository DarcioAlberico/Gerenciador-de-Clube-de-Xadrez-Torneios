from __future__ import annotations

import json
from typing import Any

import customtkinter as ctk

from src.services.constants import OPERATOR_ROLES

from ..components import WrapRow, primary_button, report_dialog
from ..i18n import t

# Teto de linhas da tabela; quando corta, a tela avisa.
AUDIT_LIMIT = 1000


class AuditPagesMixin:
    def show_audit_logs(self) -> None:
        self.require_permission("settings_write")
        self._clear_content()
        self._page_title(
            "Auditoria Completa",
            "Consulte e filtre os registros completos de auditoria do sistema.",
        )

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        filter_panel = ctk.CTkFrame(body, fg_color="transparent")
        filter_panel.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        filter_panel.grid_columnconfigure(0, weight=1)
        # Faixa que quebra linha (B-8): em linha rígida, o "Buscar" ficava 24px
        # fora da janela em 1366x768 com a fonte a 120%.
        filtros = WrapRow(filter_panel)
        filtros.grid(row=0, column=0, sticky="ew")
        start_date = filtros.add_field("Data Inicial", lambda caixa: self._make_date_entry(caixa, width=15), width=150)
        end_date = filtros.add_field("Data Final", lambda caixa: self._make_date_entry(caixa, width=15), width=150)

        def text_filter(rotulo: str, dica: str) -> Any:
            return filtros.add_field(
                rotulo, lambda caixa: ctk.CTkEntry(caixa, width=150, placeholder_text=dica), width=150
            )

        operator_entry = text_filter("Operador", "Nome do operador...")
        action_entry = text_filter("Ação", "Ex: login, payment...")
        entity_entry = text_filter("Entidade", "Ex: member, backup...")

        table_panel = self._make_panel(body)
        table_panel.grid(row=1, column=0, sticky="nsew")
        table_panel.grid_columnconfigure(0, weight=1)
        table_panel.grid_rowconfigure(0, weight=1)

        tree = self._make_tree(
            table_panel,
            ["id", "created", "actor", "role", "action", "entity", "description"],
            {
                "id": "ID",
                "created": "Data",
                "actor": "Operador",
                "role": "Perfil",
                "action": "Ação",
                "entity": "Entidade",
                "description": "Descrição",
            },
            {
                "id": 50,
                "created": 150,
                "actor": 150,
                "role": 120,
                "action": 150,
                "entity": 120,
                "description": 300,
            }
        )
        tree.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)

        metadata_cache: dict[int, str] = {}

        def load_logs() -> None:
            tree.delete(*tree.get_children())
            metadata_cache.clear()
            try:
                self._refuse_invalid_dates(start_date, end_date)
                # Uma linha a mais que o teto: é ela que diz se algo ficou de fora.
                rows = self.security_service.list_audit_logs(
                    limit=AUDIT_LIMIT + 1,
                    action=action_entry.get().strip(),
                    entity_type=entity_entry.get().strip(),
                    start_date=start_date.get(),
                    end_date=end_date.get(),
                    actor=operator_entry.get(),
                )
                dica.configure(
                    text=t("audit.limit_reached", total=AUDIT_LIMIT) if len(rows) > AUDIT_LIMIT else t("audit.hint")
                )

                for row in rows[:AUDIT_LIMIT]:
                    row_id = row["id"]
                    metadata_cache[row_id] = row.get("metadata_json") or "{}"
                    tree.insert(
                        "",
                        "end",
                        iid=str(row_id),
                        values=(
                            row_id,
                            row["created_at"],
                            row.get("actor") or "",
                            OPERATOR_ROLES.get(row.get("role"), row.get("role") or ""),
                            row["action"],
                            row.get("entity_type") or "",
                            row.get("description") or "",
                        ),
                    )
            except Exception as exc:
                self._show_error(exc)

        def view_metadata(_event: Any = None) -> None:
            selected = tree.selection()
            if not selected:
                return
            row_id_str = selected[0]
            row_id = int(row_id_str)
            meta_json = metadata_cache.get(row_id, "{}")
            
            try:
                parsed = json.loads(meta_json)
                formatted = json.dumps(parsed, indent=2, ensure_ascii=False)
            except Exception:
                formatted = meta_json

            # Conteúdo que se lê e se copia: e exatamente o `report_dialog` da
            # F5.7. O modal à mão aqui não tinha Esc, não tinha botão de saída e
            # não dava para copiar o JSON — que é a única coisa útil a fazer com
            # ele (P3-10).
            report_dialog(self, f"Metadados - Log #{row_id}", formatted)

        tree.bind("<Double-1>", view_metadata)
        
        # Rótulo vazio em cima: o botão alinha com os campos, e não com os rótulos.
        filtros.add_field("", lambda caixa: primary_button(caixa, "Buscar", load_logs, width=120, height=28), width=120)
        filtros.bind_to(self.content)

        dica = ctk.CTkLabel(filter_panel, text=t("audit.hint"))
        dica.grid(row=1, column=0, pady=(4, 0), sticky="w")

        load_logs()
