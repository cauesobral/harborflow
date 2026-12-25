# App desktop do HarborFlow

A primeira versão do HarborFlow, em Python e Tkinter, com os dados em arquivos JSON. Foi apresentada no componente curricular **Programação Orientada a Objetos** e continua aqui como registro da origem do projeto. A versão atual é o [sistema web](../README.md).

## Autores

- Cauê Sobral (cauesobral@unisantos.br)
- Gabriel Gonçalves (gabrielgoncalves@unisantos.br)
- João Otavio (joaocunha@unisantos.br)

## Telas da primeira versão

Na época, o projeto se chamava SIGA.

| Login | Painel geral |
|---|---|
| ![Tela de login do SIGA, com os campos de usuário e senha](../docs/desktop/login.png) | ![Painel geral, com navios na fila, berços livres, alertas ativos e a fila de atracação por nível de risco](../docs/desktop/painel.png) |

| Política de atracação | Configurações |
|---|---|
| ![Escolha entre as políticas por maré, por prioridade de carga e por ordem de chegada, com a prévia da fila](../docs/desktop/politica.png) | ![Configurações dos limites de maré, vento e chuva e da política padrão](../docs/desktop/configuracoes.png) |

## Funcionalidades

- **Login por operador e porto**: cada usuário está vinculado a um porto e só acessa os dados dele.
- **Quatro portos**: Santos, Rio de Janeiro, Paranaguá e Suape, cada um com seu próprio arquivo de dados. A versão web atende só Santos e Paranaguá.
- **Painel geral** com navios na fila, berços livres, alertas ativos e a **próxima atracação sugerida**.
- **Três políticas de atracação**, trocáveis em tempo de execução:
  - *Por ordem de chegada*: mantém a fila como está.
  - *Por prioridade de carga*: petróleo → granel → contêineres.
  - *Por maré*: prioriza navios que cabem com segurança na janela de maré atual.
- **Avaliação de risco**: o status de cada navio aparece como *Normal*, *Atenção* ou *Risco Alto*, com bloqueio automático quando o clima ou a folga sob a quilha não permitem a atracação.
- **CRUD de navios e berços** com validação dos campos.
- **Histórico de operações** (atracações e liberações) com data e hora.
- **Configurações**: limites de vento, chuva e maré mínima, política padrão e notificações.

## Como executar

Requer Python 3.10 ou mais novo, com Tkinter, que já vem na maioria das instalações. Na raiz do repositório:

```bash
pip install requests-cache retry-requests
```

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

Para rodar os testes, que não precisam de internet nem de tela, volte à raiz:

```bash
python -m unittest discover -s desktop/tests
```

## Conceitos de POO aplicados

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

## Diagrama de classes

![Diagrama de classes do HarborFlow](../docs/diagrama_classes.jpg)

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

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `main.py` | Interface gráfica (`App`) e ponto de entrada |
| `Usuarios.py` | Cadastro de usuários e hash de senhas |
| `Navio.py`, `Berco.py` e outros | As demais classes |
| `info.json`, `info_rio.json`, `info_paranagua.json`, `info_suape.json` | Navios e berços de cada porto |
| `configuracoes.json` | Preferências do operador |
| `historico.json` | Atracações e liberações |
| `tests/` | Testes automatizados |
