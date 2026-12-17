# CLAUDE.md: Ticktask

@~/Desktop/Projects/devHelper/CLAUDE.md

As regras acima são a base e mantêm-se sempre: git só para consulta, nada de edições sem autorização, eu programo e o Claude ensina.
Os guias referidos nelas estão em ~/Desktop/Projects/devHelper/docs/.

## O projeto

- **O que é:** gestão de projetos, tarefas e backlog (bugs e sugestões recebidos por email), com registo de horas e timer por tarefa. Vista kanban com drag and drop, inspirada no Odoo.
- **Tipo:** pessoal
- **Cliente:** nenhum, é para mim
- **Estado:** em produção (MVP feito); desenvolvimento do M5 (contas de utilizador)

## Âmbito (pessoal)

- **MVP (Must) e Won't:** ver [README.md](README.md)
- **Plano e backlog:** ver [docs/plano.md](docs/plano.md)
- **Prazo:** não há

Avisa-me se um pedido parecer fora do MVP.

## Stack

- **Linguagem / framework:** React (frontend) e Django + Django REST Framework (API)
- **Estilos:** Tailwind CSS, inspirado no Odoo (kanban, cartões, drag and drop). Componentes shadcn/ui só quando fizerem falta (ex: Dialog, Dropdown), depois de dominar o Tailwind
- **Base de dados / backend:** PostgreSQL e Django
- **Alojamento / deploy:** Raspberry Pi própria (ver [docs/adr/0002-deploy-raspberry.md](docs/adr/0002-deploy-raspberry.md))

## Comandos

Os comandos do backend correm na pasta `backend/`, com o ambiente virtual ativo (`source .venv/bin/activate`). O Postgres de dev corre em Docker, a partir da raiz do projeto. Os comandos do frontend correm na pasta `frontend/`.

| Ação | Backend (`backend/`) | Frontend (`frontend/`) |
| --- | --- | --- |
| Instalar | `python -m venv .venv` + `pip install -r requirements-dev.txt` + `cp .env.example .env` (gerar a `SECRET_KEY`) | `npm install` |
| Base de dados (dev) | `docker compose -f docker-compose.dev.yml up -d` (na raiz) + `python manage.py migrate` | n/a |
| Correr em dev | `python manage.py runserver` (`http://localhost:8000`, admin em `/admin/`) | `npm run dev` (`http://localhost:5173`) |
| Testes | `python manage.py test` | a definir (Vitest, quando houver componentes) |
| Linter / formatter | `ruff check .` + `ruff format .` | `npm run lint` + `npm run format` (verificar sem alterar: `npm run format:check`) |
| Build | n/a | `npm run build` (gera `dist/`) |
| Imagem Docker (na raiz) | `docker build -t ticktask-backend backend` | `docker build -t ticktask-frontend frontend` |
| Stack de produção, teste local (na raiz) | build das duas imagens com os nomes do GHCR (`-t ghcr.io/hhaddenn/ticktask-backend:latest backend` e o mesmo para o frontend) + `docker compose -f docker-compose.prod.yml up -d --pull never`. App em `http://localhost:8090`; utilizador com `docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser` | (incluído) |

Notas:

- O Postgres de dev está exposto na porta **5433** do PC (a 5432 está ocupada por um Postgres do sistema).
- O contexto Docker de dev é o `desktop-linux` (Docker Desktop). Confirmar com `docker context ls` antes de comandos Docker: existe também um contexto `raspberry`.
- Para testar as imagens em `arm64`, construir na própria Pi a partir do PC: `docker --context raspberry build ...` (build nativo, sem emulação). As imagens de teste apagam-se no fim com `docker --context raspberry image rm ...`.
- A stack de produção lê as variáveis de um ficheiro gitignored (`.env.prod` na raiz, ou o caminho em `TICKTASK_ENV_FILE`); o que muda em produção está no fim do `backend/.env.example`. A verificação de produção é `DEBUG=false SECURE_COOKIES=true python manage.py check --deploy` (no `backend/`), que tem de dar `no issues (3 silenced)`. O `.env.prod` do PC é só para testes, com valores descartáveis.
- `docker compose ... down` mantém a base de dados; `down -v` **apaga o volume**. No teste local não faz mal, mas **nunca usar `-v` na Pi**.
- Não usar `docker compose config` sem `--quiet` para depurar: imprime as variáveis do `env_file` já resolvidas, incluindo os segredos.
- As imagens de produção são construídas pelo CI a cada push para o `main` e publicadas no GHCR (`ghcr.io/hhaddenn/ticktask-backend` e `-frontend`, pacotes públicos, sem segredos). Cada uma tem as tags `latest` e o SHA completo do commit: para voltar a uma versão anterior, definir `BACKEND_IMAGE_TAG` / `FRONTEND_IMAGE_TAG` com o SHA. Os logs das Actions também são públicos: nunca imprimir segredos num workflow.
- Produção: stack `ticktask` no Komodo, com o Compose vindo do Git e deploy **manual** (auto update desligado). Como fazer deploy, rollback, criar utilizadores e os problemas conhecidos estão em [docs/deploy.md](docs/deploy.md). Na Pi, os comandos do Compose usam o nome do projeto: `docker compose -p ticktask ...`. Acesso público em `https://ticktask.hugo-hadden.com`, pelo Cloudflare Tunnel da Pi (gerido no dashboard, partilhado com a app de finanças), com o `/admin/` atrás do Cloudflare Access; o HTTPS e o HSTS são definições da zona inteira. A configuração e o cloudflared (repositório apt stable, nunca o nightly) estão na secção Cloudflare do deploy.md.

## Estrutura

- `.github/workflows/docker-build.yml`: build e publicação das imagens. Corre em push para o `main` e à mão (`workflow_dispatch`), nunca em `pull_request`. Matriz `folder: [backend, frontend]` num runner `ubuntu-24.04-arm` (nativo, sem emulação). O token só tem `contents: read` e `packages: write`

- `backend/`: projeto Django (API)
  - `config/`: settings, URLs, WSGI/ASGI (só configuração). Segurança de produção no `settings.py`: `SECURE_PROXY_SSL_HEADER` (o Django confia no `X-Forwarded-Proto` do nginx), cookies `Secure` pela variável `SECURE_COOKIES` (por omissão `true`; só o dev a põe a `false`) e os avisos aceites em `SILENCED_SYSTEM_CHECKS`. **Sem `CSRF_TRUSTED_ORIGINS`**: com a mesma origem e o cabeçalho do proxy certo, não é preciso (os testes em `accounts/tests.py` provam-no). Cookies com nomes próprios, `ticktask_csrftoken` e `ticktask_sessionid` (`CSRF_COOKIE_NAME` / `SESSION_COOKIE_NAME`): a app de finanças põe a `csrftoken` dela em todo o domínio, e com nomes iguais todos os POST davam 403. O `frontend/src/api.js` lê a cookie por esse nome. Nunca ligar o `CSRF_COOKIE_HTTPONLY`: o React lê a `ticktask_csrftoken`
  - `accounts/`: `User` próprio e a autenticação por sessão em `/api/auth/` (`me/`, `login/`, `logout/`). Preferências em `UserSettings` (por agora só o `rounding_minutes`, com os blocos em `RoundingBlock`), criadas no primeiro uso com `UserSettings.for_user(user)`, sem signal. API em `/api/settings/` (`GET` e `PATCH`, sem id no URL: o registo vem da sessão). O login tem throttling em `throttles.py` (`LoginRateThrottle`, `5/min`, **um contador global** e não por IP; ver o comentário da classe). Os testes que fazem login limpam a cache no `setUp`, senão o contador passa de um teste para o outro
  - `projects/`: `Project`, `Stage` e `Task`, com a API em `/api/` (`projects/`, `stages/`, `tasks/`), incluindo arquivar projetos e mover tarefas no kanban. Tarefas e projetos trazem o total de horas lançadas (`logged_minutes`, anotado no `get_queryset`; o `POST`/`PATCH` voltam a ler o objeto para o incluir)
  - `timesheets/`: `TimeEntry` (sessão / lançamento de horas) e `TimerInterval` (período a correr), com as constraints do timer na base de dados (um timer aberto por utilizador, um intervalo a correr por sessão). API do timer em `/api/timer/` (`GET` devolve a sessão aberta, com `is_forgotten` se for de um dia anterior em Lisboa, ou 204 se não houver; `start/`, `pause/`, `resume/`, `stop/`), com a lógica em `services.py`, incluindo o arredondamento do total no stop, com o bloco das preferências do utilizador. O `stop/` aceita um `ended_at` opcional, para as sessões esquecidas: dá 400 se a hora for inválida (no futuro, ou antes do intervalo a correr) e 409 se a sessão estiver em pausa. Registos de horas em `/api/time-entries/` (`TimeEntryViewSet` + `TimeEntryRecordSerializer`): listar (`?task=`), criar registos manuais, corrigir (`PATCH`) e apagar. A sessão aberta não aparece aqui (404)
  - `Dockerfile`: imagem de produção (gunicorn com 2 workers na porta 8000, utilizador não-root, `collectstatic` no build). Os estáticos (admin e DRF) são servidos pelo WhiteNoise. As migrações não correm na imagem (ficam para o Compose)
  - `requirements.txt` (produção, é o que a imagem instala) e `requirements-dev.txt` (inclui o primeiro com `-r` e junta as ferramentas de dev, como o `ruff`)
- `docker-compose.dev.yml`: Postgres para desenvolvimento
- `ops/`: backup diário do Postgres na Pi: `backup-db.sh` (`pg_dump` dentro do container `db`, checksum, 14 dias) e as unidades do systemd `ticktask-backup.service` / `.timer` (03:45). A Pi corre cópias instaladas (`/usr/local/sbin/ticktask-backup` e `/etc/systemd/system/`): mudar estes ficheiros obriga a reinstalar, como está no deploy.md
- `docker-compose.prod.yml`: stack de produção (projeto `ticktask`). `db`, `migrate` (corre as migrações a cada deploy e termina), `backend` e `frontend`, por esta ordem através de healthchecks e `depends_on`. Imagens do GHCR, com a tag em `BACKEND_IMAGE_TAG` / `FRONTEND_IMAGE_TAG` (`latest` por omissão, um SHA para rollback). Só o nginx é publicado, em `127.0.0.1:${TICKTASK_PORT:-8090}`
- `frontend/`: aplicação React (Vite, JavaScript, ESLint, Prettier com tabs)
  - `Dockerfile`: multi-stage, com o build em Node e o `dist/` servido pelo `nginx-unprivileged` (sem root, porta 8080). Copia o `nginx.conf` do contexto (não da etapa de build)
  - `nginx.conf`: serve o build com o `index.html` como recurso (rotas do React Router) e reencaminha `/api/`, `/admin/` e `/static/` para o `backend:8000`, com o `Host` original incluindo a porta (`$http_host`), por causa do CSRF (ADR 0004). Passa adiante o `X-Forwarded-Proto` recebido (`$http_x_forwarded_proto`, não o `$scheme`), o que só é seguro porque escuta em `127.0.0.1`. Os cabeçalhos de segurança (`X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`) estão só no `location /`: as respostas do Django já os trazem. Por isso a imagem só arranca dentro do Compose, onde existe o `backend`
  - `src/components/AppLayout.jsx`: cabeçalho (links Projects e Settings) e rotas, só depois do login. Chama o `useTimer` e mostra o aviso de sessão esquecida
  - `src/components/ui/buttonClasses.js`: as classes dos botões por variante, à parte do `Button`, para um `Link` poder ter o aspeto de botão (e o ficheiro `.jsx` só exportar componentes, por causa do Fast Refresh)
  - `src/pages/SettingsPage.jsx`: preferências (bloco de arredondamento). As opções em `ROUNDING_OPTIONS` têm de bater com o `RoundingBlock` do backend
  - `src/hooks/useTimer.js`: estado do timer (sessão aberta e âncora `syncedAt`) e as ações start, pause, resume e stop (com hora de fim opcional), mais `stopAndRestart`, `dismissForgotten`, o derivado `isForgotten` e `lastStopped` (a última sessão parada, para as páginas atualizarem o total dessa tarefa). Chamado uma só vez, no `AppLayout`, e passado por props
  - `src/components/ForgottenSessionDialog.jsx`: aviso de sessão esquecida, com a hora de fim (só com a sessão a correr) e as três opções da regra 10 da [timer.md](docs/timer.md)
  - `src/components/TimerDisplay.jsx`: contador ao vivo, derivado do `elapsed_seconds` do servidor mais o tempo local desde a resposta
  - `src/components/TimeEntryList.jsx`: registos de horas da tarefa, no dialog de editar tarefa. Vai buscar os seus dados e trata de editar (uma linha de cada vez, `editingId`) e apagar. Chama `onEntriesChanged` depois de guardar ou apagar, para o kanban voltar a pedir a tarefa
  - `src/pages/ProjectKanbanPage.jsx`: kanban do projeto. O total no título é derivado das tarefas carregadas; `refreshTask` volta a pedir uma tarefa depois de mudanças nos registos, e um efeito sobre `timer.lastStopped` faz o mesmo depois de um stop
  - `src/components/TimeEntryForm.jsx`: adicionar um registo manual (sem `entry`) ou corrigir um registo (com `entry`; a data fica bloqueada nas sessões do timer)
  - `src/timer.js`: `formatDuration` (segundos → `H:MM:SS`) e `formatMinutes` (minutos → `H:MM`), os dois como exports com nome
- `docs/`: plano, ADRs, registo de horas

## Regras específicas deste projeto

- Multi-utilizador a partir do M5 (contas individuais, cada pessoa só vê os seus dados; sem equipas nem partilha). **Até a tarefa 30 (isolamento dos dados) estar feita, só eu tenho conta**: não criar utilizadores para outras pessoas, nem pelo admin.
- O tempo do timer é calculado no servidor (`started_at` / `ended_at`), nunca contado no browser.

## Ao começar uma tarefa do plano

Segue o fluxo de "Tarefas com vários passos" do devHelper (overview primeiro, depois passo a passo). Neste projeto acrescenta:

- **Antes de começar:** registar a minha estimativa na coluna Estimativa do [plano](docs/plano.md) (os tempos ficam só no plano, não no registo de horas) e avisar se a tarefa sai do marco ou do MVP. Os docs a ler são os modelos, o timer e os ADRs em `docs/`.
- **Verificar:** usar os comandos da tabela de Comandos (`ruff` / `npm run lint` + `npm run format`).
- **Fechar:** lançar o tempo real na coluna Real do plano.

## O que estou a aprender neste projeto

- Timers e registo de tempo
- Notificações por email quando uma data limite se aproxima (tarefas agendadas)
- React
- Django
- Styling com Tailwind CSS (e mais tarde shadcn/ui)

Foca as explicações e as revisões nestes temas.
