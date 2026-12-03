# Deploy: Ticktask na Raspberry

Manual de operação da app em produção. As decisões estão nos ADRs [0002](adr/0002-deploy-raspberry.md) (Raspberry, Docker, Komodo) e [0004](adr/0004-api-mesma-origem.md) (mesma origem, sem CORS).

## Como está montado

```text
push para main ──► GitHub Actions ──► GHCR (imagens arm64: latest + SHA)
                                         │
              Deploy manual no Komodo ◄──┘
                         │
                         ▼
   Raspberry: stack "ticktask" (docker-compose.prod.yml)
   db ─► migrate (termina) ─► backend ─► frontend (nginx) ─► 127.0.0.1:8090
```

- **Imagens:** construídas pelo workflow [docker-build.yml](../.github/workflows/docker-build.yml) a cada push para o `main`, publicadas em `ghcr.io/hhaddenn/ticktask-backend` e `-frontend` (pacotes públicos, sem segredos), com as tags `latest` e o SHA completo do commit.
- **Stack no Komodo** (`ticktask`):

  | Campo | Valor |
  | --- | --- |
  | Servidor | a Raspberry |
  | Origem | repo Git `hhaddenn/ticktask`, branch `main` (nunca uma cópia manual na Pi) |
  | Ficheiro Compose | `docker-compose.prod.yml` |
  | Nome do projeto | `ticktask` (igual ao `name:` do Compose: os volumes dependem dele) |
  | Ambiente | as 7 variáveis de produção (ver o fim do `backend/.env.example`), escritas no ficheiro `.env.prod` |
  | Ignore services | `migrate` (termina por desenho; sem isto a stack aparece sempre "unhealthy") |
  | Auto update | desligado: o deploy é sempre manual |

- **Porta:** só o nginx é publicado, em `127.0.0.1:8090`. Nada fica acessível na rede de casa.
- **Segredos:** no gestor de passwords (item "Ticktask – produção") e no ambiente da stack no Komodo. Nunca no repo, nem em ficheiros soltos, nem colados em chats ou issues.
- **Dados:** volume `ticktask_postgres_data`. Sobrevive a deploys e a recriações dos containers.

## Fazer deploy de uma versão nova

1. Push para o `main`.
2. Esperar que o workflow "Docker images" fique verde (separador Actions, dois jobs: `backend` e `frontend`).
3. **Se a versão traz migrações**, ler a secção de rollback antes de continuar.
4. No Komodo, stack `ticktask` → **Deploy**. O Komodo faz `pull` das imagens e `up`; o Compose arranca `db` → `migrate` → `backend` → `frontend`.
5. Verificar:
   - a stack aparece **Healthy** no Komodo;
   - na Pi: `docker compose -p ticktask ps -a` mostra `migrate` com `Exited (0)` e `db`/`backend` `(healthy)`;
   - na Pi: `curl -s localhost:8090/api/health/` devolve `{"status":"ok"}`.

Se o `migrate` terminar com outro código que não 0, o `backend` não arranca (de propósito). Ver o porquê com `docker compose -p ticktask logs migrate`.

## Rollback

1. Encontrar o SHA completo (40 caracteres) da última versão boa: `git log --format="%H %s"` no PC, ou as tags na página do pacote no GitHub.
2. No ambiente da stack no Komodo, acrescentar:

   ```text
   BACKEND_IMAGE_TAG=<sha>
   FRONTEND_IMAGE_TAG=<sha>
   ```

3. **Deploy**, e confirmar com `docker compose -p ticktask ps` que a coluna IMAGE mostra o SHA.
4. Depois de corrigir e publicar uma versão nova: apagar as duas linhas e fazer Deploy para voltar ao `latest`.

**Limite:** o rollback volta atrás no código, **não na base de dados**. Se a versão nova aplicou migrações, a versão antiga encontra um esquema que não conhece e pode falhar. Antes de um deploy com migrações, fazer um backup (tarefa 29) e, se possível, escrever migrações compatíveis com a versão anterior (ex: adicionar uma coluna com valor por omissão em vez de renomear).

## Criar ou recuperar um utilizador

No Komodo, stack `ticktask` → serviço `backend` → terminal do container → **`bash`** (nunca `attach`: liga-se ao gunicorn, e um `Ctrl+C` pode parar o container).

```bash
python manage.py createsuperuser      # novo utilizador
python manage.py changepassword <nome> # repor a password
```

A password nova vai para o gestor de passwords.

## Testar no browser

A app só escuta em `127.0.0.1` na Pi. Duas formas de lá chegar:

- **Pelo VNC:** browser da própria Pi em `http://localhost:8090`.
- **Pelo PC, com um túnel SSH:** `ssh -L 8090:localhost:8090 <utilizador>@<pi>` (os valores estão em `docker context ls`, no contexto `raspberry`) e `http://localhost:8090` no browser do PC, enquanto a sessão SSH estiver aberta.

Usar a mesma porta dos dois lados: o `Host` e o `Origin` têm de bater certo para o CSRF do Django passar.

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| Deploy falha no pull com `connection reset by peer` a partir de `production.cloudfront.docker.com` | falha de rede a descarregar uma imagem do Docker Hub (aconteceu com o `postgres:17-alpine`, em IPv6) | na Pi, `docker pull <imagem>` à mão e Deploy outra vez |
| Stack "unhealthy" com todos os serviços a funcionar | o `migrate` (`Exited (0)`) não está em "Ignore services" | acrescentar `migrate` ao campo |
| `backend` fica `(unhealthy)` | falta `localhost` no `ALLOWED_HOSTS` (o healthcheck pede `http://localhost:8000/api/health/`) | corrigir o ambiente e Deploy |
| `migrate` com `Exited (1)` e `password authentication failed` | a password na `DATABASE_URL` não bate com a `POSTGRES_PASSWORD` | corrigir o ambiente. Se for o primeiro deploy, o Postgres guardou a password errada ao criar a base de dados: só se resolve apagando o volume, o que **só é aceitável sem dados** |

## Nunca

- `docker compose ... down -v` na Pi: apaga o volume, ou seja, a base de dados inteira.
- `docker compose config` sem `--quiet`: imprime o ambiente com os segredos.
- Colar o ambiente da stack, o `.env.prod` ou os logs de configuração em chats, issues ou PRs.
- Ligar o auto update no Komodo: uma imagem publicada não deve ir sozinha para produção.
