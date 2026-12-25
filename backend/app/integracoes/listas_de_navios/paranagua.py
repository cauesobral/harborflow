"""Porto de Paranaguá: uma página, com uma tabela para cada situação."""

from collections.abc import Mapping
from datetime import datetime
from functools import partial

from app.dominio.anuncio import Anuncio, Leitura, Lote, juntar_viagens, tipo_da_mercadoria
from app.dominio.escala import SituacaoDaEscala, TipoCarga, imo_valido
from app.integracoes.listas_de_navios.base import (
    Linha,
    ListaDeNavios,
    ListaIndisponivel,
    exigir_navios,
    ler_todas,
)
from app.integracoes.listas_de_navios.valores import (
    descricao,
    exigir_positivo,
    exigir_preenchido,
    ler_data,
    ler_data_se_houver,
    ler_decimal,
    ler_nome,
    sem_acentos,
)


class ListaDeParanagua(ListaDeNavios):
    url = "https://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"

    # Os títulos das tabelas da página. "Programado" é quem já tem berço, tendo chegado ou não
    situacoes: Mapping[str, SituacaoDaEscala] = {
        "ATRACADOS": SituacaoDaEscala.ATRACADA,
        "PROGRAMADOS": SituacaoDaEscala.ESPERADA,
        "AO LARGO PARA REATRACACAO": SituacaoDaEscala.NA_FILA,
        "AO LARGO": SituacaoDaEscala.NA_FILA,
        "ESPERADOS": SituacaoDaEscala.ESPERADA,
        "DESPACHADOS": SituacaoDaEscala.CONCLUIDA,
    }

    def buscar(self, agora: datetime) -> Leitura:
        anuncios: list[Anuncio] = []
        sem_carga: dict[str, str] = {}
        lidas = set()
        try:
            for titulo, colunas, *linhas in self._pagina(self.url):
                situacao = self.situacoes.get(sem_acentos(titulo[0]))
                if situacao is None:
                    continue
                lidas.add(situacao)
                # Sem acentos: a mesma coluna tem dois nomes, "Desatracação" e "Desatracacao"
                nomes = [sem_acentos(coluna) for coluna in colunas]
                tabela = [dict(zip(nomes, linha, strict=False)) for linha in linhas]
                lidos = ler_todas(tabela, partial(self._ler, situacao=situacao))
                anuncios += lidos
                if situacao == SituacaoDaEscala.ATRACADA:
                    com_carga = {anuncio.berco for anuncio in lidos}
                    sem_carga = {
                        linha["BERCO"]: ler_nome(linha["EMBARCACAO"])
                        for linha in tabela
                        if linha["BERCO"] not in com_carga
                    }
        except KeyError as erro:
            raise ListaIndisponivel(f"falta a coluna {erro}") from erro
        if faltam := {SituacaoDaEscala.ATRACADA, SituacaoDaEscala.NA_FILA} - lidas:
            raise ListaIndisponivel(f"faltam as tabelas de {', '.join(sorted(faltam))}")
        exigir_navios(anuncios)
        return Leitura(juntar_viagens(anuncios), sem_carga)

    def _ler(self, linha: Linha, situacao: SituacaoDaEscala) -> Anuncio | None:
        mercadoria = linha["MERCADORIA"]
        quantidade, _, unidade = linha["PREVISTO"].partition(" ")
        volume = ler_decimal(quantidade)
        tipo = tipo_da_mercadoria(mercadoria)
        # Contêineres vêm em movimentos, e o resto, em toneladas
        if tipo is None or volume <= 1 or (tipo == TipoCarga.CONTEINERES) != (unidade == "Movs."):
            return None
        if not imo_valido(linha["IMO"]):
            return None
        # Nem todo navio já tem o DUV; o número da programação, todos têm
        programacao = exigir_preenchido(linha["PROGRAMACAO"])
        # O volume é o total de cada operador, repetido nas linhas de todas as mercadorias dele
        parcela = f"{programacao}/{linha['OPERADOR']}"
        esperado = situacao == SituacaoDaEscala.ESPERADA
        chegada = ler_data_se_houver(linha.get("CHEGADA"))
        if esperado and chegada:  # programado que já está fundeado
            situacao = SituacaoDaEscala.NA_FILA
        previsao = ler_data(linha["ETA"]) if esperado and "ETA" in linha else None
        # Só as tabelas de quem ainda vai atracar trazem o calado
        calado = linha.get("CAL. CHEG.")
        return Anuncio(
            chaves=(programacao,),
            imo=linha["IMO"],
            nome=ler_nome(linha["EMBARCACAO"]),
            comprimento_m=exigir_positivo(ler_decimal(linha["LOA"])),
            calado_m=exigir_positivo(ler_decimal(calado)) if calado else None,
            chegada_prevista=previsao,
            lotes=(Lote(descricao(mercadoria), tipo, volume, parcela),),
            # O porte vem em toneladas; a capacidade dos porta-contêineres é em unidades
            capacidade=None
            if tipo == TipoCarga.CONTEINERES
            else exigir_positivo(ler_decimal(linha["DWT"])),
            situacao=situacao,
            berco=linha["BERCO"] or None,
            chegou_em=chegada,
            atracou_em=ler_data_se_houver(linha.get("ATRACACAO")),
            saiu_em=ler_data_se_houver(linha.get("DESATRACACAO")),
        )
