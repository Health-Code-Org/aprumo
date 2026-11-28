"""
aba_historico.py — Aba "Histórico": resumo, gráfico de barras e tabela.

Os dados vêm do SQLite (db.py). O gráfico mostra quanto tempo foi passado em cada
estado por hora (hoje) ou por dia (últimos 7 ou 30 dias), com barras empilhadas
nas cores dos estados.
"""

from datetime import datetime
from tkinter import ttk

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import tema
from estados import ATENCAO, CORRECAO, ESTADOS, OK, info_estado
from utils import formatar_duracao

PERIODOS = {"Hoje (por hora)": "hoje", "Últimos 7 dias": "7d", "Últimos 30 dias": "30d"}
MAX_LINHAS_TABELA = 500


def _titulo(master, texto):
    return ctk.CTkLabel(master, text=texto.upper(), text_color=tema.TEXTO_SUAVE,
                        font=tema.fonte(11, "bold"), anchor="w")


class AbaHistorico(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(2, weight=1)

        # ---- Barra superior: período + atualizar
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(4, 8))
        ctk.CTkLabel(barra, text="Período:").pack(side="left", padx=(2, 8))
        self.seletor_periodo = ctk.CTkSegmentedButton(barra, values=list(PERIODOS),
                                                      command=lambda _v: self.atualizar())
        self.seletor_periodo.set("Hoje (por hora)")
        self.seletor_periodo.pack(side="left")
        ctk.CTkButton(barra, text="⟳ Atualizar", width=110, command=self.atualizar).pack(side="right")

        # ---- Cartões de resumo
        resumo = ctk.CTkFrame(self, fg_color="transparent")
        resumo.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        resumo.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="resumo")
        self.cartoes = {}
        definicoes = [("monitorado", "Tempo monitorado", tema.AZUL_VIBRANTE),
                      ("ok", "Em Postura OK", ESTADOS[OK]["cor"]),
                      ("atencao", "Alertas de Atenção", ESTADOS[ATENCAO]["cor"]),
                      ("correcao", "Alertas de Correção", ESTADOS[CORRECAO]["cor"])]
        for coluna, (chave, texto, cor) in enumerate(definicoes):
            cartao = ctk.CTkFrame(resumo, corner_radius=14)
            cartao.grid(row=0, column=coluna, sticky="ew", padx=(0 if coluna == 0 else 6, 0 if coluna == 3 else 6))
            ctk.CTkFrame(cartao, width=4, height=48, corner_radius=2, fg_color=cor).pack(
                side="left", padx=(14, 10), pady=14)
            textos = ctk.CTkFrame(cartao, fg_color="transparent")
            textos.pack(side="left", pady=10)
            ctk.CTkLabel(textos, text=texto, text_color=tema.TEXTO_SUAVE, anchor="w").pack(anchor="w")
            valor = ctk.CTkLabel(textos, text="—", font=tema.fonte(22, "bold"), anchor="w")
            valor.pack(anchor="w")
            self.cartoes[chave] = valor

        self._criar_grafico()
        self._criar_tabela()

    # =================================================================
    def _criar_grafico(self):
        cartao = ctk.CTkFrame(self, corner_radius=16)
        cartao.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        cartao.grid_columnconfigure(0, weight=1)
        cartao.grid_rowconfigure(1, weight=1)
        self.lbl_titulo_grafico = _titulo(cartao, "Tempo em cada estado")
        self.lbl_titulo_grafico.grid(row=0, column=0, sticky="w", padx=20, pady=(18, 0))

        self.figura = Figure(figsize=(6, 4), dpi=100, facecolor=tema.SUPERFICIE)
        self.eixo = self.figura.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figura, master=cartao)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=tema.SUPERFICIE, highlightthickness=0)
        widget.grid(row=1, column=0, sticky="nsew", padx=12, pady=(4, 12))

    def _criar_tabela(self):
        cartao = ctk.CTkFrame(self, corner_radius=16)
        cartao.grid(row=2, column=1, sticky="nsew", padx=(8, 0))
        cartao.grid_columnconfigure(0, weight=1)
        cartao.grid_rowconfigure(1, weight=1)
        _titulo(cartao, "Mudanças de estado").grid(row=0, column=0, sticky="w", padx=20, pady=(18, 6))

        # O customtkinter não tem tabela; usamos o Treeview do ttk com estilo próprio
        escala = self._get_widget_scaling()
        familia = tema.FAMILIA_FONTE or "TkDefaultFont"
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure("Aprumo.Treeview", background=tema.SUPERFICIE,
                         fieldbackground=tema.SUPERFICIE, foreground=tema.TEXTO,
                         rowheight=int(28 * escala), borderwidth=0, font=(familia, 10))
        estilo.configure("Aprumo.Treeview.Heading", background=tema.SUPERFICIE_ALTA,
                         foreground=tema.TEXTO_SUAVE, relief="flat", borderwidth=0,
                         font=(familia, 10, "bold"), padding=(6, 6))
        estilo.map("Aprumo.Treeview", background=[("selected", tema.AZUL_VIBRANTE)],
                   foreground=[("selected", "#FFFFFF")])
        estilo.map("Aprumo.Treeview.Heading", background=[("active", tema.BORDA)])
        estilo.layout("Aprumo.Treeview", [("Aprumo.Treeview.treearea", {"sticky": "nswe"})])

        quadro = ctk.CTkFrame(cartao, fg_color="transparent")
        quadro.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 14))
        quadro.grid_columnconfigure(0, weight=1)
        quadro.grid_rowconfigure(0, weight=1)
        self.tabela = ttk.Treeview(quadro, columns=("inicio", "estado", "duracao"),
                                   show="headings", style="Aprumo.Treeview")
        for coluna, texto, largura in (("inicio", "Início", 140), ("estado", "Estado", 110),
                                       ("duracao", "Duração", 120)):
            self.tabela.heading(coluna, text=texto, anchor="w")
            self.tabela.column(coluna, width=int(largura * escala), anchor="w")
        # Linhas alternadas levemente diferentes para facilitar a leitura
        self.tabela.tag_configure("par", background=tema.SUPERFICIE)
        self.tabela.tag_configure("impar", background="#12325F")
        self.tabela.grid(row=0, column=0, sticky="nsew")
        rolagem = ctk.CTkScrollbar(quadro, command=self.tabela.yview)
        rolagem.grid(row=0, column=1, sticky="ns")
        self.tabela.configure(yscrollcommand=rolagem.set)

    # =================================================================
    def atualizar(self):
        """Lê o banco e redesenha resumo, gráfico e tabela."""
        self.app.salvar_periodo_atual()  # inclui o estado em andamento
        modo = PERIODOS[self.seletor_periodo.get()]
        dados = self.app.db.tempo_por_intervalo(modo)
        self._atualizar_resumo(dados)
        self._desenhar_grafico(dados, modo)
        self._preencher_tabela(dados["periodos"], dados["inicio"])

    def _atualizar_resumo(self, dados):
        totais = {e: sum(v) for e, v in dados["segundos"].items()}
        total = sum(totais.values())
        self.cartoes["monitorado"].configure(text=formatar_duracao(total) if total else "—")
        self.cartoes["ok"].configure(text=f"{totais[OK] / total * 100:.0f}%" if total else "—")
        inicio_txt = dados["inicio"].strftime("%Y-%m-%d %H:%M:%S")
        for estado in (ATENCAO, CORRECAO):
            quantidade = sum(1 for _id, ini, e, _d in dados["periodos"]
                             if e == estado and ini >= inicio_txt)
            self.cartoes[estado].configure(text=str(quantidade))

    def _desenhar_grafico(self, dados, modo):
        ax = self.eixo
        ax.clear()
        tema.estilizar_eixo(ax)
        rotulos = dados["rotulos"]
        posicoes = range(len(rotulos))

        # Por hora: minutos. Por dia: horas (números menores, mais fáceis de ler)
        divisor, unidade = (60, "minutos") if modo == "hoje" else (3600, "horas")
        self.lbl_titulo_grafico.configure(
            text=f"TEMPO EM CADA ESTADO ({unidade.upper()} POR {'HORA' if modo == 'hoje' else 'DIA'})")

        base = [0.0] * len(rotulos)
        total_geral = 0
        for estado in (OK, ATENCAO, CORRECAO):  # ordem fixa das cores, de baixo para cima
            valores = [s / divisor for s in dados["segundos"][estado]]
            total_geral += sum(valores)
            # borda na cor do fundo = pequeno espaço entre os segmentos empilhados
            ax.bar(posicoes, valores, bottom=base, width=0.62, color=ESTADOS[estado]["cor"],
                   edgecolor=tema.SUPERFICIE, linewidth=1.5, label=ESTADOS[estado]["nome"])
            base = [b + v for b, v in zip(base, valores)]

        ax.set_ylabel(unidade)
        passo = 1 if len(rotulos) <= 12 else (2 if len(rotulos) <= 24 else 3)
        ax.set_xticks(list(posicoes)[::passo])
        ax.set_xticklabels(rotulos[::passo])
        ax.set_xlim(-0.6, len(rotulos) - 0.4)
        if total_geral == 0:
            ax.set_ylim(0, 1)
            ax.text(0.5, 0.5, "Sem dados neste período", transform=ax.transAxes,
                    ha="center", va="center", color=tema.TEXTO_SUAVE, fontsize=12)
        else:
            ax.set_ylim(0, max(base) * 1.15)
        legenda = ax.legend(loc="upper left", frameon=False, ncol=3, fontsize=9,
                            bbox_to_anchor=(0, 1.08))
        for texto in legenda.get_texts():
            texto.set_color(tema.TEXTO)
        self.figura.subplots_adjust(left=0.09, right=0.98, top=0.9, bottom=0.12)
        self.canvas.draw_idle()

    def _preencher_tabela(self, periodos, inicio):
        self.tabela.delete(*self.tabela.get_children())
        recentes = list(reversed(periodos))[:MAX_LINHAS_TABELA]  # mais recente primeiro
        for i, (id_periodo, inicio_txt, estado, duracao) in enumerate(recentes):
            data = datetime.strptime(inicio_txt, "%Y-%m-%d %H:%M:%S")
            if id_periodo == self.app.periodo_id:
                texto_duracao = f"{formatar_duracao(duracao)} (atual)"
            else:
                texto_duracao = formatar_duracao(duracao)
            nome = info_estado(estado)["nome"]
            self.tabela.insert("", "end", values=(data.strftime("%d/%m %H:%M:%S"),
                                                  f"● {nome}", texto_duracao),
                               tags=("par" if i % 2 == 0 else "impar",))
