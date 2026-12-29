# OpenMausBot na Vertra — nossa camada

Fork `Personed/OpenMausBot` do `milind-soni/OpenMausBot` (Apache-2.0),
rodando na Vertra com os 4096 MB todos do plano Pro 4.

## Desenho

- `main` espelha o upstream. Nunca commitar nela.
- `vertra` = `main` + esta pasta (`vertra/`). É onde mora a camada.
- **Rota atual (2026-12-28): imagem oficial + nossa camada.** O workflow
  que buildaria do nosso fork e publicaria `ghcr.io/personed/openmausbot`
  está barrado: conector e navegador não têm permissão de workflows no
  GitHub. O arquivo pronto segue em
  `~/workspace/openmausbot-vertra/.github/workflows/vertra-image.yml` e
  `vertra/image/Dockerfile.tools` é a camada de ferramentas dessa rota
  futura. Quando o workflow destravar, a imagem passa a nascer do fork
  (sem `enterprise/`, que é source-available) e mudanças de código nossas
  entram na imagem. Até lá, o código é o oficial pinado.
- Na Vertra, imagem customizada via ZIP enxuto (`openmausbot-vertra.zip`):
  `Dockerfile` a partir da oficial
  `ghcr.io/milind-soni/openmausbot:v0.1.223` pinada por digest, com a
  camada completa por cima (engines Claude Code + Codex pinadas, `gh`
  2.108.0 com checksum, python3, pnpm, uv, ffmpeg), código copiado para
  `/opt/openmausbot` (o disco persistente monta sobre `/app`), estado em
  `/app/.openmausbot`, `HOME=/app/home` (sessões `~/.claude`, `~/.codex`
  persistem), login do `gh` em `/app/.openmausbot/gh`. Nada compila do
  fonte no builder da Vertra (4 GB RAM, 26 min): só instalações enxutas.
  A oficial é o target `server` sem engines: já traz Node 24, git, ssh,
  Chrome + agent-browser, jq/rg/fd/sqlite3, bubblewrap/socat e tini.

## Variáveis da app na Vertra

| Variável | Valor |
|---|---|
| `OMB_PUBLIC_URL` | `https://<app>.sp1.vertraweb.app` |
| `OMB_OWNER_EMAIL` | e-mail do único usuário |
| `OMB_OWNER_PASSWORD_HASH` | hash scrypt da senha (gerar abaixo; nunca a senha em claro) |

O resto o entrypoint define: `OMB_LAN=1` (aceita o proxy interno da
Vertra, IP privado), `OMB_PORT=$PORT`, dirs de estado e do DuckDB.
Chave do OpenRouter e logins de Codex/Claude/GitHub entram pela própria
UI (Settings), nunca por variável nem pelo chat. Exceção: a senha do
dono, só como hash gerado fora da Vertra.

## Login (single-user, sem pareamento)

Pareamento foi removido de vez (rotas de código/OTP respondem 404, tela
só e-mail/senha). Um usuário só, definido pelas variáveis acima; cada
dispositivo que loga ganha sessão própria e independente (30 dias,
renova no uso, revogável em Configurações → Dispositivos), e o estado
(conversas, bots) é do servidor: começar no PC e continuar no celular
é só logar nos dois. Sem cadastro e sem reset por e-mail: esqueceu a
senha, gera hash novo, troca a variável e reinicia. Sessões existentes
não caem ao trocar o hash — revogar na tela de Dispositivos se for o
caso. Rate limit: 5 falhas em 15 min travam o login daquela fonte por
15 min (teto global 50/15 min).

Gerar o hash localmente (senha não passa por histórico nem chat; Fish):

```fish
read -s -P "Senha: " PW; echo
printf %s $PW | node -e '
const c = require("crypto"), fs = require("fs");
const pw = fs.readFileSync(0, "utf8");
const salt = c.randomBytes(16);
const hash = c.scryptSync(pw, salt, 64, { N: 65536, r: 8, p: 1, maxmem: 256*1024*1024 });
console.log(`scrypt$65536$8$1$${salt.toString("base64url")}$${hash.toString("base64url")}`)'
set -e PW
```

Definir `OMB_OWNER_EMAIL` e `OMB_OWNER_PASSWORD_HASH` nas variáveis da
app **antes** de atualizar a imagem: sem elas o entrypoint para o boot
com erro nomeado (não sobe app sem login). `OMB_PAIR_ON_BOOT` não é
mais usado; remover das variáveis.

## Atualizar

Rota oficial (atual):

0. Variáveis de login definidas na app (acima), senão a versão nova
   não sobe.
1. Conferir a tag nova no GHCR e o digest dela
   (`ghcr.io/milind-soni/openmausbot`, tags `vX.Y.Z`; não usar `latest`
   solto).
2. Bump da tag + digest no `FROM` do `Dockerfile` do ZIP
   (`vertra/Dockerfile.adapter` na branch) e, se quiser, das engines
   pinadas.
3. Regenerar o ZIP e atualizar a imagem na Vertra; a app reinicia na
   versão nova. Estado em `/app` não se perde.
4. Sync da `main` do fork com o upstream continua valendo como espelho,
   mas não muda a imagem até o workflow existir.

Rota workflow (depois, quando destravar): sync da `main`, merge na
`vertra`, push dispara o Actions que republica
`ghcr.io/personed/openmausbot:vertra`, e o ZIP passa a puxar a nossa
imagem.

## Limites conhecidos

- Desktop/VM por bot não roda (exige Podman do host). Browser dos bots
  roda (Chrome na imagem). Computador cloud externo e VPS via SSH são
  as alternativas do próprio OpenMausBot.
- Webhooks escutam na 8800 e a Vertra publica uma porta só: webhook
  externo fica de fora até mapear isso.
- Se o proxy da Vertra bufferizar SSE, a UI trava: é o primeiro teste
  depois do boot.
- Memória: servidor ~1 GB, bot trabalhando ~700 MB, browser ~400 MB.
  Realista: 2–3 bots ativos com browser nos 4096 MB.

## SubQ e Composio for You

- **Composio for You** já vem no upstream: Settings → AI → Other
  services → Composio key → Sign in with Composio (chave pessoal
  `uak_`, sem project key nem saldo).
- **SubQ** não existe no upstream. A tela Configurações → IA lista
  instâncias do fleet do servidor (`API_KEY_FLEET`), não o catálogo de
  presets (`server/model-catalog`, tree-shaken na v0.1.223) — preset
  sozinho não aparece. A ponte atual é `vertra/patch-subq.py`, rodado
  no build do ZIP: injeta o login do dono (acima) e SubQ como key
  kind completo no bundle
  (fleet `subq` driver openai-compat → `https://api.subq.ai/v1`,
  `cfg.subq.key`, env `OMB_SUBQ_API_KEY`, campo de chave na UI,
  i18n pt-BR/en). Âncora que não casa quebra o build. Quando o
  workflow buildar do fork, o patch sai e o código fonte assume nos
  mesmos pontos (fleet, `PROVIDER_KEY_KINDS`/`DEFAULT_URLS`, schema de
  config, sync cfg→environment, registro de credenciais, lista de
  chaves do frontend). Ressalva do Savant: temperatura ≠ 1 retorna
  400 na API da SubQ.
