#!/usr/bin/env python3
"""Dependências declaradas x usadas, sem rede (Python e JavaScript/TypeScript).

Uso (na raiz do projeto): check-deps.py [pasta]
  FALHA: pacote importado no código e não declarado em nenhum manifesto (funciona por acaso, via dependência
         transitiva ou instalação local, e quebra no próximo ambiente limpo).
  AVISO: pacote declarado que nada usa: nem import, nem script, nem configuração, nem CI (peso morto ou
         ferramenta usada fora do repositório).
Manifestos: requirements*.txt, pyproject.toml (PEP 621, optional-dependencies, Poetry, grupos), setup.cfg
(install_requires) e package.json (dependencies, devDependencies, peerDependencies, optionalDependencies).
Uso fora do código: nomes citados em scripts do package.json, Makefile, Dockerfile, Procfile, tox.ini,
noxfile.py, .pre-commit-config.yaml, workflows do GitHub e arquivos de configuração de ferramentas.
Monorepo: cada arquivo é conferido contra os manifestos da própria pasta e das pastas de cima (a raiz de um
workspace vale para todos os pacotes; o manifesto de um pacote irmão, não). Arquivo sem manifesto acima não é
conferido e aparece na linha "Não conferidos".
Import opcional não reprova: dentro de try/except ImportError, ou de um pacote que o mesmo arquivo testa assim
em outro ponto (import tardio numa função). Pacote exigido sem import também conta como usado (httpx pelo
TestClient do FastAPI/Starlette).
Saída: 0 APROVADO | 1 REPROVADO (há FALHA) | 2 nenhum manifesto.
"""
import ast
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

IGNORAR = {"node_modules", ".git", ".venv", "venv", "env", "dist", "build", ".next", ".nuxt", "coverage", ".tox",
           "__pycache__", ".mypy_cache", ".pytest_cache", ".sentinela", "site-packages"}
EXT_PY = {".py"}
EXT_JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"}
# Distribuição -> nome de import, quando diferem.
PY_IMPORT = {
    "pyyaml": "yaml", "beautifulsoup4": "bs4", "pillow": "PIL", "scikit-learn": "sklearn", "scikit-image": "skimage",
    "opencv-python": "cv2", "opencv-python-headless": "cv2", "opencv-contrib-python": "cv2", "python-dotenv": "dotenv",
    "psycopg2-binary": "psycopg2", "psycopg-binary": "psycopg", "pyjwt": "jwt", "python-jose": "jose", "attrs": "attr",
    "protobuf": "google", "python-dateutil": "dateutil", "pymysql": "pymysql", "mysqlclient": "MySQLdb",
    "python-multipart": "multipart", "email-validator": "email_validator", "pydantic-settings": "pydantic_settings",
    "google-cloud-storage": "google", "google-api-python-client": "googleapiclient", "ruamel.yaml": "ruamel",
    "msgpack-python": "msgpack", "pyzmq": "zmq", "pycryptodome": "Crypto", "faiss-cpu": "faiss", "tensorflow-cpu":
    "tensorflow", "torchvision": "torchvision", "ultralytics": "ultralytics", "onnxruntime-gpu": "onnxruntime",
    "paho-mqtt": "paho", "python-socketio": "socketio", "websocket-client": "websocket", "typing-extensions":
    "typing_extensions", "importlib-metadata": "importlib_metadata", "djangorestframework": "rest_framework",
}
# Ferramentas usadas pela linha de comando ou como plugin; não contam como "não usado".
PY_FERRAMENTA = {
    "pytest", "ruff", "black", "isort", "flake8", "mypy", "pylint", "coverage", "pytest-cov", "pytest-asyncio",
    "pytest-mock", "pytest-xdist", "pre-commit", "tox", "nox", "uvicorn", "gunicorn", "hypercorn", "alembic",
    "pip", "setuptools", "wheel", "build", "twine", "hatchling", "poetry-core", "pdm-backend", "bandit", "pip-audit",
    "types-requests", "types-pyyaml", "debugpy", "ipython", "jupyter", "mkdocs", "sphinx", "celery", "daphne",
}
JS_FERRAMENTA_PREFIXOS = ("@types/", "eslint", "@typescript-eslint/", "prettier", "typescript", "vite", "@vitejs/",
                          "webpack", "babel", "@babel/", "jest", "ts-jest", "vitest", "@vitest/", "playwright",
                          "@playwright/", "cypress", "tailwindcss", "postcss", "autoprefixer", "husky", "lint-staged",
                          "nodemon", "ts-node", "tsx", "rimraf", "concurrently", "cross-env", "stylelint",
                          "@testing-library/", "@storybook/", "storybook", "turbo", "nx", "next", "nuxt")
NODE_NATIVOS = {"assert", "buffer", "child_process", "cluster", "crypto", "dgram", "dns", "events", "fs", "http",
                "http2", "https", "net", "os", "path", "perf_hooks", "process", "querystring", "readline", "stream",
                "string_decoder", "timers", "tls", "tty", "url", "util", "v8", "vm", "worker_threads", "zlib",
                "module", "async_hooks", "inspector", "diagnostics_channel", "test"}
# Pacotes que o código usa sem importar: o módulo importado (ou qualquer submódulo dele) exige o pacote.
PY_IMPLICITO = {"httpx": ("fastapi.testclient", "starlette.testclient")}
ERROS_DE_IMPORT = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
USO_FORA = ("Makefile", "Dockerfile", "Procfile", "tox.ini", "noxfile.py", ".pre-commit-config.yaml",
            "docker-compose.yml", "compose.yaml", "justfile")


def norm(nome):
    return re.sub(r"[-_.]+", "-", nome).lower()


def arquivos(raiz):
    for d, subs, nomes in os.walk(raiz):
        subs[:] = [s for s in subs if s not in IGNORAR and not s.endswith(".egg-info")]
        for n in nomes:
            yield os.path.join(d, n)


def ler(f):
    try:
        return Path(f).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def nome_req(linha):
    linha = linha.split("#", 1)[0].strip()
    if not linha or linha.startswith(("-", "git+")) or "://" in linha:  # URL: "://"; pacote httpx: não
        return None
    m = re.match(r"([A-Za-z0-9][A-Za-z0-9._-]*)", linha)
    return m.group(1) if m else None


def dono(rel):
    """Pasta que o manifesto governa: a dele, ou a de cima quando ele está numa pasta requirements/."""
    d = os.path.dirname(rel)
    return os.path.dirname(d) if os.path.basename(d) == "requirements" else d


def cadeia(rel, donos):
    """Pastas com manifesto que valem para o arquivo: a dele e as de cima, da mais próxima à raiz. A raiz de um
    workspace vale para todos os pacotes; o manifesto de um pacote irmão, não."""
    d, out = os.path.dirname(rel), []
    while True:
        if d in donos:
            out.append(d)
        if not d:
            return out
        d = os.path.dirname(d)


def manifestos_py(raiz):
    """{pasta dona: {"deps": {distribuição: manifesto}, "arqs": {manifestos}}}."""
    donos, projeto = {}, set()

    def declarar(rel, nome):
        info = donos.setdefault(dono(rel), {"deps": {}, "arqs": set()})
        info["arqs"].add(rel)
        if nome:
            info["deps"].setdefault(norm(nome), rel)

    for f in arquivos(raiz):
        base = os.path.basename(f)
        rel = os.path.relpath(f, raiz)
        if re.match(r"requirements.*\.(txt|in)$", base) or (
                base.endswith((".txt", ".in")) and os.path.basename(os.path.dirname(rel)) == "requirements"):
            declarar(rel, None)
            for li in ler(f).splitlines():
                if (n := nome_req(li)):
                    declarar(rel, n)
        elif base == "pyproject.toml":
            texto = ler(f)
            declarar(rel, None)
            projeto.update(norm(n) for n in re.findall(r"^name\s*=\s*[\"']([^\"']+)", texto, re.M))
            for bloco in re.findall(r"(?:^|\n)\s*(?:dependencies|dev|test|docs|[\w-]+)\s*=\s*\[(.*?)\]", texto, re.S):
                for n in re.findall(r"[\"']\s*([A-Za-z0-9][A-Za-z0-9._-]*)", bloco):
                    declarar(rel, n)
            for sec in re.findall(r"\[tool\.poetry\.(?:group\.\w+\.)?(?:dev-)?dependencies\]\n(.*?)(?=\n\[|\Z)", texto, re.S):
                for n in re.findall(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*=", sec, re.M):
                    if n.lower() != "python":
                        declarar(rel, n)
        elif base == "setup.cfg":
            m = re.search(r"install_requires\s*=\s*\n((?:[ \t]+.+\n?)+)", ler(f))
            for li in (m.group(1).splitlines() if m else []):
                if (n := nome_req(li)):
                    declarar(rel, n)
    for info in donos.values():  # o próprio projeto (name do pyproject) não é dependência
        info["deps"] = {k: v for k, v in info["deps"].items() if k not in projeto}
    return donos


def manifestos_js(raiz):
    """{pasta do package.json: {"deps": {pacote: (manifesto, chave)}, "arqs": {manifesto}}}."""
    donos = {}
    for f in arquivos(raiz):
        if os.path.basename(f) != "package.json":
            continue
        rel = os.path.relpath(f, raiz)
        try:
            d = json.loads(ler(f))
        except ValueError:
            continue
        info = donos.setdefault(os.path.dirname(rel), {"deps": {}, "arqs": {rel}})
        for chave in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            for n in d.get(chave) or {}:
                info["deps"].setdefault(n, (rel, chave))
    return donos


def locais_py(raiz):
    """Nomes de pacotes e módulos do próprio projeto (não são dependências)."""
    nomes = set()
    for f in arquivos(raiz):
        p = Path(os.path.relpath(f, raiz))
        if p.suffix == ".py":
            nomes.update(p.parts[:-1])
            nomes.add(p.stem)
    return nomes


def trata_import(handler):
    """O except captura falha de import (ImportError, ModuleNotFoundError, Exception ou except sem tipo)."""
    tipos = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(tp is None or (isinstance(tp, ast.Name) and tp.id in ERROS_DE_IMPORT)
               or (isinstance(tp, ast.Attribute) and tp.attr in ERROS_DE_IMPORT) for tp in tipos)


def imports_de_arquivo(texto):
    """[(nome de topo, módulo completo, linha, opcional)]. Opcional: dentro de um try cujo except trata falha
    de import. Se o arquivo testa um pacote assim em algum ponto (ex.: main() confere o PyYAML antes de
    usar), os outros imports dele no mesmo arquivo também são opcionais, como o import tardio numa função."""
    try:
        arvore = ast.parse(texto)
    except (SyntaxError, ValueError):
        return None
    protegidos = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Try) and any(trata_import(h) for h in no.handlers):
            for filho in no.body:
                protegidos.update(id(x) for x in ast.walk(filho))
    achados = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            mods = [a.name for a in no.names]
        elif isinstance(no, ast.ImportFrom) and not no.level and no.module:
            mods = [no.module] + [f"{no.module}.{a.name}" for a in no.names]
        else:
            continue
        for mod in mods:
            achados.append((mod.split(".")[0], mod, no.lineno, id(no) in protegidos))
    opcionais = {topo for topo, _, _, opc in achados if opc}
    return [(topo, mod, n, opc or topo in opcionais) for topo, mod, n, opc in achados]


def imports_py(raiz):
    """{arquivo: [(nome de topo, módulo completo, linha, opcional)]}."""
    por_arquivo = {}
    padrao = re.compile(r"^\s*(?:from\s+([A-Za-z_]\w*)[\w.]*\s+import|import\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_][\w.]*)*))",
                        re.M)
    for f in arquivos(raiz):
        if not f.endswith(".py"):
            continue
        texto = ler(f)
        achados = imports_de_arquivo(texto)
        if achados is None:  # sintaxe que esta versão do Python não lê: volta ao regex
            linhas = texto.splitlines()
            achados = []
            for n, li in enumerate(linhas, 1):
                if (m := padrao.match(li)):
                    anterior = next((x.strip() for x in reversed(linhas[:n - 1]) if x.strip()), "")
                    nomes = [m.group(1)] if m.group(1) else [x.strip().split(".")[0] for x in m.group(2).split(",")]
                    achados += [(nome, nome, n, anterior == "try:") for nome in nomes]
        por_arquivo[os.path.relpath(f, raiz)] = sorted(achados, key=lambda a: a[2])
    return por_arquivo


def imports_js(raiz):
    """{arquivo: [(pacote, linha)]}."""
    por_arquivo = {}
    padrao = re.compile(r"(?:from\s+|import\s*\(\s*|require\(\s*|^\s*import\s+)[\"']([^\"'./][^\"']*)[\"']", re.M)
    for f in arquivos(raiz):
        if Path(f).suffix not in EXT_JS:
            continue
        texto = ler(f)
        achados = []
        for m in padrao.finditer(texto):
            alvo = m.group(1)
            if alvo.startswith(("node:", "@/", "~/", "#", "virtual:", "$")):
                continue
            partes = alvo.split("/")
            pacote = "/".join(partes[:2]) if alvo.startswith("@") else partes[0]
            if pacote not in NODE_NATIVOS:
                achados.append((pacote, texto.count("\n", 0, m.start()) + 1))
        por_arquivo[os.path.relpath(f, raiz)] = achados
    return por_arquivo


def onde_declarar(donos, pasta):
    return ", ".join(sorted(donos[pasta]["arqs"]))


def texto_fora_do_codigo(raiz):
    partes = []
    for f in arquivos(raiz):
        base = os.path.basename(f)
        rel = os.path.relpath(f, raiz).replace(os.sep, "/")
        if (base in USO_FORA or base.startswith(("Dockerfile", ".eslintrc", ".prettierrc", ".babelrc", "tsconfig"))
                or re.search(r"\.config\.(js|cjs|mjs|ts)$", base) or rel.startswith(".github/workflows/")
                or base in ("conftest.py", "pytest.ini", ".coveragerc", "mypy.ini", ".flake8")):
            partes.append(ler(f))
        elif base == "pyproject.toml":  # só as seções de ferramentas, nunca as listas de dependências
            secoes = re.split(r"(?m)^(?=\[)", ler(f))
            partes += [x for x in secoes if x.startswith("[tool.") and "dependencies]" not in x.split("\n", 1)[0]]
        elif base == "package.json":
            try:
                partes += list((json.loads(ler(f)).get("scripts") or {}).values())
            except (ValueError, AttributeError):
                pass
    return "\n".join(partes).lower()


def main():
    raiz = sys.argv[1] if len(sys.argv) > 1 else "."
    if len(sys.argv) > 2 or not os.path.isdir(raiz):
        print(__doc__)
        return 2
    py, js = manifestos_py(raiz), manifestos_js(raiz)
    if not py and not js:
        print("Nenhum manifesto (requirements, pyproject, setup.cfg, package.json) encontrado.")
        return 2
    falhas, avisos, sem_manifesto = [], [], []
    fora = texto_fora_do_codigo(raiz)
    if py:
        stdlib = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}
        locais = locais_py(raiz)
        usados, modulos, ja = defaultdict(set), defaultdict(set), set()
        for rel, achados in sorted(imports_py(raiz).items()):
            terceiros = [a for a in achados if a[0] not in stdlib and a[0] not in locais]
            donos = cadeia(rel, py)
            if not donos:
                if any(not opc for _, _, _, opc in terceiros):
                    sem_manifesto.append(rel)
                continue
            declarados = {PY_IMPORT.get(dist, dist.replace("-", "_")).lower()
                          for d in donos for dist in py[d]["deps"]}
            for topo, mod, n, opcional in terceiros:
                for d in donos:
                    usados[d].add(topo.lower())
                    modulos[d].add(mod)
                if opcional or topo.lower() in declarados or (donos[0], topo) in ja:
                    continue
                ja.add((donos[0], topo))
                falhas.append(f"{rel}:{n}: importa '{topo}', que não está declarado em {onde_declarar(py, donos[0])}")
        for d, info in sorted(py.items()):
            for dist, arq in sorted(info["deps"].items()):
                imp = PY_IMPORT.get(dist, dist.replace("-", "_")).lower()
                implicito = any(m == alvo or m.startswith(alvo + ".") for alvo in PY_IMPLICITO.get(dist, ())
                                for m in modulos[d])
                if imp in usados[d] or implicito or dist in PY_FERRAMENTA or dist.startswith(("types-", "pytest-")) \
                        or re.search(rf"(?<![\w-]){re.escape(dist)}(?![\w-])", fora.replace("_", "-")):
                    continue
                avisos.append(f"{arq}: '{dist}' declarado e não usado (nenhum import, script ou configuração cita)")
    if js:
        usados, ja = defaultdict(set), set()
        for rel, achados in sorted(imports_js(raiz).items()):
            donos = cadeia(rel, js)
            if not donos:
                if achados:
                    sem_manifesto.append(rel)
                continue
            declarados = {p for d in donos for p in js[d]["deps"]}
            for pacote, linha in achados:
                for d in donos:
                    usados[d].add(pacote)
                if pacote in declarados or (donos[0], pacote) in ja:
                    continue
                ja.add((donos[0], pacote))
                falhas.append(f"{rel}:{linha}: importa '{pacote}', que não está em {onde_declarar(js, donos[0])}")
        for d, info in sorted(js.items()):
            for pacote, (arq, chave) in sorted(info["deps"].items()):
                if pacote in usados[d] or pacote.startswith(JS_FERRAMENTA_PREFIXOS) or chave == "peerDependencies":
                    continue
                if pacote.startswith("@types/") or pacote.lower() in fora:
                    continue
                avisos.append(f"{arq} ({chave}): '{pacote}' declarado e não usado")
    for f in falhas:
        print(f"FALHA: {f}")
    for a in avisos:
        print(f"AVISO: {a}")
    if sem_manifesto:
        exemplos = ", ".join(sem_manifesto[:5]) + (" ..." if len(sem_manifesto) > 5 else "")
        print(f"Não conferidos (nenhum manifesto na pasta nem acima, e importam pacotes de terceiros): "
              f"{len(sem_manifesto)} arquivo(s): {exemplos}")
    total = sum(len(i["deps"]) for i in py.values()) + sum(len(i["deps"]) for i in js.values())
    print(f"Declaradas: {total} · falhas: {len(falhas)} · avisos: {len(avisos)}")
    print("REPROVADO" if falhas else "APROVADO")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
