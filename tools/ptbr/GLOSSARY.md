# PT-BR localization policy

## Language and voice

- Write natural, idiomatic Brazilian Portuguese, not a word-for-word transfer
  of English syntax. Preserve intent, humor, emotion, and each character's
  register.
- Condense naturally where Portuguese would become verbose, without losing
  meaning or emotional weight.
- Use casual Brazilian pronoun placement for young and everyday characters;
  use formal address only when the scene requires it.
- Avoid calques and false friends: `actually` -> `na verdade`, `pretend` ->
  `fingir`, `eventually` -> `com o tempo / no fim`, `realize` -> `perceber`,
  `you got it` -> `deixa comigo`, `make up your mind` -> `se decida`.
- Adapt idioms, jokes, and onomatopoeia only when a literal form would sound
  unnatural. Do not translate intentional foreign-language speech.

## Terminology

Keep these in English, exactly as written:

- Pokémon species names and names of people, cities, and regions.
- Ability names and item names, including their plural and article-specific
  forms, even when they equal or contain a move name (`Magic Bounce`,
  `Splash Plate`, the held item `Metronome`).
- Branding such as `POKéMON`, `POKéDEX`, `POKéGEAR`, and `POKéNAV`.

### Move names

Move names are translated. `data/ptbr/moves.json` is the only source: every
mention of a move, in any bank, uses exactly the name in that table.

- `source: "go"` marks the official Brazilian name from Pokémon GO. Never change
  it, even when another wording looks better (`Furação` is Drill Run and
  `Furacão` is Hurricane).
- `source: "mod"` marks a name written for this mod because Pokémon GO has none.
  It follows the official vocabulary (Punch = Soco, Kick = Chute, Beam = Raio,
  Fang = Presa, Tail = Cauda, Dance = Dança, Wave = Onda), is unique, and has at
  most 23 characters.
- Apostrophes are straight (`Revólver d'Água`), as in the official names.
- Names that take part in a sentence get the article they need (`pela Semente
  Sanguessuga`). Around a name that arrives in a control, write `o golpe
  {control}` or no article, because the gender is unknown.
- Common words stay common words: weather (`Tempestade de Areia`), the Psychic
  type and class, `Dream Mist`, and Pokédex categories follow their own banks.

Translate consistently:

The type names are the official ones from Pokémon GO, except Poison and Ground.
`Terrestre` does not fit eidos's type tag, so Ground is `Terra`, and Poison is
`Veneno` to match it (GO has `Venenoso` and `Terrestre`).

| English | PT-BR |
|---|---|
| Normal | Normal |
| Fighting | Lutador |
| Flying | Voador |
| Poison | Veneno |
| Ground | Terra |
| Rock | Pedra |
| Bug | Inseto |
| Ghost | Fantasma |
| Steel | Aço |
| Fire | Fogo |
| Water | Água |
| Grass | Planta |
| Electric | Elétrico |
| Psychic | Psíquico |
| Ice | Gelo |
| Dragon | Dragão |
| Dark | Sombrio |
| HP | PS |
| Attack | Ataque |
| Defense | Defesa |
| Sp. Atk | Atq. Esp. |
| Sp. Def | Def. Esp. |
| Speed | Velocidade |
| Pokémon Center | Centro Pokémon |
| Poké Mart | Loja Pokémon |
| Gym | Ginásio |
| Badge | Insígnia |
| Bag | Mochila |
| Save | Salvar |
| Options | Opções |
| Withdraw | Retirar |
| Use | Usar |
| Super effective | Supereficaz |
| Critical hit | Acerto crítico |
| Day-Care | Creche Pokémon |
| Move Deleter | Apagador de Golpes |
| Move Reminder | Lembrador de Golpes |
| Elite Four | Elite dos Quatro |
| Team Plasma | Equipe Plasma |
| Battle Subway | Metrô de Batalha |
| Battle Box | Caixa de Batalha |
| Battle Video | Vídeo de Batalha |
| Battle Competition | Competição de Batalha |
| Random Matchup | Partida Aleatória |
| Link Battle | Batalha Link |
| Touch Screen | Tela de Toque |
| Wonder Launcher | Lançador Wonder |

## Natures

The 25 natures follow the reference glossary already shipped in the
pokeemerald PT-BR fan translation. Use exactly these words (they are stored
in capitals in the game's banks):

| English | PT-BR |
|---|---|
| Hardy | ROBUSTA |
| Lonely | SOLITÁRIA |
| Brave | VALENTE |
| Adamant | FIRME |
| Naughty | TRAVESSA |
| Bold | OUSADA |
| Docile | DÓCIL |
| Relaxed | RELAXADA |
| Impish | SAPECA |
| Lax | DESLEIXADA |
| Timid | TÍMIDA |
| Hasty | APRESSADA |
| Serious | SÉRIA |
| Jolly | ALEGRE |
| Naive | INGÊNUA |
| Modest | MODESTA |
| Mild | SUAVE |
| Quiet | QUIETA |
| Bashful | ACANHADA |
| Rash | IMPULSIVA |
| Calm | CALMA |
| Gentle | GENTIL |
| Sassy | ATREVIDA |
| Careful | CUIDADOSA |
| Quirky | PECULIAR |

Respect gender and number. Prefer neutral, natural constructions when the
player's gender is unknown.

## Technical scope

- Translate message-bank text for interfaces, battles, overworld dialogue,
  descriptions, menus, and story scripts.
- Preserve Pokédex flavor text and categories, Easy Chat word lists, credits,
  non-English duplicate banks, and proper-name-only banks out of the
  translation workload.
- Keep every `{F000:...}` and `{U+...}` control and the number of `\n` line
  breaks intact. Reorder controls only when Portuguese grammar requires it;
  never delete or invent them.
- `ã`, `õ`, `Ã`, and `Õ` are allowed: all three main NFTR fonts contain their
  glyphs, verified against the supplied Black ROM.
- Do not use HTML, `¡`, `¿`, or em dashes. Use natural Portuguese punctuation
  and concise manual line breaks at syntactic boundaries.

## Decisões de harmonização (revisão final)

Estas decisões são obrigatórias na fase de revisão para unificar termos que
apareceram de formas diferentes em lotes traduzidos em paralelo. Elas se
sobrepõem a interpretações anteriores quando conflitam.

### Termos do jogo e de interface

- `foe` (inimigo de batalha) → **inimigo** (não "oponente"/"adversário", salvo
  em nomes fixos como "equipe adversária" se já natural; preferir "inimigo").
- `flinch` → **recuar** ("fazer o alvo recuar", "pode fazer o alvo recuar").
  Não usar "hesitar", "vacilar" nem "recuo".
- `Berries` / `Berry` genérico → **bagas** / **uma baga** (rótulo de bolso:
  `-BAGAS`). Nomes de frutas específicas (Sitrus Berry, Pecha Berry) ficam em inglês.
- `TMs & HMs` → **MTs e MOs**; `TM`/`HM` no texto → **MT**/**MO**. Bolsos da
  Mochila em rótulos com hífen: `-ITENS`, `-REMÉDIOS`, `-MTs e MOs`, `-BAGAS`,
  `-ITENS-CHAVE` (preservar hífen inicial do original); sem hífen e em prosa:
  `Itens`, `Remédios`, `MTs e MOs`, `Bagas`, `Itens-chave`.
- `Union Room` → **Sala de União** (nunca "Sala União" ou inglês); `Wi-Fi Club`
  → **Clube Wi-Fi**; `Global Terminal` → **Terminal Global**.
- `Tag Log` → **Registro de Tags** (não deixar em inglês).
- Nome do sistema `Pass Power` → manter **Pass Power**; nomes individuais de
  poderes → **Poder de ...** conforme o banco 160 (`Poder de Encontro`,
  `Poder de Eclosão`, `Poder de Amizade`, `Poder de Desconto`, `Poder de
  Restaurar PS`, `Poder de Restaurar PP`, `Poder de Captura`, `Poder de
  Recompensa`, `Poder de Pontos de Exp.`, `Poder de Restauração Total`).
  Pass Powers **não são golpes** — nunca reverta `HP Restoring Power` para inglês:
  é **Poder de Restaurar PS** também em textos de missão (`“HP Restoring Power”`
  → `“Poder de Restaurar PS”`). `Pass Orbs` → manter **Pass Orbs**.
- `Entralink`, `Entree`, `C-Gear`, `Xtransceiver`, `Pal Pad`, `Dowsing MCHN`,
  `Poké Transfer`, `Relocator` (não "Transferidor"), `Dream Mist`,
  `Lock Capsule`, `Game Sync`, `Wonder Card`, `Entralink` ficam em inglês.
- `Flat Battle` / `Flat rule(s)` → **Batalha Nivelada** / **Regra Nivelada**
  (`Regras Niveladas`). Não usar "Batalha Simples", "Batalha Flat" nem "Batalha
  de Nível Fixo".
- Modos de batalha: `Single Battle` → **Batalha Individual**, `Double Battle`
  → **Batalha Dupla**, `Triple Battle` → **Batalha Tripla**, `Rotation Battle`
  → **Batalha Rotativa**, `Multi Battle` e `Tag Battle` → **Batalha Múltipla**.
  (`Link Battle`/`Link Trade` seguem o glossário: `Batalha Link`/`Troca Link`.)
- `Voice Chat` → **chat de voz** (prosa) / **Chat de Voz** (título). Não usar
  "Bate-papo".
- `Spin Trade` → **Troca Giratória**; `Mix Records` → **misturar registros**.
- `Trainer Card` → **Cartão de Treinador**. `Trainer` (genérico) → `Treinador`
  (ou `Treinadora` quando o falante for claramente mulher).
- `Mail` → **Carta**; `Mailbox` → **Caixa de Cartas**.
- `Game Card` → **Cartucho**; `save data`/`save file` → **dados salvos** /
  **arquivo salvo**; `"Don't turn off the power"` → **"Não desligue o console"**.
- `Passerby Survey` → **Pesquisa de Passantes**; `Passerby Analytics` →
  **Análise de Passantes**; `Passerby Analytics HQ` → **Sede da Análise de
  Passantes**.
- `Ready button` / `Ready Button` → manter **botão Ready** (como nos bancos 62/63).
- Nomes de Insígnias (Badges) no perfil/Pokédex: **Insígnia <atributo>** —
  `Insígnia Trio`, `Insígnia Básica`, `Insígnia Inseto`, `Insígnia Raio`,
  `Insígnia Terremoto`, `Insígnia Jato`, `Insígnia Gelo`, `Insígnia Lenda`.
- `No.` (abreviatura de número) → **Nº** (o glifo `º` é suportado; nunca usar
  "Perg." ou "Núm."). `OT` / `O.T.` ficam em inglês; `Lv.` → **Nv.**;
  `Exp. Points` → **Pontos de Exp.**
- Rótulos citados entre aspas (`“CHAT”`, `“SHIFT”`): traduzir com o rótulo do
  próprio menu (`“Conversar”`, `“Trocar”`), normalizando aspas mistas `“..."`
  para `“...”` quando a string for rótulo citado (manter controles intactos).
- Letras A–Z soltas em listas de teclado: preservar. Glifo `⒆⒇`:
  preservar e **manter antes da classe** como em `en` (`⒆⒇ Treinador`, não
  mover para depois). Símbolos `♂`/`♀`: preservar sempre (não remover).
- Controles de data (`{F000:0201:...}` com `/`): **manter a ordem original dos
  controles de `en`** — nunca trocar a ordem de mês/dia por conta própria.

### Classes de treinador e títulos

Traduzir classes de treinador para PT-BR natural, com artigo quando `en` tiver
("um"/"uma"). Usar masculino genérico quando o gênero do sprite for ambíguo.
Referências fixas:

| Inglês | PT-BR |
| --- | --- |
| Ace Trainer | Treinador Ás (fem.: Treinadora Ás) |
| Backpacker | Mochileiro |
| Hiker | Montanhista |
| Biker | Motociclista |
| Motorcyclist | Motoqueiro |
| Cyclist | Ciclista |
| Linebacker | Linebacker |
| Youngster | Jovem |
| Lass | Garota |
| Psychic (classe) | Psíquico / Psíquica |
| Veteran | Veterano / Veterana |
| Scientist | Cientista |
| Rich Boy | Garoto Rico |
| Gentleman | Cavalheiro |
| Lady | Dama |
| Maid | Empregada |
| Clerk | Funcionário / Funcionária |
| Policeman | Policial |
| Worker | Operário |
| Roughneck | Brigão |
| Harlequin | Arlequim |
| Parasol Lady | Dama do Guarda-Chuva |
| Doctor | Doutor / Doutora |
| Teacher | Professor / Professora |
| Preschooler | Pré-escolar |
| School Kid | Colegial |
| Twins / Twin | Gêmeas / uma Gêmea |
| Ranger / Pokémon Ranger (classe) | Pokémon Ranger |
| Gym Leader | Líder de Ginásio |
| Subway Boss | Chefe do Metrô |
| Elite Four | Elite dos Quatro |
| Champion | Campeão / Campeã |
| Team Plasma | Equipe Plasma |

Outras classes sem entrada acima: traduzir de forma direta e natural. O glifo
`⒆⒇` nunca é removido.

### Nomes próprios, fitas, adereços e geografia

- Nomes de fitas (`Cool Ribbon`, `Champion Ribbon`, `Tower Ribbon` etc.)
  ficam **em inglês** (são nomes de itens). O rótulo `Ribbons` → **Fitas**;
  descrições das fitas são traduzidas normalmente (usando `Fita` em prosa).
- Adereços do Musical (bancos 79, 282, 283 etc., como `a Pink Barrette`,
  `Presilha Rosa`): **traduzir** o adereço mantendo o formato de `en` —
  com artigo e minúsculo quando `en` começa com `a `/`an ` (`"uma presilha
  rosa"`), e sem artigo em Title Case quando `en` é só o nome (`"Presilha Rosa"`).
- Países (bancos 229, 231): traduzir para o **exônimo consagrado em PT-BR**
  (`Brazil` → `Brasil`, `Falkland Islands` → `Ilhas Malvinas`, `Singapore` →
  `Singapura`). Nomes idênticos em português ficam como estão.
- Subdivisões internas de países estrangeiros (estados, províncias, condados,
  prefeituras: bancos 212–228, 230): **manter em inglês** conforme o glossário
  (`New York`, `New Hampshire`, `Tuscany`, `Tokyo`, `Tasmania`), **exceto**
  estados/DF do Brasil que já são português (`Goiás`, `Distrito Federal`,
  `Rio Grande do Sul`). `None` → **Nenhum** em todas as listas de região.
- Cores em filtros de interface: Vermelho, Azul, Amarelo, Verde, Preto,
  Marrom, Roxo, Cinza, Branco, Rosa. `Black`/`White` como nome de versão do
  jogo ficam em inglês; como cor → Preto/Branco. `Male`/`Female` para sexo de
  Pokémon → `Macho`/`Fêmea`; para sexo de personagem/jogador →
  `Masculino`/`Feminino`.

### Estilo e gramática

- Não usar construções com parênteses de gênero (`ocupado(a)`, `Obrigado(a)`):
  reescrever de forma neutra (`ocupado`, `Obrigado` quando `Pokémon`/sujeito
  masculino; ou formulação impessoal como "Fico feliz por ajudar").
- `Nature` (característica do Pokémon) → **Natureza** seguindo o glossário de
  nomes (usar as formas do glossário exatamente como estão, incluindo caixa alta).
- Nomes de Natureza no banco 187 (`Hardy`, `Lonely`...) seguem a tabela do
  glossário em caixa alta (`ROBUSTA`, `SOLITÁRIA` etc.).
- Strings vazias, pontuação pura, controles puros e fala estrangeira intencional
  (francês, italiano, espanhol, japonês, coreano) permanecem exatamente como estão.
