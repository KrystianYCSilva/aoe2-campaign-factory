---
name: aoe2-scenario-repair-patcher
description: Auditoria binária isolada e reparo transacional / Strangler de cenários AoE2 DE existentes (Etapas 1/3/4 Reparo). Usar apenas em CLIs com Python/Parser; NÃO usar para geração greenfield.
level: 2
stage: E1-E3-E4
portable_targets: [codex, claude-code, agy]
---

# `aoe2-scenario-repair-patcher`

## Quando usar / Quando NÃO usar
- **Usar:** Em CLIs (`Codex`, `Claude Code`, `agy`) para extrair `scenario_audit.yaml`, validar **Gate `RT-01`**, construir a máscara contratual, aplicar polimento restrito (E3) ou patches transacionais / *Strangler* (E4) em `local_corpus/` / `staging/`.
- **NÃO usar:** Em apps web, nem para commitar binários de terceiros no Git.

## Entradas e Saídas
- **Entrada:** Cenário/campanha local em `local_corpus/` + `repair_patch_spec.yaml`.
- **Saída:** `scenario_audit.yaml` (E1), máscara contratual + diff BFS (E3), cenário patchado em `staging/` + diff pós-reabertura (E4).

## Regras Verificadas da Engine AoE2 DE
- **Gate `RT-01` obrigatório:** antes de patchar, provar round-trip sem alterações com diff semântico zero em subprocesso isolado. Cenários `1.54/3.9` lêem apenas via venv `0.3.5` (somente auditoria até qualificação).
- **Triggers:** nunca deletar fisicamente em patch cirúrgico — neutralizar (`[DEPRECATED]`, `enabled=0`, efeitos vazios) para manter índices `ACTIVATE_TRIGGER` estáveis.
- **`unit_reference_id`:** manter IDs existentes imutáveis; novas unidades recebem IDs acima do máximo.
- **`~*.per` legados:** preservar bytes originais se não editados; bloquear edição se encoding for ambíguo.

## Anti-Padrões Proibidos
- Gravar sobre o arquivo original fora de `staging/`.
- Editar elevação, água/terra ou objetos colidíveis dentro da máscara contratual sem autorização explícita no patch.

## Checklist de Saída
- [ ] `RT-01` aprovado para a combinação `(versão, parser)`.
- [ ] Diff pós-reabertura em subprocesso novo confirma apenas mudanças autorizadas.
- [ ] Binários de terceiros mantidos fora do controle de versão Git.
