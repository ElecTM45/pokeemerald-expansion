# Adding and modifying weather

Weather is cheap to add and the cost is almost entirely in knowing which places
to touch — several of which fail silently.

## Weather is a MAP property and cannot be faked

`GetCurrentMapType` and the weather loader read the **ROM header by warp group
and id**, not `gMapHeader`. So the RAM tileset swap that lets one map wear
another's art cannot reach weather. If you want the same physical area with
different weather, you need a second **map** — not a second layout.

That is cheap: give it the same `layout` as the original, so
`gMapHeader.mapLayoutId` is identical and every dispatch keyed on it is
untouched, and give it an empty `scripts.inc` pointing at the original's
scripts. One `map.json`, one `scripts.inc`, an include, a `map_groups.json`
entry, and — **do not forget this** — a `wild_encounters.json` entry and a full
set of object event slots, because it is a new map and inherits none of the
original's declarations. See `engine-traps.md`.

**Name such a map for the WEATHER, not for the area that first wanted it.**
Nothing in it is area-specific, and the next area wanting the same weather then
costs zero.

## REACH FOR A VANILLA WEATHER FIRST

Before spending a constant slot, ask whether the game already has the weather.
A novel weather costs four places and one joining a family costs nine, **all
silent**; a vanilla weather costs **none of them**, because every one of those
places has been right since 2004. The whole cost is the map.

A volcanic-ash map (`WEATHER_VOLCANIC_ASH`) and a sandstorm map
(`WEATHER_SANDSTORM`) can both be
added this way: no constant, no `sWeatherFuncs` row, no `TranslateWeatherNum`
case, no art, no palette.

**But read the battle switch, because a vanilla weather brings its membership
with it.** That is the blizzard's trap inverted. `WEATHER_VOLCANIC_ASH` is
absent from `battle_util.c`'s switch and is cosmetic; `WEATHER_SANDSTORM` is
present, so pointing a theme at it **silently adds** 1/16 max-HP chip damage a
turn to every battle on that map, the player's team included, plus 1.5×
Special Defence for Rock types. Adding a map announces neither direction.
Record the decision — an `INTENT` table in a check of your own is the only place
the question "was this decided, or defaulted?" is answerable at all.

## There are free constant slots

`WEATHER_COUNT` is 24, but **vanilla's** named values stop at `WEATHER_ABNORMAL`
(15) and resume at `WEATHER_ROUTE119_CYCLE` (20). **16–19 are an unused gap**,
already inside the bound, and `sWeatherNames[WEATHER_COUNT]` already sizes for
them.

**Four is all there is, so read `include/constants/weather.h` before claiming a
number is free** rather than trusting the figure above — a project that has
already added weather has already eaten into them, and past 19 there is no room
inside `WEATHER_COUNT` at all. The aggregates at 20–23 are real values, not
padding.

## A WEATHER CAN BORROW A FOLLOWER POKÉMON'S SPRITE

**`WEATHER_ZUBATS` and `WEATHER_SEABIRDS` ship no art at all.** Every other
effect in `field_weather_effect.c` owns a sheet, an `OamData`, an anim table and
a `SpriteTemplate`. These call

```c
CreateObjectGraphicsSprite(OBJ_EVENT_GFX_SPECIES(WINGULL), UpdateFlierSprite,
                           x, y, subpriority);
```

which builds a **plain sprite, not an object event**, from any `OBJ_EVENT_GFX_*`
id, takes your callback, and resolves that species' `overworldData` — sheet,
palette and anims included. `OW_POKEMON_OBJECT_EVENTS` is TRUE, so **every
species** has one. Precedent: `cable_car.c` drives OW sprites with real movement
callbacks.

**BOTH WEATHERS ARE ONE IMPLEMENTATION AND A TABLE.** The FLIERS block holds a
one struct per species — graphics id, how many aloft, spawn period, three
speeds, bob, flight band, whether it reflects — and a flock struct
grouping them. **Adding a flying weather should be a table entry, not code**; if
it is turning into C, read the block first. It is the same rule that applies to
any theme table, and for the same reason: the `tPosY` overflow reached three
weathers because each was written by copying the one next to it.

**Why a weather and not object events**, three times over:

- **The engine destroys object events off-screen.** An effect that exists to
  leave the screen would be torn down mid-exit.
- **A floor's object event slots are a fixed, declared set** — and fully spent.
- An object event sits on a metatile and walks the grid.

**ANCHOR TO THE WORLD: `coordOffsetEnabled = TRUE`.** This file said the
opposite until a player looked at it, so it is worth stating why.

`CreateObjectGraphicsSprite` hands back a sprite with it FALSE, which puts the
sprite in **screen** space — it then holds its screen position while the camera
scrolls, and **that reads as the effect being glued to the player**. It is the
single most visible thing that can be wrong with a flier.

**Count which way the family goes before following one member of it.** Every
weather sprite in `field_weather_effect.c` sets `coordOffsetEnabled = TRUE` —
clouds, snow, petals, leaves, ash. The **rain is the only exception**, and it
gets away with it because a drop is small, fast, and on screen for a handful of
frames. A bird is large, slow and visible for ten seconds. The fliers were
written by copying the rain, which is the outlier.

**The cost is that `sprite->x` and `sprite->y` stop being screen coordinates**,
and every bound test has to add `gSpriteCoordOffset*` before comparing. That is
the *quiet* half: a raw comparison is correct on a map that has not scrolled
yet and wrong the moment the player walks. **The petals and the blizzard each
shipped exactly that**, and each was found by looking at the screen.
A lifetime check should reject any raw `sprite->x`/`sprite->y`
comparison in the update.

Two consequences worth knowing:

- **The range test cannot live in an "exiting" state.** World-anchored, the
  *player* can carry the screen away from a sprite that is still arriving, and
  one that never reaches the exit state flies on for ever holding a sprite slot
  and a palette. Reclaim on range in **every** state.
- **It does not reintroduce the `tPosY` overflow**, which is the obvious worry.
  That bug was seeding a Q7 accumulator with the *position*; keep the
  accumulator holding only the sub-pixel fraction and a `sprite->y` of several
  hundred costs nothing. Measured worst case here is ~1,500, against an s16.

### Reflections are vanilla's, with the object event taken out

`SetUpReflection` / `UpdateObjectReflectionSprite` in `field_effect_helpers.c`
are coupled to `ObjectEvent` in only four shallow places. The parts worth having
are not:

- `CreateCopySpriteAt` is a **whole-struct copy**, so the reflection inherits the
  flier's sheet, images, anims and OAM — and keeping `sheetTileStart` and
  `usingSheet` means it draws **the flier's own tiles**. A reflection costs
  **zero VRAM**.
- `oam.matrixNum |= ST_OAM_VFLIP` is the flip.
- **`y2 = -mainSprite->y2`** inverts the bob for free — which is a reason to keep
  a wingbeat on `y2` and the position on `y` (see the smoothness rules below).
- A **pond-tinted palette**, one per reflecting species, not per sprite.

**A SPRITE WHOSE FRAMES ARE DRIVEN FROM OUTSIDE MUST NOT ALSO ANIMATE
ITSELF**, and this is the half of `SetUpReflection` that is easy to drop.
`AnimateSprites` runs `sprite->callback(sprite)` and **then**
`AnimateSprite(sprite)`. So copying the parent's `oam.tileNum` in the parent's
callback is not enough: the copy still carries the parent's real anim table, and
when the loop reaches its own slot `AnimateSprite` overwrites that frame from an
animation nobody is steering. On screen the reflection keeps whichever facing it
was born with, for ever, and its wings beat out of step.

Vanilla points the reflection at `gDummySpriteAnimTable` — `{ ANIM_END }`, an
animation that finishes immediately — precisely for this. Take all four lines:

```c
reflection->anims = gDummySpriteAnimTable;
StartSpriteAnim(reflection, 0);
reflection->affineAnims = gDummySpriteAffineAnimTable;
reflection->affineAnimBeginning = TRUE;
```

**What makes a reflection sit ON the water rather than float over it is two
settings taken from `sCloudSpriteOamData`:** `ST_OAM_OBJ_BLEND` and
`priority = 3`. That pair is the whole of why a cloud reads as painted onto
what is beneath it. There is no cloud-on-water art anywhere and no tileset
animation — it is the alpha blend and the priority, nothing else.

**Drive the reflection's distance off altitude, and beware the degenerate
form.** `offset = base + (yMax - y)` looks right and is **constant**: the `y`
cancels and the reflection pins itself to one screen row for ever. A true mirror
doubles the rate, which puts a high flier's reflection off the bottom of a
160-row screen. Half the altitude keeps the relationship and stays on screen.

### The lifetime is the entire risk

Worth a lifetime check with a break test per site. Three
allocations per bird that this code did not make:

| allocation | freed by |
|---|---|
| the sprite **sheet** (`OW_GFX_COMPRESS` puts OW graphics through `LoadSheetGraphicsInfo`) | `FieldEffectFreeTilesIfUnused` |
| the flier's **OBJ palette** (`OBJ_EVENT_PAL_TAG_DYNAMIC`) | `FieldEffectFreePaletteIfUnused` |
| the reflection's **tinted palette** — and **no tiles**, it draws the flier's | `FieldEffectFreePaletteIfUnused` |

`DestroySprite` frees **none** of them: its tile-freeing branch is the
`!usingSheet` one, and compressed OW graphics are always `TRUE`. Five rules,
each silent:

1. **Free them by hand**, or every teardown leaks a sheet and one or two of
   sixteen palette slots — and a run leaves a floor every ninety seconds.
2. **Never free tiles for a reflection.** It keeps the flier's `sheetTileStart`,
   so that frees the flier's sheet out from under a bird still flying.
3. **Use the `*IfUnused` scanning helpers, never `FreeSpriteTilesByTag`.** A real
   follower of the same species shares the exact tag.
4. **Destroy before freeing** — the scans count the sprite until `DestroySprite`
   clears `inUse`, so free-then-destroy leaks completely while looking correct.
5. **Read `sheetTileStart` / `oam.paletteNum` / `usingSheet` before the
   destroy.** `ResetSprite` zeroes them, and 0 is a *valid* index — so reading
   afterwards frees **something else's**.

And one data invariant that is not a lifetime but fails as quietly: **two
reflecting species must not share a `reflectPalTag`**, or one wears the other's
colours.

### The cloud blend is free on an underground map, and that is checkable

Every weather here sets `Weather_SetBlendCoeffs(8, BASE_SHADOW_INTENSITY)` with
the comment *"preserve shadow darkness"* — because **there is one global BLDALPHA
and the weather owns it**, and its second coefficient *is* how dark an object
event's shadow is. The clouds set `(12, 8)` instead.

**On these maps that costs nothing.** `CurrentMapHasShadows()` is
`gMapHeader.mapType != MAP_TYPE_UNDERGROUND`, so **on a map that is
`MAP_TYPE_UNDERGROUND` nothing casts a shadow at all** and the blend is free. On
a surface map it is a real trade.

## The four places a novel weather touches

| what | why it matters |
|---|---|
| `sWeatherFuncs` | indexed with **no bounds check**, and vanilla's table ends at 15 |
| `TranslateWeatherNum` | **the one that bites** — see below |
| `sWeatherNames` | debug only |
| the constant itself | the gap at 16–19 |

**`TranslateWeatherNum` is the silent failure.** Without a `case`, a map header
asking for your new weather falls through to `default: return WEATHER_NONE` and
*absolutely nothing happens*. No crash, no warning. The map loads perfectly and
is simply not weathered.

## A weather that joins a FAMILY costs nine places, not four

This is the important correction. Four places is right for a weather unlike
anything else in the game. But **vanilla has no concept of "a rain"** — it asks
that question **nine separate times, by enumerating the three rains it knows
about**:

| where | what it decides | how it fails without you |
|---|---|---|
| `SetNextWeather` | play the rain-*stopping* SFX | the stop sound fires as the rain *starts* |
| `FadeInScreenWithWeather` | use the rain fade path | fades in wrong, wrong colour map |
| the palette-select switch | `useWeatherPal = TRUE` | the weather palette is not used |
| `Rain_Finish` | keep sprites across a change | raindrops torn down and rebuilt |
| `Thunderstorm_Finish` | as above | as above |
| `battle_util.c` overworld→battle | `B_WEATHER_RAIN_NORMAL` | **the weather is cosmetic** |
| `battle_main.c` Weather Ball | `TYPE_WATER` | Weather Ball stays Normal in rain |
| `pokemon.c` `IF_WEATHER` | rain-conditional evolutions | they never fire |
| `TranslateWeatherNum` | existing at all | nothing happens, silently |

Every one is silent and none is near the others. **Grep the weather you are
deriving from before writing anything** — `grep -rn WEATHER_DOWNPOUR src/`
is the entire map.

Some of those are `switch` labels and take a `case`. For the if-chains, add a
predicate (`IsWeatherRainy(weather)`) and use it, so the *next* one costs one
place instead of five. Note that `B_WEATHER_RAIN` already exists as a
battle-side aggregate — which is exactly why the missing overworld-side
predicate is easy to overlook.

Watch out for tables that are **declared and never read**: at least one weather
string table has no references anywhere, so it needs no entry and its absence
is not a bug.

## Read the row in `sWeatherFuncs`, not the name of the constant

`WEATHER_DOWNPOUR` sounds like the calm heavy rain — the thunderstorm is a
*different constant*. It is not. Its `sWeatherFuncs` row is
`{Downpour_InitVars, Thunderstorm_Main, Downpour_InitAll, Thunderstorm_Finish}`,
so it runs the full lightning cycle. The `isDownpour` flag gates only raindrop
sprite speed and angle; nothing in the bolt state machine reads it.
`WEATHER_RAIN` is the only stock rain without bolts, and it is also the
lightest.

So "heavy rain, no lightning" did not exist and had to be built. **The table
row is the truth; the constant name is a hint.**

## Deriving a new weather from an existing one

Often a whole new weather is one table row. Take an existing `InitVars` for the
look you want, and drive it with a different `Main`:

- The rain loops' first three states are numerically identical
  (`Rain_Main`'s 0/1/2 are `THUNDER_STATE_LOAD_RAIN`, `_CREATE_RAIN`,
  `_INIT_RAIN`), so they agree for exactly as long as there is rain to set up
  and part at state 3 — where one walks into the bolt cycle and the other falls
  off the end of its switch. Substituting one for the other gives you the heavy
  rain without the lightning, at the cost of one row.
- Sprite storage can be shared outright. Only one weather runs at a time, so
  another effect's sprite array is free while yours is up. One vanilla array is
  101 entries and the effect using it needs 20.

**Leaning on a coincidence like that state numbering is fine if it fails
loudly.** Inserting a state at the front of either enum breaks it visibly — the
rain never loads at all — rather than subtly.

## Decide explicitly whether it reaches battle

A new weather is **cosmetic until you put it in `battle_util.c`'s
overworld-to-battle switch.** That is a decision, not a default.

**And when your new weather replaces a mechanical one, the default is a
regression rather than a neutral omission.** If an area already ran on
`WEATHER_SNOW` — which is mechanical, giving Ice types 1.5× Defence — then
swapping part of it to a new snow variant that is *not* in that switch quietly
removes the boost. Ask what the area had before, not just what the new weather
should have.

A pleasant side effect of a distinct constant: switches that key on one
specific member still behave correctly. `B_THUNDERSTORM_TERRAIN` keys on
`WEATHER_RAIN_THUNDERSTORM` alone, so a lightning-free rain variant correctly
sets no Electric Terrain.

## Sprite motion: an oscillation has no net travel

Every falling weather in the game moves horizontally by writing `sprite->x2`
from `gSineTable` — one at `/64` is a 4-pixel shiver, another at `/16` a
16-pixel sway. **However wide you make it, it does not go anywhere.** If you
want driving snow or rain that crosses the screen, you must move `sprite->x`
itself and leave `x2` at zero: `x2` is applied at draw time and takes **no part
in the horizontal wrap test**, so a sprite carried out of frame on it never
comes back.

Two things fall out of moving `x` for real:

- **Accumulate the sub-pixel remainder, not the position.** The vertical axis
  uses a Q7 `tPos` accumulator, and copying that for x overflows: `sprite->x`
  is stored relative to `gSpriteCoordOffsetX`, which grows without bound as the
  camera scrolls, so `x * 128` in an `s16` will not survive a large map. Add
  whole pixels to `x` and keep only the fraction — the accumulator stays in
  0–127 forever and `x` remains the single authority the wrap can rewrite.
- **You need a vertical respawn that the original did not.** Wrapping sideways
  keeps a sprite alive indefinitely, so without one they all drift into the
  bottom band and the top of the screen empties. The original never has to
  think about this because its sprites leave downward almost immediately.

Also: **`InitAll` spinning its update loop is load-bearing.** It creates one
sprite per N counter ticks while updating all existing ones each iteration, so
the first sprite is updated a thousand times before the last is created — which
is what stops all of them arriving in a band across the top. Copy that
structure.

## MAKING SPRITE MOTION SMOOTH: two rules, both learned on screen

`WEATHER_ZUBATS` shipped visibly bouncing and neither cause was subtle in
hindsight. Both apply to any sprite, not just weather.

**1. `gSineTable` is Q8.8, so `(gSineTable[i] * amp) >> 8` is EXACTLY ±amp.**
It is easy to write an amplitude without picturing it. ±17 is a **34-pixel
swing on a 160-pixel screen**, and at a wave delta of 7–10 the period is 26–37
frames — two full bounces a second. The peak vertical rate is roughly
`amp × delta × 2π/256`, which there is **4–8 px/frame**.

Calibration worth keeping, since three effects on this branch now sit on this
table:

| effect | amplitude | period | reads as |
|---|---|---|---|
| snow | ±4 | ~128 fr | a shiver |
| leaves | ±10 | 51–128 fr | a sway (on a leaf that is also *falling*) |
| zubats | ±4 | 85 fr | level flight |
| zubats, first try | ±10–17 | 26–37 fr | **bouncing** |

A big fast oscillation is right for something *falling*, where the tumble is
the point. It is wrong for anything in level flight.

**2. Jog the VELOCITY, never the position.** The vertical wander was
`tBaseY += (Random() & 7) - 3` every 45 frames — an instantaneous ±4px
teleport, and a step discontinuity is what turns an undulation into a bounce.
Adding the same randomness to the *speed* is invisible, because position is its
integral: the thing simply starts climbing a little more or a little less. The
same applies to turns — assigning `tDeltaX = -tDeltaX` reverses velocity inside
one frame, which nothing that flies does; ease toward a target instead.

**Measured, because "does it feel smoother" is not a check.** Count the
**fraction of frames whose drawn position moves ≥2px**, over a few seeds. Before:
**54–68% of frames**, peak 8 px/frame. After: **0.6–1.3%**, peak 2 — and those
remaining are the unavoidable case of `y` and `y2` each stepping a pixel on the
same frame. That measurement is a twenty-line script, not a permanent check:
this class of bug is visible in the first second on screen, so it does not need
guarding the way a silent one does.

**And split the axis: position on `y`, wingbeat on `y2`.** Same reason the
leaves keep travel on `x` and the bob on `x2` — fold them together and every
read of `sprite->y`, including the flight-band test, is really reading the bob.

## Palettes

**Never put new colours in `PALTAG_WEATHER`.** It holds `gFogPalette` and is
shared by rain, snow, ash, bubbles and fog, so recolouring it repaints every
weather in the game.

The route is `PALTAG_WEATHER_2`, a lazily-allocated second slot filled by
`LoadCustomWeatherSpritePalette()` — which **clouds and sandstorm already use**,
so there is precedent to copy rather than plumbing to invent. It calls
`UpdateSpritePaletteWithWeather` itself, so the fade comes free. There is only
one such slot, so a `PALTAG_WEATHER_2` weather cannot coexist with clouds or
sandstorm — which never arises, since one weather runs at a time.

If your new weather reuses an existing effect's art, it needs no palette at
all: the existing `PALTAG_WEATHER` is already correct for it.

## Dead machinery is often the next effect's feature

`InitSnowflakeSpriteMovement` writes `tFallCounter`, `tFallDuration` and
`tDeltaY2` on every spawn and **nothing reads them**; `WaitSnowflakeSprite` is
`UNUSED`. A pause-and-resume cycle was built and left inert. Snow does not need
it — but a drifting petal does, and a thing that stalls, hangs and drops again
is most of what separates blossom from confetti falling at a constant rate.

**Before writing new sprite behaviour, look for the `UNUSED` function and the
fields nothing reads.**

## `WEATHER_SNOW` is not a stub

`constants/weather.h` marks it `// Unused` and no vanilla map sets it, but it
is fully wired: an entry in `sWeatherFuncs` with a complete init/main/finish
set, real art, and 16 sprites with two flake sizes, sine drift and screen wrap.
Only the pause-and-respawn cycle above was cut. It is usable as-is, and it is
mechanical in battle when `B_OVERWORLD_SNOW >= GEN_9`.
