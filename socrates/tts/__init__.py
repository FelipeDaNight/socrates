"""Voz: texto -> fala."""

from abc import ABC, abstractmethod


class Voz(ABC):
    # Depois da primeira frase, quantos caracteres juntar num pedido de áudio (0 = frase a
    # frase). A voz que tem limite de pedidos por dia (a do Gemini) junta frases para render.
    agrupar: int = 0

    @abstractmethod
    async def sintetizar(self, texto: str) -> bytes:
        """Transforma texto em áudio (sem tocar). Separado de tocar() para
        a próxima frase ser gerada enquanto a atual está tocando."""

    @abstractmethod
    async def tocar(self, audio: bytes) -> None:
        """Toca o áudio e só retorna quando terminar."""

    def parar(self) -> None:
        """Interrompe o que estiver tocando."""


class ErroVoz(Exception):
    """Falha ao gerar a fala. `descanso`: por quantos segundos não adianta tentar de novo
    (limite do serviço); None = falha comum."""

    def __init__(self, mensagem: str = "", descanso: float | None = None):
        super().__init__(mensagem)
        self.descanso = descanso
