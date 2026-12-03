#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "front"))

from conexao_backend import BINARIO_PADRAO, BackendError, ConexaoBackend


def testar_conexao() -> None:
    if BINARIO_PADRAO.exists():
        BINARIO_PADRAO.unlink()

    with ConexaoBackend() as backend:
        assert BINARIO_PADRAO.exists()
        assert backend.info_inicial["status"] == "READY"
        assert backend.info_inicial["vertices"] == 6099
        assert backend.info_inicial["arestas"] == 21623
        print("[OK] Compilacao automatica e READY")

        info = backend.info()
        assert info["vertices"] == 6099
        assert info["arestas"] == 21623

        dag = backend.analisar_pacote("sphinx-doc")
        assert dag["status"] == "OK"
        assert dag["ordem"][-1] == "sphinx-doc"

        ciclo = backend.analisar_pacote("curl")
        assert ciclo["status"] == "CICLO"
        assert ciclo["ciclo"][0] == ciclo["ciclo"][-1]
        print("[OK] analisar_pacote (DAG e ciclo)")

        impacto = backend.simular_impacto("libc6")
        assert impacto["status"] == "OK"
        assert impacto["quantidade"] > 1000
        print(f"[OK] simular_impacto (libc6 -> {impacto['quantidade']} afetados)")

        rota_ok = backend.buscar_rota("accountsservice", "libc6")
        assert rota_ok["encontrada"] is True
        assert rota_ok["caminho"] == ["accountsservice", "libc6"]

        rota_nao = backend.buscar_rota("tzdata", "curl")
        assert rota_nao["encontrada"] is False
        assert rota_nao["caminho"] == []
        print("[OK] buscar_rota")

        sub = backend.obter_subgrafo("sphinx-doc", max_nos=5)
        assert sub["status"] == "OK"
        assert len(sub["nos"]) == 5

        busca = backend.buscar_pacotes("curl", limite=5)
        assert busca["resultados"][0] == "curl"
        print("[OK] obter_subgrafo e buscar_pacotes")

        try:
            backend.analisar_pacote("pacote-inexistente-xyz")
            raise AssertionError("Era esperado BackendError")
        except BackendError:
            pass

        try:
            backend.analisar_pacote("nome invalido")
            raise AssertionError("Era esperado ValueError")
        except ValueError:
            pass
        print("[OK] Tratamento de erros e validacao")

    assert backend._proc is None
    print("[OK] Encerramento seguro")


if __name__ == "__main__":
    testar_conexao()
