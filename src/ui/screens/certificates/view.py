"""Diplomas — a tela (B-6): modelo, destinatários, histórico e verificação.

Antes: um método de 950 linhas em ``settings_certificates_ui.py``, com 30
closures. Agora a decisão de destinatários é ``state``, a conversa com o
serviço é o ``CertificatesController`` e o bloco de estilo é
[`style.py`](style.py).

Correções que vieram com a migração:

- a prévia gravava sempre o mesmo ``previa_diploma.pdf`` no temporário: com o
  primeiro PDF ainda aberto no leitor (Windows trava o arquivo), a segunda
  prévia falhava. Agora cada prévia tem nome próprio;
- prévia e guia de arte rodavam na thread da UI (a janela congelava enquanto
  o PDF era montado); agora rodam fora, como gerar diplomas;
- os quatro trabalhos de arquivo travam o próprio botão (``busy_widget``);
- sem destinatário, a contagem mostrava "list index out of range";
- escolher um torneio aqui trocava o torneio atual do app sem atualizar a
  barra do topo; agora passa por ``_set_current_tournament``.
"""
from __future__ import annotations

import os
import tempfile
import webbrowser
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog
from typing import Any

import customtkinter as ctk

from src.services.constants import CERTIFICATE_ORIENTATIONS, CERTIFICATE_TYPES

from ...components import FormStack, primary_button, secondary_button, while_alive
from ...i18n import t
from ...support import BASE_DIR, CERTIFICATE_ORIENTATION_VALUES, CERTIFICATE_TYPE_VALUES, THEME_TEXT_SUB
from .controller import CertificatesController
from .state import (
    DEFAULT_TOP_N,
    CertificatesState,
    TemplateForm,
    all_categories_label,
    context_key,
    context_labels,
    context_payload,
    default_mode,
    export_message,
    issuance_row,
    mode_key,
    mode_labels,
    modes_for,
    source_caption,
    table_headings,
    template_for_type,
    template_texts,
    tournament_payload,
    verification_message,
    DEFAULT_TYPE_BY_CONTEXT,
)
from .style import StyleControls

FIELD_WIDTH = 290
RECIPIENT_COLUMNS: tuple[str, ...] = ("pos", "name", "category", "points", "status")


def _set(entry: Any, valor: Any) -> None:
    entry.delete(0, "end")
    if valor not in (None, ""):
        entry.insert(0, str(valor))


def _pdf_path(escolhido: str) -> Path:
    caminho = Path(escolhido)
    return caminho if caminho.suffix.lower() == ".pdf" else caminho.with_suffix(".pdf")


class CertificatesMixin:
    def show_certificates(self) -> None:
        self._certificates_view = CertificatesView(self)
        self._certificates_view.build()


class CertificatesView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.state = CertificatesState()
        self.controller = CertificatesController(host)
        self.style = StyleControls(host)
        self.entries: dict[str, Any] = {}
        self.busy: dict[str, Any] = {}

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        torneio_id = getattr(host, "current_tournament_id", None)
        torneio = host.db.get_tournament(torneio_id) if torneio_id else None
        host._clear_content()
        host._page_title(
            t("certificates.title"),
            t("certificates.subtitle.tournament", name=torneio["name"]) if torneio else t("certificates.subtitle"),
        )
        if torneio:
            host._build_tournament_nav("certificates")
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_tables(body)

        self.state.templates = self.controller.templates()
        self.context_option.set(context_labels()["tournament"])
        self._on_context()
        self.reload_history()

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body, width=360)
        form.grid(row=0, column=0, padx=(0, 14), sticky="nsw")
        pilha = FormStack(form)

        self.context_option = pilha.select(
            t("certificates.field.context"), list(context_labels().values()), width=FIELD_WIDTH,
            command=lambda _v: self._on_context(),
        )
        self.source_option = pilha.select(
            t("certificates.source.tournament"), [t("certificates.source.none")], width=FIELD_WIDTH,
            command=lambda _v: self._on_source(),
        )
        # O rótulo do menu de origem muda com o contexto ("Torneio", "Evento"...).
        self.source_caption = self.source_option.master.winfo_children()[0]
        self.template_option = pilha.select(
            t("certificates.field.template"), [t("certificates.template.none")], width=FIELD_WIDTH,
            command=lambda valor: self._on_template(valor),
        )
        self.entries["name"] = pilha.text(t("certificates.field.template_name"), width=FIELD_WIDTH)
        self.type_option = pilha.select(
            t("certificates.field.type"), list(CERTIFICATE_TYPE_VALUES), width=FIELD_WIDTH,
            command=lambda _v: self._apply_type_defaults(),
        )
        self.orientation_option = pilha.select(
            t("certificates.field.orientation"), list(CERTIFICATE_ORIENTATION_VALUES), width=FIELD_WIDTH,
            command=lambda _v: self.update_count(),
        )

        pilha.section(t("certificates.section.images"))
        for chave, rotulo, botao in (
            ("logo_path", t("certificates.field.logo"), t("certificates.action.choose_logo")),
            ("secondary_logo_path", t("certificates.field.secondary_logo"), t("certificates.action.choose_secondary_logo")),
            ("background_image_path", t("certificates.field.background"), t("certificates.action.choose_background")),
        ):
            entrada = pilha.text(rotulo, width=FIELD_WIDTH)
            self.entries[chave] = entrada
            pilha.widget(secondary_button(form, botao, self._chooser(entrada, botao)))
        self.entries["background_opacity"] = pilha.text(t("certificates.field.opacity"), width=90)

        pilha.section(t("certificates.section.text"))
        for chave, rotulo, largura in (
            ("primary_color", t("certificates.field.primary_color"), 140),
            ("accent_color", t("certificates.field.accent_color"), 140),
            ("title_font_size", t("certificates.field.title_font"), 80),
            ("body_font_size", t("certificates.field.body_font"), 80),
            ("footer_font_size", t("certificates.field.footer_font"), 80),
            ("title_template", t("certificates.field.title_text"), FIELD_WIDTH),
        ):
            self.entries[chave] = pilha.text(rotulo, width=largura)
        self.body_textbox = pilha.area(t("certificates.field.body_text"), height=110, width=FIELD_WIDTH)
        for chave, rotulo in (
            ("footer_template", t("certificates.field.footer_text")),
            ("signature_left", t("certificates.field.signature_left")),
            ("signature_right", t("certificates.field.signature_right")),
        ):
            self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)

        pilha.section(t("certificates.section.recipients"))
        self.mode_option = pilha.select(
            t("certificates.field.recipients"), modes_for("tournament"), width=250,
            command=lambda _v: self.update_count(),
        )
        self.top_entry = pilha.text(t("certificates.field.limit"), width=120)
        self.top_entry.insert(0, DEFAULT_TOP_N)
        self.category_option = pilha.select(
            t("certificates.field.category"), [all_categories_label()], width=250,
            command=lambda _v: self.update_count(),
        )
        self.count_label = pilha.widget(
            ctk.CTkLabel(form, text="", text_color=THEME_TEXT_SUB, wraplength=270, justify="left", anchor="w")
        )

        pilha.widget(self.style.build(form))

        pilha.section(t("certificates.section.verify"))
        self.code_entry = pilha.text(t("certificates.field.code"), width=250)
        pilha.widget(secondary_button(form, t("certificates.action.verify"), self._verify))

        coluna = ctk.CTkFrame(form, fg_color="transparent")
        coluna.grid_columnconfigure(0, weight=1)
        pilha.widget(coluna)
        acoes = [
            (t("certificates.action.save_template"), self._save_template),
            (t("certificates.action.save_as_new"), self._save_as_new),
            (t("certificates.action.gallery"), self._gallery),
        ]
        host._grid_form_buttons(coluna, acoes, 0, padx=0)
        # Trabalhos de arquivo fora do ``_grid_form_buttons``: cada botão é o ``busy_widget`` do seu.
        arquivos = [
            ("pdf", primary_button, t("certificates.action.export_pdf"), self._export),
            ("preview", secondary_button, t("certificates.action.preview"), self._preview),
            ("guide", secondary_button, t("certificates.action.art_guide"), self._art_guide),
            ("verifier", secondary_button, t("certificates.action.export_verifier"), self._export_verifier),
        ]
        for linha, (chave, fabrica, rotulo, comando) in enumerate(arquivos, start=len(acoes)):
            botao = fabrica(coluna, rotulo, comando)
            botao.grid(row=linha, column=0, pady=(4, 0), sticky="ew")
            self.busy[chave] = botao

    def _build_tables(self, body: ctk.CTkFrame) -> None:
        host = self.host
        painel = host._make_panel(body)
        painel.grid(row=0, column=1, sticky="nsew")
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(painel, text=t("certificates.table.help"), text_color=THEME_TEXT_SUB).grid(
            row=0, column=0, padx=16, pady=(16, 8), sticky="w"
        )
        self.tree = self._tree(
            painel, 1, RECIPIENT_COLUMNS, table_headings("tournament"), (60, 280, 140, 80, 130), visible_rows=16
        )
        self.tree.configure(selectmode="extended")
        ctk.CTkLabel(painel, text=t("certificates.history.section"), text_color=THEME_TEXT_SUB).grid(
            row=2, column=0, padx=16, pady=(0, 8), sticky="w"
        )
        self.history_tree = self._tree(
            painel,
            3,
            ("issued_at", "recipient", "context", "code", "status"),
            (
                t("certificates.history.column.issued_at"),
                t("certificates.history.column.recipient"),
                t("certificates.history.column.context"),
                t("certificates.history.column.code"),
                t("certificates.history.column.status"),
            ),
            (130, 240, 90, 130, 90),
            visible_rows=5,
        )
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.update_count())
        self.history_tree.bind("<<TreeviewSelect>>", lambda _e: self._fill_code_from_history())

    def _tree(
        self, painel: Any, row: int, codes: tuple[str, ...], titles: tuple[str, ...], widths: tuple[int, ...],
        visible_rows: int,
    ) -> Any:
        holder = ctk.CTkFrame(painel, fg_color="transparent")
        holder.grid(row=row, column=0, padx=16, pady=(0, 16), sticky="nsew")
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)
        return self.host._make_tree(
            holder, list(codes), dict(zip(codes, titles, strict=True)), dict(zip(codes, widths, strict=True)),
            visible_rows=visible_rows,
        )

    # ---- Leitura dos controles -------------------------------------------- #

    def context(self) -> str:
        return context_key(self.context_option.get())

    def source_id(self) -> int | None:
        return self.state.sources.get(self.source_option.get())

    def mode(self) -> str:
        return mode_key(self.mode_option.get())

    def category(self) -> str:
        valor = self.category_option.get()
        return "" if valor == all_categories_label() else valor

    def selected_recipients(self) -> list[int]:
        return [self.state.recipients[item] for item in self.tree.selection() if item in self.state.recipients]

    def certificate_type(self) -> str:
        return CERTIFICATE_TYPE_VALUES[self.type_option.get()]

    def template_form(self) -> TemplateForm:
        return TemplateForm(
            texts={chave: entrada.get() for chave, entrada in self.entries.items()},
            body=self.body_textbox.get("1.0", "end"),
            certificate_type=self.certificate_type(),
            orientation=CERTIFICATE_ORIENTATION_VALUES[self.orientation_option.get()],
            style=self.style.payload(),
        )

    def recipient_payload(self) -> dict[str, Any]:
        if self.context() == "tournament":
            return tournament_payload(
                self.certificate_type(), self.mode(), self.category(), self.top_entry.get().strip(),
                self.selected_recipients(),
            )
        return context_payload(
            self.context(), self.mode(), self.selected_recipients(), self.source_id(), self.category(),
            self.top_entry.get().strip(),
        )

    # ---- Modelos ---------------------------------------------------------- #

    def _load_template(self, template: dict[str, Any]) -> None:
        self.state.template_id = int(template["id"])
        self.template_option.set(str(template["name"]))
        for chave, valor in template_texts(template).items():
            _set(self.entries[chave], valor)
        self.body_textbox.delete("1.0", "end")
        self.body_textbox.insert("1.0", str(template.get("body_template") or ""))
        self.type_option.set(
            CERTIFICATE_TYPES.get(str(template.get("certificate_type")), CERTIFICATE_TYPES["participation"])
        )
        self.orientation_option.set(
            CERTIFICATE_ORIENTATIONS.get(str(template.get("orientation")), CERTIFICATE_ORIENTATIONS["landscape"])
        )
        self.style.load(template)

    def reload_templates(self, select_id: int | None = None) -> None:
        self.state.templates = self.controller.templates()
        valores = [str(m["name"]) for m in self.state.templates] or [t("certificates.template.none")]
        self.template_option.configure(values=valores)
        escolhido = next((m for m in self.state.templates if select_id and int(m["id"]) == select_id), None)
        escolhido = escolhido or template_for_type(self.state.templates, DEFAULT_TYPE_BY_CONTEXT[self.context()])
        if escolhido:
            self._load_template(dict(escolhido))
            self.update_count()

    def _on_template(self, nome: str) -> None:
        modelo = self.state.template_by_name(nome)
        if modelo:
            self._load_template(modelo)
            self.update_count()

    # ---- Contexto, origem e destinatários --------------------------------- #

    def _on_context(self) -> None:
        contexto = self.context()
        self._reload_sources()
        modos = modes_for(contexto)
        self.mode_option.configure(values=modos)
        self._reload_categories()
        modelo = template_for_type(self.state.templates, DEFAULT_TYPE_BY_CONTEXT[contexto])
        if modelo:
            self._load_template(dict(modelo))
        valores = [str(m["name"]) for m in self.state.templates] or [t("certificates.template.none")]
        self.template_option.configure(values=valores)
        self._apply_type_defaults(refresh=False)
        self.reload_recipients()

    def _reload_sources(self) -> None:
        contexto = self.context()
        self.source_caption.configure(text=source_caption(contexto))
        origens = self.controller.sources(contexto)
        self.state.sources = dict(origens)
        valores = [rotulo for rotulo, _ in origens] or [t("certificates.source.none")]
        self.source_option.configure(values=valores)
        atual = getattr(self.host, "current_tournament_id", None) if contexto == "tournament" else None
        self.source_option.set(next((r for r, i in origens if atual and i == atual), valores[0]))

    def _reload_categories(self) -> None:
        try:
            categorias = self.controller.categories(self.context(), self.source_id())
        except Exception as exc:  # categoria é filtro opcional: sem ela, o menu fica em "Todas" e a contagem explica
            categorias = []
            self.count_label.configure(text=str(exc))
        valores = [all_categories_label(), *categorias]
        atual = self.category_option.get()
        self.category_option.configure(values=valores)
        self.category_option.set(atual if atual in valores else valores[0])

    def _apply_type_defaults(self, refresh: bool = True) -> None:
        self.mode_option.set(mode_labels()[default_mode(self.context(), self.certificate_type())])
        if refresh:
            self.update_count()

    def _on_source(self) -> None:
        source_id = self.source_id()
        if self.context() == "tournament" and source_id:
            definir = getattr(self.host, "_set_current_tournament", None)
            if callable(definir):
                definir(source_id)
            else:
                self.host.current_tournament_id = source_id
        self._reload_categories()
        self.reload_recipients()

    def reload_recipients(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.state.recipients = {}
        self.tree.rename_headings(dict(zip(RECIPIENT_COLUMNS, table_headings(self.context()), strict=True)))
        try:
            linhas = self.controller.recipient_rows(self.context(), self.source_id())
        except Exception as exc:
            self.count_label.configure(text=str(exc))
            return
        for valores, recipient_id in linhas:
            self.state.recipients[self.tree.insert("", "end", values=valores)] = recipient_id
        self.update_count()

    def update_count(self) -> None:
        try:
            destinatarios = self.controller.recipients(self.context(), self.source_id(), self.recipient_payload())
            titulo = self.controller.preview_title(self.template_form().payload(), destinatarios)
            self.count_label.configure(text=t("certificates.count", count=len(destinatarios), title=titulo))
        except Exception as exc:  # a contagem é o lugar de mostrar por que não há o que gerar
            self.count_label.configure(text=str(exc))

    # ---- Histórico e verificação ------------------------------------------ #

    def reload_history(self) -> None:
        self.history_tree.delete(*self.history_tree.get_children())
        self.state.history = {}
        for emissao in self.controller.issuances():
            self.state.history[self.history_tree.insert("", "end", values=issuance_row(emissao))] = emissao

    def _selected_issuance(self) -> dict[str, Any] | None:
        selecionado = self.history_tree.selection()
        return self.state.history.get(selecionado[0]) if selecionado else None

    def _fill_code_from_history(self) -> None:
        emissao = self._selected_issuance()
        if emissao:
            _set(self.code_entry, emissao.get("verification_code"))

    def _verify(self) -> None:
        codigo = self.code_entry.get().strip()
        if not codigo:
            emissao = self._selected_issuance()
            codigo = str(emissao.get("verification_code") or "") if emissao else ""
        try:
            self.host._show_info(verification_message(self.controller.verify(codigo)))
        except Exception as exc:
            self.host._show_error(exc)

    # ---- Ações ------------------------------------------------------------ #

    def _attempt(self, acao: Any) -> Any:
        try:
            return acao()
        except Exception as exc:
            self.host._show_error(exc)
            return None

    def _chooser(self, entrada: Any, titulo: str) -> Callable[[], None]:
        return lambda: self._choose_image(entrada, titulo)

    def _choose_image(self, entrada: Any, titulo: str) -> None:
        escolhido = filedialog.askopenfilename(
            title=titulo,
            initialdir=str(BASE_DIR),
            filetypes=[(t("certificates.files.images"), "*.png *.jpg *.jpeg"), (t("certificates.files.all"), "*.*")],
        )
        if escolhido:
            _set(entrada, escolhido)
            self.update_count()

    def _save_template(self) -> None:
        template_id = self._attempt(
            lambda: self.controller.save_template(self.state.template_id, self.template_form().payload())
        )
        if template_id:
            self.reload_templates(template_id)
            self.host._show_toast(t("certificates.toast.saved"), kind="success")

    def _save_as_new(self) -> None:
        template_id = self._attempt(lambda: self.controller.create_template(self.template_form().payload()))
        if template_id:
            self.reload_templates(template_id)
            self.host._show_toast(t("certificates.toast.created"), kind="success")

    def _gallery(self) -> None:
        criados = self._attempt(self.controller.seed_gallery)
        if criados is not None:
            self.reload_templates()
            self.host._show_toast(t("certificates.toast.gallery", count=criados), kind="success")

    def _preview(self) -> None:
        payload = self._attempt(lambda: self.template_form().payload())
        if payload is None:
            return
        # Nome próprio por prévia: o PDF anterior pode estar aberto (e travado) no leitor.
        descritor, nome = tempfile.mkstemp(prefix="previa_diploma_", suffix=".pdf")
        os.close(descritor)
        self.host._run_background(
            lambda: self.controller.preview_pdf(payload, Path(nome)),
            lambda caminho: webbrowser.open(Path(caminho).resolve().as_uri()),
            t("certificates.busy.preview"),
            busy_widget=self.busy.get("preview"),
        )

    def _art_guide(self) -> None:
        orientacao = CERTIFICATE_ORIENTATION_VALUES[self.orientation_option.get()]
        escolhido = filedialog.asksaveasfilename(
            title=t("certificates.files.art_guide_title"),
            initialdir=str(self.host._default_export_dir()),
            initialfile="guia_arte_diploma.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf"), (t("certificates.files.all"), "*.*")],
        )
        if not escolhido:
            return
        caminho = _pdf_path(escolhido)
        self.host._run_background(
            lambda: self.controller.art_guide(caminho, orientacao),
            lambda resultado: self.host._show_info(t("certificates.export.art_guide_done", path=resultado)),
            t("certificates.busy.art_guide"),
            busy_widget=self.busy.get("guide"),
        )

    def _export(self) -> None:
        contexto, source_id = self.context(), self.source_id()

        def preparar() -> tuple[dict[str, Any], dict[str, Any]]:
            return self.template_form().payload(), self.recipient_payload()

        preparado = self._attempt(preparar)
        if preparado is None:
            return
        modelo, destinatarios = preparado
        nome = "_".join(
            self.host._safe_filename(texto, padrao)
            for texto, padrao in (
                (self.context_option.get(), "diplomas"),
                (self.source_option.get(), "origem"),
                (self.entries["name"].get(), "modelo"),
            )
        )
        escolhido = filedialog.asksaveasfilename(
            title=t("certificates.files.export_title"),
            initialdir=str(self.host._default_export_dir()),
            initialfile=f"{nome}.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf"), (t("certificates.files.all"), "*.*")],
        )
        if not escolhido:
            return
        caminho = _pdf_path(escolhido)

        def pronto(resultado: dict[str, Any]) -> None:
            while_alive(self.history_tree, self.reload_history)()
            self.host._show_info(export_message(resultado))

        self.host._run_background(
            lambda: self.controller.export(contexto, source_id, caminho, modelo, destinatarios),
            pronto,
            t("certificates.busy.export"),
            busy_widget=self.busy.get("pdf"),
        )

    def _export_verifier(self) -> None:
        escolhido = filedialog.asksaveasfilename(
            title=t("certificates.files.verifier_title"),
            initialdir=str(self.host._default_export_dir()),
            initialfile="verificador_diplomas.html",
            defaultextension=".html",
            filetypes=[("HTML", "*.html"), (t("certificates.files.all"), "*.*")],
        )
        if not escolhido:
            return
        caminho = Path(escolhido)
        if caminho.suffix.lower() != ".html":
            caminho = caminho.with_suffix(".html")
        self.host._run_background(
            lambda: self.controller.export_verifier(caminho),
            lambda resultado: self.host._show_info(t("certificates.export.verifier_done", path=resultado)),
            t("certificates.busy.verifier"),
            busy_widget=self.busy.get("verifier"),
        )
