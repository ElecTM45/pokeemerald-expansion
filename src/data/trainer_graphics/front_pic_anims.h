// Sprites de entrenador de 80x80: más grandes que el máximo de la GBA (64x64), se arman con 6 piezas.
// La hoja la genera tools/cynthia_anim/big_trainer_sheet.py, que ordena los tiles como acá.
#define TRAINER_BIG_PIC_SIZE (80 * 80 / 2)

// (4 píxeles a la izquierda del centro: así los pies de Cynthia caen en el medio de la plataforma)
static const struct Subsprite sTrainerSubsprites_80x80[] =
{
    {.x = -45, .y = -40, .shape = SPRITE_SHAPE(64x64), .size = SPRITE_SIZE(64x64), .tileOffset = 0},
    {.x = -45, .y =  24, .shape = SPRITE_SHAPE(32x16), .size = SPRITE_SIZE(32x16), .tileOffset = 64},
    {.x = -13, .y =  24, .shape = SPRITE_SHAPE(32x16), .size = SPRITE_SIZE(32x16), .tileOffset = 72},
    {.x =  19, .y = -40, .shape = SPRITE_SHAPE(16x32), .size = SPRITE_SIZE(16x32), .tileOffset = 80},
    {.x =  19, .y =  -8, .shape = SPRITE_SHAPE(16x32), .size = SPRITE_SIZE(16x32), .tileOffset = 88},
    {.x =  19, .y =  24, .shape = SPRITE_SHAPE(16x16), .size = SPRITE_SIZE(16x16), .tileOffset = 96},
};

static const struct SubspriteTable sTrainerSubspriteTable_80x80[] =
{
    {ARRAY_COUNT(sTrainerSubsprites_80x80), sTrainerSubsprites_80x80},
};

// Cynthia (TRAINER_PIC_CHAMPION_CYNTHIA): los cuadros y los tiempos de Pokémon Platino.
//  0-2  señala al rival, con el pelo al viento
//  3-4  baja el brazo y el pelo se vuela
// Sin comprimir, para copiar cada cuadro directo de la ROM. Usa la paleta de champion_cynthia.png.
// Para cambiarla: editar champion_cynthia_battle.png y regenerar la hoja.
static const u32 sTrainerFrontPicAnim_ChampionCynthia[] = INCGFX_U32("graphics/trainers/front_pics/champion_cynthia_battle_sheet.png", ".4bpp");

static const struct SpriteFrameImage sTrainerFrontPicFrames_ChampionCynthia[] =
{
    {sTrainerFrontPicAnim_ChampionCynthia + 0 * TRAINER_BIG_PIC_SIZE / 4, TRAINER_BIG_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 1 * TRAINER_BIG_PIC_SIZE / 4, TRAINER_BIG_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 2 * TRAINER_BIG_PIC_SIZE / 4, TRAINER_BIG_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 3 * TRAINER_BIG_PIC_SIZE / 4, TRAINER_BIG_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 4 * TRAINER_BIG_PIC_SIZE / 4, TRAINER_BIG_PIC_SIZE},
};

static const union AnimCmd sAnim_ChampionCynthia_Idle[] =
{
    ANIMCMD_FRAME(0, 4),
    ANIMCMD_END,
};

// front_anim.json de Platino, cuadro por cuadro (en 1/60 s)
static const union AnimCmd sAnim_ChampionCynthia_Intro[] =
{
    ANIMCMD_FRAME(0, 10),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(0, 10),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(0, 10),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(0, 10),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(0, 10),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(0, 10),
    ANIMCMD_FRAME(1, 12),
    ANIMCMD_FRAME(0, 30),
    ANIMCMD_FRAME(1, 2),
    ANIMCMD_FRAME(2, 4),
    ANIMCMD_FRAME(3, 10),
    ANIMCMD_FRAME(4, 50),
    ANIMCMD_END,
};

// Al perder (Platino no tiene animación de derrota: son los mismos cuadros originales). Entra todavía
// señalando y, ya en su lugar, baja el brazo y cierra los ojos; el pelo se mueve un poco y queda quieto.
static const union AnimCmd sAnim_ChampionCynthia_Defeat[] =
{
    ANIMCMD_FRAME(0, 60),
    ANIMCMD_FRAME(1, 6),
    ANIMCMD_FRAME(2, 8),
    ANIMCMD_FRAME(3, 14),
    ANIMCMD_FRAME(4, 14),
    ANIMCMD_FRAME(3, 14),
    ANIMCMD_FRAME(4, 14),
    ANIMCMD_END,
};

static const union AnimCmd *const sAnims_ChampionCynthia[TRAINER_FRONT_ANIM_COUNT] =
{
    [TRAINER_FRONT_ANIM_IDLE] = sAnim_ChampionCynthia_Idle,
    [TRAINER_FRONT_ANIM_DEFEAT] = sAnim_ChampionCynthia_Defeat,
    [TRAINER_FRONT_ANIM_INTRO] = sAnim_ChampionCynthia_Intro,
};
