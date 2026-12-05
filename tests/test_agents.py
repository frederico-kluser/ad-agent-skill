"""Orquestração (`ad.py agents`): todo pedido vira um time de subagentes com validadores independentes.

Prova que (1) os dados de data/agents.json são coerentes (papéis, tarefas, comandos e evidência existem),
(2) o time é determinístico e expande um brief por rede onde o papel é por rede, (3) a política de texto de IA
de cada canal decide se o redator escreve, faz rascunho ou só roteiro, (4) validadores nunca recebem o papel de
quem escreve e (5) a CLI devolve erros limpos."""

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AD = str(ROOT / "scripts" / "ad.py")
sys.path.insert(0, str(ROOT / "scripts"))

from adlib import agents, cli, kb  # noqa: E402

DATA = json.loads((ROOT / "data" / "agents.json").read_text(encoding="utf-8"))
KB_IDS = {i["id"] for i in json.loads((ROOT / "data" / "kb.json").read_text(encoding="utf-8"))["items"]}
INTERNAL_SLOTS = {"LINT_PLATFORM", "TITLE_PLATFORM", "PERSONA", "AI_TEXT", "AI_TEXT_STEP", "CHANNEL_KB"}


def ad(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("OPENROUTER_API_KEY", None)
    r = subprocess.run([sys.executable, AD, *args], capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), env=env, timeout=60)
    return r.returncode, r.stdout, r.stderr


def subcommands() -> set[str]:
    parser = cli.build_parser()
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    return set(sub.choices)


class AgentsDataTests(unittest.TestCase):
    def test_every_task_uses_existing_roles_and_ends_with_validators(self):
        bad = []
        for tid, task in DATA["tasks"].items():
            if not task["stages"]:
                bad.append((tid, "sem estágios"))
                continue
            for st in task["stages"]:
                if not st["roles"]:
                    bad.append((tid, st["title"], "estágio vazio"))
                for rid in st["roles"]:
                    if rid not in DATA["roles"]:
                        bad.append((tid, "papel inexistente", rid))
                for rid in st.get("optional", {}):
                    if rid not in st["roles"]:
                        bad.append((tid, "opcional fora do estágio", rid))
            last = {DATA["roles"][r]["kind"] for r in task["stages"][-1]["roles"] if r in DATA["roles"]}
            if last != {"validator"}:
                bad.append((tid, "o último estágio precisa ser só de validadores", sorted(last)))
            kinds = {DATA["roles"][r]["kind"] for st in task["stages"] for r in st["roles"] if r in DATA["roles"]}
            if kinds != {"worker", "validator"}:
                bad.append((tid, "toda tarefa precisa de trabalhador e validador", sorted(kinds)))
        self.assertFalse(bad, bad)

    def test_validators_never_share_a_stage_with_workers(self):
        for tid, task in DATA["tasks"].items():
            for st in task["stages"]:
                kinds = {DATA["roles"][r]["kind"] for r in st["roles"]}
                self.assertEqual(len(kinds), 1, f"{tid}/{st['title']}: estágio mistura quem escreve com quem valida")

    def test_roles_are_complete_and_commands_exist_in_the_cli(self):
        cmds = subcommands()
        bad = []
        for rid, role in DATA["roles"].items():
            for field in ("name", "kind", "goal", "inputs", "steps", "commands", "deliver", "accept", "forbid"):
                if field not in role:
                    bad.append((rid, "campo ausente", field))
            if role.get("kind") not in ("worker", "validator"):
                bad.append((rid, "kind", role.get("kind")))
            if not role.get("accept") or not role.get("forbid") or not role.get("steps"):
                bad.append((rid, "accept/forbid/steps vazios"))
            for c in role.get("commands", []):
                if c.split()[0] not in cmds:
                    bad.append((rid, "comando inexistente na CLI", c))
            for step in role.get("steps", []):
                for c in re.findall(r"`([a-z][a-z-]*)(?: [^`]*)?`", step):
                    if c not in cmds:
                        bad.append((rid, "passo cita comando inexistente", c))
        self.assertFalse(bad, bad)

    def test_validator_gates_cover_every_validator_role(self):
        validators = {rid for rid, r in DATA["roles"].items() if r["kind"] == "validator"}
        self.assertEqual(validators, set(DATA["gates"]))
        for line in DATA["conflict_order"]:
            self.assertTrue(any(v in line for v in validators), line)

    def test_principles_cite_existing_kb_items(self):
        for p in DATA["principles"]:
            self.assertTrue(p["kb"], p["id"])
            for k in p["kb"]:
                self.assertIn(k, KB_IDS, f"princípio {p['id']} cita item inexistente {k}")

    def test_platform_channels_and_personas_exist(self):
        channels = kb.load("channels")["channels"]
        platforms = set(kb.load("platforms")["platforms"])
        for plat, cid in DATA["platform_channels"].items():
            self.assertIn(plat, platforms)
            self.assertIn(cid, channels)
            self.assertEqual(channels[cid]["platform"], plat)
        self.assertIn("generic", DATA["personas"])
        for key in DATA["personas"]:
            self.assertTrue(key in platforms or key in channels or key in {c["kind"] for c in channels.values()} or key in ("marketplace", "event"), key)


class BuildTeamTests(unittest.TestCase):
    def test_post_for_two_networks_expands_per_platform_roles(self):
        team = agents.build_team("post", agents.resolve_targets(["linkedin", "hn"]))
        ids = [b["id"] for st in team["stages"] for b in st["briefs"]]
        self.assertEqual(team["counts"], {"workers": 8, "validators": 6, "subagents": 14})
        for role in ("titulos", "redator", "v-cetico", "v-regras"):
            self.assertEqual(sum(1 for i in ids if i.split(".", 1)[1].split("@")[0] == role), 2, role)
        self.assertNotIn("estrategista", " ".join(ids), "com redes escolhidas o estrategista é opcional e sai do time")
        self.assertEqual(len(ids), len(set(ids)))

    def test_without_networks_the_strategist_joins_and_briefs_say_they_repeat(self):
        team = agents.build_team("post", [])
        roles = [b["role"] for b in team["stages"][0]["briefs"]]
        self.assertEqual(roles, ["fatos", "estrategista"])
        self.assertTrue(team["per_platform_pending"])
        redator = next(b for st in team["stages"] for b in st["briefs"] if b["role"] == "redator")
        self.assertIn("o agente principal repete este brief para cada rede", redator["prompt"])

    def test_team_is_deterministic(self):
        a = agents.build_team("campanha", agents.resolve_targets(["linkedin", "tabnews"]), "lançar a v2", None)
        b = agents.build_team("campanha", agents.resolve_targets(["linkedin", "tabnews"]), "lançar a v2", None)
        self.assertEqual(json.dumps(a, ensure_ascii=False, sort_keys=True), json.dumps(b, ensure_ascii=False, sort_keys=True))

    def test_ai_text_policy_decides_what_the_writer_delivers(self):
        def redator(target):
            team = agents.build_team("post", agents.resolve_targets([target]))
            return next(b["prompt"] for st in team["stages"] for b in st["briefs"] if b["role"] == "redator")

        self.assertIn("NÃO escreva o texto final", redator("hn"))          # HN proíbe texto de IA
        self.assertIn("tolerada", redator("linkedin"))                      # LinkedIn: assistido, com voz própria
        channels = kb.load("channels")["channels"]
        unverified = sorted(cid for cid, c in channels.items() if c["ai_text"]["status"] == "nao-verificada")
        self.assertTrue(unverified, "o teste precisa de ao menos um canal com política não verificada")
        self.assertIn("RASCUNHO", redator(unverified[0]))

    def test_validators_get_the_independence_note_and_workers_do_not(self):
        team = agents.build_team("revisao", agents.resolve_targets(["reddit"]))
        for st in team["stages"]:
            for b in st["briefs"]:
                if b["kind"] == "validator":
                    self.assertIn(agents.VALIDATOR_NOTE, b["prompt"], b["id"])
                else:
                    self.assertNotIn(agents.VALIDATOR_NOTE, b["prompt"], b["id"])

    def test_internal_slots_are_always_filled_and_user_slots_are_listed(self):
        team = agents.build_team("campanha", agents.resolve_targets(["x", "product-hunt"]), "lançamento", None)
        for st in team["stages"]:
            for b in st["briefs"]:
                left = set(re.findall(r"\{\{([A-Z_]+)\}\}", b["prompt"]))
                self.assertFalse(left & INTERNAL_SLOTS, (b["id"], left & INTERNAL_SLOTS))
                self.assertEqual(sorted(left), b["attach"], b["id"])
                self.assertNotIn("PEDIDO", left, "o pedido informado entra em todos os briefs")

    def test_title_briefs_use_a_platform_the_titles_command_accepts(self):
        from adlib import titles

        channels = sorted(kb.load("channels")["channels"])
        team = agents.build_team("titulos", agents.resolve_targets(channels + ["linkedin", "x", "hn"]))
        seen = set()
        for st in team["stages"]:
            for b in st["briefs"]:
                for plat in re.findall(r"titles (?:formulas|score candidatos\.txt) --platform ([a-z-]+)", b["prompt"]):
                    seen.add(plat)
                    self.assertEqual(titles.resolve_platform(plat), plat, (b["id"], plat))
        self.assertTrue({"tabnews", "product-hunt", "blog", "generic", "hn", "linkedin"} <= seen, seen)

    def test_skeptic_persona_follows_the_channel(self):
        team = agents.build_team("titulos", agents.resolve_targets(["hn", "tabnews"]))
        cet = {b["target"]: b["prompt"] for st in team["stages"] for b in st["briefs"] if b["role"] == "v-cetico"}
        self.assertIn(DATA["personas"]["hn"], cet["hn-show"])
        self.assertIn(DATA["personas"]["tabnews"], cet["tabnews"])

    def test_prompts_point_to_this_skill_cli(self):
        team = agents.build_team("duvida", [])
        prompt = team["stages"][0]["briefs"][0]["prompt"]
        self.assertIn((ROOT / "scripts" / "ad.py").as_posix(), prompt)
        self.assertTrue((ROOT / "scripts" / "ad.py").is_file())

    def test_duplicate_targets_collapse(self):
        targets = agents.resolve_targets(["linkedin", "linkedin-posts", "LinkedIn"])
        self.assertEqual([t["label"] for t in targets], ["linkedin-posts"])

    def test_profile_path_is_absolute_and_quoted_in_commands(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            prof = Path(d, "meu perfil.json")
            prof.write_text(json.dumps({"type": "oss-library", "goals": ["adoption"]}), encoding="utf-8")
            old = os.getcwd()
            os.chdir(d)
            try:
                team = agents.build_team("canais", [], profile="meu perfil.json")
            finally:
                os.chdir(old)
            text = "\n".join(b["prompt"] for st in team["stages"] for b in st["briefs"])
            self.assertIn(f'--profile "{prof.resolve().as_posix()}"', text)
            self.assertNotIn("--profile meu perfil.json", text)

    def test_youtube_targets_use_the_youtube_linter_titles_and_personas(self):
        targets = {t["label"]: t for t in agents.resolve_targets(["youtube", "youtube-shorts", "yt"])}
        self.assertEqual(set(targets), {"youtube", "youtube-shorts"})  # 'yt' é apelido da rede, que aponta para o canal youtube
        for label, target in targets.items():
            self.assertEqual(target["lint_platform"], "youtube", label)
            self.assertEqual(target["title_platform"], "youtube", label)
            self.assertEqual(target["persona"], DATA["personas"][label], label)
            self.assertEqual(target["ai_text"]["status"], "tolerada", label)

    def test_mastodon_titles_use_the_generic_profile(self):
        target = agents.resolve_targets(["mastodon-foss"])[0]
        self.assertEqual(target["title_platform"], "generic")


class AgentsCliTests(unittest.TestCase):
    def test_list_and_json(self):
        code, out, _ = ad("agents", "--list")
        self.assertEqual(code, 0)
        for tid in DATA["tasks"]:
            self.assertIn(tid, out)
        code, out, _ = ad("agents", "--task", "post", "--platform", "linkedin", "--platform", "hn", "--request", "lançar a v2", "--json")
        self.assertEqual(code, 0)
        team = json.loads(out)
        self.assertEqual(team["counts"]["subagents"], 14)

    def test_text_output_has_gates_loop_and_fallback(self):
        code, out, _ = ad("agents", "--task", "titulos", "--platform", "linkedin")
        self.assertEqual(code, 0)
        for marker in ("ESTÁGIO 1", "PORTÕES", "LAÇO", "CONFLITOS", "ENTREGA FINAL", "SEM FERRAMENTA DE SUBAGENTES", "POR QUE ASSIM"):
            self.assertIn(marker, out)

    def test_clean_errors(self):
        code, _, err = ad("agents")
        self.assertEqual(code, 2)
        self.assertIn("Erro: informe a tarefa", err)
        code, _, err = ad("agents", "--task", "foguete")
        self.assertEqual(code, 2)
        self.assertIn("tarefa desconhecida", err)
        code, _, err = ad("agents", "--task", "post", "--platform", "myspace")
        self.assertEqual(code, 2)
        self.assertIn("rede ou canal desconhecido", err)
        code, _, err = ad("agents", "--task", "canais", "--profile", "nao-existe.json")
        self.assertEqual(code, 2)
        self.assertIn("perfil não encontrado", err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
