# Revisão da squad — v03-implementation-r2 (rodada 2)

- Principal: **agy** · Repo: `~/IdeaProjects/aoe2-campaign-factory` · Diff: `worktree` · Anexos: campaigns/ciro_ii/scenarios/ciro_01_anshan/map_spec.yaml, src/aoe2_factory/settlement/footprints.py, src/aoe2_factory/settlement/occupancy.py, src/aoe2_factory/settlement/planner.py, src/aoe2_factory/exports.py, schemas/map_spec.schema.json, docs/07_guia_mestre_v03_migration_plan.md, docs/09_proposta_promocao_skills_global.md, tests/test_scalability_multi_size.py, tests/test_settlement_planner.py, tests/test_verifier_v03.py
- Data: 2026-12-04T20:47:32 · os dois revisores receberam o mesmo snapshot do contexto

| Revisor | Papel | Execução | Veredito | Parecer |
|---|---|---|---|---|
| codex | tl | ok | REPROVAR | [r2-codex-tl.md](r2-codex-tl.md) |
| claude | adversario | ok | REPROVAR | [r2-claude-adversario.md](r2-claude-adversario.md) |

## Decisões do principal

| # | Revisor | Severidade | Achado (resumo + arquivo:linha) | Decisão (aceito/rejeitado) | Evidência / justificativa |
|---|---|---|---|---|---|
| 1 | claude (A1) | ALTA | `SHALLOWS` tratado como água intransponível no BFS / `L3-H3` | aceito, corrigido | `WATER_IMPASSABLE_IDS` × `SHALLOW_WALKABLE_IDS`; confirmado na re-revisão (item 1) e coberto por `test_l3_h3_shallow_ford_inside_corridor_is_walkable`. |
| 2 | claude (A5) | ALTA | `CHANGE_DIPLOMACY` checado como `type == 9` | aceito, corrigido | ID 1, agora lido do snapshot de enums; confirmado (item 2). |
| 3 | codex + claude | ALTA | ADR-11: promoção com `legacy_static`; manifesto sobrescrito sem promoção | aceito, corrigido | Retorno antecipado para release fora de `greenfield_strict`; manifesto canônico só em promoção (fechamento #1). |
| 4 | codex + claude | ALTA | Geometria divergente entre gerador e gate fora de 240 | aceito, corrigido | Esqueleto exato reconstruído no verificador + perfil (fechamento #5/#6/#7). |
| 5 | codex | ALTA | `RT-01` sem rotação/frame; `L4-11` frouxo; tag protegida ausente ignorada; `.npz` sem validação de shape; `L3-H3` em grade inteira | aceito, corrigido | Confirmado na re-revisão (item 5); lacunas restantes fechadas no fechamento #2/#3/#4. |
| 6 | codex + claude | ALTA | `.per` com `AI-POP-CAP` não consumido e sem produção | aceito, corrigido | Regras de treino + paridade estendida (fechamento #11). |
| 7 | claude (B5) | média | Caminhos locais com nome de usuário em repo público | aceito, corrigido | `docs/09` e pareceres sanitizados; `*.stderr` ignorado no `.gitignore`. |

Re-revisão e fechamento: [`../2026-12-04-213417-v03-implementation-r2-fixes/r2-resumo.md`](../2026-12-04-213417-v03-implementation-r2-fixes/r2-resumo.md).

> Achado **ALTA rejeitado** → pedir OK do usuário antes de seguir. Sem convergência após a rodada 2 → escalar ao usuário.

