#include "global.h"
#include "event_object_movement.h"
#include "sprite.h"
#include "berry.h"
#include "fieldmap.h"
#include "main.h"
#include "overworld.h"
#include "palette.h"
#include "constants/event_objects.h"
#include "widescreen.h"

EWRAM_DATA u8 gWideExtra = 0;
EWRAM_DATA ALIGNED(16) u16 gWideTilemaps[3][0x800] = {0};

static EWRAM_DATA u8 sScaledSpriteId = 0;

// FullDex busca este texto en la ROM para saber que el juego ya trae su propia pantalla ancha.
const char gWideSignature[] = "FULLDEX-WIDE-BUILTIN-1";

// Dónde está cada cosa que FullDex lee para mostrar el mapa de más lejos (ZOOM). Viaja en la ROM porque
// las direcciones cambian en cada compilación. El orden es el de PK_WIDE_* (pk_wide.h, en FullDex).
extern const struct MapHeader *const *const gMapGroups[];
extern const struct ObjectEventGraphicsInfo *const gObjectEventGraphicsInfoPointers[];
extern const struct SpritePalette sObjectEventSpritePalettes[];
extern const u8 gInitialMovementTypeFacingDirections[];
extern const u8 sElevationToPriority[];
extern struct TransitionData *sTransitionData;
extern struct FieldCameraOffset sFieldCameraOffset;
extern s16 sHorizontalCameraPan;
extern u16 sSpritePaletteTags[];
extern const u8 gBerryTreeObjectEventGraphicsIdTable[];
extern u8 sSpriteOrder[];
extern bool8 sLockFieldControls;

#define ZOOM_VALUES 49

static const struct
{
    char signature[16];
    u32 count;
    u32 values[ZOOM_VALUES];
} sZoomTable =
{
    .signature = "FULLDEX-ZOOM-1",
    .count = ZOOM_VALUES,
    .values =
    {
        (u32)&gBackupMapLayout,
        (u32)&gMapHeader,
        (u32)gMapGroups,
        (u32)&gSaveBlock1Ptr,
        (u32)&sFieldCameraOffset,
        (u32)gObjectEvents,
        (u32)gSprites,
        (u32)&gSpriteCoordOffsetX,
        (u32)&gSpriteCoordOffsetY,
        (u32)sSpriteOrder,
        (u32)&gMain,
        (u32)&sLockFieldControls,
        (u32)gObjectEventGraphicsInfoPointers,
        (u32)sObjectEventSpritePalettes,
        (u32)gInitialMovementTypeFacingDirections,
        (u32)sSpritePaletteTags,
        (u32)sElevationToPriority,
        0,
        0x3014, // lo que DrawMetatile pone en BG3 debajo de un metatile NORMAL
        16,     // bytes por metatile
        MAPGRID_METATILE_ID_MASK,
        0,
        (u32)&sHorizontalCameraPan, // FullDex le resta sFieldCameraOffset
        0,
        0,
        OBJ_EVENT_GFX_VARS,
        0,
        offsetof(struct SaveBlock1, vars) << 16 | offsetof(struct SaveBlock1, objectEventTemplates),
        offsetof(struct SaveBlock1, pos),
        0,
        NUM_OBJ_EVENT_GFX,
        0,
        offsetof(struct SaveBlock1, flags),
        (u32)&sTransitionData,
        0,
        0,
        // El personaje que se muestra más chico (WideVBlank_FieldSprites) y su tamaño
        OBJ_EVENT_GFX_CYNTHIA,
        WIDE_OW_SCALE_NUM,
        WIDE_OW_SCALE_DEN,
        (u32)&gTimeBlend, // la luz del momento, para pintar igual los mapas vecinos
        // Las plantas de bayas: qué hay plantado, y sus gráficos según la etapa
        OBJ_EVENT_GFX_BERRY_TREE,
        offsetof(struct ObjectEventTemplate, trainerRange_berryTreeId),
        offsetof(struct SaveBlock1, berryTrees),
        (u32)gBerries,
        sizeof(gBerries[0]),
        offsetof(struct Berry, berryTreePicTable),
        offsetof(struct Berry, berryTreePaletteSlotTable),
        (u32)gBerryTreeObjectEventGraphicsIdTable,
        sizeof(struct BerryTree),
    },
};

// Lo que FullDex da por sabido del motor (PK_WIDE_FAMILY_EX)
STATIC_ASSERT(sizeof(struct ObjectEvent) == 0x24, ZoomObjectEventSize);
STATIC_ASSERT(offsetof(struct ObjectEvent, spriteId) == 0x23, ZoomObjectEventSpriteId);
STATIC_ASSERT(offsetof(struct ObjectEvent, graphicsId) == 4, ZoomObjectEventGraphicsId);
STATIC_ASSERT(sizeof(struct TimeBlendSettings) == 12, ZoomTimeBlendSize);
STATIC_ASSERT(sizeof(struct Sprite) == 0x44, ZoomSpriteSize);
STATIC_ASSERT(MAX_SPRITES == 64, ZoomMaxSprites);
STATIC_ASSERT(sizeof(struct ObjectEventTemplate) == 0x18, ZoomObjectEventTemplateSize);

static u32 ReadWideExtra(void)
{
    u32 info;

    if (!OW_WIDESCREEN)
        return 0;
    info = REG_WIDEINFO;
    if ((info & 0xFF00) != 0x5700 || (info & 0xFF) > WIDE_MAX_EXTRA)
        return 0;
    return info & 0xFF;
}

// Devuelve TRUE si el ancho cambió (por ejemplo, al girar el teléfono).
bool32 UpdateWideExtra(void)
{
    u32 extra = ReadWideExtra();

    asm volatile("" :: "r"(gWideSignature)); // sin esto el enlazador descarta la firma
    asm volatile("" :: "r"(&sZoomTable));
    if (extra == gWideExtra)
        return FALSE;
    gWideExtra = extra;
    return TRUE;
}

// El personaje del mapa que FullDex muestra más chico (uno por vez)
void WideVBlank_FieldSprites(void)
{
    for (u32 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        const struct ObjectEvent *objectEvent = &gObjectEvents[i];
        const struct Sprite *sprite = &gSprites[objectEvent->spriteId];

        if (!objectEvent->active || objectEvent->graphicsId != OBJ_EVENT_GFX_CYNTHIA || !sprite->inUse || sprite->invisible)
            continue;
        REG_WIDESCALETILES = 0x8000 | ((32 * 32 / 64) / 4) << 10 | sprite->oam.tileNum;
        REG_WIDESCALE = 0xB700 | WIDE_OW_SCALE_NUM << 4 | WIDE_OW_SCALE_DEN;
        break;
    }
}

void WideVBlank_Field(void)
{
    WideVBlank_FieldSprites();
    if (gWideExtra == 0)
        return;
    REG_WIDEMAPBASE = ((u32)gWideTilemaps - EWRAM_START) >> 4;
    REG_WIDEMAP = 0xB500 | WIDE_BG1 | WIDE_BG2 | WIDE_BG3;
    REG_WIDECNT = 0xA500 | WIDE_BG1 | WIDE_BG2 | WIDE_BG3 | WIDE_OBJ;
}

// El sprite (de 80x80, armado con subsprites) que FullDex muestra más chico en combate
void WideSetScaledSprite(u32 spriteId)
{
    sScaledSpriteId = spriteId;
}

static void UpdateScaledSprite(void)
{
    const struct Sprite *sprite = &gSprites[sScaledSpriteId];

    if (!sprite->inUse || sprite->subspriteTables == NULL || sprite->images == NULL
     || sprite->images->size != 80 * 80 / 2)
        return;
    REG_WIDESCALETILES = 0x8000 | ((80 * 80 / 64) / 4) << 10 | sprite->oam.tileNum;
    REG_WIDESCALE = 0xB600 | WIDE_TRAINER_SCALE_NUM << 4 | WIDE_TRAINER_SCALE_DEN;
}

void WideVBlank_Battle(void)
{
    UpdateScaledSprite();
    if (ReadWideExtra() == 0)
        return;
    REG_WIDECNT = 0xA500 | WIDE_BG1 | WIDE_BG2 | WIDE_BG3 | WIDE_OBJ | WIDE_TEXTBOX;
}
