# API do HarborFlow

Back-end do HarborFlow em FastAPI e MongoDB. Está em construção: já tem login, usuários, fila, berços, atracação e histórico. Falta o clima e a maré, por isso o risco de todos os navios aparece como `NAO_AVALIADO`. O aplicativo completo ainda é o de desktop, em `desktop/`.

## Rodar com Docker

Na raiz do repositório:

```bash
docker compose up --build
```

Isso cria as coleções, importa os portos, navios e berços do app de desktop e sobe a API.

- Saúde: http://localhost:8000/api/v1/saude
- Documentação interativa: http://localhost:8000/docs

Para entrar, crie o primeiro administrador:

```bash
docker compose exec api python -m scripts.criar_admin admin
```

## Desenvolver

Requer [uv](https://docs.astral.sh/uv/) e Docker. Na raiz, suba só o banco e entre na pasta:

```bash
docker compose up -d banco
cd backend
cp .env.example .env
uv sync
uv run python -m scripts.importar_json
uv run uvicorn app.main:app --reload
```

Verificações, as mesmas do CI:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest                  # precisa do banco no ar
uv run pytest tests/dominio    # só as regras, sem banco
```

Os testes usam o banco `harborflow_teste`, separado do banco de desenvolvimento.

## Banco

`app/colecoes.py` define a validação e os índices das seis coleções, no papel que o Flyway teria em um banco relacional. O script de importação aplica essas regras e pode rodar de novo sem duplicar dados nem desfazer mudanças. Para recomeçar do zero, use `docker compose down -v`.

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
| `GET /sessao`, `DELETE /sessao` | Ver quem está conectado, sair | Conectados |
| `GET`, `POST /usuarios`, `PATCH /usuarios/{id}` | Gerenciar usuários | Administrador |
| `GET /acessos` | Consultar entradas, falhas e saídas | Administrador |

- A senha é guardada em Argon2, e a sessão é um JWT de 8 horas em cookie `HttpOnly`, `Secure` e `SameSite=Strict`.
- Cada requisição recarrega o usuário. Desativar alguém ou trocar sua senha encerra as sessões na hora.
- Cinco falhas em 15 minutos, para o mesmo nome e IP, bloqueiam novas tentativas.
- Os acessos são apagados após 90 dias. O nome digitado em uma tentativa não é gravado, porque pode ser uma senha no campo errado; fica só um código (HMAC) que permite contar as falhas.
- `JWT_SEGREDO` assina as sessões. O valor do `compose.yaml` e do `.env.example` é público e serve apenas para desenvolvimento.

Na página `/docs`, basta executar `POST /sessao`: o navegador guarda o cookie e o envia nas outras rotas.

## Operação

As rotas ficam em `/api/v1/portos/{porto_id}`. O operador só acessa o próprio porto; o administrador, todos.

| Rota | O que faz |
| --- | --- |
| `GET /painel` | Fila, berços e próxima atracação sugerida |
| `GET /fila?politica=` | Prévia da fila com outra política |
| `GET`, `POST /escalas`, `PATCH /escalas/{id}` | Consultar, incluir, alterar e cancelar navios na fila |
| `POST /atracacoes` | Atracar; responde `409` se o berço já estiver ocupado |
| `POST /atracacoes/{escala_id}/liberacao` | Liberar um berço |
| `POST /turnos` | Avançar o turno, liberando todos os berços do porto |
| `GET /historico` | Operações concluídas |
| `GET /bercos` | Berços e quem está em cada um |
| `POST /bercos`, `PATCH` e `DELETE /bercos/{id}` | Gerenciar berços (administrador) |
| `PATCH /configuracao` | Limites de alerta e política padrão (administrador) |

`GET /api/v1/portos` lista os portos que o usuário pode acessar.

Atracar é uma única escrita: o filtro só aceita a escala que ainda está na fila, e o índice único em `atracacao.berco_id` recusa um segundo navio no mesmo berço. Por isso não é preciso transação, mesmo com pedidos simultâneos.

## Camadas

| Pasta | Responsabilidade | Em Spring |
| --- | --- | --- |
| `app/rotas/` | Receber HTTP e devolver o status | `@RestController` |
| `app/esquemas/` | Validar a entrada e definir a saída | DTO |
| `app/servicos/` | Orquestrar o caso de uso | `@Service` |
| `app/dominio/` | Regras de atracação e risco, sem banco nem HTTP | Classes de domínio |
| `app/repositorios/` | Ler e gravar no MongoDB | `@Repository` |
| `app/integracoes/` | Consultar serviços externos | Cliente HTTP |

`integracoes` será criada na etapa de clima e maré. `app/dependencias.py` monta os serviços para as rotas, o papel do contêiner do Spring, e `app/rotas/erros.py` traduz os erros de negócio em status HTTP, como um `@ControllerAdvice`.
