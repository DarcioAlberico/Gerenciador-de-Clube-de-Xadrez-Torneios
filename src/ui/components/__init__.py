"""Componentes de UI reutilizáveis do Albericus.

Catálogo canônico (ESPEC_UI_UX §4.4): uma implementação por componente, importada
explicitamente pelas telas (sem ``import *``). Fundação da modularização da camada
de UI — telas migradas passam a montar a interface a partir daqui.
"""
from __future__ import annotations

from .action_group import (
    ActionGroup,
    DangerAction,
    FormAction,
    flatten_actions,
    visible_controls,
)
from .alive import while_alive
from .busy import BusyIndicator
from .buttons import danger_button, neutral_button, primary_button, secondary_button
from .debounce import Debounced, debounce
from .dialogs import (
    Dialog,
    actions_bar,
    alert_dialog,
    choice_dialog,
    confirm_dialog,
    reason_dialog,
    report_dialog,
    tri_state_dialog,
    window_scale,
)
from .donation import show_donation_modal
from .empty_state import EmptyState
from .fields import (
    FIELD_HEIGHT,
    FIELD_LG,
    FIELD_MD,
    FIELD_RADIUS,
    FIELD_SM,
    attach_field_states,
    clear_field_error,
    date_field,
    field_has_error,
    keyboard_select,
    keyboard_toggle,
    labeled_field,
    select_field,
    set_field_error,
    set_field_warning,
    text_area,
    text_field,
)
from .form import FormStack, form_of
from .menu_button import menu_button
from .progress import ProgressOverlay, overlay_of
from .toast import ToastStack
from .tooltip import Tooltip
from .tree import ThemedTreeview
from .wrap_row import WrapRow

__all__ = [
    "primary_button",
    "secondary_button",
    "neutral_button",
    "danger_button",
    "text_field",
    "select_field",
    "text_area",
    "date_field",
    "labeled_field",
    "attach_field_states",
    "set_field_error",
    "set_field_warning",
    "clear_field_error",
    "field_has_error",
    "keyboard_select",
    "keyboard_toggle",
    "FIELD_HEIGHT",
    "FIELD_RADIUS",
    "FIELD_SM",
    "FIELD_MD",
    "FIELD_LG",
    "FormStack",
    "form_of",
    "menu_button",
    "ActionGroup",
    "DangerAction",
    "FormAction",
    "visible_controls",
    "flatten_actions",
    "confirm_dialog",
    "tri_state_dialog",
    "alert_dialog",
    "reason_dialog",
    "report_dialog",
    "Dialog",
    "actions_bar",
    "choice_dialog",
    "window_scale",
    "Tooltip",
    "EmptyState",
    "Debounced",
    "debounce",
    "BusyIndicator",
    "while_alive",
    "ProgressOverlay",
    "overlay_of",
    "ThemedTreeview",
    "ToastStack",
    "WrapRow",
    "show_donation_modal",
]
