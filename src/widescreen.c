#include "global.h"
#include "widescreen.h"

EWRAM_DATA u8 gWideExtra = 0;
EWRAM_DATA ALIGNED(16) u16 gWideTilemaps[3][0x800] = {0};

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

void WideVBlank_Field(void)
{
    if (gWideExtra == 0)
        return;
    REG_WIDEMAPBASE = ((u32)gWideTilemaps - EWRAM_START) >> 4;
    REG_WIDEMAP = 0xB500 | WIDE_BG1 | WIDE_BG2 | WIDE_BG3;
    REG_WIDECNT = 0xA500 | WIDE_BG1 | WIDE_BG2 | WIDE_BG3 | WIDE_OBJ;
}

void WideVBlank_Battle(void)
{
    if (ReadWideExtra() == 0)
        return;
    REG_WIDECNT = 0xA500 | WIDE_BG1 | WIDE_BG2 | WIDE_BG3 | WIDE_OBJ | WIDE_TEXTBOX;
}
