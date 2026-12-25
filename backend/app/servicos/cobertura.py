from datetime import date

from app.dominio.relatorio import Cobertura
from app.repositorios.escalas import RepositorioDeEscalas
from app.repositorios.importacoes import RepositorioDeImportacoes
from app.servicos.planilha import FUSO


def cobertura_do_porto(
    porto_id: str, escalas: RepositorioDeEscalas, importacoes: RepositorioDeImportacoes
) -> Cobertura:
    """De que dias há todas as chegadas: os do histórico e os do acompanhamento das listas."""
    desde = escalas.acompanhado_desde(porto_id)
    importacao = importacoes.por_porto(porto_id) or {}
    historico = {
        campo: date.fromisoformat(importacao[campo])
        for campo in ("historico_de", "historico_ate")
        if importacao.get(campo)
    }
    return Cobertura(acompanhado_desde=desde and desde.astimezone(FUSO).date(), **historico)
