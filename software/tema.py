"""
tema.py — Paleta de marca Aprumo e aplicação do tema visual na interface.

Todas as cores do app ficam centralizadas aqui. Se o grupo quiser mudar o visual,
basta alterar as constantes abaixo.
"""

import sys

import customtkinter as ctk

# ---------------------------------------------------------------------------
# Paleta de marca Aprumo
# ---------------------------------------------------------------------------
VERDE_APRUMO = "#10B981"   # cor principal da marca / "Postura OK"
AZUL_VIBRANTE = "#2563EB"  # botões e destaques
AZUL_PROFUNDO = "#0F2C59"  # base dos cartões

# Cores dos estados de postura
AMBAR = "#F59E0B"          # "Atenção"
VERMELHO = "#EF4444"       # "Correção"

# ---------------------------------------------------------------------------
# Tons derivados da paleta (usados em fundos, bordas e textos)
# ---------------------------------------------------------------------------
FUNDO = "#081B38"           # fundo da janela (Azul Profundo escurecido)
SUPERFICIE = AZUL_PROFUNDO  # cartões
SUPERFICIE_ALTA = "#173A6E" # campos de texto, menus, elementos elevados
BORDA = "#24508F"
AZUL_HOVER = "#1D4ED8"
VERDE_HOVER = "#059669"
TEXTO = "#EAF1FB"
TEXTO_SUAVE = "#9FB3D1"
CINZA = "#64748B"           # estado "desconectado"
CINZA_CLARO = "#94A3B8"     # estado "Ausente" (ninguém na frente do sensor)

# Fonte: Segoe UI no Windows; nos outros sistemas usa a padrão do customtkinter
FAMILIA_FONTE = "Segoe UI" if sys.platform.startswith("win") else None


def fonte(tamanho=13, peso="normal"):
    """Atalho para criar uma fonte no padrão do app."""
    if FAMILIA_FONTE:
        return ctk.CTkFont(family=FAMILIA_FONTE, size=tamanho, weight=peso)
    return ctk.CTkFont(size=tamanho, weight=peso)


def aplicar_tema():
    """Ajusta o tema global do customtkinter com as cores Aprumo.

    Precisa ser chamada ANTES de criar qualquer widget. O customtkinter guarda cada
    cor como [modo_claro, modo_escuro]; como o app usa só o modo escuro, repetimos
    a mesma cor nas duas posições.
    """
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    t = ctk.ThemeManager.theme

    def par(cor):
        return [cor, cor]

    t["CTk"]["fg_color"] = par(FUNDO)
    t["CTkToplevel"]["fg_color"] = par(FUNDO)
    t["CTkFrame"].update(fg_color=par(SUPERFICIE), top_fg_color=par(SUPERFICIE_ALTA),
                         border_color=par(BORDA))
    t["CTkButton"].update(fg_color=par(AZUL_VIBRANTE), hover_color=par(AZUL_HOVER),
                          border_color=par(BORDA), text_color=par("#FFFFFF"),
                          text_color_disabled=par(TEXTO_SUAVE))
    t["CTkLabel"]["text_color"] = par(TEXTO)
    t["CTkEntry"].update(fg_color=par(SUPERFICIE_ALTA), border_color=par(BORDA),
                         text_color=par(TEXTO), placeholder_text_color=par(TEXTO_SUAVE))
    t["CTkOptionMenu"].update(fg_color=par(SUPERFICIE_ALTA), button_color=par(BORDA),
                              button_hover_color=par(AZUL_VIBRANTE), text_color=par(TEXTO))
    t["CTkSegmentedButton"].update(fg_color=par(SUPERFICIE_ALTA),
                                   selected_color=par(AZUL_VIBRANTE),
                                   selected_hover_color=par(AZUL_HOVER),
                                   unselected_color=par(SUPERFICIE_ALTA),
                                   unselected_hover_color=par(BORDA),
                                   text_color=par(TEXTO))
    t["CTkSlider"].update(fg_color=par(SUPERFICIE_ALTA), progress_color=par(VERDE_APRUMO),
                          button_color=par(VERDE_APRUMO), button_hover_color=par(VERDE_HOVER))
    t["CTkProgressBar"].update(fg_color=par(SUPERFICIE_ALTA), progress_color=par(VERDE_APRUMO),
                               border_color=par(BORDA))
    t["CTkTextbox"].update(fg_color=par(FUNDO), border_color=par(BORDA), text_color=par(TEXTO),
                           scrollbar_button_color=par(BORDA),
                           scrollbar_button_hover_color=par(AZUL_VIBRANTE))
    t["CTkScrollbar"].update(button_color=par(BORDA), button_hover_color=par(AZUL_VIBRANTE))
    t["CTkScrollableFrame"]["label_fg_color"] = par(SUPERFICIE_ALTA)
    t["DropdownMenu"].update(fg_color=par(SUPERFICIE_ALTA), hover_color=par(AZUL_VIBRANTE),
                             text_color=par(TEXTO))
    if FAMILIA_FONTE:
        t["CTkFont"]["family"] = FAMILIA_FONTE


def estilizar_eixo(ax):
    """Aplica as cores do tema escuro a um eixo do matplotlib.

    Grade e eixos ficam discretos (cor suave) para o dado ser o destaque.
    """
    ax.set_facecolor(SUPERFICIE)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(BORDA)
    ax.tick_params(colors=TEXTO_SUAVE, labelsize=9)
    ax.xaxis.label.set_color(TEXTO_SUAVE)
    ax.yaxis.label.set_color(TEXTO_SUAVE)
    ax.title.set_color(TEXTO)
    ax.grid(True, axis="y", color=BORDA, linewidth=0.6, alpha=0.6)
    ax.set_axisbelow(True)
