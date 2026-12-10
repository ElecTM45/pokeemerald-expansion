// Cynthia's battle animations (TRAINER_PIC_CHAMPION_CYNTHIA). Frames:
//  0-3   idle breathing (taken from the reference video: body bob + hair sway)
// Only the idle loop for now: it keeps playing when she throws the Poké Ball and when she loses.
// Kept uncompressed so the sprite system can stream each frame straight from ROM.
// All sheets share the palette of champion_cynthia.png (red Poké Ball = colour 14).
static const u32 sTrainerFrontPicAnim_ChampionCynthia[] = INCGFX_U32("graphics/trainers/front_pics/champion_cynthia_anim.png", ".4bpp");

static const struct SpriteFrameImage sTrainerFrontPicFrames_ChampionCynthia[] =
{
    {sTrainerFrontPicAnim_ChampionCynthia + 0 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 1 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 2 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 3 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
};

// ~0.85 s loop, timings measured from the video
static const union AnimCmd sAnim_ChampionCynthia_Idle[] =
{
    ANIMCMD_FRAME(0, 17),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(2, 14),
    ANIMCMD_FRAME(3, 10),
    ANIMCMD_JUMP(0),
};

static const union AnimCmd *const sAnims_ChampionCynthia[TRAINER_FRONT_ANIM_COUNT] =
{
    [TRAINER_FRONT_ANIM_IDLE] = sAnim_ChampionCynthia_Idle,
};
