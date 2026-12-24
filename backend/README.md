# API do SIGA

Back-end do SIGA em FastAPI e MongoDB. Está em construção: por enquanto há a rota de saúde e as regras de atracação, ainda sem rotas que as usem. O aplicativo completo ainda é o de desktop, em `Siga/`.

## Rodar com Docker

Na raiz do repositório:

```bash
docker compose up --build
```

- Saúde: http://localhost:8000/api/v1/saude
- Documentação interativa: http://localhost:8000/docs

## Desenvolver

Requer [uv](https://docs.astral.sh/uv/) e Docker. Na raiz, suba só o banco e entre na pasta:

```bash
docker compose up -d banco
cd backend
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload
```

Verificações, as mesmas do CI:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest                  # precisa do banco no ar
uv run pytest tests/dominio    # só as regras, sem banco
```

Os testes usam o banco `siga_teste`, separado do banco de desenvolvimento.

## Camadas

| Pasta | Responsabilidade | Em Spring |
| --- | --- | --- |
| `app/rotas/` | Receber HTTP e devolver o status | `@RestController` |
| `app/esquemas/` | Validar a entrada e definir a saída | DTO |
| `app/servicos/` | Orquestrar o caso de uso | `@Service` |
| `app/dominio/` | Regras de atracação e risco, sem banco nem HTTP | Classes de domínio |
| `app/repositorios/` | Ler e gravar no MongoDB | `@Repository` |
| `app/integracoes/` | Consultar serviços externos | Cliente HTTP |

`servicos`, `repositorios` e `integracoes` serão criadas nas próximas etapas.
