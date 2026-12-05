# Proposta Controlada de Promoção das Skills `aoe2-*` para `~/.agents/skills/`

> **Status:** Proposta auditada, **aguardando aprovação explícita do usuário** antes de qualquer alteração em `~/.agents`.
> **Regra Inegociável (`BOUNDARY.md` / `skill-library-maintenance`):** Nenhuma cópia automática, auto-sync ou execução de CLI com `cwd` em `~/.agents` é permitida. Toda mudança na biblioteca global ocorre **exclusivamente** em branch versionada após OK explícito do usuário.

---

## 1. Metadados de Origem & Auditoria Prévia

- **Repositório Canônico de Origem:** `https://github.com/KrystianYCSilva/aoe2-campaign-factory.git` (`KrystianYCSilva/aoe2-campaign-factory`)
- **Branch de Origem:** `feat/phase3-track-a-ciro-01`
- **Commit Base Auditado:** `c50007e0eb9c7811fee4e78dd8a2dc1238f6c6fb` *(atualizar para o SHA do commit final da migração v0.3 no momento da execução)*
- **Padrões Auditados:**
  - `~/.agents\skills\skill-library-maintenance\SKILL.md`
  - `~/.agents\INDEX.md`
  - `~/.agents\scripts\conformance-check.ps1` (`-Scope global` e `-Scope local`)

### Verificações Factuais na Biblioteca Global (`~/.agents`)
1. **Colisão de Nomes no `INDEX.md`:** `0` colisões. As 40 skills atuais cobrem JVM/Kotlin, GCP, DevOps, Spec Kit, governança e docs; não existe nenhuma skill `aoe2-*`.
2. **Regras Estritas de Frontmatter (`conformance-check.ps1 -Scope global`):**
   - A biblioteca global exige frontmatter **apenas com `name` e `description`** (chaves extras como `level`, `stage`, `portable_targets`, `origin_repo`, `origin_commit` **reprovam** no check `Lean frontmatter`).
   - Cada `description` deve estar em **inglês**, em linha única, com **≤ 240 caracteres**, contendo explicitamente **`Use when`** e **`Do NOT use`**.
   - **Solução para rastreabilidade de origem (`D3`):** registrar `origin_repo` e `origin_commit` em comentário/metadado logo abaixo do frontmatter (`<!-- origin_repo: ... | origin_commit: ... -->`) e na seção `## Origin & Sync` do corpo, mantendo o frontmatter 100% compatível com `conformance-check.ps1`.
3. **Orçamento de Contexto (`Context budget`):**
   - Medição atual em `~/.agents`: **`16.071` caracteres** (`70` itens; limite WARN `22.000`, FAIL `24.000`).
   - Adição proposta das 8 skills `aoe2-*`: **`+1.746` caracteres** (`name + description`, soma da tabela da §2), totalizando **`17.817` caracteres** (folga de `4.183` chars até WARN e `6.183` até FAIL).
4. **Conflito de Fonte Única (`skill-library-maintenance` × `test_scaffold_integrity.py`):**
   - `skill-library-maintenance` proíbe manter cópia divergente no repo e no global (`One canonical copy per skill, always under ~/.agents`), e `conformance-check.ps1 -Scope local` falha se `.agents/skills/` local copiar uma skill global.
   - Em contrapartida, `tests/test_scaffold_integrity.py:43-52` do `aoe2-campaign-factory` exige as 8 `aoe2-*` em `.agents/skills/` para gerar `exports/web/claude_ai/` e rodar o repo de forma autossuficiente.
   - **Opções para decisão do usuário:**
     - **Opção A (Recomendada — Escopo de Projeto vs Global):** Manter todas as 8 skills canônicas neste repositório e promover para `~/.agents/skills/` apenas se você quiser usá-las em *outros* repositórios/sessões (removendo ou isentando a duplicata após migrar, ou aceitando o aviso em `-Scope local` com tag explícita de origem).
     - **Opção B (Promoção Global Completa das 8 Skills):** Mover a fonte canônica das 8 `aoe2-*` para `~/.agents/skills/` (em branch versionada) e ajustar `aoe2-campaign-factory` para referenciar `~/.agents/skills/` (com pacote Web exportado sob demanda).

---

## 2. Frontmatter Enxuto Proposto para Versão Global (8 Skills)

> Todos validados: apenas `name` + `description`, inglês, `Use when` + `Do NOT use`, ≤ 240 chars.

| # | Skill (`name`) | `description` proposta (≤ 240 chars) | `len(name + desc)` |
|---|---|---|---|
| 1 | `aoe2-historical-dossier` | `"Verifiable historical and geographic survey for AoE2 DE campaigns (E1). Use when researching theatres, factions, and civ anchors; Do NOT use to audit existing binaries or design triggers."` | 210 |
| 2 | `aoe2-campaign-mission-design` | `"AoE2 DE campaign structure, Mission Cards, Beat Graphs, and 6-level difficulty matrix (E2). Use when designing mission pacing and manifests; Do NOT use to write binary triggers or repair patches."` | 225 |
| 3 | `aoe2-map-biome-art` | `"Four-scale map_spec, biome palettes, corridor vs road rules, cliffs, and urban layout for AoE2 DE (E3). Use when designing terrain and settlements; Do NOT use to compile .npz or .aoe2scenario files."` | 217 |
| 4 | `aoe2-logic-ai-design` | `"Trigger vs .per vs XS architecture, signal bridges, DIFFICULTY-EASY, and anti-softlock rules for AoE2 DE (E2/E4). Use when designing scenario logic and AI; Do NOT use to execute the Python parser."` | 216 |
| 5 | `aoe2-scenario-audit-triage` | `"Diagnostic triage of scenario_audit.yaml and playtest_report.yaml for AoE2 DE (E1/E2/E5). Use when planning repair_patch_spec or playtest adjustments; Do NOT use to run the Python patcher."` | 218 |
| 6 | `aoe2-scenario-compiler` | `"CLI-only multi-size compiler for .npz, SettlementPlanner, Typed IR, .per, and atomic staging to AoE2 DE 1.59/5.0 (E3/E4). Use when running Python build tools; Do NOT use in Web chats or repair mode."` | 222 |
| 7 | `aoe2-scenario-repair-patcher` | `"Isolated binary audit and transactional/Strangler repair of existing AoE2 DE scenarios (E1/E3/E4). Use when patching local_corpus binaries under RT-01; Do NOT use for greenfield map generation."` | 220 |
| 8 | `aoe2-qa-gatekeeper` | `"Static gatekeeper (greenfield_strict L3/L4/G5, RT-01, Patch Canary) and Playtest Card generator for AoE2 DE (E3-E5). Use when verifying reopened binaries; Do NOT use to edit scenario files directly."` | 218 |

- **Total de caracteres adicionados:** `1.746` chars (orçamento global resultante: `17.817 / 24.000` chars — **PASS** sem WARN).
- **Observação de tamanho do corpo:** na adaptação para `~/.agents/skills/<nome>/SKILL.md`, traduzir o corpo para **inglês** com `<= 120` linhas, movendo tabelas extensas de enums e checklists para `references/` por skill (conforme `progressive disclosure` de `skill-library-maintenance`), e incluir cabeçalho de rastreabilidade:
  ```markdown
  <!-- origin_repo: KrystianYCSilva/aoe2-campaign-factory | origin_commit: <SHA> -->
  ```

---

## 3. Entradas Propostas para `~/.agents\INDEX.md`

Atualizar a linha de contagem no cabeçalho de `INDEX.md`:
- De: `**40 skills · 14 agents · 16 prompts ...**`
- Para: `**48 skills · 14 agents · 16 prompts ...**`

Adicionar seção sob `## Skills (\`skills/\`)`:

```markdown
### AoE2 DE Campaign Factory (origin: `KrystianYCSilva/aoe2-campaign-factory`)
`aoe2-historical-dossier` (E1 historical/geographic survey) · `aoe2-campaign-mission-design` (E2 Mission Card, Beat Graph, 6-difficulty matrix) · `aoe2-map-biome-art` (E3 Four-Scale `map_spec`, biomes, urban composition) · `aoe2-logic-ai-design` (E2/E4 Trigger × `.per` × XS, `DIFFICULTY-EASY`) · `aoe2-scenario-audit-triage` (E1/E2/E5 audit & playtest triage) · `aoe2-scenario-compiler` (CLI-only E3/E4 `.npz` + `settlement` + IR + atomic staging) · `aoe2-scenario-repair-patcher` (CLI-only `RT-01` & transactional/Strangler repair) · `aoe2-qa-gatekeeper` (CLI-only `greenfield_strict` L3/L4/G5 & Patch Canary).
```

---

## 4. Plano de Execução Controlada em Branch Versionada (Somente Após OK Explícito)

1. **Pré-condição:** `aoe2-campaign-factory` v0.3 validado (M1–M4 aprovados, `pytest -v` 100% verde) e aprovação explícita do usuário escolhendo **Opção A** ou **Opção B**.
2. **Criar branch dedicada em `~/.agents`:**
   ```powershell
   Set-Location ~/.agents
   git checkout -b feat/aoe2-skills-v03 main
   ```
3. **Criar as 8 pastas `skills/aoe2-*/SKILL.md`** (frontmatter enxuto `name`+`description`, corpo em inglês ≤ 120 linhas, `<!-- origin_repo: ... | origin_commit: ... -->`, `references/` quando necessário).
4. **Atualizar `~/.agents\INDEX.md`** (contagem `40 -> 48 skills` e seção `AoE2 DE Campaign Factory`).
5. **Validar conformidade global e junctions:**
   ```powershell
   pwsh -NoProfile -File ~/.agents\scripts\sync-cli-links.ps1 -Validate
   pwsh -NoProfile -File ~/.agents\scripts\conformance-check.ps1 -Scope global
   ```
6. **Commitar na branch e aguardar aprovação de merge** (nunca mesclar em `main` ou fazer `push` sem OK explícito do usuário).
