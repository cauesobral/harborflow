# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Responda em português. Código, commits e documentação do projeto também são em português.

## Contexto

O SIGA Porto ajuda o operador portuário a decidir qual navio atracar, em qual berço e quando. Nasceu como trabalho acadêmico de POO e está sendo transformado em projeto de portfólio para vagas em start-ups. Qualidade de código, arquitetura clara e uma demo fácil de abrir importam mais que quantidade de funcionalidades.

**Hoje** o repositório tem só o app desktop em Python + Tkinter, com dados em JSON. **Nada da stack planejada (abaixo) existe ainda**: não presuma API, banco, Docker, front web ou CI sem conferir.

## Comandos

Python 3.10+ com Tkinter. Não há `requirements.txt`, linter nem build configurados. A partir da raiz:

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

### Login local

`Siga/model/usuarios.json` não é versionado, e sem ele ninguém entra no app. A geração desse arquivo, com senhas em hash scrypt, vem com `Siga/model/Usuarios.py`, do [PR #1](https://github.com/cauesobral/siga/pull/1):

```bash
python Siga/model/Usuarios.py demo   # cria usuários de demonstração e mostra as senhas uma vez
```

Se `Usuarios.py` não existir na sua branch, o PR #1 ainda não foi incorporado: não crie outra solução de login em paralelo.

## Arquitetura atual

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

## Direção planejada

### Decidido

- Back-end em FastAPI, com arquitetura em camadas.
- PostgreSQL hospedado no Neon, com SQLAlchemy e migrações em Alembic.
- Front-end separado do back-end, em React + TypeScript.
- Docker.
- Custo zero: sem AWS; deploy no máximo na Vercel.
- Facilitar o uso futuro de IA (Pandas, NumPy, Scikit-learn, PyTorch, LangChain/LlamaIndex, OpenAI API).

Java/Spring e MySQL foram descartados. Não os proponha de novo.

### Proposto, ainda sem confirmação

Pergunte antes de adotar:

- pytest e Ruff (os testes atuais usam `unittest`).
- GitHub Actions para CI.
- JWT + Argon2 para autenticação na API.
- IA só depois que API e banco estiverem prontos, com PyTorch fora da Vercel.

### Pendências

1. Refatorar em camadas com FastAPI.
2. Separar front-end e back-end.
3. Criar no PostgreSQL a tabela de acessos do usuário. Falta definir se ela guarda credenciais e perfis, histórico de logins ou ambos: pergunte antes de modelar.
4. Implementar controle de acesso.

Ao concluir uma etapa ou mudar uma decisão, atualize este arquivo no mesmo PR.
