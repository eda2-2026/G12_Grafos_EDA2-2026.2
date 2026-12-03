from __future__ import annotations

import json
import select
import subprocess
import threading
from pathlib import Path
from typing import Any


RAIZ_PROJETO = Path(__file__).resolve().parent.parent
BINARIO_PADRAO = RAIZ_PROJETO / "main.out"

FONTES_BACKEND = [
    "back/main.c",
    "back/grafo/grafo.c",
    "back/dfs/dfs.c",
    "back/reverso/reverso.c",
    "back/bfs/bfs.c",
]


class BackendError(RuntimeError):
    """Erro retornado pelo backend em C ou na comunicacao IPC."""


class ConexaoBackend:
    """Gerencia o processo ./main.out via pipes stdin/stdout com protocolo JSON."""

    def __init__(
        self,
        binario: Path | str | None = None,
        timeout_padrao: float = 10.0,
        auto_compilar: bool = True,
    ) -> None:
        self.raiz = RAIZ_PROJETO
        self.binario = Path(binario) if binario else BINARIO_PADRAO
        self.timeout_padrao = timeout_padrao
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self.info_inicial: dict[str, Any] = {}

        if auto_compilar and not self.binario.exists():
            self.compilar_backend()

        self._iniciar_processo()

    def compilar_backend(self) -> None:
        """Compila o binario C automaticamente caso nao exista."""
        cmd = [
            "gcc",
            "-Wall",
            "-Wextra",
            "-O2",
            *FONTES_BACKEND,
            "-o",
            str(self.binario),
        ]
        resultado = subprocess.run(
            cmd,
            cwd=str(self.raiz),
            capture_output=True,
            text=True,
            timeout=30,
        )
        if resultado.returncode != 0:
            raise BackendError(
                f"Falha ao compilar backend:\n{resultado.stderr.strip()}"
            )

    def _iniciar_processo(self) -> None:
        if not self.binario.exists():
            raise BackendError(f"Binario nao encontrado: {self.binario}")

        self._proc = subprocess.Popen(
            [str(self.binario)],
            cwd=str(self.raiz),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

        ready = self._ler_linha_json(self.timeout_padrao)
        if ready.get("status") != "READY":
            self.encerrar()
            raise BackendError(
                ready.get("mensagem", "Resposta inicial inesperada do backend")
            )
        self.info_inicial = ready

    def _ler_linha_json(self, timeout: float) -> dict[str, Any]:
        if not self._proc or self._proc.stdout is None:
            raise BackendError("Processo backend nao esta ativo")

        prontos, _, _ = select.select([self._proc.stdout], [], [], timeout)
        if not prontos:
            raise TimeoutError(
                f"Timeout ({timeout}s) aguardando resposta do backend"
            )

        linha = self._proc.stdout.readline()
        if not linha:
            stderr_msg = ""
            if self._proc.stderr is not None:
                stderr_msg = self._proc.stderr.read().strip()
            raise BackendError(
                f"Backend encerrou inesperadamente. {stderr_msg}".strip()
            )

        try:
            return json.loads(linha)
        except json.JSONDecodeError as exc:
            raise BackendError(f"JSON invalido do backend: {linha!r}") from exc

    @staticmethod
    def _validar_token(valor: str, campo: str) -> str:
        token = valor.strip()
        if not token or any(ch.isspace() for ch in token):
            raise ValueError(f"{campo} invalido: {valor!r}")
        return token

    def _enviar_comando(
        self, comando: str, timeout: float | None = None
    ) -> dict[str, Any]:
        limite = self.timeout_padrao if timeout is None else timeout
        with self._lock:
            if not self._proc or self._proc.poll() is not None:
                raise BackendError("Processo backend nao esta em execucao")
            if self._proc.stdin is None:
                raise BackendError("Pipe stdin indisponivel")

            try:
                self._proc.stdin.write(comando + "\n")
                self._proc.stdin.flush()
                resposta = self._ler_linha_json(limite)
            except TimeoutError:
                self.encerrar()
                raise

        if resposta.get("status") == "ERRO":
            raise BackendError(resposta.get("mensagem", "Erro desconhecido"))
        return resposta

    def info(self) -> dict[str, Any]:
        return self._enviar_comando("INFO")

    def analisar_pacote(self, pacote: str) -> dict[str, Any]:
        nome = self._validar_token(pacote, "Pacote")
        return self._enviar_comando(f"ANALISAR {nome}")

    def simular_impacto(self, pacote: str) -> dict[str, Any]:
        nome = self._validar_token(pacote, "Pacote")
        return self._enviar_comando(f"IMPACTO {nome}")

    def buscar_rota(self, origem: str, destino: str) -> dict[str, Any]:
        nome_origem = self._validar_token(origem, "Origem")
        nome_destino = self._validar_token(destino, "Destino")
        return self._enviar_comando(f"ROTA {nome_origem} {nome_destino}")

    def obter_subgrafo(self, pacote: str, max_nos: int = 0) -> dict[str, Any]:
        nome = self._validar_token(pacote, "Pacote")
        if max_nos > 0:
            return self._enviar_comando(f"SUBGRAFO {nome} {int(max_nos)}")
        return self._enviar_comando(f"SUBGRAFO {nome}")

    def buscar_pacotes(self, termo: str, limite: int = 20) -> dict[str, Any]:
        busca = self._validar_token(termo, "Termo")
        return self._enviar_comando(f"BUSCAR {busca} {int(limite)}")

    def encerrar(self) -> None:
        proc = self._proc
        if not proc:
            return

        try:
            if proc.poll() is None and proc.stdin is not None:
                try:
                    proc.stdin.write("SAIR\n")
                    proc.stdin.flush()
                    proc.wait(timeout=3.0)
                except (OSError, subprocess.TimeoutExpired):
                    proc.terminate()
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=2.0)
        finally:
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
            self._proc = None

    def __enter__(self) -> ConexaoBackend:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.encerrar()
