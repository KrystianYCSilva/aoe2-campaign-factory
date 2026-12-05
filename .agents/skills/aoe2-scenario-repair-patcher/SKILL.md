---
name: aoe2-scenario-repair-patcher
description: Auditoria binária isolada e reparo transacional / Strangler de cenários AoE2 DE existentes (Etapas 1/3/4 Reparo). Usar apenas em CLIs com Python/Parser; NÃO usar para geração greenfield.
level: 2
stage: E1-E3-E4
portable_targets: [codex, claude-code, agy]
---

# `aoe2-scenario-repair-patcher`

## Quando usar / Quando NÃO usar
- **Usar:** Em CLIs (`Codex`, `Claude Code`, `agy`) para extrair `scenario_audit.yaml`, validar **Gate `RT-01`**, construir a máscara contratual, aplicar polimento restrito (E3) ou patches transacionais / *Strangler* (E4) em `local_corpus/` / `staging/` seguindo `Original -> Trabalho -> Candidato`.
- **NÃO usar:** Em apps web, para geração Greenfield do zero (`aoe2-scenario-compiler`), nem para commitar binários de terceiros no Git.

## Entradas e Saídas
- **Entrada:** Cenário/campanha original em `local_corpus/` + `repair_patch_spec.yaml`.
- **Saída:** `scenario_audit.yaml` (E1), máscara contratual + diff BFS 8-conexo com regra de canto (E3), candidato patchado em `staging/` promovido após `RT-01` + diff pós-reabertura (E4).

## Regras Verificadas da Engine AoE2 DE & v0.3
- **Preservação (`ADR-11`):** manter separação estrita **`Original -> Trabalho -> Candidato`**; nunca sobrescrever o arquivo original fora de `staging/`.
- **Gate `RT-01` obrigatório:** antes de patchar, provar round-trip sem alterações com diff semântico zero em subprocesso isolado (`timeout_sec >= 240` para `480×480`). Cenários `1.54/3.9` lêem apenas via venv `0.3.5` (somente auditoria até qualificação).
- **Truths da Engine em Reparos:** `tile.layer` aceita `-1` ou qualquer `TerrainId` válido (incluindo `0`, `3`); `StartingAge` válido é `2..6` ou `-1` (corrigir `0`, `1`, `196608`); `BLOCKER` (`1776`, `2423`, `2424`) só deve ser mantido/inserido a `<= 1` tile de barreira visual legível (`CLIFF_*`/rocha/barreira declarada); `.per` usa `DIFFICULTY-EASY` para `"Standard"`.
- **Triggers & Identidade (`ADR-06`):** nunca deletar fisicamente em patch cirúrgico — neutralizar (`[DEPRECATED]`, `enabled=0`, efeitos vazios) para manter índices `ACTIVATE_TRIGGER` estáveis; manter `unit_reference_id` existentes imutáveis.
- **`~*.per` legados:** preservar bytes originais se não editados; bloquear edição se encoding for ambíguo. Escopo de auditoria compatível: `audit_scope="legacy_static"`.

## Anti-Padrões Proibidos
- Gravar sobre o arquivo original ou misturar correção de bugs com migração de versão na mesma operação.
- Editar elevação, água/terra ou objetos colidíveis dentro da máscara contratual sem autorização explícita no patch.
- Usar `1776 BLOCKER` fora de barreira visual para tapar frestas arbitrárias.

## Checklist de Saída
- [ ] `RT-01` aprovado para a combinação `(versão, parser)` antes e depois do patch.
- [ ] Diff pós-reabertura em subprocesso novo confirma apenas mudanças autorizadas e preservação de IDs.
- [ ] Binários de terceiros e `staging/` mantidos fora do controle de versão Git.
