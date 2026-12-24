# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Responda em português. Código, commits e documentação do projeto também são em português.

## Contexto

O SIGA Porto ajuda o operador portuário a decidir qual navio atracar, em qual berço e quando. Nasceu como trabalho acadêmico de POO e está sendo transformado em projeto de portfólio para vagas em start-ups. Qualidade de código, arquitetura clara e uma demo fácil de abrir importam mais que quantidade de funcionalidades.

O repositório tem duas partes:

- **`Siga/`**: o app desktop em Python + Tkinter, com dados em JSON. É o único completo hoje e fica até a versão web cobrir tudo.
- **`backend/`**: a nova API em FastAPI + MongoDB, em construção. Ela chega com o [PR #3](https://github.com/cauesobral/siga/pull/3), junto com `compose.yaml` e o CI, e nele só tem a base e a rota de saúde. Se a pasta não existir na sua branch, o PR #3 ainda não foi incorporado: não crie outra base em paralelo.

O front web ainda não existe.

## Comandos

### API (`backend/`)

Requer [uv](https://docs.astral.sh/uv/) e Docker. Detalhes em `backend/README.md`.

```bash
# API e MongoDB, a partir da raiz; documentação em http://localhost:8000/docs
docker compose up --build

# desenvolvimento: só o banco no Docker
docker compose up -d banco
cd backend
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload

# verificações, as mesmas do CI
uv run ruff check .
uv run ruff format --check .
uv run pytest                        # precisa do banco no ar
uv run pytest tests/test_saude.py    # um arquivo; use -k para um teste
```

### App desktop (`Siga/`)

Python 3.10+ com Tkinter. Não há `requirements.txt`, linter nem build para ele. A partir da raiz:

```bash
pip install requests-cache retry-requests

# abrir o app
python Siga/model/main.py

# todos os testes (não precisam de internet nem de tela)
python -m unittest discover -s Siga/tests

# uma classe ou um teste
python -m unittest discover -s Siga/tests -k TestGerenciador
python -m unittest discover -s Siga/tests -k test_prioridade_de_carga
```

O README mostra `main.py` na raiz, mas ele fica em `Siga/model/`.

#### Login local

`Siga/model/usuarios.json` não é versionado, e sem ele ninguém entra no app. A geração desse arquivo, com senhas em hash scrypt, vem com `Siga/model/Usuarios.py`, do [PR #1](https://github.com/cauesobral/siga/pull/1):

```bash
python Siga/model/Usuarios.py demo   # cria usuários de demonstração e mostra as senhas uma vez
```

Se `Usuarios.py` não existir na sua branch, o PR #1 ainda não foi incorporado: não crie outra solução de login em paralelo.

## Arquitetura do app desktop

Tudo fica em `Siga/model/`, apesar do nome da pasta. Os módulos se importam sem pacote (`from Navio import Navio`), o que só funciona com essa pasta no `sys.path`; os testes a inserem manualmente.

- **`main.py`** concentra a classe `App` (Tkinter) com telas, login, configurações e estado da sessão (`fila`, `bercos`, `eventos`). Também guarda regra de negócio que terá de sair daí na refatoração, principalmente `_aplicar_cfg_eventos`.
- **Domínio**, sem dependência de Tkinter: `Navio`, `Carga`, `Berco`, `EventoDeRisco` (base de `CondicaoClimatica` e `JanelaDeMare`), `PoliticaDeAtracacao` (Strategy com três políticas) e `GerenciadorDeAtracacao`. É a parte reaproveitável na API. A exceção é `JanelaDeMare`, que importa `ApiMare`.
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
- Usar o app altera JSONs versionados (`info*.json`, `historico.json`, `configuracoes.json`), e rodar o código altera `.pyc` versionados em `__pycache__/`. Confira o `git status` e não inclua essas mudanças em commits sem querer.

## Arquitetura da API

Desenho aprovado; só `rotas/` e `esquemas/` nascem com o PR #3. As outras pastas entram com o primeiro código que as usa.

`rotas/` (HTTP) → `servicos/` (caso de uso) → `dominio/` (regras puras, sem banco nem HTTP), `repositorios/` (MongoDB) e `integracoes/` (Open-Meteo). `esquemas/` valida entrada e saída com Pydantic. O serviço busca os dados, entrega ao domínio para decidir e grava pelo repositório.

- PyMongo **síncrono**, com rotas `def` comuns. Consultas escritas à mão, sem ODM como o Beanie: aprender MongoDB é um dos objetivos. Não use Motor, que foi descontinuado.
- Cauê vem de Spring e Struts e nunca usou NoSQL: ao explicar, compare com eles.
- Classe abstrata só quando há mais de uma implementação. No domínio novo, atributos no lugar de getters e setters.
- Rotas sob `/api/v1`.

### Dados no MongoDB

Coleções: `portos`, `bercos`, `escalas`, `usuarios` (credenciais e perfil), `acessos` (histórico de logins, apagado após 90 dias) e `previsoes`.

- A **escala** é a passagem de um navio por um porto e embute navio, carga e atracação. Sua `situacao` vai de `NA_FILA` a `ATRACADA` e `CONCLUIDA`, ou termina em `CANCELADA`. Escalas concluídas são o histórico de operações.
- Um índice único parcial em `atracacao.berco_id`, válido para `situacao: "ATRACADA"`, garante um navio por berço sem transação. A ocupação é calculada a partir das escalas ativas; nunca a grave também no berço.

### Acesso

O operador só acessa o próprio porto; o administrador acessa todos e gerencia os cadastros. Senhas em Argon2 (`pwdlib`) e JWT em cookie `HttpOnly`. Cada requisição recarrega o usuário do banco.

## Decisões

### Decidido

- Back-end em FastAPI, em camadas, com MongoDB (Atlas gratuito em produção) e PyMongo.
- pytest, Ruff e GitHub Actions no back-end; os testes de `Siga/` continuam em `unittest`.
- JWT + Argon2 para autenticação.
- Front-end separado do back-end, em React + TypeScript.
- Docker para desenvolvimento local.
- Custo zero: sem AWS; deploy no máximo na Vercel.
- Facilitar o uso futuro de IA (Pandas, NumPy, Scikit-learn, PyTorch, LangChain/LlamaIndex, OpenAI API).

Java/Spring, MySQL e PostgreSQL (com Neon, SQLAlchemy e Alembic) foram descartados. Não os proponha de novo.

### Proposto, ainda sem confirmação

Pergunte antes de adotar: IA só depois que API e banco estiverem prontos, com PyTorch fora da Vercel.

### Etapas

Um PR pequeno por etapa, com testes:

1. Base: `backend/`, Docker Compose, CI e rota de saúde (PR #3).
2. Domínio: migrar políticas, regras de risco e seus testes, sem Tkinter nem banco.
3. Banco: coleções, índices, validação e importação dos JSON atuais.
4. Acesso: login, perfis e histórico de acessos.
5. Operação: escalas, berços, atracação e histórico.
6. Clima e maré: previsão por porto, com cache no banco.
7. Deploy: Atlas e Vercel.

O front em React entra depois da etapa 5, em proposta própria.

Ao concluir uma etapa ou mudar uma decisão, atualize este arquivo no mesmo PR.
