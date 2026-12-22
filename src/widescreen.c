#include "global.h"
#include "event_object_movement.h"
#include "sprite.h"
#include "constants/event_objects.h"
#include "widescreen.h"

EWRAM_DATA u8 gWideExtra = 0;
EWRAM_DATA ALIGNED(16) u16 gWideTilemaps[3][0x800] = {0};

static EWRAM_DATA u8 sScaledSpriteId = 0;

// FullDex busca este texto en la ROM para saber que el juego ya trae su propia pantalla ancha.
const char gWideSignature[] = "FULLDEX-WIDE-BUILTIN-1";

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
