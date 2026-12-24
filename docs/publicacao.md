# Publicação

O site e a API ficam em um só projeto da [Vercel](https://vercel.com/docs/services), no mesmo endereço, e o banco fica no MongoDB Atlas. Tudo cabe nos planos gratuitos. O `vercel.json` define os dois serviços: `/api/` vai para a API, e o resto, para o site.

Cada push na `main` gera uma publicação, que só vai ao ar depois que o GitHub Actions passa. Outros branches não são publicados.

## 1. Banco no Atlas

1. Crie um cluster gratuito em São Paulo, se a região aparecer como gratuita. Em outra região, troque também `regions` no `vercel.json`, para a API ficar perto do banco.
2. Em **Database Access**, crie um usuário com senha gerada. Em **Specific Privileges**, dê `readWrite` e `dbAdmin` no banco `harborflow`. O segundo é necessário para atualizar a validação das coleções.
3. Em **Network Access**, libere `0.0.0.0/0`. A Vercel [não tem IP fixo](https://www.mongodb.com/docs/atlas/reference/partner-integrations/vercel/), então a proteção é a senha do usuário do banco.
4. Em **Connect > Drivers**, copie o endereço `mongodb+srv://...` e troque `<db_password>` pela senha.

## 2. Dados iniciais e administrador

Crie `backend/.env.producao`, que o Git ignora:

```bash
MONGODB_URI=mongodb+srv://...
MONGODB_BANCO=harborflow
JWT_SEGREDO=...
```

Gere o segredo com o comando abaixo. Não reaproveite o de desenvolvimento, que é público.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Na pasta `backend/`:

```bash
uv run --env-file .env.producao python -m scripts.importar_json
uv run --env-file .env.producao python -m scripts.criar_admin admin
```

Os dois comandos também servem para aplicar mudanças de `app/colecoes.py` e criar outros administradores.

Para ligar a demonstração sem senha, só para consulta:

```bash
uv run --env-file .env.producao python -m scripts.criar_visitante
```

Rode este comando depois que a versão com o perfil de visitante estiver no ar.

## 3. Projeto na Vercel

1. Em [vercel.com/new](https://vercel.com/new), importe o repositório.
2. Deixe **Root Directory** na raiz, porque é lá que está o `vercel.json`. Não preencha comandos de build.
3. Em **Environment Variables**, cole as três variáveis do `.env.producao`, só para **Production**. Faça isso antes de publicar: a primeira publicação já vai para produção.
4. Publique e abra `/api/v1/saude`. A resposta esperada é `{"api":"ok","banco":"ok"}`.

## 4. Publicar só depois do CI

Em **Settings > Build and Deployment > Deployment Checks**, escolha **Add Checks > GitHub** e selecione `Verificar API` e `Verificar site`. Eles aparecem depois de rodarem ao menos uma vez na `main`. A partir da publicação seguinte, a Vercel [espera os dois](https://vercel.com/docs/deployment-checks) antes de trocar a versão no ar.

## Testar a configuração localmente

Com o banco do Docker no ar e as variáveis do `backend/.env.example` definidas no terminal, na raiz:

```bash
npx vercel dev --local
```

## Limites

- O Atlas [pausa o cluster gratuito](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/) após 30 dias sem conexões. Para voltar, use **Resume** no painel.
- A Open-Meteo limita as consultas por IP, e o da Vercel é compartilhado. Se o limite acabar, o painel mostra o clima como não avaliado e continua funcionando.
