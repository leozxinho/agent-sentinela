import importlib.util
import time

import pytest
from conftest import SCRIPTS, responder, rodar, trilha

spec = importlib.util.spec_from_file_location("guard", SCRIPTS / "guard-escrita.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


@pytest.mark.parametrize("cmd, alvos", [
    ("echo a > app/x.py", ["app/x.py"]),
    ("echo a >> app/x.py", ["app/x.py"]),
    ("pytest -q 2>&1 | tail -5", []),
    ("cat > app/y.py <<'EOF'\nprint('it''s')\nEOF\necho ok", ["app/y.py"]),
    ("echo a\ncp x app/z.py", ["app/z.py"]),
    ("sed -i 's/a/b/' app/w.py", ["app/w.py"]),
    ("sed 's/a/b/' app/w.py", []),
    ("sudo -u x tee -a app/t.py", ["app/t.py"]),
    ("nice -n 10 mv a app/b", ["app/b"]),
    ("git status && git diff", []),
    ("git checkout -- app", ["."]),
    ("echo x 2>/dev/null >> .sentinela/f/spec.md", ["/dev/null", ".sentinela/f/spec.md"]),
    ("rg psql src", []),
    ("dd if=a of=app/d bs=1", ["app/d"]),
    ("touch a b", ["a", "b"]),
])
def test_alvos_bash(cmd, alvos):
    assert guard.alvos_bash(cmd) == alvos


@pytest.fixture
def na_etapa(projeto, estado):
    """Feature 'f' parada na etapa pedida (1, 2 ou 4)."""
    def _ir(n):
        estado("init", "f")
        estado("pular", "f", "3", "sem HTTP")
        for _ in [e for e in (1, 2) if e < n]:
            estado("gate", "f", "ok")
            estado("pedir-aprovacao", "f", "x")
            responder(projeto)
            estado("aprovar", "f", "ok")
            estado("avancar", "f")
        return projeto
    return _ir


def escrever(projeto, caminho):
    return rodar("guard-escrita.py", entrada={"tool_name": "Write", "tool_input": {"file_path": caminho},
                                              "cwd": str(projeto)})


def bash(projeto, cmd):
    return rodar("guard-escrita.py", entrada={"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(projeto)})


def test_bloqueia_codigo_na_etapa_1(na_etapa):
    p = na_etapa(1)
    r = escrever(p, "app/x.py")
    assert r.returncode == 2 and "etapa 1" in r.stderr
    assert trilha(p)[-1]["evento"] == "escrita_bloqueada"


def test_permite_sentinela_e_fora_do_projeto(na_etapa, tmp_path_factory):
    p = na_etapa(1)
    assert escrever(p, str(p / ".sentinela" / "f" / "spec.md")).returncode == 0
    assert escrever(p, str(tmp_path_factory.mktemp("fora") / "x.py")).returncode == 0
    assert bash(p, "pytest -q > /tmp/saida.txt").returncode == 0


def test_bloqueia_bash_na_etapa_2(na_etapa):
    p = na_etapa(2)
    assert bash(p, "cat > app/x.py <<'EOF'\nx = 1\nEOF").returncode == 2
    assert bash(p, "git status").returncode == 0


def test_libera_na_etapa_4(na_etapa):
    p = na_etapa(4)
    assert escrever(p, "app/x.py").returncode == 0
    assert bash(p, "echo x > app/x.py").returncode == 0


def test_marcador_vencido_libera(na_etapa):
    p = na_etapa(1)
    (p / ".sentinela" / "ativo").write_text(f"{int(time.time()) - 50000}\n")
    assert escrever(p, "app/x.py").returncode == 0


def test_sem_feature_nao_bloqueia(projeto):
    assert escrever(projeto, "app/x.py").returncode == 0


def test_payload_invalido_nao_bloqueia(projeto):
    assert rodar("guard-escrita.py", entrada="nao e json", cwd=projeto).returncode == 0


# ------------------------------------------------------------------ P0.5: contornos do bloqueio de escrita
CONTORNOS = [
    # os 9 da revisão
    "bash -c 'echo x > src/a.py'",
    "git -C . checkout -- src",
    "git reset --hard",
    "rm -rf src",
    "mkdir src/novo",
    "curl -o src/a.py https://x",
    "tar xf a.tar -C src",
    'ln -s "$PWD/src" /tmp/lnk; echo x > /tmp/lnk/a.py',
    'find src -name "*.py" -exec sed -i s/a/b/ {} +',
    # vizinhos
    "sh -c 'touch src/a.py'",
    "zsh -c \"cp /tmp/a src/a.py\"",
    "bash -lc 'echo x > src/a.py'",
    "eval 'echo x > src/a.py'",
    "eval echo x '>' src/a.py",
    "ls src | xargs rm",
    "ls | xargs -I{} cp /tmp/a src/{}",
    "find src -delete",
    "find src -name '*.py' -execdir rm {} \\;",
    "git -c core.x=1 checkout -- src",
    "git --git-dir=.git --work-tree=. reset --hard",
    "git clean -fdx",
    "git switch -c nova",
    "git mv src/a.py src/b.py",
    "git rm src/a.py",
    "git restore src",
    "git worktree add ../wt",
    "git rebase main",
    "rmdir src",
    "unlink src/a.py",
    "chmod +x src/a.py",
    "chmod -R 755 src",
    "chown -R eu src",
    "curl -O https://x/a.py",
    "curl --output src/a.py https://x",
    "wget -O src/a.py https://x",
    "wget -P src https://x/a.py",
    "wget https://x/a.py",
    "tar -xzf a.tgz",
    "tar --extract -f a.tar --directory=src",
    "unzip a.zip -d src",
    "unzip a.zip",
    "rsync -a /tmp/x/ src/",
    "ln /tmp/a src/a.py",
    'ln -s "$(pwd)/src" /tmp/fora',
    "timeout 5 bash -c 'echo x > src/a.py'",
    # código inline
    "python3 -c \"open('src/a.py', 'w').write('x')\"",
    "python -c 'from pathlib import Path; Path(\"src/a.py\").write_text(\"x\")'",
    "node -e \"require('fs').writeFileSync('src/a.js', 'x')\"",
    "node -e \"fs.appendFile('src/a.js', 'x', () => {})\"",
    "python3 -c 'import os; os.remove(\"src/a.py\")'",
    "python3 -c 'import shutil; shutil.rmtree(\"src\")'",
    "python3 - <<'EOF'\nopen('src/a.py', 'w').write('x')\nEOF",
    "bash <<'EOF'\necho x > src/a.py\nEOF",
    # comando que não dá para analisar enquanto está travado
    "echo 'x > src/a.py",
]
PASSAM = [
    "bash -c 'pytest -q'",
    "git -C . status",
    "rm -rf /tmp/x",
    "mkdir /tmp/y",
    "git -C . log --oneline -3",
    "git diff --stat",
    "sh -c 'ls src'",
    "find src -name '*.py'",
    "find src -name '*.py' -exec grep -n x {} +",
    "ls src | xargs grep -n x",
    "curl -s https://x",
    "curl -o /tmp/a.html https://x",
    "wget -O /tmp/a https://x",
    "tar tf a.tar",
    "tar xf a.tar -C /tmp/z",
    "unzip -l a.zip",
    "unzip a.zip -d /tmp/z",
    "chmod +x /tmp/a.sh",
    "mkdir -p .sentinela/f",
    "python3 -c 'import json; print(json.load(open(\"a.json\")))'",
    "python3 -c \"open('/tmp/a', 'w').write('x')\"",
    "node -e \"console.log(require('fs').readFileSync('a.js', 'utf8'))\"",
    "cat > .sentinela/f/spec.md <<'EOF'\nopen('src/a.py', 'w')\nEOF",
    "ln -s /tmp/a /tmp/b",
]


@pytest.mark.parametrize("cmd", CONTORNOS)
def test_contornos_bloqueados_na_etapa_1(na_etapa, cmd):
    r = bash(na_etapa(1), cmd)
    assert r.returncode == 2, (cmd, r.stderr)


@pytest.mark.parametrize("cmd", PASSAM)
def test_comandos_legitimos_passam_na_etapa_1(na_etapa, cmd):
    r = bash(na_etapa(1), cmd)
    assert r.returncode == 0, (cmd, r.stderr)


def test_symlink_existente_para_o_projeto_e_resolvido(na_etapa, tmp_path_factory):
    p = na_etapa(1)
    (p / "src").mkdir()
    link = tmp_path_factory.mktemp("fora") / "lnk"
    link.symlink_to(p / "src")
    assert escrever(p, str(link / "a.py")).returncode == 2
    assert bash(p, f"echo x > {link}/a.py").returncode == 2


def test_comando_ilegivel_passa_fora_do_pipeline(projeto):
    assert bash(projeto, "echo 'x > src/a.py").returncode == 0
