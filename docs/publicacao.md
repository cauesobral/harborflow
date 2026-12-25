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

Para o cadastro pelo site, o reCAPTCHA e a recuperação de senha, veja a seção 5.

## 3. Projeto na Vercel

1. Em [vercel.com/new](https://vercel.com/new), importe o repositório.
2. Deixe **Root Directory** na raiz, porque é lá que está o `vercel.json`. Não preencha comandos de build.
3. Em **Environment Variables**, cole as três variáveis do `.env.producao`, só para **Production**. Faça isso antes de publicar: a primeira publicação já vai para produção.
4. Publique e abra `/api/v1/saude`. A resposta esperada é `{"api":"ok","banco":"ok"}`.

## 4. Publicar só depois do CI

Em **Settings > Build and Deployment > Deployment Checks**, escolha **Add Checks > GitHub** e selecione `Verificar API` e `Verificar site`. Eles aparecem depois de rodarem ao menos uma vez na `main`. A partir da publicação seguinte, a Vercel [espera os dois](https://vercel.com/docs/deployment-checks) antes de trocar a versão no ar.

## 5. Cadastro, reCAPTCHA e recuperação de senha

Enquanto as variáveis abaixo não existirem, o login funciona sem a verificação, e **Criar nova conta** e **Esqueci a senha** não aparecem.

1. **Atualize o banco primeiro.** Na pasta `backend/`, com a versão nova do código, rode de novo `uv run --env-file .env.producao python -m scripts.importar_json`. Ele cria as coleções `recuperacoes` e `cadastros` e aceita o e-mail e o perfil de consulta, sem mexer nos dados. Sem isso, o banco recusa o cadastro.
2. **reCAPTCHA.** Em [google.com/recaptcha/admin/create](https://www.google.com/recaptcha/admin/create), crie uma chave **v2**, do tipo caixa **Não sou um robô**, com o domínio do site, sem `https://`. Pelo console do Google Cloud, a chave secreta fica em [**Integration > Use legacy key**](https://docs.cloud.google.com/recaptcha/docs/reconcile-legacy-terminology). São 10 mil verificações grátis por mês. Sem conta de cobrança, passar disso não gera custo: o Google [aprova todos](https://docs.cloud.google.com/recaptcha/docs/verify) até o mês virar.
3. **E-mail.** Crie uma conta do Gmail só para o projeto, ligue a verificação em duas etapas e gere uma [senha de app](https://support.google.com/accounts/answer/185833). Qualquer servidor SMTP com TLS direto, em geral na porta 465, também serve.
4. **Variáveis**, na Vercel, só para **Production**. Depois, publique de novo, porque elas só valem nas próximas publicações:

| Variável | Valor |
|---|---|
| `RECAPTCHA_CHAVE_DO_SITE` | Chave do site, que é pública |
| `RECAPTCHA_CHAVE_SECRETA` | Chave secreta |
| `SITE_URL` | `https://harborflow-seven.vercel.app` |
| `SMTP_SERVIDOR` | `smtp.gmail.com` |
| `SMTP_USUARIO` | Endereço do Gmail do projeto |
| `SMTP_SENHA` | Senha de app |

O cadastro e a recuperação de senha precisam de todas: os dois enviam um link por e-mail. Só com as duas do reCAPTCHA, o login passa a exigir a caixa.

As contas criadas antes não têm e-mail. Informe-o em **Administração > Usuários**, a começar pela sua, para poder recuperar a senha.

## 6. Relatórios com RabbitMQ

Enquanto `RABBITMQ_URL` não existir, o botão **Gerar relatório** não aparece, e o sino mostra só os alertas do porto.

1. **Atualize o banco primeiro.** Na pasta `backend/`, com a versão nova do código, rode `uv run --env-file .env.producao python -m scripts.importar_json`. Ele cria a coleção `relatorios`, que apaga cada planilha depois de 7 dias, e o índice do Histórico.
2. **RabbitMQ.** Em [customer.cloudamqp.com](https://customer.cloudamqp.com/), crie uma instância no plano gratuito **Little Lemur**, que não pede cartão, em uma região perto de São Paulo. Escolha RabbitMQ, não LavinMQ.
3. **Variável.** Na página da instância, copie a **URL**, que começa com `amqps://` e contém a senha. Na Vercel, crie `RABBITMQ_URL` com ela, só para **Production**, e publique de novo.

Na Vercel não há um consumidor sempre ligado. Depois de cada pedido, o site chama `POST /relatorios/processar`, e a API consome a fila até esvaziar. Os consumidores que ficam ligados e dividem o trabalho rodam no Docker.

O plano gratuito aceita [20 conexões e 1 milhão de mensagens por mês](https://cloudamqp.com/pricing). A instância é apagada depois de dois meses sem uso, com aviso por e-mail.

## 7. Entrar com o Google

Enquanto `GOOGLE_CLIENTE_ID` não existir, o botão **Continuar com o Google** não aparece.

1. **Atualize o banco primeiro.** Na pasta `backend/`, com a versão nova do código, rode `uv run --env-file .env.producao python -m scripts.importar_json`. Ele aceita contas sem senha e cria o índice que impede duas contas para a mesma pessoa. Sem isso, o banco recusa quem entra pela primeira vez.
2. **Aplicativo.** Em [console.cloud.google.com/auth](https://console.cloud.google.com/auth/overview), escolha ou crie um projeto e clique em **Get started**. Informe o nome `HarborFlow`, seu e-mail e o público **External**.
3. **ID do cliente.** Em [**Clients**](https://console.cloud.google.com/auth/clients), crie um cliente do tipo **Web application**. Em **Authorized redirect URIs**, inclua `https://harborflow-seven.vercel.app/login` e, para desenvolvimento, `http://localhost:8080/login` e `http://localhost:5173/login`. O endereço precisa ser exatamente esse: sem ele, o Google mostra o erro `redirect_uri_mismatch`. Deixe **Authorized JavaScript origins** vazio.
4. **Marca.** Em [**Branding**](https://console.cloud.google.com/auth/branding), preencha os campos abaixo e salve. Não envie uma logo: ela exige a verificação da marca pelo Google.

   | Campo | Valor |
   |---|---|
   | Application home page | `https://harborflow-seven.vercel.app` |
   | Application privacy policy link | `https://harborflow-seven.vercel.app/privacidade` |
   | Application terms of service link | Vazio |
   | Authorized domains | `harborflow-seven.vercel.app` |

5. **Publicação.** Em [**Audience**](https://console.cloud.google.com/auth/audience), clique em **Publish app**. Sem a página inicial e a política, o Google recusa. O login já funciona antes disso, com o app em teste: o site só pede nome, e-mail e foto, que [não dependem da lista de testadores](https://support.google.com/cloud/answer/15549945).
6. **Variável.** Na Vercel, crie `GOOGLE_CLIENTE_ID` com o ID, que termina em `.apps.googleusercontent.com`, só para **Production**, e publique de novo. Ele é público. A chave secreta do cliente não é usada.

Não tem custo nem exige conta de cobrança. Sem a [verificação da marca](https://developers.google.com/identity/verification/authentication-verification), o Google pode mostrar o endereço do site no lugar do nome.

## 8. Navios publicados pelos portos

Não há chave nem conta: a API lê as páginas públicas dos portos de Santos e de Paranaguá.

**Atualize o banco.** Na pasta `backend/`, com a versão nova do código, rode `uv run --env-file .env.producao python -m scripts.importar_json`. Ele cria as coleções `navios` e `importacoes`, aceita os dados que o porto não informa, cadastra os berços oficiais e exclui os de exemplo que nunca receberam um navio. Rode depois que a versão nova estiver no ar. Sem isso, o banco recusa os navios que já estão no porto, e o site avisa que não tem informação deles.

**Histórico de 2026.** Com a versão nova no ar, rode também `uv run --env-file .env.producao python -m scripts.importar_historico`. Ele inclui as passagens de janeiro a julho, de [dados abertos](../backend/README.md#histórico-de-2026), e ocupa cerca de 5 MB. Para desfazer, repita com `--remover`.

## 9. Monitoramento

A página `/status` e a verificação automática não precisam de conta nem de variável.

O workflow **Vigia** abre o site a cada 30 minutos, pelo GitHub Actions, que é gratuito em repositórios públicos. Se o site não responder, ele falha, e o GitHub [avisa por e-mail](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs) quem criou o agendamento. Dois cuidados:

- o GitHub pode atrasar ou pular uma execução quando está sobrecarregado, então uma queda curta pode passar sem aviso;
- depois de [60 dias sem atividade no repositório](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), o agendamento é desligado. Para religar, abra **Actions > Vigia > Enable workflow**.

### Gráficos de produção no Grafana Cloud (opcional)

O plano gratuito [não pede cartão](https://grafana.com/products/cloud/free-tier) e guarda [14 dias de histórico e 10 mil séries](https://grafana.com/pricing/). O HarborFlow usa menos de 100.

1. **Token.** Gere um com `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Na Vercel, crie `METRICAS_TOKEN` com ele, só para **Production**, e publique de novo. Sem a variável, `/api/v1/metricas` responde 404.
2. **Coleta.** No Grafana Cloud, abra **Connections > [Metrics Endpoint](https://grafana.com/docs/grafana-cloud/observe-and-act/monitor-infrastructure/integrations/integration-reference/integration-metrics-endpoint/)** e crie uma coleta com o nome `harborflow`, o endereço `https://harborflow-seven.vercel.app/api/v1/metricas`, o tipo **Bearer** e o token.
3. **Painel.** Em **Dashboards > New > Import**, envie `monitoramento/grafana/paineis/harborflow.json`.

Os gráficos de requisições e do RabbitMQ ficam vazios em produção: esses dados só existem no Docker. Uma coleta por minuto soma cerca de 43 mil chamadas por mês, de [1 milhão gratuitas](https://vercel.com/docs/plans/hobby) na Vercel.

## Testar a configuração localmente

Com o banco do Docker no ar e as variáveis do `backend/.env.example` definidas no terminal, na raiz:

```bash
npx vercel dev --local
```

## Limites

- O Atlas [pausa o cluster gratuito](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/) após 30 dias sem conexões. Para voltar, use **Resume** no painel.
- A Open-Meteo limita as consultas por IP, e o da Vercel é compartilhado. Se o limite acabar, o painel mostra o clima como não avaliado e continua funcionando.
