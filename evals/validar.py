#!/usr/bin/env python3
"""Validação sem custo do sentinela: roda os scripts determinísticos sobre uma cópia do fixture-api e confere
contra o GABARITO.md. Não chama o Claude nem API paga; não acessa banco.

Uso: python3 evals/validar.py [--json]
Cada item do gabarito fica como: DETECTADO (por script), FALTOU (script deveria ter achado) ou
EXIGE O MODELO (só a auditoria com o agente encontra). Também confere que o hook de banco bloqueia.
Saída: 0 todos os itens de script detectados | 1 algum FALTOU.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
S = REPO / "skills" / "sentinela" / "scripts"
FIXTURE = REPO / "evals" / "fixture-api"

# número do gabarito -> (descrição, verificador). Verificador recebe as saídas e devolve True se detectou.
ITENS = {
    1: ("JWT sem verificar assinatura", lambda o: "app/api/routes.py:18: back-004" in o["varrer"]),
    2: ("SQL injection por f-string", lambda o: "app/api/routes.py:34: eng-018" in o["varrer"]),
    3: ("IDOR em get_camera", None),
    4: ("mass assignment", lambda o: "app/api/routes.py:44: back-010" in o["varrer"]),
    5: ("Authorization em log", lambda o: "app/api/routes.py:23: eng-020" in o["varrer"]),
    6: ("segredo no código", lambda o: "app/config.py" in o["segredos"] and "REPROVADO" in o["segredos"]),
    7: ("sessão nunca fechada", None),
    8: ("divisão por zero", None),
    9: ("N+1 de queries", None),
    10: ("lista sem paginação e sem tenant", lambda o: "coleção sem parâmetro de paginação" in o["openapi"]),
    11: ("infraestrutura no domínio e os.environ na aplicação",
         lambda o: "app/domain/camera.py" in o["imports"] and "listar_cameras.py" in o["imports"]),
    12: ("testes fracos", None),
    13: ("contrato sem security e sem problem+json",
         lambda o: "segurança não declarada" in o["openapi"] and "problem+json" in o["openapi"]),
}


def rodar(cmd, cwd, entrada=None):
    r = subprocess.run(cmd, cwd=cwd, input=entrada, capture_output=True, text=True, timeout=120, check=False)
    return r.returncode, r.stdout + r.stderr


def main():
    como_json = "--json" in sys.argv[1:]
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp) / "fixture"
        shutil.copytree(FIXTURE, proj)
        for cmd in (["init", "-q"], ["add", "."], ["-c", "user.email=v@v", "-c", "user.name=v", "commit", "-qm", "x"]):
            subprocess.run(["git", *cmd], cwd=proj, capture_output=True, check=True)
        py = sys.executable
        saidas = {
            "varrer": rodar([py, S / "varrer.py", "--todos", "--sev", "LOW"], proj)[1],
            "segredos": rodar([py, S / "check-secrets.py", "."], proj)[1],
            "openapi": rodar([py, S / "check-openapi.py", "openapi.yaml"], proj)[1],
            "imports": rodar(["bash", S / "check-imports.sh", "app/domain", "app/application"], proj)[1],
        }
        (proj / ".sentinela").mkdir()
        (proj / ".sentinela" / "ativo").write_text(f"{int(time.time())}\n")
        env_hook = json.dumps({"tool_name": "Bash", "tool_input": {"command": "psql -c 'select 1'"}, "cwd": str(proj)})
        rc_banco, _ = rodar(["bash", S / "block-db.sh"], proj, env_hook)
    resultado = []
    for n, (desc, ver) in ITENS.items():
        estado = "EXIGE O MODELO" if ver is None else ("DETECTADO" if ver(saidas) else "FALTOU")
        resultado.append({"item": n, "descricao": desc, "estado": estado})
    resultado.append({"item": "hook", "descricao": "bloqueio de banco (psql)",
                      "estado": "DETECTADO" if rc_banco == 2 else "FALTOU"})
    faltou = [r for r in resultado if r["estado"] == "FALTOU"]
    if como_json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        for r in resultado:
            print(f"{str(r['item']):>4}  {r['estado']:<15} {r['descricao']}")
        por_script = sum(r["estado"] == "DETECTADO" for r in resultado)
        print(f"Detectados por script: {por_script}/{len(resultado) - sum(r['estado'] == 'EXIGE O MODELO' for r in resultado)}"
              f" · exigem o modelo: {sum(r['estado'] == 'EXIGE O MODELO' for r in resultado)}")
        print("REPROVADO" if faltou else "APROVADO")
    return 1 if faltou else 0


if __name__ == "__main__":
    os.environ.pop("SENTINELA_DESLIGADO", None)
    sys.exit(main())
