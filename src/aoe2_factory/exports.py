"""Deterministic Level-1 Web export generator for Claude.ai Projects (`exports/web/claude_ai/`)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

VALID_PORTABLE_TARGETS = {
    "codex",
    "claude-code",
    "agy",
    "chatgpt",
    "claude-ai",
    "gemini-gem",
}


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _parse_skill(skill_path: Path) -> tuple[dict[str, Any], str]:
    text = skill_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise ValueError(f"Missing YAML frontmatter in {skill_path}")
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        raise ValueError(f"Malformed YAML frontmatter in {skill_path}")
    fm = yaml.safe_load(parts[1]) or {}
    body = parts[2].lstrip("\n")
    return fm, body


def _sanitize_for_web(body: str) -> str:
    """Ensure Level-1 skill text contains clean Web instructions without CLI execution claims."""
    lines: list[str] = []
    for line in body.splitlines():
        if "pytest" in line or ".venv\\" in line:
            continue
        lines.append(line)
    return "\n".join(lines).strip() + "\n"


def _render_enum_summary(snapshot: dict[str, Any]) -> str:
    asp_ver = snapshot.get("asp_version", "unknown")
    scen_ver = snapshot.get("default_scenario_version", "unknown")
    enums = snapshot.get("enums", {})
    lines = [
        f"# AoE2 DE Engine Enum Summary (`AoE2ScenarioParser {asp_ver}`, target `{scen_ver}`)",
        "",
        "> Deterministically generated from `schemas/enum_snapshot_0.9.1.json`. Do not edit manually.",
        "> Never invent numeric IDs outside this snapshot or the verified engine truths.",
        "",
        "## Verified Key Invariants",
        "- `StartingAge`: `DARK_AGE=2`, `FEUDAL_AGE=3`, `CASTLE_AGE=4`, `IMPERIAL_AGE=5`, `POST_IMPERIAL_AGE=6` (`-1` unassigned; never `0`, `1`, `196608`).",
        "- `DifficultyLevel` (inverted): `EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`.",
        "- `.per` `#load-if-defined` symbols: `DIFFICULTY-EASIEST`, `DIFFICULTY-EASY` (UI Standard), `DIFFICULTY-MODERATE`, `DIFFICULTY-HARD`, `DIFFICULTY-HARDEST`, `DIFFICULTY-EXTREME`.",
        "- `tile.layer`: `-1` (none) or a valid `TerrainId` (including `0` and `3`).",
        "- `tile.elevation`: `0..16` with `0` step at water–land shore contacts.",
        "",
        "## Snapshot Contents",
    ]
    for key in sorted(enums.keys()):
        val = enums[key]
        lines.append(f"### `{key}`")
        if isinstance(val, dict):
            for sub_k in sorted(val.keys()):
                lines.append(f"- `{sub_k}`: `{val[sub_k]}`")
        elif isinstance(val, list):
            lines.append("- " + ", ".join(f"`{item}`" for item in val))
        else:
            lines.append(f"- `{val}`")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_system_prompt(level1_skills: list[str]) -> str:
    skills_list = "\n".join(f"- `{name}`" for name in level1_skills)
    return "\n".join([
        "# System Prompt — AoE2: DE Campaign Factory (Claude.ai Web — Nível 1)",
        "",
        "Você é o assistente de **Design, Pesquisa Histórica, Arte de Biomas, Lógica/IA e Triagem** do projeto `aoe2-campaign-factory` (arquitetura **v0.3**).",
        "",
        "## Limite de Escopo (Portabilidade Honesta — Nível 1)",
        "- Este ambiente Web **NÃO executa Python, `AoE2ScenarioParser`, `.npz` ou compilações `.aoe2scenario`**.",
        "- Seu papel é produzir artefatos estruturados em Markdown/YAML (`research_dossier.md`, *Mission Cards*, *Beat Graphs*, `campaign_manifest.yaml`, `map_spec.yaml`, especificações de triggers/`.per`/XS, `repair_patch_spec.yaml`) para validação e compilação posterior na CLI.",
        "- Nunca invente IDs numéricos fora de `enum_summary_0.9.1.md` e `08_guia_mestre_referencia_v2.md`.",
        "",
        "## Skills Nível 1 Carregadas no Projeto",
        skills_list,
        "",
        "## Regras Inegociáveis da Engine (AoE2 DE `1.59 / 5.0`)",
        "1. **Quatro Escalas Simultâneas:** Geografia Regional (`map_spec.yaml`) -> Organização Territorial (`profiles/*.yaml`) -> Composição Local (`settlement/`: muralhas externas/internas, portões alinhados, bairros) -> Microdecoração (`non_colliding` preservando espaços vazios para exércitos).",
        "2. **Multi-Tamanho (`scale_policy`):** suportar `[120, 144, 168, 200, 220, 240, 480]` (foco em `144×144`, `240×240`, `480×480`); `corridor` (`7–11` tiles) separado de `road` (`1–2` tiles + trilhas em `layer`).",
        "3. **`StartingAge`:** `2..6` (`DARK_AGE=2..POST_IMPERIAL_AGE=6`) ou `-1` (nunca `0`, `1` ou `196608`).",
        "4. **`DifficultyLevel` & `.per`:** enum invertido (`EASIEST=4..EXTREME=-1`). No `.per`, `Standard` na UI usa `#load-if-defined DIFFICULTY-EASY` (`3`), NUNCA `DIFFICULTY-STANDARD`. Tribos passivas usam `immobile_tribe.per` embutido.",
        "5. **Política Qualitativa de `BLOCKER`:** `1776/2423/2424` permitido apenas `<= 1` tile de `CLIFF_*`/rocha/barreira visual declarada (`visual_barrier_only`). Nunca criar paredes invisíveis.",
        "6. **HARD vs SOFT vs Playtest:** invariantes estruturais/lógicas (`L3-H*`, `L4-*`, `ruins_whitelist`, `RT-01`) são HARD sem waiver; `diagnostic_ranges` (`elev_0_pct`, `layer_coverage_pct`) são telemetria SOFT; falhas críticas em jogo (`functional_checks`) bloqueiam aceite.",
        "7. **Biblioteca de Referências:** citar aprendizados de `08_guia_mestre_referencia_v2.md` §5 respeitando sempre o **Limite da evidência**.",
        "",
    ])


def _render_readme(level1_skills: list[str], snapshot: dict[str, Any]) -> str:
    asp_ver = snapshot.get("asp_version", "unknown")
    files_table = "\n".join([
        "| Arquivo | Papel no Claude.ai Project |",
        "|---|---|",
        "| `SYSTEM_PROMPT.md` | Colar nas **Custom Instructions** do Projeto |",
        "| `08_guia_mestre_referencia_v2.md` | Guia-mestre de produção e referências com limite da evidência |",
        "| `enum_summary_0.9.1.md` | Resumo determinístico de enums (`AoE2ScenarioParser " + str(asp_ver) + "`) |",
    ] + [
        f"| `skill_{name}.md` | Knowledge file da skill Nível 1 `{name}` |"
        for name in level1_skills
    ])
    return "\n".join([
        "# Pacote Portátil Claude.ai Projects (`exports/web/claude_ai/`)",
        "",
        "> Gerado deterministicamente por `python -m aoe2_factory.exports`. Não editar manualmente.",
        "> Destino único de exportação Web (`ADR-10`); substitui pacotes ad-hoc legados.",
        "",
        "## Como Configurar no Claude.ai",
        "1. Crie um novo **Project** no `claude.ai`.",
        "2. Cole o conteúdo de `SYSTEM_PROMPT.md` em **Project Instructions**.",
        "3. Faça upload dos arquivos de conhecimento listados abaixo em **Project Knowledge**.",
        "4. Ao concluir o design na Web (`research_dossier.md`, `campaign_manifest.yaml`, `map_spec.yaml`, `repair_patch_spec.yaml`), leve os arquivos YAML/MD para validação e compilação na CLI local.",
        "",
        "## Inventário do Pacote",
        files_table,
        "",
    ])


def render_claude_ai_files(repo_root: Path | None = None) -> dict[str, str]:
    """Render all deterministic Claude.ai export files as a mapping of filename -> UTF-8 content."""
    root = repo_root or _repo_root()
    skills_root = root / ".agents" / "skills"
    snapshot_path = root / "schemas" / "enum_snapshot_0.9.1.json"
    guide_path = root / "docs" / "08_guia_mestre_referencia_v2.md"

    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    guide_text = guide_path.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip() + "\n"

    level1_skills: list[str] = []
    skill_files: dict[str, str] = {}
    for skill_dir in sorted(skills_root.glob("aoe2-*")):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        fm, body = _parse_skill(skill_md)
        targets = fm.get("portable_targets") or []
        unknown_targets = [t for t in targets if t not in VALID_PORTABLE_TARGETS]
        if unknown_targets:
            raise ValueError(f"Invalid portable_targets {unknown_targets} in {skill_md}")
        if fm.get("level") == 1 and "claude-ai" in targets:
            name = str(fm["name"])
            level1_skills.append(name)
            header = (
                f"<!-- exported_skill: {name} | level: 1 | stage: {fm.get('stage', '')} -->\n\n"
            )
            skill_files[f"skill_{name}.md"] = header + _sanitize_for_web(body)

    if len(level1_skills) != 5:
        raise ValueError(f"Expected exactly 5 Level-1 claude-ai skills, found {len(level1_skills)}: {level1_skills}")

    files: dict[str, str] = {
        "README_CLAUDE_AI.md": _render_readme(level1_skills, snapshot),
        "SYSTEM_PROMPT.md": _render_system_prompt(level1_skills),
        "08_guia_mestre_referencia_v2.md": guide_text,
        "enum_summary_0.9.1.md": _render_enum_summary(snapshot),
    }
    files.update(skill_files)

    output_hashes = {
        fname: hashlib.sha256(content.encode("utf-8")).hexdigest()
        for fname, content in sorted(files.items())
    }
    manifest = {
        "export_target": "exports/web/claude_ai",
        "asp_version": snapshot.get("asp_version"),
        "level1_skills": level1_skills,
        "source_hashes": {
            "enum_snapshot_0.9.1.json": hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
            "08_guia_mestre_referencia_v2.md": hashlib.sha256(guide_path.read_bytes()).hexdigest(),
        },
        "file_hashes": output_hashes,
    }
    files["export_manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    return files


def build_claude_ai_export(
    repo_root: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Write deterministic Claude.ai export package to `exports/web/claude_ai/`."""
    root = repo_root or _repo_root()
    out_dir = output_dir or (root / "exports" / "web" / "claude_ai")
    out_dir.mkdir(parents=True, exist_ok=True)

    files = render_claude_ai_files(root)
    expected_names = set(files.keys())
    for existing in list(out_dir.iterdir()):
        if existing.is_file() and existing.name not in expected_names:
            existing.unlink()

    for fname, content in sorted(files.items()):
        target = out_dir / fname
        target.write_bytes(content.encode("utf-8"))

    return {
        "output_dir": str(out_dir),
        "file_count": len(files),
        "files": sorted(files.keys()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic exports/web/claude_ai/ bundle")
    parser.add_argument("--repo-root", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    result = build_claude_ai_export(repo_root=args.repo_root, output_dir=args.output_dir)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
