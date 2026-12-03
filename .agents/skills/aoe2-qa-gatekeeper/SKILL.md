---
name: aoe2-qa-gatekeeper
description: Verificador estático, gates HARD/SOFT (L3/L4/G5), Canária de Patch e gerador de Cartão de Playtest para AoE2 DE (Etapas 3/4/5 QA). Usar apenas em CLIs com Python; NÃO usar para editar cenários.
level: 2
stage: E3-E4-E5
portable_targets: [codex, claude-code, agy]
---

# `aoe2-qa-gatekeeper`

## Quando usar / Quando NÃO usar
- **Usar:** Em CLIs para rodar os gates `L3-H1..H4`, `L3-S1..S4`, `L4-01..L4-12` e `G5-01..G5-05` sobre binários reabertos, gerar fixtures sintéticas curtas (~2 min), rodar a **Canária de Patch** e emitir o Cartão de Playtest (3–5 hipóteses).
- **NÃO usar:** Para corrigir ou editar diretamente um cenário (devolver para `aoe2-scenario-compiler` ou `aoe2-scenario-repair-patcher`).

## Entradas e Saídas
- **Entrada:** `.npz` / `map_manifest.yaml` (E3), binário reaberto em `staging/` + `campaign_manifest.yaml` / `repair_patch_spec.yaml` (E4/E5).
- **Saída:** Relatório de gates com taxonomia tripartida (`VIOLAÇÃO DEMONSTRADA | SUSPEITA | COBERTURA INDISPONÍVEL`), fixtures QA sintéticas e Cartão de Playtest para crivo humano de 20–40 min.

## Regras Verificadas da Engine AoE2 DE
- `COBERTURA INDISPONÍVEL` em qualquer gate `HARD` obrigatório bloqueia publicação.
- Validar `L4-03` pelo beneficiário e condição terminal (não pelo nome `"DEFEAT"`), `L4-08` pelo footprint inteiro e `L4-11` contra softlock por dependência.
- Validar paridade de ordem/hashes entre manifesto canônico e `.aoe2campaign` (`G5-02`), não apenas `info.json`.

## Anti-Padrões Proibidos
- Rodar gates sobre objetos em memória sem reabrir o binário salvo em subprocesso novo.
- Tratar orçamento estético SOFT (`layer %`, `elev_0 %`) como bloqueio HARD quando houver `waivers.yaml` justificado.

## Checklist de Saída
- [ ] Todos os gates `HARD` aprovados sem `COBERTURA INDISPONÍVEL`.
- [ ] No modo Reparo, dívida preexistente separada de regressão introduzida.
- [ ] Cartão de Playtest gerado com 3–5 hipóteses objetivas para o crivo humano.
