"""
utils.py — Funções auxiliares pequenas usadas em vários módulos do Aprumo.
"""


def hex_para_rgb(cor_hex):
    """Converte uma cor '#RRGGBB' em uma tupla (r, g, b) de 0 a 255.

    Exemplo: '#10B981' -> (16, 185, 129)
    """
    cor = cor_hex.lstrip("#")
    return tuple(int(cor[i:i + 2], 16) for i in (0, 2, 4))


def formatar_duracao(segundos):
    """Formata uma duração em segundos de forma legível (ex: '1h 05min', '3min 12s')."""
    if segundos is None:
        return "—"
    total = int(round(segundos))
    horas, resto = divmod(total, 3600)
    minutos, seg = divmod(resto, 60)
    if horas:
        return f"{horas}h {minutos:02d}min"
    if minutos:
        return f"{minutos}min {seg:02d}s"
    return f"{seg}s"


def formatar_cronometro(segundos):
    """Formata segundos como cronômetro: 'MM:SS' ou 'H:MM:SS'."""
    total = max(0, int(segundos))
    horas, resto = divmod(total, 3600)
    minutos, seg = divmod(resto, 60)
    if horas:
        return f"{horas}:{minutos:02d}:{seg:02d}"
    return f"{minutos:02d}:{seg:02d}"


def ler_numero(texto):
    """Converte o texto digitado pelo usuário em float, aceitando vírgula decimal.

    Retorna None se o texto não for um número válido.
    """
    try:
        return float(str(texto).strip().replace(",", "."))
    except ValueError:
        return None
