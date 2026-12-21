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
Saída: 0 APROVADO | 1 REPROVADO (há FALHA) | 2 nenhum manifesto.
"""
import json
import os
import re
import sys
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
    if not linha or linha.startswith(("-", "git+", "http")) or "://" in linha:
        return None
    m = re.match(r"([A-Za-z0-9][A-Za-z0-9._-]*)", linha)
    return m.group(1) if m else None


def manifestos_py(raiz):
    decl = {}
    for f in arquivos(raiz):
        base = os.path.basename(f)
        rel = os.path.relpath(f, raiz)
        if re.match(r"requirements.*\.(txt|in)$", base):
            for li in ler(f).splitlines():
                if (n := nome_req(li)):
                    decl.setdefault(norm(n), rel)
        elif base == "pyproject.toml":
            texto = ler(f)
            for bloco in re.findall(r"(?:^|\n)\s*(?:dependencies|dev|test|docs|[\w-]+)\s*=\s*\[(.*?)\]", texto, re.S):
                for n in re.findall(r"[\"']\s*([A-Za-z0-9][A-Za-z0-9._-]*)", bloco):
                    decl.setdefault(norm(n), rel)
            for sec in re.findall(r"\[tool\.poetry\.(?:group\.\w+\.)?(?:dev-)?dependencies\]\n(.*?)(?=\n\[|\Z)", texto, re.S):
                for n in re.findall(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*=", sec, re.M):
                    if n.lower() != "python":
                        decl.setdefault(norm(n), rel)
        elif base == "setup.cfg":
            m = re.search(r"install_requires\s*=\s*\n((?:[ \t]+.+\n?)+)", ler(f))
            for li in (m.group(1).splitlines() if m else []):
                if (n := nome_req(li)):
                    decl.setdefault(norm(n), rel)
    projeto = {norm(n) for n in re.findall(r"^name\s*=\s*[\"']([^\"']+)", ler(os.path.join(raiz, "pyproject.toml")), re.M)}
    return {k: v for k, v in decl.items() if k not in projeto}


def manifestos_js(raiz):
    decl = {}
    for f in arquivos(raiz):
        if os.path.basename(f) != "package.json":
            continue
        try:
            d = json.loads(ler(f))
        except ValueError:
            continue
        for chave in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            for n in d.get(chave) or {}:
                decl.setdefault(n, (os.path.relpath(f, raiz), chave))
    return decl


def locais_py(raiz):
    """Nomes de pacotes e módulos do próprio projeto (não são dependências)."""
    nomes = set()
    for f in arquivos(raiz):
        p = Path(os.path.relpath(f, raiz))
        if p.suffix == ".py":
            nomes.update(p.parts[:-1])
            nomes.add(p.stem)
    return nomes


def imports_py(raiz):
    usados = {}
    padrao = re.compile(r"^\s*(?:from\s+([A-Za-z_]\w*)[\w.]*\s+import|import\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_][\w.]*)*))",
                        re.M)
    for f in arquivos(raiz):
        if not f.endswith(".py"):
            continue
        linhas = ler(f).splitlines()
        for n, texto in enumerate(linhas, 1):
            m = padrao.match(texto)
            if not m:
                continue
            anterior = next((li.strip() for li in reversed(linhas[:n - 1]) if li.strip()), "")
            if anterior == "try:":  # import opcional (try/except ImportError): não é dependência obrigatória
                continue
            nomes = [m.group(1)] if m.group(1) else [x.strip().split(".")[0] for x in m.group(2).split(",")]
            for nome in nomes:
                usados.setdefault(nome, f"{os.path.relpath(f, raiz)}:{n}")
    return usados


def imports_js(raiz):
    usados = {}
    padrao = re.compile(r"(?:from\s+|import\s*\(\s*|require\(\s*|^\s*import\s+)[\"']([^\"'./][^\"']*)[\"']", re.M)
    for f in arquivos(raiz):
        if Path(f).suffix not in EXT_JS:
            continue
        texto = ler(f)
        for m in padrao.finditer(texto):
            alvo = m.group(1)
            if alvo.startswith(("node:", "@/", "~/", "#", "virtual:", "$")):
                continue
            partes = alvo.split("/")
            pacote = "/".join(partes[:2]) if alvo.startswith("@") else partes[0]
            if pacote in NODE_NATIVOS:
                continue
            linha = texto.count("\n", 0, m.start()) + 1
            usados.setdefault(pacote, f"{os.path.relpath(f, raiz)}:{linha}")
    return usados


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
    falhas, avisos = [], []
    fora = texto_fora_do_codigo(raiz)
    if py:
        stdlib = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}
        locais = locais_py(raiz)
        usados = imports_py(raiz)
        por_import = {}
        for dist in py:
            imp = PY_IMPORT.get(dist, dist.replace("-", "_"))
            por_import.setdefault(imp.lower(), dist)
        for nome, onde in sorted(usados.items()):
            if nome in stdlib or nome in locais or nome.lower() in por_import:
                continue
            falhas.append(f"{onde}: importa '{nome}', que não está declarado em nenhum manifesto Python")
        usados_min = {u.lower() for u in usados}
        for dist, arq in sorted(py.items()):
            imp = PY_IMPORT.get(dist, dist.replace("-", "_")).lower()
            if imp in usados_min or dist in PY_FERRAMENTA or dist.startswith(("types-", "pytest-")) \
                    or re.search(rf"(?<![\w-]){re.escape(dist)}(?![\w-])", fora.replace("_", "-")):
                continue
            avisos.append(f"{arq}: '{dist}' declarado e não usado (nenhum import, script ou configuração cita)")
    if js:
        usados = imports_js(raiz)
        for pacote, onde in sorted(usados.items()):
            if pacote not in js:
                falhas.append(f"{onde}: importa '{pacote}', que não está no package.json")
        for pacote, (arq, chave) in sorted(js.items()):
            if pacote in usados or pacote.startswith(JS_FERRAMENTA_PREFIXOS) or chave == "peerDependencies":
                continue
            if pacote.startswith("@types/") or pacote.lower() in fora:
                continue
            avisos.append(f"{arq} ({chave}): '{pacote}' declarado e não usado")
    for f in falhas:
        print(f"FALHA: {f}")
    for a in avisos:
        print(f"AVISO: {a}")
    print(f"Declaradas: {len(py) + len(js)} · falhas: {len(falhas)} · avisos: {len(avisos)}")
    print("REPROVADO" if falhas else "APROVADO")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
