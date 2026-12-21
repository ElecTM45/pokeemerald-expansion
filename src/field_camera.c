#include "global.h"
#include "berry.h"
#include "bike.h"
#include "field_camera.h"
#include "field_player_avatar.h"
#include "fieldmap.h"
#include "event_object_movement.h"
#include "gpu_regs.h"
#include "menu.h"
#include "overworld.h"
#include "rotating_gate.h"
#include "sprite.h"
#include "text.h"
#include "widescreen.h"

//EWRAM_DATA bool8 gUnusedBikeCameraAheadPanback = FALSE;   //  Old EWRAM variable that was never set to anything other than false

// Primer y último metatile del mapa ancho, contados desde gSaveBlock1Ptr->pos.x
#define WIDE_FIRST_METATILE (-8)
#define WIDE_LAST_METATILE  (23)

struct FieldCameraOffset
{
    u8 xPixelOffset;
    u8 yPixelOffset;
    u8 xTileOffset;
    u8 yTileOffset;
    bool8 copyBGToVRAM;
    u8 wideXTileOffset;   // como xTileOffset, pero en el mapa de 64 tiles de la pantalla ancha
    u16 wideXPixelOffset; // como xPixelOffset, sin dar la vuelta a los 256 píxeles
};

static void RedrawMapSliceNorth(struct FieldCameraOffset *, const struct MapLayout *);
static void RedrawMapSliceSouth(struct FieldCameraOffset *, const struct MapLayout *);
static void RedrawMapSliceEast(struct FieldCameraOffset *, const struct MapLayout *);
static void RedrawMapSliceWest(struct FieldCameraOffset *, const struct MapLayout *);
static s32 MapPosToBgTilemapOffset(struct FieldCameraOffset *, s32, s32);
static void DrawWholeMapViewInternal(int, int, const struct MapLayout *);
static void DrawMetatileAt(const struct MapLayout *, u16, int, int);
static void DrawMetatile(s32, const u16 *, u16);
static void CameraPanningCB_PanAhead(void);
static void DrawWideMapView(void);
static void DrawWideColumn(s32);
static void DrawWideRow(s32);
static void DrawWideMetatileAt(s32, s32);
static s32 MapPosToWideTilemapOffset(s32, s32);
static void DrawMetatileToMaps(s32, const u16 *, u16 *, u16 *, u16 *);

static struct FieldCameraOffset sFieldCameraOffset;
static u8 sWideRowsToRedraw;
static s16 sHorizontalCameraPan;
static s16 sVerticalCameraPan;
static bool8 sBikeCameraPanFlag;
static void (*sFieldCameraPanningCallback)(void);

COMMON_DATA struct CameraObject gFieldCamera = {0};
COMMON_DATA u16 gTotalCameraPixelOffsetY = 0;
COMMON_DATA u16 gTotalCameraPixelOffsetX = 0;

static void ResetCameraOffset(struct FieldCameraOffset *cameraOffset)
{
    cameraOffset->xTileOffset = 0;
    cameraOffset->yTileOffset = 0;
    cameraOffset->xPixelOffset = 0;
    cameraOffset->yPixelOffset = 0;
    cameraOffset->wideXTileOffset = 0;
    cameraOffset->wideXPixelOffset = 0;
    cameraOffset->copyBGToVRAM = TRUE;
}

static void AddCameraTileOffset(struct FieldCameraOffset *cameraOffset, u32 xOffset, u32 yOffset)
{
    cameraOffset->xTileOffset += xOffset;
    cameraOffset->xTileOffset %= 32;
    cameraOffset->wideXTileOffset = (cameraOffset->wideXTileOffset + xOffset) % WIDE_MAP_TILES;
    cameraOffset->yTileOffset += yOffset;
    cameraOffset->yTileOffset %= 32;
}

static void AddCameraPixelOffset(struct FieldCameraOffset *cameraOffset, u32 xOffset, u32 yOffset)
{
    cameraOffset->xPixelOffset += xOffset;
    cameraOffset->wideXPixelOffset += xOffset;
    cameraOffset->yPixelOffset += yOffset;
}

void ResetFieldCamera(void)
{
    ResetCameraOffset(&sFieldCameraOffset);
}

void FieldUpdateBgTilemapScroll(void)
{
    u32 r4, r5;
    r5 = sFieldCameraOffset.xPixelOffset + sHorizontalCameraPan;
    if (gWideExtra != 0)
        r5 = sFieldCameraOffset.wideXPixelOffset + sHorizontalCameraPan;
    r4 = sVerticalCameraPan + sFieldCameraOffset.yPixelOffset + 8;

    SetGpuReg(REG_OFFSET_BG1HOFS, r5);
    SetGpuReg(REG_OFFSET_BG1VOFS, r4);
    SetGpuReg(REG_OFFSET_BG2HOFS, r5);
    SetGpuReg(REG_OFFSET_BG2VOFS, r4);
    SetGpuReg(REG_OFFSET_BG3HOFS, r5);
    SetGpuReg(REG_OFFSET_BG3VOFS, r4);
}

void GetCameraOffsetWithPan(s16 *x, s16 *y)
{
    *x = sFieldCameraOffset.xPixelOffset + sHorizontalCameraPan;
    *y = sFieldCameraOffset.yPixelOffset + sVerticalCameraPan + 8;
}

void DrawWholeMapView(void)
{
    DrawWholeMapViewInternal(gSaveBlock1Ptr->pos.x, gSaveBlock1Ptr->pos.y, gMapHeader.mapLayout);
    UpdateWideExtra();
    DrawWideMapView();
    sFieldCameraOffset.copyBGToVRAM = TRUE;
}

static void DrawWholeMapViewInternal(int x, int y, const struct MapLayout *mapLayout)
{
    u8 i;
    u8 j;
    u32 r6;
    u8 temp;

    for (i = 0; i < 32; i += 2)
    {
        temp = sFieldCameraOffset.yTileOffset + i;
        if (temp >= 32)
            temp -= 32;
        r6 = temp * 32;
        for (j = 0; j < 32; j += 2)
        {
            temp = sFieldCameraOffset.xTileOffset + j;
            if (temp >= 32)
                temp -= 32;
            DrawMetatileAt(mapLayout, r6 + temp, x + j / 2, y + i / 2);
        }
    }
}

static void RedrawMapSlicesForCameraUpdate(struct FieldCameraOffset *cameraOffset, int x, int y)
{
    const struct MapLayout *mapLayout = gMapHeader.mapLayout;

    if (x > 0)
        RedrawMapSliceWest(cameraOffset, mapLayout);
    if (x < 0)
        RedrawMapSliceEast(cameraOffset, mapLayout);
    if (y > 0)
        RedrawMapSliceNorth(cameraOffset, mapLayout);
    if (y < 0)
        RedrawMapSliceSouth(cameraOffset, mapLayout);
    if (gWideExtra != 0)
    {
        if (x > 0)
            DrawWideColumn(WIDE_LAST_METATILE);
        if (x < 0)
            DrawWideColumn(WIDE_FIRST_METATILE);
        if (y > 0)
            DrawWideRow(14);
        if (y < 0)
            DrawWideRow(0);
    }
    cameraOffset->copyBGToVRAM = TRUE;
}

static void RedrawMapSliceNorth(struct FieldCameraOffset *cameraOffset, const struct MapLayout *mapLayout)
{
    u8 i;
    u8 temp;
    u32 r7;

    temp = cameraOffset->yTileOffset + 28;
    if (temp >= 32)
        temp -= 32;
    r7 = temp * 32;
    for (i = 0; i < 32; i += 2)
    {
        temp = cameraOffset->xTileOffset + i;
        if (temp >= 32)
            temp -= 32;
        DrawMetatileAt(mapLayout, r7 + temp, gSaveBlock1Ptr->pos.x + i / 2, gSaveBlock1Ptr->pos.y + 14);
    }
}

static void RedrawMapSliceSouth(struct FieldCameraOffset *cameraOffset, const struct MapLayout *mapLayout)
{
    u8 i;
    u8 temp;
    u32 r7 = cameraOffset->yTileOffset * 32;

    for (i = 0; i < 32; i += 2)
    {
        temp = cameraOffset->xTileOffset + i;
        if (temp >= 32)
            temp -= 32;
        DrawMetatileAt(mapLayout, r7 + temp, gSaveBlock1Ptr->pos.x + i / 2, gSaveBlock1Ptr->pos.y);
    }
}

static void RedrawMapSliceEast(struct FieldCameraOffset *cameraOffset, const struct MapLayout *mapLayout)
{
    u8 i;
    u8 temp;
    u32 r6 = cameraOffset->xTileOffset;

    for (i = 0; i < 32; i += 2)
    {
        temp = cameraOffset->yTileOffset + i;
        if (temp >= 32)
            temp -= 32;
        DrawMetatileAt(mapLayout, temp * 32 + r6, gSaveBlock1Ptr->pos.x, gSaveBlock1Ptr->pos.y + i / 2);
    }
}

static void RedrawMapSliceWest(struct FieldCameraOffset *cameraOffset, const struct MapLayout *mapLayout)
{
    u8 i;
    u8 temp;
    u8 r5 = cameraOffset->xTileOffset + 28;

    if (r5 >= 32)
        r5 -= 32;
    for (i = 0; i < 32; i += 2)
    {
        temp = cameraOffset->yTileOffset + i;
        if (temp >= 32)
            temp -= 32;
        DrawMetatileAt(mapLayout, temp * 32 + r5, gSaveBlock1Ptr->pos.x + 14, gSaveBlock1Ptr->pos.y + i / 2);
    }
}

void CurrentMapDrawMetatileAt(int x, int y)
{
    int offset = MapPosToBgTilemapOffset(&sFieldCameraOffset, x, y);

    if (offset >= 0)
    {
        DrawMetatileAt(gMapHeader.mapLayout, offset, x, y);
        sFieldCameraOffset.copyBGToVRAM = TRUE;
    }
    DrawWideMetatileAt(x, y);
}

void DrawDoorMetatileAt(int x, int y, u16 *tiles)
{
    int offset = MapPosToBgTilemapOffset(&sFieldCameraOffset, x, y);

    if (offset >= 0)
    {
        DrawMetatile(METATILE_LAYER_TYPE_COVERED, tiles, offset);
        sFieldCameraOffset.copyBGToVRAM = TRUE;
    }
    offset = MapPosToWideTilemapOffset(x, y);
    if (offset >= 0)
        DrawMetatileToMaps(METATILE_LAYER_TYPE_COVERED, tiles, &gWideTilemaps[0][offset], &gWideTilemaps[1][offset], &gWideTilemaps[2][offset]);
}

static void DrawMetatileAt(const struct MapLayout *mapLayout, u16 offset, int x, int y)
{
    u16 metatileId = MapGridGetMetatileIdAt(x, y);
    const u16 *metatiles;

    if (metatileId > NUM_METATILES_TOTAL)
        metatileId = 0;
    if (metatileId < GetNumMetatilesInPrimary(mapLayout))
    {
        metatiles = mapLayout->primaryTileset->metatiles;
    }
    else
    {
        metatiles = mapLayout->secondaryTileset->metatiles;
        metatileId -= GetNumMetatilesInPrimary(mapLayout);
    }
    DrawMetatile(MapGridGetMetatileLayerTypeAt(x, y), metatiles + metatileId * NUM_TILES_PER_METATILE, offset);
}

static void DrawMetatileToMaps(s32 metatileLayerType, const u16 *tiles, u16 *bg1, u16 *bg2, u16 *bg3)
{
    switch (metatileLayerType)
    {
    case METATILE_LAYER_TYPE_SPLIT:
        // Draw metatile's bottom layer to the bottom background layer.
        bg3[0] = tiles[0];
        bg3[1] = tiles[1];
        bg3[0x20] = tiles[2];
        bg3[0x21] = tiles[3];

        // Draw transparent tiles to the middle background layer.
        bg2[0] = 0;
        bg2[1] = 0;
        bg2[0x20] = 0;
        bg2[0x21] = 0;

        // Draw metatile's top layer to the top background layer.
        bg1[0] = tiles[4];
        bg1[1] = tiles[5];
        bg1[0x20] = tiles[6];
        bg1[0x21] = tiles[7];
        break;
    case METATILE_LAYER_TYPE_COVERED:
        // Draw metatile's bottom layer to the bottom background layer.
        bg3[0] = tiles[0];
        bg3[1] = tiles[1];
        bg3[0x20] = tiles[2];
        bg3[0x21] = tiles[3];

        // Draw metatile's top layer to the middle background layer.
        bg2[0] = tiles[4];
        bg2[1] = tiles[5];
        bg2[0x20] = tiles[6];
        bg2[0x21] = tiles[7];

        // Draw transparent tiles to the top background layer.
        bg1[0] = 0;
        bg1[1] = 0;
        bg1[0x20] = 0;
        bg1[0x21] = 0;
        break;
    case METATILE_LAYER_TYPE_NORMAL:
        // Draw garbage to the bottom background layer.
        bg3[0] = 0x3014;
        bg3[1] = 0x3014;
        bg3[0x20] = 0x3014;
        bg3[0x21] = 0x3014;

        // Draw metatile's bottom layer to the middle background layer.
        bg2[0] = tiles[0];
        bg2[1] = tiles[1];
        bg2[0x20] = tiles[2];
        bg2[0x21] = tiles[3];

        // Draw metatile's top layer to the top background layer, which covers object event sprites.
        bg1[0] = tiles[4];
        bg1[1] = tiles[5];
        bg1[0x20] = tiles[6];
        bg1[0x21] = tiles[7];
        break;
    }
}

static void DrawMetatile(s32 metatileLayerType, const u16 *tiles, u16 offset)
{
    DrawMetatileToMaps(metatileLayerType, tiles, &gOverworldTilemapBuffer_Bg1[offset], &gOverworldTilemapBuffer_Bg2[offset], &gOverworldTilemapBuffer_Bg3[offset]);
    ScheduleBgCopyTilemapToVram(1);
    ScheduleBgCopyTilemapToVram(2);
    ScheduleBgCopyTilemapToVram(3);
}

// Pantalla ancha: el mapa se dibuja también en gWideTilemaps, 32 metatiles de ancho
// (8 a la izquierda de los 15 de siempre y 9 a la derecha), que FullDex lee de la RAM.
static s32 MapPosToWideTilemapOffset(s32 x, s32 y)
{
    if (gWideExtra == 0)
        return -1;
    x -= gSaveBlock1Ptr->pos.x;
    y -= gSaveBlock1Ptr->pos.y;
    if (x < WIDE_FIRST_METATILE || x > WIDE_LAST_METATILE || y < 0 || y >= 16)
        return -1;
    x = (sFieldCameraOffset.wideXTileOffset + x * 2) & (WIDE_MAP_TILES - 1);
    y = (sFieldCameraOffset.yTileOffset + y * 2) & 31;
    // Dos bloques de 32x32, uno después del otro, como en la VRAM
    return (x & 32) * 32 + y * 32 + (x & 31);
}

static void DrawWideMetatileAt(s32 x, s32 y)
{
    const struct MapLayout *mapLayout = gMapHeader.mapLayout;
    s32 offset = MapPosToWideTilemapOffset(x, y);
    const u16 *metatiles;
    u32 metatileId, layerType;

    if (offset < 0)
        return;
    metatileId = MapGridGetMetatileIdAtWide(x, y);
    if (metatileId > NUM_METATILES_TOTAL)
        metatileId = 0;
    layerType = GetAttributeByMetatileIdAndMapLayout(metatileId, METATILE_ATTRIBUTE_LAYER_TYPE, mapLayout->isFrlg);
    if (metatileId < GetNumMetatilesInPrimary(mapLayout))
    {
        metatiles = mapLayout->primaryTileset->metatiles;
    }
    else
    {
        metatiles = mapLayout->secondaryTileset->metatiles;
        metatileId -= GetNumMetatilesInPrimary(mapLayout);
    }
    DrawMetatileToMaps(layerType, metatiles + metatileId * NUM_TILES_PER_METATILE, &gWideTilemaps[0][offset], &gWideTilemaps[1][offset], &gWideTilemaps[2][offset]);
}

static void DrawWideColumn(s32 column)
{
    s32 i;

    for (i = 0; i < 16; i++)
        DrawWideMetatileAt(gSaveBlock1Ptr->pos.x + column, gSaveBlock1Ptr->pos.y + i);
}

static void DrawWideRow(s32 row)
{
    s32 i;

    for (i = WIDE_FIRST_METATILE; i <= WIDE_LAST_METATILE; i++)
        DrawWideMetatileAt(gSaveBlock1Ptr->pos.x + i, gSaveBlock1Ptr->pos.y + row);
}

static void DrawWideMapView(void)
{
    s32 i;

    if (gWideExtra == 0)
        return;
    for (i = 0; i < 16; i++)
        DrawWideRow(i);
    sWideRowsToRedraw = 0;
}

// Rehace los lados de a dos filas por cuadro, para no trabar el juego.
// Las filas se cuentan dentro del mapa en RAM, así no importa si la cámara se mueve mientras tanto.
static void RedrawWideSides(void)
{
    s32 i, x, y;

    for (i = 0; i < 2 && sWideRowsToRedraw != 0; i++)
    {
        sWideRowsToRedraw--;
        y = gSaveBlock1Ptr->pos.y + ((sWideRowsToRedraw - sFieldCameraOffset.yTileOffset / 2) & 15);
        for (x = WIDE_FIRST_METATILE; x <= WIDE_LAST_METATILE; x++)
        {
            if (x < 0 || x > 14)
                DrawWideMetatileAt(gSaveBlock1Ptr->pos.x + x, y);
        }
    }
}

// Si el ancho cambia durante el juego (se giró el teléfono, se eligió otra proporción),
// se rehace el mapa y aparecen los personajes que ahora entran en pantalla.
void UpdateWideFieldView(void)
{
    if (UpdateWideExtra())
    {
        DrawWideMapView();
        TrySpawnObjectEvents(0, 0);
    }
    RedrawWideSides();
}

static s32 MapPosToBgTilemapOffset(struct FieldCameraOffset *cameraOffset, s32 x, s32 y)
{
    x -= gSaveBlock1Ptr->pos.x;
    x *= 2;
    if (x >= 32 || x < 0)
        return -1;
    x = x + cameraOffset->xTileOffset;
    if (x >= 32)
        x -= 32;

    y = (y - gSaveBlock1Ptr->pos.y) * 2;
    if (y >= 32 || y < 0)
        return -1;
    y = y + cameraOffset->yTileOffset;
    if (y >= 32)
        y -= 32;

    return y * 32 + x;
}

static void CameraUpdateCallback(struct CameraObject *fieldCamera)
{
    if (fieldCamera->spriteId != 0)
    {
        fieldCamera->movementSpeedX = gSprites[fieldCamera->spriteId].sCamera_MoveX;
        fieldCamera->movementSpeedY = gSprites[fieldCamera->spriteId].sCamera_MoveY;
    }
}

void ResetCameraUpdateInfo(void)
{
    gFieldCamera.movementSpeedX = 0;
    gFieldCamera.movementSpeedY = 0;
    gFieldCamera.x = 0;
    gFieldCamera.y = 0;
    gFieldCamera.spriteId = 0;
    gFieldCamera.callback = NULL;
}

u32 InitCameraUpdateCallback(u8 trackedSpriteId)
{
    if (gFieldCamera.spriteId != 0)
        DestroySprite(&gSprites[gFieldCamera.spriteId]);
    gFieldCamera.spriteId = AddCameraObject(trackedSpriteId);
    gFieldCamera.callback = CameraUpdateCallback;
    return 0;
}

void CameraUpdateNoObjectRefresh(void)
{
    int deltaX;
    int deltaY;
    int curMovementOffsetY;
    int curMovementOffsetX;
    int movementSpeedX;
    int movementSpeedY;

    if (gFieldCamera.callback != NULL)
        gFieldCamera.callback(&gFieldCamera);
    movementSpeedX = gFieldCamera.movementSpeedX;
    movementSpeedY = gFieldCamera.movementSpeedY;
    deltaX = 0;
    deltaY = 0;
    curMovementOffsetX = gFieldCamera.x;
    curMovementOffsetY = gFieldCamera.y;


    if (curMovementOffsetX == 0 && movementSpeedX != 0)
    {
        if (movementSpeedX > 0)
            deltaX = 1;
        else
            deltaX = -1;
    }
    if (curMovementOffsetY == 0 && movementSpeedY != 0)
    {
        if (movementSpeedY > 0)
            deltaY = 1;
        else
            deltaY = -1;
    }
    if (curMovementOffsetX != 0 && curMovementOffsetX == -movementSpeedX)
    {
        if (movementSpeedX > 0)
            deltaX = 1;
        else
            deltaX = -1;
    }
    if (curMovementOffsetY != 0 && curMovementOffsetY == -movementSpeedY)
    {
        if (movementSpeedY > 0)
            deltaX = 1;
        else
            deltaX = -1;
    }

    gFieldCamera.x += movementSpeedX;
    gFieldCamera.x %= 16;
    gFieldCamera.y += movementSpeedY;
    gFieldCamera.y %= 16;

    if (deltaX != 0 || deltaY != 0)
    {
        CameraMove(deltaX, deltaY);
        AddCameraTileOffset(&sFieldCameraOffset, deltaX * 2, deltaY * 2);
        RedrawMapSlicesForCameraUpdate(&sFieldCameraOffset, deltaX * 2, deltaY * 2);
    }

    AddCameraPixelOffset(&sFieldCameraOffset, movementSpeedX, movementSpeedY);
}

void CameraUpdate(void)
{
    int deltaX;
    int deltaY;
    int curMovementOffsetY;
    int curMovementOffsetX;
    int movementSpeedX;
    int movementSpeedY;

    if (gFieldCamera.callback != NULL)
        gFieldCamera.callback(&gFieldCamera);
    movementSpeedX = gFieldCamera.movementSpeedX;
    movementSpeedY = gFieldCamera.movementSpeedY;
    deltaX = 0;
    deltaY = 0;
    curMovementOffsetX = gFieldCamera.x;
    curMovementOffsetY = gFieldCamera.y;


    if (curMovementOffsetX == 0 && movementSpeedX != 0)
    {
        if (movementSpeedX > 0)
            deltaX = 1;
        else
            deltaX = -1;
    }
    if (curMovementOffsetY == 0 && movementSpeedY != 0)
    {
        if (movementSpeedY > 0)
            deltaY = 1;
        else
            deltaY = -1;
    }
    if (curMovementOffsetX != 0 && curMovementOffsetX == -movementSpeedX)
    {
        if (movementSpeedX > 0)
            deltaX = 1;
        else
            deltaX = -1;
    }
    if (curMovementOffsetY != 0 && curMovementOffsetY == -movementSpeedY)
    {
        if (movementSpeedY > 0)
            deltaX = 1;
        else
            deltaX = -1;
    }

    gFieldCamera.x += movementSpeedX;
    gFieldCamera.x %= 16;
    gFieldCamera.y += movementSpeedY;
    gFieldCamera.y %= 16;

    if (deltaX != 0 || deltaY != 0)
    {
        CameraMove(deltaX, deltaY);
        UpdateObjectEventsForCameraUpdate(deltaX, deltaY);
        RotatingGatePuzzleCameraUpdate(deltaX, deltaY);
        SetBerryTreesSeen();
        AddCameraTileOffset(&sFieldCameraOffset, deltaX * 2, deltaY * 2);
        RedrawMapSlicesForCameraUpdate(&sFieldCameraOffset, deltaX * 2, deltaY * 2);
        TryDespawnOWEsCrossingMapConnection();
        // Se cruzó a otro mapa: hay que rehacer los lados, que pueden necesitar otros gráficos
        if (gCamera.active)
            sWideRowsToRedraw = 16;
    }

    AddCameraPixelOffset(&sFieldCameraOffset, movementSpeedX, movementSpeedY);
    gTotalCameraPixelOffsetX -= movementSpeedX;
    gTotalCameraPixelOffsetY -= movementSpeedY;
}

void SetCameraPanningCallback(void (*callback)(void))
{
    sFieldCameraPanningCallback = callback;
}

void SetCameraPanning(s16 horizontal, s16 vertical)
{
    sHorizontalCameraPan = horizontal;
    sVerticalCameraPan = vertical + 32;
}

void InstallCameraPanAheadCallback(void)
{
    sFieldCameraPanningCallback = CameraPanningCB_PanAhead;
    sBikeCameraPanFlag = FALSE;
    sHorizontalCameraPan = 0;
    sVerticalCameraPan = 32;
}

void UpdateCameraPanning(void)
{
    if (sFieldCameraPanningCallback != NULL)
        sFieldCameraPanningCallback();
    //Update sprite offset of overworld objects
    gSpriteCoordOffsetX = gTotalCameraPixelOffsetX - sHorizontalCameraPan;
    gSpriteCoordOffsetY = gTotalCameraPixelOffsetY - sVerticalCameraPan - 8;
}

static void CameraPanningCB_PanAhead(void)
{
    InstallCameraPanAheadCallback();
    //  Old code kept for archival purposes
    //  The else condition could never run since gUnusedBikeCameraAheadPanback was never set to TRUE
    //  So the behavior should not change
    /*
    u8 var;

    if (gUnusedBikeCameraAheadPanback == FALSE)
    {
        InstallCameraPanAheadCallback();
    }
    else
    {
        // this code is never reached
        if (gPlayerAvatar.tileTransitionState == T_TILE_TRANSITION)
        {
            sBikeCameraPanFlag ^= 1;
            if (sBikeCameraPanFlag == FALSE)
                return;
        }
        else
        {
            sBikeCameraPanFlag = FALSE;
        }

        var = GetPlayerMovementDirection();
        if (var == 2)
        {
            if (sVerticalCameraPan > -8)
                sVerticalCameraPan -= 2;
        }
        else if (var == 1)
        {
            if (sVerticalCameraPan < 72)
                sVerticalCameraPan += 2;
        }
        else if (sVerticalCameraPan < 32)
        {
            sVerticalCameraPan += 2;
        }
        else if (sVerticalCameraPan > 32)
        {
            sVerticalCameraPan -= 2;
        }
    }
    */
}
