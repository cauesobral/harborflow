"""Gera os relatórios pedidos, escutando a fila do RabbitMQ.

uv run python -m app.consumidor

Pode haver vários ao mesmo tempo: cada pedido vai para um que esteja livre.
"""

import logging
import signal
import sys
from threading import Event

from app.banco import criar_cliente
from app.config import Config
from app.dependencias import montar_servico_de_relatorios
from app.integracoes.fila import FalhaNaFila, criar_fila

logger = logging.getLogger("app.consumidor")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    config = Config()
    fila = criar_fila(config)
    if fila is None:
        sys.exit("Defina RABBITMQ_URL.")
    parar = Event()
    for sinal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sinal, lambda *_: parar.set())

    with criar_cliente(config) as cliente:
        servico = montar_servico_de_relatorios(cliente[config.mongodb_banco], fila)

        def tratar(relatorio_id: str) -> bool:
            logger.info("Relatório %s recebido", relatorio_id)
            terminou = servico.gerar(relatorio_id)
            logger.info("Relatório %s %s", relatorio_id, "tratado" if terminou else "devolvido")
            return terminou

        logger.info("À espera de relatórios")
        while not parar.is_set():
            try:
                fila.consumir(tratar, parar)
            except FalhaNaFila as erro:
                logger.warning("RabbitMQ indisponível: %s. Nova tentativa em 5 s", erro)
                parar.wait(5)


if __name__ == "__main__":
    main()
