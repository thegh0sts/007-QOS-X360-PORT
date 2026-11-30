// qos - cheats from the launcher: no death, god mode, infinite ammo, enemies ignore you (user, 30 Nov).
//
// All of them are the engine's own (Call of Duty 4's), still in the retail executable:
//  - No death: g_player_nodeath, an int dvar the developers kept for the final build ("Allows us to cheat in final
//    build - no death (like demigod)"; dvar pointer 0x82D09BCC, value at +12, registered in sub_8223B9F0). G_Damage
//    (sub_82232EF8, 0x8223366C) reads it by name and keeps the player's health (gentity +380) at 1 or more.
//  - God mode and notarget: the gentity flags at +360 that the "god" / "notarget" console commands toggle (Cmd_God_f
//    sub_822311A0: flags ^= 1, GAME_GODMODE_ON; notarget sub_822312B0: flags ^= 4). Set directly on the player's
//    entity (g_entities 0x82B5CC58, entity 0, with a gclient at +316 while a level runs), so sv_cheats stays off.
//  - Infinite ammo: player_sustainAmmo (bool, pointer 0x8264C07C, value byte at +12).
// Each is held every frame while on; turning one off puts back only what this file changed.
//
// Hotkey cheats (user, 30 Nov): the launcher switch makes the hotkey work; the hotkey turns it on and off in game.
//  - No-clip: the gclient int at +0x8B4C that the "noclip" client command toggles (sub_82231338; "ufo" is +0x8B50,
//    sub_822313D0), with the game's own "noclip on/off" message (va sub_822EBA78 'print "%s"' + GAME_NOCLIPON/OFF,
//    sent with SV_GameSendServerCommand sub_822C1F50, as the command does). F5, or both sticks clicked together.
//  - Slow motion: timescale (float dvar, pointer 0x83374180, registered 1, range 0.001-1000) held at
//    --cheat_slow_motion_speed while on. F6, or D-pad right (the pad's spare button: left and right both change the
//    grenade type), outside menus only.
// Pad: XInputGetState (menu_quit.cpp's hook) passes user 0's state through OnPad, which takes the hotkey buttons away
// from the game while they're used. Keys: rex::input::mnk::KeyDown (SDK patch 0033), keyboard and mouse mode only.
//
// Achievements: the game's own award function (sub_82305E30, which already skips everything while mis_cheat is set,
// the game's level-unlock cheat) returns at once while any cheat is on, so achievements can't be earned with them.

#include "generated/default/qos_pch.h"

#include <cstdint>

#include <atomic>
#include <cstring>

#include <rex/cvar.h>
#include <rex/input/mnk/mnk_input_driver.h>
#include <rex/logging.h>

REXCVAR_DEFINE_BOOL(cheat_no_death, false, "Cheats", "Bond takes damage but can't die (the game's g_player_nodeath)");
REXCVAR_DEFINE_BOOL(cheat_god_mode, false, "Cheats", "God mode: Bond takes no damage");
REXCVAR_DEFINE_BOOL(cheat_infinite_ammo, false, "Cheats", "Infinite ammo (player_sustainAmmo)");
REXCVAR_DEFINE_BOOL(cheat_notarget, false, "Cheats", "Enemies ignore Bond (notarget)");
REXCVAR_DEFINE_BOOL(cheat_noclip, false, "Cheats", "No-clip hotkey: F5 or both sticks clicked turn it on and off");
REXCVAR_DEFINE_BOOL(cheat_slow_motion, false, "Cheats", "Slow motion hotkey: F6 or D-pad right turn it on and off");
REXCVAR_DEFINE_DOUBLE(cheat_slow_motion_speed, 0.5, "Cheats", "Game speed while slow motion is on (0.1-1)");

REX_EXTERN(__imp__sub_82305E30);  // the game's achievement award (r3 achievement)
REX_EXTERN(sub_822EBA78);  // va(format, ...)
REX_EXTERN(sub_822C1F50);  // SV_GameSendServerCommand(client, text) (letterbox.cpp's hook)

namespace qos::cheats {

namespace {
constexpr uint32_t kNoDeathPointer = 0x82D09BCC;  // g_player_nodeath (int)
constexpr uint32_t kSustainAmmoPointer = 0x8264C07C;  // player_sustainAmmo (bool)
constexpr uint32_t kEntities = 0x82B5CC58;  // g_entities; entity 0 is the player
constexpr uint32_t kClient = 316;           // gentity: gclient pointer (set while a level runs)
constexpr uint32_t kFlags = 360;            // gentity: flags
constexpr uint32_t kFlagGod = 1;
constexpr uint32_t kFlagNotarget = 4;
constexpr uint32_t kNoclip = 0x8B4C;               // gclient: noclip (int)
constexpr uint32_t kTimescalePointer = 0x83374180;  // timescale (float)
constexpr uint32_t kKeyCatchers = 0x82809ADC;       // clientUIActive.keyCatchers; 16 = a menu (or the phone) has keys
constexpr uint32_t kPrintFormat = 0x820264E8;       // 'print "%s"'
constexpr uint32_t kNoclipOnText = 0x82013464;      // GAME_NOCLIPON
constexpr uint32_t kNoclipOffText = 0x82013474;     // GAME_NOCLIPOFF
constexpr uint16_t kPadRight = 0x0008, kPadL3 = 0x0040, kPadR3 = 0x0080;
constexpr uint16_t kKeyF5 = 0x74, kKeyF6 = 0x75;

// Hotkey states (pad presses come from XInputGetState, keys are read at Com_Frame).
std::atomic<bool> g_noclip{false}, g_slow{false};
std::atomic<bool> g_in_menu{true}, g_in_level{false};

uint32_t LoadBE32(const uint8_t* p) { return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3]; }
void StoreBE32(uint8_t* p, uint32_t v) {
  p[0] = uint8_t(v >> 24);
  p[1] = uint8_t(v >> 16);
  p[2] = uint8_t(v >> 8);
  p[3] = uint8_t(v);
}

// An int or bool dvar held at 1 while `on`; set back to 0 once when it goes off, if this file had changed it.
void HoldDvar(uint8_t* base, uint32_t pointer, bool on, bool is_int, bool& ours, const char* name) {
  const uint32_t dvar = LoadBE32(base + pointer);
  if (!dvar) return;
  uint8_t* value = base + dvar + 12;
  const uint32_t current = is_int ? LoadBE32(value) : *value;
  if (on && current != 1) {
    if (is_int) StoreBE32(value, 1);
    else *value = 1;
    if (!ours) REXLOG_INFO("cheats: {} on", name);
    ours = true;
  } else if (!on && ours) {
    if (is_int) StoreBE32(value, 0);
    else *value = 0;
    REXLOG_INFO("cheats: {} off", name);
    ours = false;
  }
}

// A player entity flag held while `on` (re-set after every level load or checkpoint, which rebuild the entity).
void HoldFlag(uint8_t* player, bool in_level, uint32_t bit, bool on, bool& ours, const char* name) {
  if (!in_level) return;
  uint8_t* flags = player + kFlags;
  const uint32_t f = LoadBE32(flags);
  if (on && !(f & bit)) {
    StoreBE32(flags, f | bit);
    if (!ours) REXLOG_INFO("cheats: {} on", name);
    ours = true;
  } else if (!on && ours) {
    StoreBE32(flags, f & ~bit);
    REXLOG_INFO("cheats: {} off", name);
    ours = false;
  }
}
}  // namespace

bool Active() {
  return REXCVAR_GET(cheat_no_death) || REXCVAR_GET(cheat_god_mode) || REXCVAR_GET(cheat_infinite_ammo) ||
         REXCVAR_GET(cheat_notarget) || REXCVAR_GET(cheat_noclip) || REXCVAR_GET(cheat_slow_motion);
}

namespace {
void Toggle(std::atomic<bool>& state, const char* name, const char* how) {
  const bool on = !state.load();
  state.store(on);
  REXLOG_INFO("cheats: {} {} ({})", name, on ? "on" : "off", how);
}

// The game's own message, as the noclip command prints it.
void Print(PPCContext& ctx, uint8_t* base, uint32_t text) {
  const PPCContext saved = ctx;
  ctx.r3.u64 = kPrintFormat;
  ctx.r4.u64 = text;
  sub_822EBA78(ctx, base);
  const uint32_t command = ctx.r3.u32;
  if (command) {
    ctx.r3.u64 = 0;  // client 0
    ctx.r4.u64 = command;
    sub_822C1F50(ctx, base);
  }
  ctx = saved;
}
}  // namespace

// From XInputGetState for user 0 (all pads share user 0), after the game's state is filled in: the hotkey buttons
// toggle their cheat and are taken away from the game while they're used.
void OnPad(uint8_t* base, uint32_t state) {
  static bool sticks_held = false, right_held = false;
  uint16_t buttons = uint16_t(base[state + 4] << 8 | base[state + 5]);
  const uint16_t original = buttons;
  const bool playing = g_in_level.load() && !g_in_menu.load();
  if (REXCVAR_GET(cheat_noclip) && playing) {
    const bool both = (buttons & (kPadL3 | kPadR3)) == (kPadL3 | kPadR3);
    if (both && !sticks_held) Toggle(g_noclip, "no-clip", "both sticks");
    if (both) sticks_held = true;
    if (sticks_held) {
      if (!(buttons & (kPadL3 | kPadR3))) sticks_held = false;
      buttons &= ~(kPadL3 | kPadR3);
    }
  } else {
    sticks_held = false;
  }
  if (REXCVAR_GET(cheat_slow_motion) && playing) {
    const bool right = buttons & kPadRight;
    if (right && !right_held) Toggle(g_slow, "slow motion", "D-pad right");
    right_held = right;
    buttons &= ~kPadRight;
  } else {
    right_held = false;
  }
  if (buttons != original) {
    base[state + 4] = uint8_t(buttons >> 8);
    base[state + 5] = uint8_t(buttons);
  }
}

// From Com_Frame, before the game's frame (ctx is Com_Frame's, put back after the message calls).
void OnFrame(PPCContext& ctx, uint8_t* base) {
  static bool no_death = false, ammo = false, god = false, notarget = false;
  HoldDvar(base, kNoDeathPointer, REXCVAR_GET(cheat_no_death), true, no_death, "no death (g_player_nodeath)");
  HoldDvar(base, kSustainAmmoPointer, REXCVAR_GET(cheat_infinite_ammo), false, ammo,
           "infinite ammo (player_sustainAmmo)");
  uint8_t* player = base + kEntities;
  const bool in_level = LoadBE32(player + kClient) != 0;
  HoldFlag(player, in_level, kFlagGod, REXCVAR_GET(cheat_god_mode), god, "god mode");
  HoldFlag(player, in_level, kFlagNotarget, REXCVAR_GET(cheat_notarget), notarget, "notarget");

  g_in_level.store(in_level);
  g_in_menu.store((LoadBE32(base + kKeyCatchers) & 16) != 0);
  const bool playing = in_level && !g_in_menu.load();

  // Keys (keyboard and mouse mode).
  static bool f5 = false, f6 = false;
  const bool f5_now = rex::input::mnk::KeyDown(kKeyF5), f6_now = rex::input::mnk::KeyDown(kKeyF6);
  if (f5_now && !f5 && playing && REXCVAR_GET(cheat_noclip)) Toggle(g_noclip, "no-clip", "F5");
  if (f6_now && !f6 && playing && REXCVAR_GET(cheat_slow_motion)) Toggle(g_slow, "slow motion", "F6");
  f5 = f5_now;
  f6 = f6_now;
  if (!REXCVAR_GET(cheat_noclip)) g_noclip.store(false);
  if (!REXCVAR_GET(cheat_slow_motion)) g_slow.store(false);

  // No-clip, held on the player's client (a level load or checkpoint rebuilds it).
  static bool noclip_ours = false, noclip_shown = false;
  if (in_level) {
    uint8_t* noclip = base + LoadBE32(player + kClient) + kNoclip;
    const bool want = g_noclip.load();
    if (want && LoadBE32(noclip) == 0) {
      StoreBE32(noclip, 1);
      noclip_ours = true;
    } else if (!want && noclip_ours) {
      StoreBE32(noclip, 0);
      noclip_ours = false;
    }
    if (want != noclip_shown) {
      Print(ctx, base, want ? kNoclipOnText : kNoclipOffText);
      noclip_shown = want;
    }
  } else {
    noclip_ours = false;
  }

  // Slow motion: timescale held while on, set back to 1 once when it goes off.
  static bool slow_ours = false;
  if (const uint32_t dvar = LoadBE32(base + kTimescalePointer)) {
    uint8_t* value = base + dvar + 12;
    if (g_slow.load()) {
      double speed = REXCVAR_GET(cheat_slow_motion_speed);
      speed = speed < 0.1 ? 0.1 : speed > 1.0 ? 1.0 : speed;
      const float f = float(speed);
      uint32_t bits;
      std::memcpy(&bits, &f, 4);
      if (LoadBE32(value) != bits) StoreBE32(value, bits);
      slow_ours = true;
    } else if (slow_ours) {
      const float one = 1.0f;
      uint32_t bits;
      std::memcpy(&bits, &one, 4);
      StoreBE32(value, bits);
      slow_ours = false;
    }
  }
}

}  // namespace qos::cheats

extern "C" REX_FUNC(sub_82305E30) {
  if (qos::cheats::Active()) {
    static int logged = 0;
    if (logged < 8) {
      ++logged;
      REXLOG_INFO("cheats: achievement {} not awarded (cheats are on)", ctx.r3.u32);
    }
    return;
  }
  __imp__sub_82305E30(ctx, base);
}
