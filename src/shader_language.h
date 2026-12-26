// qos - the native renderer's "Preparing shaders" screen (native-plugin/shader_screen.h, native patch 0127): its
// language, passed through --shader_screen. Both programs (single player and multiplayer) include this.
#pragma once

#include <cstdint>
#include <cstring>

#include <rex/cvar.h>

REXCVAR_DEFINE_STRING(shader_screen, "auto", "UI",
                      "Hold the game behind a progress screen while the graphics driver compiles its shaders, the first "
                      "time on a PC (native renderer): auto (in the game's language) or off");

#ifndef QOS_EDITION
#define QOS_EDITION "us"  // cmake/edition.cmake
#endif

namespace qos {

// A single-language disc's edition decides, otherwise --user_language (XLanguage), as the menu prompts do
// (menu_quit.cpp). Set at every start: the config file may hold an earlier one.
inline void SetShaderScreenLanguage() {
  if (REXCVAR_GET(shader_screen) == "off") return;
  const auto edition = [](const char* name) { return std::strcmp(QOS_EDITION, name) == 0; };
  const uint32_t language = rex::cvar::Query<uint32_t>("user_language");
  REXCVAR_SET(shader_screen, edition("it")   ? "it"
                             : edition("de") ? "de"
                             : edition("es") ? "es"
                             : language == 3 ? "de"
                             : language == 4 ? "fr"
                             : language == 5 ? "es"
                             : language == 6 ? "it"
                                             : "en");
}

}  // namespace qos
