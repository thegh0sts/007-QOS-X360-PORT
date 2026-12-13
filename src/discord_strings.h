// Made by tools/make_discord_strings.py from the game's XLAST and string tables: don't edit by hand.
#pragma once

namespace qos::discord {

using Text = const char* const[5];  // English, German, French, Spanish, Italian

// kPresenceModes: by value; each entry the text in English, German, French, Spanish, Italian.
inline constexpr Text kPresenceModes[] = {
    {"At the main menu", "Im Hauptmenü", "Au menu principal", "En el menú principal", "Al menu principale"},
    {"Playing {c7} in {c0}", "Spielt {c7} in {c0}", "En jeu : {c7} ({c0})", "Jugando a {c7} en {c0}", "Giocando a {c7} in {c0}"},
    {"{c2}", "{c2}", "{c2}", "{c2}", "{c2}"},
    {"In pre-game lobby", "Lobby vor dem Spiel", "À l'accueil", "En punto de encuentro previo", "All'interno della sala d'attesa pre-partita"},
    {"In a party", "In einer Gruppe", "En jeu", "En un grupo", "In una squadra"},
    {"Watching their buddy play Quantum of Solace", "Sieht anderen beim Spielen von Ein Quantum Trost zu", "Regarde ses camarades jouer à Quantum of Solace", "Viendo a su amigo jugar a Quantum of Solace", "Stanno guardando il loro amico giocare a Quantum of Solace"},
};

// kMpMaps: by value; each entry the text in English, German, French, Spanish, Italian.
inline constexpr Text kMpMaps[] = {
    {"unknown map", "Unbekannte Karte", "carte inconnue", "mapa desconocido", "Mappa sconosciuta"},
    {"Shanty Town", "Elendsviertel", "Bidonville", "Poblado chabolista", "Baraccopoli"},
    {"Barge", "Boot", "Barge", "Barcaza", "Chiatta"},
    {"Medieval Village", "Mittelalterdorf", "Village médiéval", "Poblado medieval", "Villaggio medievale"},
    {"Concourse", "Halle", "Hall", "Vestíbulo de aeropuerto", "Atrio"},
    {"Science Center", "Science Center", "Musée des Sciences", "Centro de ciencias", "Centro scientifico"},
    {"Construction Site", "Baustelle", "Chantier de construction", "Obras", "Cantiere edile"},
    {"Casino", "Casino", "Casino", "Casino", "Casinò"},
    {"Embassy", "Botschaft", "Ambassade", "Embajada", "Ambasciata"},
    {"Venice", "Venedig", "Venise", "VENECIA", "Venezia"},
    {"Test Box", "Testfeld", "Test", "Caja de prueba", "Casella di testo"},
    {"Docks", "Docks", "Quais", "Muelles", "Porto"},
    {"Chemical Plant", "Chemiefabrik", "Usine chimique", "Planta química", "Stabilimento chimico"},
    {"Roof Top", "Dächer", "Toit", "Tejado", "Sul tetto"},
    {"Spa", "Bad", "Spa", "Balneario", "Terme"},
    {"Siena", "Siena", "Sienne", "SIENA", "Siena"},
    {"Italia", "Italien", "Italie", "Italia", "Italia"},
    {"Eco Hotel", "Eco Hotel", "Eco Hotel", "Hotel Eco", "Eco-albergo"},
};

// kSpMaps: by value; each entry the text in English, German, French, Spanish, Italian.
inline constexpr Text kSpMaps[] = {
    {"unknown map", "Unbekannte Karte", "carte inconnue", "mapa desconocido", "Mappa sconosciuta"},
    {"White's Estate", "Whites Anwesen", "Demeure de White", "Finca de White", "Tenuta di White"},
    {"Siena", "Siena", "Sienne", "Siena", "Siena"},
    {"Opera House", "Opernhaus", "Opéra", "Casa de la Ópera", "Teatro dell'opera"},
    {"Sink Hole", "Senke", "Gouffre", "Hundimiento", "Scavo"},
    {"Shanty Town", "Elendsviertel", "Bidonville", "Poblado chabolista", "Baraccopoli"},
    {"Construction Site", "Baustelle", "Chantier de construction", "Obras", "Cantiere edile"},
    {"Science Center Exterior", "Science Center, außen", "Extérieur Musée des Sciences", "Exterior del centro de ciencias", "Centro scientifico (esterno)"},
    {"Science Center Interior", "Science Center, innen", "Intérieur Musée des Sciences", "Interior del centro de ciencias", "Centro scientifico (interno)"},
    {"Airport", "Flughafen", "Aéroport", "Aeropuerto", "Aeroporto"},
    {"Montenegro Train", "Montenegro-Zug", "Train du Monténégro", "Tren de Montenegro", "Treno - Montenegro"},
    {"Casino Royale", "Casino Royale", "Casino Royale", "Casino Royale", "Casino Royale"},
    {"Casino Poison", "Casino Poison", "Empoisonnement", "Casino Poison", "Casino Poison"},
    {"Barge", "Boot", "Barge", "Barcaza", "Chiatta"},
    {"Venice", "Venedig", "Venise", "Venecia", "Venezia"},
    {"Eco Hotel", "Eco Hotel", "Eco Hotel", "Hotel Eco", "Eco-albergo"},
    {"Haine's Estate", "Haines Anwesen", "Demeure de Haines", "Finca de Haines", "Tenuta di Haines"},
    {"Siena Rooftops", "Dächer von Siena", "Toits de Sienne", "Tejados de Siena", "Tetti di Siena"},
};

// kGameTypes: by value; each entry the text in English, German, French, Spanish, Italian.
inline constexpr Text kGameTypes[] = {
    {"Conflict", "Konflikt", "Conflit", "Conflicto", "Conflitto"},
    {"Team Conflict", "Team-Konflikt", "Conflit par équipe", "Conflicto por equipos", "Conflitto a squadre"},
    {"Bond Versus", "Bond-Duell", "Contre Bond", "Duelo Bond", "Bond contro"},
    {"Golden Gun", "Goldener Colt", "Pistolet d'or", "Revólver dorado", "Pistola d'oro"},
    {"Bond Evasion", "Bond-Flucht", "Évasion de Bond", "Evasión de Bond", "Evasione di Bond"},
    {"Territory Control", "Gebietskontrolle", "Contrôle de territoire", "Control territorial", "Controllo territorio"},
    {"Classic", "Klassisch", "Classique", "Clásico", "Classica"},
};

}  // namespace qos::discord
