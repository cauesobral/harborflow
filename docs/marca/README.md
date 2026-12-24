# Marca do HarborFlow

## Arquivos

| Arquivo | Uso |
|---|---|
| `logo-original.png` | Imagem de origem, com fundo creme. Não editar. |
| `logo-tema-claro.svg` | Logo completa em fundo claro. |
| `logo-tema-escuro.svg` | Logo completa em fundo escuro. |
| `simbolo-tema-claro.svg` | Só a âncora, em fundo claro. |
| `simbolo-tema-escuro.svg` | Só a âncora, em fundo escuro. |
| `favicon.svg` | Ícone da aba; muda de cor com o tema do navegador. |
| `favicon.ico` | Ícone da aba em 16, 32 e 48 px, para navegadores sem suporte a SVG. |
| `apple-touch-icon.png` | Atalho na tela inicial, 180 px. |

Os SVG foram vetorizados a partir da imagem original e têm fundo transparente. No tema escuro, o marrom vira creme, porque sumiria no fundo.

## Cores

Valores medidos na imagem original (mediana de cada área).

| Cor | Hex | RGB |
|---|---|---|
| Marrom | `#4B240F` | 75, 36, 15 |
| Laranja | `#CA581D` | 202, 88, 29 |
| Creme | `#FDF7EB` | 253, 247, 235 |

O laranja sobre branco, creme ou marrom fica abaixo do contraste de 4,5:1 exigido pela WCAG AA para texto comum. Nessas combinações, use-o em títulos grandes, ícones e detalhes.

## No front-end

Copie os ícones para `public/` e declare no HTML:

```html
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
```

As cores como variáveis CSS:

```css
:root {
  --cor-marrom: #4b240f;
  --cor-laranja: #ca581d;
  --cor-creme: #fdf7eb;
}
```
