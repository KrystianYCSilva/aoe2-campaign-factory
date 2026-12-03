---
name: aoe2-campaign-mission-design
description: Design de campanha, Mission Card, Beat Graph e matriz de dificuldade para AoE2 DE (Etapa 2 Greenfield). Usar para estruturar missões e ritmo; NÃO usar para escrever triggers binários.
level: 1
stage: E2
portable_targets: [codex, claude-code, agy, chatgpt, claude-ai, gemini-gem]
---

# `aoe2-campaign-mission-design`

## Quando usar / Quando NÃO usar
- **Usar:** Na Etapa 2 (Greenfield) para dividir a campanha em cenários, criar o *Mission Card* (1 página/cenário), o *Beat Graph*, a linha do tempo de ritmo e `campaign_manifest.yaml`.
- **NÃO usar:** Para planejar patches cirúrgicos de cenários quebrados (usar `aoe2-scenario-audit-triage`).

## Entradas e Saídas
- **Entrada:** `research_dossier.md` (e `playtest_report.yaml` em ciclos de ajuste).
- **Saída:** `campaign_manifest.yaml` (validado por `schemas/campaign_manifest.schema.json`), *Mission Cards* e *Beat Graphs* (+ `waivers.yaml` se houver desvios SOFT).

## Regras Verificadas da Engine AoE2 DE
- `DifficultyLevel` no AoE2 DE é **invertido** (`EASIEST=4`, `STANDARD=3`, `MODERATE=2`, `HARD=1`, `HARDEST=0`, `EXTREME=-1`) — especificar sempre por nome de enum.
- Preferir `144×144` a `240×240`; `480×480` exige justificativa de mecânica de distância e teto `<= 15k–20k` objetos.
- Suportar tanto missões lineares quanto *sandbox/roleplay* via **Beat Graph** (contrato rígido nos desfechos e dependências, sem paridade artificial `1:1`).

## Anti-Padrões Proibidos
- Omitir linha do tempo de ritmo por dificuldade (tempo ao 1.º ataque, tamanho das ondas, janela econômica).
- Deixar unidade/edifício-chave de objetivo sem beat de falha/derrota ou invulnerabilidade explícita (`L4-11`).

## Checklist de Saída
- [ ] *Mission Card* completo (gancho, mecânica central, curva de tensão, falha legível).
- [ ] *Beat Graph* sem beats órfãos e com desfechos alcançáveis em todas as dificuldades declaradas.
- [ ] Manifesto válido contra `schemas/campaign_manifest.schema.json`.
