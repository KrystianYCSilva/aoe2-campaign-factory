# Revisão da squad — phase3-and-guides-v03 (rodada 1)

- Principal: **agy** · Repo: `~/IdeaProjects/aoe2-campaign-factory` · Diff: `feat/phase1-foundation-and-ciro-e1e2...HEAD` · Anexos: .specify/memory/constitution.md, .agents/skills/aoe2-historical-dossier/SKILL.md, .agents/skills/aoe2-campaign-mission-design/SKILL.md, .agents/skills/aoe2-map-biome-art/SKILL.md, .agents/skills/aoe2-logic-ai-design/SKILL.md, .agents/skills/aoe2-scenario-compiler/SKILL.md, .agents/skills/aoe2-qa-gatekeeper/SKILL.md, campaigns/ciro_ii/campaign_manifest.yaml, schemas/playtest_report.schema.json
- Data: 2026-12-04T11:54:22 · os dois revisores receberam o mesmo snapshot do contexto

| Revisor | Papel | Execução | Veredito | Parecer |
|---|---|---|---|---|
| codex | tl | ok | REPROVAR | [r1-codex-tl.md](r1-codex-tl.md) |
| claude | adversario | ok | REPROVAR | [r1-claude-adversario.md](r1-claude-adversario.md) |

## Decisões do principal

| # | Revisor | Severidade | Achado (resumo + arquivo:linha) | Decisão (aceito/rejeitado) | Evidência / justificativa |
|---|---|---|---|---|---|
| 1 | Codex + Claude | Alta | Estrada pinta corredor inteiro (`terrain/biome.py:170`, `terrain/skeleton.py:199`) | Aceito | `dist_corridor == 0` vale em todo `corridor_mask`; causa direta dos 9,84% de estrada no piloto. |
| 2 | Codex + Claude | Alta | Cliffs isolados por janela 3x3 e `elevation >= 5` (`terrain/biome.py:255-282`) | Aceito | `steep_mask` não mede declive e a exclusão 3x3 impede adjacência entre peças de falésia. |
| 3 | Claude | Alta | Edifícios e Gaia sobrepostos (`compiler/ciro_01_anshan.py:184` vs `:221`; `biome.py:285-296`) | Aceito | `zagros_pass_tower` (P2) e `HOUSE` (P5) caem ambos em `(p5.cx-3.5, p5.cy-2.5)`. Necessária grade única de footprints. |
| 4 | Codex + Claude | Alta | `.per` morto e sinal nunca emitido (`compiler/ai_per.py:33,86`, `worker.py`, `ciro_01_anshan.py:249-258`) | Aceito | Script `.per` não é associado a P2 e trigger 02 não emite `ai_script_goal`. |
| 5 | Claude | Alta | Diplomacia assimétrica pós-deserção (`compiler/ciro_01_anshan.py:264-266`) | Aceito | Falta `change_diplomacy` de P2 -> P3 `ENEMY`. |
| 6 | Codex + Claude | Alta | Emissor retorna `ok=True` e `rt01_pass=True` quando falho/pulado; tag ausente silenciada (`compiler/emitter.py:68-87`) | Aceito | Necessário separar emissão de elegibilidade, retornar `None` (`COBERTURA INDISPONÍVEL`) se RT-01 pulado, e falhar HARD em tag protegida ausente. |
| 7 | Codex + Claude | Alta | Isenção de `XS SCRIPT` por nome no L4-04 (`verifier/static_gates.py:127`) e divergência `VALID_STARTING_AGES` (`:14`) | Aceito | Exigir assinatura estrutural real de `XS SCRIPT` e alinhar `StartingAge` ao snapshot ASP 0.9.1 (`2..6`, mais `-1` se não atribuído). |
| 8 | Codex + Claude | Alta | Manifesto deixou de ser fonte única e L3 roda em memória pré-IR (`campaign_manifest.yaml`, `biome.py:334-340,384`) | Aceito | `ai_pop_cap` e `runtime: per` divergiram; `blocker_count=0` está hardcoded e BFS 4-conexo em memória não prova selamento nem navegabilidade pós-IR. |
| 9 | Codex + Claude | Média | Geometria retangular/Manhattan, fileiras retas, recursos nos pads e ruína grega `1566` (`biome.py:47,111-136,285-306`, `ciro_01_anshan.py:161-236`) | Aceito | Corrigir no v0.2 via EDT euclidiana, *Settlement Planner* com muralhas/portões e jitter, recursos de exploração e whitelist cultural. |

> Achado **ALTA rejeitado** → pedir OK do usuário antes de seguir. Sem convergência após a rodada 2 → escalar ao usuário.

