#!/usr/bin/env python3
"""Interface grafica principal do APT Dependency Inspector (CustomTkinter)."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from typing import Any

import customtkinter as ctk

DIRETORIO_FRONT = Path(__file__).resolve().parent
if str(DIRETORIO_FRONT) not in sys.path:
    sys.path.insert(0, str(DIRETORIO_FRONT))

from canvas_grafo import CanvasGrafo
from conexao_backend import BackendError, ConexaoBackend
from tema import CORES, FONTES, MAX_NOS_SUBGRAFO_PADRAO, RAIO_BORDA


def formatar_milhar(valor: int) -> str:
    return f"{valor:,}".replace(",", ".")


class AplicacaoAPT(ctk.CTk):
    """Janela principal em split view com Canvas interativo e painel de 3 abas."""

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        self.title("APT Dependency Inspector — Ubuntu 24.04")
        self.geometry("1320x820")
        self.minsize(1020, 640)
        self.configure(fg_color=CORES["bg_janela"])

        # Conexao com o daemon em C (compila automaticamente se main.out nao existir)
        self.backend = ConexaoBackend()

        # Estado da consulta atual (compartilhado entre canvas e abas)
        self.pacote_atual: str | None = None
        self._metadados_nos: dict[str, dict[str, Any]] = {}
        self._ultimo_resultado_dfs: dict[str, Any] | None = None
        self._ultimo_resultado_impacto: dict[str, Any] | None = None
        self._ultimo_resultado_rota: dict[str, Any] | None = None
        self._ultimo_subgrafo: dict[str, Any] | None = None
        self._debounce_busca_id: str | None = None
        self._popup_sugestoes: tk.Toplevel | None = None

        self._construir_topbar()
        self._construir_corpo_dividido()
        self._construir_statusbar()

        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)
        self.bind("<Button-1>", self._fechar_sugestoes_se_fora, add="+")

    # ------------------------------------------------------------------
    # Construcao da interface
    # ------------------------------------------------------------------
    def _construir_topbar(self) -> None:
        self.topbar = ctk.CTkFrame(
            self,
            height=54,
            fg_color=CORES["bg_topbar"],
            corner_radius=0,
        )
        self.topbar.pack(fill="x", side="top")
        self.topbar.pack_propagate(False)

        total_pacotes = int(self.backend.info_inicial.get("vertices", 0))
        self.lbl_base = ctk.CTkLabel(
            self.topbar,
            text=f"Base do Ubuntu: {formatar_milhar(total_pacotes)} pacotes carregados",
            text_color=CORES["texto"],
            font=FONTES["titulo_topbar"],
        )
        self.lbl_base.pack(side="left", padx=18)

        # Controles de pesquisa a direita
        controles = ctk.CTkFrame(self.topbar, fg_color="transparent")
        controles.pack(side="right", padx=16)

        self.entry_busca = ctk.CTkEntry(
            controles,
            width=290,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color=CORES["bg_input"],
            border_color=CORES["borda_input"],
            border_width=1,
            text_color=CORES["texto"],
            placeholder_text="Buscar pacote (ex.: sphinx-doc, curl)",
            placeholder_text_color=CORES["texto_muted"],
            font=FONTES["mono"],
        )
        self.entry_busca.pack(side="left", padx=(0, 8))
        self.entry_busca.bind("<Return>", lambda _e: self.analisar_pacote_atual())
        self.entry_busca.bind("<KeyRelease>", self._ao_digitar_busca)
        self.entry_busca.bind("<Escape>", lambda _e: self._fechar_sugestoes())

        self.btn_analisar = ctk.CTkButton(
            controles,
            text="Analisar",
            width=96,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color=CORES["acento"],
            hover_color=CORES["acento_hover"],
            text_color="#FFFFFF",
            font=FONTES["botao"],
            command=self.analisar_pacote_atual,
        )
        self.btn_analisar.pack(side="left", padx=(0, 8))

        self.btn_centralizar = ctk.CTkButton(
            controles,
            text="Centralizar",
            width=92,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color=CORES["bg_item"],
            hover_color=CORES["bg_item_hover"],
            border_width=1,
            border_color=CORES["borda"],
            text_color=CORES["texto"],
            font=FONTES["pequeno"],
            command=self._centralizar_canvas,
        )
        self.btn_centralizar.pack(side="left")

        # Divisoria inferior da barra superior
        ctk.CTkFrame(self, height=1, fg_color=CORES["borda"], corner_radius=0).pack(
            fill="x", side="top"
        )

    def _construir_corpo_dividido(self) -> None:
        corpo = ctk.CTkFrame(self, fg_color=CORES["bg_janela"], corner_radius=0)
        corpo.pack(fill="both", expand=True)
        corpo.grid_columnconfigure(0, weight=7)
        corpo.grid_columnconfigure(1, weight=0)
        corpo.grid_columnconfigure(2, weight=3, minsize=360)
        corpo.grid_rowconfigure(0, weight=1)

        # Painel esquerdo: Canvas interativo do grafo
        self.canvas_grafo = CanvasGrafo(
            corpo, on_selecionar_no=self._ao_selecionar_no
        )
        self.canvas_grafo.grid(row=0, column=0, sticky="nsew")

        # Divisoria vertical 1px
        ctk.CTkFrame(corpo, width=1, fg_color=CORES["borda"], corner_radius=0).grid(
            row=0, column=1, sticky="ns"
        )

        # Painel direito: Tabview com 3 abas
        painel_direito = ctk.CTkFrame(
            corpo, fg_color=CORES["bg_painel"], corner_radius=0
        )
        painel_direito.grid(row=0, column=2, sticky="nsew")
        painel_direito.grid_rowconfigure(0, weight=1)
        painel_direito.grid_columnconfigure(0, weight=1)

        self.tabs = ctk.CTkTabview(
            painel_direito,
            fg_color=CORES["bg_painel"],
            segmented_button_fg_color=CORES["bg_topbar"],
            segmented_button_selected_color=CORES["acento"],
            segmented_button_selected_hover_color=CORES["acento_hover"],
            segmented_button_unselected_color=CORES["bg_topbar"],
            segmented_button_unselected_hover_color=CORES["bg_item_hover"],
            text_color=CORES["texto"],
            text_color_disabled=CORES["texto_muted"],
            corner_radius=RAIO_BORDA,
            border_width=0,
            command=self._ao_trocar_aba,
        )
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=10, pady=(6, 10))

        self.aba_instalacao = self.tabs.add("Instalacao")
        self.aba_impacto = self.tabs.add("Impacto")
        self.aba_rota = self.tabs.add("Rota BFS")

        self._construir_aba_instalacao()
        self._construir_aba_impacto()
        self._construir_aba_rota()

    def _construir_aba_instalacao(self) -> None:
        self.aba_instalacao.grid_columnconfigure(0, weight=1)
        self.aba_instalacao.grid_rowconfigure(2, weight=1)

        # Cabecalho discreto da Aba 1
        self.lbl_resumo_aba1 = ctk.CTkLabel(
            self.aba_instalacao,
            text="Nenhum pacote analisado.",
            text_color=CORES["texto_secundario"],
            font=FONTES["pequeno"],
            anchor="w",
        )
        self.lbl_resumo_aba1.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 6))

        # Banner de alerta (exibido apenas quando houver ciclo/deadlock ou erro)
        self.frame_alerta = ctk.CTkFrame(
            self.aba_instalacao,
            fg_color=CORES["erro_bg"],
            border_color=CORES["erro_borda"],
            border_width=1,
            corner_radius=RAIO_BORDA,
        )
        self.lbl_alerta_titulo = ctk.CTkLabel(
            self.frame_alerta,
            text="Dependencia circular detectada (Deadlock)",
            text_color=CORES["erro_texto"],
            font=FONTES["subtitulo"],
            anchor="w",
        )
        self.lbl_alerta_titulo.pack(fill="x", padx=10, pady=(8, 2))

        self.lbl_alerta_detalhe = ctk.CTkLabel(
            self.frame_alerta,
            text="",
            text_color=CORES["texto"],
            font=FONTES["mono_pequeno"],
            anchor="w",
            justify="left",
            wraplength=310,
        )
        self.lbl_alerta_detalhe.pack(fill="x", padx=10, pady=(0, 8))

        # Lista rolavel da Ordenacao Topologica
        self.lista_ordem = ctk.CTkScrollableFrame(
            self.aba_instalacao,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=CORES["borda"],
            scrollbar_button_hover_color=CORES["borda_input"],
        )
        self.lista_ordem.grid(row=2, column=0, sticky="nsew", padx=2, pady=(4, 0))
        self.lista_ordem.grid_columnconfigure(0, weight=1)

    def _construir_aba_impacto(self) -> None:
        self.aba_impacto.grid_columnconfigure(0, weight=1)
        self.aba_impacto.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            self.aba_impacto,
            text="Pacote a remover (Grafo Reverso):",
            text_color=CORES["texto_secundario"],
            font=FONTES["pequeno"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))

        controles = ctk.CTkFrame(self.aba_impacto, fg_color="transparent")
        controles.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 8))
        controles.grid_columnconfigure(0, weight=1)

        self.entry_impacto = ctk.CTkEntry(
            controles,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color=CORES["bg_input"],
            border_color=CORES["borda_input"],
            border_width=1,
            text_color=CORES["texto"],
            placeholder_text="ex.: libc6, libssl3t64",
            placeholder_text_color=CORES["texto_muted"],
            font=FONTES["mono"],
        )
        self.entry_impacto.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.entry_impacto.bind("<Return>", lambda _e: self.simular_impacto_atual())

        self.btn_simular_impacto = ctk.CTkButton(
            controles,
            text="Simular Desinstalacao",
            width=150,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color="#B83B37",
            hover_color="#9A2E2B",
            text_color="#FFFFFF",
            font=FONTES["botao"],
            command=self.simular_impacto_atual,
        )
        self.btn_simular_impacto.grid(row=0, column=1)

        self.lbl_resumo_aba2 = ctk.CTkLabel(
            self.aba_impacto,
            text="Selecione ou digite um pacote para simular a remocao.",
            text_color=CORES["texto_secundario"],
            font=FONTES["pequeno"],
            anchor="w",
            justify="left",
            wraplength=330,
        )
        self.lbl_resumo_aba2.grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 6))

        self.lista_impacto = ctk.CTkScrollableFrame(
            self.aba_impacto,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=CORES["borda"],
            scrollbar_button_hover_color=CORES["borda_input"],
        )
        self.lista_impacto.grid(row=3, column=0, sticky="nsew", padx=2, pady=(2, 0))
        self.lista_impacto.grid_columnconfigure(0, weight=1)

    def _construir_aba_rota(self) -> None:
        self.aba_rota.grid_columnconfigure(0, weight=1)
        self.aba_rota.grid_rowconfigure(5, weight=1)

        ctk.CTkLabel(
            self.aba_rota,
            text="Pacote de origem:",
            text_color=CORES["texto_secundario"],
            font=FONTES["pequeno"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 2))

        self.combo_rota_origem = ctk.CTkComboBox(
            self.aba_rota,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color=CORES["bg_input"],
            border_color=CORES["borda_input"],
            border_width=1,
            button_color=CORES["bg_item"],
            button_hover_color=CORES["bg_item_hover"],
            dropdown_fg_color=CORES["bg_topbar"],
            dropdown_hover_color=CORES["bg_item_hover"],
            dropdown_text_color=CORES["texto"],
            text_color=CORES["texto"],
            font=FONTES["mono"],
            values=[],
        )
        self.combo_rota_origem.set("")
        self.combo_rota_origem.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 6))

        ctk.CTkLabel(
            self.aba_rota,
            text="Pacote de destino:",
            text_color=CORES["texto_secundario"],
            font=FONTES["pequeno"],
            anchor="w",
        ).grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 2))

        linha_dest = ctk.CTkFrame(self.aba_rota, fg_color="transparent")
        linha_dest.grid(row=3, column=0, sticky="ew", padx=6, pady=(0, 8))
        linha_dest.grid_columnconfigure(0, weight=1)

        self.combo_rota_destino = ctk.CTkComboBox(
            linha_dest,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color=CORES["bg_input"],
            border_color=CORES["borda_input"],
            border_width=1,
            button_color=CORES["bg_item"],
            button_hover_color=CORES["bg_item_hover"],
            dropdown_fg_color=CORES["bg_topbar"],
            dropdown_hover_color=CORES["bg_item_hover"],
            dropdown_text_color=CORES["texto"],
            text_color=CORES["texto"],
            font=FONTES["mono"],
            values=[],
        )
        self.combo_rota_destino.set("")
        self.combo_rota_destino.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.btn_buscar_rota = ctk.CTkButton(
            linha_dest,
            text="Buscar Rota",
            width=110,
            height=34,
            corner_radius=RAIO_BORDA,
            fg_color="#2B6E99",
            hover_color="#22577A",
            text_color="#FFFFFF",
            font=FONTES["botao"],
            command=self.buscar_rota_atual,
        )
        self.btn_buscar_rota.grid(row=0, column=1)

        self.lbl_resumo_aba3 = ctk.CTkLabel(
            self.aba_rota,
            text="Escolha origem e destino para calcular o menor caminho (BFS).",
            text_color=CORES["texto_secundario"],
            font=FONTES["pequeno"],
            anchor="w",
            justify="left",
            wraplength=330,
        )
        self.lbl_resumo_aba3.grid(row=4, column=0, sticky="ew", padx=6, pady=(0, 6))

        self.lista_rota = ctk.CTkScrollableFrame(
            self.aba_rota,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=CORES["borda"],
            scrollbar_button_hover_color=CORES["borda_input"],
        )
        self.lista_rota.grid(row=5, column=0, sticky="nsew", padx=2, pady=(2, 0))
        self.lista_rota.grid_columnconfigure(0, weight=1)

    def _construir_statusbar(self) -> None:
        ctk.CTkFrame(self, height=1, fg_color=CORES["borda"], corner_radius=0).pack(
            fill="x", side="bottom"
        )
        self.statusbar = ctk.CTkFrame(
            self,
            height=28,
            fg_color=CORES["bg_statusbar"],
            corner_radius=0,
        )
        self.statusbar.pack(fill="x", side="bottom")
        self.statusbar.pack_propagate(False)

        tempo_carga = int(self.backend.info_inicial.get("tempo_carga_us", 0))
        self.lbl_status_esq = ctk.CTkLabel(
            self.statusbar,
            text=f"Complexidade: O(V + E)  |  Carga inicial: {tempo_carga} us",
            text_color=CORES["texto_secundario"],
            font=FONTES["statusbar"],
        )
        self.lbl_status_esq.pack(side="left", padx=14)

        self.lbl_status_dir = ctk.CTkLabel(
            self.statusbar,
            text="Arraste para mover  |  Scroll para zoom",
            text_color=CORES["texto_muted"],
            font=FONTES["statusbar"],
        )
        self.lbl_status_dir.pack(side="right", padx=14)

    # ------------------------------------------------------------------
    # Acoes principais (Aba 1 + Canvas)
    # ------------------------------------------------------------------
    def analisar_pacote_atual(self, nome_forcado: str | None = None) -> None:
        self._fechar_sugestoes()
        pacote = (nome_forcado if nome_forcado is not None else self.entry_busca.get()).strip()
        if not pacote:
            return

        if nome_forcado is not None:
            self.entry_busca.delete(0, "end")
            self.entry_busca.insert(0, pacote)

        try:
            subgrafo = self.backend.obter_subgrafo(
                pacote, max_nos=MAX_NOS_SUBGRAFO_PADRAO
            )
            resultado_dfs = self.backend.analisar_pacote(pacote)
        except (BackendError, ValueError, TimeoutError) as exc:
            self._mostrar_erro_aba1(str(exc))
            return

        self.pacote_atual = pacote
        self._ultimo_subgrafo = subgrafo
        self._ultimo_resultado_dfs = resultado_dfs
        self._ultimo_resultado_impacto = None
        self._ultimo_resultado_rota = None
        self._metadados_nos = {no["nome"]: no for no in subgrafo["nos"]}

        self.canvas_grafo.carregar_subgrafo(
            pacote_raiz=pacote,
            nos=subgrafo["nos"],
            arestas=subgrafo["arestas"],
        )

        self._sincronizar_campos_abas(pacote)
        self.tabs.set("Instalacao")
        self._renderizar_resultado_aba1(resultado_dfs, subgrafo)

    def _renderizar_resultado_aba1(
        self, resultado: dict[str, Any], subgrafo: dict[str, Any]
    ) -> None:
        self._limpar_lista_ordem()
        self.frame_alerta.grid_forget()

        total_nos = len(subgrafo["nos"])
        total_arestas = len(subgrafo["arestas"])
        tempo_us = int(resultado.get("tempo_us", 0))
        nota_truncado = " (exibicao limitada)" if subgrafo.get("truncado") else ""

        if resultado.get("status") == "CICLO":
            ciclo: list[str] = resultado.get("ciclo", [])
            cadeia = " -> ".join(ciclo)
            self.lbl_resumo_aba1.configure(
                text=f"Pacote '{resultado['pacote']}': ordenacao bloqueada por ciclo.",
                text_color=CORES["erro_texto"],
            )
            self.lbl_alerta_titulo.configure(
                text="Dependencia circular detectada (Deadlock)"
            )
            self.lbl_alerta_detalhe.configure(text=cadeia)
            self.frame_alerta.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))

            self.canvas_grafo.destacar_ciclo(ciclo)
            self.lbl_status_esq.configure(
                text=(
                    f"Complexidade: O(V + E)  |  DFS (Ciclo): {tempo_us} us  |  "
                    f"Subgrafo: {total_nos} nos, {total_arestas} arestas{nota_truncado}"
                )
            )
            return

        ordem: list[str] = resultado.get("ordem", [])
        self.lbl_resumo_aba1.configure(
            text=f"Ordem valida de instalacao: {len(ordem)} pacote(s) (base -> alvo){nota_truncado}",
            text_color=CORES["sucesso_texto"],
        )

        for idx, nome in enumerate(ordem, start=1):
            meta = self._metadados_nos.get(nome)
            tamanho_kb = int(meta["tamanho_kb"]) if meta else 0
            self._adicionar_linha_ordem(idx, nome, tamanho_kb)

        self.canvas_grafo.destacar_ordem_instalacao(ordem)
        self.lbl_status_esq.configure(
            text=(
                f"Complexidade: O(V + E)  |  DFS + TopoSort: {tempo_us} us  |  "
                f"Subgrafo: {total_nos} nos, {total_arestas} arestas{nota_truncado}"
            )
        )

    def _adicionar_linha_ordem(
        self, indice: int, nome: str, tamanho_kb: int
    ) -> None:
        linha = ctk.CTkFrame(
            self.lista_ordem,
            fg_color="transparent",
            corner_radius=0,
        )
        linha.pack(fill="x", pady=0)

        conteudo = ctk.CTkFrame(linha, fg_color="transparent")
        conteudo.pack(fill="x", padx=6, pady=6)

        lbl_nome = ctk.CTkLabel(
            conteudo,
            text=f"{indice}. {nome}",
            text_color=CORES["texto"],
            font=FONTES["mono"],
            anchor="w",
        )
        lbl_nome.pack(side="left", fill="x", expand=True)

        texto_tam = f"{formatar_milhar(tamanho_kb)} KB" if tamanho_kb > 0 else "—"
        lbl_tam = ctk.CTkLabel(
            conteudo,
            text=texto_tam,
            text_color=CORES["texto_secundario"],
            font=FONTES["mono_pequeno"],
            anchor="e",
        )
        lbl_tam.pack(side="right", padx=(8, 0))

        # Divisoria sutil 1px entre itens
        ctk.CTkFrame(
            linha, height=1, fg_color=CORES["borda"], corner_radius=0
        ).pack(fill="x")

    def _mostrar_erro_aba1(self, mensagem: str) -> None:
        self._limpar_lista_ordem()
        self.lbl_resumo_aba1.configure(
            text="Nao foi possivel analisar o pacote.",
            text_color=CORES["erro_texto"],
        )
        self.lbl_alerta_titulo.configure(text="Erro na consulta")
        self.lbl_alerta_detalhe.configure(text=mensagem)
        self.frame_alerta.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))
        self.lbl_status_dir.configure(text=mensagem)

    def _limpar_lista_ordem(self) -> None:
        self._limpar_container(self.lista_ordem)

    @staticmethod
    def _limpar_container(container: ctk.CTkScrollableFrame) -> None:
        for widget in container.winfo_children():
            widget.destroy()

    def _adicionar_linha_simples(
        self,
        container: ctk.CTkScrollableFrame,
        texto_esq: str,
        texto_dir: str = "",
        cor_esq: str | None = None,
    ) -> None:
        linha = ctk.CTkFrame(container, fg_color="transparent", corner_radius=0)
        linha.pack(fill="x", pady=0)

        conteudo = ctk.CTkFrame(linha, fg_color="transparent")
        conteudo.pack(fill="x", padx=6, pady=6)

        ctk.CTkLabel(
            conteudo,
            text=texto_esq,
            text_color=cor_esq or CORES["texto"],
            font=FONTES["mono"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        if texto_dir:
            ctk.CTkLabel(
                conteudo,
                text=texto_dir,
                text_color=CORES["texto_secundario"],
                font=FONTES["mono_pequeno"],
                anchor="e",
            ).pack(side="right", padx=(8, 0))

        ctk.CTkFrame(
            linha, height=1, fg_color=CORES["borda"], corner_radius=0
        ).pack(fill="x")

    def _sincronizar_campos_abas(self, pacote: str) -> None:
        nos_ordenados = sorted(self._metadados_nos.keys())
        self.combo_rota_origem.configure(values=nos_ordenados)
        self.combo_rota_destino.configure(values=nos_ordenados)

        self.entry_impacto.delete(0, "end")
        self.entry_impacto.insert(0, pacote)
        self.combo_rota_origem.set(pacote)
        if not self.combo_rota_destino.get().strip() and len(nos_ordenados) > 1:
            for nome in nos_ordenados:
                if nome != pacote:
                    self.combo_rota_destino.set(nome)
                    break

    def _garantir_subgrafo_no_canvas(self, pacote: str) -> None:
        if pacote in self._metadados_nos and self._ultimo_subgrafo is not None:
            return
        subgrafo = self.backend.obter_subgrafo(
            pacote, max_nos=MAX_NOS_SUBGRAFO_PADRAO
        )
        self.pacote_atual = pacote
        self._ultimo_subgrafo = subgrafo
        self._metadados_nos = {no["nome"]: no for no in subgrafo["nos"]}
        self.canvas_grafo.carregar_subgrafo(
            pacote_raiz=pacote,
            nos=subgrafo["nos"],
            arestas=subgrafo["arestas"],
        )

    def simular_impacto_atual(self) -> None:
        pacote = self.entry_impacto.get().strip()
        if not pacote:
            return

        self._limpar_container(self.lista_impacto)
        try:
            self._garantir_subgrafo_no_canvas(pacote)
            resultado = self.backend.simular_impacto(pacote)
        except (BackendError, ValueError, TimeoutError) as exc:
            self.lbl_resumo_aba2.configure(
                text=f"Erro ao simular impacto: {exc}",
                text_color=CORES["erro_texto"],
            )
            self.lbl_status_dir.configure(text=str(exc))
            return

        self._ultimo_resultado_impacto = resultado
        afetados: list[str] = resultado.get("afetados", [])
        qtd = int(resultado.get("quantidade", len(afetados)))
        tempo_us = int(resultado.get("tempo_us", 0))

        if qtd == 0:
            self.lbl_resumo_aba2.configure(
                text=f"Remover '{pacote}' nao quebra nenhum outro pacote.",
                text_color=CORES["sucesso_texto"],
            )
        else:
            self.lbl_resumo_aba2.configure(
                text=(
                    f"Remover '{pacote}' quebra {formatar_milhar(qtd)} pacote(s) "
                    f"dependente(s)."
                ),
                text_color=CORES["erro_texto"],
            )

        limite_lista = 150
        for idx, nome in enumerate(afetados[:limite_lista], start=1):
            self._adicionar_linha_simples(
                self.lista_impacto, f"{idx}. {nome}", "quebrado"
            )

        if qtd > limite_lista:
            restante = qtd - limite_lista
            self._adicionar_linha_simples(
                self.lista_impacto,
                f"... e mais {formatar_milhar(restante)} pacote(s)",
                cor_esq=CORES["texto_secundario"],
            )

        self.canvas_grafo.destacar_impacto(afetados, alvo=pacote)
        self.lbl_status_esq.configure(
            text=(
                f"Complexidade: O(V + E)  |  Grafo Reverso: {tempo_us} us  |  "
                f"Quebrados: {formatar_milhar(qtd)}"
            )
        )

    def buscar_rota_atual(self) -> None:
        origem = self.combo_rota_origem.get().strip()
        destino = self.combo_rota_destino.get().strip()
        if not origem or not destino:
            self.lbl_resumo_aba3.configure(
                text="Informe os pacotes de origem e destino.",
                text_color=CORES["erro_texto"],
            )
            return

        self._limpar_container(self.lista_rota)
        try:
            self._garantir_subgrafo_no_canvas(origem)
            resultado = self.backend.buscar_rota(origem, destino)
        except (BackendError, ValueError, TimeoutError) as exc:
            self.lbl_resumo_aba3.configure(
                text=f"Erro ao buscar rota: {exc}",
                text_color=CORES["erro_texto"],
            )
            self.lbl_status_dir.configure(text=str(exc))
            return

        self._ultimo_resultado_rota = resultado
        caminho: list[str] = resultado.get("caminho", [])
        encontrada = bool(resultado.get("encontrada", False))
        tempo_us = int(resultado.get("tempo_us", 0))

        if not encontrada:
            self.lbl_resumo_aba3.configure(
                text=f"Nao existe caminho de dependencia de '{origem}' ate '{destino}'.",
                text_color=CORES["erro_texto"],
            )
            self.canvas_grafo.limpar_destaques()
            self.lbl_status_esq.configure(
                text=f"Complexidade: O(V + E)  |  BFS: {tempo_us} us  |  Sem rota"
            )
            return

        saltos = max(0, len(caminho) - 1)
        self.lbl_resumo_aba3.configure(
            text=f"Menor caminho encontrado: {len(caminho)} no(s) ({saltos} salto(s)).",
            text_color="#7CC4F0",
        )

        for idx, nome in enumerate(caminho, start=1):
            papel = "origem" if idx == 1 else ("destino" if idx == len(caminho) else "salto")
            self._adicionar_linha_simples(self.lista_rota, f"{idx}. {nome}", papel)

        self.canvas_grafo.destacar_rota(caminho)
        self.lbl_status_esq.configure(
            text=(
                f"Complexidade: O(V + E)  |  BFS: {tempo_us} us  |  "
                f"Saltos: {saltos}"
            )
        )

    # ------------------------------------------------------------------
    # Autocomplete na barra de busca (via comando BUSCAR)
    # ------------------------------------------------------------------
    def _ao_digitar_busca(self, evento: Any) -> None:
        if evento.keysym in ("Return", "Escape", "Up", "Down", "Left", "Right"):
            return
        if self._debounce_busca_id is not None:
            self.after_cancel(self._debounce_busca_id)
        self._debounce_busca_id = self.after(180, self._atualizar_sugestoes)

    def _atualizar_sugestoes(self) -> None:
        self._debounce_busca_id = None
        termo = self.entry_busca.get().strip()
        if len(termo) < 2 or any(ch.isspace() for ch in termo):
            self._fechar_sugestoes()
            return

        try:
            resp = self.backend.buscar_pacotes(termo, limite=8)
        except (BackendError, ValueError, TimeoutError):
            self._fechar_sugestoes()
            return

        resultados: list[str] = resp.get("resultados", [])
        if not resultados:
            self._fechar_sugestoes()
            return

        self._exibir_sugestoes(resultados)

    def _exibir_sugestoes(self, resultados: list[str]) -> None:
        self._fechar_sugestoes()

        x = self.entry_busca.winfo_rootx()
        y = self.entry_busca.winfo_rooty() + self.entry_busca.winfo_height() + 2
        largura = self.entry_busca.winfo_width()

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.configure(bg=CORES["borda"])
        popup.geometry(f"{largura}x{min(len(resultados), 8) * 28 + 2}+{x}+{y}")

        container = tk.Frame(popup, bg=CORES["bg_topbar"])
        container.pack(fill="both", expand=True, padx=1, pady=1)

        for nome in resultados:
            btn = tk.Button(
                container,
                text=nome,
                anchor="w",
                bg=CORES["bg_topbar"],
                fg=CORES["texto"],
                activebackground=CORES["bg_item_hover"],
                activeforeground="#FFFFFF",
                relief="flat",
                bd=0,
                padx=10,
                pady=4,
                font=FONTES["mono_pequeno"],
                command=lambda n=nome: self.analisar_pacote_atual(nome_forcado=n),
            )
            btn.pack(fill="x")

        self._popup_sugestoes = popup

    def _fechar_sugestoes(self) -> None:
        if self._popup_sugestoes is not None:
            try:
                self._popup_sugestoes.destroy()
            except tk.TclError:
                pass
            self._popup_sugestoes = None

    def _fechar_sugestoes_se_fora(self, evento: Any) -> None:
        if self._popup_sugestoes is None:
            return
        widget = evento.widget
        if widget is self.entry_busca or str(widget).startswith(str(self._popup_sugestoes)):
            return
        self._fechar_sugestoes()

    # ------------------------------------------------------------------
    # Eventos auxiliares
    # ------------------------------------------------------------------
    def _ao_trocar_aba(self) -> None:
        aba = self.tabs.get()
        if aba == "Instalacao" and self._ultimo_resultado_dfs is not None:
            if self._ultimo_resultado_dfs.get("status") == "CICLO":
                self.canvas_grafo.destacar_ciclo(
                    self._ultimo_resultado_dfs.get("ciclo", [])
                )
            else:
                self.canvas_grafo.destacar_ordem_instalacao(
                    self._ultimo_resultado_dfs.get("ordem", [])
                )
        elif aba == "Impacto" and self._ultimo_resultado_impacto is not None:
            self.canvas_grafo.destacar_impacto(
                self._ultimo_resultado_impacto.get("afetados", []),
                alvo=self._ultimo_resultado_impacto.get("pacote"),
            )
        elif aba == "Rota BFS" and self._ultimo_resultado_rota is not None:
            if self._ultimo_resultado_rota.get("encontrada"):
                self.canvas_grafo.destacar_rota(
                    self._ultimo_resultado_rota.get("caminho", [])
                )
            else:
                self.canvas_grafo.limpar_destaques()

    def _ao_selecionar_no(self, nome: str) -> None:
        meta = self._metadados_nos.get(nome)
        if meta:
            versao = meta.get("versao") or "—"
            tam = formatar_milhar(int(meta.get("tamanho_kb", 0)))
            self.lbl_status_dir.configure(
                text=f"Selecionado: {nome}  (v{versao} | {tam} KB)"
            )
        else:
            self.lbl_status_dir.configure(text=f"Selecionado: {nome}")

        aba = self.tabs.get()
        if aba == "Impacto":
            self.entry_impacto.delete(0, "end")
            self.entry_impacto.insert(0, nome)
        elif aba == "Rota BFS":
            self.combo_rota_destino.set(nome)

    def _centralizar_canvas(self) -> None:
        self.canvas_grafo.centralizar()

    def _ao_fechar(self) -> None:
        self._fechar_sugestoes()
        self.backend.encerrar()
        self.destroy()


def main() -> None:
    app = AplicacaoAPT()
    app.mainloop()


if __name__ == "__main__":
    main()
