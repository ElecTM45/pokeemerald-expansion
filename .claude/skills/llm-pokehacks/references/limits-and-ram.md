# RAM, ROM and other ceilings

## RAM is the first ceiling. ROM becomes one sooner than you expect

**EWRAM is 256 KiB (262,144 bytes) and IWRAM is 32 KiB (32,768 bytes.)** Those
are hardware, they are what the linker prints its percentage against on every
link, and nothing you configure grows them.

A stock pokeemerald-expansion build already uses **~86% of both** before you add
anything — about 225 KB of the 256 KiB — against roughly 6.5 MB free of 32 MB of
ROM. So RAM is what bites first, and most of this file is about RAM.

**But do not read "ROM is not scarce" as a standing fact.** That 6.5 MB is
consumed quickly by anything asset-shaped — an animated sprite set, an imported
tileset pack, added music — and a project can go from 79% to over 90% in a
single feature. Measure with `scripts/rom_budget.py` rather than assuming; see
[the ROM budget](#the-rom-budget) at the bottom for where it actually goes and
which levers return the most.

Three fixed buffers account for most of it. Measured on one build:

| bytes | object |
|---|---|
| 115,968 | `malloc.o` — `gHeap`, one fixed `EWRAM_DATA` array sized by `HEAP_SIZE` |
| 55,308 | `load_save.o` — SaveBlock buffers |
| 20,524 | `fieldmap.o` — `sBackupMapData`, the map grid |

**191,800 bytes between them: 73% of the whole region, and ~85% of everything
that build had in use.** `HEAP_SIZE` is a project constant and does move — it
was `0x1C500` there — so measure your own rather than reusing that row.

Three consequences that surprise people:

**Cutting content frees ROM, not RAM.** Making a whole intro sequence
unreachable freed 6,504 bytes of ROM automatically via `--gc-sections`, and
moved EWRAM and IWRAM by exactly zero. If you are deleting features to make
room, check which room you actually need.

**If EWRAM gets tight, tune `HEAP_SIZE` first.** It is 44% of the whole region
in a single constant, and about half of what a stock build actually uses.
A hack that never opens contests or the Battle Frontier may not need vanilla's
heap. But heap exhaustion fails at *runtime*, so this needs
play-testing rather than a successful link.

**Mark every new static as `EWRAM_DATA`.** Plain statics land in IWRAM, which
has roughly 4 KiB free against EWRAM's ~35 KiB. Watch the linker's IWRAM line on
every build — it is printed automatically and is the cheapest regression test
you have.

`scripts/ram_budget.py` breaks the usage down by object file.

## Free storage you already have

- **`sBackupMapData`** (20,524 bytes) is allocated unconditionally. If you
  generate map data at runtime, generating into it costs nothing extra.
- **`gSaveBlock1Ptr->objectEventTemplates`** is a fixed 64 entries whether a map
  declares one or sixty. Object event templates are free to use.
- **Another weather's sprite pointer array** is free while your weather is up —
  only one weather runs at a time. One vanilla array is 101 entries for an
  effect that uses 20.
- **`include/config/save.h` is a whole file of reclaim switches, and they ship
  `FALSE`.** Its own tally is about **2,516 bytes** recoverable from SaveBlock1
  and 1,274 from SaveBlock2 — Mystery Gift, Mystery Event buffers, union room
  chat, link battle records, match call and more. Flipping any of them shifts
  SaveBlock1 offsets and invalidates existing saves, so **spend that break once**,
  early, and take everything you are going to want at the same time.
- **The link/wireless stack, if you are not shipping link features.** Removing it
  and moving `gLink` and `gRfu` to EWRAM freed 7,348 bytes of IWRAM on one
  project — enough to change which region was the tight one.

## Sprite and object ceilings

| limit | value | what it means |
|---|---|---|
| `MAX_SPRITES` | 64 | for the **whole screen**, including the player, NPCs, field effects and weather |
| `OBJECT_EVENTS_COUNT` | 16 stock | **live** object event sprites, player and follower included |
| `TOTAL_OBJ_TILE_COUNT` | 1024 | OBJ VRAM tiles, shared by every sprite on screen |
| OW palette slots | 12 of 16 (`OBJ_PALSLOT_COUNT`) | slots 12–15 belong to field effects and the interface |

Object events spawn by proximity, so what matters is how many crowd one screen,
not how many exist on the map. **Off-screen ones do not merely go unrendered —
they are destroyed**; see the object-event lifetime section of
`engine-traps.md` before writing anything that drives one at distance.

Weather sprite counts should be chosen against `MAX_SPRITES` — a map with 16
object events plus the player leaves about 47 slots, and field effects need some
of those.

**`OBJECT_EVENTS_COUNT` IS NOT A HARDWARE LIMIT AND CAN BE RAISED.** Nothing
packs an object event id into a nibble — no bitmask over ids, no bitfield, no
literal-16 array standing in for the constant. What it really costs is
**SaveBlock1**: `objectEvents[]` lives inside it at **36 bytes each**, and
SaveBlock1 is capped by its save SECTORS rather than by RAM —
`SECTOR_DATA_SIZE (3968) × 4 sectors = 15,872`. Stock sits at 15,748, so out of
the box it can afford exactly **three** more. The `save.h` switches above buy
room for dozens.

**Overflow is a build error, not a corrupt save.** `src/save.c` carries a
`STATIC_ASSERT` on `sizeof(struct SaveBlock1)`, which fails as *"size of array
'SaveBlock1FreeSpace' is negative"*. Worth overflowing it deliberately once so
you recognise the message.

**Raising it is cheap for a reason worth remembering: VRAM and palettes are keyed
on GRAPHICS, not on object count.** `LoadSheetGraphicsInfo` tags a sheet
`COMP_OW_TILE_TAG_BASE + graphicsId`, so every object sharing a `graphicsId`
shares one tile allocation — eight item balls are *one* sheet. Palettes work the
same way, by tag. A map's VRAM and palette cost tracks how many *distinct* things
are on it, so adding more of the same costs nothing.

**Watch shadows on maps that are not underground.** With
`OW_OBJECT_VANILLA_SHADOWS` `FALSE`, every object gets a shadow sprite — **two
sprites per object** against `MAX_SPRITES`. `CurrentMapHasShadows()` returns
`mapType != MAP_TYPE_UNDERGROUND`, so a cave pays one and a crowded outdoor map
pays double.

Sprite exhaustion degrades gracefully: `CreateSprite` returning `MAX_SPRITES`
sets the object `active = FALSE` and it simply does not appear.

## Field width limits that bite

Several fields are narrower than they look, and overflow silently:

| field | width | used for |
|---|---|---|
| `movementRangeX` | 4 bits | item ball quantity — caps at 15 |
| `berryYield` | 5 bits | berries per tree — caps at 31 |
| collision | 2 bits | only 0 and 1 appear in all of vanilla |
| elevation | 4 bits | 0 transition, 1 water, 3 ground, 4+ raised, 15 multi-level |
| OAM palette slot | 4 bits | **`0xFF` from a failed `LoadSpritePalette` truncates to 15** |

That last one is a real trap: a palette load failing late gives you slot 15,
which will contain whatever happens to live there, rather than an error.

## Map size

`(width + 15) * (height + 14) <= MAX_MAP_DATA_SIZE` (10240). All 785 vanilla
layouts satisfy it; the largest reaches 91.8%.

## The ROM budget

`scripts/rom_budget.py` reads `pokeemerald.map` and answers "where is the ROM
going". Run it rather than reasoning about it.

**Two things will mislead you before you start.** `pokeemerald.gba` is exactly
33,554,432 bytes whatever the build contains, because `gbafix -p` pads to a
power of two — the file size tells you nothing. And an object file's size is not
its ROM cost, because assets are `INCBIN`'d into whichever object references
them, so every species front pic lands in one graphics object and "which file is
big" answers nothing. Attribution has to be **by symbol**, which is why the tool
sizes each symbol by the distance to the next one.

That distance is an approximation, and it lies at section boundaries: trailing
padding is charged to whatever precedes it, so a single symbol next to a
boundary can look enormous. Category totals compare soundly; one symbol does
not.

### The single biggest thing in a stock expansion build is content you may not use

`P_GEN_N_POKEMON` in `include/config/species_enabled.h` defaults every
generation to `TRUE`, so the ROM carries cries, front and back pics, icons,
palettes and species data for ~1,500 species. Measured on one build: **cries
alone were 8.9 MB across 1,159 symbols**, and sound and music together were
9.97 MB — 34% of the whole ROM. Cutting Gen 4–9 returned **9.38 MB**.

**It is not all-or-nothing, which is the part that gets missed.** There are
**539 `P_FAMILY_*` toggles**, and each merely *defaults* to its generation:

```c
#define P_FAMILY_TURTWIG                 P_GEN_4_POKEMON
```

So a project that needs a handful of later-generation species — starters,
a rival's ace, one legendary — can disable the generation and force just those
families back on. Measured on a project doing exactly that, keeping eighteen
starter families across Gen 4–9: cutting those generations still returned
**8.66 MB**.

**EWRAM and IWRAM move by 4 bytes.** Cutting content still does not buy RAM.

**Verify surviving species by the LINK MAP, not by the build succeeding.** A
disabled family is gated with `#if P_FAMILY_X` around its `species_info` entry,
but the SPECIES_ constant survives — `SPECIES_GRENINJA = 658` is still in the
enum. Every reference still compiles, and the species becomes a zeroed
`gSpeciesInfo` row: no stats, no name, no graphics. Nothing fails. The evidence
that a species is really present is its `gMonFrontPic_*` symbol in
`pokeemerald.map`, which is what `rom_budget.py --prefix gMonFrontPic` lists.

Any checker you have written that reads `species_info` as source text cannot see
this and will pass either way.

Two things worth knowing before choosing a cut point. All eight Eeveelutions
live under `P_FAMILY_EEVEE`, so Sylveon and Glaceon survive even a Gen 1-only
build. And a species enum entry named `SPECIES_X_NORMAL` is the base form of a
species that has alternate forms — the bare `SPECIES_X` is a valueless alias
that never appears in a generated id table, while both the graphics directory
and most third-party asset sets call it plain `x`.

### Smaller reclaims

Things many hacks cannot reach at all, and roughly what they hold in a stock
expansion build:

| | | |
|---|---|---|
| Battle Frontier | 335 KB | |
| Colosseum multiboot | 160 KB | `gMultiBootProgram_PokemonColosseum_Start` |
| Contest | 158 KB | |
| Trainer Hill, Secret Bases, Mystery Event | in "other" | |

These are small against the species config, and `--gc-sections` already drops
whatever becomes genuinely unreferenced — making an intro sequence unreachable
freed 6,504 bytes with no edit to a makefile. Reach for the family toggles
first, and only if your species roster genuinely allows it.

## The 32 MB ceiling is physical

Worth knowing before you plan around "we'll find more ROM". 32 MiB is not a
software limit and cannot be raised from the repo. The Game Pak connector carries
**AD0–AD15** (multiplexed address/data) and **A16–A23** — 24 address bits
addressing 16-bit halfwords, so 2^24 × 2 bytes = 32 MiB, and that is the wiring.
The ARM7TDMI's 32-bit address space is irrelevant: there is no pin to reach past
it.

The three cart regions are **mirrors of the same ROM at different waitstates**,
not additional space:

| range | |
|---|---|
| `0x08000000-0x09FFFFFF` | Game Pak ROM, Wait State 0 |
| `0x0A000000-0x0BFFFFFF` | the same ROM, Wait State 1 |
| `0x0C000000-0x0DFFFFFF` | the same ROM, Wait State 2 |

**GBA Video carts really did ship at 64 MB, and they do not help.** The 64 MB
ones carry a Matrix Memory "3D Memory" ROM plus a controller IC, reverse
engineered by mGBA's author in 2015. The registers are write-only and committed
by the write to the first:

| address | register |
|---|---|
| `0x08800180` | command; `0x01` or `0x11` commits |
| `0x08800184` | source address in the 64 MiB physical ROM, masked `0x03FFFFFF` |
| `0x08800188` | destination offset in the cart window |
| `0x0880018C` | block count; shifted left 9, so the unit is **512 bytes** |

**The reason it is useless is the aperture.** Mappings cap at 16 blocks of 512
bytes and the destination must be 512-aligned and below `0x2000` — the entire
remappable virtual space is **8 KB**, and the low 4 KB is pinned holding the
header and loader. That leaves a **4 KB porthole at `0x08001000-0x08001FFF`**
into 64 MB. No configuration makes more than 4 KB of the extra ROM visible, so
nothing can be executed from it. It is a frame-streaming port for a video player,
which is exactly what shipped on it and why no game ever used one.

Three separate blockers if you are tempted: the linker script, `--gc-sections`
and every `const` pointer assume a flat 32 MB; hardware support is mGBA plus the
**EZ-Flash Omega Definitive Edition** and nothing else, with everything else
silently ignoring the register writes and returning stale data; and you almost
certainly have untaken levers above.

Sources: mgba.io/2015/10/20/dumping-the-undumped, `src/gba/cart/matrix.c` in
mgba-emu/mgba, gbadev.net/gbadoc/memory.html.
