<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/marca/logo-tema-escuro.svg">
    <img src="docs/marca/logo-tema-claro.svg" alt="HarborFlow" width="420">
  </picture>
</h1>

**Sistema Inteligente de Gestão de Atracações de Navios**

[![Quality Gate](https://sonarcloud.io/api/project_badges/measure?project=cauesobral_harborflow&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=cauesobral_harborflow)
[![Cobertura de testes](https://sonarcloud.io/api/project_badges/measure?project=cauesobral_harborflow&metric=coverage)](https://sonarcloud.io/summary/new_code?id=cauesobral_harborflow)

**[Abrir a demonstração](https://harborflow-seven.vercel.app)**: clique em **Ver demonstração** na tela de login, sem cadastro nem senha.

Atividade apresentada no componente curricular **Programação Orientada a Objetos**.

## 👥 Autores

- Cauê Sobral 
  (Email: cauesobral@unisantos.br)
- Gabriel Gonçalves 
  (Email: gabrielgoncalves@unisantos.br)
- João Otavio 
  (Email: joaocunha@unisantos.br)

---

## 📌 Sobre o projeto

O HarborFlow apoia o operador portuário na decisão de **qual navio atracar, em qual berço e quando**. Nasceu como aplicação desktop em Python (Tkinter) e ganhou uma versão web, com site em React, API em FastAPI e banco MongoDB.

> Projeto aplicável apenas a portos que mantêm um itinerário oficial de chegada de navios.

![Painel do site: corte do cais com os navios atracados em escala de calado, a próxima atracação sugerida, as condições do porto e a fila](docs/painel.png)

Ele cruza:

- a **fila de navios** (calado, tamanho, tipo e volume de carga);
- os **berços** disponíveis (capacidade, tipos de carga aceitos, status);
- os **eventos de risco** em tempo real: **clima** (vento e chuva) e **maré** (altura do nível do mar), obtidos da API [Open-Meteo](https://open-meteo.com/);
- a **política de atracação** escolhida pelo operador.

Cada operação de atracação e liberação fica registrada em um histórico persistente.

## 🌐 Versão web

No ar em **https://harborflow-seven.vercel.app**. O visitante vê os portos de Santos e Paranaguá, com clima e maré atuais, e só não altera nada.

As regras seguem as dos portos brasileiros:

- cada passo do navio, da chegada à saída, é registrado com a hora real, e as correções ficam em um diário;
- a fila respeita o tipo de atracação e a ordem de chegada, e sair da ordem exige um motivo;
- o navio só atraca com as anuências dos seis órgãos, calado compatível e vento dentro do limite do porto;
- a operação tem paradas, produtividade mínima e mudança de berço;
- o plano de berços prevê quem ocupa cada berço nos próximos dias;
- o simulador de atrasos mostra quais navios um atraso arrasta, sugere outra ordem ou outro berço e estima a demurrage, sem alterar nada. O visitante também pode usá-lo;
- o sino avisa com até 48 horas de antecedência de conflito de berço, calado acima do limite e mudança na previsão de chegada;
- o histórico tem filtros combinados e gera planilhas por período, processadas em uma fila do RabbitMQ.

Para rodar na sua máquina e operar o porto, basta o Docker. Na raiz do repositório:

```bash
docker compose up --build -d
docker compose exec api python -m scripts.criar_admin admin   # escolha a senha
```

Abra http://localhost:8080 e entre como `admin`. Os portos de Santos e Paranaguá já vêm com berços de demonstração. Os navios são lidos das listas públicas dos portos quando o site abre. Os e-mails de recuperação de senha não são entregues: aparecem em http://localhost:8025.

Para ver também os gráficos do Grafana, em http://localhost:3000, sem senha:

```bash
docker compose --profile monitoramento up -d
```

![Painel do Grafana: situação de cada parte, navios na fila e berços ocupados por porto, idade da lista de navios e acessos](docs/monitoramento.png)

| Parte | Tecnologias | Detalhes |
|---|---|---|
| Site | React, TypeScript, Vite, React Query, Tailwind | [`frontend/`](frontend/README.md) |
| API | Python, FastAPI, Pydantic, PyMongo | [`backend/`](backend/README.md) |
| Banco | MongoDB | [Modelo e consultas](backend/README.md#banco) |
| Mensageria | RabbitMQ, com vários consumidores | [Relatórios](backend/README.md#relatórios) |
| Monitoramento | Prometheus, Grafana e GitHub Actions | [Painel e página de status](backend/README.md#monitoramento) |
| Testes | pytest, Vitest, Playwright, axe | GitHub Actions |
| Qualidade | Ruff, Biome, SonarQube Cloud | [Painel do projeto](https://sonarcloud.io/project/overview?id=cauesobral_harborflow) |
| Publicação | Vercel e MongoDB Atlas, nos planos gratuitos | [`docs/publicacao.md`](docs/publicacao.md) |

As seções abaixo descrevem o app desktop.

## ✨ Funcionalidades

- **Login por operador e porto**: cada usuário está vinculado a um porto e só acessa os dados dele.
- **Suporte a 4 portos**: Santos, Rio de Janeiro, Paranaguá e Suape, cada um com seu próprio arquivo de dados.
- **Painel geral** com navios na fila, berços livres, alertas ativos e a **próxima atracação sugerida**.
- **Três políticas de atracação**, trocáveis em tempo de execução:
  - *Por ordem de chegada*: mantém a fila como está.
  - *Por prioridade de carga*: petróleo → granel → contêineres.
  - *Por maré*: prioriza navios que cabem com segurança na janela de maré atual.
- **Avaliação de risco**: o status de cada navio aparece como *Normal*, *Atenção* ou *Risco Alto*, com bloqueio automático quando o clima ou a folga sob a quilha não permitem a atracação.
- **CRUD de navios e berços** com validação dos campos.
- **Histórico de operações** (atracações e liberações) com data e hora.
- **Configurações**: limites de vento, chuva e maré mínima, política padrão e notificações.

## 🧱 Conceitos de POO aplicados

| Conceito | Onde aparece |
|---|---|
| **Abstração** | `EventoDeRisco` e `PoliticaDeAtracacao` são classes abstratas (`ABC`) com métodos `@abstractmethod`. |
| **Herança** | `CondicaoClimatica` e `JanelaDeMare` herdam de `EventoDeRisco`; `PorOrdemDeChegada`, `PorPrioridadeDeCarga` e `PorMare` herdam de `PoliticaDeAtracacao`; `App` herda de `tk.Tk`. |
| **Polimorfismo** | `bloqueia_atracacao()` e `descricao()` têm comportamentos diferentes para clima e maré; `chave_de_ordenacao()` muda conforme a política. |
| **Encapsulamento** | Atributos privados/protegidos (`__tipo`, `_status`, `_navio_atual`) acessados por getters e setters com validação. |
| **Composição** | `Navio` contém uma `Carga`; `Historico` contém vários `RegistroOperacional`; `App` contém `Historico` e `GerenciadorDeAtracacao`. |
| **Agregação** | `Berco` referencia o `Navio` atracado; `App` mantém a fila de navios, os berços e os eventos. |
| **Enumerações** | `StatusOperacional` (LIVRE, OCUPADO, MANUTENCAO) e `NivelDeImpacto` (BAIXO a CRITICO). |
| **Padrão Strategy** | As políticas de atracação são estratégias intercambiáveis usadas pela mesma interface. |

## 🗺️ Diagrama de classes

![Diagrama de classes do HarborFlow](docs/diagrama_classes.jpg)

### Principais classes

| Classe | Responsabilidade |
|---|---|
| `App` | Interface gráfica (Tkinter): login, telas, navegação e configurações. |
| `GerenciadorDeAtracacao` | Executa atracações, liberações e o avanço de turno, e calcula o status de risco de cada navio. |
| `Navio` / `Carga` | Dados do navio (calado, tamanho, capacidade) e da carga transportada. |
| `Berco` | Recebe navios compatíveis em tipo de carga e tamanho; controla o status operacional. |
| `PoliticaDeAtracacao` | Ordena a fila e encontra a próxima atracação possível. |
| `EventoDeRisco` | Base dos eventos que podem bloquear uma atracação. |
| `CondicaoClimatica` | Classifica vento e chuva em níveis de impacto. |
| `JanelaDeMare` | Calcula a profundidade disponível e a folga sob a quilha. |
| `ApiClima` / `ApiMare` | Consultam a Open-Meteo com cache e novas tentativas automáticas. |
| `Historico` / `RegistroOperacional` | Registram e persistem as operações em JSON. |
| `Repositorio` | Carrega e salva navios e berços de cada porto em JSON. |

## 📁 Estrutura do projeto

```
.
├── desktop/                 # Aplicativo em Tkinter
│   ├── main.py              # Interface gráfica (App) e ponto de entrada
│   ├── Usuarios.py          # Cadastro de usuários e hash de senhas
│   ├── Navio.py, Berco.py…  # Uma classe por arquivo
│   ├── configuracoes.json   # Preferências do operador
│   ├── historico.json       # Atracações e liberações
│   ├── info.json            # Porto de Santos
│   ├── info_rio.json        # Porto do Rio de Janeiro
│   ├── info_paranagua.json  # Porto de Paranaguá
│   ├── info_suape.json      # Porto de Suape
│   └── tests/
├── backend/                 # API em FastAPI e MongoDB
├── frontend/                # Site em React e TypeScript
├── docs/                    # Diagrama de classes, marca e publicação
├── monitoramento/           # Configuração do Prometheus e painel do Grafana
├── compose.yaml             # Site, API e MongoDB
└── vercel.json              # Publicação do site e da API
```

## ⚙️ Requisitos

- Python **3.10+**
- Tkinter (já vem com a maioria das instalações do Python)
- Bibliotecas externas:

```bash
pip install requests-cache retry-requests
```

## ▶️ Como executar

Na primeira vez, crie os usuários de demonstração. As senhas são aleatórias e aparecem uma única vez no terminal:

```bash
cd desktop
python Usuarios.py demo
```

Para criar um usuário ou trocar uma senha:

```bash
python Usuarios.py definir operador --porto "Porto de Santos"
```

Depois, abra o sistema:

```bash
python main.py
```

> O `usuarios.json` guarda apenas o hash das senhas (scrypt com salt) e está no `.gitignore`. Não o envie para o repositório.

1. Na tela de login, informe **operador**, **senha** e o **porto** vinculado ao usuário.
2. No **Painel geral**, confira a próxima atracação sugerida e clique em **Atracar**.
3. Use **Avançar turno** para liberar os berços ocupados.
4. Em **Política de Atracação**, compare a prévia da fila de cada política antes de confirmar.

> Os dados de clima e maré dependem de conexão com a internet. Sem conexão, o sistema continua funcionando, mas sem os eventos de risco.


---

Projeto acadêmico desenvolvido para o componente **Programação Orientada a Objetos**.
