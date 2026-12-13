// qos / qosmp - Discord Rich Presence (src/discord_presence.cpp).
#pragma once

#include <cstdint>

namespace qos::discord {

// Once a frame from Com_Frame's hook: starts the Discord thread the first time. difficulty: single player's
// g_gameskill (0-3), or -1 (multiplayer, or not known).
void Frame(int difficulty);

}  // namespace qos::discord
