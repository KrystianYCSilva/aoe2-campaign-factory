# Development Workflows

- **Canonical Delivery:** Use Spec Kit (`.specify/`) once initialized; commit work on feature branches (never push or merge without explicit user approval).
- **Cross-Review:** Use `~/.agents/scripts/llm-call.ps1` (`multi-llm-cli-delegation`) for Codex (`gpt-6.2-sol`) and Claude (`claude-opus-5-5`) plan/code reviews.
- **Local Repair Execution:** When repairing third-party mods/campaigns (e.g., *Kings of Destruction*), keep source and patched binaries strictly inside `local_corpus/` / `staging/` (gitignored).
- **Web Skill Exports:** Generate `exports/web/` bundles during build; never manually edit generated enum tables.
