# API do HarborFlow

Back-end do HarborFlow em FastAPI e MongoDB. Está em construção: por enquanto há a rota de saúde, as regras de atracação e o banco com os dados iniciais, ainda sem rotas que os usem. O aplicativo completo ainda é o de desktop, em `desktop/`.

## Rodar com Docker

Na raiz do repositório:

```bash
docker compose up --build
```

Isso cria as coleções, importa os portos, navios e berços do app de desktop e sobe a API.

- Saúde: http://localhost:8000/api/v1/saude
- Documentação interativa: http://localhost:8000/docs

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
