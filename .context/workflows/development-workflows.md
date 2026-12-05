# Development Workflows (v0.3)

- **Canonical Delivery:** Spec Kit (`.specify/`) is canonical; `docs/07_guia_mestre_v03_migration_plan.md` feeds `/speckit.specify`. Work on feature branches; never push or merge to `main` without explicit user approval.
- **Cross-Review:** Use `pwsh ~/.agents/scripts/squad-review.ps1` (`codex` + `claude`) passing full factual context (`-Attach`) and verifying every finding against code/measurements.
- **Local Repair Execution:** Keep third-party source and patched binaries strictly inside `local_corpus/` / `staging/` (gitignored).
- **Web Skill Exports:** Run `.venv\Scripts\python.exe -m aoe2_factory.exports` to regenerate `exports/web/claude_ai/` deterministically; never hand-edit generated files.
- **Global Skill Promotion:** Propose changes to `~/.agents/skills/` only via `docs/09_proposta_promocao_skills_global.md` on a versioned branch after explicit user approval.
