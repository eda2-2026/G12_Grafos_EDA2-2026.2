"""Tokens visuais da interface — tema Ubuntu Yaru Dark."""

from __future__ import annotations

# Superficies principais (grafite quente GNOME / Ubuntu 24.04)
CORES = {
    "bg_janela": "#1E1E1E",
    "bg_topbar": "#242424",
    "bg_painel": "#202020",
    "bg_canvas": "#181818",
    "bg_input": "#1A1A1A",
    "bg_item": "#262628",
    "bg_item_hover": "#2E2E32",
    "bg_statusbar": "#1C1C1C",
    "borda": "#383838",
    "borda_input": "#46464A",
    "grade_canvas": "#2A2A2E",
    "texto": "#ECECEC",
    "texto_secundario": "#A0A0A8",
    "texto_muted": "#72727A",
    # Acento principal Ubuntu Orange (discreto: botao primario e foco)
    "acento": "#E95420",
    "acento_hover": "#D14615",
    # Estados de alerta / status
    "erro_bg": "#3A191E",
    "erro_borda": "#D9534F",
    "erro_texto": "#F5B7B1",
    "sucesso_texto": "#52B788",
    # Arestas do grafo
    "aresta_normal": "#646B78",
    "aresta_ciclo": "#E05A55",
    "aresta_rota": "#4EA8DE",
}

# Estilos semanticos para os nos retangulares no CanvasGrafo
ESTILOS_NO = {
    "neutro": {
        "fill": "#2A2A2D",
        "outline": "#4A4A50",
        "text": "#E4E4E7",
        "badge_bg": "#3D3D42",
        "badge_fg": "#E4E4E7",
    },
    "alvo": {
        "fill": "#2E2623",
        "outline": "#E95420",
        "text": "#FFFFFF",
        "badge_bg": "#E95420",
        "badge_fg": "#FFFFFF",
    },
    "instalacao": {
        "fill": "#1B3B2B",
        "outline": "#3FA66C",
        "text": "#EAF7EF",
        "badge_bg": "#2B6E4A",
        "badge_fg": "#FFFFFF",
    },
    "impacto": {
        "fill": "#4A1C24",
        "outline": "#D9534F",
        "text": "#FCEAEA",
        "badge_bg": "#B83B37",
        "badge_fg": "#FFFFFF",
    },
    "ciclo": {
        "fill": "#4A1C24",
        "outline": "#E05A55",
        "text": "#FFFFFF",
        "badge_bg": "#C93B36",
        "badge_fg": "#FFFFFF",
    },
    "rota": {
        "fill": "#1A3A52",
        "outline": "#4EA8DE",
        "text": "#EAF6FF",
        "badge_bg": "#2B6E99",
        "badge_fg": "#FFFFFF",
    },
}

# Tipografia nativa Linux (fallback automatico do Tk caso Ubuntu nao esteja instalada)
FONTE_UI = "Ubuntu"
FONTE_MONO = "Ubuntu Mono"

FONTES = {
    "titulo_topbar": (FONTE_UI, 13, "normal"),
    "subtitulo": (FONTE_UI, 12, "bold"),
    "corpo": (FONTE_UI, 12, "normal"),
    "pequeno": (FONTE_UI, 11, "normal"),
    "botao": (FONTE_UI, 12, "bold"),
    "mono": (FONTE_MONO, 12, "normal"),
    "mono_bold": (FONTE_MONO, 12, "bold"),
    "mono_pequeno": (FONTE_MONO, 11, "normal"),
    "no_canvas": (FONTE_MONO, 10, "normal"),
    "badge_canvas": (FONTE_MONO, 9, "bold"),
    "statusbar": (FONTE_MONO, 10, "normal"),
}

# Geometria utilitaria limpa
RAIO_BORDA = 4
LARGURA_NO = 176
ALTURA_NO = 52
ESPACAMENTO_X = 220
ESPACAMENTO_Y = 106
MAX_NOS_SUBGRAFO_PADRAO = 45
