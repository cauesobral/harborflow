<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/marca/logo-tema-escuro.svg">
    <img src="docs/marca/logo-tema-claro.svg" alt="HarborFlow" width="420">
  </picture>
</h1>

**Sistema web que ajuda o operador portuário a decidir qual navio atracar, em qual berço e quando.**

[![API](https://github.com/cauesobral/harborflow/actions/workflows/backend.yml/badge.svg?branch=main)](https://github.com/cauesobral/harborflow/actions/workflows/backend.yml)
[![Site](https://github.com/cauesobral/harborflow/actions/workflows/frontend.yml/badge.svg?branch=main)](https://github.com/cauesobral/harborflow/actions/workflows/frontend.yml)
[![Quality Gate](https://sonarcloud.io/api/project_badges/measure?project=cauesobral_harborflow&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=cauesobral_harborflow)
[![Cobertura de testes](https://sonarcloud.io/api/project_badges/measure?project=cauesobral_harborflow&metric=coverage)](https://sonarcloud.io/summary/new_code?id=cauesobral_harborflow)

**[Abrir a demonstração](https://harborflow-seven.vercel.app)**: clique em **Ver demonstração** na tela de login. Não pede cadastro nem senha.

![Plano de berços do Porto de Santos: navios atracados e previsão dos próximos em cada berço, a partir de 25 de dezembro](docs/plano.png)

O HarborFlow reúne os navios esperados, na fila e atracados que os portos de Santos e Paranaguá publicam, a previsão de clima e maré e as regras de atracação. Com isso, sugere a próxima atracação, prevê a ocupação dos berços e mostra o efeito de um atraso antes que ele aconteça.

> Projeto aplicável apenas a portos que mantêm um itinerário oficial de chegada de navios.

Os navios das imagens são reais, lidos das listas do Porto de Santos em 25 de dezembro de 2026. O que o porto não publica aparece como "não informado", e o que o sistema calcula, como "estimado".

## O que ele faz

![Painel do Porto de Santos: berços com os navios atracados, maré, vento e chuva](docs/painel.png)

- **Sugere a próxima atracação** pelo tipo de atracação e pela ordem de chegada. Passar um navio à frente de outro exige um motivo, que fica registrado.
- **Impede atracações inseguras ou irregulares**: vento acima do limite do porto, pouca água sob a quilha, berço incompatível ou falta de uma das seis anuências.
- **Importa os navios esperados, fundeados e atracados** das listas públicas dos portos, sem desfazer o que o operador registrou.
- **Registra cada etapa com a hora real**, da chegada à saída, com paradas, mudança de berço e produtividade. As correções ficam em um diário que não pode ser editado.
- **Prevê a ocupação dos berços** nos próximos dias.
- **Simula atrasos**: mostra quais navios são afetados, sugere outra ordem ou outro berço e estima a demurrage, o custo de passar do tempo contratado.
- **Avisa com até 48 horas de antecedência** sobre conflito de berço, calado acima do limite e mudança na previsão de chegada.
- **Guarda o histórico real de 2026**, com 4.560 passagens de navios entre janeiro e julho, tiradas de dados abertos do governo federal.
- **Gera planilhas do histórico** em segundo plano e avisa quando ficam prontas.
- **Controla o acesso por perfil**: administrador, operador de um porto, consulta e visitante. Dá para entrar com senha ou com o Google.
- **Funciona em português, inglês, espanhol, chinês e árabe**, com a troca pela bandeira no canto superior direito ou no fim da tela de login.

![Simulador: um atraso de 24 horas no RI GUAN FENG atrasaria outros três navios; com o plano ajustado, nenhum outro navio atrasa](docs/simulador.png)

Em árabe, a página inteira se inverte, para ser lida da direita para a esquerda:

![Painel do Porto de Santos em árabe, com o menu e os berços da direita para a esquerda](docs/painel-em-arabe.png)

## Arquitetura

```mermaid
flowchart LR
    site["Site<br/>React + TypeScript"] -->|HTTP| api["API<br/>FastAPI"]
    api --> banco[("MongoDB")]
    api -->|pede relatório| fila[["RabbitMQ"]]
    fila --> consumidor["Consumidores<br/>geram as planilhas"]
    consumidor --> banco
    api --> meteo["Open-Meteo<br/>clima e maré"]
    api --> portos["Santos e Paranaguá<br/>navios e berços"]
    prometheus["Prometheus"] -->|coleta métricas| api
    grafana["Grafana"] --> prometheus
```

A API é dividida em camadas: as rotas recebem o HTTP, os serviços conduzem cada operação, o domínio decide e os repositórios gravam. As regras portuárias ficam no domínio, sem depender do banco nem da web, e por isso são testadas sozinhas.

| Parte | Tecnologias | Detalhes |
|---|---|---|
| Site | React, TypeScript, Vite, React Query, Tailwind | [`frontend/`](frontend/README.md) |
| API | Python, FastAPI, Pydantic, PyMongo | [`backend/`](backend/README.md) |
| Banco | MongoDB | [Modelo e consultas](backend/README.md#banco) |
| Mensageria | RabbitMQ | [Relatórios](backend/README.md#relatórios) |
| Segurança | JWT em cookie `HttpOnly`, Argon2, reCAPTCHA, entrada com o Google | [Acesso](backend/README.md#acesso) |
| Monitoramento | Prometheus, Grafana, [página de status](https://harborflow-seven.vercel.app/status) | [Monitoramento](backend/README.md#monitoramento) |
| Testes | pytest, Vitest, Playwright, axe | Rodam no GitHub Actions a cada push |
| Qualidade | Ruff, mypy, Biome, SonarQube Cloud | [Análise do projeto](https://sonarcloud.io/project/overview?id=cauesobral_harborflow) |
| Publicação | Docker, Vercel e MongoDB Atlas | [`docs/publicacao.md`](docs/publicacao.md) |

## Decisões técnicas

- **Um navio por berço, sem transação.** Um índice único parcial no MongoDB recusa o segundo navio, mesmo com dois pedidos simultâneos. A escrita também confere a situação atual do navio, em vez de ler antes e gravar depois.
- **Relatórios por mensageria.** A API grava o pedido, publica só o id e responde na hora. A mensagem só é confirmada depois que a planilha está gravada; se um consumidor cair, outro assume.
- **Falha externa não derruba o sistema.** Sem a Open-Meteo, a API usa a última previsão, de até 6 horas atrás. Depois disso, o risco aparece como "não avaliado", nunca como "normal".
- **Sugestão que mexe em poucos navios.** O simulador faz uma busca local, com até cinco mudanças, e nenhuma pode fazer outro navio sair mais tarde do que sairia sem o ajuste. Não garante o melhor plano possível, mas recalcular tudo trocava até 15 navios de berço.
- **Regras só na API.** O site mostra o que ela decide, e os tipos em TypeScript são gerados do contrato OpenAPI. O CI recusa tipos desatualizados.
- **Custo zero.** Site, API, banco e fila usam planos gratuitos. Como a Vercel não mantém um consumidor ligado, em produção a própria API processa a fila de relatórios.

## Como executar

Só precisa do Docker. Na raiz do repositório:

```bash
docker compose up --build -d
docker compose exec api python -m scripts.criar_admin admin   # escolha a senha
```

Abra http://localhost:8080 e entre como `admin`. Os dois portos já vêm com os berços oficiais, e os navios são lidos das listas públicas quando o site abre.

| Endereço | O que é |
|---|---|
| http://localhost:8080 | Site |
| http://localhost:8000/docs | Documentação interativa da API |
| http://localhost:8025 | E-mails enviados pelo sistema, que não saem da sua máquina |
| http://localhost:15672 | Painel do RabbitMQ, com `harborflow` no usuário e na senha |

Para ver também os gráficos do Grafana, em http://localhost:3000, sem senha:

```bash
docker compose --profile monitoramento up -d
```

![Painel do Grafana: situação de cada parte do sistema, navios na fila e berços ocupados por porto, idade da lista de navios e acessos](docs/monitoramento.png)

Para desenvolver e rodar os testes, veja os guias da [API](backend/README.md#desenvolver) e do [site](frontend/README.md#desenvolver).

## Estrutura

```
.
├── backend/          # API em FastAPI
├── frontend/         # Site em React e TypeScript
├── monitoramento/    # Configuração do Prometheus e painel do Grafana
├── docs/             # Publicação, marca e imagens
├── desktop/          # Primeira versão, em Tkinter
├── compose.yaml      # Ambiente completo no Docker
└── vercel.json       # Publicação do site e da API
```

## Limitações

- A profundidade dos canais é aproximada, e a previsão de maré é um modelo. O sistema não serve para navegação.
- Santos e Paranaguá não oferecem uma API oficial, então os navios são lidos das páginas públicas. Se uma página mudar de formato, ficam os últimos navios importados até o leitor ser ajustado.
- As listas não trazem todos os dados. Santos, por exemplo, não publica a hora em que cada navio atracou ou saiu. Um navio na fila sem capacidade ou medidas só pode ser atracado pelo sistema depois que o operador as preenche.
- Nos outros idiomas, a planilha do histórico, o e-mail de recuperação de senha e os textos publicados pelos portos continuam em português.

## Melhorias futuras

Duas ideias com inteligência artificial, que não fazem parte desta versão:

- **Prever quanto tempo cada navio ficará no berço**, com um modelo do Scikit-learn treinado fora do site. Ele aprenderia com operações passadas, a partir de dados como tipo de carga, quantidade e porto. A ANTAQ publica dados de atracações que podem servir para o treino, mas isso ainda precisa ser conferido.
- **Assistente de conversa**, para responder a perguntas como "quais navios chegam amanhã?" com os dados do sistema. Usaria um modelo de linguagem externo, que normalmente cobra por uso.

## Origem

O HarborFlow nasceu como um [app desktop em Tkinter](desktop/README.md), feito por Cauê Sobral, Gabriel Gonçalves e João Otavio para o componente curricular Programação Orientada a Objetos. A versão web foi desenvolvida depois, por [Cauê Sobral](https://github.com/cauesobral).

Clima e maré: [Open-Meteo](https://open-meteo.com/), sob licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Licença

O código está sob a [licença MIT](LICENSE). Os dados públicos do governo federal, dos portos e da Open-Meteo seguem as condições de cada fonte.
