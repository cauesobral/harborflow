# API do HarborFlow

Back-end do HarborFlow em FastAPI e MongoDB, usado pelo site de [`frontend/`](../frontend/README.md).

## Rodar com Docker

Na raiz do repositório:

```bash
docker compose up --build
```

Isso cria as coleções, cadastra os portos e os berços oficiais deles e sobe a API e o site.

- Site: http://localhost:8080
- Saúde: http://localhost:8000/api/v1/saude
- Documentação interativa: http://localhost:8000/docs
- E-mails enviados: http://localhost:8025
- Painel do RabbitMQ: http://localhost:15672, com `harborflow` no usuário e na senha
- Gráficos do Grafana, que são [opcionais](#monitoramento): http://localhost:3000

Para entrar, crie o primeiro administrador:

```bash
docker compose exec api python -m scripts.criar_admin admin
```

Para ligar também a demonstração, que abre sem senha e só para consulta:

```bash
docker compose exec api python -m scripts.criar_visitante
```

## Desenvolver

Requer [uv](https://docs.astral.sh/uv/) e Docker. Na raiz, suba só o banco, o Mailpit e o RabbitMQ e entre na pasta:

```bash
docker compose up -d banco correio fila
cd backend
cp .env.example .env
uv sync
uv run python -m scripts.importar_json
uv run python -m scripts.importar_historico   # opcional: navios de janeiro a julho de 2026
uv run uvicorn app.main:app --reload
```

O `.env.example` já liga o cadastro e a recuperação de senha, com as chaves de teste do Google. Os e-mails não são entregues: aparecem em http://localhost:8025, no Mailpit.

Para gerar os relatórios, deixe um consumidor rodando em outro terminal. Pode haver vários:

```bash
uv run python -m app.consumidor
```

Verificações, as mesmas do CI:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy                          # confere os tipos
uv run pytest                  # precisa do banco no ar; sem o RabbitMQ, pula os testes da fila
uv run pytest tests/dominio    # só as regras, sem banco
uv run pytest --cov            # com a cobertura de testes
```

Os testes usam o banco `harborflow_teste`, separado do banco de desenvolvimento.

## Banco

`app/colecoes.py` define a validação e os índices das coleções, no papel que o Flyway teria em um banco relacional. O script de importação aplica essas regras e pode rodar de novo sem duplicar dados nem desfazer mudanças. Para recomeçar do zero, use `docker compose down -v`.

Para explorar os dados com o `mongosh`:

```bash
docker compose exec banco mongosh harborflow
```

```js
// fila de Santos, por ordem de chegada
db.escalas.find({ porto_id: "santos", situacao: "NA_FILA" }).sort({ chegou_em: 1 })

// navios na fila por porto, o equivalente a um GROUP BY
db.escalas.aggregate([
  { $match: { situacao: "NA_FILA" } },
  { $group: { _id: "$porto_id", navios: { $sum: 1 } } },
])
```

Coordenadas, profundidades e nível médio do mar de cada porto estão em `scripts/portos_iniciais.py`, com as fontes. Servem para demonstração, não para navegação.

## Acesso

| Rota em `/api/v1` | O que faz | Quem pode |
| --- | --- | --- |
| `POST /sessao` | Entrar | Todos |
| `POST /sessao/google` | Entrar com a conta do Google | Todos |
| `POST /sessao/visitante` | Abrir a demonstração | Todos |
| `GET /contas/opcoes` | Saber se há cadastro, recuperação de senha, reCAPTCHA e entrada com o Google | Todos |
| `POST /contas`, `POST /contas/confirmacao` | Pedir o link por e-mail e criar uma conta só para consulta | Todos |
| `POST /contas/recuperacao`, `POST /contas/nova-senha` | Pedir o link por e-mail e trocar a senha | Todos |
| `POST /contas/nova-senha/conferencia` | Saber se o link ainda vale, sem gastá-lo | Todos |
| `GET /sessao`, `DELETE /sessao` | Ver quem está conectado, sair | Conectados |
| `PATCH /conta`, `PUT /conta/senha` | Mudar o próprio nome e a senha | Conectados, menos o visitante |
| `POST /conta/email`, `POST /conta/email/confirmacao` | Pedir o link que troca o próprio e-mail e confirmar a troca | Conectados, menos o visitante |
| `GET`, `PUT`, `DELETE /conta/foto` | Ver, enviar e remover a própria foto | Conectados, menos o visitante |
| `POST /conta/exclusao` | Excluir a própria conta | Conectados, menos o visitante |
| `GET`, `POST /usuarios`, `PATCH /usuarios/{id}` | Gerenciar usuários | Administrador |
| `GET /acessos` | Consultar entradas, falhas e saídas | Administrador |

- A senha é guardada em Argon2, e a sessão é um JWT de 8 horas em cookie `HttpOnly`, `Secure` e `SameSite=Strict`.
- Cada requisição recarrega o usuário. Desativar alguém ou trocar sua senha encerra as sessões na hora. Sair também invalida o token daquele aparelho, mesmo que alguém o tenha copiado.
- Cinco falhas em 15 minutos, para o mesmo nome e IP, bloqueiam novas tentativas. Trinta falhas do mesmo IP, em quaisquer nomes, também.
- O visitante vê todos os portos, mas toda rota que altera um porto responde `403` para ele. Ele pode pedir relatórios, até 3 por visita e 30 por dia no total, e só vê os da própria visita. As visitas não são registradas, porque a rota é pública e permitiria encher o banco. Para fechar a demonstração, desative o usuário `visitante`.
- Quem se cadastra pelo site recebe o perfil `CONSULTA`: vê todos os portos e não altera nada, até um administrador trocar o perfil para operador e escolher o porto.
- Com as chaves do reCAPTCHA configuradas, o login, o cadastro e o pedido de recuperação exigem a caixa "Não sou um robô". Se o Google estiver fora do ar, o login continua, protegido pelo limite de falhas, e os outros dois respondem `503`. Sem as chaves ou sem o SMTP, o cadastro e a recuperação ficam desligados.
- O link de recuperação vale por 1 hora e uma única vez, e o banco guarda só o hash do código. São no máximo três e-mails por hora para cada conta. A resposta é a mesma quando o e-mail não tem conta.
- O cadastro pede só o e-mail. A conta nasce quando a pessoa abre o link, que vale por 24 horas, e escolhe o nome e a senha. A senha não é pedida antes porque quem usasse o e-mail de outra pessoa já entraria na conta que ela confirmasse. Se o e-mail já tiver conta, a resposta é a mesma, e o aviso vai só para a caixa de entrada.
- Trocar o e-mail segue a mesma regra: ele só muda quando a pessoa abre o link, já conectada à conta que o pediu. Assim, quem recebe um link sem ter pedido não entrega o próprio e-mail à conta de outra pessoa. São até três links por hora para cada conta e para cada endereço.
- O e-mail das contas anteriores a essa regra e o informado por um administrador não foram confirmados. Por isso, recuperar uma conta que já tinha senha a desliga do Google: quem tivesse posto o e-mail de outra pessoa continuaria entrando na conta dela. Para ligar de novo, basta informar a senha nova uma vez.
- Com `GOOGLE_CLIENTE_ID`, o login mostra o botão do Google. A API confere a assinatura do token com as chaves públicas do Google e reconhece a pessoa pelo identificador da conta, não pelo e-mail. A primeira entrada cria uma conta `CONSULTA` sem senha.
- Se o e-mail do Google já tiver conta no HarborFlow, `POST /sessao/google` responde `409` e pede a senha dela uma vez. Como nem todo e-mail foi confirmado, ligar as duas sem a senha deixaria entrar na conta quem tivesse posto o e-mail de outra pessoa.
- Trocar o próprio e-mail ou a senha e excluir a conta exigem a senha atual, com o mesmo limite de falhas do login. Quem só entra com o Google confirma a exclusão com o nome de usuário e, para trocar o e-mail, antes cria uma senha pela recuperação.
- A exclusão apaga a conta, a foto, os relatórios e os pedidos de recuperação. O único administrador ativo não pode se excluir.
- A foto fica no MongoDB, na coleção `fotos`. O site a reduz a 256 × 256 (cerca de 20 KB), e a API só aceita JPEG de até 100 KB.
- Os acessos são apagados após 90 dias. O nome digitado em uma tentativa não é gravado, porque pode ser uma senha no campo errado; fica só um código (HMAC) que permite contar as falhas.
- `JWT_SEGREDO` assina as sessões. O valor do `compose.yaml` e do `.env.example` é público e serve apenas para desenvolvimento: na Vercel, a API não abre com ele.
- Toda resposta sai com `Cache-Control: no-store` e uma política de segurança (CSP) que não deixa executar nada. A do site fica em `vercel.json`, e os testes no navegador falham se ela bloquear algo.
- `tests/test_seguranca.py` tenta os ataques mais comuns da lista da OWASP e confere que toda rota nova exige login.

Na página `/docs`, basta executar `POST /sessao` (com as chaves de teste do Google, qualquer texto serve em `recaptcha`): o navegador guarda o cookie e o envia nas outras rotas.

## Operação

As rotas ficam em `/api/v1/portos/{porto_id}`. O operador só acessa o próprio porto; o administrador, todos. O visitante só consulta.

| Rota | O que faz |
| --- | --- |
| `GET /painel` | Clima, maré, navios esperados, fila, berços e próxima atracação sugerida ou, sem ela, o que impede os navios e qual está mais perto de atracar |
| `GET /plano` | Previsão de quem ocupa cada berço e quando, e por que algum navio ficou sem berço |
| `GET /plano/simulacao?escala_id=&atraso_h=` | O que muda se um navio atrasar, sem gravar nada; com `estadia_h` e `demurrage_por_dia`, estima o custo |
| `GET /alertas` | Conflitos de berço, calados acima do limite e mudanças na chegada das próximas 48 horas |
| `GET /fila?politica=` | Prévia da fila com outra política |
| `GET`, `POST /escalas`, `PATCH /escalas/{id}` | Consultar, incluir, alterar e cancelar navios que ainda não atracaram |
| `POST /importacao` | Buscar os navios esperados, na fila e atracados que o porto publica, no máximo uma vez por hora |
| `POST /atracacoes` | Atracar; responde `409` se o berço estiver ocupado, se faltar uma anuência, se o vento ou a maré impedirem ou se o navio passar à frente de outro sem motivo |
| `POST /escalas/{id}/eventos` | Registrar chegada, perda da vez, início, parada, retomada e fim da operação ou saída, com a hora em que aconteceu |
| `PATCH /escalas/{id}/eventos/{evento}` | Corrigir um horário, com o motivo |
| `POST /escalas/{id}/mudanca-de-berco` | Levar o navio atracado a outro berço |
| `GET /historico` | Navios que já chegaram, com filtros por situação, navio, carga, berço e período da chegada; cada filtro aceita vários valores |
| `GET /historico/opcoes` | Navios e berços que podem ser escolhidos nos filtros, e as datas com dados completos |
| `POST /relatorios` | Pedir uma planilha com os navios que chegaram no período; responde `202` e gera depois |
| `GET /bercos` | Berços e quem está em cada um |
| `POST /bercos`, `PATCH` e `DELETE /bercos/{id}` | Gerenciar berços (administrador) |
| `PATCH /configuracao` | Limites de alerta e política padrão (administrador) |

`GET /api/v1/portos` lista os portos que o usuário pode acessar.

A fila segue o tipo de atracação (imediata, preferencial, prioritária e sequencial) e, dentro dele, a ordem de chegada. Um navio pode passar à frente de outro que também poderia usar o berço, mas o motivo é obrigatório e fica no diário. Antes de atracar, o navio precisa das anuências dos seis órgãos do Porto sem Papel.

Cada berço pode ter uma produtividade mínima por carga (a prancha). A API informa até quando a operação precisa terminar para cumpri-la e avisa quando ela fica abaixo. As paradas por chuva, vento ou infraestrutura do porto adiam o prazo; as outras, não.

O plano de berços dá a cada navio, na ordem da fila, o berço que o atende mais cedo, com o tempo estimado de operação e 2 horas entre um navio e outro. Ele não prevê vento, chuva nem maré.

A simulação de atraso compara duas reações. Na primeira, cada navio espera no berço e na ordem em que já estava. Na segunda, a API procura até cinco mudanças de ordem ou de berço, só entre os navios prejudicados, e descarta as que façam qualquer outro sair mais tarde do que na primeira. É uma busca local: a cada passo, fica a mudança que mais reduz o custo e, depois, as horas de atraso. Não garante o ótimo, mas a sugestão mexe em poucos navios.

Os alertas são calculados a cada consulta, sem coleção nem tarefa agendada: somem quando o problema deixa de existir. Para que mais de cem navios importados não virem mais de cem avisos, cada regra tem um corte:

- **conflito de berço:** o plano prevê mais de 2 horas de espera para um navio que chega em até 48 horas. Só o primeiro de cada berço;
- **calado:** nenhum berço que serve à carga e ao comprimento aceita o calado, ou a maré prevista para a hora da chegada não dá a folga sob a quilha. Quem já está na fila e só espera a maré subir não gera alerta. A maré só é conhecida para as próximas 24 horas; depois disso, o canal não é avaliado;
- **chegada:** a previsão mudou 3 horas ou mais nas últimas 24 horas, ou o porto informa uma data diferente da que o operador escolheu. O alerta diz quantos outros navios a mudança atrasa.

O navegador guarda quais alertas a pessoa já viu, porque os visitantes da demonstração usam a mesma conta.

A demurrage segue as [definições da BIMCO](https://www.trans-lex.org/803720/): o que passa da estadia combinada custa o valor por dia do contrato, em proporção. O prazo e o valor vêm de quem simula, porque dependem do contrato. A conta usa horas corridas da chegada à saída e deixa de fora os porta-contêineres, que fazem linha regular.

O número de rebocadores sugerido segue a tabela de Paranaguá por arqueação bruta, usada como referência nos outros portos.

Os horários seguem as etapas que a ANTAQ mede: chegada, atracação, início e fim da operação e desatracação. A API recusa horário no futuro ou fora de ordem, e cada registro ou correção fica no diário da escala, com quem fez e quando.

Cada navio da fila traz os berços livres que o aceitam, e a maré traz o maior calado que passa agora. Assim, quem consome a API não precisa repetir as regras de atracação.

Atracar é uma única escrita: o filtro só aceita a escala que ainda está na fila, e o índice único em `atracacao.berco_id` recusa um segundo navio no mesmo berço. Por isso não é preciso transação, mesmo com pedidos simultâneos.

## Relatórios

Gerar a planilha de um ano pode demorar, então quem pede não espera. A API grava o pedido, publica o id dele no RabbitMQ e responde na hora. Um consumidor recebe a mensagem, lê os navios um a um, monta o `.xlsx` e o guarda no MongoDB. O site mostra o aviso no sino.

| Rota em `/api/v1` | O que faz |
| --- | --- |
| `GET /relatorios` | Relatórios de quem está conectado, dos últimos 7 dias |
| `GET /relatorios/{id}/arquivo` | Baixar a planilha |
| `POST /relatorios/vistos` | Tirar da contagem do sino |
| `POST /relatorios/processar` | Consumir a fila dentro da API; só tem efeito na Vercel |

- **Balanceamento.** Vários consumidores escutam a mesma fila, e o RabbitMQ entrega cada pedido a um que esteja livre (`prefetch` de 1). O `compose.yaml` sobe dois; para ter mais, `docker compose up -d --scale consumidor=4`.
- **Falhas.** A mensagem só é confirmada depois que a planilha está gravada. Se o consumidor cair, o RabbitMQ a entrega a outro. Depois de três tentativas, o relatório é marcado como falho.
- **Memória.** As escalas são lidas e escritas uma por vez. Em um teste com 20 mil navios, cada planilha levou menos de 4 segundos.

Para quem vem do Java: o `pika` faz o papel do cliente do RabbitMQ, e `app/consumidor.py`, o de um `@RabbitListener`.

## Clima e maré

A previsão vem da [Open-Meteo](https://open-meteo.com/), sem chave, com as coordenadas de cada porto. A coleção `previsoes` guarda um documento por porto e hora e serve de cache por 1 hora. As horas passadas são mantidas, como base para análises futuras.

- O vento bloqueia a atracação a partir do limite de cada porto. A chuva não impede atracar, mas para a operação de granel sólido. A maré bloqueia quando a folga sob a quilha fica abaixo de 10% do calado.
- Se a consulta falhar, a API usa a última previsão por até 6 horas e só tenta de novo depois de 5 minutos. Sem previsão, o painel traz `clima` ou `mare` nulo e o risco aparece como `NAO_AVALIADO`, sem impedir a atracação.
- O plano gratuito é para uso não comercial e tem limite diário por IP. Em servidores com IP compartilhado, o limite pode já ter sido gasto por outros.
- Os dados são da Open-Meteo, sob licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), e não servem para navegação.

## Navios publicados pelos portos

Em Santos e em Paranaguá, os navios esperados, fundeados e atracados vêm das listas que as autoridades portuárias publicam: [Santos, em quatro páginas](https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/navios-esperados-carga/) e [Paranaguá](https://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo). São páginas HTML, porque não há API oficial. O sistema só atende portos que publicam essa lista completa.

- **Quando.** O site chama `POST /importacao` ao ser aberto, e a API consulta o porto no máximo uma vez por hora. Entram quem está no porto e as chegadas dos próximos 7 dias.
- **Navio e viagem.** A coleção `navios` guarda os dados de cada navio pelo número IMO. Se ele já existe, só entram os dados da viagem: carga, calado e previsão de chegada.
- **Dado faltando.** Santos não informa a capacidade nem a hora em que cada navio atracou, e Paranaguá nem sempre informa o calado. O que falta fica vazio e aparece como "Não informado"; nada é inventado. Um navio na fila sem capacidade ou medidas não pode ser atracado pelo sistema até alguém completá-lo. O valor fica guardado para as próximas viagens.
- **Conflito.** O que o operador alterou prevalece, e a tela mostra o que o porto informa de diferente. A importação só leva o navio adiante (fila, berço e saída) e não desfaz o que o operador registrou.
- **Falha.** Se a página sair do ar ou mudar de formato, ficam os últimos navios, com a hora deles, e a API tenta de novo depois de 10 minutos.
- **Berços.** São os oficiais de cada porto, em `scripts/bercos_oficiais.py`, com a fonte. Quem ocupa um berço sem carga a operar, como uma draga, aparece nele, mas não entra na fila nem no histórico.
- **Saída.** Santos não publica a hora da saída. Quando o navio deixa a lista de atracados, a passagem é concluída com a saída não informada.
- **Contêineres em Santos.** O porto informa o peso, que nas listas consultadas é quase sempre múltiplo de 18 toneladas. A API divide por 18 para estimar as unidades, e `volume_estimado` avisa quem a consome. O tempo de operação também é uma estimativa, pelo tipo e pela quantidade da carga.

## Histórico de 2026

As listas dos portos só mostram o presente. As passagens de janeiro a julho de 2026 vêm de dados abertos do governo federal, já cruzados em [`scripts/historico/2026.csv`](scripts/historico/2026.csv):

| Fonte | O que traz | Até quando |
| --- | --- | --- |
| [Porto sem Papel](https://dados.transportes.gov.br/dataset/estadia-embarcacao), do Ministério de Portos e Aeroportos, sob licença CC-BY | Navio, IMO, chegada, atracação, saída, origem e destino | Julho de 2026 |
| [Estatístico Aquaviário](https://aquarela.antaq.gov.br), da ANTAQ | Carga, quantidade, berço e horas da operação | Fevereiro de 2026 |

```bash
uv run python -m scripts.importar_historico             # importa ou atualiza, sem duplicar
uv run python -m scripts.importar_historico --remover   # desfaz
```

- **Só o que foi publicado.** De março a julho, a carga e o berço aparecem como "Não informado". De agosto até o começo do acompanhamento diário, não há dados. O Histórico e a planilha avisam.
- **Paranaguá sem a hora da chegada.** Nas passagens desse porto, o Porto sem Papel repete a hora da atracação no lugar da chegada. A chegada e a espera aparecem como "Não informado" e ficam fora das médias, e o navio entra no período pela data em que atracou.
- **Julho é parcial.** O Porto sem Papel só lista quem já atracou, então faltam navios que chegaram no fim do mês e ainda esperavam. As datas completas vão até 30 de junho.
- **Só passado.** Esses navios entram como passagens concluídas. Não aparecem na fila, nos alertas nem no plano, e quem o sistema já acompanhava não é duplicado.
- **Novos dados.** Quando saírem, baixe os arquivos e siga `scripts/montar_historico.py`, que refaz o CSV.

## Monitoramento

São três perguntas, cada uma com a sua ferramenta:

| Pergunta | Onde | Funciona em produção |
| --- | --- | --- |
| Está no ar agora? | Página `/status` do site, aberta a todos | Sim |
| Alguém é avisado se cair? | [`vigia.yml`](../.github/workflows/vigia.yml), no GitHub Actions | Sim |
| Como se comportou ao longo do tempo? | Prometheus e Grafana, no Docker | [Opcional](../docs/publicacao.md#9-monitoramento) |

Para ver os gráficos, na raiz do repositório:

```bash
docker compose --profile monitoramento up --build -d
```

- Grafana, com o painel pronto: http://localhost:3000, sem senha
- Prometheus, com as regras de alerta: http://localhost:9090/alerts

| Rota em `/api/v1` | O que faz | Quem pode |
| --- | --- | --- |
| `GET /saude` | `503` se a API não alcançar o banco | Todos |
| `GET /situacao` | Estado do banco, da previsão, dos navios anunciados e dos relatórios | Todos |
| `GET /metricas` | Métricas no formato do Prometheus | Quem tem o `METRICAS_TOKEN` |

- **Situação.** A API confere cada parte no máximo uma vez por minuto, porque a rota é pública. Só o banco derruba o sistema inteiro; sem os outros, o porto continua operando, com limitações. A resposta não traz mensagens de erro nem endereços.
- **Métricas do sistema.** Navios, berços, relatórios e acessos são contados no banco a cada coleta. Por isso valem em qualquer instância da API, e só há totais, sem nomes.
- **Métricas das requisições.** Duração e resultado de cada rota ficam na memória do processo. Na Vercel, a API roda em várias instâncias que aparecem e somem, e cada coleta veria só uma delas. Lá, essas métricas não são publicadas, para não mostrar números errados.
- **Rótulos.** A rota é gravada como `/portos/{porto_id}/painel`, não com o endereço real. Cada valor diferente cria uma série no Prometheus, e os endereços trazem ids.

Para quem vem do Spring: `/situacao` faz o papel do `/actuator/health`, `/metricas`, o do `/actuator/prometheus`, e o `prometheus_client`, o do Micrometer. O Prometheus busca as métricas de tempos em tempos e guarda o histórico; o Grafana só desenha o que ele guardou.

As configurações ficam em [`monitoramento/`](../monitoramento). O painel do Grafana é lido de `monitoramento/grafana/paineis/harborflow.json`: para mudá-lo, entre com `harborflow` nos dois campos, edite, exporte o JSON e grave no arquivo.

## Camadas

| Pasta | Responsabilidade | Em Spring |
| --- | --- | --- |
| `app/rotas/` | Receber HTTP e devolver o status | `@RestController` |
| `app/esquemas/` | Validar a entrada e definir a saída | DTO |
| `app/servicos/` | Orquestrar o caso de uso | `@Service` |
| `app/dominio/` | Regras de atracação e risco, sem banco nem HTTP | Classes de domínio |
| `app/repositorios/` | Ler e gravar no MongoDB | `@Repository` |
| `app/integracoes/` | Consultar serviços externos | Cliente HTTP |

`app/dependencias.py` monta os serviços para as rotas, o papel do contêiner do Spring, e `app/rotas/erros.py` traduz os erros de negócio em status HTTP, como um `@ControllerAdvice`.
