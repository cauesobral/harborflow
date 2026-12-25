"""Fila de relatórios no RabbitMQ.

O pika faz o papel do cliente Java do RabbitMQ. Vários consumidores podem escutar a mesma fila:
o RabbitMQ entrega cada mensagem a um só deles, e é isso que divide o trabalho.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from queue import Empty, Queue
from threading import Event

import pika
from pika.adapters.thread_safe_connection import Channel, Connection
from pika.exceptions import AMQPError
from pika.spec import Basic

from app.config import Config

FILA = "relatorios"
TIMEOUT_S = 5

Tratar = Callable[[str], bool]
"""Recebe o id do relatório. Devolve False para que a mensagem volte à fila."""


class FalhaNaFila(Exception):
    pass


class FilaDeRelatorios:
    def __init__(self, url: str, nome: str = FILA) -> None:
        self._nome = nome
        self._parametros = pika.URLParameters(url)
        self._parametros.socket_timeout = TIMEOUT_S
        self._parametros.stack_timeout = 2 * TIMEOUT_S
        self._parametros.blocked_connection_timeout = TIMEOUT_S

    def conferir(self) -> None:
        """Lança `FalhaNaFila` se o RabbitMQ não responder."""
        with self._abrir():
            pass

    def publicar(self, relatorio_id: str) -> None:
        """Só retorna depois que o RabbitMQ confirma que guardou a mensagem."""
        respostas: Queue[object] = Queue()
        with self._abrir() as (_, canal):
            canal.confirm_delivery(lambda quadro: respostas.put(quadro.method))
            canal.basic_publish(
                exchange="",
                routing_key=self._nome,
                body=relatorio_id.encode(),
                properties=pika.BasicProperties(delivery_mode=pika.DeliveryMode.Persistent),
            )
            try:
                resposta = respostas.get(timeout=TIMEOUT_S)
            except Empty:
                raise FalhaNaFila("sem confirmação") from None
            if not isinstance(resposta, Basic.Ack):
                raise FalhaNaFila("mensagem recusada")

    def consumir(self, tratar: Tratar, parar: Event) -> None:
        """Espera mensagens até `parar`, terminando o relatório que estiver em andamento."""
        entregas: Queue[tuple[int, bytes]] = Queue()
        with self._abrir() as (conexao, canal):
            # Uma mensagem por vez: quem está ocupado não segura trabalho dos outros
            canal.basic_qos(prefetch_count=1)
            canal.basic_consume(
                self._nome,
                lambda _canal, entrega, _, corpo: entregas.put((entrega.delivery_tag, corpo)),
            )
            while not parar.is_set():
                try:
                    entrega, corpo = entregas.get(timeout=1)
                except Empty:
                    if not conexao.is_open:
                        raise FalhaNaFila("conexão encerrada") from None
                    continue
                _tratar(canal, entrega, corpo, tratar)

    def esvaziar(self, tratar: Tratar, segundos: float) -> int:
        """Trata o que houver na fila e volta. Depois do prazo, não começa outro relatório."""
        limite = time.monotonic() + segundos
        tratadas = 0
        with self._abrir() as (_, canal):
            while time.monotonic() < limite:
                entrega, _, corpo = canal.basic_get(self._nome)
                if entrega is None:
                    break
                _tratar(canal, entrega.delivery_tag, corpo, tratar)
                tratadas += 1
        return tratadas

    @contextmanager
    def _abrir(self) -> Iterator[tuple[Connection, Channel]]:
        """A conexão roda em outra thread e continua viva enquanto um relatório é gerado."""
        try:
            with Connection(self._parametros, timeout=2 * TIMEOUT_S) as conexao:
                canal = conexao.channel()
                # Criar uma fila que já existe não faz nada; no CloudAMQP, a ociosa é apagada
                canal.queue_declare(self._nome, durable=True)
                yield conexao, canal
        except (AMQPError, OSError) as erro:
            raise FalhaNaFila(type(erro).__name__) from erro


def _tratar(canal: Channel, entrega: int, corpo: bytes, tratar: Tratar) -> None:
    """Só confirma depois de terminar: se o processo cair, o RabbitMQ entrega a outro."""
    if tratar(corpo.decode()):
        canal.basic_ack(entrega)
    else:
        canal.basic_nack(entrega, requeue=True)


def criar_fila(config: Config) -> FilaDeRelatorios | None:
    if config.rabbitmq_url is None:
        return None
    return FilaDeRelatorios(config.rabbitmq_url.get_secret_value())
