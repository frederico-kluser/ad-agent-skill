"""Erro padrão da skill: `Erro: <o quê> — Solução: <o que fazer>` (exit code != 0)."""

from __future__ import annotations


class AdError(Exception):
    """Erro esperado (entrada inválida, arquivo ausente, rede, chave). Nunca vaza segredos."""

    def __init__(self, message: str, hint: str | None = None, code: int = 2) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.code = code

    def format(self) -> str:
        if self.hint:
            return f"Erro: {self.message} — Solução: {self.hint}"
        return f"Erro: {self.message}"
