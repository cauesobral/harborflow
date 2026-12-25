from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, status

from app.dependencias import Consultas, Operacao, Planos, PortoPermitido, UsuarioAtual
from app.dominio.demurrage import Contrato
from app.dominio.escala import SituacaoDaEscala
from app.dominio.movimentacao import Evento
from app.dominio.politicas import NomeDaPolitica
from app.esquemas.comum import IdRecebido, Limite, Pagina
from app.esquemas.escalas import EscalaAlteracao, EscalaEntrada, EscalaNaFila, EscalaSaida
from app.esquemas.historico import (
    ConsultaDoHistorico,
    EscalaDoHistorico,
    HistoricoSaida,
    OpcoesDoHistorico,
)
from app.esquemas.movimentacao import (
    AtracacaoEntrada,
    CorrecaoEntrada,
    EventoEntrada,
    MudancaEntrada,
)
from app.esquemas.painel import PainelSaida
from app.esquemas.plano import ConsultaDaSimulacao, PlanoSaida, SimulacaoSaida
from app.repositorios.escalas import FiltroDoHistorico
from app.servicos.operacao import PedidoDeBerco, PedidoDeCorrecao, PedidoDeRegistro
from app.servicos.plano import PedidoDeSimulacao

rotas = APIRouter(prefix="/portos/{porto_id}", tags=["operação"])


@rotas.get("/painel", response_model=PainelSaida)
def ver_painel(porto: PortoPermitido, consultas: Consultas) -> Any:
    """Condições do porto, navios esperados, fila, berços e próxima atracação sugerida."""
    return consultas.painel(porto, datetime.now(UTC))


@rotas.get("/plano", response_model=PlanoSaida)
def ver_plano(porto: PortoPermitido, planos: Planos) -> Any:
    """Previsão de quem ocupa cada berço, pela ordem da fila e pelo tempo estimado de operação."""
    return planos.ver(porto, datetime.now(UTC))


@rotas.get("/plano/simulacao", response_model=SimulacaoSaida)
def simular_atraso(
    porto: PortoPermitido, planos: Planos, consulta: Annotated[ConsultaDaSimulacao, Query()]
) -> Any:
    """O que muda no plano se um navio atrasar, sem gravar nada.

    Compara manter os berços e a ordem atuais com mudar só os navios prejudicados. Responde 409
    se o navio já saiu ou se nenhum berço em uso o comporta.
    """
    contrato = None
    if consulta.estadia_h is not None and consulta.demurrage_por_dia is not None:
        contrato = Contrato(consulta.estadia_h, consulta.demurrage_por_dia)
    pedido = PedidoDeSimulacao(consulta.escala_id, consulta.atraso_h, contrato)
    return planos.simular(porto, pedido, datetime.now(UTC))


@rotas.get("/fila", response_model=list[EscalaNaFila])
def ver_fila(
    porto: PortoPermitido, consultas: Consultas, politica: NomeDaPolitica | None = None
) -> Any:
    """Prévia da fila com outra política, sem mudar a configuração do porto."""
    politica = politica or NomeDaPolitica(porto["politica_padrao"])
    return consultas.fila(porto, politica, datetime.now(UTC))


@rotas.get("/escalas", response_model=list[EscalaDoHistorico])
def listar_escalas(
    porto: PortoPermitido,
    consultas: Consultas,
    situacao: SituacaoDaEscala = SituacaoDaEscala.NA_FILA,
    pagina: Pagina = 1,
    limite: Limite = 50,
) -> Any:
    return consultas.listar(porto["_id"], situacao, (pagina - 1) * limite, limite)


@rotas.post("/escalas", response_model=EscalaSaida, status_code=status.HTTP_201_CREATED)
def incluir_escala(
    entrada: EscalaEntrada, porto: PortoPermitido, usuario: UsuarioAtual, operacao: Operacao
) -> Any:
    return operacao.incluir(porto["_id"], entrada.model_dump(), usuario["_id"], datetime.now(UTC))


@rotas.patch("/escalas/{escala_id}", response_model=EscalaSaida)
def alterar_escala(
    escala_id: IdRecebido, entrada: EscalaAlteracao, porto: PortoPermitido, operacao: Operacao
) -> Any:
    """Altera ou cancela um navio que ainda não atracou."""
    return operacao.alterar_antes_de_atracar(
        porto["_id"], escala_id, entrada.model_dump(exclude_none=True), datetime.now(UTC)
    )


@rotas.post("/escalas/{escala_id}/eventos", response_model=EscalaSaida)
def registrar_evento(
    escala_id: IdRecebido,
    entrada: EventoEntrada,
    porto: PortoPermitido,
    usuario: UsuarioAtual,
    operacao: Operacao,
) -> Any:
    """Registra a chegada, a perda da vez, o andamento da operação ou a saída do navio.

    Responde 409 se o evento não couber na situação atual e 422 se o horário for futuro ou
    anterior ao do último evento.
    """
    pedido = PedidoDeRegistro(
        entrada.evento,
        entrada.ocorrido_em,
        entrada.motivo_da_parada or entrada.motivo,
        usuario["_id"],
    )
    return operacao.registrar(porto["_id"], escala_id, pedido, datetime.now(UTC))


@rotas.patch("/escalas/{escala_id}/eventos/{evento}", response_model=EscalaSaida)
def corrigir_evento(
    escala_id: IdRecebido,
    evento: Evento,
    entrada: CorrecaoEntrada,
    porto: PortoPermitido,
    usuario: UsuarioAtual,
    operacao: Operacao,
) -> Any:
    """Corrige o horário de um evento. O valor anterior continua em `registros`."""
    pedido = PedidoDeCorrecao(evento, entrada.ocorrido_em, entrada.motivo, usuario["_id"])
    return operacao.corrigir(porto["_id"], escala_id, pedido, datetime.now(UTC))


@rotas.post("/escalas/{escala_id}/mudanca-de-berco", response_model=EscalaSaida)
def mudar_de_berco(
    escala_id: IdRecebido,
    entrada: MudancaEntrada,
    porto: PortoPermitido,
    usuario: UsuarioAtual,
    operacao: Operacao,
) -> Any:
    """Leva o navio atracado a outro berço, antes ou depois de operar."""
    pedido = PedidoDeBerco(
        berco_id=entrada.berco_id,
        ocorrido_em=entrada.ocorrido_em,
        motivo=entrada.motivo,
        praticos=entrada.praticos,
        rebocadores=entrada.rebocadores,
        usuario_id=usuario["_id"],
    )
    return operacao.mudar_de_berco(porto, escala_id, pedido, datetime.now(UTC))


@rotas.post("/atracacoes", response_model=EscalaSaida, status_code=status.HTTP_201_CREATED)
def atracar(
    entrada: AtracacaoEntrada, porto: PortoPermitido, usuario: UsuarioAtual, operacao: Operacao
) -> Any:
    """Atraca um navio da fila.

    Responde 409 se o berço estiver ocupado, se faltar uma anuência, se o vento ou a maré
    impedirem ou se o navio passar à frente de outro sem um motivo.
    """
    pedido = PedidoDeBerco(
        berco_id=entrada.berco_id,
        ocorrido_em=entrada.ocorrido_em,
        motivo=entrada.motivo,
        praticos=entrada.praticos,
        rebocadores=entrada.rebocadores,
        usuario_id=usuario["_id"],
        politica=entrada.politica,
    )
    return operacao.atracar(porto, entrada.escala_id, pedido, datetime.now(UTC))


@rotas.get("/historico", response_model=HistoricoSaida)
def ver_historico(
    porto: PortoPermitido, consultas: Consultas, consulta: Annotated[ConsultaDoHistorico, Query()]
) -> Any:
    """Navios que já chegaram ao porto, estejam onde estiverem, da chegada mais recente à mais
    antiga."""
    filtro = FiltroDoHistorico(
        situacoes=consulta.situacao,
        navios=consulta.navio,
        cargas=consulta.carga,
        bercos=consulta.berco,
        de=consulta.de,
        ate=consulta.ate,
    )
    pular = (consulta.pagina - 1) * consulta.limite
    return consultas.historico(porto["_id"], filtro, pular, consulta.limite)


@rotas.get("/historico/opcoes", response_model=OpcoesDoHistorico)
def ver_opcoes_do_historico(porto: PortoPermitido, consultas: Consultas) -> Any:
    """Navios e berços que podem ser escolhidos nos filtros do histórico."""
    return consultas.opcoes_do_historico(porto["_id"])
