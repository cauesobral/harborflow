"""Simulação de atraso: o que muda no plano de berços se um navio atrasar. Nada é gravado."""

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import cache

from app.dominio.berco import Berco
from app.dominio.demurrage import Contrato, tem_estadia
from app.dominio.escala import Escala
from app.dominio.plano import Ocupacao, Plano, planejar, programar
from app.dominio.politicas import PoliticaDeAtracacao

# Uma sugestão que mexe em muitos navios não cabe na rotina de um porto
AJUSTES_NO_MAXIMO = 5

Ordem = Mapping[str, Sequence[Escala]]


class NavioForaDoPlano(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Situacao:
    """O porto agora: quem está atracado, com a saída prevista, e quem ainda vai atracar."""

    atracados: Sequence[Ocupacao]
    fila: Sequence[Escala]
    esperados: Sequence[Escala]  # `chegou_em` é a chegada prevista, nunca antes de agora
    bercos: Sequence[Berco]
    politica: PoliticaDeAtracacao
    agora: datetime

    @property
    def livre_em(self) -> dict[str, datetime]:
        return {ocupacao.berco.id: ocupacao.fim for ocupacao in self.atracados}

    @property
    def navios(self) -> list[Escala]:
        return [*self.politica.ordenar(self.fila), *self.esperados]


@dataclass(frozen=True, slots=True)
class Impacto:
    """O mesmo navio nos dois planos."""

    antes: Ocupacao
    depois: Ocupacao
    demurrage: float | None  # a mais do que no plano original; None se não se aplica

    @property
    def atraso_h(self) -> float:
        """Na saída, porque a entrada de quem já está atracado não muda."""
        return (self.depois.fim - self.antes.fim) / timedelta(hours=1)

    @property
    def mudou(self) -> bool:
        return self.atraso_h != 0 or self.antes.berco.id != self.depois.berco.id


@dataclass(frozen=True, slots=True)
class Cenario:
    impactos: list[Impacto]
    atrasado_id: str

    @property
    def atraso_total_h(self) -> float:
        """Soma de todos os navios. Quem sai mais cedo desconta."""
        return round(sum(impacto.atraso_h for impacto in self.impactos), 2)

    @property
    def demurrage(self) -> float | None:
        valores = [i.demurrage for i in self.impactos if i.demurrage is not None]
        return round(sum(valores), 2) if valores else None

    @property
    def outros_atrasados(self) -> int:
        """Quantos navios o atraso arrasta, sem contar o próprio."""
        return sum(
            impacto.atraso_h > 0 and impacto.antes.escala.id != self.atrasado_id
            for impacto in self.impactos
        )

    @property
    def peso(self) -> tuple[float, float]:
        """Quanto menor, melhor: primeiro o custo, se há contrato, e depois as horas."""
        return self.demurrage or 0.0, self.atraso_total_h

    def respeita(self, limites: Mapping[str | None, datetime]) -> bool:
        return all(
            i.depois.fim <= limites.get(i.depois.escala.id, i.depois.fim) for i in self.impactos
        )


@dataclass(frozen=True, slots=True)
class Simulacao:
    mantido: Cenario
    ajustado: Cenario | None  # None quando mudar a ordem ou os berços não ajuda
    nova_chegada: datetime | None = None  # só de quem ainda não chegou


def simular(
    situacao: Situacao, escala_id: str, atraso: timedelta, contrato: Contrato | None = None
) -> Simulacao:
    """Compara manter o plano com ajustá-lo ao atraso.

    O navio esperado chega mais tarde; o da fila só pode atracar mais tarde do que o previsto; o
    atracado sai mais tarde.
    """
    plano = planejar(situacao.navios, situacao.bercos, situacao.livre_em, situacao.agora)
    antes = {o.escala.id: o for o in [*situacao.atracados, *plano.ocupacoes]}
    if escala_id not in antes:
        raise NavioForaDoPlano

    nova_chegada = None
    pronto_em: dict[str, datetime] = {}
    atracados = situacao.atracados
    if escala_id in {o.escala.id for o in atracados}:
        atracados = [
            replace(o, fim=o.fim + atraso) if o.escala.id == escala_id else o for o in atracados
        ]
    elif escala_id in {escala.id for escala in situacao.esperados}:
        nova_chegada = pronto_em[escala_id] = antes[escala_id].escala.chegou_em + atraso
    else:
        pronto_em[escala_id] = antes[escala_id].inicio + atraso
    livre_em = {o.berco.id: o.fim for o in atracados}

    def comparar(ocupacoes: Iterable[Ocupacao]) -> list[Impacto]:
        return _comparar(antes, ocupacoes, escala_id, nova_chegada, contrato)

    @cache
    def no_berco(berco: Berco, escalas: tuple[Escala, ...]) -> list[Impacto]:
        """Cada troca muda no máximo dois berços; os outros já foram calculados."""
        ordem = {berco.id: escalas}
        return comparar(programar(ordem, [berco], livre_em, situacao.agora, pronto_em))

    dos_atracados = comparar(atracados)

    def cenario(ordem: Ordem) -> Cenario:
        impactos = [i for b in situacao.bercos for i in no_berco(b, tuple(ordem[b.id]))]
        return Cenario([*dos_atracados, *impactos], escala_id)

    ordem = _ordem(plano, situacao.bercos)
    mantido = ajustado = cenario(ordem)
    # Quem não atrasou não pode sair depois do que sairia se nada mudasse
    limites = {i.antes.escala.id: i.depois.fim for i in mantido.impactos}
    del limites[escala_id]
    for _ in range(AJUSTES_NO_MAXIMO):
        opcoes = [
            (opcao, ordem_nova)
            for ordem_nova in _trocas(ordem, ajustado, situacao.bercos)
            if (opcao := cenario(ordem_nova)).respeita(limites)
        ]
        melhor = min(opcoes, key=lambda opcao: opcao[0].peso, default=None)
        if melhor is None or melhor[0].peso >= ajustado.peso:
            break
        ajustado, ordem = melhor
    return Simulacao(mantido, None if ajustado is mantido else ajustado, nova_chegada)


def arrastados(situacao: Situacao, escala_id: str | None, de: datetime, para: datetime) -> int:
    """Quantos outros navios saem mais tarde se a chegada de um esperado passa de `de` a `para`.

    Compara com o plano de antes da mudança, com os berços e a ordem mantidos.
    """
    if para <= de:
        return 0
    esperados = [
        replace(e, chegou_em=max(de, situacao.agora)) if e.id == escala_id else e
        for e in situacao.esperados
    ]
    antes = replace(situacao, esperados=sorted(esperados, key=lambda e: e.chegou_em))
    plano = planejar(antes.navios, antes.bercos, antes.livre_em, antes.agora)
    fim = {ocupacao.escala.id: ocupacao.fim for ocupacao in plano.ocupacoes}
    depois = programar(
        _ordem(plano, antes.bercos),
        antes.bercos,
        antes.livre_em,
        antes.agora,
        {str(escala_id): max(para, situacao.agora)},
    )
    return sum(o.fim > fim[o.escala.id] and o.escala.id != escala_id for o in depois)


def _ordem(plano: Plano, bercos: Sequence[Berco]) -> Ordem:
    return {
        berco.id: [o.escala for o in plano.ocupacoes if o.berco.id == berco.id] for berco in bercos
    }


def _trocas(ordem: Ordem, cenario: Cenario, bercos: Sequence[Berco]) -> Iterator[Ordem]:
    """Cada forma de levar um navio atrasado a outra posição, no mesmo berço ou em outro."""
    atrasados = {i.depois.escala.id for i in cenario.impactos if i.atraso_h > 0}
    for escala in [e for escalas in ordem.values() for e in escalas if e.id in atrasados]:
        sem_ela = {
            berco: [e for e in escalas if e is not escala] for berco, escalas in ordem.items()
        }
        for berco in bercos:
            if not berco.disponivel or not berco.comporta(escala):
                continue
            escalas = sem_ela[berco.id]
            for posicao in range(len(escalas) + 1):
                nova = [*escalas[:posicao], escala, *escalas[posicao:]]
                yield {**sem_ela, berco.id: nova}


def _comparar(
    antes: Mapping[str | None, Ocupacao],
    depois: Iterable[Ocupacao],
    atrasado_id: str,
    nova_chegada: datetime | None,
    contrato: Contrato | None,
) -> list[Impacto]:
    impactos = []
    for ocupacao in depois:
        original = antes[ocupacao.escala.id]
        demurrage = None
        if (
            contrato
            and tem_estadia(ocupacao.escala.carga.tipo)
            and original.escala.chegada_conhecida
        ):
            chegada = original.escala.chegou_em
            nova = nova_chegada if ocupacao.escala.id == atrasado_id else None
            demurrage = contrato.demurrage(nova or chegada, ocupacao.fim) - contrato.demurrage(
                chegada, original.fim
            )
        impactos.append(Impacto(original, ocupacao, demurrage))
    return impactos
