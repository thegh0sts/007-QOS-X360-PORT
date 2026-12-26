// qos - a PlayStation pad's touchpad: swipes pick locks, a finger pans the phone's map (user, 19 Dec).
//
// A lock (mechanical or electronic) is picked in the Scaleform menu "sp_ig_lockpick" (Sp_ig_Lockpick.gfx), opened
// like every in-game menu by sub_822D0868 (r3 local client, r4 the menu's name; the lockpick command sub_82260678
// calls it). The in-game UI's state at 0x8372F054 is 0 while none is open (10 with the lockpick, 19 Dec log). While
// the lockpick is the open one, the SDK's touchpad swipes are on (SDK patch 0051, rex::input::SetTouchSwipes): a swipe up, down, left or right
// shows as that direction on the left stick and the D-pad for a moment, as the lockpick asks. Everywhere else a swipe
// does nothing (a D-pad press would change the fire mode), and the touchpad's click is BACK.
//
// On the phone's map ("sp_ig_obmap", opened the same way by the phone, sub_82260548, as are sp_ig_obcamera and
// sp_ig_obdata; hud_phoneMap never changes, 19 Dec) the finger works as the right stick instead, which pans the map
// (rex::input::SetTouchRightStick): drag from where it touched down, further to pan faster.
//
// sub_822D0868 only says what opens. That a menu closed shows in CoD4's key catchers (0x82809ADC, 0x10 while a menu
// has the controls) going to 0: the last one opened is forgotten then, or the pause menu, which opens another way,
// would pass for the lockpick or the map (23 Dec: the swipes came back on in it). widescreen.cpp asks here too
// (FullScreenMenu): the lockpick and the phone cover the screen, other menus opened during play (the ring while
// hacking a computer) don't.

#include "generated/default/qos_pch.h"

#include <atomic>
#include <cstring>
#include <string>

#include <rex/cvar.h>
#include <rex/input/pad_style.h>
#include <rex/logging.h>

REXCVAR_DEFINE_BOOL(lockpick_touch, true, "Game",
                    "Swipes on a PlayStation pad's touchpad pick locks (up, down, left, right as the left stick and "
                    "D-pad) while the lockpick is open");
REXCVAR_DEFINE_BOOL(map_touch, true, "Game",
                    "A finger on a PlayStation pad's touchpad pans the phone's map (as the right stick)");

REX_EXTERN(__imp__sub_822D0868);  // open an in-game menu (r3 local client, r4 its name)

namespace {

constexpr uint32_t kUiState = 0x8372F054;  // the in-game UI's state: 0 none open (the lockpick: 10, 19 Dec)
constexpr uint32_t kKeyCatchers = 0x82809ADC;  // 0x10: a menu has the controls
constexpr uint32_t kPausedDvar = 0x82770100;   // cl_paused, a pointer to the dvar (its int at +12)
enum Menu : int { kNone, kOther, kLockpick, kMap, kPhone };
std::atomic<int> g_opened{kNone};  // the last in-game menu opened (sub_822D0868), until it closes
bool g_catching = false;
bool g_on = false;
bool g_map = false;

uint32_t Load32(const uint8_t* base, uint32_t address) {
  const uint8_t* p = base + address;
  return uint32_t(p[0]) << 24 | uint32_t(p[1]) << 16 | uint32_t(p[2]) << 8 | p[3];
}

}  // namespace

namespace qos::touchpad {

// Called before the game reads pad 0 (XInputGetState, menu_quit.cpp), so the touch shows in that read.
void Update(uint8_t* base) {
  const uint32_t state = Load32(base, kUiState);
  const bool catching = Load32(base, kKeyCatchers) & 0x10;
  if (g_catching && !catching) g_opened = kNone;
  g_catching = catching;
  const int opened = g_opened.load(std::memory_order_relaxed);
  const bool map = REXCVAR_GET(map_touch) && opened == kMap && state != 0;
  if (map != g_map) {
    g_map = map;
    rex::input::SetTouchRightStick(map);
    REXLOG_INFO("touchpad: the finger {} the right stick (phone map)", map ? "works as" : "no longer works as");
  }
  const bool on = REXCVAR_GET(lockpick_touch) && opened == kLockpick && state != 0;
  if (on == g_on) return;
  g_on = on;
  rex::input::SetTouchSwipes(on);
  REXLOG_INFO("lockpick touch: touchpad swipes {} (ui state {})", on ? "on (lockpick open)" : "off", state);
}

// Whether the open in-game menu covers the screen (at 16:9): the lockpick, the phone's screens, the pause menu.
bool FullScreenMenu(const uint8_t* base) {
  if (!(Load32(base, kKeyCatchers) & 0x10)) return false;
  const int opened = g_opened.load(std::memory_order_relaxed);
  if (opened == kLockpick || opened == kMap || opened == kPhone) return true;
  const uint32_t paused = Load32(base, kPausedDvar);
  return opened == kNone && paused && Load32(base, paused + 12) != 0;
}

// Of those, only the pause menu.
bool PauseMenu(const uint8_t* base) {
  return g_opened.load(std::memory_order_relaxed) == kNone && FullScreenMenu(base);
}

}  // namespace qos::touchpad

namespace qos::cheats {
bool PickLock(PPCContext& ctx, uint8_t* base);  // cheats.cpp: --cheat_auto_lockpick
}

extern "C" REX_FUNC(sub_822D0868) {
  const uint32_t name = ctx.r4.u32;
  int menu = kOther;
  if (name) {
    const char* text = reinterpret_cast<const char*>(base + name);
    if (strncmp(text, "sp_ig_lockpick", 15) == 0) {
      if (qos::cheats::PickLock(ctx, base)) return;
      menu = kLockpick;
    }
    if (strncmp(text, "sp_ig_obmap", 12) == 0) menu = kMap;
    if (strncmp(text, "sp_ig_obcamera", 15) == 0 || strncmp(text, "sp_ig_obdata", 13) == 0) menu = kPhone;
    REXLOG_DEBUG("touchpad: menu \"{}\" opened", std::string(text, strnlen(text, 64)));
  }
  g_opened = menu;
  __imp__sub_822D0868(ctx, base);
}
