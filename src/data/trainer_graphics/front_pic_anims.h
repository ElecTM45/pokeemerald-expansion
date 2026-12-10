// Cynthia's battle animations (TRAINER_PIC_CHAMPION_CYNTHIA). Frames:
//  0-3   idle (taken from the reference video: body bob + hair sway)
//  4-6   defeated: head bowed, slow breathing
// No throw animation: she keeps breathing (idle loop) while the game throws the Poké Ball.
// Kept uncompressed so the sprite system can stream each frame straight from ROM.
// All sheets share the palette of champion_cynthia.png (red Poké Ball = colour 14).
static const u32 sTrainerFrontPicAnim_ChampionCynthia[] = INCGFX_U32("graphics/trainers/front_pics/champion_cynthia_anim.png", ".4bpp");

static const struct SpriteFrameImage sTrainerFrontPicFrames_ChampionCynthia[] =
{
    {sTrainerFrontPicAnim_ChampionCynthia + 0 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 1 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 2 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 3 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 4 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 5 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 6 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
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

// When she slides back in after losing
static const union AnimCmd sAnim_ChampionCynthia_Defeat[] =
{
    ANIMCMD_FRAME(0, 8),
    ANIMCMD_FRAME(4, 10),
    ANIMCMD_FRAME(5, 40),
    ANIMCMD_FRAME(6, 40),
    ANIMCMD_JUMP(2),
};

static const union AnimCmd *const sAnims_ChampionCynthia[] =
{
    [TRAINER_FRONT_ANIM_IDLE] = sAnim_ChampionCynthia_Idle,
    [TRAINER_FRONT_ANIM_DEFEAT] = sAnim_ChampionCynthia_Defeat,
};
