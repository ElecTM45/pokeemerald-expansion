# Engine integration — the things that fail silently

Every item here loads, links, runs, and does the wrong thing without saying so.
That is the selection criterion: bugs that announce themselves do not need
documenting.

## Contents

- [Adding a map](#adding-a-map)
- [Wild encounters key on the MAP](#wild-encounters-key-on-the-map)
- [Metatile ids are tileset-pair specific](#metatile-ids-are-tileset-pair-specific)
- [Object events: templates from RAM, count from ROM](#object-events-templates-from-ram-count-from-rom)
- [Object events do not exist off-screen](#object-events-do-not-exist-off-screen)
- [A sprite's palette is found by TAG, and a miss is silent](#a-sprites-palette-is-found-by-tag-and-a-miss-is-silent)
- [A NEW ANIM TABLE MUST BE REGISTERED IN `sStepAnimTables`](#a-new-anim-table-must-be-registered-in-sstepanimtables)
- [An NPC sprite worn by the PLAYER hangs the game](#an-npc-sprite-worn-by-the-player-hangs-the-game)
- [Scripted movement is forced, and runs from its own task](#scripted-movement-is-forced-and-runs-from-its-own-task)
- [Item balls read their contents from ROM](#item-balls-read-their-contents-from-rom)
- [Berry trees write SAVED state](#berry-trees-write-saved-state)
- [Hidden items are BG events, and BG events are ROM only](#hidden-items-are-bg-events-and-bg-events-are-rom-only)
- [Trainer scripts assume inline battle data in three places](#trainer-scripts-assume-inline-battle-data-in-three-places)
- [Two different post-battle pointers](#two-different-post-battle-pointers)
- [`specialvar` reads the return value](#specialvar-reads-the-return-value)
- [Trainer defeat flags are permanent](#trainer-defeat-flags-are-permanent)
- [A context-dependent value hard-coded](#a-context-dependent-value-hard-coded)
- [Map names: `gMapHeader` is RAM, `MAPSEC` tables are not all bounded](#map-names-gmapheader-is-ram-mapsec-tables-are-not-all-bounded)
- [A bare `warp` reads out of bounds](#a-bare-warp-reads-out-of-bounds)
- [A WARP_EVENT does not warp on its own](#a-warp_event-does-not-warp-on-its-own)
- [The border was hardcoded 2×2 for every non-FRLG layout](#the-border-was-hardcoded-22-for-every-non-frlg-layout)
- [Tileset animations: five ways a correct-looking table draws nothing](#tileset-animations-five-ways-a-correct-looking-table-draws-nothing)
- [Porymap silently rewrites a tileset a tool just wrote](#porymap-silently-rewrites-a-tileset-a-tool-just-wrote)
- [A battler's sprite id lies, and its stamp does not survive](#a-battlers-sprite-id-lies-and-its-stamp-does-not-survive)
- [A decompressor writes what the DATA says, not what you asked for](#a-decompressor-writes-what-the-data-says-not-what-you-asked-for)
- [The m4a sound engine: six ways a correct-looking voicegroup plays wrong](#the-m4a-sound-engine-six-ways-a-correct-looking-voicegroup-plays-wrong)
- [Two audio tables, opposite rules](#two-audio-tables-opposite-rules)

---
## Adding a map

Six steps, and missing any of them fails quietly:

1. `data/layouts/<Name>/{map.bin,border.bin}` plus an entry in `layouts.json`
2. `data/maps/<Name>/map.json` plus an entry in `map_groups.json`
3. `data/maps/<Name>/scripts.inc` defining `<Name>_MapScripts::` and `.byte 0`
4. **An `.include` for it in `data/event_scripts.s`**
5. Dispatch branches in `src/overworld.c` if the map needs special load
   handling — there are **two**, the map-load path and the load-from-save path
6. An entry in `src/data/wild_encounters.json` if anything on it should spawn
   Pokémon (see below — this one is the most commonly missed)

**The `.if IS_FRLG` trap.** `data/event_scripts.s` has an `.if IS_FRLG` block
partway down the file. Appending your include after the *last map in the file*
puts it inside that block, where it is silently never assembled for an Emerald
build. The symptom is an unchanged `undefined reference to <Name>_MapScripts`
even though the include is visibly present in the file. Put Emerald-side
additions **above** that block and leave a comment saying why, because the next
person to append will otherwise land inside it exactly as you did.

**Position in `map_groups.json` IS `MAP_NUM`.** Inserting a map in the middle
of a group renumbers every map after it. Anything holding a stored
`location.mapNum` — notably an existing save file — will then resolve to a
different map. Append to the end of a group unless you are prepared to
invalidate saves.

**Sharing a layout is usually what you want.** Several maps can point at the
same `layout`, which means `gMapHeader.mapLayoutId` is identical on all of
them, so every dispatch keyed on `mapLayoutId` keeps working with no edit. This
is how you give the same physical area different map-header properties —
weather, map type, music — without duplicating the layout.

## Wild encounters key on the MAP

`StandardWildEncounter` runs two gates before any custom hook is consulted, and
each fails silently:

1. `GetCurrentMapWildMonHeaderId()` matches `gSaveBlock1Ptr->location` against
   `gWildMonHeaders` — **the real map**, not any layout you may have swapped in
   — and returns `HEADER_NONE` if it is absent from `wild_encounters.json`.
2. It then picks the land or the water branch from the metatile behaviour under
   the player, and returns immediately if **that branch's** table is `NULL`.

So a map needs an entry for itself, carrying the table its own encounter
surface actually reads. The branch is decided by two tile flags and nothing
else:

| behaviours | `TILE_FLAG_HAS_ENCOUNTERS` | `TILE_FLAG_SURFABLE` | branch |
|---|---|---|---|
| `MB_CAVE`, `MB_TALL_GRASS`, `MB_LONG_GRASS`, `MB_INDOOR_ENCOUNTER` | yes | no | land, 12 slots |
| `MB_OCEAN_WATER`, `MB_SEAWEED_NO_SURFACING` | yes | yes | water, **5 slots** |

Read `TILE_FLAG_SURFABLE`, **not**
`MetatileBehavior_IsSurfableFishableWater` — the two disagree, and the
disagreement is exactly underwater seaweed, which is surfable-flagged but not
in the fishable list. `IsWaterWildEncounter` reads the flag, so a seafloor
counts as a water area even though the player is walking on it. Vanilla agrees:
every `MAP_UNDERWATER_*` registers `water_mons`.

Two consequences:

- **`encounter_rate` is live even when the mon table is a placeholder**, because
  the rate is read off the static JSON entry before any hook is called.
- **The slot counts differ.** If you substitute species at runtime, a window
  wider than the branch's slot count leaves entries nothing can ever roll.

A useful habit: make placeholder tables an *unmistakable* species. If your hook
ever stops substituting, a Zubat while surfing is obvious, where a placeholder
Tentacool would let the same failure pass for real.

## Metatile ids are tileset-pair specific

`0x214` is a ladder under `gTileset_Cave` and a grey stripe under
`gTileset_Rustboro`. **Nothing carrying a metatile id can be shared between
areas on different tilesets.**

The important corollary: **a function runs under every tileset it is called
with, so only a table may name a metatile.** A `#define` for one area's floor,
used directly inside a shared function, will paint the wrong thing everywhere
else — and if the id happens to land on a metatile with no encounter flag, that
area silently has no wild Pokémon at all.

This is worth enforcing with a lint: grep your own metatile constants and fail
if any appears inside a function body rather than in a table.

Note also that a *mock or simulation* of your painting code cannot catch this,
because the mock fills from the table while the game fills from whatever the
code actually reads. The mock validates a table, not the code that reads it.

## Object events: templates from RAM, count from ROM

The engine reads object event templates for the current map from the **save
block** (`gSaveBlock1Ptr->objectEventTemplates`, a fixed 64 entries), but takes
the **count** from ROM (`gMapHeader.events->objectEventCount`, read by
`TrySpawnObjectEvents`).

That split is what lets code rewrite where things stand at runtime. It also
means **`map.json` must declare a placeholder slot for every object you might
ever write** — a template past the declared count is simply never spawned, and
nothing says so.

Keep that number in one place and check it, because it lives in two files. And
derive the list of maps to check from a property the engine uses — e.g. every
`map.json` sharing the layout your dispatch keys on — rather than listing map
names by hand. A hand-maintained list of "the maps that are really mine" is
itself the bug: maps added later inherit the behaviour and none of the
declarations.

Other object event facts:

- An object event whose `flagId` is **set** does not spawn. That is how unused
  placeholder slots are hidden.
- **A defeated trainer object still blocks movement.** A boss standing in a
  doorway walls the exit off permanently.
- Templates cost **no RAM to use** — the 64 entries exist whether a map
  declares one or sixty. The real ceiling is `OBJECT_EVENTS_COUNT` (16 **live**
  sprites, player included). See the next section for what "live" means.
- `OBJ_EVENT_GFX_SPECIES()` puts a Pokémon sprite on an ordinary map object,
  and `graphics/pokemon/<species>/overworld.png` already exists for every
  species. Free NPCs with no new art.

## Object events do not exist off-screen

**An object event outside a 19×17 window around the player is destroyed, not
hidden.** `RemoveObjectEventIfOutsideView` keeps only what falls in
`pos.x - 2 … pos.x + 17` by `pos.y … pos.y + 16` (it also spares anything whose
`initialCoords` are in range), and `RemoveObjectEvent` clears the slot.
`TrySpawnObjectEvents` rebuilds it later from its **template**.

**Both of those run only from `UpdateObjectEventsForCameraUpdate`, and
`CameraUpdate` calls it only inside `if (deltaX != 0 || deltaY != 0)`.** So the
whole system is edge-triggered on the camera moving a tile. **A player standing
still runs no spawn or despawn pass at all.**

None of this matters for a vanilla NPC that stands where it was placed. It
matters enormously for anything that moves an object over time — a follower, an
escort, a pursuer, a wandering NPC you want to keep track of. Four consequences:

- **`GetObjectEventIdByLocalId` returning `OBJECT_EVENTS_COUNT` does not mean
  gone.** It means "not currently resident", which for anything more than a
  screen away is the normal state. Code that reads it as death — ending a
  behaviour, marking something finished, freeing state — breaks precisely when
  the player walks away, which is usually when the behaviour mattered.
- **A respawn comes from the template, so an object that moved returns to where
  it started** unless the template moved with it. Vanilla NPCs rely on this;
  anything driving an object at distance must not.
- **To move something while it is despawned, write
  `gSaveBlock1Ptr->objectEventTemplates[i].x/y`.** That is the only handle:
  `TrySpawnObjectEvents` both *tests* and *spawns* from those fields, so
  advancing the template is simultaneously how the thing moves and how it
  reappears in the right place.
- **Moving a template is invisible to the engine until a spawn pass runs**, and
  if the player is standing still one never will. Call
  `TrySpawnObjectEvents(0, 0)` yourself — `(0, 0)` is the correct camera delta
  for a camera that has not moved, and `overworld.c` passes the same on map
  load. It is safe to call repeatedly: it re-runs the engine's own window test
  rather than a copy of it, and `GetAvailableObjectEventId` returns
  `OBJECT_EVENTS_COUNT` for an already-loaded object, so nothing can spawn
  twice.

Also: **the player's collision does not see a despawned object.** The player can
walk straight through the tile one is standing on, which in a one-wide corridor
means the two pass through each other.

Symptom to recognise: something that works only while it is on screen, and that
"dies" or freezes the moment the player gets any distance from it.

## A sprite's palette is found by TAG, and a miss is silent

An `ObjectEventGraphicsInfo` does not point at its palette. It names a
`paletteTag` (and a `reflectionPaletteTag`), and the tag is resolved **at
runtime** against `sObjectEventSpritePalettes` in `src/event_object_movement.c`.
The two live in different files and **nothing connects them at build time** —
the tag is a `u16`, so a graphics info may name a tag the table does not carry
and the build stays perfectly clean.

`FindObjectEventPaletteIndexByTag` returns **`0xFF`** for a tag it cannot find,
and `ObjectEventSetGraphics` guards on it:

```c
u32 i = FindObjectEventPaletteIndexByTag(graphicsInfo->paletteTag);
if (i != 0xFF)
    UpdateSpritePalette(&sObjectEventSpritePalettes[i], sprite);
```

So a missing tag does not crash and does not draw black. **The palette is simply
never loaded**, and the sprite renders its tiles through whatever palette its
OAM slot already held from the last thing drawn there. The symptom is
**corruption that changes with what else is on the map** — which reads like a
VRAM or timing fault and is actually a one-line data omission.

Two consumers do **not** guard the `0xFF`: `LoadObjectEventPaletteCopy` and
`PatchObjectPalette`, which index the table directly. Its own comment says
"paletteTag is assumed to exist". A miss there is an out-of-bounds read, not a
no-op.

**This shipped.** The ~150 FRLG overworld sprites were unguarded for trainer
variety by replacing `IS_FRLG` with `1` in **four** `src/data/object_events/`
files. The palette table is a **fifth site in a different file** and was missed,
so all 145 FRLG sprites drew through stale palettes the moment
`sTrainerClassGfx` started selecting them. The lesson is not about FRLG:
**unguarding sprite data means unguarding its palette registration too, and
those are not in the same file.**

**Write a check for it.** Hold every `paletteTag` in the graphics infos against
the palette table, honour the `#if` guards on both sides, and **refuse to guess
an unrecognised guard** rather than assuming it is off. Give it a break test that
restores the guard and requires the check to fire — see "verifying a check
actually fires" in `SKILL.md`.

### And a SIXTH site, which `grep '#if IS_FRLG'` cannot find

**Some of the guards are TERNARIES, not `#if` blocks.**
`sAnimTable_BrendanMayNormal` in `src/data/object_events/object_event_anims.h`
chose its four `ANIM_RUN_*` entries with

```c
[ANIM_RUN_SOUTH] = (IS_FRLG ? sAnim_RunSouthFrlg : sAnim_RunSouth),
```

A search for the phrase that found the four blocks does not match that line, so
the unguarding left it behind. `IS_FRLG` is 0 in an Emerald build, so the
FRLG-layout pic tables were handed the **Hoenn** run anims.

**The two player sheet layouts disagree about what frames 9–17 are:**

| layout | 9, 10, 11 | 12, 13 | 14, 15 | 16, 17 |
|---|---|---|---|---|
| **Hoenn** — walking sheet + running sheet concatenated | mid-stride S/N/W | south | north | west |
| **FRLG** — running frames from a combined `*SurfRun` sheet at offset 3 | **south** | north (12,13,**14**) | — | west (**15**,16,17) |

So `ANIM_RUN_SOUTH` played 12, 9, 13, 9 — two **north**-facing frames out of
four — and `ANIM_RUN_WEST` played 16, 11, 17, 11, dropping a **south**-facing
frame into a sideways stride. The symptom is a player who runs backwards and
turns to face the camera when running sideways.

**EVERY FRAME INDEX IS IN RANGE UNDER BOTH LAYOUTS.** Nothing overruns, nothing
hangs, and a check that asks whether an anim's frames *exist* passes — which is
what a frames-exist check will do for as long as the bug ships. This is
the wrong-picture cousin of the hang documented in the next section, and it is
strictly harder to catch: the hang at least stops the console.

**The general rule: a build-time test may not decide something that is a
property of the ART.** Once one build compiles both games' sprites, `IS_FRLG`
stops meaning "these sprites are FireRed's" and starts meaning nothing useful.
Pair the anim table to the pic table instead — `sAnimTable_RedGreenNormal` now
carries the Frlg run entries and only the two FRLG avatars use it.
A check can assert that pairing, detecting FRLG layout by the running frames
coming out of a `*SurfRun` sheet — and its break test should cover both
directions plus the restored ternary.

**When you unguard anything, grep for the BARE symbol,** not for `#if <symbol>`.

## A NEW ANIM TABLE MUST BE REGISTERED IN `sStepAnimTables`

**An anim table lives in two lists, and only one of them is the one you edit.**
`sStepAnimTables` (`src/data/object_events/object_event_anims.h`) maps an anim
table **pointer** to the `animCmdIndex` positions that make a walk alternate
feet. `GetStepAnimTable` matches on the pointer and returns `NULL` for anything
absent — and `SetStepAnim` only seeks on a hit:

```c
sprite->animNum = animNum;
stepTable = GetStepAnimTable(sprite->anims);
if (stepTable != NULL)
    SeekSpriteAnim(sprite, animPos);
```

So an unregistered table gets the new anim **number** and keeps the **old
`animCmdIndex`**. `FaceDirection` goes through `SetStepAnim`, which makes the
symptom very specific: **stopping after a run leaves the sprite standing in
whichever running frame it reached.** The right anim is selected, every frame
index is in range, and nothing in any table looks wrong.

**This shipped here for exactly one commit.** Giving the FRLG avatars their own
`sAnimTable_RedGreenNormal` — the correct fix for the frame-order bug above —
moved them off `sAnimTable_BrendanMayNormal`, which *is* registered. Nothing
pairs the two lists.

**The general shape, and it is the third instance in one sprite set:** when a
fix moves data to a new symbol, ask what else was keyed on the old one. For an
object event that is at least three things — the palette tag table, the step
anim table, and the run-anim family — each in a different list, each silent on
a miss.

**A check should require any *walking* anim table the player can wear to be
registered.** Scope it to player-worn sprites from a census rather than to every
table: three vanilla tables (`GroudonSide`, `Rayquaza`, `HoOh`) walk and are
unregistered without being wrong, because nothing asks them to stop out of a run,
and the 81 `sAnimTable_Inanimate` infos are excluded because `SetStepAnim`
returns early on `inanimate`.

## An NPC sprite worn by the PLAYER hangs the game

**An object event's anim table is indexed by an id the ENGINE picks, and
nothing bounds that index.** `StartSpriteAnim(sprite, animId)` reads
`info->anims[animId]` and follows it. There is no length on that array, no
assertion, and no failure mode short of the sprite engine walking whatever the
linker placed after the table as if it were `union AnimCmd`. The usual result is
a **hang**: the game builds, the sprite draws, the console stops on the step
that plays the anim.

**`sAnimTable_Standard` defines anim ids 0–19 and stops.** That is what every
ordinary NPC uses. The player on foot needs **28**:

| ids | family | when the player plays it |
|---|---|---|
| 0–19 | face / go / fast / faster / fastest | standing and walking |
| 20–23 | `ANIM_RUN_*` | running — **including autorun, so the first step** |
| 24–27 | `ANIM_SPIN_*` | warps |

`sAnimTable_BrendanMayNormal` has all 28. Acro bike needs **40**
(`sAnimTable_AcroBike`, wheelies and hops at 20–39); surfing needs 24. A
one-anim sprite like `sAnimTable_FieldMove` answers `ANIM_FIELD_MOVE` (which is
0) **and nothing else** — so a sprite that is fine standing still is a hang the
moment something faces it west.

**FIVE PROPERTIES MAKE A SPRITE WEARABLE, and an NPC entry for the same
character differs in all of them.** `OBJ_EVENT_GFX_LINK_RS_BRENDAN` against
`OBJ_EVENT_GFX_BRENDAN_NORMAL`: `sAnimTable_Standard` vs
`sAnimTable_BrendanMayNormal`, `size` 256 vs 512, `PALSLOT_NPC_SPECIAL` vs
`PALSLOT_PLAYER`, `OBJ_EVENT_PAL_TAG_NONE` vs `..._BRIDGE_REFLECTION` (so no
reflection on water), and a nine-frame pic table where the player's is eighteen.
**Vanilla already tells you this**: FRLG ships `OBJ_EVENT_GFX_RED` for the NPC
and `OBJ_EVENT_GFX_RED_NORMAL` for the avatar, two ids for one character. Copy
that — do not promote the NPC entry, or every NPC using it lands on the player's
palette slot.

**FRAMES ARE THE SECOND HALF.** An anim id that exists but names a frame the
sheet does not have reads a `SpriteFrameImage` past the end of the pic table —
a bogus pointer **and** a bogus length handed to a copy. The RS sprite had this
too: its running sheet had been sitting in `object_event_graphics.h` since the
import, referenced by nothing, because an NPC pic table describes the walking
half alone.

**A check guards it**, and the technique is
worth copying: the required anim set is taken from the **default outfit's sprite
for the same slot** rather than hard-coded, because the vanilla player's own art
is what the engine was written against. Every other sprite must define a
superset. That is what lets the FRLG sprites pass while looking nothing like the
Hoenn ones — 16×32 against 32×32, different tables, supersets throughout. **A
version that demanded the shapes MATCH flagged twelve correct pairings**, which
is the too-loud failure mode.

## Scripted movement is forced, and runs from its own task

**There is no collision-testing walk action.** The movement actions —
`MOVEMENT_ACTION_WALK_*` and friends, what an `applymovement` script emits and
what any path finder you add will emit too — are all forced. Collision is tested
by whatever *decides* the step: a `MOVEMENT_TYPE_*` handler calling
`GetCollisionInDirection`, or your own search before it emits the action. Never
by the action itself.

So an object walking a path computed a moment ago will walk **through** the
player if the player has since moved into it, and there is no flag to turn on.
The fix is always to shorten the commitment or to stop the object, never to make
the step test anything.

**`ScriptMovement` steps objects from its own task**, independent of anything
you run per frame. Two things follow:

- **Gating your own update on `ArePlayerFieldControlsLocked()` does not stop a
  walk already in flight.** The object keeps moving under menus, scripts,
  textboxes and the trainer approach sequence. If a behaviour must end when a
  script takes over, it has to be ended *by* that script's entry point — for
  trainer battles that is `CheckTrainer`, immediately before
  `InitTrainerApproachTask`, which is where the field controls get locked.
- **`ScriptMovement_StartObjectMovementScript` returns FALSE on SUCCESS.** TRUE
  means the object still had an unfinished script and the new one was
  **rejected**, with the old pointer still installed and being walked. A new
  movement issued mid-walk is therefore silently discarded unless the current
  one is cancelled first.

Stopping the script is also not the same as stopping the object.
`ScriptMovement_StopObjectMovement` ends the *script*, but the action already in
progress completes. `ObjectEventClearHeldMovementIfActive` is what ends that.

**Object coords jump to the destination when a step begins**
(`InitNpcForMovement` → `ShiftObjectEventCoords`), so `currentCoords` is where
the object is *going*, not where it is drawn. That is useful rather than
annoying: it lets you catch an overlap on the frame it starts, before the sprite
has slid through.

## Item balls read their contents from ROM

`item_ball.c` looks an item up as
`gMapHeader.events->objectEvents[localId - 1].trainerRange_berryTreeId` — the
**ROM** template array, not the save block copy. So an item written into a
generated template is ignored and every ball hands over whatever `map.json`
declared. Quantity has the same problem via `movementRangeX`, which is
additionally a **4-bit field** capping at 15.

This is the one place in the engine that gets it wrong;
`GetObjectEventTemplateByLocalIdAndMap` is the correct accessor and everything
else uses it.

**Do not patch it.** A template's `script` pointer *does* come from the save
block, so pointing your objects at a script of your own means the broken path
is never entered:

```
MyMap_EventScript_ItemBall::
	specialvar VAR_RESULT, MyProject_PrepareItem
	finditem VAR_RESULT, VAR_0x8009
	special MyProject_HideTakenItem
```

Keep the shape identical to the engine's own `Common_EventScript_FindItem` —
set the item and amount, then let `finditem` do the message, fanfare, pocket
and `removeobject` — so a generated ball behaves exactly like a hand-placed one.

**`removeobject` does not keep a ball gone.** It removes the *object*; the
template it spawns from still says a ball is there, so it returns as soon as
the player walks out of range and back. The template must move off the map
(`x = y = INT16_MAX`), which is what the Battle Pyramid does for this exact
reason.

Key that on **whether the object is still there**, not on whether the item
reached the bag — `Std_FindItem` only removes the object on success, so a full
bag correctly leaves the ball standing with no special case.

## Berry trees write SAVED state

`gSaveBlock1Ptr->berryTrees[]` is a fixed 128-entry save block array and
`PlantBerryTree` writes into it. That puts berry trees on a different schedule
from everything else.

**This generalises well beyond berries.** Any code that prepares a map runs on
*every* load of that map, including load-from-save. Anything it does that
touches saved state will therefore be re-done every time the player reloads —
regrowing picked berries, respawning collected items, resetting flags.

The distinction to use: **the object event template loader does not run on the
load-from-save path.** So split the work — choose positions and contents at
prepare time, touching nothing saved, and do the saved-state write from the
template loader. Trainer defeat flags, hidden item flags and berry planting all
rely on this same property.

Berry specifics, if you need them:

- **`MOVEMENT_TYPE_BERRY_TREE_GROWTH` is how the engine recognises a tree at
  all** — it scans object events for that movement type. Not decoration.
- The tree id rides `trainerRange_berryTreeId`, the same field trainers use for
  sight range. Vanilla names ids 0–89 of 128, so custom ones start above that.
- Plant straight to `BERRY_STAGE_BERRIES` with `allowGrowth = FALSE` — the
  growth clock is real time. Then **overwrite `berryYield`**, because
  `CalcBerryYield` derives the stock 2–6 spread from watering that never
  happened. It is a 5-bit field.
- Blank unused slots with `RemoveBerryTree` rather than leaving them hidden: the
  template is invisible either way, but a live tree in the array is still found
  by anything that scans them.
- `ItemIdToBerryType` returns `BERRY_ID_NONE` for a non-berry, so a wrong item
  name in a table plants a **blank patch of dirt** and nothing in the build
  complains. Validate the names.

## Hidden items are BG events, and BG events are ROM only

Unlike object events, `bgEvents` are **never** copied to the save block —
`GetBackgroundEventAtPosition` reads `mapHeader->events->bgEvents` directly. So
the template seam that carries objects does not reach them at all.

But `gMapHeader.events` is a **pointer in a RAM struct**. Copy the ROM header's
events wholesale into your own EWRAM `struct MapEvents`, swap only `bgEvents`
and `bgEventCount`, and repoint at the copy — warps, coord events and the
object event count all keep saying what `map.json` said. `struct BgEvent` is 12
bytes; `struct MapEvents` is four counts and four pointers.

It has to run **on every load**, because `gMapHeader` is assigned wholesale
from ROM each time. That is also what makes it free to undo: warp anywhere else
and the pointer is ROM's again.

- **`elevation` must be `ELEVATION_TRANSITION`.**
  `GetBackgroundEventAtPosition` matches when the event's elevation equals the
  *player's* or is transition.
- The engine derives a hidden item's flag as
  `hiddenItemId + FLAG_HIDDEN_ITEMS_START`, so **the ids you choose are flags**
  and must be ones nothing else owns. Vanilla's block runs 0x00–0x6F. Assert
  the arithmetic rather than trusting a comment — a collision marks a vanilla
  hidden item collected on a save that never went near it.
- The Dowsing Machine works on these for free, because
  `ItemfinderCheckForHiddenItems(gMapHeader.events, …)` takes the events as a
  **parameter** rather than reaching for the global.
- `item_use.c` refuses to start dowsing while surfing or underwater, so hidden
  items on water surfaces are unreachable by design.

## Trainer scripts assume inline battle data in three places

If a trainer picks its opponent at runtime, its script has no inline
`trainerbattle` data — and the engine parses trainer scripts as battle data in
three separate places. **The frontier facilities have an explicit branch at all
three**, which is the map for where yours go:

| site | what it reads |
|---|---|
| `ConfigureAndSetUpOneTrainerBattle` | script bytes as `TrainerBattleParameter` |
| `GetTrainerFlagFromScriptPointer` (sight check) | opponent id from script |
| double-battle mode check in `trainer_see.c` | battle mode from script |

If you add anything else that picks an opponent at runtime, grep for the
facility branches first.

## Two different post-battle pointers

- Winning leaves via `gotobeatenscript` → `TRAINER_BATTLE_PARAM.battleScriptRetAddrA`
- Talking to an already-beaten trainer leaves via `gotopostbattlescript` →
  `sTrainerBattleEndScript`

Leaving `battleScriptRetAddrA` NULL makes the engine fall through to
`EventScript_TryGetTrainerScript`, which loops straight back into
`gotobeatenscript` — an infinite script loop that never releases player
control. **Set both.**

Both point at the same script in practice, which means **a post-battle script
runs again on every later conversation** — that is how the engine says "nothing
to fight here". Anything one-shot in it (a reward, an item) must sit behind a
flag or the player farms it by talking. Anything that opens the way out must
sit *outside* that flag, or a reload strands them.

## `specialvar` reads the return value

`ScrCmd_specialvar` is `*ptr = gSpecials[index]();`. `data/specials.inc` is
assembly, so there is no prototype and **nothing warns**.

A `void` special used with `specialvar` hands the script whatever is left in
`r0`, which after the epilogue is the return address — never 0, never 1, so
every `goto_if_eq` against `TRUE`/`FALSE` silently takes the wrong branch.

**Every `specialvar` target must return `u16`.** Writing `gSpecialVar_Result`
inside a `void` special instead compiles, links and runs — it just answers
wrong. Plain `special` (no var) is unaffected and may stay `void`.

## Trainer defeat flags are permanent

They were designed for a game where you fight each trainer once ever. If you
reuse stock trainers, clear their flags **once per map load, at template-load
time**.

Clearing at battle setup does not work: the battle script checks the flag
immediately after running that special, so the trainer never registers as
beaten and rematches forever.

Also keep trainer ids **distinct within a map** — the flag is derived from the
id, so two slots sharing one leaves a trainer that refuses to battle.

## A context-dependent value hard-coded

The most repeated bug shape there is: a constant that was correct for every
case that existed when it was written.

Real examples, all of which shipped:

| what was hard-coded | what it cost |
|---|---|
| a floor metatile id | one area had no wild Pokémon at all |
| object event elevation `3` | the player walked through every NPC on a water map |
| an elevation when drawing an exit | a map became impossible to leave |

That last one is worth understanding: `IsElevationMismatchAt` blocks movement
between two *different* non-zero elevations, so an exit drawn at elevation 3 on
a map the player walks at elevation 1 appears somewhere they cannot step.

When you add a per-area property, **grep for the constant, not just the field**
— the field will have been threaded through most paths and missed on one.

## Map names: `gMapHeader` is RAM, `MAPSEC` tables are not all bounded

Three facts, in the order they matter.

**`gMapHeader` is `EWRAM_DATA`, not ROM** (`src/fieldmap.c`). It is a RAM copy
made on every map load, so `gMapHeader.regionMapSectionId` can be **assigned at
runtime**, the same way the events pointer is already repointed. A map reused
for several different places does *not* need one map per name. Assume it is ROM
and you will build maps you did not need.

**A shared map means a shared name.** The name in the map-name popup comes
from that field, so every area sharing one map announces whatever that map's
`map.json` declared — one name, said aloud everywhere the map is reused, until
something rewrites the RAM copy.

**Both mapsec headers are GENERATED and gitignored.**
`include/constants/region_map_sections.h` and
`src/data/region_map/region_map_entries.h` come from
`src/data/region_map/region_map_sections.json` through jsonproc. Editing either
header directly **builds, links, runs and passes every check** — and is then
erased by the next regeneration, having never appeared in a commit. `git status`
showing fewer modified files than you edited is the only signal. Add the section
to the JSON; one list generates both, so the enum and the entries table cannot
drift.

**Adding a `MAPSEC` without a `gRegionMapEntries` row reads out of bounds.**
`gRegionMapEntries[]` (`src/data/region_map/region_map_entries.h`) is an
*unsized* array — currently 209 rows — and `GetMapName` guards with
`regionMapId < MAPSEC_NONE` (`src/region_map.c`). Those two bounds are equal
only by convention. Insert a `MAPSEC_*` before `MAPSEC_NONE`, skip the entries
row, and the guard passes while the index runs past the end. Every new section
needs both.

Two smaller notes for the same job. `regionMapSectionId` is `mapsec_u8_t` — a
**u8** — so the ceiling is 255 against 209 used, about 45 free. And
`sMapSectionToThemeId` (`src/map_name_popup.c`) is sized
`[MAPSEC_COUNT - KANTO_MAPSEC_COUNT - 1]`, so it grows with the enum and new
entries default to theme 0 rather than reading OOB — benign, but a new name
gets a default popup theme unless one is chosen.

**The save-select screen shows no location at all.** Emerald's continue window
draws exactly four things — player, Pokédex, time, badges
(`MainMenu_FormatSavegameText`). The location line is a FireRed feature. Naming
a map does not make it appear there; that is a separate field competing for a
window with no spare row (`MENU_HEIGHT_WIN2` is 6 tiles, rows at y=17 and y=33,
next window at tile row 9).

**And the RAM patch does not reach everything.** `GetCurrentRegionMapSectionId`
(`src/overworld.c`) does **not** read `gMapHeader` — it calls
`Overworld_GetMapHeaderByGroupAndId` on the saved location and reads the **ROM**
header. So a Pokémon's met location still records what `map.json` declares,
however many times the RAM copy was rewritten. This is the same shape as
`GetCurrentMapType` going through `GetMapTypeByWarpData`: patching the RAM
header buys you everything that reads `gMapHeader` and nothing that re-derives
the header from warp data.

When you patch a header field at runtime, **grep every reader of that field**
and sort them into the two groups before believing the change is complete.

---

## A bare `warp` reads out of bounds

**Always give `warp` a warp id or an x/y pair.** `warp MAP_X` on its own is the
tidiest-looking form and the only one that is broken.

`formatwarp` fills the missing coords with `-1`. `ScrCmd_warp` then puts those
through `VarGet`, and **`VarGet(0xFFFF)` is an out-of-bounds read**:
`GetVarPointer` sends anything at or above `SPECIAL_VARS_START` to
`gSpecialVars[id - 0x8000]`, so `0xFFFF` indexes **element 32767 of a 22-entry
array** — a pointer fetched 131068 bytes past its end, out of
`event_scripts.o`'s own script data — and then dereferences it. `x` and `y`
come back as whatever was lying there.

`SetWarpDestination` narrows them to `s8`, so the low byte decides the symptom,
and the common one is a coordinate outside the map. **Outside the map is not a
black screen.** It is the map's **border metatile tiled to the horizon**, with
the map's music playing and the player able to walk — which reads as
"teleported into the void" and sends you hunting the warp logic, where
everything is correct.

**The reason this deserves a check and not a comment: it is stable per build.**
That address holds ordinary script data, so a build either works or does not,
consistently — and it flips when *an unrelated script somewhere else grows and
moves those bytes*. A bare warp can ship working for months and then break
because a menu three files away got longer. Nothing about the warp changed.

Worth a lint of your own: fail on any argument-less warp. Vanilla never relies
on the form — of 197 warp-family calls in the tree, not one is bare.

Note that `warphole` is **not** affected — it is declared `map:req` with no
coord parameters and reads the player's live position instead, so its bare
vanilla call sites are correct. Check the macro in `asm/macros/event.inc`
before assuming a command takes the `formatwarp` path.

---

## A WARP_EVENT does not warp on its own

`TryStartWarpEventScript` only fires when `IsWarpMetatileBehavior` is true for
the tile the player stepped onto. **A warp event placed on a tile whose metatile
behaviour is 0 is dead.** Nothing fails at build time, nothing appears in a log,
Porymap draws the warp marker exactly as it draws a working one, and the player
walks over it. The old rest stop shipped with three dead warps at once.

The fix is a behaviour, not a coordinate. Two useful facts:

**Clone the metatile, do not edit it in place.** A forest gap or a floor tile you
want to warp from is usually art that is placed elsewhere too, and giving it a
door behaviour globally makes every other placement warp. Cloning into a free
slot costs nothing — Shady Forest had 326 empty metatile slots.

**`MB_NON_ANIMATED_DOOR` beats `MB_SOUTH_ARROW_WARP` for a DEPARTURE tile.** An
arrow warp can only be entered from one direction; a door can be stepped onto
from any. A departure tile's arrival facing is never seen, so the door is
strictly freer. The engine accepts it — `IsWarpMetatileBehavior` calls
`MetatileBehavior_IsNonAnimDoor`. Porymap's `warp_behaviors` config does not list
it, but that is Porymap's UI hint, not the engine's rule.

Do this with a script rather than by hand-editing `map.json`, for exactly this
reason: the behaviour and the warp have to agree, and only one of them is visible
in the map editor.

---

## The border was hardcoded 2×2 for every non-FRLG layout

**Fixed on this branch as of `ca163f5698`** — recorded because the shape of the
bug is worth knowing and because anything merged from upstream still has it.

`GetBorderBlockAt` had two branches:

```c
if (mapLayout->isFrlg)
{
    // reads borderWidth / borderHeight properly
}
int i = (x + 1) & 1;
i += ((y + 1) & 1) * 2;     // everything else: hardcoded 2x2
```

So an Emerald-mode layout declaring a 3×2 border **was tiled as 2×2**, with
nothing to say why. `layouts.json` accepted the field, Porymap showed it, and the
game ignored it.

**This was LATENT, not an observed regression.** Before the fix, zero Emerald-mode
layouts declared a non-2×2 border — all seven that did were FRLG, which already
worked. Nothing was being mistiled. The trap is what happens the first time you
try. The case that forces it is a **procedurally generated layout whose cell
size is not 2** — a generator working on a 3-metatile cell wants a 3-wide border
so the border tiles in step with the cell grid instead of drifting against it.
Its `border.bin` grows from 8 bytes to 12. Hand-drawn maps that want a taller
motif at the map edge hit the same wall.

The two branches only ever differed in the indexing — `MAPGRID_IMPASSABLE` is
`#define`d as `MAPGRID_COLLISION_MASK`, so the mask was identical either way, and
the FRLG path is now the only path.

**The precondition is that EVERY layout declares its dimensions**, because that
path divides by `borderWidth`. **458 of the 802 layouts carried none** at the
time of the change; they all say `2,2` now, which is exactly what the hardcoded
path did, and `tools/mapjson/mapjson.cpp` emits the bytes for every layout rather
than for FRLG only. **A layout reaching there with 0 divides by zero.**

There are 804 layouts today — the hub added two. Note that the repo's own
comments at `src/fieldmap.c:68` and `tools/mapjson/mapjson.cpp:808` say "459 of
the 803", which is off by one on both counts; the measured figures are above.

---

## Tileset animations: five ways a correct-looking table draws nothing

The `.anim` record system (`include/tileset_anim_records.h`) moved the VRAM base
out of C literals and into data, which removed one silent failure and made four
others checkable. All five are worth a check; this is what it would be guarding
against.

**1. The animated tiles are on no metatile.** Writing an animation into tiles
nothing references is not an error at any level — the frames are in the ROM, the
C compiles, and nothing moves. Nothing else in the build has an opinion about
whether a tileset's animated tiles are actually placed.

**2. `counterMax` does not divide the record's period.** Vanilla wraps the timer
at a blanket 256, which is a power of two — and `ANIM_MODULO` exists precisely
for periods that are not, so the two cannot divide evenly and **one frame is held
for a double-length tick once per cycle**. Emit the LCM of every record's period
instead: `period = (ANIM_MODULO ? wrap : wrap + 1) << shift`.

**Vanilla Emerald does not have this bug and this project created the case.**
General's stock records are all 64 or 128, so 256 divides them and nothing
stutters. Adding a 96-tick palette swell to that table made 256 wrong, and
`gAnimTable_General` now declares `.counterMax = 384 // lcm(64, 64, 128, 64, 64,
96)`. Tables that are entirely power-of-two still come out at 256 and are
unchanged.

**3. Records at DIFFERENT masks, if you reintroduce the source ROM's early-out.**
Read this one carefully, because the obvious optimisation is a trap.

The ROM this format came from **breaks out of the loop at the first record whose
phase is past the current tick**, on the grounds that a phase-sorted table can
hold nothing later that matches. **That is only true while every record shares a
mask.** As soon as one record runs at a different rate, `cur = timer & rec->mask`
differs per record and the comparison is between two different clocks —
measured, General with the wind grass added **loses `LandWaterEdge` on 4 ticks in
64**, silently.

`RunAnimTable` in this tree therefore has **no early-out**, deliberately, and
says so at the site. The break saved perhaps twenty compares a frame on a
ten-record table, which is not worth a class of bug that appears only when
someone mixes rates — which is exactly what a wind record does.

**A general hazard, met while writing this up:** a check that asserts sortedness
because of an early-out will outlive the early-out. Keep the invariant if you
like sorted tables, but say in the message that it is convention — otherwise the
failure sends the next reader hunting for code that was deleted.

**4. More than 20 transfers in a frame.** `AppendTilesetAnimToBuffer` takes at
most 20 and **the bounds check has no `else`** — extras are dropped in silence.
This is why vanilla spreads effects across phases, and why the records keep
doing so.

**5. A wind record whose last `seq` entry is not the rest posture.**
`ANIM_SRC_WIND` reads `field_weather`'s leaf gust rather than the clock, and
**while the gust is under the trigger the record holds its LAST entry.** Put a
mid-motion frame there and the grass stays bent whenever it is calm. Vanilla's
own long-grass order ends correctly already: `[1,2,0,3,0,3,0]` is displace, peak,
rest, overshoot, rest, smaller overshoot, settled.

One more that is not a trap but is load-bearing: **a VRAM tile draws identically
everywhere on screen.** One record moves every patch of grass, every bulb, every
wave at the same instant, which reads as the screen flashing rather than as
motion. Travelling motion needs phase COPIES placed by position — `(x + y) &
(spread - 1)` — and the copies cost metatiles, which is what decides whether an
effect can be a tile animation at all. General has 7 free metatiles of 512, which
is why its water swell had to be a palette animation instead.

---

## Porymap silently rewrites a tileset a tool just wrote

**Porymap's file watcher does not work over the WSL path.** Its log says
`Failed to monitor project files` and then nothing else about it. If a script
writes a tileset while Porymap has that project open, Porymap never notices, and
**the next save writes its stale in-memory copy back over your work** —
`metatiles.bin`, `metatile_attributes.bin` and every palette.

What makes it invisible is that every piece survives on its own. The tiles are
still in `tiles.png`. The animation frames are still there. The C still compiles,
because VRAM addresses are numbers and an animation pointing at unreferenced
tiles is not an error. Only the RELATIONSHIP between them is gone. The build
stays clean and every other check passes.

Two defences, and use both:

- **Close Porymap, or reload the project, before running any tileset tool.**
- **Write a check that asserts the relationship**, the way
  a tileset-animation check does. Name the rule, then assert the pairing that
  makes it true — that a record's `dest` tiles are reachable from a metatile, and
  that the table is still hooked to its tileset.

---

## A battler's sprite id lies, and its stamp does not survive

Anything that writes to a battler's sprite in battle — streaming frames,
recolouring, swapping tiles — hits two separate traps, and the second only
appears after the first is fixed.

**`gBattlerSpriteIds[battler]` is often not that battler's mon sprite.** At load
time it has not been created yet: `BtlController_HandleDrawTrainerPic` calls
`BattleLoadMonSpriteGfx` and only *then* `CreateSprite`, so the id still holds
whatever was there before. And the trainer slide code deliberately assigns
`gBattlerSpriteIds[battler] = gBattleStruct->trainerSlideSpriteIds[battler]`, so
it is sometimes a trainer's on purpose. Writing to the wrong sprite's tiles
produces a band of garbage through a healthbox, or a Pokémon frame drawn over
the opposing trainer. A healthbox is redrawn only on an HP change, so one bad
write at send-out looks like permanent corruption.

The engine stamps `data[0] = battler` and `data[2] = species` when it creates a
battler's mon sprite, and checking both is the only discriminator available.
Mon and trainer sprites come from the same `gMultiuseSpriteTemplate` and share
`frameImages` after `AllocateMonSpritesGfx`, so template and image pointers do
not distinguish them.

**But the stamp does not survive a mon animation.**
`Task_HandleMonAnimation` (`src/pokemon_animation.c`) zeroes `data[0]` and
`data[2..7]` for the duration and restores them from what it saved — except it
saves `data[0]` as `oam.paletteNum`, and saves `data[2]` off a sprite whose
scratch an earlier animation may already have cleared. Measured after a KO
animation, the surviving battler's `data[2]` came back as **1** rather than its
species, and nothing ever set it right.

So a guard written on the stamp alone passes at first and then fails for the
rest of the battle. Latch the sprite id the first time the stamp proves it and
accept that id afterwards, clearing the latch wherever the sprite is reloaded
(`BattleLoadMonSpriteGfx` is the hook for switch-in *and* transform). Both
protections survive: a stale id at load time is rejected because the latch is
clear, and a re-pointed trainer id matches neither the stamp nor the latch.

The symptom shape is worth recognising, because it does not look like a guard
bug: the code keeps running and keeps writing to its own buffer, and only the
VRAM copy stops. The sprite freezes, and then appears to *recover* on opening
the Bag or the party menu — because those recreate the sprite and restamp it.

**Headless tests cannot see any of this.** `gTestRunnerHeadless` swaps
`sMonAnimFunctions` out for `WaitAnimEnd`, which saves and restores cleanly, so
a test written for the freeze **passes against the live bug**. Use
`FORCE_MOVE_ANIM(TRUE)` in any battle test that goes near a mon animation. And
nothing headless knows which sprite the tiles actually reached, so anything
writing OBJ VRAM gets looked at on a screen before it is believed.

## A decompressor writes what the DATA says, not what you asked for

`DecompressDataWithHeaderWram` and everything built on it —
`LoadSpecialPokePic`, `HandleLoadSpecialPokePic`, the egg and trainer variants —
take a destination pointer and **no size**. How much they write is a property of
the *compressed data's header*, not of the destination and not of what the caller
intends to use.

**A Pokémon front pic in an expansion build is two frames.**
`graphics/pokemon/<species>/anim_front.png` is **64×128**, `MAX_MON_PIC_FRAMES`
is 2, and `MON_PIC_SIZE` is the size of **one** frame. So the obvious-looking

```c
buf = AllocZeroed(MON_PIC_SIZE);       // 2048 - one 64x64 frame
LoadSpecialPokePic(buf, species, personality, TRUE);   // writes 4096
```

overruns by exactly 2048 bytes every time, whatever the species. Back pics are
the same shape.

**The symptom is a freeze nowhere near the write.** The overrun lands on the next
heap block's header, and nothing goes wrong until something walks the list —
typically the caller's own `Free`, or an unrelated `Alloc` several frames later.
The build is clean, no assertion fires, and the stack points at `malloc.c`.

**Size the buffer from the frame count; copy out only the frame you want.** For a
Pokémon pic that is `MON_PIC_SIZE * MAX_MON_PIC_FRAMES`. Trainer pics go up to
`MAX_TRAINER_PIC_FRAMES`, which is **5** — and the story of that number is the
rest of this entry.

**THIS ENTRY USED TO NAME `CreatePicSprite` AS THE REFERENCE FOR DOING IT
RIGHT.** It sized `Alloc(PIC_SPRITE_SIZE * MAX_PIC_FRAMES)` from the constants,
which is the correct *shape* — and it overflowed anyway, because the constant was
a guess:

```c
// Red and Leaf's back pics have 5 frames, but this is presumably irrelevant
// in the places this is used.
#define MAX_TRAINER_PIC_FRAMES 4
```

`TRAINER_BACK_PIC`'s first argument is named `yOffset` and is **used as a frame
count** by `CopyTrainerBackspriteFramesToDest`, which copies exactly that many
frames into whatever buffer it is handed. Red and Leaf declare 5. Every path
that *copies* — the outfit picker, the trainer card, the dome info cards — wrote
2 KB past an 8 KB allocation. The battle path is the one where the guess held,
because `SetMultiuseSpriteTemplateToTrainerBack` points the sprite template
straight at the ROM frames and copies nothing.

**The symptom was a freeze with a STRAY SOUND EFFECT playing** — the picker
redraws both trainer pics on every cursor move, so it overran the heap twice a
second and eventually walked over something audible. Nothing in the failure
resembled its cause.

Three lessons, in order of how much time each is worth:

- **A buffer sized from a constant is only as right as the constant.** The shape
  of that `Alloc` was textbook. The number in it was a guess someone wrote down
  as a guess.
- **Size per kind, not by `max()` of two kinds.** `MAX_PIC_FRAMES` was
  `max(MON, TRAINER)`, so raising the trainer bound would have added 6 KB of heap
  to every mon pic on every screen. `isTrainer ? MAX_TRAINER_PIC_FRAMES :
  MAX_MON_PIC_FRAMES` is both correct and cheaper.
- **`CreateTrainerPicSprite` returns `0xFFFF` on a failed `Alloc`**, and callers
  store it in a `u8`. That becomes sprite id `0xFF`, and `gSprites` has 65
  entries. A bigger allocation makes a previously unreachable path reachable.

A check should hold every declared count against
the buffer, against the pixels behind the symbol, and against the frames its
anims name. It is a script and not a `STATIC_ASSERT` because two of those three
numbers — PNG dimensions, and counts inside compound literals in a
thousand-row table — **are invisible to the compiler, which is the asymmetry
that made the bug possible.**

The same caution applies to any `INCBIN`-backed compressed blob whose frame count
lives in the art rather than in the code: **adding a frame to a .png silently
changes how much every decompression of it writes.**

---

## The m4a sound engine: six ways a correct-looking voicegroup plays wrong

Every one of these shipped in a clean build that passed every check, and each
was found by listening, not by tooling. They are grouped because they share a
shape: a number that is right in one machine's units and meaningless in the
other's, or a field nothing reads.

### A sample blob must be 4-byte aligned, or the mixer reads garbage

`struct WaveData` is `{ u16 type; u16 status; u32 freq; u32 loopStart; u32 size; }`
(`include/gba/m4a_internal.h:39`) and the mixer loads the three words with 32-bit
ARM loads. **An unaligned `LDR` on ARM7 does not fault — it ROTATES the word.**
So a blob that does not start on a 4-byte boundary hands the mixer a garbage
rate, a garbage loop point and a garbage length, and it walks off into whatever
ROM follows.

It sounds like a cart being pulled mid-game. Not a wrong note — noise.

229 of 229 imported samples shipped this way because the generated block in
`direct_sound_data.inc` carried no `.align 2`, which every one of the 1,363
hand-written entries beside it has. Reading the header in Python looked fine,
because Python does not care about alignment; only the ARM load does. Measured:

    dp_wa1000_001   freq true 65,646,592   engine saw 1,073,786,880

Vanilla's Phoneme block has no per-label `.align` and is aligned anyway, because
every blob before it happens to be a multiple of four long — so a source-only
rule reports 51 false positives. **The linker map is the authority.**

### `voice_directsound`'s base key is DEAD DATA outside `voice_keysplit_all`

m4a resolves a note's pitch key three ways (`src/m4a_1.s:996-1039`):

| voice form | pitch key used |
|---|---|
| plain `voice_directsound` | `track.key`, the **played** note |
| `voice_keysplit` (SPL) | picks a sub-voice; key **stays the played note** |
| `voice_keysplit_all` (RHY) | the sub-voice's own key field (`m4a_1.s:1035`) |

That key goes to `MidiKeyToFreq` at `m4a_1.s:1175`. So outside a `keysplit_all`,
`voice_directsound <note>` is a byte nothing looks at.

**All the transposition must be in `WaveData.freq`**, which means "the playback
rate that would sound MIDDLE C", times 1024. Vanilla and every working import
follow this: 84% of voices are base key 60 and the leftovers are harmless
because their freq is already correct.

A rip that puts the offset on the voice instead plays between three octaves flat
and three octaves sharp — 910 of 1,156 voices did — with clean samples, a correct
sequence and correct envelopes.

**A large freq is NORMAL for a low-register sample** and rejecting one on that
basis is a trap in itself. `ai_cello_00` is 142,296,444 and `ai_contrabass_00`
is 134,232,400, both shipping. A note-24 sample legitimately needs 131,260,416.

### DirectSound decay and release are MULTIPLIERS, and bigger is SLOWER

From the mixer this repo builds, `src/m4a_hq_mixer.s:326`:

    LDRB R0, [R4, #CHN_DECAY]
    MULS R5, R5, R0
    LSRS R5, R5, #8

So the field is a multiplier out of 256 applied per frame: 255 means ×0.996 and
takes 23 seconds to fall silent; 0 is instant. Release is the same two
instructions. **Attack is the opposite** — a summand, bigger is faster.

Anything imported from a machine whose envelope fields are rates (bigger =
faster) must be INVERTED, not rescaled. Scaling DS values by 255/127 turned
every instant decay into a 23-second one:

    DS 127 (instant)  -> 255  = 23.6 s     3208x too long, 423 voices
    DS  70 (3.5 s)    -> 141  =  0.15 s      23x too SHORT

The curve is not shifted, it is reflected. Convert by matching DURATION.

### CGB voices use a THIRD polarity, different from both

`voice_square_1` / `voice_square_2` / `voice_noise` run the CGB envelope, not the
DirectSound one. Sustain is a **4-bit level (0-15)**; attack, decay and release
are **step times where bigger is SLOWER**. So within one engine, DirectSound
attack (bigger = faster) and CGB attack (bigger = slower) disagree.

Also: **PSG is emittable.** Assuming otherwise costs ten instruments per DS bank.
CyanSMP64's tree uses these macros 18,954 times.

### An attack of 0 on a DirectSound voice is silent forever

`C_adsr_attack` does `ADDS R5, attack` with no floor, so attack 0 never raises
the level off zero. Useful deliberately — it is how a silent filler voice is
built — and fatal by accident. Floor real voices at 1.

### A voicegroup root should be 128 slots

A MIDI program change is 0-127. A root sized to the highest program the bank
happens to define can still be indexed past its end, and the engine reads
whatever follows as voice structs. `mus_hgss_kimono_girls` selected program 62
against a 58-slot root and 21 notes read a keysplit byte table as sample
pointers. Twelve bytes a slot: pad to 128 and the class of bug is gone.

---

## Two audio tables, opposite rules

`sound/song_table.inc` is **POSITIONAL**: row N is song id N, and `songs.h`
carries hardcoded ids. Deleting a row renumbers every song after it and silently
breaks ~300 constants. To retire a song, point its row at `mus_dummy` and leave
it in place.

**A table YOU add is free-form only if nothing persists a row index.** Decide
which kind yours is before anyone saves a game against it. If a menu recovers its
row by searching for a stable key — a song id, a species, an item — rather than
by storing the index, you can reorder it freely; if a row number reaches
`SaveBlock`, it is positional and has the same rule as `song_table.inc`.
