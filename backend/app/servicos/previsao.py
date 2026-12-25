import logging
from collections import defaultdict
from datetime import datetime, timedelta
from threading import Lock

from app.banco import Documento
from app.dominio.risco import Fonte
from app.integracoes.open_meteo import OpenMeteo, PrevisaoIndisponivel
from app.repositorios.previsoes import RepositorioDePrevisoes

logger = logging.getLogger(__name__)

VALIDADE = timedelta(hours=1)
# Se a consulta falhar, uma previsão feita há pouco ainda vale mais que nenhuma
IDADE_MAXIMA = timedelta(hours=6)
ESPERA_APOS_FALHA = timedelta(minutes=5)


class ServicoDePrevisao:
    """Clima e maré da hora atual, com cache no banco.

    Há uma instância por processo: ela guarda as travas, para que pedidos simultâneos façam uma
    só consulta, e a espera depois de uma falha, para que o painel não fique lento.
    """

    def __init__(self, previsoes: RepositorioDePrevisoes, open_meteo: OpenMeteo) -> None:
        self._previsoes = previsoes
        self._consultas = {Fonte.CLIMA: open_meteo.clima, Fonte.MARE: open_meteo.mare}
        self._travas: defaultdict[tuple[str, Fonte], Lock] = defaultdict(Lock)
        self._tentar_apos: dict[tuple[str, Fonte], datetime] = {}

    def obter(self, porto: Documento, agora: datetime) -> tuple[Documento | None, Documento | None]:
        """Devolve clima e maré. None significa previsão indisponível."""
        return self._da_fonte(porto, Fonte.CLIMA, agora), self._da_fonte(porto, Fonte.MARE, agora)

    def mares(self, porto: Documento, agora: datetime) -> dict[datetime, Documento]:
        """Maré de cada hora, da atual até onde a previsão alcança. Vazio se indisponível."""
        if self._da_fonte(porto, Fonte.MARE, agora) is None:
            return {}
        hora = agora.replace(minute=0, second=0, microsecond=0)
        previstas = self._previsoes.desde(porto["_id"], hora, Fonte.MARE)
        return {h: m for h, m in previstas.items() if agora - m["obtido_em"] <= IDADE_MAXIMA}

    def _da_fonte(self, porto: Documento, fonte: Fonte, agora: datetime) -> Documento | None:
        hora = agora.replace(minute=0, second=0, microsecond=0)
        chave = (porto["_id"], fonte)
        with self._travas[chave]:
            dado = self._previsoes.da_hora(porto["_id"], hora, fonte)
            if dado and agora - dado["obtido_em"] < VALIDADE:
                return dado
            tentar_apos = self._tentar_apos.get(chave)
            if tentar_apos is None or agora >= tentar_apos:
                if novo := self._consultar(porto, fonte, hora, agora):
                    self._tentar_apos.pop(chave, None)
                    return novo
                self._tentar_apos[chave] = agora + ESPERA_APOS_FALHA
        return dado if dado and agora - dado["obtido_em"] <= IDADE_MAXIMA else None

    def _consultar(
        self, porto: Documento, fonte: Fonte, hora: datetime, agora: datetime
    ) -> Documento | None:
        try:
            horas = self._consultas[fonte](porto["latitude"], porto["longitude"])
        except PrevisaoIndisponivel as erro:
            logger.warning("%s indisponível em %s: %s", fonte, porto["_id"], erro)
            return None
        if hora not in horas:
            logger.warning("%s sem dado da hora atual em %s", fonte, porto["_id"])
            return None
        self._previsoes.gravar(porto["_id"], fonte, horas, agora)
        return {**horas[hora], "obtido_em": agora}
