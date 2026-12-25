"""Testes com o RabbitMQ de verdade. Sem ele no ar, são pulados, menos no CI."""

import os
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from time import sleep
from typing import Any
from uuid import uuid4

import pika
import pytest
from pydantic import SecretStr

from app.config import Config
from app.integracoes import fila as fila_do_app
from app.integracoes.fila import FalhaNaFila, FilaDeRelatorios, criar_fila

URL = os.environ.get("RABBITMQ_URL_DE_TESTE", "amqp://harborflow:harborflow@localhost:5672/%2F")


@pytest.fixture
def fila() -> Iterator[FilaDeRelatorios]:
    nome = f"teste-{uuid4()}"
    fila = FilaDeRelatorios(URL, nome)
    try:
        fila.esvaziar(lambda _: True, 1)
    except FalhaNaFila:
        if os.environ.get("CI"):
            raise
        pytest.skip("RabbitMQ fora do ar")
    yield fila
    with pika.Connection(pika.URLParameters(URL)) as conexao:
        conexao.channel().queue_delete(nome)


def test_mensagem_so_sai_da_fila_depois_de_tratada(fila: FilaDeRelatorios) -> None:
    fila.publicar("a")

    def cair(_: str) -> bool:
        raise RuntimeError

    with pytest.raises(RuntimeError):
        fila.esvaziar(cair, 5)
    respostas = iter([False, True])
    recebidas = []
    assert fila.esvaziar(lambda m: recebidas.append(m) or next(respostas), 5) == 2
    assert recebidas == ["a", "a"]
    assert fila.esvaziar(lambda _: True, 5) == 0


def test_consumidores_dividem_os_pedidos(fila: FilaDeRelatorios) -> None:
    """Dois consumidores na mesma fila: cada pedido vai para um só, e os dois trabalham."""
    for i in range(6):
        fila.publicar(str(i))
    parar, juntos = Event(), Barrier(2, timeout=10)
    recebidas: list[tuple[str, str]] = []

    def consumir(nome: str) -> None:
        def tratar(mensagem: str) -> bool:
            juntos.wait()  # só passa se o outro também estiver com uma mensagem
            recebidas.append((nome, mensagem))
            if len(recebidas) == 6:
                parar.set()
            return True

        fila.consumir(tratar, parar)

    with ThreadPoolExecutor(2) as executor:
        list(executor.map(consumir, ["primeiro", "segundo"]))

    assert sorted(mensagem for _, mensagem in recebidas) == list("012345")
    assert Counter(nome for nome, _ in recebidas) == {"primeiro": 3, "segundo": 3}


def test_conexao_perdida_encerra_o_consumidor(fila: FilaDeRelatorios) -> None:
    """Quem chama decide se tenta de novo; sem o erro, o consumidor ficaria parado para sempre."""
    abertas = []

    class Espia(fila_do_app.Connection):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            abertas.append(self)

    with pytest.MonkeyPatch.context() as mp, ThreadPoolExecutor(1) as executor:
        mp.setattr(fila_do_app, "Connection", Espia)
        consumo = executor.submit(fila.consumir, lambda _: True, Event())
        while not abertas:
            sleep(0.05)
        abertas[0].close()
        with pytest.raises(FalhaNaFila):
            consumo.result(timeout=10)


def test_servidor_fora_do_ar() -> None:
    with pytest.raises(FalhaNaFila):
        FilaDeRelatorios("amqp://localhost:1").publicar("a")


def test_fila_so_existe_com_a_variavel() -> None:
    config = Config()
    config.rabbitmq_url = None
    assert criar_fila(config) is None
    config.rabbitmq_url = SecretStr(URL)
    assert criar_fila(config) is not None


def test_confere_se_o_servidor_responde(fila: FilaDeRelatorios) -> None:
    fila.conferir()
    with pytest.raises(FalhaNaFila):
        FilaDeRelatorios("amqp://localhost:1").conferir()
