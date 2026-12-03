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
                                                                  ▲ HTTP
browser ──HTTPS──► Cloudflare (HTTPS, HSTS, Access no /admin/) ──túnel──► cloudflared (Pi)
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
- **Acesso público:** `https://ticktask.hugo-hadden.com`, só através do Cloudflare Tunnel (ver a secção Cloudflare). Não há portas abertas no router.
- **Segredos:** no gestor de passwords (item "Ticktask – produção") e no ambiente da stack no Komodo. Nunca no repo, nem em ficheiros soltos, nem colados em chats ou issues.
- **Dados:** volume `ticktask_postgres_data`. Sobrevive a deploys e a recriações dos containers.

## Segurança

O que está ligado na app (tarefa 27d) e porquê:

| O quê | Onde | Porquê |
| --- | --- | --- |
| `SECURE_PROXY_SSL_HEADER` | `settings.py` + `nginx.conf` | atrás de Cloudflare → cloudflared → nginx, o Django só vê HTTP. O nginx passa adiante o `X-Forwarded-Proto` que recebe, e o Django usa-o para saber que o browser usou HTTPS. Sem isto, o CSRF rejeita todos os POST (o `Origin` é `https://`, o Django calcularia `http://`) |
| Cookies `Secure` | `settings.py`, variável `SECURE_COOKIES` | a `ticktask_sessionid` e a `ticktask_csrftoken` nunca saem do browser por HTTP. Por omissão `true` (fail closed): em produção **não se define** |
| Nomes próprios das cookies | `settings.py` (`CSRF_COOKIE_NAME`, `SESSION_COOKIE_NAME`) + `frontend/src/api.js` | `ticktask_csrftoken` e `ticktask_sessionid`, e não os nomes por omissão do Django: a app de finanças põe a `csrftoken` dela em todo o `.hugo-hadden.com`, e com o mesmo nome o browser mandava duas cookies e todos os POST davam 403 |
| Throttling no login | `accounts/throttles.py` | 5 tentativas por minuto, **num só contador para todos** (há um só utilizador). Com 2 workers do gunicorn, na prática até 10/min |
| Cabeçalhos de segurança | `nginx.conf`, `location /` | o React é servido pelo nginx e não passava pelo Django: `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` |
| `check --deploy` limpo | `SILENCED_SYSTEM_CHECKS` | os 3 avisos aceites estão explicados no `settings.py` |

**Sem `CSRF_TRUSTED_ORIGINS`**, de propósito: React e API estão na mesma origem (ADR 0004). Se o login der 403 de CSRF em produção, a causa é o `X-Forwarded-Proto` não chegar como `https`, e não falta de origens confiáveis: corrigir o cabeçalho, nunca acrescentar o domínio a essa lista.

**Limites:** o nginx confia no `X-Forwarded-Proto` porque só escuta em `127.0.0.1`. Publicar a porta 8090 na LAN deixaria qualquer pessoa na rede fingir HTTPS. E o login do `/admin/` é do Django, não do DRF: o throttling **não** o cobre, por isso está atrás do Cloudflare Access (ver a secção Cloudflare).

## Cloudflare

Configurado na tarefa 28. O túnel é o mesmo da app de finanças, **gerido no dashboard** (Zero Trust): o `/etc/cloudflared/config.yml` da Pi não é usado.

| O quê | Onde no dashboard | Valor | Porquê |
| --- | --- | --- | --- |
| Rota do túnel | Zero Trust → Networks → Tunnels → Routes | `ticktask.hugo-hadden.com` → `http://127.0.0.1:8090` | HTTP porque o HTTPS termina na Cloudflare e o nginx só fala HTTP. `127.0.0.1` e não `localhost`: a porta só está publicada em IPv4, e `localhost` pode resolver para `::1`. O registo DNS é criado pela própria rota |
| Access no admin | Zero Trust → Access → Applications → "Ticktask admin" | `ticktask.hugo-hadden.com/admin`, política Allow só para o meu email, One-time PIN, sessão de 24 h | o login do admin é do Django e não tem throttling: assim nem chega à Pi sem o código por email |
| Always Use HTTPS | domínio → SSL/TLS → Edge Certificates | On (zona inteira) | substitui o `SECURE_SSL_REDIRECT` (`security.W008`) |
| HSTS | domínio → SSL/TLS → Edge Certificates | 6 meses, include subdomains, sem preload (zona inteira) | substitui o `SECURE_HSTS_SECONDS` (`security.W004`) |

- **Zona inteira:** o Always Use HTTPS e o HSTS valem para todos os subdomínios, incluindo a app de finanças. Mexer neles afeta tudo. Com o *include subdomains*, qualquer subdomínio novo tem de ter HTTPS desde o primeiro dia.
- **Verificado de fora** (tarefa 28): `http://` dá 301 para `https://`; a resposta traz o HSTS e os cabeçalhos do nginx; `/admin/`, `/Admin/`, `/%61dmin/` e `/admin/login/` dão 302 para o Access; o login pelo domínio funciona (o `X-Forwarded-Proto: https` chega ao Django); a porta 8090 não responde pelo IP da Pi.

### cloudflared na Pi

- Serviço do systemd `cloudflared`, com o token do túnel no ficheiro do serviço (`/etc/systemd/system/cloudflared.service`). **Nunca** mostrar o `systemctl status` completo nem o ficheiro: o token dá controlo do túnel.
- Instalado pelo repositório apt **stable** da Cloudflare (`pkg.cloudflare.com`, em `/etc/apt/sources.list.d/cloudflared.list`), por isso atualiza-se com `sudo apt update && sudo apt upgrade`. **Nunca** o repositório nightly (`next.pkg.cloudflare.com`): são builds de teste.
- Depois de atualizar: `sudo systemctl restart cloudflared`. O reinício corta **as duas apps** durante alguns segundos. Confirmar a versão em Zero Trust → Tunnels → Connectors (não deve dizer "Unsupported").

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

- **Pelo domínio:** `https://ticktask.hugo-hadden.com`. O `/admin/` pede primeiro o código da Cloudflare.
- **Sem passar pela Cloudflare** (ex: o túnel em baixo): a app só escuta em `127.0.0.1` na Pi.
  - **Pelo VNC:** browser da própria Pi em `http://localhost:8090`.
  - **Pelo PC, com um túnel SSH:** `ssh -L 8090:localhost:8090 <utilizador>@<pi>` (os valores estão em `docker context ls`, no contexto `raspberry`) e `http://localhost:8090` no browser do PC, enquanto a sessão SSH estiver aberta. Usar a mesma porta dos dois lados: o `Host` e o `Origin` têm de bater certo para o CSRF do Django passar.

## Backups

Configurados na tarefa 29. Os ficheiros estão em [ops/](../ops/): o script `backup-db.sh` e as unidades do systemd `ticktask-backup.service` e `ticktask-backup.timer`.

| O quê | Valor |
| --- | --- |
| Quando | todos os dias às **03:45** (a app de finanças faz o dela às 03:15). Com `Persistent=true`: se a Pi estiver desligada, corre no arranque seguinte |
| Onde | `/var/backups/ticktask`, pasta `700` e ficheiros `600`, tudo do root |
| O quê | `ticktask_<data UTC>.dump` (`pg_dump` em formato custom) + `.dump.sha256` |
| Quanto tempo | 14 dias; os mais antigos são apagados pelo próprio script |
| Fora da Pi | **nada**: risco aceite no [ADR 0002](adr/0002-deploy-raspberry.md). Se o cartão SD morrer, perdem-se os dados e os backups |

**Um dump tem a base de dados inteira**, incluindo o hash da password e as sessões. Nunca o copiar para o repo, nem para pastas legíveis por outros utilizadores, nem colar o conteúdo em lado nenhum.

### Ver o estado

```bash
systemctl list-timers ticktask-backup.timer --no-pager       # próxima e última execução
systemctl status ticktask-backup.service --no-pager | head -6 # resultado da última (0/SUCCESS)
journalctl -u ticktask-backup.service --no-pager -n 20        # erros, se houver
sudo ls -la /var/backups/ticktask
sudo sh -c 'cd /var/backups/ticktask && sha256sum -c ticktask_*.sha256'
```

As pastas e os `*` são do root: o `cd` e os `*` têm de correr dentro do `sudo sh -c '...'`, com aspas simples.

### Instalar ou atualizar

A Pi corre uma **cópia instalada**, não os ficheiros do repo: depois de mudar algo em `ops/`, o push não chega lá sozinho. No PC, na raiz do projeto:

```bash
scp ops/backup-db.sh ops/ticktask-backup.service ops/ticktask-backup.timer pi@<pi>:/tmp/
```

Na Pi:

```bash
sudo install -o root -g root -m 755 /tmp/backup-db.sh /usr/local/sbin/ticktask-backup
sudo install -o root -g root -m 644 /tmp/ticktask-backup.service /tmp/ticktask-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ticktask-backup.timer
rm /tmp/backup-db.sh /tmp/ticktask-backup.service /tmp/ticktask-backup.timer
sudo systemctl start ticktask-backup.service   # um backup já, para confirmar
```

O script fica em `/usr/local/sbin`, onde só o root escreve: o timer corre-o como root, por isso nunca deve apontar para `/tmp` nem para um clone onde o utilizador `pi` possa escrever.

### Testar o restauro

Um backup só vale se restaurar. Repetir de vez em quando (e depois de mudar o script ou de atualizar o Postgres), **num Postgres descartável, nunca na produção**:

```bash
# 1. Contar na produção (a prova tem de ser com dados: 0 = 0 não prova nada)
sudo docker compose -p ticktask exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT (SELECT count(*) FROM projects_project) AS projects, (SELECT count(*) FROM projects_task) AS tasks, (SELECT count(*) FROM timesheets_timeentry) AS entries;"'
sudo systemctl start ticktask-backup.service
sudo ls /var/backups/ticktask     # nome do dump mais recente

# 2. Restaurar num container descartável, sem portas
sudo docker run -d --name ticktask-restore-test -e POSTGRES_PASSWORD=throwaway postgres:17-alpine
until sudo docker exec ticktask-restore-test pg_isready -U postgres; do sleep 1; done
sudo docker exec ticktask-restore-test createdb -U postgres ticktask_restore
sudo sh -c 'docker exec -i ticktask-restore-test pg_restore --no-owner --no-acl -U postgres -d ticktask_restore < /var/backups/ticktask/<dump>'

# 3. Contar no restauro (tem de bater com o passo 1) e apagar
sudo docker exec ticktask-restore-test psql -U postgres -d ticktask_restore -c "SELECT (SELECT count(*) FROM projects_project) AS projects, (SELECT count(*) FROM projects_task) AS tasks, (SELECT count(*) FROM timesheets_timeentry) AS entries;"
sudo docker rm -fv ticktask-restore-test   # -v: também o volume anónimo
```

### Restaurar em produção

Só depois de perceber o que se perdeu: **tudo o que foi feito depois do dump desaparece**. Escolher o dump certo e confirmar o `sha256sum -c` antes de começar.

1. Fazer um backup do estado atual, mesmo que estragado (`sudo systemctl start ticktask-backup.service`): é a forma de voltar atrás se o restauro correr mal.
2. Parar a app, deixando só a base de dados: `sudo docker compose -p ticktask stop frontend backend`.
3. Restaurar por cima, com `--clean` (apaga cada objeto antes de o recriar):

   ```bash
   sudo cat /var/backups/ticktask/<dump> | sudo docker compose -p ticktask exec -T db sh -c 'pg_restore --clean --if-exists --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
   ```

   O `sudo cat` lê o dump como root e passa-o pelo `|` para dentro do container; as aspas simples fazem as variáveis expandir lá dentro, como no script.

4. No Komodo, **Deploy** (volta a arrancar tudo e corre o `migrate`, que não faz nada se o dump for da versão atual).
5. Verificar: stack Healthy, login, e os dados esperados na app.

Se o dump for de uma versão com outras migrações, fazer também rollback das imagens para essa versão (ver Rollback).

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| Deploy falha no pull com `connection reset by peer` a partir de `production.cloudfront.docker.com` | falha de rede a descarregar uma imagem do Docker Hub (aconteceu com o `postgres:17-alpine`, em IPv6) | na Pi, `docker pull <imagem>` à mão e Deploy outra vez |
| Stack "unhealthy" com todos os serviços a funcionar | o `migrate` (`Exited (0)`) não está em "Ignore services" | acrescentar `migrate` ao campo |
| `backend` fica `(unhealthy)` | falta `localhost` no `ALLOWED_HOSTS` (o healthcheck pede `http://localhost:8000/api/health/`) | corrigir o ambiente e Deploy |
| `migrate` com `Exited (1)` e `password authentication failed` | a password na `DATABASE_URL` não bate com a `POSTGRES_PASSWORD` | corrigir o ambiente. Se for o primeiro deploy, o Postgres guardou a password errada ao criar a base de dados: só se resolve apagando o volume, o que **só é aceitável sem dados** |
| Login dá "An error occurred" e a API responde 429 | o throttling: 5 tentativas por minuto, contadas para todos | esperar um minuto. Se continuar, alguém está a tentar passwords: ver os logs do `backend` |
| Todos os POST dão 403 com `CSRF token from the 'X-Csrftoken' HTTP header incorrect`, só nalguns browsers (numa janela anónima funciona) | cookies de outra app do domínio com o mesmo nome (aconteceu com a `csrftoken` da app de finanças, Domain `.hugo-hadden.com`) | DevTools → Cookies: procurar nomes repetidos. O Ticktask usa nomes próprios (`ticktask_*`) por isso; se voltar a acontecer, ver se algum nome voltou ao padrão do Django |
| Login dá 403 (CSRF) pelo domínio, mas funciona em `localhost:8090` | o `X-Forwarded-Proto` não chega como `https` ao Django | ver a secção Segurança. Nunca resolver com `CSRF_TRUSTED_ORIGINS` |

## Nunca

- `docker compose ... down -v` na Pi: apaga o volume, ou seja, a base de dados inteira.
- Testar um restauro na base de dados de produção: usar sempre o container descartável.
- `docker compose config` sem `--quiet`: imprime o ambiente com os segredos.
- Colar o ambiente da stack, o `.env.prod` ou os logs de configuração em chats, issues ou PRs.
- Ligar o auto update no Komodo: uma imagem publicada não deve ir sozinha para produção.
