"""Smoke tests validating repository scaffold integrity, schemas, biome profiles, and portable skills."""

import json
from pathlib import Path
import jsonschema
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

REQUIRED_ROOT_FILES = [
    "README.md",
    "AGENTS.md",
    ".specify/memory/constitution.md",
    "MEMORY.md",
    "pyproject.toml",
    ".gitignore",
]

REQUIRED_DOCS = [
    "01_MINERACAO_E_DIAGNOSTICO.md",
    "02_DEBATE_DIALETICO_MULTI_LLM.md",
    "03_ESPECIFICACAO_ESTEIRA_5_ETAPAS.md",
    "04_EQUILIBRIO_JOGABILIDADE_REALISMO_CAOS.md",
    "05_ARQUITETURA_SKILLS_PORTAVEIS.md",
    "06_VERIFICACAO_RUBRICA.md",
]

REQUIRED_SCHEMAS = [
    "campaign_manifest.schema.json",
    "repair_patch_spec.schema.json",
    "map_manifest.schema.json",
    "playtest_report.schema.json",
]

REQUIRED_PROFILES = [
    "planicie_estepe.yaml",
    "montanha_passo.yaml",
    "vale_fluvial_oasis.yaml",
    "cerco_urbano.yaml",
    "costeiro_naval.yaml",
]

REQUIRED_SKILLS = [
    "aoe2-historical-dossier",
    "aoe2-campaign-mission-design",
    "aoe2-map-biome-art",
    "aoe2-logic-ai-design",
    "aoe2-scenario-audit-triage",
    "aoe2-scenario-compiler",
    "aoe2-scenario-repair-patcher",
    "aoe2-qa-gatekeeper",
]

FORBIDDEN_BINARY_SUFFIXES = {".aoe2scenario", ".aoe2campaign", ".gpv", ".aoe2spcampaign"}


def test_required_files_exist() -> None:
    assert not (REPO_ROOT / "constitution.md").exists(), "Root constitution.md must not coexist with .specify/memory/constitution.md"
    for name in REQUIRED_ROOT_FILES:
        p = REPO_ROOT / name
        assert p.is_file() and p.stat().st_size > 0, f"Missing or empty root file: {name}"
    assert (REPO_ROOT / "AGENTS.md").stat().st_size <= 32 * 1024, "AGENTS.md exceeds 32 KiB limit"
    for name in REQUIRED_DOCS:
        p = REPO_ROOT / "docs" / name
        assert p.is_file() and p.stat().st_size > 0, f"Missing or empty doc: {name}"


def test_ciro_ii_manifest_matches_schema() -> None:
    schema = json.loads((REPO_ROOT / "schemas" / "campaign_manifest.schema.json").read_text(encoding="utf-8"))
    manifest = yaml.safe_load((REPO_ROOT / "campaigns" / "ciro_ii" / "campaign_manifest.yaml").read_text(encoding="utf-8"))
    jsonschema.validate(instance=manifest, schema=schema)
    assert len(manifest["scenarios"]) == 5


def test_json_schemas_valid() -> None:
    for name in REQUIRED_SCHEMAS:
        p = REPO_ROOT / "schemas" / name
        assert p.is_file(), f"Missing schema: {name}"
        data = json.loads(p.read_text(encoding="utf-8"))
        assert "$schema" in data and "properties" in data, f"Invalid JSON Schema structure: {name}"


def test_biome_profiles_valid() -> None:
    for name in REQUIRED_PROFILES:
        p = REPO_ROOT / "profiles" / name
        assert p.is_file(), f"Missing biome profile: {name}"
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        for key in ("profile_id", "elevation", "layer", "gaia", "navigation"):
            assert key in data, f"Missing key '{key}' in {name}"
        assert data["navigation"]["water_land_step_max_hard"] == 0, f"Hard step must be 0 in {name}"
        assert data["gaia"]["max_blocker_count_hard"] == 0, f"Hard blocker cap must be 0 in {name}"


def test_skills_frontmatter_and_no_claude_plugin() -> None:
    for skill in REQUIRED_SKILLS:
        sdir = REPO_ROOT / ".agents" / "skills" / skill
        assert not (sdir / ".claude-plugin").exists(), f"Forbidden .claude-plugin dir in {skill}"
        sm = sdir / "SKILL.md"
        assert sm.is_file(), f"Missing SKILL.md for {skill}"
        text = sm.read_text(encoding="utf-8")
        assert text.startswith("---\n"), f"Missing YAML frontmatter in {skill}"
        fm_block = text.split("---\n", 2)[1]
        fm = yaml.safe_load(fm_block)
        assert fm.get("name") == skill
        assert fm.get("level") in (1, 2)
        assert isinstance(fm.get("portable_targets"), list) and fm["portable_targets"]


def test_no_placeholders_or_third_party_binaries() -> None:
    skip_placeholder_dirs = {".git", ".venv", ".pytest_cache", ".specify", "staging", "local_corpus"}
    skip_binary_dirs = {".git", ".venv", "staging", "local_corpus"}
    for p in REPO_ROOT.rglob("*"):
        if any(d in p.parts for d in skip_binary_dirs) or not p.is_file():
            continue
        assert p.suffix.lower() not in FORBIDDEN_BINARY_SUFFIXES, f"Forbidden binary in repo: {p}"
        if any(d in p.parts for d in skip_placeholder_dirs):
            continue
        if p.suffix.lower() in {".md", ".yaml", ".yml", ".json", ".toml"}:
            content = p.read_text(encoding="utf-8")
            assert "{{" not in content, f"Unresolved placeholder found in {p}"


if __name__ == "__main__":
    test_required_files_exist()
    test_json_schemas_valid()
    test_biome_profiles_valid()
    test_skills_frontmatter_and_no_claude_plugin()
    test_no_placeholders_or_third_party_binaries()
    print("ALL SCAFFOLD INTEGRITY CHECKS PASSED.")
