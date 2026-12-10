// Cynthia's battle animations (TRAINER_PIC_CHAMPION_CYNTHIA). Frames:
//  0-3   idle (taken from the reference video: body bob + hair sway)
//  4-6   defeated: head bowed, slow breathing
//  7-14  Poké Ball throw, 8 frames (graphics/trainers/front_pics/cynthia.png, 64x512, made by
//        tools/cynthia_anim/make_throw.py following .claude/skills/pokemon-pixel-animator):
//        the arm is redrawn articulated (shoulder, elbow, hand) on every frame; the ball is only
//        drawn while she holds it, the game animates the real one from the release (frame 11).
// Kept uncompressed so the sprite system can stream each frame straight from ROM.
// All sheets share the palette of champion_cynthia.png (red Poké Ball = colour 14).
static const u32 sTrainerFrontPicAnim_ChampionCynthia[] = INCGFX_U32("graphics/trainers/front_pics/champion_cynthia_anim.png", ".4bpp");
static const u32 sTrainerFrontPicThrow_ChampionCynthia[] = INCGFX_U32("graphics/trainers/front_pics/cynthia.png", ".4bpp");

static const struct SpriteFrameImage sTrainerFrontPicFrames_ChampionCynthia[] =
{
    {sTrainerFrontPicAnim_ChampionCynthia + 0 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 1 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 2 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 3 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 4 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 5 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicAnim_ChampionCynthia + 6 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 0 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 1 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 2 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 3 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 4 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 5 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 6 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
    {sTrainerFrontPicThrow_ChampionCynthia + 7 * TRAINER_PIC_SIZE / 4, TRAINER_PIC_SIZE},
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

// When she sends out a Pokémon: 8 frames x 4 ticks (32 ticks at 60 FPS), then the idle loop while
// she slides away. The game's own Poké Ball appears on F4 (TRAINER_THROW_RELEASE_TICK = 16).
static const union AnimCmd sAnim_ChampionCynthia_Throw[] =
{
    ANIMCMD_FRAME(7, 4),   // F0 base pose
    ANIMCMD_FRAME(8, 4),   // F1 anticipation: torso down 1 px, ball at the hip
    ANIMCMD_FRAME(9, 4),   // F2 wind-up: arm bent behind the shoulder, hair lifts
    ANIMCMD_FRAME(10, 4),  // F3 whip over the head (smear frame)
    ANIMCMD_FRAME(11, 4),  // F4 release: arm extended, open hand
    ANIMCMD_FRAME(12, 4),  // F5 overshoot: hair and coat swing out
    ANIMCMD_FRAME(13, 4),  // F6 settle: arm back, hair falls
    ANIMCMD_FRAME(14, 4),  // F7 recovery = base pose
    ANIMCMD_FRAME(0, 17),
    ANIMCMD_FRAME(1, 10),
    ANIMCMD_FRAME(2, 14),
    ANIMCMD_FRAME(3, 10),
    ANIMCMD_JUMP(8),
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
    [TRAINER_FRONT_ANIM_THROW] = sAnim_ChampionCynthia_Throw,
    [TRAINER_FRONT_ANIM_DEFEAT] = sAnim_ChampionCynthia_Defeat,
};
