# Notas para revisão da UI (`ui_text`)

- Abreviações de status em caixa alta (largura DS costuma caber 3 caracteres): padronizar em códigos curtos de 3 letras: `BRN` → `QMD` (queimado), `PAR` → `PAR` (paralisado), `SLP`/`FNT`? Conferir que cada sigla original significa: `SLP` = sono → `SON`, `FRZ` = congelado → `GEL` (ou `CONG` se couber — preferir 3 letras `GEL`), `PSN` = envenenado → `ENV`, `FNT` = desmaiado → `KO` ou `K.O.` (3 chars) — NÃO usar `DESM.` (5 chars) nem `CONG` (4) se abreviação padrão cabe em 3. Garantir consistência da sigla em todo `ui_text.txt` (a mesma `en` tem chave única por hash, mas siglas parecidas precisam coerência).
- `DEX` mantido como `DEX` vs `POKÉDEX` — checar largura do botão/aba (se curto, `DEX` é aceitável ou `DEX` padrão Pokémon). `TRADE` → `TROCAR` (6) vs `TROCA` — consistência em caixa alta.
- `BRN`/`FNT` etc. também podem ser usados em telas com largura fixa — verificar width no hardware depois.
- Verificar `JOINED` (CONECTADO vs ENTROU — decidir pelo contexto de tela co-op: lista de jogadores conectados → `CONECTADO`/`NA SALA` curto).
- `Game Sync` / `GAME SYNC` mantido em inglês (termo oficial Nintendo) — OK.
- `Dress Up` no Musical: lotes de `f3` usaram `Dress Up` em inglês e UI usou `FANTASIAR` — harmonizar termo do modo Musical conforme glossário ou convenção (manter consistência entre `.msg` e `ui_text`).
- Garantir via `build_ui_text.py` / C `ui_tr`/`ui_trf` que TODAS as 1.852 chaves têm tradução PT-BR válida, `%` bate, e nenhuma cai em fallback inglês. Para linhas em que tradutor deliberadamente manteve inglês (ex.: nome próprio), confirmar que é realmente nome próprio (senão traduzir).
