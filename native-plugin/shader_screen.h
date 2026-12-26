// qos: the "Preparing shaders" screen (native patch 0127) and the note in the corner once it's skipped, as pictures for
// the present pass (overlay_panels.h draws them). The graphics driver has to compile every pipeline once per PC, again
// after a driver update; until then a slow PC spends its time on that instead of the game (an Intel laptop: over three
// minutes). --shader_screen is the language (set by the game: en, de, fr, es, it), or "off".
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <string_view>

#include "overlay_panels.h"

namespace qos::shader_screen {

using overlay::kRegularWeight;
using overlay::kSemiBoldWeight;
using overlay::Painter;
using overlay::Picture;
using overlay::Rgb;

// The launcher's colours. kBack is the whole screen's (the present shader fills it: present.cpp has it too).
constexpr Rgb kBack{28, 25, 21}, kText{235, 228, 212}, kDim{176, 167, 148}, kAccent{196, 141, 87}, kTrack{77, 67, 55},
    kKey{61, 54, 44};

struct Texts {
  const char *title, *why, *of, *soon, *seconds, *minute, *minutes, *skip, *skip_note, *note;
  const char* thousands;
  const char* enter;
};

// `of`, `seconds`, `minutes`: {} is the number.
inline const Texts& TextsFor(std::string_view language) {
  static constexpr Texts kEnglish{
      "Preparing shaders",
      "This makes the game run smoothly on your PC. It's needed the first time you play, and again if you change the "
      "render resolution or update your graphics driver.",
      "{} of {}", "A few seconds left", "About {} seconds left", "About 1 minute left", "About {} minutes left", "Skip",
      "Carries on while you play, but the game may run slower until it's done.",
      "The game may run slower until this is done.", ",", "Enter"};
  static constexpr Texts kGerman{
      "Shader werden vorbereitet",
      "Damit läuft das Spiel auf deinem PC flüssig. Das ist beim ersten Start nötig und wieder, wenn du die "
      "Renderauflösung änderst oder den Grafiktreiber aktualisierst.",
      "{} von {}", "Noch ein paar Sekunden", "Noch etwa {} Sekunden", "Noch etwa 1 Minute", "Noch etwa {} Minuten",
      "Überspringen", "Läuft beim Spielen weiter, aber das Spiel kann bis dahin langsamer sein.",
      "Bis das fertig ist, kann das Spiel langsamer laufen.", ".", "Enter"};
  static constexpr Texts kFrench{
      "Préparation des shaders",
      "Le jeu sera ainsi fluide sur votre PC. C'est nécessaire au premier lancement, puis si vous changez la résolution "
      "de rendu ou mettez à jour le pilote graphique.",
      "{} sur {}", "Encore quelques secondes", "Encore {} secondes environ", "Encore 1 minute environ",
      "Encore {} minutes environ", "Passer",
      "Continue pendant que vous jouez, mais le jeu peut être plus lent jusqu'à la fin.",
      "Le jeu peut être plus lent jusqu'à la fin.", "\u00A0", "Entrée"};
  static constexpr Texts kSpanish{
      "Preparando los shaders",
      "Así el juego irá fluido en tu PC. Hace falta la primera vez que juegas y de nuevo si cambias la resolución de "
      "renderizado o actualizas el controlador gráfico.",
      "{} de {}", "Quedan unos segundos", "Quedan unos {} segundos", "Queda 1 minuto aproximadamente",
      "Quedan unos {} minutos", "Omitir",
      "Sigue mientras juegas, pero el juego puede ir más lento hasta que termine.",
      "El juego puede ir más lento hasta que termine.", ".", "Intro"};
  static constexpr Texts kItalian{
      "Preparazione degli shader",
      "Così il gioco sarà fluido sul tuo PC. Serve la prima volta che giochi e di nuovo se cambi la risoluzione di "
      "rendering o aggiorni il driver grafico.",
      "{} di {}", "Ancora pochi secondi", "Ancora {} secondi circa", "Ancora 1 minuto circa", "Ancora {} minuti circa",
      "Salta", "Continua mentre giochi, ma il gioco può essere più lento finché non finisce.",
      "Il gioco può essere più lento finché non finisce.", ".", "Invio"};
  return language == "de" ? kGerman : language == "fr" ? kFrench : language == "es" ? kSpanish : language == "it" ? kItalian : kEnglish;
}

inline std::string Fill(std::string text, const std::string& value) {
  if (const size_t at = text.find("{}"); at != std::string::npos) text.replace(at, 2, value);
  return text;
}

inline std::string Number(size_t value, const char* thousands) {
  std::string digits = std::to_string(value);
  for (size_t at = digits.size(); at > 3;) digits.insert(at -= 3, thousands);
  return digits;
}

// "About 2 minutes left"; "" for a negative time (not known yet).
inline std::string TimeLeft(const Texts& t, double seconds) {
  if (seconds < 0.0) return "";
  if (seconds <= 10.0) return t.soon;
  if (seconds <= 55.0) return Fill(t.seconds, std::to_string(int(std::ceil(seconds / 10.0)) * 10));
  const int minutes = int(std::ceil(seconds / 60.0 - 0.1));
  return minutes <= 1 ? t.minute : Fill(t.minutes, std::to_string(minutes));
}

enum class Button { kEnter, kXbox, kPlayStation };

struct Progress {
  size_t done = 0, total = 0;
  double seconds_left = -1.0;
  Button button = Button::kEnter;
};

inline float Share(const Progress& p) { return p.total ? std::min(1.0f, float(double(p.done) / double(p.total))) : 1.0f; }

// The text, bar and button in the middle of the screen (no background: the present pass fills it with kBack).
inline Picture DrawScreen(Painter& p, uint32_t out_width, uint32_t out_height, const Texts& t, const Progress& progress) {
  constexpr float kWidth = 1280, kSize = 36, kLine = 56, kSmall = 32, kSmallLine = 46, kButton = 104;
  p.Begin(1.0f, 1, 1);  // for the widths
  const std::vector<std::string> why = p.Wrap(t.why, kRegularWeight, kSize, kWidth);
  const bool enter = progress.button == Button::kEnter;
  const float key = enter ? std::max(56.0f, p.Width(t.enter, kSemiBoldWeight, 30) + 32) : 56.0f;
  const float button = 44 + key + 24 + p.Width(t.skip, kSemiBoldWeight, kSize) + 44;
  const std::vector<std::string> note = p.Wrap(t.skip_note, kRegularWeight, kSmall, kWidth - button - 40);
  const float bar = 96 + 24 + float(why.size()) * kLine + 52, row = bar + 20 + 28 + 52 + 64, height = row + kButton + 4;
  const float scale = std::min({Painter::ScaleFor(out_height), float(out_height) * 0.94f / height, float(out_width) * 0.94f / kWidth});
  p.Begin(scale, kWidth, height);
  p.Text(0, 72, t.title, kSemiBoldWeight, 80, kText);
  float y = 96 + 24 + 40;
  for (const std::string& line : why) p.Text(0, y, line, kRegularWeight, kSize, kDim), y += kLine;
  p.Rect(0, bar, kWidth, 20, 10, kTrack);
  if (progress.done) p.Rect(0, bar, std::max(20.0f, kWidth * Share(progress)), 20, 10, kAccent);
  p.Text(0, bar + 20 + 28 + 38, Fill(Fill(t.of, Number(std::min(progress.done, progress.total), t.thousands)), Number(progress.total, t.thousands)),
         kRegularWeight, kSize, kText);
  p.Text(kWidth, bar + 20 + 28 + 38, TimeLeft(t, progress.seconds_left), kRegularWeight, kSize, kDim, true);
  p.Rect(0, row, button, kButton, 18, kAccent);
  p.Rect(2.5f, row + 2.5f, button - 5, kButton - 5, 15.5f, kBack);
  const float key_y = row + (kButton - 56) / 2, middle = 44 + key / 2;
  p.Rect(44, key_y, key, 56, enter ? 12.0f : 28.0f, kKey);
  if (enter) {
    p.Text(middle - p.Width(t.enter, kSemiBoldWeight, 30) / 2, key_y + 38.5f, t.enter, kSemiBoldWeight, 30, kText);
  } else if (progress.button == Button::kXbox) {
    p.Text(middle - p.Width("A", kSemiBoldWeight, 36) / 2, key_y + 41, "A", kSemiBoldWeight, 36, Rgb{136, 200, 92});
  } else {
    const Rgb blue{146, 176, 232};
    p.Line({{middle - 11, key_y + 17}, {middle + 11, key_y + 39}}, {blue, blue}, 5);
    p.Line({{middle - 11, key_y + 39}, {middle + 11, key_y + 17}}, {blue, blue}, 5);
  }
  p.Text(44 + key + 24, key_y + 41, t.skip, kSemiBoldWeight, kSize, kText);
  y = row + kButton / 2 - float(note.size()) * kSmallLine / 2 + 33;
  for (const std::string& line : note) p.Text(button + 40, y, line, kRegularWeight, kSmall, kDim), y += kSmallLine;
  return p.Finish();
}

// After Skip: a small box in the style of the FPS overlay, for the bottom right corner.
inline Picture DrawNote(Painter& p, float scale, const Texts& t, const Progress& progress) {
  constexpr float kWidth = 420, kPad = 22;
  p.Begin(scale, 1, 1);
  const std::vector<std::string> lines = p.Wrap(t.note, kRegularWeight, 17, kWidth - 2 * kPad);
  p.Begin(scale, kWidth, 96 + float(lines.size() - 1) * 24 + 18);
  p.Box(overlay::kPanel, 0.8f, 14);
  p.Text(kPad, 38, t.title, kSemiBoldWeight, 20, overlay::kWhite);
  p.Text(kWidth - kPad, 38, std::to_string(int(Share(progress) * 100.0f)) + "%", kSemiBoldWeight, 20, overlay::kWhite, true);
  p.Rect(kPad, 54, kWidth - 2 * kPad, 7, 3.5f, Rgb{58, 64, 75});
  p.Rect(kPad, 54, std::max(7.0f, (kWidth - 2 * kPad) * Share(progress)), 7, 3.5f, overlay::kScore);
  float y = 90;
  for (const std::string& line : lines) p.Text(kPad, y, line, kRegularWeight, 17, overlay::kGrey), y += 24;
  return p.Finish();
}

}  // namespace qos::shader_screen
