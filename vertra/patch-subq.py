#!/usr/bin/env python3
"""Injeta SubQ como provedor de primeira classe no bundle da imagem oficial.

A tela Configurações -> IA lista instâncias do fleet do servidor
(API_KEY_FLEET/DEFAULT_FLEET), não o catálogo de presets. Para o SubQ
aparecer com campo de chave próprio, ele precisa existir como "key kind"
em todas as camadas, igual ao OpenRouter:

  servidor: fleet, PROVIDER_KEY_KINDS/DEFAULT_URLS, OWN_KEY_ENVS, schema
            de config, overlay de env, sync cfg->environment da
            instância, KEY_PROVIDERS, registro de credenciais;
  frontend: mapa instância->key kind, lista de chaves (AdminOnly),
            slot de credencial, mapa driver, i18n pt-BR/en.

Cada âncora é texto exato do bundle v0.1.223 e precisa casar pelo menos
uma vez; se o upstream mudar a forma, o build quebra alto em vez de
entregar imagem sem SubQ em silêncio. Quando o workflow buildar do
fork, este patch sai e o código fonte assume.

Cache: os assets são servidos com "immutable" por 1 ano e o nome de
cada chunk carrega o hash do conteúdo. Alterar um chunk sem renomear
mistura frontend velho (cache) com servidor novo. Por isso, depois de
patchar, todo chunk alterado — e todo chunk que o referencia, em
cascata, igual ao Vite — ganha nome com hash novo e todas as
referências (imports, preload, HTML) são reescritas. O immutable do
upstream fica intacto.
"""
import base64
import glob
import hashlib
import json
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/opt/openmausbot"
SERVER = sorted(glob.glob(os.path.join(ROOT, "dist-server", "*.js")))
FRONT = sorted(glob.glob(os.path.join(ROOT, "dist", "assets", "*.js")))

# (arquivos, âncora, substituição)
PATCHES = [
    # --- servidor: instância no fleet (é isto que lista na tela IA) ---
    (SERVER,
     '[OPENROUTER_API_INSTANCE]:{driver:"openai-compat",displayName:"OpenRouter",access:"api",icon:{kind:"preset",preset:"openrouter"},config:{url:"https://openrouter.ai/api/v1",apiKeyEnv:"OMB_OPENROUTER_API_KEY"}}',
     '[OPENROUTER_API_INSTANCE]:{driver:"openai-compat",displayName:"OpenRouter",access:"api",icon:{kind:"preset",preset:"openrouter"},config:{url:"https://openrouter.ai/api/v1",apiKeyEnv:"OMB_OPENROUTER_API_KEY"}},subq:{driver:"openai-compat",displayName:"SubQ",access:"api",config:{url:"https://api.subq.ai/v1",apiKeyEnv:"OMB_SUBQ_API_KEY"}}'),
    # --- servidor: key kind + URL padrão (teste de chave /models) ---
    (SERVER,
     '"greenference","modelgo","meta"],DEFAULT_URLS=',
     '"greenference","modelgo","meta","subq"],DEFAULT_URLS='),
    (SERVER,
     'meta:"https://api.meta.ai/v1"}',
     'meta:"https://api.meta.ai/v1",subq:"https://api.subq.ai/v1"}'),
    # --- servidor: chave própria não cai no fallback openaiCompat ---
    (SERVER,
     'OWN_KEY_ENVS=new Set(["OMB_OPENAI_API_KEY","OMB_OPENROUTER_API_KEY"])',
     'OWN_KEY_ENVS=new Set(["OMB_OPENAI_API_KEY","OMB_OPENROUTER_API_KEY","OMB_SUBQ_API_KEY"])'),
    # --- servidor: schema de config aceita cfg.subq.key ---
    (SERVER,
     'openrouter:external_exports.object({key:secretText}).optional()',
     'openrouter:external_exports.object({key:secretText}).optional(),subq:external_exports.object({key:secretText}).optional()'),
    # --- servidor: overlay de env OMB_SUBQ_API_KEY -> cfg.subq.key ---
    (SERVER,
     'cfg.openrouter={...cfg.openrouter},process.env.OMB_OPENROUTER_API_KEY!==void 0&&(cfg.openrouter.key=\nprocess.env.OMB_OPENROUTER_API_KEY)',
     'cfg.openrouter={...cfg.openrouter},process.env.OMB_OPENROUTER_API_KEY!==void 0&&(cfg.openrouter.key=\nprocess.env.OMB_OPENROUTER_API_KEY),cfg.subq={...cfg.subq},process.env.OMB_SUBQ_API_KEY!==void 0&&(cfg.subq.key=process.env.OMB_SUBQ_API_KEY)'),
    # --- servidor: sync cfg.subq.key -> environment da instância ---
    (SERVER,
     'driver==="openai-compat"&&instanceId===OPENROUTER_API_INSTANCE?cfg.openrouter?.key&&environment.set("OMB_OPENROUTER_API_KEY",cfg.openrouter.key):',
     'driver==="openai-compat"&&instanceId===OPENROUTER_API_INSTANCE?cfg.openrouter?.key&&environment.set("OMB_OPENROUTER_API_KEY",cfg.openrouter.key):driver==="openai-compat"&&instanceId==="subq"?cfg.subq?.key&&environment.set("OMB_SUBQ_API_KEY",cfg.subq.key):'),
    # --- servidor: KEY_PROVIDERS (config exportada por instância) ---
    (SERVER,
     '{id:"openrouter",label:"OpenRouter",for:["openrouter"],config:keyed("openrouter")}',
     '{id:"openrouter",label:"OpenRouter",for:["openrouter"],config:keyed("openrouter")},{id:"subq",label:"SubQ",for:["subq"],config:keyed("subq")}'),
    # --- servidor: seções de patch de config ---
    (SERVER,
     '"deepseek","openai","openrouter","openaiCompat","composio"',
     '"deepseek","openai","openrouter","subq","openaiCompat","composio"'),
    # --- servidor: rota de teste de chave lê cfg.subq ---
    (SERVER,
     'meta:cfg2.meta,xai:cfg2.xai}[kind2]',
     'meta:cfg2.meta,xai:cfg2.xai,subq:cfg2.subq}[kind2]'),
    # --- servidor: registro de credencial subqApiKey ---
    (SERVER,
     'openrouterApiKey:{label:"OpenRouter API key",description:"Runs models from many providers through OpenRouter.",placeholder:"sk-or-v1-\\u2026",helpUrl:"https://openrouter.ai/keys"}',
     'openrouterApiKey:{label:"OpenRouter API key",description:"Runs models from many providers through OpenRouter.",placeholder:"sk-or-v1-\\u2026",helpUrl:"https://openrouter.ai/keys"},subqApiKey:{label:"SubQ API key",description:"Runs SubQ Savant models with your own key.",placeholder:"Paste your SubQ API key",helpUrl:"https://console.subq.ai/api-keys"}'),
    (SERVER,
     '"metaApiKey","deepseekApiKey"],CUSTOM_SECRET_TARGET=',
     '"metaApiKey","deepseekApiKey","subqApiKey"],CUSTOM_SECRET_TARGET='),
    (SERVER,
     'case"openrouterApiKey":return!!config.openrouter?.key;',
     'case"openrouterApiKey":return!!config.openrouter?.key;case"subqApiKey":return!!config.subq?.key;'),
    (SERVER,
     'deepseekApiKey:"deepseek"},LOCAL_SERVER=',
     'deepseekApiKey:"deepseek",subqApiKey:"subq"},LOCAL_SERVER='),
    (SERVER,
     '"openrouter.key":{credential:"openrouterApiKey"}',
     '"openrouter.key":{credential:"openrouterApiKey"},"subq.key":{credential:"subqApiKey"}'),
    # --- frontend: instância subq -> key kind subq (campo inline) ---
    (FRONT,
     'openrouter:"openrouter",mistral:"mistral"',
     'openrouter:"openrouter",subq:"subq",mistral:"mistral"'),
    # --- frontend: entrada na lista de chaves ---
    (FRONT,
     '{id:"mistral",section:"ai",labelKey:"keys.mistral.label"',
     '{id:"subq",section:"ai",labelKey:"keys.subq.label",purposeKey:"keys.purpose.subq",name:"SubQ",env:["OMB_SUBQ_API_KEY"],words:["subq","savant"],mark:re("openai-compat"),kind:"key",target:me("subq",{slot:"subqApiKey",placeholder:"\\u2026",href:"https://console.subq.ai/api-keys",test:"subq",analytics:"subq"})},{id:"mistral",section:"ai",labelKey:"keys.mistral.label"'),
    # --- frontend: slot de credencial -> patch de config ---
    (FRONT,
     'case"openrouterApiKey":return{openrouter:{key:t}};',
     'case"openrouterApiKey":return{openrouter:{key:t}};case"subqApiKey":return{subq:{key:t}};'),
    (FRONT,
     '"metaApiKey","deepseekApiKey"]',
     '"metaApiKey","deepseekApiKey","subqApiKey"]'),
    # --- frontend: mapa instância -> driver + seção de credencial ---
    (FRONT,
     'openrouter:"openai-compat",qwen:"qwenAgent"',
     'openrouter:"openai-compat",subq:"openai-compat",qwen:"qwenAgent"'),
    (FRONT,
     'openrouterApiKey:"openrouter",mistralApiKey:"mistral"',
     'openrouterApiKey:"openrouter",subqApiKey:"subq",mistralApiKey:"mistral"'),
]

# i18n: só pt-BR e en; os outros locales caem no fallback.
I18N = [
    ('"keys.openrouter.label":"Chave de API do OpenRouter"',
     '"keys.openrouter.label":"Chave de API do OpenRouter","keys.subq.label":"Chave de API da SubQ","keys.purpose.subq":"Modelos Savant da SubQ com a sua chave."'),
    ('"keys.openrouter.label":"OpenRouter API key"',
     '"keys.openrouter.label":"OpenRouter API key","keys.subq.label":"SubQ API key","keys.purpose.subq":"SubQ Savant models with your own key."'),
]


CHANGED_FRONT = set()


def apply(files, anchor, replacement):
    hits = 0
    for path in files:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        if anchor in text:
            hits += text.count(anchor)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace(anchor, replacement))
            if files is FRONT:
                CHANGED_FRONT.add(path)
    return hits


def _stem(filename):
    base = filename[:-len(".js")]
    stem, sep, h = base.rpartition("-")
    if sep and re.fullmatch(r"[A-Za-z0-9_-]{8}", h):
        return stem, h
    return base, ""


def rename_changed_chunks():
    """Renomeia chunks alterados com hash novo e reescreve referências.

    A cascata é a mesma do Vite: quem referencia um chunk renomeado
    muda de conteúdo, então também é renomeado, até fechar o grafo.
    O hash sai do conteúdo com as referências aos chunks renomeados
    trocadas pelo stem (sem hash): determinístico e sem o problema
    circular de hash depender do nome do vizinho.
    """
    if not CHANGED_FRONT:
        print("rename: nenhum chunk do frontend alterado")
        return True
    contents = {}
    for path in FRONT:
        with open(path, "rb") as f:
            contents[path] = f.read()
    by_name = {os.path.basename(p): p for p in FRONT}

    # Fecho: alterados + quem os referencia, recursivamente.
    ref_pat = re.compile(rb"[A-Za-z0-9_.-]+-[A-Za-z0-9_-]{8}\.js")
    referrers = {}
    for name, path in by_name.items():
        for ref in {m.decode() for m in ref_pat.findall(contents[path])}:
            if ref in by_name and ref != name:
                referrers.setdefault(ref, set()).add(name)
    closure = {os.path.basename(p) for p in CHANGED_FRONT}
    queue = list(closure)
    while queue:
        for referrer in referrers.get(queue.pop(), ()):
            if referrer not in closure:
                closure.add(referrer)
                queue.append(referrer)

    # Nomes novos, sem colidir com nenhum nome existente ou atribuído.
    taken = set(by_name)
    stem_of = {n: _stem(n)[0] for n in closure}
    rename = {}
    for name in sorted(closure):
        stem, old_hash = _stem(name)
        canonical = ref_pat.sub(
            lambda m: ((stem_of[m.group().decode()] + ".js").encode()
                       if m.group().decode() in stem_of else m.group()),
            contents[by_name[name]])
        salt = 0
        while True:
            digest = hashlib.sha256(
                canonical + (b"" if not salt else b"#" + str(salt).encode())
            ).digest()
            h = base64.urlsafe_b64encode(digest).decode().rstrip("=")[:8]
            candidate = f"{stem}-{h}.js"
            if h != old_hash and candidate not in taken:
                break
            salt += 1
        rename[name] = candidate
        taken.add(candidate)

    # Reescreve referências em todo o dist e no dist-server.
    ref_re = ref_pat
    scan = []
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "dist")):
        for fn in files:
            if fn.rsplit(".", 1)[-1] in ("js", "css", "html", "json",
                                         "webmanifest", "txt", "map"):
                scan.append(os.path.join(dirpath, fn))
    scan += SERVER
    for path in scan:
        with open(path, "rb") as f:
            data = f.read()
        new = ref_re.sub(
            lambda m: (rename[m.group().decode()].encode()
                       if m.group().decode() in rename else m.group()), data)
        if new != data:
            with open(path, "wb") as f:
                f.write(new)

    # Renomeia via nome temporário para nunca colidir no caminho.
    assets = os.path.dirname(FRONT[0])
    for old_name, new_name in rename.items():
        os.rename(os.path.join(assets, old_name),
                  os.path.join(assets, new_name + ".renaming"))
    for old_name, new_name in rename.items():
        os.rename(os.path.join(assets, new_name + ".renaming"),
                  os.path.join(assets, new_name))

    # Prova interna: nenhum nome antigo pode sobrar em referência.
    leftovers = []
    for path in scan:
        final = path
        base = os.path.basename(path)
        if base in rename:
            final = os.path.join(os.path.dirname(path), rename[base])
        with open(final, "rb") as f:
            data = f.read()
        if any(m.decode() in rename for m in ref_re.findall(data)):
            leftovers.append(final)
    if leftovers:
        print(f"ERRO: referências a nomes antigos sobraram em {leftovers}",
              file=sys.stderr)
        return False
    direct = sorted(os.path.basename(p) for p in CHANGED_FRONT)
    print(f"rename: {len(rename)} chunks com hash novo "
          f"({len(direct)} patchados + cascata de referências); "
          f"ex.: " + ", ".join(f"{n} -> {rename[n]}" for n in direct[:3]))
    return True



def verify_frontend_integrity():
    """Prova de integridade do frontend depois do rename.

    Toda referência a asset (imports, preload, HTML) precisa apontar
    para arquivo existente. Referência quebrada aqui é o que mistura
    chunks de versões diferentes no navegador e derruba a UI com TDZ
    em chunk compartilhado; melhor quebrar o build. Também grava
    dist/build-stamp.json para conferir de fora qual build está no ar
    (GET /build-stamp.json) sem depender do painel.
    """
    dist = os.path.join(ROOT, "dist")
    existing = set()
    for dirpath, _dirs, files in os.walk(dist):
        for fn in files:
            existing.add(os.path.relpath(os.path.join(dirpath, fn), dist))
    ref_pat = re.compile(r"(?:assets/|\./)([A-Za-z0-9_-]+-[A-Za-z0-9_-]{8}\.(?:js|css))")
    missing = {}
    for dirpath, _dirs, files in os.walk(dist):
        for fn in files:
            if fn.rsplit(".", 1)[-1] not in ("js", "css", "html", "json",
                                             "webmanifest", "txt"):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, encoding="utf-8", errors="ignore") as f:
                text = f.read()
            for ref in set(ref_pat.findall(text)):
                if f"assets/{ref}" not in existing and ref not in existing:
                    missing.setdefault(ref, []).append(
                        os.path.relpath(path, dist))
    if missing:
        for ref, where in sorted(missing.items())[:10]:
            print(f"ERRO: asset referenciado e ausente: {ref} "
                  f"(em {', '.join(where[:3])})", file=sys.stderr)
        return False
    with open(os.path.join(dist, "index.html"), "rb") as f:
        index_hash = hashlib.sha256(f.read()).hexdigest()[:16]
    stamp = {"patch": "subq", "indexHtmlSha256": index_hash,
             "assets": len(existing)}
    with open(os.path.join(dist, "build-stamp.json"), "w",
              encoding="utf-8") as f:
        json.dump(stamp, f)
    print(f"integridade do frontend: ok ({len(existing)} arquivos, "
          f"index {index_hash}); carimbo em /build-stamp.json")
    return True


def main():
    failed = []
    for files, anchor, replacement in PATCHES:
        hits = apply(files, anchor, replacement)
        print(f"{'ok ' if hits else 'FALHOU'} x{hits} {anchor[:70]}")
        if not hits:
            failed.append(anchor)
    for anchor, replacement in I18N:
        hits = apply(FRONT, anchor, replacement)
        print(f"{'ok ' if hits else 'FALHOU'} x{hits} i18n {anchor[:50]}")
        if not hits:
            failed.append(anchor)

    # Snapshot do catálogo (preset; a lista da tela não lê daqui, mas
    # mantém o dado coerente para quando o catálogo for ligado).
    snap = os.path.join(ROOT, "dist-server", "model-catalog",
                        "models-dev.snapshot.json")
    try:
        with open(snap, encoding="utf-8") as f:
            doc = json.load(f)
        providers = doc["providers"]
        assert isinstance(providers, dict) and "wallaby" in providers
    except Exception as e:
        print(f"ERRO: snapshot do catálogo inesperado em {snap}: {e}",
              file=sys.stderr)
        return 1
    if "subq" not in providers:
        providers["subq"] = {
            "id": "subq", "name": "SubQ", "env": ["SUBQ_API_KEY"],
            "npm": "@ai-sdk/openai-compatible",
            "api": "https://api.subq.ai/v1", "doc": "https://subq.ai/",
            "models": {
                "subq-savant-1.5": {"name": "Savant 1.5", "reasoning": True,
                                    "attachment": False,
                                    "modalities": {"input": ["text"]},
                                    "limit": {"context": 4000000}},
                "subq-savant-1.4": {"name": "Savant 1.4", "reasoning": True,
                                    "attachment": False,
                                    "modalities": {"input": ["text"]},
                                    "limit": {"context": 4000000}},
            },
        }
        with open(snap, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print("preset SubQ no snapshot do catálogo: ok")

    if failed:
        print(f"ERRO: {len(failed)} âncora(s) não encontrada(s); "
              "bundle mudou de forma, patch precisa de revisão.",
              file=sys.stderr)
        return 1
    if not rename_changed_chunks():
        return 1
    if not verify_frontend_integrity():
        return 1
    print("SubQ injetado no bundle: fleet + key kind + frontend")
    return 0


if __name__ == "__main__":
    sys.exit(main())
