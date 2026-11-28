"""
aba_configuracoes.py — Aba "Configurações".

Lado esquerdo:  limites de distância/tempo de cada estado e o som de cada alerta.
Lado direito:   gravador de ritmo e a lista de padrões salvos.
"""

from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

import tema
from estados import (ATENCAO, CORRECAO, ESTADOS, INFO_AUSENTE, OK, validar_ausencia,
                     validar_limites)
from gravador_ritmo import GravadorRitmo
from utils import ler_numero

SEM_SOM = "(sem som)"
DIRECOES = {"Aumenta": "aumenta", "Diminui": "diminui"}


def _titulo(master, texto):
    return ctk.CTkLabel(master, text=texto.upper(), text_color=tema.TEXTO_SUAVE,
                        font=tema.fonte(11, "bold"), anchor="w")


def _bolinha(master, cor):
    """Pequeno círculo colorido que identifica o estado."""
    return ctk.CTkFrame(master, width=12, height=12, corner_radius=6, fg_color=cor)


class AbaConfiguracoes(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Em telas baixas (notebook pequeno ou zoom do Windows) o conteúdo não cabe:
        # a aba vira rolável para nenhum cartão ficar escondido.
        if getattr(app, "altura_janela", 780) < 740:
            base = ctk.CTkScrollableFrame(self, fg_color="transparent")
        else:
            base = ctk.CTkFrame(self, fg_color="transparent")
        base.grid(row=0, column=0, sticky="nsew")
        base.grid_columnconfigure((0, 1), weight=1, uniform="colunas")
        base.grid_rowconfigure(0, weight=1)

        esquerda = ctk.CTkFrame(base, fg_color="transparent")
        esquerda.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)
        esquerda.grid_columnconfigure(0, weight=1)
        esquerda.grid_rowconfigure(1, weight=1)
        direita = ctk.CTkFrame(base, fg_color="transparent")
        direita.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(1, weight=1)

        self._criar_cartao_limites(esquerda)
        self._criar_cartao_alertas(esquerda)

        self.gravador = GravadorRitmo(direita, app, ao_salvar=self.salvar_padrao)
        self.gravador.grid(row=0, column=0, sticky="ew")
        self._criar_cartao_padroes(direita)

        self.carregar_valores()

    # =================================================================
    # Limites dos estados
    # =================================================================
    def _criar_cartao_limites(self, master):
        cartao = ctk.CTkFrame(master, corner_radius=16)
        cartao.grid(row=0, column=0, sticky="ew")
        cartao.grid_columnconfigure(0, weight=1)
        _titulo(cartao, "Limites dos estados").grid(row=0, column=0, sticky="w", padx=20, pady=(16, 6))

        linha_dir = ctk.CTkFrame(cartao, fg_color="transparent")
        linha_dir.grid(row=1, column=0, sticky="ew", padx=20)
        ctk.CTkLabel(linha_dir, text="Quando a postura piora, a distância:").pack(side="left")
        self.seletor_direcao = ctk.CTkSegmentedButton(linha_dir, values=list(DIRECOES),
                                                      command=lambda _v: self._atualizar_sinais())
        self.seletor_direcao.pack(side="left", padx=10)
        ctk.CTkLabel(cartao, text="Aumenta: sensor no encosto da cadeira (as costas se afastam).\n"
                                  "Diminui: sensor no monitor (o rosto se aproxima da tela).",
                     text_color=tema.TEXTO_SUAVE, justify="left", anchor="w").grid(
            row=2, column=0, sticky="w", padx=20, pady=(4, 10))

        tabela = ctk.CTkFrame(cartao, fg_color="transparent")
        tabela.grid(row=3, column=0, sticky="ew", padx=20)
        tabela.grid_columnconfigure(1, weight=1)
        for coluna, texto in enumerate(("", "Estado", "Condição", "Limite (cm)", "Tempo (min)")):
            ctk.CTkLabel(tabela, text=texto, text_color=tema.TEXTO_SUAVE,
                         font=tema.fonte(12, "bold")).grid(row=0, column=coluna, sticky="w", padx=4)

        self.entradas_limite = {}
        self.entradas_tempo = {}
        self.lbl_sinais = {}
        for linha, (estado, info) in enumerate(ESTADOS.items(), start=1):
            _bolinha(tabela, info["cor"]).grid(row=linha, column=0, padx=(0, 6))
            ctk.CTkLabel(tabela, text=info["nome"], font=tema.fonte(13, "bold")).grid(
                row=linha, column=1, sticky="w", padx=4, pady=3)
            self.lbl_sinais[estado] = ctk.CTkLabel(tabela, text="", width=70)
            self.lbl_sinais[estado].grid(row=linha, column=2, padx=4)
            self.entradas_limite[estado] = ctk.CTkEntry(tabela, width=100, justify="center")
            self.entradas_limite[estado].grid(row=linha, column=3, padx=4)
            self.entradas_tempo[estado] = ctk.CTkEntry(tabela, width=100, justify="center")
            self.entradas_tempo[estado].grid(row=linha, column=4, padx=4)

        # Linha do estado Ausente: a caixa de marcar liga/desliga a detecção, e o
        # limite é calculado (maior limite dos estados + margem)
        linha = len(ESTADOS) + 1
        _bolinha(tabela, INFO_AUSENTE["cor"]).grid(row=linha, column=0, padx=(0, 6))
        self.chk_ausencia = ctk.CTkCheckBox(
            tabela, text=INFO_AUSENTE["nome"], font=tema.fonte(13, "bold"),
            checkbox_width=18, checkbox_height=18, command=self._atualizar_campo_ausencia)
        self.chk_ausencia.grid(row=linha, column=1, sticky="w", padx=4, pady=3)
        ctk.CTkLabel(tabela, text="dist >", width=70).grid(row=linha, column=2, padx=4)
        self.lbl_limite_ausencia = ctk.CTkLabel(tabela, text="", width=100, text_color=tema.TEXTO_SUAVE)
        self.lbl_limite_ausencia.grid(row=linha, column=3, padx=4)
        self.entrada_tempo_ausencia = ctk.CTkEntry(tabela, width=100, justify="center")
        self.entrada_tempo_ausencia.grid(row=linha, column=4, padx=4)

        ctk.CTkLabel(cartao, text="O estado muda quando a condição dura o tempo definido "
                                  "(0,5 min = 30 s). Entre OK e Atenção nada muda (zona de "
                                  "tolerância). Ausente: você saiu da cadeira e os alertas pausam "
                                  "(desmarque para desligar).",
                     text_color=tema.TEXTO_SUAVE, justify="left", anchor="w",
                     wraplength=480).grid(row=4, column=0, sticky="w", padx=20, pady=(8, 6))

        linha_botao = ctk.CTkFrame(cartao, fg_color="transparent")
        linha_botao.grid(row=5, column=0, sticky="ew", padx=20, pady=(4, 18))
        ctk.CTkButton(linha_botao, text="Salvar limites", width=140, font=tema.fonte(13, "bold"),
                      command=self.salvar_limites).pack(side="left")
        ctk.CTkButton(linha_botao, text="Calibrar automaticamente", width=190,
                      font=tema.fonte(13, "bold"), fg_color=tema.VERDE_APRUMO,
                      hover_color=tema.VERDE_HOVER, text_color=tema.FUNDO,
                      command=self.app.abrir_calibracao).pack(side="left", padx=(10, 0))
        self.lbl_aviso_limites = ctk.CTkLabel(linha_botao, text="", wraplength=200, justify="left")
        self.lbl_aviso_limites.pack(side="left", padx=12)

        self.lbl_calibracao = ctk.CTkLabel(cartao, text="", text_color=tema.TEXTO_SUAVE,
                                           anchor="w", justify="left")
        self.lbl_calibracao.grid(row=6, column=0, sticky="w", padx=20, pady=(0, 12))
        linha_botao.grid_configure(pady=(4, 6))

    def _atualizar_sinais(self):
        """Mostra '≤ / >' ou '≥ / <' conforme a direção escolhida."""
        aumenta = DIRECOES[self.seletor_direcao.get()] == "aumenta"
        for estado in ESTADOS:
            if estado == OK:
                texto = "dist ≤" if aumenta else "dist ≥"
            else:
                texto = "dist >" if aumenta else "dist <"
            self.lbl_sinais[estado].configure(text=texto)

    def salvar_limites(self):
        novos = {}
        for estado, info in ESTADOS.items():
            limite = ler_numero(self.entradas_limite[estado].get())
            tempo = ler_numero(self.entradas_tempo[estado].get())
            if limite is None or tempo is None:
                self._aviso_limites(f"Valor inválido em \"{info['nome']}\".", tema.VERMELHO)
                return
            novos[estado] = {"limite_cm": limite, "tempo_min": tempo}
        direcao = DIRECOES[self.seletor_direcao.get()]
        erro = validar_limites(novos, direcao)
        if erro:
            self._aviso_limites(erro, tema.VERMELHO)
            return

        ausencia = dict(self.app.configuracao["ausencia"])
        ausencia["ativa"] = bool(self.chk_ausencia.get())
        if ausencia["ativa"]:
            tempo = ler_numero(self.entrada_tempo_ausencia.get())
            if tempo is None:
                self._aviso_limites("Valor inválido em \"Ausente\".", tema.VERMELHO)
                return
            ausencia["tempo_min"] = tempo
            erro = validar_ausencia(ausencia)
            if erro:
                self._aviso_limites(erro, tema.VERMELHO)
                return

        self.app.configuracao["estados"] = novos
        self.app.configuracao["direcao"] = direcao
        self.app.configuracao["ausencia"] = ausencia
        self.app.aplicar_configuracao()
        self._atualizar_campo_ausencia()
        self._aviso_limites("Limites salvos e aplicados.", tema.VERDE_APRUMO)

    def _atualizar_campo_ausencia(self):
        """Mostra a distância de ausência calculada e (des)ativa o campo de tempo."""
        config = self.app.configuracao
        ativa = bool(self.chk_ausencia.get())
        limite = (max(e["limite_cm"] for e in config["estados"].values())
                  + config["ausencia"]["margem_cm"])
        self.lbl_limite_ausencia.configure(text=f"{limite:g} (auto)" if ativa else "desligado")
        self.entrada_tempo_ausencia.configure(state="normal" if ativa else "disabled")

    def _aviso_limites(self, texto, cor):
        self.lbl_aviso_limites.configure(text=texto, text_color=cor)

    # =================================================================
    # Som de cada alerta
    # =================================================================
    def _criar_cartao_alertas(self, master):
        cartao = ctk.CTkFrame(master, corner_radius=16)
        cartao.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        cartao.grid_columnconfigure(0, weight=1)
        _titulo(cartao, "Alertas (LED + buzzer)").grid(row=0, column=0, sticky="w", padx=20, pady=(14, 4))
        ctk.CTkLabel(cartao, text="Ao entrar em um estado, o LED recebe a cor dele e o buzzer "
                                  "toca o padrão escolhido. \"Testar\" envia os dois ao Arduino.",
                     text_color=tema.TEXTO_SUAVE, justify="left", anchor="w",
                     wraplength=480).grid(row=1, column=0, sticky="w", padx=20, pady=(0, 8))

        self.menus_padrao = {}
        for linha, estado in enumerate((OK, ATENCAO, CORRECAO), start=2):
            info = ESTADOS[estado]
            quadro = ctk.CTkFrame(cartao, fg_color="transparent")
            quadro.grid(row=linha, column=0, sticky="ew", padx=20, pady=4)
            _bolinha(quadro, info["cor"]).pack(side="left", padx=(0, 8))
            ctk.CTkLabel(quadro, text=info["nome"], width=100, anchor="w",
                         font=tema.fonte(13, "bold")).pack(side="left")
            if estado == OK:
                ctk.CTkLabel(quadro, text="só LED verde, sem som", width=200, anchor="w",
                             text_color=tema.TEXTO_SUAVE).pack(side="left", padx=8)
            else:
                menu = ctk.CTkOptionMenu(quadro, width=200, dynamic_resizing=False,
                                         command=lambda nome, e=estado: self._associar(e, nome))
                menu.pack(side="left", padx=8)
                self.menus_padrao[estado] = menu
            ctk.CTkButton(quadro, text="Testar", width=80, fg_color=tema.SUPERFICIE_ALTA,
                          hover_color=tema.BORDA,
                          command=lambda e=estado: self._testar_alerta(e)).pack(side="left")

        self.lbl_aviso_alertas = ctk.CTkLabel(cartao, text="", anchor="w")
        self.lbl_aviso_alertas.grid(row=5, column=0, sticky="w", padx=20, pady=(2, 10))

    def _associar(self, estado, nome):
        self.app.configuracao["buzzer"][estado] = None if nome == SEM_SOM else nome
        self.app.aplicar_configuracao()
        self.lbl_aviso_alertas.configure(
            text=f"{ESTADOS[estado]['nome']}: {nome}", text_color=tema.VERDE_APRUMO)

    def _testar_alerta(self, estado):
        if self.app.testar_alerta(estado):
            self.lbl_aviso_alertas.configure(text=f"Alerta de {ESTADOS[estado]['nome']} enviado.",
                                             text_color=tema.VERDE_APRUMO)
        else:
            self.lbl_aviso_alertas.configure(text="Conecte o Arduino (ou o Simulador) para testar.",
                                             text_color=tema.AMBAR)

    # =================================================================
    # Padrões salvos
    # =================================================================
    def _criar_cartao_padroes(self, master):
        cartao = ctk.CTkFrame(master, corner_radius=16)
        cartao.grid(row=1, column=0, sticky="nsew", pady=(16, 0))
        cartao.grid_columnconfigure(0, weight=1)
        cartao.grid_rowconfigure(1, weight=1)
        _titulo(cartao, "Padrões salvos").grid(row=0, column=0, sticky="w", padx=20, pady=(18, 4))
        self.lista_padroes = ctk.CTkScrollableFrame(cartao, fg_color="transparent")
        self.lista_padroes.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 12))
        self.lista_padroes.grid_columnconfigure(0, weight=1)

    def _preencher_lista_padroes(self):
        for filho in self.lista_padroes.winfo_children():
            filho.destroy()
        associacoes = {nome: ESTADOS[e]["nome"]
                       for e, nome in self.app.configuracao["buzzer"].items() if nome}
        for linha, (nome, valores) in enumerate(self.app.configuracao["padroes"].items()):
            quadro = ctk.CTkFrame(self.lista_padroes, corner_radius=10, fg_color=tema.SUPERFICIE_ALTA)
            quadro.grid(row=linha, column=0, sticky="ew", padx=4, pady=3)
            quadro.grid_columnconfigure(0, weight=1)
            toques = (len(valores) + 1) // 2
            detalhe = f"{toques} toque(s) · {sum(valores) / 1000:.2f} s"
            if nome in associacoes:
                detalhe += f" · usado em {associacoes[nome]}"
            ctk.CTkLabel(quadro, text=nome, font=tema.fonte(13, "bold"), anchor="w").grid(
                row=0, column=0, sticky="w", padx=12, pady=(6, 0))
            ctk.CTkLabel(quadro, text=detalhe, text_color=tema.TEXTO_SUAVE, anchor="w").grid(
                row=1, column=0, sticky="w", padx=12, pady=(0, 6))
            ctk.CTkButton(quadro, text="▶", width=36, command=lambda v=valores: self._testar_padrao(v)
                          ).grid(row=0, column=1, rowspan=2, padx=4)
            ctk.CTkButton(quadro, text="Excluir", width=70, fg_color="transparent",
                          border_width=1, border_color=tema.BORDA, hover_color=tema.VERMELHO,
                          command=lambda n=nome: self._excluir_padrao(n)).grid(
                row=0, column=2, rowspan=2, padx=(4, 10))

    def _testar_padrao(self, valores):
        if not self.app.testar_padrao(valores):
            self.gravador.avisar("Conecte o Arduino (ou o Simulador) para testar.", tema.AMBAR)

    def _excluir_padrao(self, nome):
        if not messagebox.askyesno("Aprumo", f"Excluir o padrão \"{nome}\"?"):
            return
        config = self.app.configuracao
        config["padroes"].pop(nome, None)
        for estado, associado in config["buzzer"].items():
            if associado == nome:
                config["buzzer"][estado] = None
        self.app.aplicar_configuracao()
        self._atualizar_padroes()

    def salvar_padrao(self, nome, intervalos, estado):
        """Chamada pelo gravador de ritmo. Retorna True se salvou."""
        config = self.app.configuracao
        if nome == SEM_SOM:
            self.gravador.avisar(f"\"{SEM_SOM}\" é reservado. Escolha outro nome.", tema.AMBAR)
            return False
        if nome in config["padroes"] and not messagebox.askyesno(
                "Aprumo", f"Já existe um padrão chamado \"{nome}\". Substituir?"):
            return False
        config["padroes"][nome] = intervalos
        config["buzzer"][estado] = nome
        self.app.aplicar_configuracao()
        self._atualizar_padroes()
        return True

    def _atualizar_padroes(self):
        """Recarrega os menus de padrão de cada estado e a lista de padrões."""
        nomes = [SEM_SOM] + list(self.app.configuracao["padroes"])
        for estado, menu in self.menus_padrao.items():
            menu.configure(values=nomes)
            menu.set(self.app.configuracao["buzzer"].get(estado) or SEM_SOM)
        self._preencher_lista_padroes()

    # =================================================================
    def carregar_valores(self):
        """Preenche os campos com a configuração atual."""
        config = self.app.configuracao
        self.seletor_direcao.set("Aumenta" if config["direcao"] == "aumenta" else "Diminui")
        for estado in ESTADOS:
            for entradas, chave in ((self.entradas_limite, "limite_cm"),
                                    (self.entradas_tempo, "tempo_min")):
                entradas[estado].delete(0, "end")
                entradas[estado].insert(0, f"{config['estados'][estado][chave]:g}")
        ausencia = config["ausencia"]
        self.entrada_tempo_ausencia.configure(state="normal")
        self.entrada_tempo_ausencia.delete(0, "end")
        self.entrada_tempo_ausencia.insert(0, f"{ausencia['tempo_min']:g}")
        if ausencia["ativa"]:
            self.chk_ausencia.select()
        else:
            self.chk_ausencia.deselect()
        self._atualizar_campo_ausencia()
        self._atualizar_sinais()
        self._atualizar_padroes()
        self._atualizar_info_calibracao()

    def _atualizar_info_calibracao(self):
        cal = self.app.configuracao.get("calibracao")
        if not cal:
            self.lbl_calibracao.configure(
                text="Ainda não calibrado — os limites acima são os valores padrão.")
            return
        try:
            data = datetime.strptime(cal["data"], "%Y-%m-%d %H:%M").strftime("%d/%m/%Y %H:%M")
        except (KeyError, ValueError):
            data = cal.get("data", "?")
        texto = f"Última calibração: {data} · postura correta {cal['base_cm']:g} cm"
        if cal.get("curvada_cm") is not None:
            texto += f" · curvada {cal['curvada_cm']:g} cm"
        self.lbl_calibracao.configure(text=texto)
