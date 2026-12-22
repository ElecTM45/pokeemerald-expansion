#ifndef GUARD_WIDESCREEN_H
#define GUARD_WIDESCREEN_H

#include "config/overworld.h"

// Pantalla ancha en FullDex (y cualquier emulador con sus mismos registros).
//
// El emulador agrega columnas a cada lado de los 240 píxeles y lo anuncia en REG_WIDEINFO.
// Son direcciones de E/S sin uso en una GBA real: ahí, y en los demás emuladores,
// gWideExtra queda en 0 y el juego se comporta exactamente igual que siempre.

#define REG_WIDEINFO    (*(vu16 *)(REG_BASE + 0x5C)) // lectura: 0x5700 | columnas extra por lado
#define REG_WIDECNT     (*(vu16 *)(REG_BASE + 0x5E)) // 0xA500 | capas que se dibujan en los lados
#define REG_WIDEMAP     (*(vu16 *)(REG_BASE + 0x58)) // 0xB500 | fondos cuyo mapa ancho está en RAM
#define REG_WIDEMAPBASE (*(vu16 *)(REG_BASE + 0x5A)) // dónde está ese mapa, en unidades de 16 bytes

// Sprites grandes que FullDex muestra más chicos sin sacarles ni un píxel: los dibuja a la
// resolución de la pantalla del teléfono. En otros emuladores se ven a su tamaño de siempre.
#define REG_WIDESCALE      (*(vu16 *)(REG_BASE + 0x4E)) // 0xB600 | numerador << 4 | denominador (0xB700: con los pies en su lugar)
#define REG_WIDESCALETILES (*(vu16 *)(REG_BASE + 0x5C)) // 0x8000 | (tiles / 4) << 10 | primer tile

// Tamaño de los entrenadores de 80x80: 4/5 = 64 píxeles, como los comunes, y en su mismo lugar
#define WIDE_TRAINER_SCALE_NUM 4
#define WIDE_TRAINER_SCALE_DEN 5

// Tamaño en el mapa de los personajes de Platino (32x32): 4/5, para que entren en un metatile
#define WIDE_OW_SCALE_NUM 4
#define WIDE_OW_SCALE_DEN 5

#define WIDE_BG1        (1 << 1)
#define WIDE_BG2        (1 << 2)
#define WIDE_BG3        (1 << 3)
#define WIDE_OBJ        (1 << 4)
#define WIDE_TEXTBOX    (1 << 5) // las 48 líneas de abajo se estiran hasta los bordes

#define WIDE_MAX_EXTRA  128
#define WIDE_MAP_TILES  64 // ancho del mapa en RAM, en tiles de 8x8

extern u8 gWideExtra;
extern const char gWideSignature[];

bool32 UpdateWideExtra(void);
void WideVBlank_Field(void);
void WideVBlank_FieldSprites(void);
void WideVBlank_Battle(void);
void WideSetScaledSprite(u32 spriteId);

// Metatiles (16 px) de más que se ven a cada lado
static inline s32 GetWideMetatiles(void)
{
    return (gWideExtra + 15) / 16;
}

// Columnas de 64 px que hacen falta para que una capa de sprites (niebla, ceniza, arena)
// cubra toda la pantalla mientras se desplaza
static inline s32 GetWideSheetColumns(void)
{
    return (DISPLAY_WIDTH + 2 * gWideExtra + 63) / 64 + 1;
}

extern u16 gWideTilemaps[3][0x800]; // BG1, BG2 y BG3: 64x32 cada uno

#endif // GUARD_WIDESCREEN_H
