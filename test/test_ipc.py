#!/usr/bin/env python3
"""Testes de integracao via pipes (stdin/stdout) do protocolo IPC em back/main.c."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BINARIO = RAIZ / "main.out"


def enviar(proc: subprocess.Popen[str], comando: str) -> dict:
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(comando + "\n")
    proc.stdin.flush()
    linha = proc.stdout.readline()
    assert linha, f"Sem resposta para comando: {comando}"
    return json.loads(linha)


def main() -> None:
    if not BINARIO.exists():
        print(f"[ERRO] Binario nao encontrado: {BINARIO}", file=sys.stderr)
        sys.exit(1)

    proc = subprocess.Popen(
        [str(BINARIO)],
        cwd=str(RAIZ),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        assert proc.stdout is not None
        ready = json.loads(proc.stdout.readline())
        assert ready["status"] == "READY"
        assert ready["vertices"] == 6099
        assert ready["arestas"] == 21623
        assert ready["tempo_carga_us"] >= 0
        print(f"[OK] READY ({ready['vertices']}V, {ready['arestas']}E em {ready['tempo_carga_us']} us)")

        # INFO
        info = enviar(proc, "INFO")
        assert info == {"status": "OK", "vertices": 6099, "arestas": 21623}
        print("[OK] INFO")

        # ANALISAR (DAG real)
        dag = enviar(proc, "ANALISAR sphinx-doc")
        assert dag["status"] == "OK"
        assert dag["pacote"] == "sphinx-doc"
        assert dag["quantidade"] == len(dag["ordem"]) == 10
        assert dag["ordem"][-1] == "sphinx-doc"
        print(f"[OK] ANALISAR DAG (sphinx-doc -> {dag['quantidade']} pacotes em {dag['tempo_us']} us)")

        # ANALISAR (ciclo real do Ubuntu)
        ciclo = enviar(proc, "ANALISAR curl")
        assert ciclo["status"] == "CICLO"
        assert ciclo["pacote"] == "curl"
        assert ciclo["tamanho"] == len(ciclo["ciclo"]) >= 2
        assert ciclo["ciclo"][0] == ciclo["ciclo"][-1]
        print(f"[OK] ANALISAR CICLO (curl -> {' -> '.join(ciclo['ciclo'])})")

        # IMPACTO
        imp = enviar(proc, "IMPACTO libc6")
        assert imp["status"] == "OK"
        assert imp["quantidade"] == len(imp["afetados"]) > 1000
        print(f"[OK] IMPACTO (libc6 -> {imp['quantidade']} afetados em {imp['tempo_us']} us)")

        # ROTA encontrada e nao encontrada
        rota_ok = enviar(proc, "ROTA accountsservice libc6")
        assert rota_ok["status"] == "OK"
        assert rota_ok["encontrada"] is True
        assert rota_ok["caminho"] == ["accountsservice", "libc6"]
        assert rota_ok["tamanho"] == 2

        rota_nao = enviar(proc, "ROTA tzdata curl")
        assert rota_nao["status"] == "OK"
        assert rota_nao["encontrada"] is False
        assert rota_nao["caminho"] == []
        print("[OK] ROTA (encontrada e inexistente)")

        # SUBGRAFO completo e limitado
        sub = enviar(proc, "SUBGRAFO sphinx-doc")
        assert sub["status"] == "OK"
        assert sub["truncado"] is False
        assert len(sub["nos"]) == 10
        assert len(sub["arestas"]) > 0

        sub_lim = enviar(proc, "SUBGRAFO curl 5")
        assert sub_lim["status"] == "OK"
        assert sub_lim["truncado"] is True
        assert len(sub_lim["nos"]) == 5
        print(f"[OK] SUBGRAFO (completo={len(sub['nos'])} nos, limitado={len(sub_lim['nos'])} nos)")

        # BUSCAR
        busca = enviar(proc, "BUSCAR curl 5")
        assert busca["status"] == "OK"
        assert 1 <= busca["quantidade"] <= 5
        assert busca["resultados"][0] == "curl"
        print(f"[OK] BUSCAR (curl -> {busca['resultados']})")

        # Erros esperados
        for cmd_err in ("ANALISAR pacote-que-nao-existe", "ROTA curl", "COMANDO_INVALIDO"):
            err = enviar(proc, cmd_err)
            assert err["status"] == "ERRO"
        print("[OK] Tratamento de erros")

        # SAIR
        bye = enviar(proc, "SAIR")
        assert bye["status"] == "BYE"
        rc = proc.wait(timeout=5)
        assert rc == 0
        print("[OK] SAIR (encerramento limpo, exit code 0)")
    finally:
        if proc.poll() is None:
            proc.kill()


if __name__ == "__main__":
    main()
