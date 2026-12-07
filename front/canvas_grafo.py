"""Componente de visualizacao interativa do grafo de dependencias (tk.Canvas)."""

from __future__ import annotations

import math
import tkinter as tk
from collections import deque
from typing import Any, Callable

import customtkinter as ctk

from tema import (
    ALTURA_NO,
    CORES,
    ESPACAMENTO_X,
    ESPACAMENTO_Y,
    ESTILOS_NO,
    FONTES,
    LARGURA_NO,
    RAIO_BORDA,
)


class CanvasGrafo(ctk.CTkFrame):
    """Canvas 2D interativo com pan, zoom, layout em camadas e destaques semanticos."""

    def __init__(
        self,
        master: Any,
        on_selecionar_no: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(
            master,
            fg_color=CORES["bg_canvas"],
            corner_radius=0,
        )
        self._on_selecionar_no = on_selecionar_no

        self.canvas = tk.Canvas(
            self,
            bg=CORES["bg_canvas"],
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        # Dados do subgrafo atual
        self._pacote_raiz: str | None = None
        self._nos: dict[str, dict[str, Any]] = {}
        self._arestas: list[tuple[str, str]] = []
        self._posicoes: dict[str, tuple[float, float]] = {}

        # Estado visual de destaque (controlado pelas abas)
        self._estados_no: dict[str, str] = {}
        self._badges_no: dict[str, str] = {}
        self._arestas_destaque: dict[tuple[str, str], str] = {}
        self._no_selecionado: str | None = None

        # Camera (pan & zoom)
        self._escala: float = 1.0
        self._offset_x: float = 0.0
        self._offset_y: float = 0.0
        self._arrastando: bool = False
        self._drag_inicio: tuple[int, int] = (0, 0)
        self._drag_movido: bool = False

        # Mapa de tags de canvas -> nome do pacote
        self._item_para_no: dict[int, str] = {}

        # Eventos de interacao
        self.canvas.bind("<Configure>", self._ao_redimensionar)
        self.canvas.bind("<ButtonPress-1>", self._ao_pressionar)
        self.canvas.bind("<B1-Motion>", self._ao_arrastar)
        self.canvas.bind("<ButtonRelease-1>", self._ao_soltar)
        self.canvas.bind("<Button-4>", lambda e: self._aplicar_zoom(1.12, e.x, e.y))
        self.canvas.bind("<Button-5>", lambda e: self._aplicar_zoom(1 / 1.12, e.x, e.y))
        self.canvas.bind("<MouseWheel>", self._ao_scroll_mouse)

        self.mostrar_estado_vazio(
            "Pesquise um pacote na barra superior para inspecionar suas dependencias."
        )

    # ------------------------------------------------------------------
    # API publica (usada pelas Abas 1, 2 e 3)
    # ------------------------------------------------------------------
    def carregar_subgrafo(
        self,
        pacote_raiz: str,
        nos: list[dict[str, Any]],
        arestas: list[list[str] | tuple[str, str]],
    ) -> None:
        """Carrega os nos e arestas de um subgrafo, calcula o layout e centraliza."""
        self._pacote_raiz = pacote_raiz
        self._nos = {item["nome"]: item for item in nos}
        self._arestas = [
            (u, v) for u, v in arestas if u in self._nos and v in self._nos
        ]
        self._estados_no = {}
        self._badges_no = {}
        self._arestas_destaque = {}
        self._no_selecionado = None

        self._calcular_posicoes()
        self.centralizar()

    def limpar_destaques(self) -> None:
        """Restaura todos os nos para o estado neutro."""
        self._estados_no = {}
        self._badges_no = {}
        self._arestas_destaque = {}
        self._redesenhar()

    def destacar_ordem_instalacao(self, ordem: list[str]) -> None:
        """Pinta os nos da ordenacao topologica em verde com numeracao sequencial 1..N."""
        self._estados_no = {}
        self._badges_no = {}
        self._arestas_destaque = {}

        for indice, nome in enumerate(ordem, start=1):
            if nome in self._nos:
                self._estados_no[nome] = "instalacao"
                self._badges_no[nome] = str(indice)

        self._redesenhar()

    def destacar_ciclo(self, ciclo: list[str]) -> None:
        """Destaca em vermelho os nos e arestas envolvidos em um ciclo (deadlock)."""
        self._estados_no = {}
        self._badges_no = {}
        self._arestas_destaque = {}

        for nome in ciclo:
            if nome in self._nos:
                self._estados_no[nome] = "ciclo"

        for i in range(len(ciclo) - 1):
            u, v = ciclo[i], ciclo[i + 1]
            self._arestas_destaque[(u, v)] = "ciclo"

        self._redesenhar()

    def destacar_impacto(
        self, afetados: list[str], alvo: str | None = None
    ) -> None:
        """Destaca em vermelho os pacotes quebrados na simulacao de remocao (Aba 2)."""
        self._estados_no = {}
        self._badges_no = {}
        self._arestas_destaque = {}

        for nome in afetados:
            if nome in self._nos:
                self._estados_no[nome] = "impacto"

        if alvo and alvo in self._nos:
            self._estados_no[alvo] = "alvo"

        self._redesenhar()

    def destacar_rota(self, caminho: list[str]) -> None:
        """Destaca em azul os nos e arestas do menor caminho BFS (Aba 3)."""
        self._estados_no = {}
        self._badges_no = {}
        self._arestas_destaque = {}

        for indice, nome in enumerate(caminho, start=1):
            if nome in self._nos:
                self._estados_no[nome] = "rota"
                self._badges_no[nome] = str(indice)

        for i in range(len(caminho) - 1):
            u, v = caminho[i], caminho[i + 1]
            self._arestas_destaque[(u, v)] = "rota"

        self._redesenhar()

    def centralizar(self) -> None:
        """Ajusta zoom e deslocamento para enquadrar todo o subgrafo na viewport."""
        if not self._posicoes:
            self._redesenhar()
            return

        largura = max(self.canvas.winfo_width(), 640)
        altura = max(self.canvas.winfo_height(), 420)

        xs = [p[0] for p in self._posicoes.values()]
        ys = [p[1] for p in self._posicoes.values()]
        min_x = min(xs) - LARGURA_NO / 2
        max_x = max(xs) + LARGURA_NO / 2
        min_y = min(ys) - ALTURA_NO / 2
        max_y = max(ys) + ALTURA_NO / 2

        grafo_w = max(max_x - min_x, LARGURA_NO)
        grafo_h = max(max_y - min_y, ALTURA_NO)

        margem = 64.0
        escala_x = (largura - 2 * margem) / grafo_w
        escala_y = (altura - 2 * margem - 28) / grafo_h
        self._escala = max(0.35, min(1.15, escala_x, escala_y))

        centro_gx = (min_x + max_x) / 2
        centro_gy = (min_y + max_y) / 2
        self._offset_x = (largura / 2) - centro_gx * self._escala
        self._offset_y = ((altura - 24) / 2) - centro_gy * self._escala
        self._redesenhar()

    def mostrar_estado_vazio(self, mensagem: str) -> None:
        """Limpa o canvas e exibe uma orientacao discreta no centro."""
        self._nos = {}
        self._arestas = []
        self._posicoes = {}
        self._pacote_raiz = None
        self.canvas.delete("all")
        self._desenhar_grade()

        largura = max(self.canvas.winfo_width(), 640)
        altura = max(self.canvas.winfo_height(), 420)
        self.canvas.create_text(
            largura / 2,
            altura / 2,
            text=mensagem,
            fill=CORES["texto_secundario"],
            font=FONTES["corpo"],
            justify="center",
            tags="vazio",
        )
        self._desenhar_legenda()

    # ------------------------------------------------------------------
    # Layout hierarquico em camadas
    # ------------------------------------------------------------------
    def _calcular_posicoes(self) -> None:
        self._posicoes = {}
        if not self._nos or not self._pacote_raiz:
            return

        adj: dict[str, list[str]] = {nome: [] for nome in self._nos}
        for u, v in self._arestas:
            adj[u].append(v)

        camada: dict[str, int] = {self._pacote_raiz: 0}
        fila: deque[str] = deque([self._pacote_raiz])
        while fila:
            u = fila.popleft()
            for v in adj[u]:
                if v not in camada:
                    camada[v] = camada[u] + 1
                    fila.append(v)

        max_camada = max(camada.values(), default=0)
        for nome in sorted(self._nos):
            if nome not in camada:
                camada[nome] = max_camada + 1

        grupos: dict[int, list[str]] = {}
        for nome, nivel in camada.items():
            grupos.setdefault(nivel, []).append(nome)

        max_por_linha = 5
        linha_atual = 0
        for nivel in sorted(grupos):
            membros = sorted(grupos[nivel])
            for inicio in range(0, len(membros), max_por_linha):
                fatia = membros[inicio : inicio + max_por_linha]
                largura_total = (len(fatia) - 1) * ESPACAMENTO_X
                y = linha_atual * ESPACAMENTO_Y
                for idx, nome in enumerate(fatia):
                    x = -largura_total / 2 + idx * ESPACAMENTO_X
                    self._posicoes[nome] = (x, y)
                linha_atual += 1

    # ------------------------------------------------------------------
    # Renderizacao
    # ------------------------------------------------------------------
    def _mundo_para_tela(self, x: float, y: float) -> tuple[float, float]:
        return (x * self._escala + self._offset_x, y * self._escala + self._offset_y)

    def _redesenhar(self) -> None:
        self.canvas.delete("all")
        self._item_para_no.clear()
        self._desenhar_grade()

        if not self._nos:
            self._desenhar_legenda()
            return

        # 1. Arestas normais primeiro, depois arestas destacadas por cima
        for u, v in self._arestas:
            if (u, v) not in self._arestas_destaque:
                self._desenhar_aresta(u, v, tipo="normal")

        for (u, v), tipo in self._arestas_destaque.items():
            if u in self._posicoes and v in self._posicoes:
                self._desenhar_aresta(u, v, tipo=tipo)

        # 2. Nos retangulares
        for nome in self._nos:
            self._desenhar_no(nome)

        # 3. Legenda fixa no canto inferior esquerdo
        self._desenhar_legenda()

    def _desenhar_grade(self) -> None:
        largura = self.canvas.winfo_width()
        altura = self.canvas.winfo_height()
        if largura <= 1 or altura <= 1:
            return

        passo = max(20, int(28 * self._escala))
        start_x = int(self._offset_x) % passo
        start_y = int(self._offset_y) % passo
        cor = CORES["grade_canvas"]

        for x in range(start_x, largura, passo):
            for y in range(start_y, altura, passo):
                self.canvas.create_rectangle(
                    x, y, x + 1, y + 1, outline=cor, fill=cor, tags="grade"
                )

    def _desenhar_aresta(self, u: str, v: str, tipo: str) -> None:
        if u not in self._posicoes or v not in self._posicoes:
            return

        x1, y1 = self._mundo_para_tela(*self._posicoes[u])
        x2, y2 = self._mundo_para_tela(*self._posicoes[v])

        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-3:
            return

        meia_w = (LARGURA_NO * self._escala) / 2
        meia_h = (ALTURA_NO * self._escala) / 2

        px1, py1 = self._ponto_na_borda(x1, y1, dx, dy, meia_w, meia_h)
        px2, py2 = self._ponto_na_borda(x2, y2, -dx, -dy, meia_w, meia_h)

        if tipo == "ciclo":
            cor = CORES["aresta_ciclo"]
            espessura = max(1.8, 2.2 * self._escala)
        elif tipo == "rota":
            cor = CORES["aresta_rota"]
            espessura = max(1.8, 2.4 * self._escala)
        else:
            cor = CORES["aresta_normal"]
            espessura = max(1.0, 1.3 * self._escala)

        seta = (
            max(6, int(9 * self._escala)),
            max(8, int(11 * self._escala)),
            max(3, int(4 * self._escala)),
        )

        # Se a aresta conecta nos na mesma linha pulando um no intermediario,
        # desenha um arco suave por baixo para nao atravessar a caixa do meio.
        mesma_linha = abs(dy) < 2.0
        pula_no = abs(dx) > (ESPACAMENTO_X * self._escala * 1.1)
        if mesma_linha and pula_no:
            inicio_x, inicio_y = x1, y1 + meia_h
            fim_x, fim_y = x2, y2 + meia_h
            curvatura = max(26.0, 42.0 * self._escala)
            ctrl_x = (inicio_x + fim_x) / 2
            ctrl_y = inicio_y + curvatura
            self.canvas.create_line(
                inicio_x,
                inicio_y,
                ctrl_x,
                ctrl_y,
                fim_x,
                fim_y,
                fill=cor,
                width=espessura,
                arrow=tk.LAST,
                arrowshape=seta,
                smooth=True,
                splinesteps=16,
            )
            return

        self.canvas.create_line(
            px1,
            py1,
            px2,
            py2,
            fill=cor,
            width=espessura,
            arrow=tk.LAST,
            arrowshape=seta,
            smooth=False,
        )

    @staticmethod
    def _ponto_na_borda(
        cx: float, cy: float, dx: float, dy: float, meia_w: float, meia_h: float
    ) -> tuple[float, float]:
        """Calcula o ponto onde o vetor (dx, dy) cruza a borda da caixa."""
        tx = abs(meia_w / dx) if abs(dx) > 1e-6 else float("inf")
        ty = abs(meia_h / dy) if abs(dy) > 1e-6 else float("inf")
        t = min(tx, ty)
        return (cx + dx * t, cy + dy * t)

    def _desenhar_no(self, nome: str) -> None:
        cx, cy = self._mundo_para_tela(*self._posicoes[nome])
        w = LARGURA_NO * self._escala
        h = ALTURA_NO * self._escala
        x1, y1 = cx - w / 2, cy - h / 2
        x2, y2 = cx + w / 2, cy + h / 2

        estado = self._estados_no.get(nome)
        if not estado:
            estado = "alvo" if nome == self._pacote_raiz else "neutro"
        estilo = ESTILOS_NO[estado]

        borda = CORES["acento"] if nome == self._no_selecionado else estilo["outline"]
        largura_borda = 2.2 if nome == self._no_selecionado else 1.5
        raio = max(2.0, RAIO_BORDA * self._escala)

        caixa_id = self._desenhar_retangulo_arredondado(
            x1,
            y1,
            x2,
            y2,
            raio=raio,
            fill=estilo["fill"],
            outline=borda,
            width=largura_borda,
        )
        self._item_para_no[caixa_id] = nome

        rotulo = nome if len(nome) <= 20 else nome[:19] + "…"
        tam_fonte = max(7, int(round(10 * self._escala)))
        texto_id = self.canvas.create_text(
            cx,
            cy + (7 * self._escala if nome in self._badges_no else 0),
            text=rotulo,
            fill=estilo["text"],
            font=(FONTES["no_canvas"][0], tam_fonte, "normal"),
        )
        self._item_para_no[texto_id] = nome

        badge = self._badges_no.get(nome)
        if badge and self._escala >= 0.45:
            bw = max(16.0, (14 + 6 * len(badge)) * self._escala)
            bh = max(13.0, 16 * self._escala)
            bx1 = x1 + 4 * self._escala
            by1 = y1 + 4 * self._escala
            badge_id = self.canvas.create_rectangle(
                bx1,
                by1,
                bx1 + bw,
                by1 + bh,
                fill=estilo["badge_bg"],
                outline="",
            )
            tam_badge = max(7, int(round(8.5 * self._escala)))
            badge_txt = self.canvas.create_text(
                bx1 + bw / 2,
                by1 + bh / 2,
                text=badge,
                fill=estilo["badge_fg"],
                font=(FONTES["badge_canvas"][0], tam_badge, "bold"),
            )
            self._item_para_no[badge_id] = nome
            self._item_para_no[badge_txt] = nome

    def _desenhar_retangulo_arredondado(
        self, x1: float, y1: float, x2: float, y2: float, raio: float, **kwargs: Any
    ) -> int:
        r = min(raio, (x2 - x1) / 2, (y2 - y1) / 2)
        pontos = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]
        return self.canvas.create_polygon(pontos, smooth=True, splinesteps=10, **kwargs)

    def _desenhar_legenda(self) -> None:
        altura = self.canvas.winfo_height()
        if altura <= 40:
            return

        itens = [
            ("Neutro", ESTILOS_NO["neutro"]["fill"], ESTILOS_NO["neutro"]["outline"]),
            ("Instalacao", ESTILOS_NO["instalacao"]["fill"], ESTILOS_NO["instalacao"]["outline"]),
            ("Impacto / Ciclo", ESTILOS_NO["impacto"]["fill"], ESTILOS_NO["impacto"]["outline"]),
            ("Rota BFS", ESTILOS_NO["rota"]["fill"], ESTILOS_NO["rota"]["outline"]),
        ]

        x = 14
        y = altura - 20
        self.canvas.create_rectangle(
            8,
            altura - 34,
            344,
            altura - 6,
            fill=CORES["bg_topbar"],
            outline=CORES["borda"],
            width=1,
        )

        for rotulo, fill, outline in itens:
            self.canvas.create_rectangle(
                x, y - 5, x + 10, y + 5, fill=fill, outline=outline, width=1.2
            )
            txt = self.canvas.create_text(
                x + 15,
                y,
                text=rotulo,
                anchor="w",
                fill=CORES["texto_secundario"],
                font=FONTES["statusbar"],
            )
            bbox = self.canvas.bbox(txt)
            x = (bbox[2] + 12) if bbox else (x + 76)

    # ------------------------------------------------------------------
    # Eventos de camera e clique
    # ------------------------------------------------------------------
    def _ao_redimensionar(self, _evento: Any) -> None:
        if self._nos:
            self._redesenhar()
        else:
            self.mostrar_estado_vazio(
                "Pesquise um pacote na barra superior para inspecionar suas dependencias."
            )

    def _ao_pressionar(self, evento: Any) -> None:
        self._arrastando = True
        self._drag_inicio = (evento.x, evento.y)
        self._drag_movido = False

    def _ao_arrastar(self, evento: Any) -> None:
        if not self._arrastando:
            return
        dx = evento.x - self._drag_inicio[0]
        dy = evento.y - self._drag_inicio[1]
        if abs(dx) > 3 or abs(dy) > 3:
            self._drag_movido = True
        self._offset_x += dx
        self._offset_y += dy
        self._drag_inicio = (evento.x, evento.y)
        self._redesenhar()

    def _ao_soltar(self, evento: Any) -> None:
        self._arrastando = False
        if not self._drag_movido:
            itens = self.canvas.find_overlapping(
                evento.x - 1, evento.y - 1, evento.x + 1, evento.y + 1
            )
            for item_id in reversed(itens):
                nome = self._item_para_no.get(item_id)
                if nome:
                    self._no_selecionado = nome
                    self._redesenhar()
                    if self._on_selecionar_no:
                        self._on_selecionar_no(nome)
                    break

    def _ao_scroll_mouse(self, evento: Any) -> None:
        fator = 1.12 if evento.delta > 0 else (1 / 1.12)
        self._aplicar_zoom(fator, evento.x, evento.y)

    def _aplicar_zoom(self, fator: float, foco_x: float, foco_y: float) -> None:
        nova_escala = max(0.35, min(2.2, self._escala * fator))
        if abs(nova_escala - self._escala) < 1e-4:
            return

        razao = nova_escala / self._escala
        self._offset_x = foco_x - (foco_x - self._offset_x) * razao
        self._offset_y = foco_y - (foco_y - self._offset_y) * razao
        self._escala = nova_escala
        self._redesenhar()
