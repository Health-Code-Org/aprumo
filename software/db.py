"""
db.py — Histórico de estados de postura em SQLite (arquivo aprumo.db).

Cada linha da tabela `historico` é um "período": o momento em que um estado
começou, qual era o estado e quanto tempo ele durou.

    id | inicio              | estado   | duracao_s
    ---+---------------------+----------+----------
     1 | 2026-11-17 14:02:10 | ok       | 512.4
     2 | 2026-11-17 14:10:42 | atencao  | 61.0

A linha é criada quando o estado começa (duracao_s = NULL) e a duração é
atualizada quando ele termina — e também a cada 15 s enquanto está ativo, para
não perder dados se o programa fechar inesperadamente.
"""

import os
import sqlite3
from datetime import datetime, timedelta

from config import PASTA_PROJETO
from estados import ESTADOS

CAMINHO_DB = os.path.join(PASTA_PROJETO, "aprumo.db")
FORMATO_DATA = "%Y-%m-%d %H:%M:%S"


class BancoHistorico:
    """Acesso ao banco SQLite. Usado apenas pela thread da interface."""

    def __init__(self, caminho=CAMINHO_DB):
        self.con = sqlite3.connect(caminho)
        self.con.execute("""
            CREATE TABLE IF NOT EXISTS historico (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                inicio    TEXT NOT NULL,   -- data/hora local 'AAAA-MM-DD HH:MM:SS'
                estado    TEXT NOT NULL,   -- 'ok', 'atencao', 'correcao' ou 'ausente'
                duracao_s REAL             -- duração em segundos
            )
        """)
        self.con.execute("CREATE INDEX IF NOT EXISTS idx_historico_inicio ON historico(inicio)")
        # Períodos que ficaram sem duração (programa fechado à força logo no início)
        self.con.execute("UPDATE historico SET duracao_s = 0 WHERE duracao_s IS NULL")
        self.con.commit()

    def fechar(self):
        self.con.close()

    # -------------------------------------------------------------- gravação
    def iniciar_periodo(self, estado, instante):
        """Registra o início de um estado. `instante` é um timestamp (time.time()).
        Retorna o id da linha criada."""
        inicio = datetime.fromtimestamp(instante).strftime(FORMATO_DATA)
        cursor = self.con.execute(
            "INSERT INTO historico (inicio, estado, duracao_s) VALUES (?, ?, NULL)",
            (inicio, estado))
        self.con.commit()
        return cursor.lastrowid

    def atualizar_duracao(self, id_periodo, duracao_s):
        """Atualiza a duração (em segundos) de um período."""
        self.con.execute("UPDATE historico SET duracao_s = ? WHERE id = ?",
                         (round(duracao_s, 1), id_periodo))
        self.con.commit()

    # -------------------------------------------------------------- consultas
    def periodos_entre(self, inicio, fim):
        """Períodos que se sobrepõem ao intervalo [inicio, fim), do mais antigo ao
        mais recente. Retorna uma lista de tuplas (id, inicio, estado, duracao_s)."""
        cursor = self.con.execute("""
            SELECT id, inicio, estado, duracao_s FROM historico
            WHERE inicio < ?
              AND julianday(inicio) + COALESCE(duracao_s, 0) / 86400.0 > julianday(?)
            ORDER BY inicio, id
        """, (fim.strftime(FORMATO_DATA), inicio.strftime(FORMATO_DATA)))
        return cursor.fetchall()

    def tempo_por_intervalo(self, modo, agora=None):
        """Soma o tempo (em segundos) passado em cada estado, dividido em intervalos.

        modo: 'hoje' -> 24 barras, uma por hora do dia atual
              '7d'   -> 7 barras, uma por dia
              '30d'  -> 30 barras, uma por dia

        Retorna um dicionário com:
            rotulos   lista de textos do eixo X
            segundos  {estado: [segundos em cada intervalo]}
            periodos  lista de períodos do intervalo (para a tabela)
            inicio, fim
        """
        agora = agora or datetime.now()
        meia_noite = agora.replace(hour=0, minute=0, second=0, microsecond=0)
        if modo == "hoje":
            inicio, passo, quantidade = meia_noite, timedelta(hours=1), 24
            rotulos = [f"{h:02d}h" for h in range(24)]
        else:
            quantidade = 7 if modo == "7d" else 30
            inicio = meia_noite - timedelta(days=quantidade - 1)
            passo = timedelta(days=1)
            rotulos = [(inicio + i * passo).strftime("%d/%m") for i in range(quantidade)]
        fim = inicio + quantidade * passo

        # Só os estados de postura entram nas somas: o tempo Ausente (pessoa fora
        # da cadeira) não conta como tempo monitorado
        segundos = {estado: [0.0] * quantidade for estado in ESTADOS}
        periodos = self.periodos_entre(inicio, fim)
        for _id, inicio_txt, estado, duracao in periodos:
            if estado not in segundos:
                continue
            ini_periodo = datetime.strptime(inicio_txt, FORMATO_DATA)
            fim_periodo = ini_periodo + timedelta(seconds=duracao or 0)
            # Recorta o período para dentro do intervalo pedido
            a, b = max(ini_periodo, inicio), min(fim_periodo, fim)
            # Um período pode atravessar várias horas/dias: distribui o tempo entre elas
            while a < b:
                indice = int((a - inicio) / passo)
                fim_intervalo = inicio + (indice + 1) * passo
                trecho_fim = min(b, fim_intervalo)
                segundos[estado][indice] += (trecho_fim - a).total_seconds()
                a = trecho_fim

        return {"rotulos": rotulos, "segundos": segundos, "periodos": periodos,
                "inicio": inicio, "fim": fim}
