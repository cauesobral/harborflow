# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Responda em português. Código, commits e documentação do projeto também são em português.

## Contexto

O HarborFlow ajuda o operador portuário a decidir qual navio atracar, em qual berço e quando. Nasceu como trabalho acadêmico de POO e está sendo transformado em projeto de portfólio para vagas em start-ups. Qualidade de código, arquitetura clara e uma demo fácil de abrir importam mais que quantidade de funcionalidades.

O repositório tem três partes:

- **`desktop/`**: o app desktop em Python + Tkinter, com dados em JSON, apresentado em `desktop/README.md`. A versão web já cobre tudo o que ele faz; só o remova se Cauê confirmar.
- **`backend/`**: a API em FastAPI + MongoDB, com login, usuários, fila, berços, atracação, histórico, clima e maré.
- **`frontend/`**: o site em React + TypeScript.

A logo, o símbolo, o favicon e as cores estão em `docs/marca/`.

## Comandos

### API (`backend/`)

Requer [uv](https://docs.astral.sh/uv/) e Docker. Detalhes em `backend/README.md`.

```bash
# site (http://localhost:8080), API (http://localhost:8000/docs) e MongoDB, a partir da raiz
docker compose up --build

# o mesmo, com Prometheus (http://localhost:9090) e Grafana (http://localhost:3000)
docker compose --profile monitoramento up --build

# desenvolvimento: só o banco, o Mailpit (e-mails em http://localhost:8025) e o RabbitMQ (painel em http://localhost:15672) no Docker
docker compose up -d banco correio fila
cd backend
cp .env.example .env
uv sync
uv run python -m scripts.importar_json   # coleções, índices, portos e berços
uv run python -m scripts.importar_historico  # opcional: navios de janeiro a julho de 2026
uv run python -m scripts.criar_admin admin  # primeiro usuário
uv run python -m scripts.criar_visitante    # opcional: demonstração sem senha
uv run uvicorn app.main:app --reload
uv run python -m app.consumidor             # em outro terminal, para gerar os relatórios

# verificações, as mesmas do CI
uv run ruff check .
uv run ruff format --check .
uv run mypy                          # confere os tipos
uv run pytest                        # precisa do banco no ar; sem o RabbitMQ, pula a fila
uv run pytest tests/dominio          # só as regras, sem precisar do banco
```

### Site (`frontend/`)

Requer Node.js 22.22 ou mais novo e a API no ar. Detalhes em `frontend/README.md`.

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173
npm run tipos      # depois de mudar um esquema da API

# verificações, as mesmas do CI
npm run verificar
npm test
npm run build
npm run test:navegador   # precisa do banco no ar
```

### App desktop (`desktop/`)

Python 3.10+ com Tkinter. Não há `requirements.txt`, linter nem build para ele. A partir da raiz:

```bash
pip install requests-cache retry-requests

# abrir o app
python desktop/main.py

# todos os testes (não precisam de internet nem de tela)
python -m unittest discover -s desktop/tests

# uma classe ou um teste
python -m unittest discover -s desktop/tests -k TestGerenciador
python -m unittest discover -s desktop/tests -k test_prioridade_de_carga
```

#### Login local

`desktop/usuarios.json` não é versionado, e sem ele ninguém entra no app. Gere-o com `Usuarios.py`, que grava as senhas em hash scrypt:

```bash
python desktop/Usuarios.py demo   # cria usuários de demonstração e mostra as senhas uma vez
```

## Arquitetura do app desktop

Tudo fica em `desktop/`, com os testes em `desktop/tests/`. Os módulos se importam sem pacote (`from Navio import Navio`), o que só funciona com essa pasta no `sys.path`; os testes a inserem manualmente.

- **`main.py`** concentra a classe `App` (Tkinter) com telas, login, configurações e estado da sessão (`fila`, `bercos`, `eventos`). Também guarda regra de negócio que terá de sair daí na refatoração, principalmente `_aplicar_cfg_eventos`.
- **Domínio**, sem dependência de Tkinter: `Navio`, `Carga`, `Berco`, `EventoDeRisco` (base de `CondicaoClimatica` e `JanelaDeMare`), `PoliticaDeAtracacao` (Strategy com três políticas) e `GerenciadorDeAtracacao`. `JanelaDeMare` também importa `ApiMare`. Essas regras já foram migradas para `backend/app/dominio/`.
- **Persistência**: `Repositorio` (navios e berços) e `Historico`.
- **Integrações**: `ApiClima` e `ApiMare` consultam a Open-Meteo, sem chave, com cache de 1 h em `.cache.sqlite` no diretório de execução. Ambas aceitam uma `sessao` falsa para testes.

Fluxo de risco: `App.carregar_clima` busca clima e maré, `_aplicar_cfg_eventos` reclassifica os níveis conforme os limites do operador, e a política ordena a fila e devolve o primeiro par navio/berço sem bloqueio.

### Comportamentos que não são óbvios

- O porto é escolhido trocando a variável global `Repositorio.CAMINHO` no login. Cada porto tem seu `info*.json`, mas `historico.json` e `configuracoes.json` são compartilhados por todos.
- Clima e maré usam sempre as coordenadas de Santos, e a profundidade do canal é fixa (15 m), qualquer que seja o porto.
- A ocupação dos berços só existe em memória. Ao atracar, o navio sai da fila e do JSON; depois de reiniciar, o berço volta livre.
- O limite de vento nas configurações é em km/h; a API e as classes usam m/s.
- O bloqueio por maré é geométrico (folga sob a quilha de pelo menos 10% do calado). O limite de maré mínima só muda o nível do alerta.
- JSON ausente ou inválido faz `Repositorio.carregar` gravar os dados padrão por cima.
- Usar o app altera JSONs versionados (`info*.json`, `historico.json`, `configuracoes.json`). Confira o `git status` e não inclua essas mudanças em commits sem querer.

## Arquitetura da API

`rotas/` (HTTP) → `servicos/` (caso de uso) → `dominio/` (regras puras, sem banco nem HTTP), `repositorios/` (MongoDB) e `integracoes/` (Open-Meteo). `esquemas/` valida entrada e saída com Pydantic. O serviço busca os dados, entrega ao domínio para decidir e grava pelo repositório.

- `ServicoDeConsultas` monta o que as telas de um porto mostram e não altera nenhuma escala; `ServicoDeOperacao` só altera. Quem muda uma escala recebe um pedido (`PedidoDeRegistro`, `PedidoDeCorrecao`, `PedidoDeBerco`), montado pela rota, no lugar de uma lista longa de parâmetros.
- PyMongo **síncrono**, com rotas `def` comuns. Consultas escritas à mão, sem ODM como o Beanie, para que fiquem explícitas. Não use Motor, que foi descontinuado.
- Classe abstrata só quando há mais de uma implementação. No domínio novo, atributos no lugar de getters e setters.
- Rotas sob `/api/v1`.
- `app/dependencias.py` monta os serviços e o usuário da sessão. Serviços lançam `ErroDeNegocio`, e `app/rotas/erros.py` define o status de cada um.

### Domínio

- `escala.py` e `berco.py`: dados imutáveis e a compatibilidade entre navio e berço.
- `risco.py`: `CondicaoClimatica` e `JanelaDeMare` recebem os `LimitesDeAlerta` do porto e calculam o próprio nível. Não há reclassificação posterior, como no app desktop.
- `politicas.py`: duas estratégias, por tipo de atracação (padrão) e por ordem de chegada. Empates seguem `chegou_em`. `preteridos` diz quem está à frente e poderia usar o berço: passar à frente dele exige `motivo`.
- Sem as seis anuências, o navio não atraca. Escala sem o campo `anuencias` é anterior ao controle e conta como liberada.
- O vento impede atracar; a chuva só para a operação de granel sólido (`cargas_paradas`).
- `Berco.calado_max_m` e `comprimento_max_m` são opcionais; vazio, o limite não é conferido. O calado não conta com a maré.
- `Navio.comprimento_m`, `calado_m`, a chegada e o início da atracação podem ser nulos: o porto nem sempre os publica. Nulo é "não informado" e nunca vira zero nem um valor padrão.
- Vento sempre em m/s; converta de km/h antes de chegar ao domínio.
- Clima ou maré ausente resulta em `NAO_AVALIADO`, nunca em `NORMAL`, mas não impede a sugestão de atracação.

- `movimentacao.py`: os eventos da escala (chegada, perda da vez, atracação, mudança de berço, início, parada, retomada e fim da operação, saída), a ordem entre eles e os tempos medidos pela ANTAQ. O tempo nunca avança sozinho: o controlador registra a hora real, e horário futuro ou fora de ordem é recusado.
- `operacao.py`: paradas e produtividade. Só chuva, vento e infraestrutura do porto (`EXCLUDENTES`) saem da conta. A prancha mínima é copiada do berço para a atracação, para que o cadastro não altere o histórico.
- `plano.py`: distribui a fila e os navios esperados pelos berços; é uma previsão, nunca é gravada.
- `simulacao.py`: o efeito do atraso de um navio, também nunca gravado. O ajuste sugerido só move quem o atraso prejudica, em até cinco passos, e não pode fazer outro navio sair depois do que sairia sem ajuste. Refazer o plano inteiro foi descartado: trocava até 15 navios de berço.
- `alertas.py`: o que o sino mostra, calculado a cada consulta e nunca gravado. No máximo um conflito por berço, só 48 h à frente. Sem maré prevista para a hora da chegada, o canal não é avaliado.
- `demurrage.py`: estadia e valor por dia são do contrato, informados em cada simulação e não gravados. Nunca mostre um valor padrão como se fosse real. Porta-contêineres não têm estadia.
- `manobra.py`: mínimo de práticos (obrigatório) e de rebocadores (só referência).
- `TipoCarga` segue os quatro perfis da ANTAQ. Os nomes antigos (`GRANEL`, `PETROLEO`) ainda são lidos, por `_missing_`.

### Dados no MongoDB

Coleções: `portos`, `bercos`, `escalas`, `usuarios` (credenciais e perfil), `acessos` (histórico de logins, apagado após 90 dias), `relatorios` (pedidos e planilhas, apagados após 7 dias), `previsoes`, `navios` (cadastro pelo IMO), `fotos` (a imagem de cada conta), `importacoes` (última importação de cada porto) e `recuperacoes` (links de troca de senha, apagados após 1 hora).

- A **escala** é a passagem de um navio por um porto e embute navio, carga e atracação. Sua `situacao` vai de `ESPERADA` (anunciado, ainda não chegou) ou `NA_FILA` a `ATRACADA` e `CONCLUIDA`, ou termina em `CANCELADA`.
- O **histórico** traz toda escala com `chegou_em`, em qualquer situação: quem só foi anunciado, ou foi cancelado antes de chegar, fica de fora. O período filtra pela chegada.
- Um índice único parcial em `atracacao.berco_id`, válido para `situacao: "ATRACADA"`, garante um navio por berço sem transação. A ocupação é calculada a partir das escalas ativas; nunca a grave também no berço.

- Toda mudança de situação confere a situação atual no filtro da própria escrita (`repositorios/escalas.py`). Não troque por ler e depois gravar.
- `atracacao` é sempre a atual; os berços por onde o navio passou ficam em `atracacoes_anteriores`. Quem procura o uso de um berço precisa olhar os dois.
- `na_fila_desde` só existe em quem perdeu a vez e vale no lugar de `chegou_em` na ordem da fila.
- `previsao_anterior` guarda a chegada prevista antes da última mudança, só para o alerta. Quem grava `chegada_prevista` passa os campos por `com_mudanca_na_chegada`.
- Cada evento ou correção acrescenta um item a `registros`, o diário da escala. Nunca edite nem apague um registro.
- Atracação e registro novos saem de `servicos/documentos.py`, tanto os do operador quanto os da importação. Não monte esses dicionários em outro lugar.
- `scripts/atualizar_dados.py`, chamado pelo `importar_json`, converte documentos de versões anteriores.
- `berco_identificador` é uma cópia do nome do berço na atracação. `renomear_berco` a atualiza quando o cadastro muda, também no histórico.
- Um berço com atracações registradas não pode ser excluído; o serviço verifica, porque o banco não tem chave estrangeira.
- `app/colecoes.py` guarda validação (`$jsonSchema`) e índices de todas as coleções. Mudou o formato de um documento, mude lá também; `preparar_banco` reaplica as regras e pode rodar várias vezes.
- `scripts/importar_json.py` cadastra os berços de `scripts/bercos_oficiais.py`, que cita a fonte de cada porto, e exclui os de exemplo (dos `info*.json` do app desktop) que nunca foram usados. Um berço já cadastrado não é alterado. Os navios dos `info*.json` são inventados e, por decisão de Cauê, não entram: o script exclui os que versões anteriores importaram, se ainda estiverem na fila sem nenhum evento registrado. Só os testes os usam, por `tests/frota_de_exemplo.py`. O `historico.json` não é importado: não diz de que porto nem com que carga foi cada operação.
- A profundidade do canal parte do nível de redução, e a Open-Meteo mede a maré a partir do nível médio do mar. Some `nivel_medio_m` do porto à altura recebida antes de criar a `JanelaDeMare`.

### Clima e maré

- `ServicoDePrevisao` tem uma instância por processo, criada em `main.py`, porque guarda travas e a espera após falhas. O cache de 1 hora fica em `previsoes`.
- Falha da Open-Meteo nunca derruba uma rota: usa a previsão de até 6 horas atrás ou devolve None.
- Os testes trocam a Open-Meteo pela `OpenMeteoFalsa` de `tests/conftest.py`; nenhum teste usa a rede.

### Navios publicados pelos portos

- Decisão de Cauê: só dados reais. O que o porto não publica aparece como "Não informado", e sem nenhuma leitura as telas dizem "Sem informação" em vez de afirmar que o porto está vazio (`useSemInformacao`).
- `integracoes/listas_de_navios/` tem um arquivo por porto e lê as páginas HTML de Santos (esperados, fundeados, programados e atracados, ligados pelo número da viagem) e de Paranaguá (uma página com todas as situações), porque não há API oficial. Se uma delas falhar, nada é gravado. Decisão de Cauê: o sistema só atende portos que publicam a lista oficial de navios esperados, com as medidas e a carga. Rio e Suape foram retirados por isso (`PORTOS_RETIRADOS`, em `scripts/atualizar_dados.py`) e só continuam no app desktop. Os trechos em `tests/listas/` são das páginas reais; se uma página mudar, atualize-os junto com o leitor.
- `servicos/importacao/` tem três partes: `viagens.py` reconhece a escala de cada anúncio, `mudanca.py` decide o que gravar, e `servico.py` busca as listas e grava. Só a última acessa o banco e a rede.
- `navios` é o cadastro por IMO, comum aos portos. A escala continua com a própria cópia dos dados. O que o operador salva em uma escala com IMO corrige o cadastro; o anúncio só preenche o que falta.
- `escalas.importacao.recebido` é o que o porto informou por último. Um campo igual a ele segue o porto; um campo diferente foi alterado pelo operador e fica como está. Não crie outra marca de edição.
- A importação só avança a escala: esperada, na fila, atracada e concluída. A exceção é voltar à fila quem o próprio porto tinha atracado. O que o operador registrou prevalece. Seus registros têm `usuario_id` nulo e aparecem como "Informado pelo porto".
- Decisão de Cauê: o que o sistema estima aparece como "estimado". São a quantidade de contêineres de Santos, que só publica o peso (`volume_estimado`, na API), e todo horário calculado com `TAXA_POR_HORA`. A quantidade que o operador altera deixa de ser estimativa.
- Quem some da lista de atracados vira `CONCLUIDA` com `fim` nulo, porque Santos não publica a saída. Quem some da fila só sai depois de 6 horas.
- Um berço que aparece ocupado e não está no cadastro é criado sem limites. Navio sem carga a operar não vira escala: fica em `bercos.ocupado_por`, e o berço não é sugerido.
- Quem foi anunciado, não teve nada alterado e está 2 dias atrasado é excluído, para a lista não crescer sem fim.
- Uma viagem é reconhecida pelas `chaves` (DUV em Santos, número da programação em Paranaguá), com índice único, ou pelo IMO com até 3 dias de diferença.
- `POST /portos/{id}/importacao` é chamado pelo site ao abrir, também pelo visitante, e consulta o porto no máximo uma vez por hora. O agendador gratuito da Vercel só roda uma vez por dia.
- Sem `navio.capacidade`, comprimento ou calado, a escala está `a_completar` e não atraca. O porte em toneladas não serve como capacidade de porta-contêineres.
- Nos testes, `app.state.listas` começa vazio; `tests/test_importacao.py` usa a `ListaFalsa`.

### Histórico de dados abertos

- `scripts/historico/2026.csv` cruza o Porto sem Papel (navio e horários, até julho) com a ANTAQ (carga e berço, só até fevereiro). `scripts/montar_historico.py` o refaz a partir dos arquivos baixados; `scripts/importar_historico.py` o grava, e `--remover` desfaz.
- `download.antaq.gov.br` só responde a endereços do Brasil: baixe os arquivos por um navegador no país.
- Essas escalas têm `importacao.historico: true` e nascem `CONCLUIDA`. São as únicas em que `carga.tipo`, `carga.volume` e o berço podem ser nulos: a API as devolve como `EscalaDoHistorico`, e as outras rotas seguem com a escala completa.
- Berço que não está no cadastro fica só com o nome, sem `berco_id`. Não crie berços a partir dessas fontes.
- `importacoes.historico_de` e `historico_ate` dizem as datas completas. Vão só até 30 de junho, porque o Porto sem Papel não lista quem ainda esperava para atracar no fim de julho. Mudou o CSV, mude `COBERTURA`.
- Entre o fim desses dados e a primeira leitura das listas faltam navios, e as telas e a planilha avisam. Nunca preencha essa lacuna com estimativas.

### Relatórios

- `ServicoDeRelatorios.pedir` grava e publica; `gerar` consome. A mensagem leva o id do pedido e o idioma da tela (`id:en`; só o id é português), e pode chegar repetida: `iniciar` ignora o que já terminou e conta as tentativas.
- No Docker, `app/consumidor.py` fica ligado, com duas réplicas. Na Vercel (`VERCEL=1`), quem consome é a API, em `POST /relatorios/processar`, que o site chama enquanto houver pedido pendente. Decisão de Cauê: a Vercel não mantém um consumidor ligado de graça o mês todo.
- Sem `RABBITMQ_URL`, o botão some e o sino mostra só os alertas, que todos os perfis veem. O perfil `CONSULTA` não vê relatórios.
- O visitante pode pedir relatórios, decisão de Cauê: até 3 por visita e 30 por dia, somando todas. Como a conta é a mesma, o token traz a `visita`, que separa os relatórios de cada um (`Solicitante`). Essas rotas usam `PortoVisivel` e `SolicitanteAtual`, não `PortoPermitido`.
- A planilha fica em `servicos/planilha/`, um arquivo por aba, com as cores do site em `estilo.py`. O resumo é escrito por último, de cima para baixo: no modo de pouca memória do XlsxWriter, não dá para voltar a uma linha.
- O relatório nunca deixa a falta de dados parecer um porto parado. `Cobertura` (`dominio/relatorio.py`) parte da primeira leitura das listas do porto, e a planilha avisa quando o período começa antes dela, quando não há navios e quando o porto não publicou a chegada de alguns. Dia sem acompanhamento é "Sem registro", não zero.
- Célula vazia é etapa que ainda não aconteceu; "Não informado", o que o porto não publicou. Atracado e estadia só contam depois da saída.
- A planilha usa a hora de Brasília e nunca trata texto como fórmula. É enviada em partes, porque a Vercel recusa respostas inteiras acima de 4,5 MB.
- Os testes usam a `FilaFalsa` de `tests/conftest.py`; só `tests/test_fila.py` usa o RabbitMQ de verdade.
- Não use `rabbitmq-diagnostics` para saber se o contêiner subiu: antes da hora, ele cria um arquivo que impede a partida.

### Acesso

O operador só acessa o próprio porto; o administrador acessa todos e gerencia os cadastros; o visitante vê todos os portos e não altera nada. Senhas em Argon2 (`pwdlib`) e JWT em cookie `HttpOnly`. Cada requisição recarrega o usuário do banco.

- Rotas que exigem login recebem `UsuarioAtual`; as de cadastro, `AdministradorAtual`. Rotas sob `/portos/{porto_id}` recebem `PortoPermitido`, que barra o operador de outro porto.
- O visitante entra por `POST /sessao/visitante`, sem senha. `porto_permitido` barra todo método que não seja de consulta, então uma rota nova de porto que altere dados precisa recebê-lo. As visitas não vão para `acessos`.
- Quem se cadastra pelo site nasce com o perfil `CONSULTA`, decisão de Cauê: só consulta até um administrador lhe dar o perfil de operador. As permissões são as do visitante (`PERFIS_DE_CONSULTA`), mas a conta tem senha e pode mudar de perfil.
- As rotas de `/contas` são públicas. O cadastro só abre com o reCAPTCHA configurado, e a recuperação, com o reCAPTCHA e o SMTP. O site lê `GET /contas/opcoes` para saber o que mostrar, então a `main` funciona sem as chaves.
- Se o Google cair, o login segue sem a verificação e o cadastro responde 503 (`tolerar_queda`).
- Entrar com o Google: o botão do Google entrega um token de identidade, e `integracoes/google.py` confere a assinatura. Só usa o ID do cliente, que é público; não há chave secreta. A pessoa é reconhecida por `google_id`, nunca pelo e-mail.
- Conta nova pelo Google nasce `CONSULTA` e com `senha_hash` nulo. Se o e-mail já tiver conta, a API responde 409 e só liga as duas com a senha dela, porque o e-mail do cadastro não é confirmado. Não troque isso por ligação automática.
- O e-mail de recuperação é enviado antes da resposta: não use `BackgroundTasks`, que não é confiável na Vercel.
- As rotas de `/conta` são da própria pessoa e recebem `ContaAlteravel`, que barra o visitante: a conta da demonstração é de todos. `/contas`, no plural, são as públicas.
- Senha atual errada em `/conta` responde 403, não 401, que encerraria a sessão no site. `conferir_senha` usa o mesmo limite de falhas do login.
- Excluir a conta apaga também foto, relatórios e recuperações. Os `acessos` ficam até 90 dias e os `registros` das escalas, para sempre. O único administrador ativo não pode se excluir.
- A foto fica no MongoDB, decisão de Cauê, em `fotos` e não em `usuarios`, que é lido a cada requisição. O site a reduz a 256 × 256 antes de enviar; `usuarios.foto_em` diz se há foto e muda o endereço dela.
- `usuarios.email` é opcional e não é confirmado. O link de recuperação perde a validade se o e-mail ou a senha mudarem.
- O perfil `VISITANTE` não pode ser trocado por outro: as sessões abertas sem senha ganhariam as permissões.
- Um token emitido antes de `senha_definida_em` é recusado.
- Cada tentativa de login é gravada como `FALHA` antes de conferir a senha e vira `LOGIN` se ela estiver certa. É isso que mantém o limite de cinco falhas sob pedidos simultâneos.
- `acessos.conta` é um HMAC do nome digitado. Nunca grave o nome em si.

### Monitoramento

- `GET /situacao` é pública e alimenta `/status`. `ServicoDeSituacao` tem uma instância por processo e confere tudo no máximo uma vez por minuto. Nunca devolva nela mensagem de erro, endereço ou versão.
- Só o banco (`ESSENCIAIS`) deixa o sistema `FORA_DO_AR`; as outras partes, `INSTAVEL`. O que não foi conferido é `NAO_VERIFICADO`, nunca `OPERANDO`.
- `GET /metricas` exige o `METRICAS_TOKEN` e responde 404 sem ele. Só totais, sem dados de pessoas.
- Métrica do sistema é contada no banco a cada coleta (`servicos/metricas.py`), porque vale em qualquer instância. As das requisições (`requisicoes.py`) ficam na memória e não são publicadas na Vercel.
- Nunca use id, nome ou endereço real como rótulo: cada valor cria uma série no Prometheus.
- Prometheus e Grafana só sobem com `--profile monitoramento`. As configurações ficam em `monitoramento/`; o painel é o JSON versionado, e não o que for editado na tela.
- `vigia.yml` abre o site publicado a cada 30 minutos. A falha vira e-mail do GitHub; problema que não seja do banco vira só aviso.
- Grafana Cloud em produção é opcional e depende de Cauê criar a conta (`docs/publicacao.md`, seção 9).

## Arquitetura do site

Vite, React Query, React Router, React Hook Form com Zod e Tailwind. As pastas seguem as funcionalidades (`src/funcionalidades/painel/`), não o tipo de arquivo.

- `src/api/tipos.gerados.ts` sai do OpenAPI da API; nunca o edite à mão. O TypeScript fica no 5 enquanto o `openapi-typescript` não aceitar o 7.
- Chamadas passam por `ler()`, que lança `ErroDaApi` com a mensagem da API. Um 401 em qualquer consulta limpa a sessão e leva ao login.
- Consultas de um porto usam a chave `['porto', portoId, ...]`; toda operação recarrega o porto inteiro, também quando falha, e descarta as telas fechadas.
- `manterPortosEmDia` (`src/app/porto.ts`) atualiza toda consulta de porto ao abrir a tela, ao voltar à aba e a cada minuto. Não repita `refetchInterval` nas telas.
- Painel, Movimentação, Navios e Berços leem a mesma consulta (`usePainel`), para nunca se contradizerem. Navios segue a ordem da política em uso, como o Painel.
- Janela aberta mostra o item mais recente da consulta, não a cópia de quando foi aberta. Formulário de edição envia só o que a pessoa alterou (`soAlterados`): enviar o resto desfaria mudanças de outra pessoa ou da importação.
- Nenhuma regra portuária no front. Se faltar uma informação, inclua-a na API, calculada em `dominio/`.
- `usePodeOperar()` esconde do visitante e do perfil de consulta os botões que alteram dados.
- Movimentação e Navios usam `ListaPorSituacao`: abas, busca pelo nome em todas elas e 20 navios por página. A lista já está inteira no navegador; `EmPaginas` só a divide.
- No celular, uma `Tabela` com `nomeDoItem` começa com as linhas fechadas, só com as colunas marcadas com `resumo`.
- O cais tem duas visões, desenho (padrão) e grade, pedido de Cauê. A escolha fica no `localStorage`, em `visao-do-cais`. O texto dos berços sai de `painel/berco.tsx`, igual nas duas.
- O conteúdo ocupa a largura toda, alinhado com a logo, decisão de Cauê. Não volte a limitá-lo com `max-w-7xl`.
- As datas da linha do tempo ficam fora da área que rola para o lado e acompanham a rolagem por `scrollLeft`; dentro dela, `sticky` não as prenderia no alto da página.
- Os filtros do Histórico ficam no endereço (`historico/filtros.ts`). Por isso o `BrowserRouter` usa `useTransitions={false}`: em transição, a caixa marcada voltava por um instante ao estado anterior.
- O menu da conta (`conta/MenuDaConta.tsx`) abre ao clicar no nome ou na imagem. O visitante vê as mesmas opções, mas as que alteram a conta explicam que ela é de todos.
- `/privacidade` é pública e exigida pelo Google. Ela descreve o que a API guarda e por quanto tempo: mudou isso ou um serviço externo, mude a página e a data dela.
- Os alertas já vistos ficam no `localStorage`, por usuário, porque os visitantes dividem a mesma conta. O `id` do alerta vem da API e só muda se o problema for outro.
- Só tema claro, com letras escuras, por escolha de Cauê. O laranja não serve para texto comum.
- Os testes de componentes abrem o site inteiro com uma API falsa (`src/testes/`). Os do navegador (`testes/`) usam a API de verdade, que `backend/tests/servidor_do_navegador.py` sobe com o banco `harborflow_navegador`.

### Idiomas

- Português (padrão), inglês, espanhol, chinês simplificado e árabe. O site não adivinha pelo navegador; a escolha fica no `localStorage`, em `idioma`.
- Texto de tela nunca fica no componente: entra nos cinco JSON de `src/idiomas/` e é lido por `t()` ou `<Trans>`. Chame `t` só dentro de funções, nunca em constante de módulo.
- Decisão de Cauê: cada tradução fica no próprio arquivo, no site e em `backend/app/mensagens/`.
- Em árabe, a página inteira se inverte (`dir="rtl"` no `<html>`). Use as classes lógicas do Tailwind (`ms-`, `ps-`, `start-`, `text-start`, `border-s`) e `insetInlineStart`, nunca esquerda e direita. Os navios do cais são desenhados do mesmo jeito nas duas direções.
- Unidades e a vírgula entre itens também são textos (`formatos.metros`, `geral.virgula`).
- As bandeiras do espanhol e do árabe são a da Espanha e a dos Emirados Árabes Unidos.
- Trocar o idioma remonta as telas (`key` em `App.tsx`), para nada continuar no idioma anterior.
- Os erros da API saem no idioma do `Accept-Language`, que o site envia. A mensagem em português é a chave: use `ErroDeNegocio('... {navio}', navio=...)`, sem f-string, e inclua a tradução em `backend/app/mensagens/`. `tests/test_mensagens.py` confere.
- Decisão de Cauê: a bandeira fica à direita do perfil no cabeçalho e, no login, embaixo de tudo, centralizada.
- Decisão de Cauê: não se traduzem nomes próprios (navios, usuários, berços, pessoas, marcas, lugares pouco conhecidos), siglas internacionais, nomes científicos, gírias e expressões culturais nem estrangeirismos já absorvidos. Países e grandes capitais podem ser traduzidos.
- A planilha e o e-mail de recuperação saem no idioma da tela em que foram pedidos, pedido de Cauê. Usam o `Tradutor` (`t('...')`) e os mesmos arquivos de `backend/app/mensagens/`. Em árabe, as abas abrem da direita para a esquerda: alinhe por `estilo.inicio` e `estilo.fim`.
- Continua em português o que os portos publicam ou as pessoas digitam.

## Publicação

Site e API são dois serviços do mesmo projeto na Vercel (`vercel.json`), no mesmo endereço, porque o cookie da sessão é `SameSite=Strict`. O passo a passo está em `docs/publicacao.md`.

- Vercel Services está em beta. Para conferir o `vercel.json` sem conta, use `npx vercel dev --local` na raiz.
- Só a `main` é publicada, e a Vercel espera os jobs `Verificar API` e `Verificar site` pelo nome. Se renomear um deles, avise Cauê para atualizar Deployment Checks.
- O IP do cliente vem de `X-Forwarded-For`, que a Vercel sobrescreve e o Uvicorn aceita só de `127.0.0.1`. Não leia o cabeçalho na aplicação.
- `qualidade.yml` mede a cobertura e envia a análise ao SonarQube Cloud, com as regras em `sonar-project.properties`. Sem o segredo `SONAR_TOKEN` no GitHub, a análise é pulada. A Vercel não espera esse job. O app desktop, os Dockerfiles e os workflows ficam fora da análise, e os alarmes falsos são listados nesse arquivo, com o motivo.
- Mudanças em `app/colecoes.py` não são aplicadas pelo deploy: rode `scripts.importar_json` contra o Atlas.

## Decisões

### Decidido

- Back-end em FastAPI, em camadas, com MongoDB (Atlas gratuito em produção) e PyMongo.
- SonarQube Cloud, no plano gratuito, para qualidade e cobertura.
- Licença MIT, em nome de Cauê, Gabriel e João, com o aceite dos três. Ela cobre o código, não os dados de terceiros.
- pytest, Ruff, mypy e GitHub Actions no back-end; os testes de `desktop/` continuam em `unittest`.
- JWT + Argon2 para autenticação.
- RabbitMQ com `pika` para os relatórios: Docker em desenvolvimento, CloudAMQP gratuito em produção.
- Front-end separado do back-end, em React + TypeScript.
- Docker para desenvolvimento local.
- Custo zero: sem AWS; deploy no máximo na Vercel.
- Sem IA neste projeto. A previsão do tempo no berço (Scikit-learn) e o assistente de conversa ficam só como melhorias futuras no `README.md`.

Java/Spring, MySQL e PostgreSQL (com Neon, SQLAlchemy e Alembic) foram descartados. Não os proponha de novo.

### Etapas

Cauê prefere commit e push direto na `main`, sem pull requests. Rode as verificações do CI antes do push.

Os commits saem com a identidade Git de Cauê, como autor e committer, e a mensagem só descreve a mudança. Não acrescente linhas `Co-Authored-By`, links de sessão nem assinatura de ferramentas.

1. ~~Base: `backend/`, Docker Compose, CI e rota de saúde.~~ Concluída.
2. ~~Domínio: políticas, regras de risco e seus testes, sem Tkinter nem banco.~~ Concluída.
3. ~~Banco: coleções, índices, validação e importação dos JSON atuais.~~ Concluída.
4. ~~Acesso: login, perfis e histórico de acessos.~~ Concluída.
5. ~~Operação: escalas, berços, atracação e histórico.~~ Concluída.
6. ~~Clima e maré: previsão por porto, com cache no banco.~~ Concluída.
7. ~~Deploy: Atlas e Vercel, em https://harborflow-seven.vercel.app, com demonstração sem senha.~~ Concluída.

O front em React foi aprovado e vem antes do deploy, em cinco etapas:

1. ~~Base: projeto, marca, tipos gerados, login, layout e CI.~~ Concluída.
2. ~~Painel: corte do cais, sugestão, condições, atracação e liberação.~~ Concluída.
3. ~~Operação: navios, políticas e histórico.~~ Concluída.
4. ~~Administração: berços, usuários, acessos e limites.~~ Concluída.
5. ~~Acabamento: teste do fluxo completo, acessibilidade, celular e README.~~ Concluída.

Depois delas, Cauê pediu regras iguais às dos portos reais, em três pacotes:

1. ~~A: tela Movimentação, com a hora real de cada evento, no lugar de "Avançar turno"; navios esperados, IMO e perfis de carga da ANTAQ.~~ Concluído.
2. ~~B: tipos de atracação, motivo para sair da ordem, vento por porto, calado por berço, anuências e chuva sobre a operação.~~ Concluído, com base na norma de Santos de 2021; falta conferir a de 2026 (NAP SUPOP.OPR.021.2026).
3. ~~C: paradas, produtividade mínima, mudança de berço, plano de berços, práticos e rebocadores.~~ Concluído.

Pedido seguinte de Cauê (F5), em duas partes:

1. ~~Histórico em grade, com status, horários e filtros de várias opções.~~ Concluída.
2. ~~Relatório entre datas por mensageria (RabbitMQ), com aviso no sino do cabeçalho e download.~~ Concluída e ligada em produção.

~~F7, entrar com o Google.~~ Concluída e ligada em produção (`docs/publicacao.md`, seção 7).

Depois, Cauê pediu a importação de navios (F8). ~~Santos e Paranaguá.~~ Concluída e ligada em produção.

Histórico real de 2026, pedido de Cauê: ~~importação de janeiro a julho, com aviso das datas sem dados~~. Concluída; agosto em diante depende de o governo publicar.

Menu da conta, pedido de Cauê: ~~alterar imagem, configurações, privacidade, excluir a conta e sair~~. Concluído.

Aprovados por Cauê a partir das reclamações do setor sobre esses sistemas:

1. ~~F9: simulador de atrasos, em `/plano/simulacao`.~~ Concluído. É um `GET`, para que o visitante e o perfil de consulta possam usar.
2. ~~F10: alertas no sino (conflito de berço, calado, mudança na chegada).~~ Concluída.
3. ~~F11: monitoramento, com página de status, Grafana e Prometheus.~~ Concluída.

Ao concluir uma etapa ou mudar uma decisão, atualize este arquivo no mesmo commit.
