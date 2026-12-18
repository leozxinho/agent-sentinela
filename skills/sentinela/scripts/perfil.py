#!/usr/bin/env python3
"""Perfil de mentoria do sentinela (nomes da dupla), usado pelo steering do sentinela.

Uso:
  perfil.py ler                              JSON: {"onboarded", "user_name", "agent_name", "dynamic"}
  perfil.py salvar "<user_name>" "<agent_name>"
  perfil.py apagar                           refaz o onboarding na próxima sessão

Arquivo: $SENTINELA_PERFIL ou ~/.mentor-agent/profile.json (vale para todos os projetos), no formato
{"user_name": ..., "agent_name": ..., "dynamic": "junior_human_and_senior_20y_mentor"}.
Um profile.json criado à mão nesse formato é aceito.
Nomes: 1 a 40 caracteres; letras, números, espaço, ponto, hífen e sublinhado.
Saída: 0 ok | 2 uso inválido ou nome inválido.
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

DINAMICA = "junior_human_and_senior_20y_mentor"
NOME = re.compile(r"^[\w][\w .-]{0,39}$")


def arquivo():
    return Path(os.environ.get("SENTINELA_PERFIL") or Path.home() / ".mentor-agent" / "profile.json")


def ler():
    vazio = {"onboarded": False, "user_name": None, "agent_name": None, "dynamic": DINAMICA}
    try:
        dados = json.loads(arquivo().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vazio
    except (OSError, ValueError):
        return vazio | {"aviso": f"perfil ilegível em {arquivo()}; refaça com perfil.py salvar"}
    if not isinstance(dados, dict):
        return vazio
    u, a = dados.get("user_name"), dados.get("agent_name")
    ok = all(isinstance(n, str) and NOME.match(n) for n in (u, a))
    return {"onboarded": ok, "user_name": u if ok else None, "agent_name": a if ok else None,
            "dynamic": dados.get("dynamic") or DINAMICA}


def main():
    args = sys.argv[1:]
    if args == ["ler"]:
        print(json.dumps(ler(), ensure_ascii=False))
        return 0
    if args == ["apagar"]:
        arquivo().unlink(missing_ok=True)
        print("Perfil apagado: o onboarding volta na próxima sessão.")
        return 0
    if len(args) == 3 and args[0] == "salvar":
        nomes = [" ".join(n.split()) for n in args[1:]]
        for n in nomes:
            if not NOME.match(n):
                print(f"ERRO: nome inválido: {n!r} (1 a 40 caracteres: letras, números, espaço, . - _)")
                return 2
        destino = arquivo()
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix(".tmp")
        tmp.write_text(json.dumps({"user_name": nomes[0], "agent_name": nomes[1], "dynamic": DINAMICA,
                                   "salvo_em": datetime.now().astimezone().isoformat(timespec="seconds")},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, destino)
        print(json.dumps({"onboarded": True, "user_name": nomes[0], "agent_name": nomes[1], "dynamic": DINAMICA},
                         ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
