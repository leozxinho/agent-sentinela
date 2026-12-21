"""custo.py: consumo de tokens das execuções do sentinela, a partir do transcrito local."""
import json

from conftest import rodar


def transcrito(pasta, turnos=3):
    pasta.mkdir(parents=True, exist_ok=True)
    linhas = []
    for i in range(turnos):
        linhas.append({"type": "assistant", "message": {
            "usage": {"input_tokens": 1, "cache_read_input_tokens": 1000 * (i + 1), "cache_creation_input_tokens": 10,
                      "output_tokens": 5},
            "content": [{"type": "tool_use", "id": f"t{i}", "name": "Bash", "input": {"command": f"cat arquivo{i}"}}]}})
        linhas.append({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{i}", "content": "x" * (7000 if i == 0 else 70)}]}})
    arq = pasta / "agent-abc.jsonl"
    arq.write_text("\n".join(json.dumps(x) for x in linhas) + "\n")
    arq.with_suffix(".meta.json").write_text(json.dumps({"agentType": "sentinela:sentinela"}))
    return arq


def test_transcrito_explicito(tmp_path):
    arq = transcrito(tmp_path / "s" / "subagents")
    r = rodar("custo.py", arq)
    assert r.returncode == 0, r.stdout
    assert "turnos 3 · base 1,011" in r.stdout and "relido 6,000" in r.stdout and "saída 15" in r.stdout
    maiores = r.stdout.split("pesaram:")[1].strip().splitlines()
    assert "cat arquivo0" in maiores[0]  # o resultado grande e lido cedo pesa mais


def test_descobre_execucoes_do_projeto(tmp_path):
    projeto = tmp_path / "meu_proj"
    projeto.mkdir()
    casa = tmp_path / "casa"
    slug = "".join(c if c.isalnum() else "-" for c in str(projeto.resolve()))
    transcrito(casa / ".claude" / "projects" / slug / "sessao1" / "subagents")
    r = rodar("custo.py", cwd=projeto, env={"HOME": str(casa)})
    assert r.returncode == 0 and "agent-abc.jsonl" in r.stdout, r.stdout
    vazio = tmp_path / "outro"
    vazio.mkdir()
    assert rodar("custo.py", cwd=vazio, env={"HOME": str(casa)}).returncode == 2
