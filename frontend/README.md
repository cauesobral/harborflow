# Site do HarborFlow

Front-end em React e TypeScript, que consome a API de [`backend/`](../backend/README.md).

## Desenvolver

Requer Node.js 22.22 ou mais novo e a API no ar em `http://localhost:8000`.

```bash
npm ci
npm run dev       # http://localhost:5173
```

O Vite encaminha `/api` para a API. Para usar outro endereço, defina `API_URL`.

Verificações, as mesmas do CI:

```bash
npm run verificar # lint e formatação, com o Biome
npm test          # componentes, com uma API falsa
npm test -- --coverage # com a cobertura de testes
npm run build     # tipos e versão de produção
npm run test:navegador # fluxo completo, com o Playwright
```

O teste no navegador sobe o site e a API com um banco próprio e previsão do tempo falsa. Ele precisa do MongoDB no ar e do uv; na primeira vez, rode `npx playwright install chromium`. Também confere a acessibilidade de cada tela, com o axe, e se ela cabe em 360 px.

`npm run formatar` corrige o que o Biome sabe corrigir.

## Tipos da API

`src/api/tipos.gerados.ts` sai do contrato OpenAPI da API. Depois de mudar um esquema em `backend/`, rode `npm run tipos` (precisa do uv) e corrija o que deixar de compilar. O CI recusa tipos desatualizados.

## Pastas

| Pasta                  | O que tem                                       |
| ---------------------- | ----------------------------------------------- |
| `src/app/`             | Rotas, layout, porto atual e provedores         |
| `src/api/`             | Cliente HTTP e tipos gerados                    |
| `src/funcionalidades/` | Uma pasta por tela, com suas consultas e testes |
| `src/componentes/`     | Botão, campos, janelas e avisos                 |
| `src/idiomas/`         | Um arquivo de textos por idioma e o seletor     |
| `src/estilos/`         | Cores e fontes da marca                         |

- O estado do servidor fica no React Query. Toda consulta de um porto começa pela chave `['porto', portoId]`, e uma operação recarrega todas de uma vez.
- As regras de atracação ficam na API. O site só mostra o que ela informa em `bloqueios`, `bercos_livres` e `cabe_no_porto`.
- Só há tema claro. O laranja da marca não tem contraste para texto comum: use-o em marcações e detalhes.

## Idiomas

Nenhum texto fica escrito direto na tela. Ele entra nos cinco arquivos de `src/idiomas/`, um por idioma (`pt-BR`, `en`, `es`, `zh-CN` e `ar`), e é lido com `t('painel.titulo')`, ou com `<Trans>` se tiver negrito ou link. O TypeScript recusa uma chave que não existe, e um teste recusa um texto que falte em algum idioma.

- Chame `t` dentro de funções e componentes. Em uma constante do módulo, o texto ficaria preso ao primeiro idioma.
- O árabe se lê da direita para a esquerda. Use as classes que acompanham a direção (`ms-2`, `ps-2`, `start-0`, `text-start`, `border-s`), e não `ml-2`, `pl-2`, `left-0`, `text-left` ou `border-l`.
- O árabe tem seis formas de plural (`_zero`, `_one`, `_two`, `_few`, `_many` e `_other`).
- Datas e números usam `formatoAtual()`, nunca `'pt-BR'` fixo.
- As mensagens de erro da API são traduzidas nela, em `backend/app/mensagens/`.
