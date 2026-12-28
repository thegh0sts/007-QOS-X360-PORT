# tbc launcher text in German, French, Spanish and Italian, keyed by the English (the code's own).
#
# Translated by AI (Claude) and not yet checked by native speakers: the launcher says so beside its
# language selector. The source is the "Launcher Text" sheet (installer text, all 281 strings of
# 0.3.0), plus the strings added since. A string missing here shows in English, so a new English
# string never breaks a translated launcher; add its four translations here when there's time.
#
# Placeholders in {braces} stay as they are: tr() fills them in after translating.

import ctypes
import re

LANGUAGE_CODES = ("en", "de", "fr", "es", "it")
NATIVE_NAMES = {"en": "English", "de": "Deutsch", "fr": "Français", "es": "Español", "it": "Italiano"}
# The game's language setting (the launcher's Audio tab) -> a launcher language.
GAME_LANGUAGE_CODE = {"English": "en", "German": "de", "French": "fr", "Spanish": "es", "Italian": "it"}
_COLUMN = {"de": 0, "fr": 1, "es": 2, "it": 3}
_language = "en"


def set_language(code):
    global _language
    _language = code if code in LANGUAGE_CODES else "en"


def language():
    return _language


def system_language():
    """Windows' display language, if the launcher has it; else English."""
    try:
        primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    except (AttributeError, OSError):
        return "en"
    return {0x07: "de", 0x0C: "fr", 0x0A: "es", 0x10: "it", 0x11: "ja"}.get(primary, "en")


def resolve(choice, game_language=None):
    """The launcher language for the setting: a code, or "same" (as the game; Windows' language
    when there's no game setting yet)."""
    if choice in LANGUAGE_CODES:
        return choice
    if game_language in GAME_LANGUAGE_CODE:
        return GAME_LANGUAGE_CODE[game_language]
    return system_language()


class Text(str):
    """A translated text that remembers its English: logs stay in English (user, 4 Dec), whatever the UI shows."""
    english = ""


def english(text):
    """The English of a text tr() made (or of an exception whose message it made); anything else as it is."""
    if isinstance(text, BaseException):
        text = text.args[0] if len(text.args) == 1 else str(text)
    return getattr(text, "english", None) or str(text)


def tr(text, context=None, **values):
    """The text in the launcher's language, with {placeholders} filled in from values."""
    source = text
    if _language != "en":
        row = CONTEXT.get((context, text)) or TEXT.get(text)
        if row:
            text = row[_COLUMN[_language]]
    out = Text(text.format(**values) if values else text)
    out.english = source.format(**values) if values else source
    return out


_PARTS = re.compile(r"^(.*?)( \([^()]*\))$")


def tr_label(label):
    """A setting's choice: the whole label if it's known, else its words in brackets at the end
    (render resolutions are built from numbers and such a part: "1680×720 (original height)")."""
    if _language == "en" or label in TEXT:
        return tr(label)
    m = _PARTS.match(label)
    if m and m.group(2) in TEXT:
        return m.group(1) + tr(m.group(2))
    return label


# The same English with another meaning: (context, English).
CONTEXT = {
    # The screen a player looks at; "Display" alone is the settings tab.
    ("monitor", "Display"): ('Bildschirm', 'Écran', 'Pantalla', 'Schermo'),
    ("column", "Save"): ("Spielstand", "Sauvegarde", "Partida", "Salvataggio"),
}

TEXT = {
    'The Bourne Conspiracy': (
        'The Bourne Conspiracy',
        'The Bourne Conspiracy',
        'The Bourne Conspiracy',
        'The Bourne Conspiracy'),
    'THE BOURNE CONSPIRACY': (
        'THE BOURNE CONSPIRACY',
        'THE BOURNE CONSPIRACY',
        'THE BOURNE CONSPIRACY',
        'THE BOURNE CONSPIRACY'),
    'Launcher {version}': (
        'Launcher {version}',
        'Lanceur {version}',
        'Lanzador {version}',
        'Launcher {version}'),
    "Your game was built with {built}; this launcher is {version}. Reinstall to rebuild the game with this version's changes.": (
        'Dein Spiel wurde mit {built} erstellt, dieser Launcher ist {version}. Installiere neu, um das Spiel mit den Änderungen dieser Version neu zu erstellen.',
        'Votre jeu a été compilé avec la version {built} ; ce lanceur est la version {version}. Réinstallez pour recompiler le jeu avec les changements de cette version.',
        'Tu juego se compiló con la versión {built}; este lanzador es la {version}. Reinstala para recompilar el juego con los cambios de esta versión.',
        'Il gioco è stato compilato con la versione {built}; questo launcher è la {version}. Reinstalla per ricompilare il gioco con le modifiche di questa versione.'),
    'Reinstall now': (
        'Jetzt neu installieren',
        'Réinstaller maintenant',
        'Reinstalar ahora',
        'Reinstalla ora'),
    'Update available: {version} (you have {current}).': (
        'Update verfügbar: {version} (du hast {current}).',
        'Mise à jour disponible : {version} (vous avez la {current}).',
        'Actualización disponible: {version} (tienes la {current}).',
        'Aggiornamento disponibile: {version} (hai la {current}).'),
    'Download and update': (
        'Herunterladen und aktualisieren',
        'Télécharger et mettre à jour',
        'Descargar y actualizar',
        'Scarica e aggiorna'),
    "What's new": (
        'Was ist neu',
        'Nouveautés',
        'Novedades',
        'Novità'),
    'Game Setup': (
        'Spieleinrichtung',
        'Configuration du jeu',
        'Configuración del juego',
        'Configurazione del gioco'),
    'Display': (
        'Anzeige',
        'Affichage',
        'Pantalla',
        'Schermo'),
    'Graphics': (
        'Grafik',
        'Graphismes',
        'Gráficos',
        'Grafica'),
    'Camera': (
        'Kamera',
        'Caméra',
        'Cámara',
        'Telecamera'),
    'Controls': (
        'Steuerung',
        'Commandes',
        'Controles',
        'Comandi'),
    'Saves': (
        'Spielstände',
        'Sauvegardes',
        'Partidas guardadas',
        'Salvataggi'),
    'Achievements': (
        'Erfolge',
        'Succès',
        'Logros',
        'Obiettivi'),
    'Installed in {folder}': (
        'Installiert in {folder}',
        'Installé dans {folder}',
        'Instalado en {folder}',
        'Installato in {folder}'),
    'Reinstall from a disc image...': (
        'Von einem Disc-Abbild neu installieren...',
        'Réinstaller depuis une image disque...',
        'Reinstalar desde una imagen de disco...',
        "Reinstalla da un'immagine disco..."),
    'Use a different install...': (
        'Andere Installation verwenden...',
        'Utiliser une autre installation...',
        'Usar otra instalación...',
        "Usa un'altra installazione..."),
    'Help': (
        'Hilfe',
        'Aide',
        'Ayuda',
        'Aiuto'),
    'Open logs': (
        'Logs öffnen',
        'Ouvrir les journaux',
        'Abrir registros',
        'Apri i log'),
    'Save crash report': (
        'Absturzbericht speichern',
        'Enregistrer un rapport de plantage',
        'Guardar informe de error',
        'Salva rapporto di arresto anomalo'),
    'Check for updates': (
        'Nach Updates suchen',
        'Rechercher des mises à jour',
        'Buscar actualizaciones',
        'Cerca aggiornamenti'),
    'Game': (
        'Spiel',
        'Jeu',
        'Juego',
        'Gioco'),
    'Language': (
        'Sprache',
        'Langue',
        'Idioma',
        'Lingua'),
    'English': (
        'Englisch',
        'Anglais',
        'Inglés',
        'Inglese'),
    'German': (
        'Deutsch',
        'Allemand',
        'Alemán',
        'Tedesco'),
    'French': (
        'Französisch',
        'Français',
        'Francés',
        'Francese'),
    'Spanish': (
        'Spanisch',
        'Espagnol',
        'Español',
        'Spagnolo'),
    'Italian': (
        'Italienisch',
        'Italien',
        'Italiano',
        'Italiano'),
    "The game's voices, subtitles and text, all in this language (each language has only its own voices and subtitles). The achievement names follow it too.": (
        'Stimmen, Untertitel und Texte des Spiels, alle in dieser Sprache (jede Sprache hat nur ihre eigenen Stimmen und Untertitel). Auch die Namen der Erfolge folgen ihr.',
        "Les voix, sous-titres et textes du jeu, tous dans cette langue (chaque langue n'a que ses propres voix et sous-titres). Les noms des succès la suivent aussi.",
        'Las voces, subtítulos y textos del juego, todo en este idioma (cada idioma solo tiene sus propias voces y subtítulos). Los nombres de los logros también lo siguen.',
        'Voci, sottotitoli e testi del gioco, tutti in questa lingua (ogni lingua ha solo le proprie voci e i propri sottotitoli). Anche i nomi degli obiettivi la seguono.'),
    'Renderer': (
        'Renderer',
        'Moteur de rendu',
        'Renderizador',
        'Renderer'),
    'Native (Vulkan, recommended)': (
        'Nativ (Vulkan, empfohlen)',
        'Natif (Vulkan, recommandé)',
        'Nativo (Vulkan, recomendado)',
        'Nativo (Vulkan, consigliato)'),
    'Xenos (Direct3D 12)': (
        'Xenos (Direct3D 12)',
        'Xenos (Direct3D 12)',
        'Xenos (Direct3D 12)',
        'Xenos (Direct3D 12)'),
    'Fullscreen': (
        'Vollbild',
        'Plein écran',
        'Pantalla completa',
        'Schermo intero'),
    'Output resolution': (
        'Ausgabeauflösung',
        'Résolution de sortie',
        'Resolución de salida',
        'Risoluzione di uscita'),
    'Original (720p)': (
        'Standard (720p)',
        'Standard (720p)',
        'Estándar (720p)',
        'Standard (720p)'),
    '1080p': (
        '1080p',
        '1080p',
        '1080p',
        '1080p'),
    '1440p': (
        '1440p',
        '1440p',
        '1440p',
        '1440p'),
    '4K': (
        '4K',
        '4K',
        '4K',
        '4K'),
    '2560×1080 ultrawide (experimental)': (
        '2560×1080 Ultrawide (experimentell)',
        '2560×1080 ultra-large (expérimental)',
        '2560×1080 ultrapanorámico (experimental)',
        '2560×1080 ultrawide (sperimentale)'),
    '3440×1440 ultrawide (experimental)': (
        '3440×1440 Ultrawide (experimentell)',
        '3440×1440 ultra-large (expérimental)',
        '3440×1440 ultrapanorámico (experimental)',
        '3440×1440 ultrawide (sperimentale)'),
    '3840×1600 ultrawide (experimental)': (
        '3840×1600 Ultrawide (experimentell)',
        '3840×1600 ultra-large (expérimental)',
        '3840×1600 ultrapanorámico (experimental)',
        '3840×1600 ultrawide (sperimentale)'),
    'Ultrawide outputs are experimental and need the native renderer.': (
        'Ultrawide-Ausgaben sind experimentell und benötigen den nativen Renderer.',
        'Les sorties ultra-larges sont expérimentales et nécessitent le moteur de rendu natif.',
        'Las salidas ultrapanorámicas son experimentales y necesitan el renderizador nativo.',
        'Le uscite ultrawide sono sperimentali e richiedono il renderer nativo.'),
    'Render resolution (sharper, slower)': (
        'Renderauflösung (schärfer, langsamer)',
        'Résolution de rendu (plus nette, plus lente)',
        'Resolución de renderizado (más nítida, más lenta)',
        'Risoluzione di rendering (più nitida, più lenta)'),
    '1280×720 (original)': (
        '1280×720 (Standard)',
        '1280×720 (standard)',
        '1280×720 (estándar)',
        '1280×720 (standard)'),
    '1920×1080 (Xenos: 1440p)': (
        '1920×1080 (Xenos: 1440p)',
        '1920×1080 (Xenos : 1440p)',
        '1920×1080 (Xenos: 1440p)',
        '1920×1080 (Xenos: 1440p)'),
    '2560×1440 (demanding)': (
        '2560×1440 (anspruchsvoll)',
        '2560×1440 (exigeant)',
        '2560×1440 (exigente)',
        '2560×1440 (impegnativo)'),
    '3840×2160 (very demanding)': (
        '3840×2160 (sehr anspruchsvoll)',
        '3840×2160 (très exigeant)',
        '3840×2160 (muy exigente)',
        '3840×2160 (molto impegnativo)'),
    ' (original height)': (
        ' (Standardhöhe)',
        ' (hauteur standard)',
        ' (altura estándar)',
        ' (altezza standard)'),
    ' (your screen)': (
        ' (dein Bildschirm)',
        ' (votre écran)',
        ' (tu pantalla)',
        ' (il tuo schermo)'),
    ' (very demanding)': (
        ' (sehr anspruchsvoll)',
        ' (très exigeant)',
        ' (muy exigente)',
        ' (molto impegnativo)'),
    'Graphics path': (
        'Grafikpfad',
        'Chemin graphique',
        'Ruta gráfica',
        'Percorso grafico'),
    'Auto (ROV above 720p)': (
        'Auto (ROV über 720p)',
        'Auto (ROV au-dessus de 720p)',
        'Auto (ROV por encima de 720p)',
        'Auto (ROV sopra 720p)'),
    'Render targets (RTV)': (
        'Render-Targets (RTV)',
        'Cibles de rendu (RTV)',
        'Destinos de renderizado (RTV)',
        'Render target (RTV)'),
    'Shader EDRAM (ROV)': (
        'Shader-EDRAM (ROV)',
        'EDRAM par shader (ROV)',
        'EDRAM por shader (ROV)',
        'EDRAM via shader (ROV)'),
    'Upscaling filter': (
        'Skalierungsfilter',
        "Filtre de mise à l'échelle",
        'Filtro de escalado',
        'Filtro di upscaling'),
    'Bilinear (original)': (
        'Bilinear (Standard)',
        'Bilinéaire (standard)',
        'Bilineal (estándar)',
        'Bilineare (standard)'),
    'FSR (sharper 3D, softer text)': (
        'FSR (schärferes 3D, weicherer Text)',
        'FSR (3D plus net, texte plus doux)',
        'FSR (3D más nítido, texto más suave)',
        'FSR (3D più nitido, testo più morbido)'),
    'CAS (sharpen only)': (
        'CAS (nur Schärfen)',
        'CAS (netteté uniquement)',
        'CAS (solo nitidez)',
        'CAS (solo nitidezza)'),
    'Anti-aliasing': (
        'Kantenglättung',
        'Anticrénelage',
        'Antialiasing',
        'Antialiasing'),
    'Off': (
        'Aus',
        'Désactivé',
        'Desactivado',
        'Disattivato'),
    'FXAA': (
        'FXAA',
        'FXAA',
        'FXAA',
        'FXAA'),
    'Frame rate': (
        'Bildrate',
        "Fréquence d'images",
        'Velocidad de fotogramas',
        'Frequenza fotogrammi'),
    '30 (original)': (
        '30 (Standard)',
        '30 (standard)',
        '30 (estándar)',
        '30 (standard)'),
    '120 (experimental)': (
        '120 (experimentell)',
        '120 (expérimental)',
        '120 (experimental)',
        '120 (sperimentale)'),
    '144 (experimental)': (
        '144 (experimentell)',
        '144 (expérimental)',
        '144 (experimental)',
        '144 (sperimentale)'),
    'Unlimited (experimental)': (
        'Unbegrenzt (experimentell)',
        'Illimitée (expérimental)',
        'Ilimitada (experimental)',
        'Illimitata (sperimentale)'),
    'FPS counter': (
        'FPS-Anzeige',
        "Compteur d'IPS",
        'Contador de FPS',
        'Contatore FPS'),
    'FPS': (
        'FPS',
        'IPS',
        'FPS',
        'FPS'),
    'Detailed (GPU, CPU, memory)': (
        'Detailliert (GPU, CPU, Speicher)',
        'Détaillé (GPU, CPU, mémoire)',
        'Detallado (GPU, CPU, memoria)',
        'Dettagliato (GPU, CPU, memoria)'),
    'VSync (off: may tear, can be faster)': (
        'VSync (aus: kann reißen, kann schneller sein)',
        'VSync (désactivée : déchirures possibles, peut être plus rapide)',
        'VSync (desactivada: puede haber tearing, puede ir más rápido)',
        'VSync (disattivata: possibile tearing, può essere più veloce)'),
    'Original Xbox 360 frame pacing (slower)': (
        'Bildtakt der Xbox 360 (langsamer)',
        "Cadence d'images de la Xbox 360 (plus lente)",
        'Ritmo de fotogramas de Xbox 360 (más lento)',
        'Cadenza fotogrammi della Xbox 360 (più lenta)'),
    'Achievement pop-ups': (
        'Erfolgs-Pop-ups',
        'Notifications de succès',
        'Avisos de logros',
        'Popup degli obiettivi'),
    'Native renderer by the Skullburglar project (github.com/nlwstein/skullburglar, BSD 3-Clause).': (
        'Nativer Renderer vom Skullburglar-Projekt (github.com/nlwstein/skullburglar, BSD 3-Clause).',
        'Moteur de rendu natif par le projet Skullburglar (github.com/nlwstein/skullburglar, BSD 3-Clause).',
        'Renderizador nativo del proyecto Skullburglar (github.com/nlwstein/skullburglar, BSD 3-Clause).',
        'Renderer nativo del progetto Skullburglar (github.com/nlwstein/skullburglar, BSD 3-Clause).'),
    'Motion blur': (
        'Bewegungsunschärfe',
        'Flou de mouvement',
        'Desenfoque de movimiento',
        'Sfocatura di movimento'),
    'Depth of field': (
        'Tiefenschärfe',
        'Profondeur de champ',
        'Profundidad de campo',
        'Profondità di campo'),
    'Bloom': (
        'Bloom',
        'Bloom',
        'Bloom',
        'Bloom'),
    'Lens flares': (
        'Linsenreflexe',
        "Reflets d'objectif",
        'Destellos de lente',
        'Riflessi lente'),
    'Heat haze / distortion': (
        'Hitzeflimmern / Verzerrung',
        'Brume de chaleur / distorsion',
        'Calima / distorsión',
        'Foschia di calore / distorsione'),
    'Brightness (%)': (
        'Helligkeit (%)',
        'Luminosité (%)',
        'Brillo (%)',
        'Luminosità (%)'),
    'Brightness is for the native renderer (Xenos ignores it); black and white stay as they are.': (
        'Helligkeit gilt für den nativen Renderer (Xenos ignoriert sie); Schwarz und Weiß bleiben unverändert.',
        "La luminosité s'applique au moteur de rendu natif (Xenos l'ignore) ; le noir et le blanc restent inchangés.",
        'El brillo es para el renderizador nativo (Xenos lo ignora); el negro y el blanco no cambian.',
        'La luminosità vale per il renderer nativo (Xenos la ignora); nero e bianco restano invariati.'),
    'Field of view (degrees)': (
        'Sichtfeld (Grad)',
        'Champ de vision (degrés)',
        'Campo de visión (grados)',
        'Campo visivo (gradi)'),
    'Look further up and down': (
        'Weiter nach oben und unten schauen',
        'Regarder plus loin en haut et en bas',
        'Mirar más arriba y abajo',
        'Guarda più in alto e in basso'),
    'No camera auto-recentre': (
        'Keine automatische Kamera-Zentrierung',
        'Pas de recentrage automatique de la caméra',
        'Sin recentrado automático de la cámara',
        'Nessun ricentramento automatico della telecamera'),
    'Linear stick turning (no turn acceleration, controller)': (
        'Lineares Stick-Drehen (keine Dreh-Beschleunigung, Controller)',
        'Rotation linéaire au stick (sans accélération, manette)',
        'Giro lineal con el stick (sin aceleración de giro, mando)',
        'Rotazione lineare con lo stick (senza accelerazione, controller)'),
    'Keyboard and mouse': (
        'Tastatur und Maus',
        'Clavier et souris',
        'Teclado y ratón',
        'Tastiera e mouse'),
    'Key binds': (
        'Tastenbelegung',
        'Touches',
        'Asignación de teclas',
        'Tasti'),
    'Stick dead zone (%)': (
        'Stick-Totzone (%)',
        'Zone morte du stick (%)',
        'Zona muerta del stick (%)',
        'Zona morta dello stick (%)'),
    'Stick turn speed (%)': (
        'Stick-Drehgeschwindigkeit (%)',
        'Vitesse de rotation du stick (%)',
        'Velocidad de giro del stick (%)',
        'Velocità di rotazione dello stick (%)'),
    'Controller vibration (%, 0 = off)': (
        'Controller-Vibration (%, 0 = aus)',
        'Vibrations de la manette (%, 0 = désactivées)',
        'Vibración del mando (%, 0 = desactivada)',
        'Vibrazione del controller (%, 0 = disattivata)'),
    'Mouse': (
        'Maus',
        'Souris',
        'Ratón',
        'Mouse'),
    'Mouse turns the camera directly (mouse look)': (
        'Maus dreht die Kamera direkt (Maussteuerung)',
        'La souris tourne directement la caméra (visée souris)',
        'El ratón gira la cámara directamente (vista con ratón)',
        'Il mouse ruota direttamente la telecamera (mouse look)'),
    'Direct (1:1)': (
        'Direkt (1:1)',
        'Direct (1:1)',
        'Directo (1:1)',
        'Diretto (1:1)'),
    'Mouse sensitivity (%)': (
        'Mausempfindlichkeit (%)',
        'Sensibilité de la souris (%)',
        'Sensibilidad del ratón (%)',
        'Sensibilità del mouse (%)'),
    'Aiming sensitivity (% of mouse)': (
        'Zielempfindlichkeit (% der Maus)',
        'Sensibilité de visée (% de la souris)',
        'Sensibilidad al apuntar (% del ratón)',
        'Sensibilità di mira (% del mouse)'),
    'Mouse camera smoothing (%)': (
        'Kameraglättung der Maus (%)',
        'Lissage de la caméra à la souris (%)',
        'Suavizado de cámara con ratón (%)',
        'Smussamento della telecamera col mouse (%)'),
    "Smoothing: how much of the game's camera easing stays with mouse look (lower is more responsive). Aiming sensitivity applies over the shoulder and when shooting from cover.": (
        'Glättung: wie viel der Kameraverzögerung des Spiels bei Maussteuerung bleibt (weniger reagiert direkter). Die Zielempfindlichkeit gilt beim Zielen über die Schulter und beim Schießen aus der Deckung.',
        "Lissage : la part de l'amortissement de caméra du jeu conservée avec la souris (moins = plus réactif). La sensibilité de visée s'applique en visée par-dessus l'épaule et en tirant depuis un abri.",
        'Suavizado: cuánto del suavizado de cámara del juego se mantiene con el ratón (menos es más directo). La sensibilidad al apuntar se aplica al apuntar sobre el hombro y al disparar desde cobertura.',
        "Smussamento: quanta parte dell'ammorbidimento della telecamera del gioco resta con il mouse (meno è più reattivo). La sensibilità di mira vale mirando sopra la spalla e sparando dalla copertura."),
    'Open saves folder': (
        'Spielstand-Ordner öffnen',
        'Ouvrir le dossier des sauvegardes',
        'Abrir carpeta de partidas',
        'Apri la cartella dei salvataggi'),
    'Back up saves': (
        'Spielstände sichern',
        'Sauvegarder les parties',
        'Copia de seguridad de partidas',
        'Esegui backup dei salvataggi'),
    'Refresh': (
        'Aktualisieren',
        'Actualiser',
        'Actualizar',
        'Aggiorna'),
    'Save': (
        'Speichern',
        'Enregistrer',
        'Guardar',
        'Salva'),
    'Last saved': (
        'Zuletzt gespeichert',
        'Dernier enregistrement',
        'Guardada por última vez',
        'Ultimo salvataggio'),
    'Size': (
        'Größe',
        'Taille',
        'Tamaño',
        'Dimensione'),
    'Folder': (
        'Ordner',
        'Dossier',
        'Carpeta',
        'Cartella'),
    '{n} KB': (
        '{n} KB',
        '{n} Ko',
        '{n} KB',
        '{n} KB'),
    '{n} saved game. ': (
        '{n} Spielstand. ',
        '{n} sauvegarde. ',
        '{n} partida guardada. ',
        '{n} salvataggio. '),
    '{n} saved games. ': (
        '{n} Spielstände. ',
        '{n} sauvegardes. ',
        '{n} partidas guardadas. ',
        '{n} salvataggi. '),
    'No saved games yet. ': (
        'Noch keine Spielstände. ',
        "Aucune sauvegarde pour l'instant. ",
        'Aún no hay partidas guardadas. ',
        'Ancora nessun salvataggio. '),
    'Saves folder: {folder}': (
        'Spielstand-Ordner: {folder}',
        'Dossier des sauvegardes : {folder}',
        'Carpeta de partidas: {folder}',
        'Cartella dei salvataggi: {folder}'),
    'Double-click a save to open its folder.': (
        'Doppelklicke auf einen Spielstand, um seinen Ordner zu öffnen.',
        'Double-cliquez sur une sauvegarde pour ouvrir son dossier.',
        'Haz doble clic en una partida para abrir su carpeta.',
        'Fai doppio clic su un salvataggio per aprirne la cartella.'),
    '{got} of {total} unlocked    {score} of {max} G': (
        '{got} von {total} freigeschaltet    {score} von {max} G',
        '{got} sur {total} débloqués    {score} sur {max} G',
        '{got} de {total} desbloqueados    {score} de {max} G',
        '{got} di {total} sbloccati    {score} di {max} G'),
    'Unlocked {date}': (
        'Freigeschaltet am {date}',
        'Débloqué le {date}',
        'Desbloqueado el {date}',
        'Sbloccato il {date}'),
    'Locked': (
        'Gesperrt',
        'Verrouillé',
        'Bloqueado',
        'Bloccato'),
    'Start the game once (to the title screen) and its achievements appear here.': (
        'Starte das Spiel einmal (bis zum Titelbildschirm), dann erscheinen hier seine Erfolge.',
        "Lancez le jeu une fois (jusqu'à l'écran titre) et ses succès apparaîtront ici.",
        'Inicia el juego una vez (hasta la pantalla de título) y sus logros aparecerán aquí.',
        'Avvia il gioco una volta (fino alla schermata del titolo) e i suoi obiettivi appariranno qui.'),
    'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec': (
        'Jan. Feb. März Apr. Mai Juni Juli Aug. Sep. Okt. Nov. Dez.',
        'janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.',
        'ene. feb. mar. abr. may. jun. jul. ago. sept. oct. nov. dic.',
        'gen feb mar apr mag giu lug ago set ott nov dic'),
    '{n} G': (
        '{n} G',
        '{n} G',
        '{n} G',
        '{n} G'),
    "Couldn't read the achievements: {error}": (
        'Die Erfolge konnten nicht gelesen werden: {error}',
        'Impossible de lire les succès : {error}',
        'No se pudieron leer los logros: {error}',
        'Impossibile leggere gli obiettivi: {error}'),
    'Play': (
        'Spielen',
        'Jouer',
        'Jugar',
        'Gioca'),
    'Quit': (
        'Beenden',
        'Quitter',
        'Salir',
        'Esci'),
    'Defaults': (
        'Standardwerte',
        'Par défaut',
        'Predeterminado',
        'Predefiniti'),
    'Close launcher when the game starts': (
        'Launcher beim Spielstart schließen',
        'Fermer le lanceur au lancement du jeu',
        'Cerrar el lanzador al iniciar el juego',
        "Chiudi il launcher all'avvio del gioco"),
    'Experimental options may cause glitches. Set them back to default to restore the original game.': (
        'Experimentelle Optionen können Fehler verursachen. Setze sie auf Standard zurück, um das ursprüngliche Spiel wiederherzustellen.',
        'Les options expérimentales peuvent causer des problèmes. Remettez-les par défaut pour retrouver le jeu tel quel.',
        'Las opciones experimentales pueden causar fallos. Devuélvelas a sus valores predeterminados para recuperar el juego tal cual.',
        "Le opzioni sperimentali possono causare problemi. Riportale ai valori predefiniti per ripristinare il gioco così com'è."),
    'Settings saved.': (
        'Einstellungen gespeichert.',
        'Paramètres enregistrés.',
        'Ajustes guardados.',
        'Impostazioni salvate.'),
    'Started with {summary}.': (
        'Gestartet mit {summary}.',
        'Lancé avec {summary}.',
        'Iniciado con {summary}.',
        'Avviato con {summary}.'),
    'original game config': (
        'ursprüngliche Spielkonfiguration',
        'configuration standard du jeu',
        'configuración estándar del juego',
        'configurazione standard del gioco'),
    '{n} config change(s)': (
        '{n} Konfigurationsänderung(en)',
        '{n} modification(s) de configuration',
        '{n} cambio(s) de configuración',
        '{n} modifica/e alla configurazione'),
    'Checking for updates...': (
        'Suche nach Updates...',
        'Recherche de mises à jour...',
        'Buscando actualizaciones...',
        'Ricerca aggiornamenti...'),
    "Couldn't reach GitHub to check for updates.": (
        'GitHub war nicht erreichbar, um nach Updates zu suchen.',
        'Impossible de joindre GitHub pour rechercher des mises à jour.',
        'No se pudo conectar con GitHub para buscar actualizaciones.',
        'Impossibile raggiungere GitHub per cercare aggiornamenti.'),
    'Version {version} is out: "Download and update" above.': (
        'Version {version} ist erschienen: oben "Herunterladen und aktualisieren".',
        'La version {version} est disponible : « Télécharger et mettre à jour » ci-dessus.',
        'Ya está la versión {version}: "Descargar y actualizar" arriba.',
        'È uscita la versione {version}: "Scarica e aggiorna" qui sopra.'),
    'You have the latest version ({version}).': (
        'Du hast die neueste Version ({version}).',
        'Vous avez la dernière version ({version}).',
        'Tienes la versión más reciente ({version}).',
        "Hai l'ultima versione ({version})."),
    'Downloading {version}...': (
        'Lade {version} herunter...',
        'Téléchargement de la {version}...',
        'Descargando {version}...',
        'Download di {version}...'),
    'Download failed ({error}). Use "What\'s new" to download it yourself.': (
        'Download fehlgeschlagen ({error}). Lade es über "Was ist neu" selbst herunter.',
        'Échec du téléchargement ({error}). Utilisez « Nouveautés » pour le télécharger vous-même.',
        'La descarga falló ({error}). Usa "Novedades" para descargarlo tú mismo.',
        'Download non riuscito ({error}). Usa "Novità" per scaricarlo tu.'),
    'Downloaded {version} to {folder}.': (
        '{version} nach {folder} heruntergeladen.',
        '{version} téléchargée dans {folder}.',
        '{version} descargada en {folder}.',
        '{version} scaricata in {folder}.'),
    'On foot': (
        'Zu Fuß',
        'À pied',
        'A pie',
        'A piedi'),
    'Move': (
        'Bewegen',
        'Se déplacer',
        'Moverse',
        'Muoversi'),
    'Look around': (
        'Umsehen',
        'Regarder autour',
        'Mirar alrededor',
        'Guardarsi intorno'),
    'Left mouse': (
        'Linke Maustaste',
        'Clic gauche',
        'Botón izquierdo',
        'Tasto sinistro'),
    'Fire': (
        'Schießen',
        'Tirer',
        'Disparar',
        'Spara'),
    'Right mouse': (
        'Rechte Maustaste',
        'Clic droit',
        'Botón derecho',
        'Tasto destro'),
    'Aim; in cover with a gun, pop out': (
        'Zielen; in Deckung mit Waffe: hervorkommen',
        'Viser ; à couvert avec une arme, sortir',
        'Apuntar; a cubierto con un arma, asomarse',
        "Mira; in copertura con un'arma, sporgiti"),
    'Shift': (
        'Umschalt',
        'Maj',
        'Mayús',
        'Maiusc'),
    'Sprint': (
        'Sprinten',
        'Sprinter',
        'Esprintar',
        'Scatto'),
    'Ctrl': (
        'Strg',
        'Ctrl',
        'Ctrl',
        'Ctrl'),
    'Crouch': (
        'Ducken',
        "S'accroupir",
        'Agacharse',
        'Accovacciarsi'),
    'Space or Enter': (
        'Leertaste oder Eingabe',
        'Espace ou Entrée',
        'Espacio o Intro',
        'Spazio o Invio'),
    'Action: doors, climb, vault, cover; block': (
        'Aktion: Türen, klettern, springen, Deckung; blocken',
        'Action : portes, escalader, sauter, se mettre à couvert ; bloquer',
        'Acción: puertas, trepar, saltar, cobertura; bloquear',
        'Azione: porte, arrampicarsi, scavalcare, copertura; parata'),
    'F or Backspace': (
        'F oder Rücktaste',
        'F ou Retour arrière',
        'F o Retroceso',
        'F o Backspace'),
    'Takedown; skip cutscenes': (
        'Takedown; Zwischensequenzen überspringen',
        'Neutralisation ; passer les cinématiques',
        'Derribo; saltar escenas',
        'Atterramento; salta i filmati'),
    'E or R': (
        'E oder R',
        'E ou R',
        'E o R',
        'E o R'),
    'Reload': (
        'Nachladen',
        'Recharger',
        'Recargar',
        'Ricarica'),
    'Bourne Instinct': (
        'Bourne-Instinkt',
        'Instinct de Bourne',
        'Instinto Bourne',
        'Istinto di Bourne'),
    'Draw / holster the gun': (
        'Waffe ziehen / wegstecken',
        "Dégainer / ranger l'arme",
        'Sacar / guardar el arma',
        "Estrai / riponi l'arma"),
    'Middle mouse': (
        'Mittlere Maustaste',
        'Clic du milieu',
        'Botón central',
        'Tasto centrale'),
    'Recentre the camera; switch shoulder when aiming': (
        'Kamera zentrieren; beim Zielen Schulter wechseln',
        "Recentrer la caméra ; changer d'épaule en visant",
        'Recentrar la cámara; cambiar de hombro al apuntar',
        'Ricentra la telecamera; cambia spalla mirando'),
    'D-pad up / down / left / right': (
        'Steuerkreuz hoch / runter / links / rechts',
        'Croix directionnelle haut / bas / gauche / droite',
        'Cruceta arriba / abajo / izquierda / derecha',
        'Croce direzionale su / giù / sinistra / destra'),
    'Esc': (
        'Esc',
        'Échap',
        'Esc',
        'Esc'),
    'Pause': (
        'Pause',
        'Pause',
        'Pausa',
        'Pausa'),
    'Tab': (
        'Tab',
        'Tab',
        'Tab',
        'Tab'),
    'Back': (
        'Zurück',
        'Retour',
        'Atrás',
        'Indietro'),
    'Fights': (
        'Kämpfe',
        'Combats',
        'Peleas',
        'Combattimenti'),
    'Light attack': (
        'Leichter Angriff',
        'Attaque légère',
        'Ataque ligero',
        'Attacco leggero'),
    'Heavy attack': (
        'Schwerer Angriff',
        'Attaque lourde',
        'Ataque fuerte',
        'Attacco pesante'),
    'Space': (
        'Leertaste',
        'Espace',
        'Espacio',
        'Spazio'),
    'Block': (
        'Blocken',
        'Bloquer',
        'Bloquear',
        'Parata'),
    'Takedown, once a tier of the adrenaline meter is full': (
        'Takedown, sobald eine Stufe der Adrenalinanzeige voll ist',
        "Neutralisation, dès qu'un niveau de la jauge d'adrénaline est plein",
        'Derribo, cuando un nivel del medidor de adrenalina está lleno',
        "Atterramento, quando un livello dell'indicatore di adrenalina è pieno"),
    "Quick-time events: the button's place on the diamond": (
        'Quick-Time-Events: Position der Taste auf der Raute',
        'Actions contextuelles : position du bouton sur le losange',
        'Eventos rápidos: posición del botón en el rombo',
        'Quick time event: posizione del tasto sul rombo'),
    'Top (Y)': (
        'Oben (Y)',
        'Haut (Y)',
        'Arriba (Y)',
        'Sopra (Y)'),
    'Left (X)': (
        'Links (X)',
        'Gauche (X)',
        'Izquierda (X)',
        'Sinistra (X)'),
    'Bottom (A)': (
        'Unten (A)',
        'Bas (A)',
        'Abajo (A)',
        'Sotto (A)'),
    'Right (B)': (
        'Rechts (B)',
        'Droite (B)',
        'Derecha (B)',
        'Destra (B)'),
    'Menus': (
        'Menüs',
        'Menus',
        'Menús',
        'Menu'),
    'Enter or Space': (
        'Eingabe oder Leertaste',
        'Entrée ou Espace',
        'Intro o Espacio',
        'Invio o Spazio'),
    'Accept; start on the title screen': (
        'Bestätigen; auf dem Titelbildschirm starten',
        "Valider ; démarrer sur l'écran titre",
        'Aceptar; empezar en la pantalla de título',
        'Conferma; avvia nella schermata del titolo'),
    'Backspace or F': (
        'Rücktaste oder F',
        'Retour arrière ou F',
        'Retroceso o F',
        'Backspace o F'),
    'W / S or arrow keys': (
        'W / S oder Pfeiltasten',
        'W / S ou flèches',
        'W / S o flechas',
        'W / S o frecce'),
    'Move up and down': (
        'Hoch und runter bewegen',
        'Monter et descendre',
        'Mover arriba y abajo',
        'Muovi su e giù'),
    'The layout is fixed: the prompts and the key images in the game are drawn for it.': (
        'Die Belegung ist fest: Die Hinweise und Tastenbilder im Spiel sind dafür gezeichnet.',
        'La disposition est fixe : les indications et les images de touches du jeu sont dessinées pour elle.',
        'La distribución es fija: los avisos y las imágenes de teclas del juego están hechos para ella.',
        'La disposizione è fissa: i suggerimenti e le immagini dei tasti nel gioco sono disegnati per essa.'),
    'Close': (
        'Schließen',
        'Fermer',
        'Cerrar',
        'Chiudi'),
    'Full page with notes': (
        'Ganze Seite mit Hinweisen',
        'Page complète avec notes',
        'Página completa con notas',
        'Pagina completa con note'),
    'Update': (
        'Update',
        'Mise à jour',
        'Actualización',
        'Aggiornamento'),
    'Crash report': (
        'Absturzbericht',
        'Rapport de plantage',
        'Informe de error',
        'Rapporto di arresto anomalo'),
    'Locate': (
        'Suchen',
        'Localiser',
        'Localizar',
        'Individua'),
    'Install running': (
        'Installation läuft',
        'Installation en cours',
        'Instalación en curso',
        'Installazione in corso'),
    '{version} is downloaded.\n\nStart it now? This launcher closes, and the new one asks you to reinstall the game (pick your disc image) so the game is rebuilt with the update.': (
        '{version} ist heruntergeladen.\n\nJetzt starten? Dieser Launcher wird geschlossen, und der neue bittet dich, das Spiel neu zu installieren (wähle dein Disc-Abbild), damit es mit dem Update neu erstellt wird.',
        'La {version} est téléchargée.\n\nLa lancer maintenant ? Ce lanceur se ferme, et le nouveau vous demande de réinstaller le jeu (choisissez votre image disque) pour le recompiler avec la mise à jour.',
        'La {version} está descargada.\n\n¿Iniciarla ahora? Este lanzador se cierra y el nuevo te pedirá reinstalar el juego (elige tu imagen de disco) para recompilarlo con la actualización.',
        "La {version} è stata scaricata.\n\nAvviarla ora? Questo launcher si chiude e il nuovo ti chiederà di reinstallare il gioco (scegli la tua immagine disco) per ricompilarlo con l'aggiornamento."),
    "Couldn't start {file}: {error}": (
        '{file} konnte nicht gestartet werden: {error}',
        'Impossible de lancer {file} : {error}',
        'No se pudo iniciar {file}: {error}',
        'Impossibile avviare {file}: {error}'),
    "Couldn't open {folder}: {error}": (
        '{folder} konnte nicht geöffnet werden: {error}',
        "Impossible d'ouvrir {folder} : {error}",
        'No se pudo abrir {folder}: {error}',
        'Impossibile aprire {folder}: {error}'),
    "Couldn't back up the saves: {error}": (
        'Die Spielstände konnten nicht gesichert werden: {error}',
        'Impossible de sauvegarder les parties : {error}',
        'No se pudo hacer la copia de seguridad de las partidas: {error}',
        'Impossibile eseguire il backup dei salvataggi: {error}'),
    'Saved {file} to {folder}.\n\nTo restore it, close the game and unzip it into {saves folder}, replacing the files there.': (
        '{file} wurde in {folder} gespeichert.\n\nZum Wiederherstellen schließe das Spiel und entpacke die Datei nach {saves folder}, wobei die vorhandenen Dateien ersetzt werden.',
        '{file} enregistré dans {folder}.\n\nPour le restaurer, fermez le jeu et décompressez-le dans {saves folder} en remplaçant les fichiers existants.',
        '{file} guardado en {folder}.\n\nPara restaurarlo, cierra el juego y descomprímelo en {saves folder}, reemplazando los archivos que haya.',
        '{file} salvato in {folder}.\n\nPer ripristinarlo, chiudi il gioco ed estrailo in {saves folder}, sostituendo i file presenti.'),
    "Couldn't open the folder: {error}": (
        'Der Ordner konnte nicht geöffnet werden: {error}',
        "Impossible d'ouvrir le dossier : {error}",
        'No se pudo abrir la carpeta: {error}',
        'Impossibile aprire la cartella: {error}'),
    "Couldn't save the report: {error}": (
        'Der Bericht konnte nicht gespeichert werden: {error}',
        "Impossible d'enregistrer le rapport : {error}",
        'No se pudo guardar el informe: {error}',
        'Impossibile salvare il rapporto: {error}'),
    'Saved {file} to {folder}.\n\nAttach it when you report a problem. It contains the game log, your launcher settings and any crash dump (no game files).': (
        '{file} wurde in {folder} gespeichert.\n\nHänge die Datei an, wenn du ein Problem meldest. Sie enthält das Spiel-Log, deine Launcher-Einstellungen und ggf. einen Absturz-Dump (keine Spieldateien).',
        '{file} enregistré dans {folder}.\n\nJoignez-le quand vous signalez un problème. Il contient le journal du jeu, vos paramètres du lanceur et un éventuel vidage de plantage (aucun fichier du jeu).',
        '{file} guardado en {folder}.\n\nAdjúntalo cuando informes de un problema. Contiene el registro del juego, tus ajustes del lanzador y cualquier volcado de error (ningún archivo del juego).',
        '{file} salvato in {folder}.\n\nAllegalo quando segnali un problema. Contiene il log del gioco, le impostazioni del launcher ed eventuali dump di arresto anomalo (nessun file del gioco).'),
    'Save your changed settings before quitting?': (
        'Geänderte Einstellungen vor dem Beenden speichern?',
        'Enregistrer les paramètres modifiés avant de quitter ?',
        '¿Guardar los ajustes cambiados antes de salir?',
        'Salvare le impostazioni modificate prima di uscire?'),
    "The game hasn't been rebuilt for {version} yet, so this version's changes aren't in it, and its new settings may not work.\n\nPlay anyway? (Reinstall now to rebuild it.)": (
        'Das Spiel wurde noch nicht für {version} neu erstellt, daher fehlen die Änderungen dieser Version und neue Einstellungen funktionieren eventuell nicht.\n\nTrotzdem spielen? (Installiere jetzt neu, um es neu zu erstellen.)',
        "Le jeu n'a pas encore été recompilé pour la {version} : les changements de cette version n'y sont pas, et ses nouveaux paramètres risquent de ne pas fonctionner.\n\nJouer quand même ? (Réinstallez maintenant pour le recompiler.)",
        'El juego aún no se ha recompilado para la {version}, así que los cambios de esta versión no están y sus nuevos ajustes pueden no funcionar.\n\n¿Jugar de todos modos? (Reinstala ahora para recompilarlo.)',
        'Il gioco non è ancora stato ricompilato per la {version}, quindi le modifiche di questa versione mancano e le nuove impostazioni potrebbero non funzionare.\n\nGiocare comunque? (Reinstalla ora per ricompilarlo.)'),
    "Couldn't update the game's config files. Is the game already running?": (
        'Die Konfigurationsdateien des Spiels konnten nicht aktualisiert werden. Läuft das Spiel bereits?',
        'Impossible de mettre à jour les fichiers de configuration du jeu. Le jeu est-il déjà lancé ?',
        'No se pudieron actualizar los archivos de configuración del juego. ¿Ya está abierto el juego?',
        'Impossibile aggiornare i file di configurazione del gioco. Il gioco è già in esecuzione?'),
    "Couldn't apply the config settings ({error}).\n\nStart the game with its original config instead?": (
        'Die Konfigurationseinstellungen konnten nicht angewendet werden ({error}).\n\nDas Spiel stattdessen mit seiner ursprünglichen Konfiguration starten?',
        "Impossible d'appliquer les paramètres de configuration ({error}).\n\nLancer le jeu avec sa configuration standard à la place ?",
        'No se pudieron aplicar los ajustes de configuración ({error}).\n\n¿Iniciar el juego con su configuración estándar?',
        'Impossibile applicare le impostazioni di configurazione ({error}).\n\nAvviare il gioco con la configurazione standard?'),
    "Couldn't change the intro movies ({error}). Starting anyway.": (
        'Die Intro-Videos konnten nicht geändert werden ({error}). Starte trotzdem.',
        "Impossible de modifier les vidéos d'introduction ({error}). Lancement quand même.",
        'No se pudieron cambiar los vídeos de introducción ({error}). Se inicia de todos modos.',
        'Impossibile modificare i video introduttivi ({error}). Avvio comunque.'),
    "The native renderer isn't installed (this build's SDK wasn't made with it). Starting with Xenos instead.": (
        'Der native Renderer ist nicht installiert (das SDK dieses Builds enthält ihn nicht). Starte stattdessen mit Xenos.',
        "Le moteur de rendu natif n'est pas installé (le SDK de cette version ne l'inclut pas). Lancement avec Xenos à la place.",
        'El renderizador nativo no está instalado (el SDK de esta compilación no lo incluye). Se inicia con Xenos.',
        "Il renderer nativo non è installato (l'SDK di questa build non lo include). Avvio con Xenos."),
    "Couldn't start the game: {error}": (
        'Das Spiel konnte nicht gestartet werden: {error}',
        'Impossible de lancer le jeu : {error}',
        'No se pudo iniciar el juego: {error}',
        'Impossibile avviare il gioco: {error}'),
    "That folder doesn't contain default.xex.": (
        'Dieser Ordner enthält keine default.xex.',
        'Ce dossier ne contient pas default.xex.',
        'Esa carpeta no contiene default.xex.',
        'Quella cartella non contiene default.xex.'),
    'An install is still running. Quit anyway?\nRunning the launcher again will pick up where it left off.': (
        'Eine Installation läuft noch. Trotzdem beenden?\nWenn du den Launcher erneut startest, macht er dort weiter, wo er aufgehört hat.',
        "Une installation est encore en cours. Quitter quand même ?\nRelancer le lanceur reprendra là où il s'est arrêté.",
        'Todavía hay una instalación en curso. ¿Salir de todos modos?\nAl volver a abrir el lanzador, continuará donde se quedó.',
        "C'è ancora un'installazione in corso. Uscire comunque?\nRiaprendo il launcher, riprenderà da dove si era fermato."),
    'Already installed? Locate tbc.exe...': (
        'Bereits installiert? tbc.exe suchen...',
        'Déjà installé ? Localiser tbc.exe...',
        '¿Ya instalado? Localizar tbc.exe...',
        'Già installato? Individua tbc.exe...'),
    'Locate tbc.exe': (
        'tbc.exe suchen',
        'Localiser tbc.exe',
        'Localizar tbc.exe',
        'Individua tbc.exe'),
    'Programs': (
        'Programme',
        'Programmes',
        'Programas',
        'Programmi'),
    'Choose the extracted game folder (the one with default.xex)': (
        'Wähle den entpackten Spielordner (den mit default.xex)',
        'Choisissez le dossier du jeu extrait (celui avec default.xex)',
        'Elige la carpeta del juego extraída (la que tiene default.xex)',
        'Scegli la cartella del gioco estratta (quella con default.xex)'),
    'The Bourne Conspiracy - Install & Play': (
        'The Bourne Conspiracy - Installieren & Spielen',
        'The Bourne Conspiracy - Installer et jouer',
        'The Bourne Conspiracy - Instalar y jugar',
        'The Bourne Conspiracy - Installa e gioca'),
    'Your disc. One installer. Ready to play.': (
        'Deine Disc. Ein Installer. Bereit zum Spielen.',
        'Votre disque. Un installateur. Prêt à jouer.',
        'Tu disco. Un instalador. Listo para jugar.',
        'Il tuo disco. Un installer. Pronto per giocare.'),
    '1  Choose your game disc image': (
        '1  Wähle dein Disc-Abbild des Spiels',
        "1  Choisissez l'image disque du jeu",
        '1  Elige la imagen de disco del juego',
        "1  Scegli l'immagine disco del gioco"),
    'Choose ISO...': (
        'ISO wählen...',
        "Choisir l'ISO...",
        'Elegir ISO...',
        'Scegli ISO...'),
    '2  Install location': (
        '2  Installationsort',
        "2  Emplacement d'installation",
        '2  Ubicación de instalación',
        '2  Percorso di installazione'),
    'Change...': (
        'Ändern...',
        'Modifier...',
        'Cambiar...',
        'Cambia...'),
    'The installer reads your ISO and builds the game on this PC. First setup may download several GB and take a while. Windows may ask for administrator permission.': (
        'Der Installer liest deine ISO und erstellt das Spiel auf diesem PC. Die erste Einrichtung lädt eventuell mehrere GB herunter und dauert eine Weile. Windows fragt eventuell nach Administratorrechten.',
        "L'installateur lit votre ISO et compile le jeu sur ce PC. La première installation peut télécharger plusieurs Go et prendre un moment. Windows peut demander l'autorisation d'administrateur.",
        'El instalador lee tu ISO y compila el juego en este PC. La primera instalación puede descargar varios GB y tardar un rato. Windows puede pedir permiso de administrador.',
        "L'installer legge la tua ISO e compila il gioco su questo PC. La prima installazione può scaricare diversi GB e richiedere un po' di tempo. Windows potrebbe chiedere l'autorizzazione di amministratore."),
    'Allow required components to be downloaded and installed (Visual Studio Build Tools, ReXGlue SDK)': (
        'Herunterladen und Installieren benötigter Komponenten erlauben (Visual Studio Build Tools, ReXGlue SDK)',
        "Autoriser le téléchargement et l'installation des composants nécessaires (Visual Studio Build Tools, ReXGlue SDK)",
        'Permitir descargar e instalar los componentes necesarios (Visual Studio Build Tools, ReXGlue SDK)',
        "Consenti il download e l'installazione dei componenti necessari (Visual Studio Build Tools, ReXGlue SDK)"),
    'Choose your ISO, then click Install.': (
        'Wähle deine ISO und klicke dann auf Installieren.',
        'Choisissez votre ISO, puis cliquez sur Installer.',
        'Elige tu ISO y luego haz clic en Instalar.',
        'Scegli la tua ISO, poi fai clic su Installa.'),
    '+ Installation details': (
        '+ Installationsdetails',
        "+ Détails de l'installation",
        '+ Detalles de la instalación',
        "+ Dettagli dell'installazione"),
    '- Installation details': (
        '- Installationsdetails',
        "- Détails de l'installation",
        '- Detalles de la instalación',
        "- Dettagli dell'installazione"),
    'Install': (
        'Installieren',
        'Installer',
        'Instalar',
        'Installa'),
    'Installing...': (
        'Installiere...',
        'Installation...',
        'Instalando...',
        'Installazione...'),
    'Continue': (
        'Weiter',
        'Continuer',
        'Continuar',
        'Continua'),
    'Open log': (
        'Log öffnen',
        'Ouvrir le journal',
        'Abrir registro',
        'Apri il log'),
    'Choose your game disc image': (
        'Wähle dein Disc-Abbild des Spiels',
        "Choisissez l'image disque du jeu",
        'Elige la imagen de disco del juego',
        "Scegli l'immagine disco del gioco"),
    'Disc images': (
        'Disc-Abbilder',
        'Images disque',
        'Imágenes de disco',
        'Immagini disco'),
    'All files': (
        'Alle Dateien',
        'Tous les fichiers',
        'Todos los archivos',
        'Tutti i file'),
    'Choose install location': (
        'Installationsort wählen',
        "Choisir l'emplacement d'installation",
        'Elegir ubicación de instalación',
        'Scegli il percorso di installazione'),
    'Log': (
        'Log',
        'Journal',
        'Registro',
        'Log'),
    "There's no install log yet.": (
        'Es gibt noch kein Installations-Log.',
        "Il n'y a pas encore de journal d'installation.",
        'Todavía no hay registro de instalación.',
        "Non c'è ancora un log di installazione."),
    'Choose ISO': (
        'ISO wählen',
        "Choisir l'ISO",
        'Elegir ISO',
        'Scegli ISO'),
    "Choose your game's .iso file first.": (
        'Wähle zuerst die .iso-Datei deines Spiels.',
        "Choisissez d'abord le fichier .iso de votre jeu.",
        'Elige primero el archivo .iso de tu juego.',
        'Scegli prima il file .iso del gioco.'),
    'Install location': (
        'Installationsort',
        "Emplacement d'installation",
        'Ubicación de instalación',
        'Percorso di installazione'),
    'Please choose an install location without these characters: {characters}\n\nThe build tools treat them as special characters and the build fails.\nFor example: {folder}': (
        'Bitte wähle einen Installationsort ohne diese Zeichen: {characters}\n\nDie Build-Tools behandeln sie als Sonderzeichen und der Build schlägt fehl.\nZum Beispiel: {folder}',
        "Choisissez un emplacement d'installation sans ces caractères : {characters}\n\nLes outils de compilation les traitent comme des caractères spéciaux et la compilation échoue.\nPar exemple : {folder}",
        'Elige una ubicación de instalación sin estos caracteres: {characters}\n\nLas herramientas de compilación los tratan como caracteres especiales y la compilación falla.\nPor ejemplo: {folder}',
        'Scegli un percorso di installazione senza questi caratteri: {characters}\n\nGli strumenti di compilazione li trattano come caratteri speciali e la compilazione non riesce.\nAd esempio: {folder}'),
    'non-English letters': (
        'nicht-englische Buchstaben',
        'lettres non anglaises',
        'letras que no son del inglés',
        'lettere non inglesi'),
    'Installed! A desktop shortcut was created.': (
        'Installiert! Eine Desktop-Verknüpfung wurde erstellt.',
        'Installé ! Un raccourci a été créé sur le bureau.',
        '¡Instalado! Se ha creado un acceso directo en el escritorio.',
        'Installato! È stato creato un collegamento sul desktop.'),
    'Install stopped. See the message, or click "Open log".': (
        'Installation abgebrochen. Siehe die Meldung oder klicke auf "Log öffnen".',
        'Installation arrêtée. Lisez le message ou cliquez sur « Ouvrir le journal ».',
        'Instalación detenida. Lee el mensaje o haz clic en "Abrir registro".',
        'Installazione interrotta. Leggi il messaggio o fai clic su "Apri il log".'),
    'Install stopped': (
        'Installation abgebrochen',
        'Installation arrêtée',
        'Instalación detenida',
        'Installazione interrotta'),
    'Checking game files...': (
        'Prüfe Spieldateien...',
        'Vérification des fichiers du jeu...',
        'Comprobando los archivos del juego...',
        'Verifica dei file di gioco...'),
    'Reading your disc image...': (
        'Lese dein Disc-Abbild...',
        'Lecture de votre image disque...',
        'Leyendo tu imagen de disco...',
        "Lettura dell'immagine disco..."),
    'Extracting game files...': (
        'Entpacke Spieldateien...',
        'Extraction des fichiers du jeu...',
        'Extrayendo los archivos del juego...',
        'Estrazione dei file di gioco...'),
    'Extracting game files... {percent}%': (
        'Entpacke Spieldateien... {percent} %',
        'Extraction des fichiers du jeu... {percent} %',
        'Extrayendo los archivos del juego... {percent} %',
        'Estrazione dei file di gioco... {percent}%'),
    'Looking for C++ build tools...': (
        'Suche C++-Build-Tools...',
        'Recherche des outils de compilation C++...',
        'Buscando las herramientas de compilación de C++...',
        'Ricerca degli strumenti di compilazione C++...'),
    'Downloading Visual Studio Build Tools installer...': (
        'Lade den Installer der Visual Studio Build Tools herunter...',
        "Téléchargement du programme d'installation de Visual Studio Build Tools...",
        'Descargando el instalador de Visual Studio Build Tools...',
        'Download del programma di installazione di Visual Studio Build Tools...'),
    'Installing Visual Studio Build Tools (several GB, this can take 10-30 minutes)...': (
        'Installiere Visual Studio Build Tools (mehrere GB, kann 10-30 Minuten dauern)...',
        'Installation de Visual Studio Build Tools (plusieurs Go, cela peut prendre 10 à 30 minutes)...',
        'Instalando Visual Studio Build Tools (varios GB, puede tardar de 10 a 30 minutos)...',
        'Installazione di Visual Studio Build Tools (diversi GB, può richiedere 10-30 minuti)...'),
    'Unpacking the ReXGlue SDK...': (
        'Entpacke das ReXGlue SDK...',
        'Décompression du SDK ReXGlue...',
        'Descomprimiendo el SDK de ReXGlue...',
        "Estrazione dell'SDK ReXGlue..."),
    'Downloading ReXGlue SDK {version}...': (
        'Lade ReXGlue SDK {version} herunter...',
        'Téléchargement du SDK ReXGlue {version}...',
        'Descargando el SDK de ReXGlue {version}...',
        "Download dell'SDK ReXGlue {version}..."),
    'Preparing project files...': (
        'Bereite Projektdateien vor...',
        'Préparation des fichiers du projet...',
        'Preparando los archivos del proyecto...',
        'Preparazione dei file del progetto...'),
    "Recompiling the game code (a few minutes, the bar won't move much)...": (
        'Kompiliere den Spielcode neu (einige Minuten, der Balken bewegt sich kaum)...',
        'Recompilation du code du jeu (quelques minutes, la barre bougera peu)...',
        'Recompilando el código del juego (unos minutos, la barra apenas se moverá)...',
        'Ricompilazione del codice del gioco (qualche minuto, la barra si muoverà poco)...'),
    'Configuring the build...': (
        'Konfiguriere den Build...',
        'Configuration de la compilation...',
        'Configurando la compilación...',
        'Configurazione della compilazione...'),
    'Building the game (compiling: this takes a while)...': (
        'Erstelle das Spiel (Kompilieren, das dauert eine Weile)...',
        'Compilation du jeu (cela prend un moment)...',
        'Compilando el juego (esto tarda un rato)...',
        "Compilazione del gioco (richiede un po' di tempo)..."),
    'Building the game... {percent}%': (
        'Erstelle das Spiel... {percent} %',
        'Compilation du jeu... {percent} %',
        'Compilando el juego... {percent} %',
        'Compilazione del gioco... {percent}%'),
    "This doesn't look like an Xbox 360 disc image.\nChoose the .iso file you made from your game disc.": (
        'Das sieht nicht nach einem Xbox-360-Disc-Abbild aus.\nWähle die .iso-Datei, die du von deiner Spiel-Disc erstellt hast.',
        'Cela ne ressemble pas à une image disque Xbox 360.\nChoisissez le fichier .iso créé à partir de votre disque de jeu.',
        'Esto no parece una imagen de disco de Xbox 360.\nElige el archivo .iso que creaste a partir del disco del juego.',
        "Questa non sembra un'immagine disco Xbox 360.\nScegli il file .iso creato dal disco del gioco."),
    'The disc image ends early while reading {file}.\nIt may be incomplete or damaged.': (
        'Das Disc-Abbild endet vorzeitig beim Lesen von {file}.\nEs ist eventuell unvollständig oder beschädigt.',
        "L'image disque se termine prématurément lors de la lecture de {file}.\nElle est peut-être incomplète ou endommagée.",
        'La imagen de disco termina antes de tiempo al leer {file}.\nPuede estar incompleta o dañada.',
        "L'immagine disco termina prima del previsto durante la lettura di {file}.\nPotrebbe essere incompleta o danneggiata."),
    "default.xex on this disc isn't a valid Xbox 360 executable.": (
        'default.xex auf dieser Disc ist keine gültige Xbox-360-Programmdatei.',
        "default.xex sur ce disque n'est pas un exécutable Xbox 360 valide.",
        'default.xex en este disco no es un ejecutable de Xbox 360 válido.',
        'default.xex su questo disco non è un eseguibile Xbox 360 valido.'),
    "Couldn't read the title ID from default.xex.": (
        'Die Titel-ID konnte nicht aus default.xex gelesen werden.',
        "Impossible de lire l'ID du titre dans default.xex.",
        'No se pudo leer el ID del título de default.xex.',
        "Impossibile leggere l'ID del titolo da default.xex."),
    "Couldn't find the ReXGlue SDK {version} for Windows on GitHub.": (
        'ReXGlue SDK {version} für Windows wurde auf GitHub nicht gefunden.',
        'Impossible de trouver le SDK ReXGlue {version} pour Windows sur GitHub.',
        'No se encontró el SDK de ReXGlue {version} para Windows en GitHub.',
        "Impossibile trovare l'SDK ReXGlue {version} per Windows su GitHub."),
    'A build step failed. Click "Open log" for details.\n\nLast output:\n{output}': (
        'Ein Build-Schritt ist fehlgeschlagen. Klicke auf "Log öffnen" für Details.\n\nLetzte Ausgabe:\n{output}',
        'Une étape de compilation a échoué. Cliquez sur « Ouvrir le journal » pour les détails.\n\nDernière sortie :\n{output}',
        'Falló un paso de la compilación. Haz clic en "Abrir registro" para ver los detalles.\n\nÚltima salida:\n{output}',
        'Un passaggio della compilazione non è riuscito. Fai clic su "Apri il log" per i dettagli.\n\nUltimo output:\n{output}'),
    'Not enough free space. The install needs about {needed} GB, and the chosen drive has {free} GB free.': (
        'Nicht genug freier Speicher. Die Installation braucht etwa {needed} GB, auf dem gewählten Laufwerk sind {free} GB frei.',
        "Espace libre insuffisant. L'installation nécessite environ {needed} Go, et le lecteur choisi a {free} Go libres.",
        'No hay suficiente espacio libre. La instalación necesita unos {needed} GB y la unidad elegida tiene {free} GB libres.',
        "Spazio libero insufficiente. L'installazione richiede circa {needed} GB e l'unità scelta ha {free} GB liberi."),
    "Some game files couldn't be extracted from the disc image:\n{files}\nThe image may be incomplete or damaged.": (
        'Einige Spieldateien konnten nicht aus dem Disc-Abbild entpackt werden:\n{files}\nDas Abbild ist eventuell unvollständig oder beschädigt.',
        "Certains fichiers du jeu n'ont pas pu être extraits de l'image disque :\n{files}\nL'image est peut-être incomplète ou endommagée.",
        'No se pudieron extraer algunos archivos del juego de la imagen de disco:\n{files}\nLa imagen puede estar incompleta o dañada.',
        "Alcuni file di gioco non sono stati estratti dall'immagine disco:\n{files}\nL'immagine potrebbe essere incompleta o danneggiata."),
    'This disc image has no default.xex. Is it an Xbox 360 game disc?': (
        'Dieses Disc-Abbild enthält keine default.xex. Ist es eine Xbox-360-Spiel-Disc?',
        "Cette image disque ne contient pas default.xex. S'agit-il d'un disque de jeu Xbox 360 ?",
        'Esta imagen de disco no tiene default.xex. ¿Es un disco de juego de Xbox 360?',
        'Questa immagine disco non contiene default.xex. È un disco di gioco Xbox 360?'),
    'This disc image is a different game (title ID {id}).\nThis installer needs The Bourne Conspiracy (title ID 565507D4).': (
        'Dieses Disc-Abbild ist ein anderes Spiel (Titel-ID {id}).\nDieser Installer braucht The Bourne Conspiracy (Titel-ID 565507D4).',
        'Cette image disque est un autre jeu (ID du titre {id}).\nCet installateur nécessite The Bourne Conspiracy (ID du titre 565507D4).',
        'Esta imagen de disco es de otro juego (ID del título {id}).\nEste instalador necesita The Bourne Conspiracy (ID del título 565507D4).',
        'Questa immagine disco è di un altro gioco (ID titolo {id}).\nQuesto installer richiede The Bourne Conspiracy (ID titolo 565507D4).'),
    'The C++ build tools (Visual Studio Build Tools with Clang) aren\'t installed.\nTick "Allow required components to be downloaded and installed" and try again.': (
        'Die C++-Build-Tools (Visual Studio Build Tools mit Clang) sind nicht installiert.\nSetze den Haken bei "Herunterladen und Installieren benötigter Komponenten erlauben" und versuche es erneut.',
        "Les outils de compilation C++ (Visual Studio Build Tools avec Clang) ne sont pas installés.\nCochez « Autoriser le téléchargement et l'installation des composants nécessaires » et réessayez.",
        'Las herramientas de compilación de C++ (Visual Studio Build Tools con Clang) no están instaladas.\nMarca "Permitir descargar e instalar los componentes necesarios" y vuelve a intentarlo.',
        'Gli strumenti di compilazione C++ (Visual Studio Build Tools con Clang) non sono installati.\nSeleziona "Consenti il download e l\'installazione dei componenti necessari" e riprova.'),
    'Installing Visual Studio Build Tools failed or was cancelled (code {code}).': (
        'Die Installation der Visual Studio Build Tools ist fehlgeschlagen oder wurde abgebrochen (Code {code}).',
        "L'installation de Visual Studio Build Tools a échoué ou a été annulée (code {code}).",
        'La instalación de Visual Studio Build Tools falló o se canceló (código {code}).',
        "L'installazione di Visual Studio Build Tools non è riuscita o è stata annullata (codice {code})."),
    "Build Tools finished installing but couldn't be found. Restart your PC and run the installer again.": (
        'Die Build Tools wurden installiert, aber nicht gefunden. Starte deinen PC neu und führe den Installer erneut aus.',
        "Build Tools s'est installé mais reste introuvable. Redémarrez votre PC et relancez l'installateur.",
        'Build Tools se instaló pero no se encuentra. Reinicia el PC y vuelve a ejecutar el instalador.',
        "Build Tools è stato installato ma non viene trovato. Riavvia il PC ed esegui di nuovo l'installer."),
    "The bundled ReXGlue SDK doesn't have the expected layout.": (
        'Das mitgelieferte ReXGlue SDK hat nicht den erwarteten Aufbau.',
        "Le SDK ReXGlue fourni n'a pas la structure attendue.",
        'El SDK de ReXGlue incluido no tiene la estructura esperada.',
        "L'SDK ReXGlue incluso non ha la struttura prevista."),
    'The ReXGlue SDK needs to be downloaded.\nTick "Allow required components to be downloaded and installed" and try again.': (
        'Das ReXGlue SDK muss heruntergeladen werden.\nSetze den Haken bei "Herunterladen und Installieren benötigter Komponenten erlauben" und versuche es erneut.',
        "Le SDK ReXGlue doit être téléchargé.\nCochez « Autoriser le téléchargement et l'installation des composants nécessaires » et réessayez.",
        'Hay que descargar el SDK de ReXGlue.\nMarca "Permitir descargar e instalar los componentes necesarios" y vuelve a intentarlo.',
        'L\'SDK ReXGlue deve essere scaricato.\nSeleziona "Consenti il download e l\'installazione dei componenti necessari" e riprova.'),
    "The downloaded ReXGlue SDK doesn't have the expected layout.": (
        'Das heruntergeladene ReXGlue SDK hat nicht den erwarteten Aufbau.',
        "Le SDK ReXGlue téléchargé n'a pas la structure attendue.",
        'El SDK de ReXGlue descargado no tiene la estructura esperada.',
        "L'SDK ReXGlue scaricato non ha la struttura prevista."),
    'Installer is missing its project files (payload). Re-download the installer.': (
        'Dem Installer fehlen seine Projektdateien (Payload). Lade den Installer erneut herunter.',
        "Il manque à l'installateur ses fichiers de projet (payload). Retéléchargez l'installateur.",
        'Al instalador le faltan sus archivos de proyecto (payload). Vuelve a descargar el instalador.',
        "Mancano i file di progetto dell'installer (payload). Scarica di nuovo l'installer."),
    'The ReXGlue SDK is missing bin\\rexglue.exe.': (
        'Dem ReXGlue SDK fehlt bin\\rexglue.exe.',
        'Le SDK ReXGlue ne contient pas bin\\rexglue.exe.',
        'Al SDK de ReXGlue le falta bin\\rexglue.exe.',
        "Nell'SDK ReXGlue manca bin\\rexglue.exe."),
    'Code generation finished but produced no sources. Click "Open log" for details.': (
        'Die Codegenerierung ist fertig, hat aber keine Quellen erzeugt. Klicke auf "Log öffnen" für Details.',
        "La génération de code est terminée mais n'a produit aucune source. Cliquez sur « Ouvrir le journal » pour les détails.",
        'La generación de código terminó pero no produjo fuentes. Haz clic en "Abrir registro" para ver los detalles.',
        'La generazione del codice è terminata ma non ha prodotto sorgenti. Fai clic su "Apri il log" per i dettagli.'),
    'The build finished but tbc.exe wasn\'t produced. Click "Open log" for details.': (
        'Der Build ist fertig, aber tbc.exe wurde nicht erzeugt. Klicke auf "Log öffnen" für Details.',
        "La compilation est terminée mais tbc.exe n'a pas été produit. Cliquez sur « Ouvrir le journal » pour les détails.",
        'La compilación terminó pero no se generó tbc.exe. Haz clic en "Abrir registro" para ver los detalles.',
        'La compilazione è terminata ma tbc.exe non è stato prodotto. Fai clic su "Apri il log" per i dettagli.'),
    'Something unexpected went wrong: {error}\nClick "Open log" for details.': (
        'Etwas Unerwartetes ist schiefgelaufen: {error}\nKlicke auf "Log öffnen" für Details.',
        "Une erreur inattendue s'est produite : {error}\nCliquez sur « Ouvrir le journal » pour les détails.",
        'Algo inesperado salió mal: {error}\nHaz clic en "Abrir registro" para ver los detalles.',
        'Si è verificato un errore imprevisto: {error}\nFai clic su "Apri il log" per i dettagli.'),
    'Launcher language': (
        'Launcher-Sprache',
        'Langue du lanceur',
        'Idioma del lanzador',
        'Lingua del launcher'),
    'Same as game': (
        'Wie das Spiel',
        'Comme le jeu',
        'Igual que el juego',
        'Come il gioco'),
    'Translated by AI, not yet checked by native speakers.': (
        'Von KI übersetzt, noch nicht von Muttersprachlern geprüft.',
        'Traduit par IA, pas encore vérifié par des locuteurs natifs.',
        'Traducido por IA, aún no revisado por hablantes nativos.',
        "Tradotto dall'IA, non ancora verificato da madrelingua."),
    'Game language': (
        'Spielsprache',
        'Langue du jeu',
        'Idioma del juego',
        'Lingua del gioco'),
    'Aim assist': (
        'Zielhilfe',
        'Aide à la visée',
        'Asistencia de apuntado',
        'Mira assistita'),
    "Smoothing: how much of the game's camera easing stays with mouse look (lower is more responsive). Aiming sensitivity applies over the shoulder and when shooting from cover. Aim assist: the game's sticky aim, made for a controller; off by default with keyboard and mouse (for a controller used alongside too).": (
        'Glättung: wie viel der Kameraverzögerung des Spiels bei Maussteuerung bleibt (weniger reagiert direkter). Die Zielempfindlichkeit gilt beim Zielen über die Schulter und beim Schießen aus der Deckung. Zielhilfe: das klebrige Zielen des Spiels, für Controller gemacht; mit Tastatur und Maus standardmäßig aus (auch für einen zusätzlich genutzten Controller).',
        "Lissage : la part de l'amortissement de caméra du jeu conservée avec la souris (moins = plus réactif). La sensibilité de visée s'applique en visée par-dessus l'épaule et en tirant depuis un abri. Aide à la visée : la visée collante du jeu, conçue pour une manette ; désactivée par défaut avec clavier et souris (y compris pour une manette utilisée en même temps).",
        'Suavizado: cuánto del suavizado de cámara del juego se mantiene con el ratón (menos es más directo). La sensibilidad al apuntar se aplica al apuntar sobre el hombro y al disparar desde cobertura. Asistencia de apuntado: el apuntado pegajoso del juego, pensado para mando; desactivada por defecto con teclado y ratón (también para un mando usado a la vez).',
        "Smussamento: quanta parte dell'ammorbidimento della telecamera del gioco resta con il mouse (meno è più reattivo). La sensibilità di mira vale mirando sopra la spalla e sparando dalla copertura. Mira assistita: la mira 'appiccicosa' del gioco, pensata per il controller; disattivata di default con tastiera e mouse (anche per un controller usato insieme)."),
    "Above 60 is experimental: some scripted scenes can stall. For smoother motion, keep 60 and turn on your graphics driver's frame generation (NVIDIA Smooth Motion, AMD Fluid Motion Frames); see the README.": (
        'Über 60 ist experimentell: Manche geskripteten Szenen können hängen bleiben. Für flüssigere Bewegung bleib bei 60 und schalte die Frame-Generierung deines Grafiktreibers ein (NVIDIA Smooth Motion, AMD Fluid Motion Frames); siehe README.',
        "Au-delà de 60, c'est expérimental : certaines scènes scriptées peuvent se bloquer. Pour un mouvement plus fluide, restez à 60 et activez la génération d'images de votre pilote graphique (NVIDIA Smooth Motion, AMD Fluid Motion Frames) ; voir le README.",
        'Por encima de 60 es experimental: algunas escenas programadas pueden atascarse. Para un movimiento más fluido, deja 60 y activa la generación de fotogramas de tu controlador gráfico (NVIDIA Smooth Motion, AMD Fluid Motion Frames); consulta el README.',
        'Oltre 60 è sperimentale: alcune scene scriptate possono bloccarsi. Per un movimento più fluido, resta a 60 e attiva la generazione di fotogrammi del driver grafico (NVIDIA Smooth Motion, AMD Fluid Motion Frames); vedi il README.'),
    'config unchanged': (
        'Konfiguration unverändert',
        'configuration inchangée',
        'configuración sin cambios',
        'configurazione invariata'),
    'Takedown (when the adrenaline meter has a tier filled)': (
        'Takedown (wenn eine Stufe der Adrenalinanzeige gefüllt ist)',
        "Neutralisation (quand un niveau de la jauge d'adrénaline est rempli)",
        'Derribo (cuando un nivel del medidor de adrenalina está lleno)',
        "Atterramento (quando un livello dell'indicatore di adrenalina è pieno)"),
    "The installer reads your ISO and builds the game on this PC. If this PC doesn't have Microsoft's C++ build tools yet, it downloads and installs them first (Visual Studio Build Tools, several GB; Windows asks for administrator permission), so the first install can take a while.": (
        "Der Installer liest deine ISO und erstellt das Spiel auf diesem PC. Fehlen auf diesem PC noch Microsofts C++-Build-Tools, lädt er sie zuerst herunter und installiert sie (Visual Studio Build Tools, mehrere GB; Windows fragt nach Administratorrechten), daher kann die erste Installation eine Weile dauern.",
        "L'installateur lit votre ISO et compile le jeu sur ce PC. Si ce PC n'a pas encore les outils de compilation C++ de Microsoft, il les télécharge et les installe d'abord (Visual Studio Build Tools, plusieurs Go ; Windows demande l'autorisation d'administrateur), la première installation peut donc prendre un moment.",
        "El instalador lee tu ISO y compila el juego en este PC. Si este PC aún no tiene las herramientas de compilación de C++ de Microsoft, primero las descarga e instala (Visual Studio Build Tools, varios GB; Windows pide permiso de administrador), así que la primera instalación puede tardar un rato.",
        "L'installer legge la tua ISO e compila il gioco su questo PC. Se questo PC non ha ancora gli strumenti di compilazione C++ di Microsoft, prima li scarica e li installa (Visual Studio Build Tools, diversi GB; Windows chiede l'autorizzazione di amministratore), quindi la prima installazione può richiedere un po' di tempo."),
    'CMake wasn\'t found. Open the Visual Studio Installer, click Modify on your Visual Studio, tick "C++ CMake tools for Windows" and install, then try again.': (
        'CMake wurde nicht gefunden. Öffne den Visual Studio Installer, klicke bei deinem Visual Studio auf "Ändern", setze den Haken bei "C++-CMake-Tools für Windows", installiere und versuche es dann erneut.',
        'CMake est introuvable. Ouvrez Visual Studio Installer, cliquez sur Modifier pour votre Visual Studio, cochez « Outils CMake C++ pour Windows », installez, puis réessayez.',
        'No se encontró CMake. Abre el Instalador de Visual Studio, haz clic en Modificar en tu Visual Studio, marca "Herramientas de CMake de C++ para Windows", instala y vuelve a intentarlo.',
        'CMake non è stato trovato. Apri il Visual Studio Installer, fai clic su Modifica per il tuo Visual Studio, seleziona "Strumenti CMake C++ per Windows", installa e riprova.'),
    'Texture filtering': (
        'Texturfilterung',
        'Filtrage des textures',
        'Filtrado de texturas',
        'Filtro texture'),
    "Game's own": (
        'Wie im Spiel',
        'Celui du jeu',
        'El del juego',
        'Quello del gioco'),
    'Anisotropic 4x': (
        'Anisotrop 4x',
        'Anisotrope 4x',
        'Anisotrópico 4x',
        'Anisotropico 4x'),
    'Anisotropic 8x': (
        'Anisotrop 8x',
        'Anisotrope 8x',
        'Anisotrópico 8x',
        'Anisotropico 8x'),
    'Anisotropic 16x': (
        'Anisotrop 16x',
        'Anisotrope 16x',
        'Anisotrópico 16x',
        'Anisotropico 16x'),
    "Texture filtering is for the native renderer: it keeps floors, roads and walls sharp at an angle. The HUD and text keep the game's own filtering.": (
        'Die Texturfilterung gilt für den nativen Renderer: Sie hält Böden, Straßen und Wände auch im schrägen Blickwinkel scharf. HUD und Text behalten die Filterung des Spiels.',
        "Le filtrage des textures s'applique au moteur de rendu natif : il garde les sols, les routes et les murs nets vus de biais. Le HUD et le texte gardent le filtrage du jeu.",
        'El filtrado de texturas es para el renderizador nativo: mantiene nítidos los suelos, las carreteras y las paredes vistos en ángulo. El HUD y el texto conservan el filtrado del juego.',
        "Il filtro texture vale per il renderer nativo: mantiene nitidi pavimenti, strade e muri visti di sbieco. L'HUD e il testo mantengono il filtro del gioco."),
    'Second render thread': (
        'Zweiter Render-Thread',
        'Second thread de rendu',
        'Segundo hilo de renderizado',
        'Secondo thread di rendering'),
    'Faster in busy scenes. Turn it off if the picture flickers or objects go missing.': (
        'Schneller in aufwendigen Szenen. Schalte es aus, wenn das Bild flackert oder Objekte fehlen.',
        "Plus rapide dans les scènes chargées. Désactivez-le si l'image scintille ou si des objets disparaissent.",
        'Más rápido en escenas exigentes. Desactívalo si la imagen parpadea o faltan objetos.',
        "Più veloce nelle scene impegnative. Disattivalo se l'immagine sfarfalla o mancano oggetti."),
    'Adding the missing C++ parts to your Visual Studio (this can take 10-30 minutes)...': (
        'Die fehlenden C++-Teile werden zu deinem Visual Studio hinzugefügt (das kann 10–30 Minuten dauern)...',
        'Ajout des éléments C++ manquants à votre Visual Studio (cela peut prendre 10 à 30 minutes)...',
        'Añadiendo los componentes de C++ que faltan a tu Visual Studio (puede tardar entre 10 y 30 minutos)...',
        'Aggiunta delle parti C++ mancanti al tuo Visual Studio (può richiedere 10-30 minuti)...'),
    'Input device': (
        'Eingabegerät',
        "Périphérique d'entrée",
        'Dispositivo de entrada',
        'Dispositivo di input'),
    'Auto': (
        'Auto',
        'Auto',
        'Auto',
        'Auto'),
    'Xbox controller': (
        'Xbox-Controller',
        'Manette Xbox',
        'Mando de Xbox',
        'Controller Xbox'),
    'PlayStation controller': (
        'PlayStation-Controller',
        'Manette PlayStation',
        'Mando de PlayStation',
        'Controller PlayStation'),
    'Controller': (
        'Controller',
        'Manette',
        'Mando',
        'Controller'),
    'Auto plays with a controller, with Xbox or PlayStation buttons to match the one connected.': (
        'Auto spielt mit einem Controller, mit Xbox- oder PlayStation-Tasten passend zum angeschlossenen.',
        "Auto joue avec une manette, avec les boutons Xbox ou PlayStation de la manette branchée.",
        'Auto juega con un mando, con botones de Xbox o PlayStation según el mando conectado.',
        'Auto gioca con un controller, con i tasti Xbox o PlayStation del controller collegato.'),
    'Audio': (
        'Audio',
        'Audio',
        'Audio',
        'Audio'),
    'Audio buffer': (
        'Audiopuffer',
        'Tampon audio',
        'Búfer de audio',
        'Buffer audio'),
    'Normal': (
        'Normal',
        'Normal',
        'Normal',
        'Normale'),
    'Large': (
        'Groß',
        'Grand',
        'Grande',
        'Grande'),
    'Largest': (
        'Sehr groß',
        'Très grand',
        'Muy grande',
        'Molto grande'),
    'Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. Each step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).': (
        'Erhöhen, wenn der Ton knackt oder aussetzt: Das Spiel hat dann mehr Zeit, seinen Ton vorzubereiten. Jede Stufe verzögert den Ton etwas (Normal etwa 40 ms, Groß 85 ms, Sehr groß 170 ms).',
        "À augmenter si le son grésille ou se coupe : le jeu a plus de temps pour préparer son son. Chaque cran ajoute un léger retard (Normal environ 40 ms, Grand 85 ms, Très grand 170 ms).",
        'Súbelo si el sonido chisporrotea o se corta: el juego tiene más tiempo para preparar su sonido. Cada paso añade un pequeño retraso (Normal unos 40 ms, Grande 85 ms, Muy grande 170 ms).',
        "Aumentalo se l'audio gracchia o si interrompe: il gioco ha più tempo per preparare l'audio. Ogni livello aggiunge un leggero ritardo (Normale circa 40 ms, Grande 85 ms, Molto grande 170 ms)."),
    'Render threads': (
        'Render-Threads',
        'Threads de rendu',
        'Hilos de renderizado',
        'Thread di rendering'),
    '1 (original)': (
        '1 (Standard)',
        '1 (standard)',
        '1 (estándar)',
        '1 (standard)'),
    '2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on a third thread, for fewer hitches when areas load. Go back to 1 if the picture flickers or objects go missing.': (
        '2 zeichnet die Befehle in einem zweiten Thread auf: schneller in vollen Szenen. 3 kopiert zusätzlich Texturen in einem dritten Thread, für weniger Ruckler beim Laden von Bereichen. Zurück auf 1, wenn das Bild flackert oder Objekte fehlen.',
        "2 enregistre le rendu sur un deuxième thread : plus rapide dans les scènes chargées. 3 copie aussi les textures sur un troisième thread, pour moins d'à-coups au chargement des zones. Revenez à 1 si l'image scintille ou si des objets disparaissent.",
        '2 graba el dibujado en un segundo hilo: más rápido en escenas cargadas. 3 también copia las texturas en un tercer hilo, para menos tirones al cargar zonas. Vuelve a 1 si la imagen parpadea o faltan objetos.',
        '2 registra il disegno su un secondo thread: più veloce nelle scene affollate. 3 copia anche le texture su un terzo thread, per meno scatti quando si caricano le zone. Torna a 1 se l\'immagine sfarfalla o mancano oggetti.'),
    "2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on a third thread, for fewer hitches when areas load. 4 also copies the game's changing data on a fourth. Auto picks {n} on this PC. Go back to 1 if the picture flickers or objects go missing.": (
        '2 zeichnet die Befehle in einem zweiten Thread auf: schneller in vollen Szenen. 3 kopiert zusätzlich Texturen in einem dritten Thread, für weniger Ruckler beim Laden von Bereichen. 4 kopiert außerdem die sich ändernden Daten des Spiels in einem vierten. Auto wählt auf diesem PC {n}. Zurück auf 1, wenn das Bild flackert oder Objekte fehlen.',
        "2 enregistre le rendu sur un deuxième thread : plus rapide dans les scènes chargées. 3 copie aussi les textures sur un troisième thread, pour moins d'à-coups au chargement des zones. 4 copie en plus les données changeantes du jeu sur un quatrième. Auto choisit {n} sur ce PC. Revenez à 1 si l'image scintille ou si des objets disparaissent.",
        '2 graba el dibujado en un segundo hilo: más rápido en escenas cargadas. 3 también copia las texturas en un tercer hilo, para menos tirones al cargar zonas. 4 copia además los datos cambiantes del juego en un cuarto. Automático elige {n} en este PC. Vuelve a 1 si la imagen parpadea o faltan objetos.',
        "2 registra il disegno su un secondo thread: più veloce nelle scene affollate. 3 copia anche le texture su un terzo thread, per meno scatti quando si caricano le zone. 4 copia inoltre i dati che cambiano del gioco su un quarto. Automatico sceglie {n} su questo PC. Torna a 1 se l'immagine sfarfalla o mancano oggetti."),
    '30 is the original. The game runs at normal speed at any rate, but some scripted moments may misbehave above 30. 90 and 120 are experimental: busy scenes can drop below them. Multiplayer has its own frame rate, on the Multiplayer tab.': (
        '30 ist der Standardwert. Das Spiel läuft bei jeder Bildrate in normaler Geschwindigkeit, aber manche geskripteten Momente können über 30 Probleme machen. 90 und 120 sind experimentell: Volle Szenen können darunter fallen. Der Mehrspielermodus hat seine eigene Bildrate, im Tab Mehrspieler.',
        "30 est la valeur standard. Le jeu tourne à vitesse normale à toutes les cadences, mais certains moments scriptés peuvent mal se comporter au-delà de 30. 90 et 120 sont expérimentaux : les scènes chargées peuvent descendre en dessous. Le multijoueur a sa propre fréquence d'images, dans l'onglet Multijoueur.",
        '30 es el valor estándar. El juego va a velocidad normal a cualquier tasa, pero algunos momentos guionizados pueden fallar por encima de 30. 90 y 120 son experimentales: las escenas cargadas pueden bajar de ahí. El multijugador tiene su propia tasa de fotogramas, en la pestaña Multijugador.',
        '30 è il valore standard. Il gioco va a velocità normale a qualsiasi frequenza, ma alcuni momenti scriptati possono comportarsi male sopra 30. 90 e 120 sono sperimentali: le scene affollate possono scendere sotto. Il multigiocatore ha la sua frequenza dei fotogrammi, nella scheda Multigiocatore.'),
    'Controller map': (
        'Controller-Belegung',
        'Commandes de la manette',
        'Controles del mando',
        'Comandi del controller'),
    'Keyboard and mouse map': (
        'Tastatur- und Mausbelegung',
        'Commandes clavier et souris',
        'Controles de teclado y ratón',
        'Comandi tastiera e mouse'),
    "100 is the PC game's default speed.": (
        '100 ist die Standardgeschwindigkeit des PC-Spiels.',
        '100 est la vitesse par défaut du jeu PC.',
        '100 es la velocidad predeterminada del juego de PC.',
        '100 è la velocità predefinita del gioco PC.'),
    'Look': (
        'Umsehen',
        'Regarder',
        'Mirar',
        'Guardarsi intorno'),
    'Aim': (
        'Zielen',
        'Viser',
        'Apuntar',
        'Mirare'),
    'Throw grenade': (
        'Granate werfen',
        'Lancer une grenade',
        'Lanzar granada',
        'Lanciare granata'),
    'Switch weapon': (
        'Waffe wechseln',
        "Changer d'arme",
        'Cambiar de arma',
        'Cambiare arma'),
    'Take cover': (
        'In Deckung gehen',
        'Se mettre à couvert',
        'Cubrirse',
        'Mettersi al riparo'),
    'Crouch / stand': (
        'Ducken / aufstehen',
        "S'accroupir / se lever",
        'Agacharse / levantarse',
        'Accovacciarsi / alzarsi'),
    'Reload / use': (
        'Nachladen / benutzen',
        'Recharger / utiliser',
        'Recargar / usar',
        'Ricaricare / usare'),
    'Use': (
        'Benutzen',
        'Utiliser',
        'Usar',
        'Usare'),
    'Jump / climb': (
        'Springen / klettern',
        'Sauter / escalader',
        'Saltar / trepar',
        'Saltare / arrampicarsi'),
    'Walk': (
        'Gehen',
        'Marcher',
        'Caminar',
        'Camminare'),
    'Take down': (
        'Ausschalten',
        'Neutraliser',
        'Derribar',
        'Abbattere'),
    'Take down (then W A S D)': (
        'Ausschalten (dann W A S D)',
        'Neutraliser (puis W A S D)',
        'Derribar (luego W A S D)',
        'Abbattere (poi W A S D)'),
    'Fire mode': (
        'Feuermodus',
        'Mode de tir',
        'Modo de disparo',
        'Modalità di fuoco'),
    'Silencer': (
        'Schalldämpfer',
        'Silencieux',
        'Silenciador',
        'Silenziatore'),
    'Grenade type': (
        'Granatentyp',
        'Type de grenade',
        'Tipo de granada',
        'Tipo di granata'),
    'Phone': (
        'Telefon',
        'Téléphone',
        'Teléfono',
        'Telefono'),
    'Pause / back': (
        'Pause / zurück',
        'Pause / retour',
        'Pausa / atrás',
        'Pausa / indietro'),
    'Left stick': (
        'Linker Stick',
        'Stick gauche',
        'Stick izquierdo',
        'Levetta sinistra'),
    'Right stick': (
        'Rechter Stick',
        'Stick droit',
        'Stick derecho',
        'Levetta destra'),
    'Left stick click': (
        'Linken Stick drücken',
        'Clic stick gauche',
        'Pulsar stick izquierdo',
        'Pressione levetta sinistra'),
    'Right stick click': (
        'Rechten Stick drücken',
        'Clic stick droit',
        'Pulsar stick derecho',
        'Pressione levetta destra'),
    'D-pad up': (
        'Steuerkreuz oben',
        'Croix haut',
        'Cruceta arriba',
        'Croce direzionale su'),
    'D-pad down': (
        'Steuerkreuz unten',
        'Croix bas',
        'Cruceta abajo',
        'Croce direzionale giù'),
    'D-pad left / right': (
        'Steuerkreuz links / rechts',
        'Croix gauche / droite',
        'Cruceta izquierda / derecha',
        'Croce direzionale sinistra / destra'),
    'Touch pad': (
        'Touchpad',
        'Pavé tactile',
        'Panel táctil',
        'Touch pad'),
    'Left click': (
        'Linksklick',
        'Clic gauche',
        'Clic izquierdo',
        'Clic sinistro'),
    'Right click': (
        'Rechtsklick',
        'Clic droit',
        'Clic derecho',
        'Clic destro'),
    'Cross': (
        'Kreuz',
        'Croix',
        'Cruz',
        'Croce'),
    'Circle': (
        'Kreis',
        'Rond',
        'Círculo',
        'Cerchio'),
    'Square': (
        'Quadrat',
        'Carré',
        'Cuadrado',
        'Quadrato'),
    'Triangle': (
        'Dreieck',
        'Triangle',
        'Triángulo',
        'Triangolo'),
    'Move / Takedowns / Lockpicking': (
        'Bewegen / Ausschalten / Schlossknacken',
        'Se déplacer / Neutralisations / Crochetage',
        'Moverse / Derribos / Forzar cerraduras',
        'Muoversi / Abbattimenti / Scasso'),
    'Balancing': (
        'Balancieren',
        'Équilibre',
        'Mantener el equilibrio',
        'Equilibrio'),
    'Multiplayer': (
        'Mehrspieler',
        'Multijoueur',
        'Multijugador',
        'Multigiocatore'),
    'Gamertag': (
        'Gamertag',
        'Gamertag',
        'Gamertag',
        'Gamertag'),
    'Your name in System Link games: letters, digits and spaces, up to 15 characters. Every player in a game needs a different one.': (
        'Dein Name in System-Link-Spielen: Buchstaben, Ziffern und Leerzeichen, bis zu 15 Zeichen. Jeder Spieler in einem Spiel braucht einen anderen.',
        'Votre nom dans les parties en System Link : lettres, chiffres et espaces, 15 caractères au plus. Chaque joueur d\'une partie doit avoir un nom différent.',
        'Tu nombre en las partidas de System Link: letras, números y espacios, hasta 15 caracteres. Cada jugador de una partida necesita uno distinto.',
        'Il tuo nome nelle partite in System Link: lettere, cifre e spazi, fino a 15 caratteri. Ogni giocatore di una partita deve averne uno diverso.'),
    'Play multiplayer': (
        'Mehrspieler spielen',
        'Jouer en multijoueur',
        'Jugar multijugador',
        'Gioca in multigiocatore'),
    'System Link over your local network. Display and controller settings are shared with single player.': (
        'System Link über dein lokales Netzwerk. Anzeige- und Controller-Einstellungen gelten auch für den Einzelspieler.',
        'System Link sur votre réseau local. Les réglages d\'affichage et de manette sont communs avec le mode solo.',
        'System Link por tu red local. Los ajustes de pantalla y de mando son los mismos que en un jugador.',
        'System Link sulla tua rete locale. Le impostazioni di schermo e controller sono le stesse del giocatore singolo.'),
    "Multiplayer (qosmp.exe) isn't in this install yet.": (
        'Der Mehrspieler (qosmp.exe) ist in dieser Installation noch nicht enthalten.',
        'Le multijoueur (qosmp.exe) n\'est pas encore dans cette installation.',
        'El multijugador (qosmp.exe) aún no está en esta instalación.',
        'Il multigiocatore (qosmp.exe) non è ancora in questa installazione.'),
    'XUID': (
        'XUID',
        'XUID',
        'XUID',
        'XUID'),
    "Your profile's ID, made for this install. The game tells players apart by it.": (
        'Die ID deines Profils, für diese Installation erstellt. Das Spiel unterscheidet Spieler daran.',
        "L'identifiant de votre profil, créé pour cette installation. Le jeu distingue les joueurs grâce à lui.",
        'El identificador de tu perfil, creado para esta instalación. El juego distingue a los jugadores por él.',
        "L'ID del tuo profilo, creato per questa installazione. Il gioco distingue i giocatori in base a esso."),
    'Recompiling the multiplayer code...': (
        'Kompiliere den Mehrspieler-Code neu...',
        'Recompilation du code multijoueur...',
        'Recompilando el código multijugador...',
        'Ricompilazione del codice multigiocatore...'),
    'Building multiplayer... {percent}%': (
        'Erstelle den Mehrspieler... {percent} %',
        'Compilation du multijoueur... {percent} %',
        'Compilando el multijugador... {percent} %',
        'Compilazione del multigiocatore... {percent}%'),
    'Play SP': (
        'Einzelspieler',
        'Solo',
        'Un jugador',
        'Giocatore singolo'),
    'Play MP': (
        'Mehrspieler',
        'Multijoueur',
        'Multijugador',
        'Multigiocatore'),
    'Settings are saved with Save settings, or when you press Play SP or Play MP.': (
        'Einstellungen werden mit „Einstellungen speichern“ gespeichert oder wenn du „Einzelspieler“ oder „Mehrspieler“ drückst.',
        'Les réglages sont enregistrés avec Enregistrer les réglages, ou quand vous appuyez sur Solo ou Multijoueur.',
        'La configuración se guarda con Guardar configuración, o al pulsar Un jugador o Multijugador.',
        'Le impostazioni si salvano con Salva impostazioni, o premendo Giocatore singolo o Multigiocatore.'),
    'System Link over your local network: start it with Play MP. Display and controller settings are shared with single player.': (
        'System Link über dein lokales Netzwerk: starte es mit „Mehrspieler“. Anzeige- und Controller-Einstellungen gelten auch für den Einzelspieler.',
        'System Link sur votre réseau local : lancez-le avec Multijoueur. Les réglages d\'affichage et de manette sont communs avec le mode solo.',
        'System Link por tu red local: inícialo con Multijugador. Los ajustes de pantalla y de mando son los mismos que en un jugador.',
        'System Link sulla tua rete locale: avvialo con Multigiocatore. Le impostazioni di schermo e controller sono le stesse del giocatore singolo.'),
    "Multiplayer (qosmp.exe) isn't in this install yet. Reinstall the game (Game Setup) to build it.": (
        'Der Mehrspieler (qosmp.exe) ist in dieser Installation noch nicht enthalten. Installiere das Spiel neu (Spieleinrichtung), um ihn zu erstellen.',
        'Le multijoueur (qosmp.exe) n\'est pas encore dans cette installation. Réinstallez le jeu (Configuration du jeu) pour le construire.',
        'El multijugador (qosmp.exe) aún no está en esta instalación. Reinstala el juego (Configuración del juego) para crearlo.',
        'Il multigiocatore (qosmp.exe) non è ancora in questa installazione. Reinstalla il gioco (Configurazione del gioco) per crearlo.'),
    'SP shader cache': (
        'Shader-Cache (Einzelspieler)',
        'Cache des shaders (solo)',
        'Caché de sombreadores (un jugador)',
        'Cache degli shader (giocatore singolo)'),
    'MP shader cache': (
        'Shader-Cache (Mehrspieler)',
        'Cache des shaders (multijoueur)',
        'Caché de sombreadores (multijugador)',
        'Cache degli shader (multigiocatore)'),
    'Multiplayer keeps its own, built the same way at its first start.': (
        'Der Mehrspieler hat einen eigenen, der beim ersten Start genauso erstellt wird.',
        'Le multijoueur a le sien, construit de la même façon à son premier lancement.',
        'El multijugador tiene la suya, creada igual en su primer inicio.',
        'Il multigiocatore ha la sua, creata allo stesso modo al primo avvio.'),
    "Start multiplayer from MULTIPLAYER on the game's main menu; leaving it returns to single player. System Link over your local network. Display and controller settings are shared with single player.": (
        'Starte den Mehrspieler über MEHRSPIELER im Hauptmenü des Spiels; beim Verlassen kehrst du zum Einzelspieler zurück. System Link über dein lokales Netzwerk. Anzeige- und Controller-Einstellungen gelten auch für den Einzelspieler.',
        "Lancez le multijoueur avec MULTIJOUEUR dans le menu principal du jeu ; en le quittant, vous revenez au mode solo. System Link sur votre réseau local. Les réglages d'affichage et de manette sont communs avec le mode solo.",
        'Inicia el multijugador con MULTIJUGADOR en el menú principal del juego; al salir vuelves a un jugador. System Link por tu red local. Los ajustes de pantalla y de mando son los mismos que en un jugador.',
        'Avvia il multigiocatore da MULTIGIOCATORE nel menu principale del gioco; uscendo torni al giocatore singolo. System Link sulla tua rete locale. Le impostazioni di schermo e controller sono le stesse del giocatore singolo.'),
    'Downloadable content': (
        'Zusatzinhalte', 'Contenu téléchargeable', 'Contenido descargable', 'Contenuti scaricabili'),
    'No folder chosen': (
        'Kein Ordner gewählt', 'Aucun dossier choisi', 'Ninguna carpeta elegida', 'Nessuna cartella scelta'),
    'Choose folder...': (
        'Ordner wählen...', 'Choisir un dossier...', 'Elegir carpeta...', 'Scegli cartella...'),
    'Clear': ('Leeren', 'Effacer', 'Borrar', 'Cancella'),
    'Choose the folder with your DLC': (
        'Wähle den Ordner mit deinen Zusatzinhalten', 'Choisissez le dossier de votre contenu téléchargeable',
        'Elige la carpeta con tu contenido descargable', 'Scegli la cartella con i tuoi contenuti scaricabili'),
    "The folder with your DLC packages (the map pack's file, as copied from an Xbox 360 drive, or a whole Content folder). Multiplayer installs new ones when it starts (the first time takes a few seconds) and lists the maps with the others. Everyone in a game needs the same DLC to play its maps. Remove takes a pack out the next time multiplayer starts (your file in the folder is kept); Add back installs it again.": (
        'Der Ordner mit deinen Zusatzinhalten (die Datei des Kartenpakets, wie von einer Xbox-360-Festplatte kopiert, oder ein ganzer Content-Ordner). Der Mehrspieler installiert neue beim Start (beim ersten Mal dauert das einige Sekunden) und zeigt die Karten mit den anderen an. Alle Spieler einer Partie brauchen dieselben Zusatzinhalte, um ihre Karten zu spielen. Entfernen nimmt ein Paket beim nächsten Start des Mehrspielers heraus (deine Datei im Ordner bleibt); Wieder hinzufügen installiert es erneut.',
        "Le dossier de vos contenus téléchargeables (le fichier du pack de cartes, copié depuis un disque Xbox 360, ou tout un dossier Content). Le multijoueur installe les nouveaux à son lancement (quelques secondes la première fois) et affiche les cartes avec les autres. Tous les joueurs d'une partie ont besoin des mêmes contenus pour jouer sur leurs cartes. Retirer enlève un pack au prochain lancement du multijoueur (votre fichier dans le dossier est conservé) ; Rajouter le réinstalle.",
        'La carpeta con tus paquetes descargables (el archivo del paquete de mapas, copiado de un disco de Xbox 360, o una carpeta Content entera). El multijugador instala los nuevos al iniciarse (la primera vez tarda unos segundos) y muestra los mapas con los demás. Todos los jugadores de una partida necesitan el mismo contenido para jugar sus mapas. Quitar retira un paquete la próxima vez que se inicie el multijugador (tu archivo en la carpeta se conserva); Volver a añadir lo instala de nuevo.',
        "La cartella con i tuoi contenuti scaricabili (il file del pacchetto mappe, copiato da un disco Xbox 360, o un'intera cartella Content). Il multigiocatore installa quelli nuovi all'avvio (la prima volta richiede qualche secondo) e mostra le mappe insieme alle altre. Tutti i giocatori di una partita devono avere gli stessi contenuti per giocare le loro mappe. Rimuovi toglie un pacchetto al prossimo avvio del multigiocatore (il tuo file nella cartella resta); Aggiungi di nuovo lo reinstalla."),
    'No DLC found in this folder': (
        'Keine Zusatzinhalte in diesem Ordner gefunden', 'Aucun contenu téléchargeable dans ce dossier',
        'No hay contenido descargable en esta carpeta', 'Nessun contenuto scaricabile in questa cartella'),
    'Skip intro': ('Intro überspringen', "Passer l'intro", 'Saltar la intro', "Salta l'intro"),
    'Skips the Activision, Treyarch and MGM logo videos at start-up. The legal screen stays.': (
        'Überspringt beim Start die Logo-Videos von Activision, Treyarch und MGM. Der Rechtshinweis bleibt.',
        "Passe les vidéos des logos Activision, Treyarch et MGM au démarrage. L'écran des mentions légales reste.",
        'Omite los vídeos de los logotipos de Activision, Treyarch y MGM al iniciar. La pantalla legal se mantiene.',
        "Salta i video dei loghi Activision, Treyarch e MGM all'avvio. La schermata legale resta."),
    'Target Follow': ('Ziel folgen', 'Suivi de cible', 'Seguir objetivo', 'Segui bersaglio'),
    'Target Stick': ('Ziel haften', 'Cible collante', 'Fijar objetivo', 'Aggancio bersaglio'),
    'Target Snap': ('Ziel einrasten', 'Accroche de cible', 'Ajuste al objetivo', 'Scatto sul bersaglio'),
    "Follow: the view follows a target while you move. Stick: aiming slows down over an enemy. Snap: aiming down the sights turns to a nearby enemy. These set the game's own Options switches.": (
        'Folgen: die Ansicht folgt einem Ziel, während du dich bewegst. Haften: das Zielen wird über einem Gegner langsamer. Einrasten: beim Zielen über Kimme und Korn dreht sich die Ansicht zu einem nahen Gegner. Diese stellen die Schalter in den Optionen des Spiels ein.',
        "Suivi : la vue suit une cible pendant vos déplacements. Collante : la visée ralentit sur un ennemi. Accroche : viser avec la mire tourne la vue vers un ennemi proche. Ces réglages remplacent ceux des options du jeu.",
        'Seguir: la vista sigue a un objetivo mientras te mueves. Fijar: el apuntado se ralentiza sobre un enemigo. Ajuste: apuntar con la mira gira la vista hacia un enemigo cercano. Estos ajustan las opciones del propio juego.',
        "Segui: la visuale segue un bersaglio mentre ti muovi. Aggancio: la mira rallenta sopra un nemico. Scatto: mirare con il mirino gira la visuale verso un nemico vicino. Queste impostano le opzioni del gioco."),
    "Aiming down the sights turns to a nearby enemy. Target Follow and Target Stick work on the controller's stick, so they're off with a mouse.": (
        'Beim Zielen über Kimme und Korn dreht sich die Ansicht zu einem nahen Gegner. Ziel folgen und Ziel haften wirken auf den Stick des Controllers und sind mit der Maus aus.',
        "Viser avec la mire tourne la vue vers un ennemi proche. Le suivi et la cible collante agissent sur le stick de la manette : ils sont désactivés à la souris.",
        'Apuntar con la mira gira la vista hacia un enemigo cercano. Seguir y Fijar objetivo actúan sobre el stick del mando, así que con ratón están desactivados.',
        "Mirare con il mirino gira la visuale verso un nemico vicino. Segui e Aggancio bersaglio agiscono sulla levetta del controller, quindi con il mouse sono disattivati."),
    'Remove': ('Entfernen', 'Retirer', 'Quitar', 'Rimuovi'),
    'Add back': ('Wieder hinzufügen', 'Rajouter', 'Volver a añadir', 'Aggiungi di nuovo'),
    '{name} (removed)': ('{name} (entfernt)', '{name} (retiré)', '{name} (quitado)', '{name} (rimosso)'),
    'Found: {names}': ('Gefunden: {names}', 'Trouvé : {names}', 'Encontrado: {names}', 'Trovato: {names}'),
    'Black bars in in-game cutscenes': (
        'Schwarze Balken in Zwischensequenzen im Spiel', 'Bandes noires dans les cinématiques en jeu',
        'Franjas negras en las escenas del juego', 'Bande nere nelle scene di gioco'),
    'Off: in-game cutscenes stay full screen. Video cutscenes keep their own bars.': (
        'Aus: Zwischensequenzen im Spiel bleiben im Vollbild. Video-Zwischensequenzen behalten ihre eigenen Balken.',
        'Désactivé : les cinématiques en jeu restent en plein écran. Les cinématiques vidéo gardent leurs bandes.',
        'Desactivado: las escenas del juego siguen a pantalla completa. Los vídeos conservan sus propias franjas.',
        'Disattivato: le scene di gioco restano a schermo intero. I video mantengono le proprie bande.'),
    'Enabled': ('Aktiviert', 'Activé', 'Activado', 'Attivato'),
    'Disabled': ('Deaktiviert', 'Désactivé', 'Desactivado', 'Disattivato'),
    'Detail distance': ('Detailentfernung', 'Distance des détails', 'Distancia de detalle', 'Distanza dei dettagli'),
    'Original': ('Standard', 'Standard', 'Estándar', 'Standard'),
    'Far (2x)': ('Weit (2x)', 'Loin (2x)', 'Lejos (2x)', 'Lontano (2x)'),
    'Very far (4x)': ('Sehr weit (4x)', 'Très loin (4x)', 'Muy lejos (4x)', 'Molto lontano (4x)'),
    'Maximum (always detailed)': ('Maximum (immer detailliert)', 'Maximum (toujours détaillé)',
                                  'Máximo (siempre detallado)', 'Massimo (sempre dettagliato)'),
    'How far away people, plants and objects keep their full detail, so less pops in. Further costs frame rate in big, busy areas; Max the most.': (
        'Wie weit entfernt Personen, Pflanzen und Objekte ihre volle Detailstufe behalten, damit weniger auftaucht. '
        'Weiter kostet Bildrate in großen, belebten Bereichen; Max am meisten.',
        'Jusqu\'à quelle distance personnages, plantes et objets gardent tous leurs détails, pour moins d\'apparitions. '
        'Plus loin coûte des images par seconde dans les grandes zones chargées ; Max le plus.',
        'Hasta qué distancia personas, plantas y objetos mantienen todo su detalle, para que aparezcan menos de golpe. '
        'Más lejos cuesta fotogramas en zonas grandes y concurridas; Máximo, el que más.',
        'Fino a che distanza persone, piante e oggetti mantengono tutti i dettagli, così compaiono meno di colpo. '
        'Più lontano costa frame rate nelle aree grandi e affollate; Massimo più di tutti.'),
    'Sun shadow range': ('Reichweite der Sonnenschatten', 'Portée des ombres du soleil', 'Alcance de las sombras del sol',
                         'Portata delle ombre del sole'),
    'Longer (2x)': ('Weiter (2x)', 'Plus loin (2x)', 'Más lejos (2x)', 'Più lontano (2x)'),
    'Longest (4x)': ('Am weitesten (4x)', 'Le plus loin (4x)', 'Lo más lejos (4x)', 'Il più lontano (4x)'),
    'How far from you outdoor shadows are drawn. Further makes them softer unless the render resolution is raised: 2x looks as sharp as the original with 1440p; 4x stays a little softer even with 2160p.': (
        'Wie weit entfernt Schatten im Freien gezeichnet werden. Weiter macht sie weicher, außer die Renderauflösung wird erhöht: 2x sieht mit 1440p so scharf aus wie der Standard; 4x bleibt selbst mit 2160p etwas weicher.',
        "Jusqu'à quelle distance les ombres extérieures sont dessinées. Plus loin les rend plus douces, sauf si la résolution de rendu est augmentée : 2x est aussi net que le standard en 1440p ; 4x reste un peu plus doux même en 2160p.",
        'Hasta qué distancia se dibujan las sombras en exteriores. Más lejos las suaviza, salvo que se suba la resolución de renderizado: 2x se ve tan nítido como el estándar con 1440p; 4x sigue algo más suave incluso con 2160p.',
        "Fino a che distanza vengono disegnate le ombre all'aperto. Più lontano le rende più morbide, a meno che la risoluzione di rendering non venga alzata: 2x è nitido come lo standard con 1440p; 4x resta un po' più morbido anche con 2160p."),
    'Install location': ('Installationsort', "Emplacement d'installation", 'Ubicación de la instalación',
                         'Percorso di installazione'),
    'If the game crashes or misbehaves: the logs show what happened, and a crash report gathers them into one file to send with a bug report.': (
        'Wenn das Spiel abstürzt oder Fehler macht: Die Protokolle zeigen, was passiert ist, und ein Absturzbericht '
        'fasst sie in einer Datei zusammen, die du einer Fehlermeldung beilegen kannst.',
        "Si le jeu plante ou se comporte mal : les journaux montrent ce qui s'est passé, et un rapport de plantage "
        'les rassemble dans un seul fichier à joindre à un signalement de bug.',
        'Si el juego se cuelga o falla: los registros muestran qué pasó, y un informe de fallo los reúne en un solo '
        'archivo para enviar con un informe de error.',
        'Se il gioco si blocca o non funziona bene: i log mostrano cosa è successo, e un rapporto di crash li riunisce '
        'in un unico file da allegare a una segnalazione di bug.'),
    'DLC folder': ('DLC-Ordner', 'Dossier des DLC', 'Carpeta de DLC', 'Cartella DLC'),
    # Multiplayer: host addresses (27 Nov).
    'Host addresses (optional)': ('Host-Adressen (optional)', "Adresses d'hôte (facultatif)",
                                  'Direcciones del anfitrión (opcional)', "Indirizzi dell'host (facoltativo)"),
    'Only for System Link over a VPN that drops LAN broadcasts (such as Tailscale) or a network that blocks them (guest Wi-Fi, client isolation): the host\'s IP address, or several separated by commas, so the game appears in your list. Not needed on one PC, a normal home network or ZeroTier.': (
        'Nur für System Link über ein VPN, das LAN-Broadcasts verwirft (etwa Tailscale), oder ein Netz, das sie '
        'blockiert (Gast-WLAN, Client-Isolierung): die IP-Adresse des Hosts, oder mehrere durch Kommas getrennt, damit '
        'das Spiel in deiner Liste erscheint. Nicht nötig auf einem PC, in einem normalen Heimnetz oder mit ZeroTier.',
        "Uniquement pour System Link via un VPN qui bloque les diffusions LAN (comme Tailscale) ou un réseau qui les "
        "bloque (Wi-Fi invité, isolation des clients) : l'adresse IP de l'hôte, ou plusieurs séparées par des "
        "virgules, pour que la partie apparaisse dans ta liste. Inutile sur un seul PC, un réseau domestique "
        'normal ou ZeroTier.',
        'Solo para System Link a través de una VPN que descarta las difusiones LAN (como Tailscale) o una red que las '
        'bloquea (Wi-Fi de invitados, aislamiento de clientes): la dirección IP del anfitrión, o varias separadas por '
        'comas, para que la partida aparezca en tu lista. No hace falta en un solo PC, una red doméstica normal ni '
        'con ZeroTier.',
        "Solo per System Link tramite una VPN che scarta i broadcast LAN (come Tailscale) o una rete che li blocca "
        "(Wi-Fi ospiti, isolamento dei client): l'indirizzo IP dell'host, o più indirizzi separati da virgole, così "
        'la partita compare nella tua lista. Non serve su un solo PC, in una normale rete domestica o con ZeroTier.'),
    # Credits tab (27 Nov).
    'Credits': ('Mitwirkende', 'Crédits', 'Créditos', 'Riconoscimenti'),
    'Website': ('Website', 'Site web', 'Sitio web', 'Sito web'),
    'Launcher': ('Launcher', 'Lanceur', 'Lanzador', 'Launcher'),
    'The recompiler and runtime that turn the Xbox 360 game into a PC program, built from the Xenia emulator.': (
        'Der Recompiler und die Laufzeitumgebung, die das Xbox-360-Spiel zu einem PC-Programm machen, entstanden aus '
        'dem Xenia-Emulator.',
        "Le recompilateur et l'environnement d'exécution qui font du jeu Xbox 360 un programme PC, issus de "
        "l'émulateur Xenia.",
        'El recompilador y el entorno de ejecución que convierten el juego de Xbox 360 en un programa de PC, '
        'derivados del emulador Xenia.',
        "Il ricompilatore e il runtime che trasformano il gioco Xbox 360 in un programma per PC, derivati "
        "dall'emulatore Xenia."),
    'The native Vulkan renderer and SDK performance patches. BSD 3-Clause licence.': (
        'Der native Vulkan-Renderer und Leistungs-Patches für das SDK. BSD-3-Clause-Lizenz.',
        'Le moteur de rendu Vulkan natif et des correctifs de performances du SDK. Licence BSD 3-Clause.',
        'El renderizador Vulkan nativo y parches de rendimiento del SDK. Licencia BSD 3-Clause.',
        'Il renderer Vulkan nativo e patch di prestazioni per lo SDK. Licenza BSD 3-Clause.'),
    "The Xbox 360 emulator the SDK's runtime comes from. Xenia Canary's game patch notes (by Sowa_95) pointed to the frame limiter.": (
        'Der Xbox-360-Emulator, aus dem die Laufzeitumgebung des SDK stammt. Die Spiel-Patch-Notizen von Xenia '
        'Canary (von Sowa_95) führten zum Bildratenbegrenzer.',
        "L'émulateur Xbox 360 dont vient l'environnement d'exécution du SDK. Les notes de correctifs de Xenia "
        'Canary (par Sowa_95) ont mené au limiteur d\'images.',
        'El emulador de Xbox 360 del que procede el entorno de ejecución del SDK. Las notas de parches de Xenia '
        'Canary (de Sowa_95) señalaron el limitador de fotogramas.',
        "L'emulatore Xbox 360 da cui deriva il runtime dello SDK. Le note delle patch di Xenia Canary (di Sowa_95) "
        'hanno indicato il limitatore di frame.'),
    'FSR 1 upscaling and CAS sharpening.': (
        'FSR-1-Hochskalierung und CAS-Schärfung.',
        'Mise à l\'échelle FSR 1 et netteté CAS.',
        'Escalado FSR 1 y nitidez CAS.',
        'Upscaling FSR 1 e nitidezza CAS.'),
    "Decompression for the game's files. MIT licence.": (
        'Dekomprimierung für die Spieldateien. MIT-Lizenz.',
        'Décompression des fichiers du jeu. Licence MIT.',
        'Descompresión de los archivos del juego. Licencia MIT.',
        'Decompressione dei file del gioco. Licenza MIT.'),
    "Adapted from this author's Eat Lead and The Bourne Conspiracy ports.": (
        'Übernommen aus den Portierungen Eat Lead und The Bourne Conspiracy desselben Autors.',
        'Adapté des portages Eat Lead et The Bourne Conspiracy du même auteur.',
        'Adaptado de los ports Eat Lead y The Bourne Conspiracy del mismo autor.',
        'Adattato dai port Eat Lead e The Bourne Conspiracy dello stesso autore.'),
    '007: Quantum of Solace is a trademark of its owners. This project is not affiliated with or endorsed by Activision, Treyarch, MGM, Danjaq or Microsoft.': (
        '007: Ein Quantum Trost ist eine Marke ihrer Inhaber. Dieses Projekt steht in keiner Verbindung zu '
        'Activision, Treyarch, MGM, Danjaq oder Microsoft und wird von ihnen nicht unterstützt.',
        "007 : Quantum of Solace est une marque de ses propriétaires. Ce projet n'est ni affilié à Activision, "
        'Treyarch, MGM, Danjaq ou Microsoft, ni approuvé par eux.',
        '007: Quantum of Solace es una marca de sus propietarios. Este proyecto no está afiliado a Activision, '
        'Treyarch, MGM, Danjaq ni Microsoft, ni cuenta con su respaldo.',
        '007: Quantum of Solace è un marchio dei rispettivi proprietari. Questo progetto non è affiliato né '
        'approvato da Activision, Treyarch, MGM, Danjaq o Microsoft.'),
    # Toggle button group labels (27 Nov).
    'Detailed': ('Detailliert', 'Détaillé', 'Detallado', 'Dettagliato'),
    'Bilinear': ('Bilinear', 'Bilinéaire', 'Bilineal', 'Bilineare'),
    'Max': ('Max', 'Max', 'Máx.', 'Max'),
    'Bots': ('Bots', 'Bots', 'Bots', 'Bot'),
    'Fixed number': ('Feste Anzahl', 'Nombre fixe', 'Número fijo', 'Numero fisso'),
    'Fill the match': ('Partie auffüllen', 'Compléter la partie', 'Completar la partida', 'Riempi la partita'),
    'Number of bots': ('Anzahl der Bots', 'Nombre de bots', 'Número de bots', 'Numero di bot'),
    'Computer players in the matches you host.': (
        'Computerspieler in den Partien, die du hostest.',
        "Des joueurs contrôlés par l'ordinateur dans vos parties.",
        'Jugadores controlados por el ordenador en tus partidas.',
        'Giocatori controllati dal computer nelle tue partite.'),
    'Choose teams': ('Teams festlegen', 'Choisir les équipes', 'Elegir equipos', 'Scegli le squadre'),
    'Fixed number: always as many bots as you choose. Fill the match: always 12 players, and a bot leaves when another '
    'player joins. Choose teams: so many bots on your team and so many against you. They play on every map and in every '
    'mode. Not in Xbox LIVE matches.': (
        'Feste Anzahl: immer so viele Bots, wie du wählst. Partie auffüllen: immer 12 Spieler, und ein Bot geht, wenn ein '
        'anderer Spieler beitritt. Teams festlegen: so viele Bots in deinem Team und so viele gegen dich. Sie spielen auf '
        'jeder Karte und in jedem Modus. Nicht in Xbox-LIVE-Partien.',
        "Nombre fixe : toujours autant de bots que choisi. Compléter la partie : toujours 12 joueurs, et un bot part quand un "
        'autre joueur arrive. Choisir les équipes : tant de bots dans votre équipe et tant contre vous. Ils jouent sur toutes '
        'les cartes et dans tous les modes. Pas dans les parties Xbox LIVE.',
        'Número fijo: siempre tantos bots como elijas. Completar la partida: siempre 12 jugadores, y un bot se va cuando '
        'entra otro jugador. Elegir equipos: tantos bots en tu equipo y tantos contra ti. Juegan en todos los mapas y modos. '
        'No en partidas de Xbox LIVE.',
        'Numero fisso: sempre tanti bot quanti ne scegli. Riempi la partita: sempre 12 giocatori, e un bot esce quando entra '
        'un altro giocatore. Scegli le squadre: tanti bot nella tua squadra e tanti contro di te. Giocano su ogni mappa e in '
        'ogni modalità. Non nelle partite Xbox LIVE.'),
    'Bots on your team': ('Bots in deinem Team', 'Bots dans votre équipe', 'Bots en tu equipo', 'Bot nella tua squadra'),
    'They play on your side.': ('Sie spielen auf deiner Seite.', 'Ils jouent de votre côté.', 'Juegan de tu lado.',
                                'Giocano dalla tua parte.'),
    'For Team Deathmatch, capturing points and Bond Evasion. In the other modes, the game makes the teams.': (
        'Für Team-Deathmatch, das Einnehmen von Punkten und Bond Evasion. In den anderen Modi stellt das Spiel die Teams '
        'zusammen.',
        "Pour le match à mort par équipe, la capture de points et Bond Evasion. Dans les autres modes, c'est le jeu qui forme "
        'les équipes.',
        'Para el duelo por equipos, la captura de puntos y Bond Evasion. En los demás modos, el juego forma los equipos.',
        'Per il deathmatch a squadre, la conquista dei punti e Bond Evasion. Nelle altre modalità è il gioco a formare le '
        'squadre.'),
    'Bots against you': ('Bots gegen dich', 'Bots contre vous', 'Bots contra ti', 'Bot contro di te'),
    'A match holds 12 players with you.': (
        'Eine Partie fasst mit dir 12 Spieler.', 'Une partie accueille 12 joueurs, vous compris.',
        'En una partida caben 12 jugadores contigo.', 'Una partita ospita 12 giocatori, te compreso.'),
    "Fewer join if there isn't room for all of them: a match holds 12 players, and one is you.": (
        'Es kommen weniger, wenn nicht für alle Platz ist: In eine Partie passen 12 Spieler, und einer davon bist du.',
        "Il en vient moins s'il n'y a pas de place pour tous : une partie accueille 12 joueurs, et vous en êtes un.",
        'Entran menos si no hay sitio para todos: en una partida caben 12 jugadores y uno eres tú.',
        "Ne entrano meno se non c'è posto per tutti: una partita ospita 12 giocatori e uno sei tu."),
    'One more joins if the teams would be uneven.': (
        'Einer mehr, wenn die Teams sonst ungleich wären.',
        'Un de plus si les équipes sont inégales.',
        'Uno más si los equipos quedan desiguales.',
        'Uno in più se le squadre sono dispari.'),
    "A match holds 12 players. If it's full, a bot makes room for a player who joins.": (
        'In eine Partie passen 12 Spieler. Ist sie voll, macht ein Bot Platz, wenn ein Spieler beitritt.',
        "Une partie accueille 12 joueurs. Si elle est pleine, un bot laisse sa place au joueur qui arrive.",
        'En una partida caben 12 jugadores. Si está llena, un bot deja sitio al jugador que entra.',
        'Una partita ospita 12 giocatori. Se è piena, un bot fa posto a chi entra.'),
    'Bot difficulty': ('Schwierigkeit der Bots', 'Difficulté des bots', 'Dificultad de los bots',
                       'Difficoltà dei bot'),
    'How well they aim and how fast they react.': (
        'Wie gut sie zielen und wie schnell sie reagieren.',
        'Leur précision et leur vitesse de réaction.',
        'Su puntería y su velocidad de reacción.',
        'Quanto mirano bene e quanto reagiscono in fretta.'),
    'Mixed gives each bot a skill of its own. Adapts to you: the bots against you get better as you win fights and ease off '
    'as you lose them. The bots have the same health, weapons and ammunition as you at every difficulty.': (
        'Gemischt gibt jedem Bot ein eigenes Können. Passt sich an: Die Bots gegen dich werden besser, wenn du Kämpfe gewinnst, '
        'und lassen nach, wenn du sie verlierst. Auf jeder Stufe haben die Bots dieselbe Gesundheit, dieselben Waffen und '
        'dieselbe Munition wie du.',
        "Mixte donne à chaque bot son propre niveau. S'adapte à vous : les bots adverses progressent quand vous gagnez des "
        'combats et se calment quand vous en perdez. Quelle que soit la difficulté, les bots ont la même santé, les mêmes '
        'armes et les mêmes munitions que vous.',
        'Mixta da a cada bot su propio nivel. Se adapta a ti: los bots rivales mejoran cuando ganas combates y aflojan cuando '
        'los pierdes. En todas las dificultades, los bots tienen la misma salud, las mismas armas y la misma munición que tú.',
        'Mista dà a ogni bot una sua abilità. Si adatta a te: i bot avversari migliorano quando vinci gli scontri e si calmano '
        'quando li perdi. A ogni difficoltà i bot hanno la stessa salute, le stesse armi e le stesse munizioni che hai tu.'),
    'Adapts to you': ('Passt sich an', "S'adapte à vous", 'Se adapta a ti', 'Si adatta a te'),
    'Same': ('Gleich', 'Identique', 'Igual', 'Uguale'),
    "Your team's difficulty": ('Schwierigkeit deines Teams', 'Difficulté de votre équipe', 'Dificultad de tu equipo',
                               'Difficoltà della tua squadra'),
    'How good the bots on your team are.': (
        'Wie gut die Bots in deinem Team sind.', 'Le niveau des bots de votre équipe.',
        'El nivel de los bots de tu equipo.', 'Il livello dei bot della tua squadra.'),
    'Same: like the bots against you, or Normal when those adapt to you. Only in modes with teams.': (
        'Gleich: wie die Bots gegen dich, oder Normal, wenn die sich dir anpassen. Nur in Modi mit Teams.',
        "Identique : comme les bots adverses, ou Normal quand ceux-ci s'adaptent à vous. Seulement dans les modes en équipe.",
        'Igual: como los bots rivales, o Normal cuando estos se adaptan a ti. Solo en los modos por equipos.',
        'Uguale: come i bot avversari, o Normale quando questi si adattano a te. Solo nelle modalità a squadre.'),
    'Easy': ('Leicht', 'Facile', 'Fácil', 'Facile'),
    'Hard': ('Schwer', 'Difficile', 'Difícil', 'Difficile'),
    'Mixed': ('Gemischt', 'Mixte', 'Mixta', 'Mista'),
    'Hit markers': ('Treffermarkierungen', 'Marqueurs de touche', 'Marcadores de impacto', 'Indicatori di colpo'),
    'The mark at the crosshair when a shot hits an enemy. In multiplayer its sound still plays.': (
        'Die Markierung am Fadenkreuz, wenn ein Schuss einen Gegner trifft. Im Mehrspieler bleibt der Ton.',
        'La marque au réticule quand un tir touche un ennemi. En multijoueur, son bruit reste.',
        'La marca en la mira cuando un disparo alcanza a un enemigo. En multijugador su sonido se mantiene.',
        'Il segno sul mirino quando un colpo va a segno. In multigiocatore il suono resta.'),
    'The blur on distant or close things in cutscenes and when aiming. Off: everything stays sharp.': (
        'Die Unschärfe ferner oder naher Dinge in Zwischensequenzen und beim Zielen. Aus: alles bleibt scharf.',
        'Le flou des objets lointains ou proches dans les cinématiques et en visant. Désactivé : tout reste net.',
        'El desenfoque de lo lejano o cercano en las escenas y al apuntar. Desactivado: todo se ve nítido.',
        'La sfocatura degli oggetti lontani o vicini nelle scene e mirando. Disattivata: tutto resta nitido.'),
    'On': (
        'An',
        'Activé',
        'Activado',
        'Attivato'),
    'Original: the game blurs the view during takedowns. Off: never. On: always.': (
        'Standard: Das Spiel verwischt das Bild bei Takedowns. Aus: nie. An: immer.',
        'Standard : le jeu floute la vue pendant les éliminations. Désactivé : jamais. Activé : toujours.',
        'Estándar: el juego desenfoca la vista en los derribos. Desactivado: nunca. Activado: siempre.',
        'Standard: il gioco sfoca la visuale durante le eliminazioni. Disattivato: mai. Attivato: sempre.'),
    'Damage blur': (
        'Schadensunschärfe',
        'Flou de dégâts',
        'Desenfoque por daño',
        'Sfocatura da danno'),
    'The blur over the screen when Bond is hurt. Single player only.': (
        'Die Unschärfe über dem Bild, wenn Bond verletzt ist. Nur im Einzelspielermodus.',
        "Le flou sur l'écran quand Bond est blessé. Solo uniquement.",
        'El desenfoque de la pantalla cuando Bond está herido. Solo en un jugador.',
        "La sfocatura sullo schermo quando Bond è ferito. Solo giocatore singolo."),
    'The glow around lights and bright surfaces. Off: no glow; light rays stay.': (
        'Das Leuchten um Lichter und helle Flächen. Aus: kein Leuchten; Lichtstrahlen bleiben.',
        'La lueur autour des lumières et des surfaces claires. Désactivé : pas de lueur ; les rayons de lumière restent.',
        'El resplandor alrededor de luces y superficies brillantes. Desactivado: sin resplandor; los rayos de luz se mantienen.',
        'Il bagliore intorno a luci e superfici chiare. Disattivato: nessun bagliore; i raggi di luce restano.'),
    # Saves: the mission and difficulty from a save's header. Level and difficulty names are the game's own
    # (its Live presence and achievement strings).
    'Mission': (
        'Mission',
        'Mission',
        'Misión',
        'Missione'),
    'Difficulty': (
        'Schwierigkeit',
        'Difficulté',
        'Dificultad',
        'Difficoltà'),
    'Last save: {mission}': (
        'Letzter Spielstand: {mission}',
        'Dernière sauvegarde : {mission}',
        'Última partida guardada: {mission}',
        'Ultimo salvataggio: {mission}'),
    'New Recruit': (
        'Neuer Rekrut',
        'Recrue',
        'Nuevo recluta',
        'Nuova recluta'),
    'Field Operative': (
        'Feldagent',
        'Agent de terrain',
        'Agente de campo',
        'Agente sul campo'),
    'Agent': (
        'Agent',
        'Agent',
        'Agente',
        'Agente'),
    "White's Estate": (
        'Whites Anwesen',
        'Demeure de White',
        'Finca de White',
        'Tenuta di White'),
    'Siena': (
        'Siena',
        'Sienne',
        'Siena',
        'Siena'),
    'Siena Rooftops': (
        'Dächer von Siena',
        'Toits de Sienne',
        'Tejados de Siena',
        'Tetti di Siena'),
    'Opera House': (
        'Opernhaus',
        'Opéra',
        'Casa de la Ópera',
        "Teatro dell'opera"),
    'Sink Hole': (
        'Senke',
        'Gouffre',
        'Hundimiento',
        'Scavo'),
    'Shanty Town': (
        'Elendsviertel',
        'Bidonville',
        'Poblado chabolista',
        'Baraccopoli'),
    'Construction Site': (
        'Baustelle',
        'Chantier de construction',
        'Obras',
        'Cantiere edile'),
    'Science Center Exterior': (
        'Science Center, außen',
        'Extérieur Musée des Sciences',
        'Exterior del centro de ciencias',
        'Centro scientifico (esterno)'),
    'Science Center Interior': (
        'Science Center, innen',
        'Intérieur Musée des Sciences',
        'Interior del centro de ciencias',
        'Centro scientifico (interno)'),
    'Airport': (
        'Flughafen',
        'Aéroport',
        'Aeropuerto',
        'Aeroporto'),
    'Montenegro Train': (
        'Montenegro-Zug',
        'Train du Monténégro',
        'Tren de Montenegro',
        'Treno - Montenegro'),
    'Casino Royale': (
        'Casino Royale',
        'Casino Royale',
        'Casino Royale',
        'Casino Royale'),
    'Casino Poison': (
        'Casino Poison',
        'Empoisonnement',
        'Casino Poison',
        'Casino Poison'),
    'Barge': (
        'Boot',
        'Barge',
        'Barcaza',
        'Chiatta'),
    'Venice': (
        'Venedig',
        'Venise',
        'Venecia',
        'Venezia'),
    'Eco Hotel': (
        'Eco Hotel',
        'Eco Hotel',
        'Hotel Eco',
        'Eco-albergo'),
    'Haines Estate': (
        'Haines Anwesen',
        'Demeure de Haines',
        'Finca de Haines',
        'Tenuta di Haines'),
    # Multiplayer on its own (29 Nov).
    "Play MP starts multiplayer on its own; leaving it closes the game. MULTIPLAYER on the game's main menu works too: leaving it then returns to single player. System Link over your local network. Display and controller settings are shared with single player, apart from the frame rate.": (
        '„Mehrspieler“ startet den Mehrspielermodus allein; beim Verlassen schließt sich das Spiel. MULTIPLAYER im Hauptmenü des Spiels geht auch: beim Verlassen kehrst du dann zum Einzelspieler zurück. System Link über dein lokales Netzwerk. Anzeige- und Controller-Einstellungen gelten auch für den Einzelspieler, außer der Bildrate.',
        "« Multijoueur » lance le multijoueur seul ; le quitter ferme le jeu. MULTIJOUEUR dans le menu principal du jeu fonctionne aussi : le quitter ramène alors au mode solo. System Link sur votre réseau local. Les réglages d'affichage et de manette sont partagés avec le mode solo, sauf la fréquence d'images.",
        '«Multijugador» inicia el multijugador por sí solo; al salir se cierra el juego. MULTIJUGADOR en el menú principal del juego también funciona: al salir vuelves al modo un jugador. System Link en tu red local. Los ajustes de pantalla y mando se comparten con el modo un jugador, salvo la tasa de fotogramas.',
        '«Multigiocatore» avvia il multigiocatore da solo; uscendo il gioco si chiude. MULTIGIOCATORE nel menu principale del gioco funziona comunque: uscendo si torna al giocatore singolo. System Link sulla rete locale. Le impostazioni di schermo e controller sono condivise con il giocatore singolo, tranne la frequenza dei fotogrammi.'),
    # Strings that had no translation (user, 29 Nov: the shader cache buttons; the rest found by a scan).
    'Clear and rebuild': (
        'Leeren und neu erstellen',
        'Vider et reconstruire',
        'Vaciar y reconstruir',
        'Svuota e ricrea'),
    '65 is the original.': (
        '65 ist der Standardwert.',
        '65 est la valeur standard.',
        '65 es el valor estándar.',
        '65 è il valore standard.'),
    'Already installed? Locate qos.exe...': (
        'Schon installiert? qos.exe suchen...',
        'Déjà installé ? Localiser qos.exe...',
        '¿Ya instalado? Buscar qos.exe...',
        'Già installato? Trova qos.exe...'),
    'Black and white stay as they are.': (
        'Schwarz und Weiß bleiben, wie sie sind.',
        'Le noir et le blanc restent tels quels.',
        'El negro y el blanco no cambian.',
        'Il nero e il bianco restano invariati.'),
    'Controller vibration': (
        'Controller-Vibration',
        'Vibration de la manette',
        'Vibración del mando',
        'Vibrazione del controller'),
    "Couldn't delete {folder}: {error}\nIs the game still running?": (
        '{folder} konnte nicht gelöscht werden: {error}\nLäuft das Spiel noch?',
        'Impossible de supprimer {folder} : {error}\nLe jeu est-il encore lancé ?',
        'No se pudo eliminar {folder}: {error}\n¿Sigue abierto el juego?',
        'Impossibile eliminare {folder}: {error}\nIl gioco è ancora in esecuzione?'),
    'Delete the shader cache? The next start builds it again (a few seconds longer).': (
        'Shader-Cache löschen? Der nächste Start erstellt ihn neu (ein paar Sekunden länger).',
        'Supprimer le cache des shaders ? Le prochain démarrage le reconstruit (quelques secondes de plus).',
        '¿Eliminar la caché de shaders? El próximo inicio la vuelve a crear (unos segundos más).',
        'Eliminare la cache degli shader? Il prossimo avvio la ricrea (qualche secondo in più).'),
    'Game started.': (
        'Spiel gestartet.',
        'Jeu lancé.',
        'Juego iniciado.',
        'Gioco avviato.'),
    'How the picture is scaled to your screen. FSR 1 upscales with sharper edges than bilinear: best with a render resolution below the output (e.g. 1440p on a 4K screen).': (
        'Wie das Bild auf deinen Bildschirm skaliert wird. FSR 1 skaliert mit schärferen Kanten als bilinear: am besten mit einer Renderauflösung unter der Ausgabe (z. B. 1440p auf einem 4K-Bildschirm).',
        "Comment l'image est mise à l'échelle de votre écran. FSR 1 agrandit avec des contours plus nets que le bilinéaire : idéal avec une résolution de rendu inférieure à la sortie (par ex. 1440p sur un écran 4K).",
        'Cómo se escala la imagen a tu pantalla. FSR 1 escala con bordes más nítidos que el bilineal: mejor con una resolución de renderizado inferior a la de salida (p. ej., 1440p en una pantalla 4K).',
        "Come l'immagine viene adattata allo schermo. FSR 1 ingrandisce con bordi più nitidi del bilineare: ideale con una risoluzione di rendering inferiore a quella di uscita (es. 1440p su uno schermo 4K)."),
    'Invert mouse up/down': (
        'Maus oben/unten umkehren',
        'Inverser la souris haut/bas',
        'Invertir ratón arriba/abajo',
        'Inverti mouse su/giù'),
    "Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.": (
        'Hält Böden und Wände auch schräg scharf. HUD und Text behalten die Filterung des Spiels.',
        'Garde les sols et les murs nets vus en biais. Le HUD et le texte gardent le filtrage du jeu.',
        'Mantiene nítidos suelos y paredes en ángulo. El HUD y el texto conservan el filtrado del juego.',
        'Mantiene nitidi pavimenti e pareti visti di sbieco. HUD e testo mantengono il filtro del gioco.'),
    'Locate qos.exe': (
        'qos.exe suchen',
        'Localiser qos.exe',
        'Buscar qos.exe',
        'Trova qos.exe'),
    'On can add a little delay to the controls.': (
        'An kann die Steuerung etwas verzögern.',
        "Activé, peut ajouter un léger délai aux commandes.",
        'Activado puede añadir un pequeño retraso a los controles.',
        'Attivato può aggiungere un leggero ritardo ai comandi.'),
    "On top of the game's own; raise it if the camera or Bond drifts on his own. 0: the game's alone.": (
        'Zusätzlich zu der des Spiels; erhöhen, wenn Kamera oder Bond von selbst driften. 0: nur die des Spiels.',
        'En plus de celle du jeu ; augmentez-la si la caméra ou Bond dérive tout seul. 0 : celle du jeu seule.',
        'Además de la del juego; súbela si la cámara o Bond se desplazan solos. 0: solo la del juego.',
        'In aggiunta a quella del gioco; aumentala se la telecamera o Bond si muovono da soli. 0: solo quella del gioco.'),
    'Save settings': (
        'Einstellungen speichern',
        'Enregistrer les réglages',
        'Guardar ajustes',
        'Salva impostazioni'),
    "Shader cache cleared: it's built again at the next start.": (
        'Shader-Cache geleert: Er wird beim nächsten Start neu erstellt.',
        'Cache des shaders vidé : il sera reconstruit au prochain démarrage.',
        'Caché de shaders vaciada: se vuelve a crear en el próximo inicio.',
        'Cache degli shader svuotata: verrà ricreata al prossimo avvio.'),
    'Original edge smoothing': (
        'Originale Kantenglättung', "Lissage d'origine", 'Suavizado original', 'Smussatura originale'),
    "The game's own, as on the Xbox 360.": (
        'Die des Spiels, wie auf der Xbox 360.', 'Celui du jeu, comme sur Xbox 360.', 'El del juego, como en Xbox 360.', 'Quella del gioco, come su Xbox 360.'),
    'Smooths the edges in the 3D view. Off is faster, most of all at high render resolutions, with slightly rougher edges. Anti-aliasing above can smooth them again for less.': (
        'Glättet die Kanten im 3D-Bild. Aus ist schneller, vor allem bei hohen Renderauflösungen, mit etwas raueren Kanten. Die Kantenglättung darüber kann sie günstiger wieder glätten.',
        "Lisse les contours de la vue 3D. Désactivé, c'est plus rapide, surtout aux résolutions de rendu élevées, avec des contours un peu moins lisses. L'anticrénelage ci-dessus peut les lisser à moindre coût.",
        'Suaviza los bordes de la vista 3D. Desactivado es más rápido, sobre todo con resoluciones de renderizado altas, con bordes algo más marcados. El antialiasing de arriba puede suavizarlos con menos coste.',
        "Smussa i bordi della vista 3D. Disattivata è più veloce, soprattutto alle risoluzioni di rendering alte, con bordi un po' più netti. L'antialiasing qui sopra può smussarli di nuovo a un costo minore."),
    "The game's own is 720p. 480p is for slower graphics, such as built-in ones: faster, but the whole picture is softer, text included.": (
        'Das Spiel selbst nutzt 720p. 480p ist für schwächere Grafikchips, etwa integrierte: schneller, aber das ganze Bild ist weicher, auch der Text.',
        "Le jeu lui-même est en 720p. Le 480p est destiné aux puces graphiques plus lentes, intégrées par exemple : plus rapide, mais toute l'image est plus douce, texte compris.",
        'El juego usa 720p. 480p es para gráficos más lentos, como los integrados: más rápido, pero toda la imagen es más suave, incluido el texto.',
        "Il gioco usa 720p. 480p è per grafiche più lente, come quelle integrate: più veloce, ma tutta l'immagine è più morbida, testo compreso."),
    "The game's own at 21:9 is 540p. 360p is for slower graphics, such as built-in ones: faster, but the whole picture is softer, text included.": (
        'Das Spiel selbst nutzt bei 21:9 540p. 360p ist für schwächere Grafikchips, etwa integrierte: schneller, aber das ganze Bild ist weicher, auch der Text.',
        "En 21:9, le jeu lui-même est en 540p. Le 360p est destiné aux puces graphiques plus lentes, intégrées par exemple : plus rapide, mais toute l'image est plus douce, texte compris.",
        'En 21:9, el juego usa 540p. 360p es para gráficos más lentos, como los integrados: más rápido, pero toda la imagen es más suave, incluido el texto.',
        "In 21:9 il gioco usa 540p. 360p è per grafiche più lente, come quelle integrate: più veloce, ma tutta l'immagine è più morbida, testo compreso."),
    "The game's voices, subtitles and text. The achievement names follow it too.": (
        'Stimmen, Untertitel und Texte des Spiels. Die Erfolgsnamen folgen ihr auch.',
        'Les voix, sous-titres et textes du jeu. Les noms des succès suivent aussi.',
        'Las voces, subtítulos y textos del juego. Los nombres de los logros también.',
        'Voci, sottotitoli e testi del gioco. Anche i nomi degli obiettivi la seguono.'),
    "The native renderer (rexgpu-native) isn't next to qos.exe. Reinstall to rebuild the game.": (
        'Der native Renderer (rexgpu-native) liegt nicht neben qos.exe. Neu installieren, um das Spiel neu zu erstellen.',
        "Le moteur de rendu natif (rexgpu-native) n'est pas à côté de qos.exe. Réinstallez pour reconstruire le jeu.",
        'El renderizador nativo (rexgpu-native) no está junto a qos.exe. Reinstala para reconstruir el juego.',
        'Il renderer nativo (rexgpu-native) non è accanto a qos.exe. Reinstalla per ricreare il gioco.'),
    "The shader cache is already empty: it's built at the next start.": (
        'Der Shader-Cache ist bereits leer: Er wird beim nächsten Start erstellt.',
        'Le cache des shaders est déjà vide : il sera créé au prochain démarrage.',
        'La caché de shaders ya está vacía: se crea en el próximo inicio.',
        'La cache degli shader è già vuota: verrà creata al prossimo avvio.'),
    "The shaders are built from the game's files at the first start, so levels don't pop in on their first visit. Clearing makes the next start build them again (a few seconds longer).": (
        'Die Shader werden beim ersten Start aus den Spieldateien erstellt, damit Level beim ersten Besuch nicht nachladen. Leeren lässt den nächsten Start sie neu erstellen (ein paar Sekunden länger).',
        "Les shaders sont créés à partir des fichiers du jeu au premier démarrage, pour que les niveaux ne s'affichent pas par à-coups à la première visite. Vider oblige le prochain démarrage à les recréer (quelques secondes de plus).",
        'Los shaders se crean a partir de los archivos del juego en el primer inicio, para que los niveles no aparezcan a trozos en la primera visita. Vaciar hace que el próximo inicio los vuelva a crear (unos segundos más).',
        'Gli shader vengono creati dai file del gioco al primo avvio, così i livelli non compaiono a scatti alla prima visita. Svuotare li fa ricreare al prossimo avvio (qualche secondo in più).'),
    'Upscaling': (
        'Hochskalierung',
        "Mise à l'échelle",
        'Escalado',
        'Upscaling'),
    'V-sync': (
        'V-Sync',
        'V-sync',
        'V-sync',
        'V-sync'),
    'The build finished but qos.exe wasn\'t produced. Click "Open log" for details.': (
        'Der Build ist fertig, aber qos.exe wurde nicht erstellt. Klicke auf „Log öffnen“ für Details.',
        "La compilation est terminée mais qos.exe n'a pas été créé. Cliquez sur « Ouvrir le journal » pour les détails.",
        'La compilación terminó pero no se creó qos.exe. Haz clic en «Abrir registro» para ver los detalles.',
        'La compilazione è terminata ma qos.exe non è stato creato. Fai clic su «Apri il log» per i dettagli.'),
    'This disc image is a different game (title ID {id}).\nThis installer needs 007: Quantum of Solace (title ID 415607FF).': (
        'Dieses Disc-Image ist ein anderes Spiel (Titel-ID {id}).\nDieser Installer braucht 007: Ein Quantum Trost (Titel-ID 415607FF).',
        'Cette image disque est un autre jeu (ID de titre {id}).\nCet installateur a besoin de 007 : Quantum of Solace (ID de titre 415607FF).',
        'Esta imagen de disco es otro juego (ID de título {id}).\nEste instalador necesita 007: Quantum of Solace (ID de título 415607FF).',
        'Questa immagine disco è un altro gioco (ID titolo {id}).\nQuesto installer richiede 007: Quantum of Solace (ID titolo 415607FF).'),
    # The Linux installer (29 Nov).
    'CMake {version} or newer': (
        'CMake {version} oder neuer',
        'CMake {version} ou plus récent',
        'CMake {version} o posterior',
        'CMake {version} o successivo'),
    'Clang {version} or newer': (
        'Clang {version} oder neuer',
        'Clang {version} ou plus récent',
        'Clang {version} o posterior',
        'Clang {version} o successivo'),
    'Some build tools are missing: {missing}.\n\nInstall them, for example with:\n{command}\n\nthen click Install again.': (
        'Einige Build-Werkzeuge fehlen: {missing}.\n\nInstalliere sie, zum Beispiel mit:\n{command}\n\nund klicke dann erneut auf Installieren.',
        'Des outils de compilation manquent : {missing}.\n\nInstallez-les, par exemple avec :\n{command}\n\npuis cliquez à nouveau sur Installer.',
        'Faltan algunas herramientas de compilación: {missing}.\n\nInstálalas, por ejemplo con:\n{command}\n\ny vuelve a hacer clic en Instalar.',
        'Mancano alcuni strumenti di compilazione: {missing}.\n\nInstallali, ad esempio con:\n{command}\n\npoi fai di nuovo clic su Installa.'),
    'The ReXGlue SDK is missing bin/rexglue.': (
        'Im ReXGlue-SDK fehlt bin/rexglue.',
        'Il manque bin/rexglue dans le SDK ReXGlue.',
        'Al SDK de ReXGlue le falta bin/rexglue.',
        'Nel SDK ReXGlue manca bin/rexglue.'),
    'The build finished but the game program (qos) wasn\'t produced. Click "Open log" for details.': (
        'Der Build ist fertig, aber das Spielprogramm (qos) wurde nicht erstellt. Klicke auf „Log öffnen“ für Details.',
        "La compilation est terminée mais le programme du jeu (qos) n'a pas été créé. Cliquez sur « Ouvrir le journal » pour les détails.",
        'La compilación terminó pero no se creó el programa del juego (qos). Haz clic en «Abrir registro» para ver los detalles.',
        'La compilazione è terminata ma il programma del gioco (qos) non è stato creato. Fai clic su «Apri il log» per i dettagli.'),
    'The installer reads your ISO and builds the game on this PC. It needs Clang, CMake, Ninja and a few development libraries: if any are missing, it tells you which packages to install.': (
        'Der Installer liest deine ISO und erstellt das Spiel auf diesem PC. Er braucht Clang, CMake, Ninja und einige Entwicklungsbibliotheken: Fehlt etwas, sagt er dir, welche Pakete du installieren musst.',
        "L'installateur lit votre ISO et compile le jeu sur ce PC. Il a besoin de Clang, CMake, Ninja et de quelques bibliothèques de développement : s'il en manque, il vous indique les paquets à installer.",
        'El instalador lee tu ISO y compila el juego en este PC. Necesita Clang, CMake, Ninja y algunas bibliotecas de desarrollo: si falta alguna, te dice qué paquetes instalar.',
        "L'installer legge la tua ISO e compila il gioco su questo PC. Servono Clang, CMake, Ninja e alcune librerie di sviluppo: se ne manca qualcuna, ti dice quali pacchetti installare."),
    'a C++ library with C++23 <format> (libstdc++ 13 or newer: e.g. the g++-13 or libstdc++-13-dev package)': (
        'eine C++-Bibliothek mit C++23-<format> (libstdc++ 13 oder neuer: z. B. das Paket g++-13 oder libstdc++-13-dev)',
        'une bibliothèque C++ avec <format> de C++23 (libstdc++ 13 ou plus récent : par ex. le paquet g++-13 ou libstdc++-13-dev)',
        'una biblioteca de C++ con <format> de C++23 (libstdc++ 13 o posterior: p. ej., el paquete g++-13 o libstdc++-13-dev)',
        'una libreria C++ con <format> di C++23 (libstdc++ 13 o successiva: ad es. il pacchetto g++-13 o libstdc++-13-dev)'),
    'the {module} development files': (
        'die Entwicklungsdateien von {module}',
        'les fichiers de développement de {module}',
        'los archivos de desarrollo de {module}',
        'i file di sviluppo di {module}'),
    # Cheats (30 Nov).
    'Cheats': (
        'Cheats',
        'Codes de triche',
        'Trucos',
        'Trucchi'),
    'No death': (
        'Kein Tod',
        'Pas de mort',
        'Sin muerte',
        'Niente morte'),
    'God mode': (
        'Gottmodus',
        'Mode Dieu',
        'Modo dios',
        'Modalità Dio'),
    'Infinite ammo': (
        'Unendliche Munition',
        'Munitions infinies',
        'Munición infinita',
        'Munizioni infinite'),
    'Enemies ignore you': (
        'Gegner ignorieren dich',
        'Les ennemis vous ignorent',
        'Los enemigos te ignoran',
        'I nemici ti ignorano'),
    "Single player only. While any cheat is on, achievements can't be earned.": (
        'Nur Einzelspieler. Solange ein Cheat an ist, gibt es keine Erfolge.',
        "Solo uniquement. Tant qu'un code est actif, aucun succès ne peut être obtenu.",
        'Solo un jugador. Mientras haya un truco activo, no se pueden conseguir logros.',
        'Solo giocatore singolo. Finché un trucco è attivo, non si possono ottenere obiettivi.'),
    "Bond still takes damage and the screen still shows it, but his health never runs out.": (
        'Bond nimmt weiter Schaden und der Bildschirm zeigt ihn, aber seine Gesundheit geht nie ganz aus.',
        "Bond subit toujours des dégâts et l'écran les montre, mais sa santé ne s'épuise jamais.",
        'Bond sigue recibiendo daño y la pantalla lo muestra, pero su salud nunca se agota.',
        'Bond subisce ancora danni e lo schermo li mostra, ma la sua salute non si esaurisce mai.'),
    "Bond takes no damage at all, from anything.": (
        'Bond nimmt überhaupt keinen Schaden, durch nichts.',
        'Bond ne subit aucun dégât, quelle que soit la source.',
        'Bond no recibe ningún daño, venga de donde venga.',
        'Bond non subisce alcun danno, da nessuna fonte.'),
    "Firing never uses up ammo, so there's no need to pick any up.": (
        'Schießen verbraucht keine Munition, Aufsammeln ist also nicht nötig.',
        "Tirer ne consomme jamais de munitions : inutile d'en ramasser.",
        'Disparar nunca gasta munición, así que no hace falta recoger más.',
        'Sparare non consuma mai munizioni, quindi non serve raccoglierne.'),
    "Enemies don't see or attack Bond. Scripted moments can still make them react.": (
        'Gegner sehen und greifen Bond nicht an. Geskriptete Momente können sie trotzdem reagieren lassen.',
        "Les ennemis ne voient pas Bond et ne l'attaquent pas. Les moments scriptés peuvent quand même les faire réagir.",
        'Los enemigos no ven ni atacan a Bond. Los momentos guionizados aún pueden hacerlos reaccionar.',
        'I nemici non vedono né attaccano Bond. I momenti scriptati possono comunque farli reagire.'),
    'Hotkeys': (
        'Tastenkürzel',
        'Raccourcis',
        'Atajos',
        'Tasti rapidi'),
    'These switches make a hotkey work in game; the hotkey turns the cheat on and off while you play.': (
        'Diese Schalter aktivieren ein Tastenkürzel im Spiel; damit schaltest du den Cheat beim Spielen ein und aus.',
        'Ces interrupteurs activent un raccourci en jeu ; il active et désactive le code pendant la partie.',
        'Estos interruptores activan un atajo en el juego; con él activas y desactivas el truco mientras juegas.',
        'Questi interruttori attivano un tasto rapido in gioco; con esso attivi e disattivi il trucco mentre giochi.'),
    'No-clip': (
        'No-Clip',
        'No-clip',
        'Atravesar paredes',
        'No-clip'),
    'Fly anywhere, through walls and floors. Press F5, or click both sticks together, to turn it on and off.': (
        'Überallhin fliegen, durch Wände und Böden. F5 drücken oder beide Sticks zusammen klicken, um es ein- und auszuschalten.',
        "Volez partout, à travers murs et sols. Appuyez sur F5, ou cliquez les deux sticks ensemble, pour l'activer et le désactiver.",
        'Vuela a cualquier parte, a través de paredes y suelos. Pulsa F5, o haz clic con los dos sticks a la vez, para activarlo y desactivarlo.',
        'Vola ovunque, attraverso muri e pavimenti. Premi F5, o clicca insieme entrambi gli stick, per attivarlo e disattivarlo.'),
    'Slow motion': (
        'Zeitlupe',
        'Ralenti',
        'Cámara lenta',
        'Rallentatore'),
    'Press F6, or right on the D-pad, to slow the game down and back. While this is on, right on the D-pad no longer changes the grenade type (left still does).': (
        'F6 oder rechts auf dem Steuerkreuz drücken, um das Spiel zu verlangsamen und zurück. Solange dies an ist, wechselt rechts auf dem Steuerkreuz nicht mehr die Granatenart (links schon).',
        "Appuyez sur F6, ou à droite sur la croix, pour ralentir le jeu puis revenir. Tant que c'est activé, droite sur la croix ne change plus le type de grenade (gauche, si).",
        'Pulsa F6, o derecha en la cruceta, para ralentizar el juego y volver. Mientras esté activado, derecha en la cruceta ya no cambia el tipo de granada (izquierda sí).',
        'Premi F6, o destra sulla croce direzionale, per rallentare il gioco e tornare. Finché è attivo, destra sulla croce non cambia più il tipo di granata (sinistra sì).'),
    'Slow motion speed': (
        'Zeitlupen-Tempo',
        'Vitesse du ralenti',
        'Velocidad de cámara lenta',
        'Velocità del rallentatore'),
    "Couldn't write the game's settings file, {name} ({error}). Is the game already running?": (
        'Die Einstellungsdatei des Spiels, {name}, konnte nicht geschrieben werden ({error}). Läuft das Spiel bereits?',
        "Impossible d'écrire le fichier de réglages du jeu, {name} ({error}). Le jeu est-il déjà lancé ?",
        'No se pudo escribir el archivo de ajustes del juego, {name} ({error}). ¿Ya está abierto el juego?',
        'Impossibile scrivere il file delle impostazioni del gioco, {name} ({error}). Il gioco è già in esecuzione?'),
    "Kept from the game's settings file: {names}": (
        'Aus der Einstellungsdatei des Spiels übernommen: {names}',
        'Conservé du fichier de réglages du jeu : {names}',
        'Conservado del archivo de ajustes del juego: {names}',
        'Mantenuto dal file delle impostazioni del gioco: {names}'),
    "qos.exe isn't the game this install built: it's {found}, the install is {expected}. It may have been copied from another install. Reinstall to rebuild it.": (
        'qos.exe ist nicht das Spiel, das diese Installation erstellt hat: Es ist {found}, die Installation ist {expected}. Es wurde vielleicht aus einer anderen Installation kopiert. Installiere neu, um es neu zu erstellen.',
        "qos.exe n'est pas le jeu compilé par cette installation : c'est {found}, l'installation est {expected}. Il a peut-être été copié depuis une autre installation. Réinstallez pour le recompiler.",
        'qos.exe no es el juego que compiló esta instalación: es {found} y la instalación es {expected}. Puede que se haya copiado de otra instalación. Reinstala para volver a compilarlo.',
        "qos.exe non è il gioco compilato da questa installazione: è {found}, l'installazione è {expected}. Potrebbe essere stato copiato da un'altra installazione. Reinstalla per ricompilarlo."),
    'an older build': (
        'ein älterer Build',
        'une version plus ancienne',
        'una versión anterior',
        'una versione precedente'),
    "Use the launcher's settings": (
        'Einstellungen des Launchers verwenden',
        'Utiliser les réglages du lanceur',
        'Usar los ajustes del lanzador',
        'Usa le impostazioni del launcher'),
    "Set in qos.toml, which the game uses: {values}. Click this setting to use the launcher's value again.": (
        'In qos.toml gesetzt, das Spiel verwendet: {values}. Klicke auf diese Einstellung, um wieder den Wert des Launchers zu verwenden.',
        'Défini dans qos.toml, que le jeu utilise : {values}. Cliquez sur ce réglage pour utiliser à nouveau la valeur du lanceur.',
        'Definido en qos.toml, que es lo que usa el juego: {values}. Haz clic en este ajuste para volver a usar el valor del lanzador.',
        'Impostato in qos.toml, che il gioco usa: {values}. Fai clic su questa impostazione per usare di nuovo il valore del launcher.'),
    "qos.exe isn't the game this install built, so settings and fixes may not match.\n\nPlay anyway? (Reinstall now to rebuild it.)": (
        'qos.exe ist nicht das Spiel, das diese Installation erstellt hat, daher passen Einstellungen und Korrekturen eventuell nicht.\n\nTrotzdem spielen? (Jetzt neu installieren, um es neu zu erstellen.)',
        "qos.exe n'est pas le jeu compilé par cette installation, les réglages et correctifs peuvent donc ne pas correspondre.\n\nJouer quand même ? (Réinstallez maintenant pour le recompiler.)",
        'qos.exe no es el juego que compiló esta instalación, así que los ajustes y correcciones pueden no coincidir.\n\n¿Jugar de todos modos? (Reinstala ahora para volver a compilarlo.)',
        'qos.exe non è il gioco compilato da questa installazione, quindi impostazioni e correzioni potrebbero non corrispondere.\n\nGiocare comunque? (Reinstalla ora per ricompilarlo.)'),
    'This location is inside another install or build folder:\n{outer}\n\nThe game would be built in a folder deep inside it, easy to mix up with the one already there. Install into a new, empty folder instead, for example {folder}.\n\nInstall here anyway?': (
        'Dieser Ort liegt in einem anderen Installations- oder Build-Ordner:\n{outer}\n\nDas Spiel würde in einem Ordner tief darin erstellt und leicht mit dem schon vorhandenen verwechselt. Installiere stattdessen in einen neuen, leeren Ordner, zum Beispiel {folder}.\n\nTrotzdem hier installieren?',
        "Cet emplacement se trouve dans un autre dossier d'installation ou de compilation :\n{outer}\n\nLe jeu serait compilé dans un dossier très profond à l'intérieur, facile à confondre avec celui déjà présent. Installez plutôt dans un nouveau dossier vide, par exemple {folder}.\n\nInstaller ici quand même ?",
        'Esta ubicación está dentro de otra carpeta de instalación o de compilación:\n{outer}\n\nEl juego se compilaría en una carpeta muy dentro de ella, fácil de confundir con la que ya hay. Instala en una carpeta nueva y vacía, por ejemplo {folder}.\n\n¿Instalar aquí de todos modos?',
        "Questa posizione è dentro un'altra cartella di installazione o di compilazione:\n{outer}\n\nIl gioco verrebbe compilato in una cartella molto annidata al suo interno, facile da confondere con quella già presente. Installa invece in una cartella nuova e vuota, ad esempio {folder}.\n\nInstallare qui comunque?"),
    "This location's path is long ({length} characters). The build makes folders deep inside it, and paths that long can make it fail. A shorter location is safer, for example {folder}.\n\nInstall here anyway?": (
        'Der Pfad dieses Orts ist lang ({length} Zeichen). Der Build legt tief darin Ordner an, und so lange Pfade können ihn scheitern lassen. Ein kürzerer Ort ist sicherer, zum Beispiel {folder}.\n\nTrotzdem hier installieren?',
        "Le chemin de cet emplacement est long ({length} caractères). La compilation crée des dossiers très profonds à l'intérieur, et des chemins aussi longs peuvent la faire échouer. Un emplacement plus court est plus sûr, par exemple {folder}.\n\nInstaller ici quand même ?",
        'La ruta de esta ubicación es larga ({length} caracteres). La compilación crea carpetas muy dentro de ella, y rutas tan largas pueden hacer que falle. Una ubicación más corta es más segura, por ejemplo {folder}.\n\n¿Instalar aquí de todos modos?',
        'Il percorso di questa posizione è lungo ({length} caratteri). La compilazione crea cartelle molto annidate al suo interno e percorsi così lunghi possono farla fallire. Una posizione più corta è più sicura, ad esempio {folder}.\n\nInstallare qui comunque?'),
    'Game settings file (qos.toml)': (
        'Einstellungsdatei des Spiels (qos.toml)',
        'Fichier de réglages du jeu (qos.toml)',
        'Archivo de ajustes del juego (qos.toml)',
        'File delle impostazioni del gioco (qos.toml)'),
    "A setting changed in qos.toml or in the game's debug menu is kept until you change it here; the setting shows a note while it is. This puts all of the launcher's settings back into it (and qosmp.toml) at the next Play.": (
        'Eine in qos.toml oder im Debug-Menü des Spiels geänderte Einstellung bleibt erhalten, bis du sie hier änderst; solange zeigt die Einstellung einen Hinweis. Dies schreibt beim nächsten Spielen wieder alle Einstellungen des Launchers hinein (und in qosmp.toml).',
        "Un réglage modifié dans qos.toml ou dans le menu de débogage du jeu est conservé jusqu'à ce que vous le changiez ici ; le réglage affiche alors une note. Ceci y remet tous les réglages du lanceur (et dans qosmp.toml) au prochain lancement.",
        'Un ajuste cambiado en qos.toml o en el menú de depuración del juego se mantiene hasta que lo cambies aquí; mientras tanto, el ajuste muestra una nota. Esto vuelve a poner todos los ajustes del lanzador en él (y en qosmp.toml) la próxima vez que juegues.',
        "Un'impostazione modificata in qos.toml o nel menu di debug del gioco resta finché non la cambi qui; nel frattempo l'impostazione mostra una nota. Questo vi rimette tutte le impostazioni del launcher (e in qosmp.toml) alla prossima partita."),
    "At the next Play, all of the launcher's settings go into qos.toml and qosmp.toml, replacing settings changed there or in the game's debug menu.": (
        'Beim nächsten Spielen kommen alle Einstellungen des Launchers in qos.toml und qosmp.toml und ersetzen dort oder im Debug-Menü des Spiels geänderte Einstellungen.',
        'Au prochain lancement, tous les réglages du lanceur iront dans qos.toml et qosmp.toml, remplaçant ceux modifiés là ou dans le menu de débogage du jeu.',
        'La próxima vez que juegues, todos los ajustes del lanzador irán a qos.toml y qosmp.toml y sustituirán los cambiados allí o en el menú de depuración del juego.',
        'Alla prossima partita tutte le impostazioni del launcher andranno in qos.toml e qosmp.toml, sostituendo quelle modificate lì o nel menu di debug del gioco.'),
    "{count} at the game's defaults (left out of the game's settings file).": (
        '{count} auf den Standardwerten des Spiels (nicht in der Einstellungsdatei des Spiels).',
        '{count} aux valeurs par défaut du jeu (absents du fichier de réglages du jeu).',
        '{count} con los valores predeterminados del juego (no están en el archivo de ajustes del juego).',
        '{count} ai valori predefiniti del gioco (assenti dal file delle impostazioni del gioco).'),
    'Detailed logs': (
        'Ausführliche Logs',
        'Journaux détaillés',
        'Registros detallados',
        'Log dettagliati'),
    "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer asks for logs. Each start begins a new log; the one before is kept as game.previous.log.": (
        'Die Statuszeilen des Renderers alle 10 Sekunden statt jede Minute. Einschalten, wenn ein Entwickler um Logs bittet. Jeder Start beginnt ein neues Log; das vorherige bleibt als game.previous.log erhalten.',
        "Les lignes d'état du moteur de rendu toutes les 10 secondes au lieu de chaque minute. À activer quand un développeur demande des journaux. Chaque lancement commence un nouveau journal ; le précédent est conservé sous game.previous.log.",
        'Las líneas de estado del renderizador cada 10 segundos en lugar de cada minuto. Actívalo cuando un desarrollador pida registros. Cada inicio empieza un registro nuevo; el anterior se guarda como game.previous.log.',
        "Le righe di stato del renderer ogni 10 secondi invece che ogni minuto. Attivalo quando uno sviluppatore chiede i log. Ogni avvio inizia un nuovo log; quello precedente resta come game.previous.log."),
    '1  Choose your game disc image (or an extracted game folder)': (
        '1  Wähle dein Disc-Abbild des Spiels (oder einen entpackten Spielordner)',
        "1  Choisissez l'image disque du jeu (ou un dossier du jeu déjà extrait)",
        '1  Elige la imagen de disco del juego (o una carpeta del juego ya extraída)',
        "1  Scegli l'immagine disco del gioco (o una cartella del gioco già estratta)"),
    'Folder...': (
        'Ordner...',
        'Dossier...',
        'Carpeta...',
        'Cartella...'),
    'Choose the folder you extracted the game into (it has default.xex)': (
        'Wähle den Ordner, in den du das Spiel entpackt hast (er enthält default.xex)',
        'Choisissez le dossier dans lequel vous avez extrait le jeu (il contient default.xex)',
        'Elige la carpeta en la que extrajiste el juego (contiene default.xex)',
        'Scegli la cartella in cui hai estratto il gioco (contiene default.xex)'),
    'This folder has no default.xex. Choose the folder you extracted the game disc into (it has default.xex and the english folder), or your .iso file.': (
        'Dieser Ordner enthält keine default.xex. Wähle den Ordner, in den du die Spiel-Disc entpackt hast (er enthält default.xex und den Ordner english), oder deine .iso-Datei.',
        "Ce dossier ne contient pas de default.xex. Choisissez le dossier dans lequel vous avez extrait le disque du jeu (il contient default.xex et le dossier english), ou votre fichier .iso.",
        'Esta carpeta no tiene default.xex. Elige la carpeta en la que extrajiste el disco del juego (contiene default.xex y la carpeta english) o tu archivo .iso.',
        'Questa cartella non contiene default.xex. Scegli la cartella in cui hai estratto il disco del gioco (contiene default.xex e la cartella english) o il tuo file .iso.'),
    "Choose your game's .iso file (or extracted game folder) first.": (
        'Wähle zuerst die .iso-Datei deines Spiels (oder den entpackten Spielordner).',
        "Choisissez d'abord le fichier .iso de votre jeu (ou le dossier du jeu extrait).",
        'Elige primero el archivo .iso de tu juego (o la carpeta del juego extraída).',
        'Scegli prima il file .iso del gioco (o la cartella del gioco estratta).'),
    'Choose your ISO (or game folder), then click Install.': (
        'Wähle deine ISO (oder deinen Spielordner) und klicke dann auf Installieren.',
        'Choisissez votre ISO (ou le dossier du jeu), puis cliquez sur Installer.',
        'Elige tu ISO (o la carpeta del juego) y luego haz clic en Instalar.',
        'Scegli la tua ISO (o la cartella del gioco), poi fai clic su Installa.'),
    'Copying game files...': (
        'Kopiere Spieldateien...',
        'Copie des fichiers du jeu...',
        'Copiando los archivos del juego...',
        'Copia dei file di gioco...'),
    'Copying game files... {percent}%': (
        'Kopiere Spieldateien... {percent} %',
        'Copie des fichiers du jeu... {percent} %',
        'Copiando los archivos del juego... {percent} %',
        'Copia dei file di gioco... {percent}%'),
    "Couldn't copy {file} from the game folder.": (
        '{file} konnte nicht aus dem Spielordner kopiert werden.',
        'Impossible de copier {file} depuis le dossier du jeu.',
        'No se pudo copiar {file} desde la carpeta del juego.',
        'Impossibile copiare {file} dalla cartella del gioco.'),
    "The chosen game folder is the install's own game folder, and it's incomplete. Choose your disc image or another copy of the game.": (
        'Der gewählte Spielordner ist der Spielordner dieser Installation, und er ist unvollständig. Wähle dein Disc-Abbild oder eine andere Kopie des Spiels.',
        "Le dossier choisi est le dossier du jeu de cette installation, et il est incomplet. Choisissez votre image disque ou une autre copie du jeu.",
        'La carpeta elegida es la carpeta del juego de esta instalación y está incompleta. Elige tu imagen de disco u otra copia del juego.',
        "La cartella scelta è la cartella di gioco di questa installazione ed è incompleta. Scegli l'immagine disco o un'altra copia del gioco."),
    "Pick a speed to turn it on. Press F6, or right on the D-pad, to slow the game down to it and back. While it's on, right on the D-pad no longer changes the grenade type (left still does).": (
        'Wähle ein Tempo, um sie einzuschalten. F6 oder rechts auf dem Steuerkreuz drücken, um das Spiel darauf zu verlangsamen und zurück. Solange sie an ist, wechselt rechts auf dem Steuerkreuz nicht mehr die Granatenart (links schon).',
        "Choisissez une vitesse pour l'activer. Appuyez sur F6, ou à droite sur la croix, pour ralentir le jeu à cette vitesse puis revenir. Tant que c'est activé, droite sur la croix ne change plus le type de grenade (gauche, si).",
        'Elige una velocidad para activarla. Pulsa F6, o derecha en la cruceta, para ralentizar el juego a esa velocidad y volver. Mientras esté activada, derecha en la cruceta ya no cambia el tipo de granada (izquierda sí).',
        'Scegli una velocità per attivarlo. Premi F6, o destra sulla croce direzionale, per rallentare il gioco a quella velocità e tornare. Finché è attivo, destra sulla croce non cambia più il tipo di granata (sinistra sì).'),
    'Disc: {edition} (media ID {id})': (
        'Disc: {edition} (Medien-ID {id})',
        'Disque : {edition} (ID de média {id})',
        'Disco: {edition} (ID de medio {id})',
        'Disco: {edition} (ID supporto {id})',
    ),
    'Region-free English disc': (
        'Regionsfreie englische Disc',
        'Disque anglais sans zone',
        'Disco en inglés sin región',
        'Disco inglese senza regione',
    ),
    'Italian disc': (
        'Italienische Disc',
        'Disque italien',
        'Disco italiano',
        'Disco italiano',
    ),
    'German disc': (
        'Deutsche Disc',
        'Disque allemand',
        'Disco alemán',
        'Disco tedesco',
    ),
    'Spanish disc': (
        'Spanische Disc',
        'Disque espagnol',
        'Disco español',
        'Disco spagnolo',
    ),
    'Japanese disc': (
        'Japanische Disc',
        'Disque japonais',
        'Disco japonés',
        'Disco giapponese',
    ),
    'Your disc has the game in {language} only.': (
        'Auf deiner Disc ist das Spiel nur auf {language}.',
        "Votre disque ne contient le jeu qu'en {language}.",
        'Tu disco solo tiene el juego en {language}.',
        'Il tuo disco contiene il gioco solo in {language}.',
    ),
    'Japanese': (
        'Japanisch',
        'Japonais',
        'Japonés',
        'Giapponese',
    ),
    'This folder has no default.xex. Choose the folder you extracted the game disc into (it has default.xex), or your .iso file.': (
        'Dieser Ordner enthält keine default.xex. Wähle den Ordner, in den du die Spiel-Disc entpackt hast (er enthält default.xex), oder deine .iso-Datei.',
        'Ce dossier ne contient pas de default.xex. Choisissez le dossier dans lequel vous avez extrait le disque du jeu (il contient default.xex), ou votre fichier .iso.',
        'Esta carpeta no tiene default.xex. Elige la carpeta en la que extrajiste el disco del juego (tiene default.xex) o tu archivo .iso.',
        'Questa cartella non contiene default.xex. Scegli la cartella in cui hai estratto il disco del gioco (contiene default.xex) oppure il tuo file .iso.',
    ),
    'The game and the launcher will be in {language}.': (
        'Das Spiel und der Launcher sind auf {language}.',
        'Le jeu et le lanceur seront en {language}.',
        'El juego y el lanzador estarán en {language}.',
        'Il gioco e il launcher saranno in {language}.',
    ),
    'The game and the launcher will be in the language you pick here.': (
        'Das Spiel und der Launcher sind in der Sprache, die du hier wählst.',
        'Le jeu et le lanceur seront dans la langue que vous choisissez ici.',
        'El juego y el lanzador estarán en el idioma que elijas aquí.',
        'Il gioco e il launcher saranno nella lingua che scegli qui.',
    ),
    "This disc isn't supported yet (media ID {id}). The port's fixes are made for each disc's exact game files, so it can't install this one. Send us its media ID and the names of its language folders so it can be added.": (
        'Diese Disc wird noch nicht unterstützt (Medien-ID {id}). Die Korrekturen der Portierung sind für die genauen Spieldateien jeder Disc gemacht, daher kann sie nicht installiert werden. Schick uns ihre Medien-ID und die Namen ihrer Sprachordner, damit sie hinzugefügt werden kann.',
        "Ce disque n'est pas encore pris en charge (ID de média {id}). Les correctifs du portage sont faits pour les fichiers exacts de chaque disque, il ne peut donc pas être installé. Envoyez-nous son ID de média et les noms de ses dossiers de langue pour qu'il puisse être ajouté.",
        'Este disco aún no es compatible (ID de medio {id}). Las correcciones del port están hechas para los archivos exactos de cada disco, así que no se puede instalar. Envíanos su ID de medio y los nombres de sus carpetas de idioma para poder añadirlo.',
        'Questo disco non è ancora supportato (ID supporto {id}). Le correzioni del port sono fatte per i file esatti di ogni disco, quindi non può essere installato. Inviaci il suo ID supporto e i nomi delle sue cartelle della lingua, così potrà essere aggiunto.',
    ),
    'Game disc': (
        'Spiel-Disc',
        'Disque du jeu',
        'Disco del juego',
        'Disco del gioco',
    ),
    'Disc image (.iso)': (
        'Disc-Image (.iso)',
        'Image disque (.iso)',
        'Imagen de disco (.iso)',
        'Immagine disco (.iso)',
    ),
    'Extracted folder': (
        'Entpackter Ordner',
        'Dossier extrait',
        'Carpeta extraída',
        'Cartella estratta',
    ),
    'Choose your game disc image or folder': (
        'Wähle das Disc-Image oder den Ordner deines Spiels',
        "Choisissez l'image disque ou le dossier du jeu",
        'Elige la imagen de disco o la carpeta del juego',
        "Scegli l'immagine disco o la cartella del gioco",
    ),
    'Is your game a disc image or a folder you extracted it into?': (
        'Ist dein Spiel ein Disc-Image oder ein Ordner, in den du es entpackt hast?',
        "Votre jeu est-il une image disque ou un dossier dans lequel vous l'avez extrait ?",
        '¿Tu juego es una imagen de disco o una carpeta en la que lo extrajiste?',
        "Il tuo gioco è un'immagine disco o una cartella in cui l'hai estratto?",
    ),
    'No disc chosen yet': (
        'Noch keine Disc gewählt',
        'Aucun disque choisi',
        'Aún no has elegido un disco',
        'Nessun disco scelto',
    ),
    'Ready: click Install.': (
        'Bereit: Klicke auf Installieren.',
        'Prêt : cliquez sur Installer.',
        'Listo: haz clic en Instalar.',
        'Pronto: fai clic su Installa.',
    ),
    "The path has characters the build tools can't handle: {characters}": (
        'Der Pfad enthält Zeichen, mit denen die Build-Tools nicht umgehen können: {characters}',
        'Le chemin contient des caractères que les outils de compilation ne gèrent pas : {characters}',
        'La ruta tiene caracteres que las herramientas de compilación no admiten: {characters}',
        'Il percorso contiene caratteri che gli strumenti di compilazione non gestiscono: {characters}',
    ),
    'Type a full path, for example {example}': (
        'Gib einen vollständigen Pfad ein, zum Beispiel {example}',
        'Saisissez un chemin complet, par exemple {example}',
        'Escribe una ruta completa, por ejemplo {example}',
        'Inserisci un percorso completo, ad esempio {example}',
    ),
    'Game language: {language}': (
        'Spielsprache: {language}',
        'Langue du jeu : {language}',
        'Idioma del juego: {language}',
        'Lingua del gioco: {language}',
    ),
    'This is a new build, so your saves were backed up first ({file}).': (
        'Das ist ein neuer Build, deshalb wurden deine Spielstände vorher gesichert ({file}).',
        "Ceci est une nouvelle version, vos sauvegardes ont donc d'abord été copiées ({file}).",
        'Es una compilación nueva, así que antes se hizo una copia de tus partidas ({file}).',
        'È una nuova build, quindi prima è stato fatto un backup dei salvataggi ({file}).',
    ),
    "This is a new build of the game, and your saves couldn't be backed up first: {error}\n\nPlay anyway?": (
        'Das ist ein neuer Build des Spiels, und deine Spielstände konnten nicht vorher gesichert werden: {error}\n\nTrotzdem spielen?',
        "Ceci est une nouvelle version du jeu, et vos sauvegardes n'ont pas pu être copiées avant : {error}\n\nJouer quand même ?",
        'Es una compilación nueva del juego y no se pudo hacer antes una copia de tus partidas: {error}\n\n¿Jugar de todos modos?',
        'È una nuova build del gioco e non è stato possibile fare prima un backup dei salvataggi: {error}\n\nGiocare comunque?',
    ),
    'Restore saves...': (
        'Spielstände wiederherstellen...',
        'Restaurer les sauvegardes...',
        'Restaurar partidas...',
        'Ripristina salvataggi...',
    ),
    'Restore saves': (
        'Spielstände wiederherstellen',
        'Restaurer les sauvegardes',
        'Restaurar partidas',
        'Ripristina salvataggi',
    ),
    'Choose a saves backup': (
        'Spielstand-Sicherung wählen',
        'Choisir une sauvegarde de vos parties',
        'Elegir una copia de seguridad de partidas',
        'Scegli un backup dei salvataggi',
    ),
    'Saves backups': (
        'Spielstand-Sicherungen',
        'Sauvegardes des parties',
        'Copias de seguridad de partidas',
        'Backup dei salvataggi',
    ),
    "Close the game first: it's still running.": (
        'Beende zuerst das Spiel: Es läuft noch.',
        "Fermez d'abord le jeu : il est encore en cours.",
        'Cierra primero el juego: sigue abierto.',
        'Chiudi prima il gioco: è ancora in esecuzione.',
    ),
    "{file} isn't a saves backup made by the launcher.": (
        '{file} ist keine Spielstand-Sicherung des Launchers.',
        "{file} n'est pas une sauvegarde de parties faite par le lanceur.",
        '{file} no es una copia de seguridad de partidas hecha por el launcher.',
        '{file} non è un backup dei salvataggi creato dal launcher.',
    ),
    'Replace your saves with the backup {file}?\n\nYour current saves are backed up first, so you can go back to them.': (
        'Deine Spielstände durch die Sicherung {file} ersetzen?\n\nDeine jetzigen Spielstände werden vorher gesichert, damit du zu ihnen zurückkehren kannst.',
        "Remplacer vos sauvegardes par la copie {file} ?\n\nVos sauvegardes actuelles sont d'abord copiées, pour pouvoir y revenir.",
        '¿Sustituir tus partidas por la copia {file}?\n\nAntes se hace una copia de tus partidas actuales, para que puedas volver a ellas.',
        'Sostituire i salvataggi con il backup {file}?\n\nPrima viene fatto un backup dei salvataggi attuali, così puoi tornare a quelli.',
    ),
    "Couldn't restore the saves: {error}": (
        'Die Spielstände konnten nicht wiederhergestellt werden: {error}',
        'Impossible de restaurer les sauvegardes : {error}',
        'No se pudieron restaurar las partidas: {error}',
        'Impossibile ripristinare i salvataggi: {error}',
    ),
    'Restored {file}.': (
        '{file} wiederhergestellt.',
        '{file} restaurée.',
        '{file} restaurada.',
        '{file} ripristinato.',
    ),
    'Your saves from before are in {backup}.': (
        'Deine vorherigen Spielstände sind in {backup}.',
        "Vos sauvegardes d'avant sont dans {backup}.",
        'Tus partidas de antes están en {backup}.',
        'I salvataggi di prima sono in {backup}.',
    ),
    'Saved {file} to {folder}.\n\nTo put it back, use Restore saves... on this tab.': (
        '{file} in {folder} gespeichert.\n\nZum Zurückholen: Spielstände wiederherstellen... auf diesem Tab.',
        '{file} enregistrée dans {folder}.\n\nPour la remettre : Restaurer les sauvegardes... dans cet onglet.',
        '{file} guardada en {folder}.\n\nPara recuperarla: Restaurar partidas... en esta pestaña.',
        '{file} salvato in {folder}.\n\nPer ripristinarlo: Ripristina salvataggi... in questa scheda.',
    ),
    'No special characters in the path': (
        'Keine Sonderzeichen im Pfad',
        'Aucun caractère spécial dans le chemin',
        'Sin caracteres especiales en la ruta',
        'Nessun carattere speciale nel percorso',
    ),
    'Inside another install or build folder: {outer}': (
        'In einer anderen Installation oder einem Build-Ordner: {outer}',
        'Dans une autre installation ou un dossier de compilation : {outer}',
        'Dentro de otra instalación o carpeta de compilación: {outer}',
        "Dentro un'altra installazione o cartella di compilazione: {outer}",
    ),
    'Not inside another install or build folder': (
        'Nicht in einer anderen Installation oder einem Build-Ordner',
        'Pas dans une autre installation ni un dossier de compilation',
        'No está dentro de otra instalación ni carpeta de compilación',
        "Non è dentro un'altra installazione o cartella di compilazione",
    ),
    'The path is long ({length} characters): the build may fail': (
        'Der Pfad ist lang ({length} Zeichen): der Build kann fehlschlagen',
        'Le chemin est long ({length} caractères) : la compilation peut échouer',
        'La ruta es larga ({length} caracteres): la compilación puede fallar',
        'Il percorso è lungo ({length} caratteri): la compilazione potrebbe fallire',
    ),
    'Path short enough for the build': (
        'Pfad kurz genug für den Build',
        'Chemin assez court pour la compilation',
        'Ruta lo bastante corta para la compilación',
        'Percorso abbastanza corto per la compilazione',
    ),
    'Not enough free space: about {needed} GB needed, {free} GB free': (
        'Nicht genug freier Speicher: etwa {needed} GB nötig, {free} GB frei',
        "Pas assez d'espace libre : environ {needed} Go nécessaires, {free} Go libres",
        'No hay espacio libre suficiente: se necesitan unos {needed} GB, hay {free} GB libres',
        'Spazio libero insufficiente: servono circa {needed} GB, {free} GB liberi',
    ),
    'Enough free space: about {needed} GB needed, {free} GB free': (
        'Genug freier Speicher: etwa {needed} GB nötig, {free} GB frei',
        'Espace libre suffisant : environ {needed} Go nécessaires, {free} Go libres',
        'Espacio libre suficiente: se necesitan unos {needed} GB, hay {free} GB libres',
        'Spazio libero sufficiente: servono circa {needed} GB, {free} GB liberi',
    ),
    'Speaker setup': (
        'Lautsprecher',
        'Configuration des haut-parleurs',
        'Configuración de altavoces',
        'Configurazione altoparlanti',
    ),
    'Stereo': (
        'Stereo',
        'Stéréo',
        'Estéreo',
        'Stereo',
    ),
    'Headphones': (
        'Kopfhörer',
        'Casque',
        'Auriculares',
        'Cuffie',
    ),
    'Auto follows Windows: 5.1 when your sound device is set up for surround, otherwise stereo. Stereo always mixes down to two speakers. Headphones does the same with the sounds from behind you quieter.': (
        'Auto folgt Windows: 5.1, wenn dein Audiogerät für Surround eingerichtet ist, sonst Stereo. Stereo mischt immer auf zwei Lautsprecher herunter. Kopfhörer macht dasselbe, mit leiseren Geräuschen von hinten.',
        "Auto suit Windows : 5.1 si votre périphérique audio est configuré en surround, sinon stéréo. Stéréo mixe toujours sur deux haut-parleurs. Casque fait de même, avec les sons venant de derrière vous moins forts.",
        'Auto sigue a Windows: 5.1 si tu dispositivo de sonido está configurado para sonido envolvente; si no, estéreo. Estéreo siempre mezcla a dos altavoces. Auriculares hace lo mismo, con los sonidos de detrás más bajos.',
        "Auto segue Windows: 5.1 se il dispositivo audio è configurato per il surround, altrimenti stereo. Stereo mixa sempre su due altoparlanti. Cuffie fa lo stesso, con i suoni alle tue spalle più bassi.",
    ),
    'Dialogue boost': (
        'Dialoge hervorheben',
        'Dialogues renforcés',
        'Realce de diálogos',
        'Dialoghi in risalto',
    ),
    'Speech clearer over gunfire and music: voices stay as loud, everything else goes a little quieter.': (
        'Sprache klarer über Schüssen und Musik: Stimmen bleiben gleich laut, alles andere wird etwas leiser.',
        "Paroles plus claires par-dessus les tirs et la musique : les voix gardent leur volume, tout le reste baisse un peu.",
        'Voces más claras sobre los disparos y la música: las voces mantienen su volumen y todo lo demás baja un poco.',
        "Parlato più chiaro sopra spari e musica: le voci restano allo stesso volume, tutto il resto si abbassa un po'.",
    ),
    'Mute in the background': (
        'Im Hintergrund stumm',
        'Muet en arrière-plan',
        'Silenciar en segundo plano',
        'Muto in background',
    ),
    "No sound while you're in another window (Alt+Tab); it comes back when you return to the game.": (
        'Kein Ton, solange du in einem anderen Fenster bist (Alt+Tab); er kommt zurück, sobald du zum Spiel zurückkehrst.',
        "Pas de son quand vous êtes dans une autre fenêtre (Alt+Tab) ; il revient quand vous retournez au jeu.",
        'Sin sonido mientras estás en otra ventana (Alt+Tab); vuelve cuando regresas al juego.',
        "Nessun suono mentre sei in un'altra finestra (Alt+Tab); torna quando rientri nel gioco.",
    ),
    "Multiplayer's own frame rate. 90 and 120 are experimental: matches with more players can drop below them, and it isn't known yet whether movement is the same at every rate, so everyone in a match should use the same one.": (
        'Die eigene Bildrate des Mehrspielermodus. 90 und 120 sind experimentell: Matches mit mehr Spielern können darunter fallen, und noch ist nicht bekannt, ob die Bewegung bei jeder Bildrate gleich ist, also sollten alle in einem Match dieselbe verwenden.',
        "La fréquence d'images propre au multijoueur. 90 et 120 sont expérimentaux : les parties avec plus de joueurs peuvent descendre en dessous, et on ne sait pas encore si les déplacements sont identiques à toutes les fréquences : tous les joueurs d'une partie devraient utiliser la même.",
        'La tasa de fotogramas propia del multijugador. 90 y 120 son experimentales: las partidas con más jugadores pueden bajar de ahí, y aún no se sabe si el movimiento es igual a cualquier tasa, así que todos en una partida deberían usar la misma.',
        "La frequenza dei fotogrammi propria del multigiocatore. 90 e 120 sono sperimentali: le partite con più giocatori possono scendere sotto, e non si sa ancora se il movimento è uguale a ogni frequenza, quindi tutti in una partita dovrebbero usare la stessa.",
    ),
    'Xbox LIVE server (optional)': (
        'Xbox LIVE-Server (optional)',
        'Serveur Xbox LIVE (facultatif)',
        'Servidor de Xbox LIVE (opcional)',
        'Server Xbox LIVE (facoltativo)',
    ),
    'Experimental. The address of a Xenia Web Services server, such as http://192.168.1.20:36000. Multiplayer then signs in to Xbox LIVE through it. Leave empty to play System Link only.': (
        'Experimentell. Die Adresse eines Xenia-Web-Services-Servers, zum Beispiel http://192.168.1.20:36000. Der Mehrspielermodus meldet sich dann darüber bei Xbox LIVE an. Leer lassen, um nur über System Link zu spielen.',
        "Expérimental. L'adresse d'un serveur Xenia Web Services, par exemple http://192.168.1.20:36000. Le multijoueur se connecte alors au Xbox LIVE par ce serveur. Laissez vide pour jouer uniquement en System Link.",
        'Experimental. La dirección de un servidor de Xenia Web Services, por ejemplo http://192.168.1.20:36000. El multijugador inicia sesión en Xbox LIVE a través de él. Déjalo vacío para jugar solo por System Link.',
        "Sperimentale. L'indirizzo di un server Xenia Web Services, ad esempio http://192.168.1.20:36000. Il multigiocatore accede a Xbox LIVE tramite questo server. Lascia vuoto per giocare solo in System Link.",
    ),
    'Update available': (
        'Update verfügbar',
        'Mise à jour disponible',
        'Actualización disponible',
        'Aggiornamento disponibile',
    ),
    'You have {current}': (
        'Du hast {current}',
        'Vous avez la {current}',
        'Tienes la {current}',
        'Hai la {current}',
    ),
    "The typeface of the launcher's title, by Brian J. Bonislawsky. SIL Open Font License.": (
        'Die Schrift des Launcher-Titels, von Brian J. Bonislawsky. SIL Open Font License.',
        'La police du titre du launcher, par Brian J. Bonislawsky. SIL Open Font License.',
        'La tipografía del título del launcher, de Brian J. Bonislawsky. SIL Open Font License.',
        'Il carattere del titolo del launcher, di Brian J. Bonislawsky. SIL Open Font License.',
    ),
    # 0.3.0 two-column tabs (user, 6 Dec).
    "Play MP starts multiplayer on its own; leaving it closes the game. MULTIPLAYER on the game's main menu works too: leaving it then returns to single player. System Link over your local network. Display and controller settings are shared with single player, apart from the frame rate and the field of view.": (
        '„Mehrspieler“ startet den Mehrspielermodus allein; beim Verlassen schließt sich das Spiel. MULTIPLAYER im Hauptmenü des Spiels geht auch: beim Verlassen kehrst du dann zum Einzelspieler zurück. System Link über dein lokales Netzwerk. Anzeige- und Controller-Einstellungen gelten auch für den Einzelspieler, außer der Bildrate und dem Sichtfeld.',
        "« Multijoueur » lance le multijoueur seul ; le quitter ferme le jeu. MULTIJOUEUR dans le menu principal du jeu fonctionne aussi : le quitter ramène alors au mode solo. System Link sur votre réseau local. Les réglages d'affichage et de manette sont partagés avec le mode solo, sauf la fréquence d'images et le champ de vision.",
        '«Multijugador» inicia el multijugador por sí solo; al salir se cierra el juego. MULTIJUGADOR en el menú principal del juego también funciona: al salir vuelves al modo un jugador. System Link en tu red local. Los ajustes de pantalla y mando se comparten con el modo un jugador, salvo la tasa de fotogramas y el campo de visión.',
        '«Multigiocatore» avvia il multigiocatore da solo; uscendo il gioco si chiude. MULTIGIOCATORE nel menu principale del gioco funziona comunque: uscendo si torna al giocatore singolo. System Link sulla rete locale. Le impostazioni di schermo e controller sono condivise con il giocatore singolo, tranne la frequenza dei fotogrammi e il campo visivo.',
    ),
    'Fly anywhere, through walls and floors. Press F5, or click both sticks together, to turn it on and off. These switches make a hotkey work in game; the hotkey turns the cheat on and off while you play.': (
        'Überallhin fliegen, durch Wände und Böden. F5 drücken oder beide Sticks zusammen klicken, um es ein- und auszuschalten. Diese Schalter aktivieren ein Tastenkürzel im Spiel; damit schaltest du den Cheat beim Spielen ein und aus.',
        "Volez partout, à travers murs et sols. Appuyez sur F5, ou cliquez les deux sticks ensemble, pour l'activer et le désactiver. Ces interrupteurs activent un raccourci en jeu ; il active et désactive le code pendant la partie.",
        'Vuela a cualquier parte, a través de paredes y suelos. Pulsa F5, o haz clic con los dos sticks a la vez, para activarlo y desactivarlo. Estos interruptores activan un atajo en el juego; con él activas y desactivas el truco mientras juegas.',
        'Vola ovunque, attraverso muri e pavimenti. Premi F5, o clicca insieme entrambi gli stick, per attivarlo e disattivarlo. Questi interruttori attivano un tasto rapido in gioco; con esso attivi e disattivi il trucco mentre giochi.',
    ),
    'Effects': (
        'Effekte',
        'Effets',
        'Efectos',
        'Effetti',
    ),
    'Extra stick dead zone (%)': (
        'Zusätzliche Stick-Totzone (%)',
        'Zone morte supplémentaire du stick (%)',
        'Zona muerta extra del stick (%)',
        'Zona morta extra della levetta (%)',
    ),
    'Frame rate and view': (
        'Bildrate und Sicht',
        "Fréquence d'images et vue",
        'Tasa de fotogramas y vista',
        'Frequenza dei fotogrammi e visuale',
    ),
    'Input': (
        'Eingabe',
        'Entrée',
        'Entrada',
        'Input',
    ),
    'Install again...': (
        'Neu installieren...',
        'Réinstaller...',
        'Volver a instalar...',
        'Reinstalla...',
    ),
    'Locate install...': (
        'Installation suchen...',
        "Localiser l'installation...",
        'Buscar instalación...',
        'Trova installazione...',
    ),
    'Match': (
        'Match',
        'Partie',
        'Partida',
        'Partita',
    ),
    'Mix': (
        'Mischung',
        'Mixage',
        'Mezcla',
        'Mix',
    ),
    'Network': (
        'Netzwerk',
        'Réseau',
        'Red',
        'Rete',
    ),
    'Output': (
        'Ausgabe',
        'Sortie',
        'Salida',
        'Uscita',
    ),
    'Detailed adds frame times, GPU, CPU, memory, resolutions and scaling in a box.': (
        'Detailliert zeigt zusätzlich Bildzeiten, GPU, CPU, Speicher, Auflösungen und Skalierung in einem Kasten.',
        "Détaillé ajoute dans un cadre les temps par image, le GPU, le CPU, la mémoire, les résolutions et la mise à l'échelle.",
        'Detallado añade en un recuadro los tiempos por imagen, GPU, CPU, memoria, resoluciones y escalado.',
        'Dettagliato aggiunge in un riquadro i tempi per fotogramma, GPU, CPU, memoria, risoluzioni e ridimensionamento.',
    ),
    'Box opacity (%)': (
        'Deckkraft des Kastens (%)',
        'Opacité du cadre (%)',
        'Opacidad del recuadro (%)',
        'Opacità del riquadro (%)',
    ),
    'How solid the box behind the numbers is.': (
        'Wie deckend der Kasten hinter den Zahlen ist.',
        'À quel point le cadre derrière les chiffres est opaque.',
        'Lo opaco que es el recuadro detrás de los números.',
        'Quanto è opaco il riquadro dietro i numeri.',
    ),
    'Pop-up position': (
        'Position der Pop-ups',
        'Position des notifications',
        'Posición de los avisos',
        'Posizione dei popup',
    ),
    'At the bottom it can cover subtitles for a moment.': (
        'Unten kann es kurz Untertitel verdecken.',
        'En bas, elle peut masquer un instant les sous-titres.',
        'Abajo puede tapar los subtítulos un momento.',
        'In basso può coprire per un attimo i sottotitoli.',
    ),
    'Top left': (
        'Oben links',
        'En haut à gauche',
        'Arriba a la izquierda',
        'In alto a sinistra',
    ),
    'Top': (
        'Oben',
        'En haut',
        'Arriba',
        'In alto',
    ),
    'Top right': (
        'Oben rechts',
        'En haut à droite',
        'Arriba a la derecha',
        'In alto a destra',
    ),
    'Bottom left': (
        'Unten links',
        'En bas à gauche',
        'Abajo a la izquierda',
        'In basso a sinistra',
    ),
    'Bottom': (
        'Unten',
        'En bas',
        'Abajo',
        'In basso',
    ),
    'Bottom right': (
        'Unten rechts',
        'En bas à droite',
        'Abajo a la derecha',
        'In basso a destra',
    ),
    'Overlays': (
        'Einblendungen',
        'Affichages',
        'Superposiciones',
        'Sovrimpressioni',
    ),
    'Performance': (
        'Leistung',
        'Performances',
        'Rendimiento',
        'Prestazioni',
    ),
    'Picture': (
        'Bild',
        'Image',
        'Imagen',
        'Immagine',
    ),
    'Profile': (
        'Profil',
        'Profil',
        'Perfil',
        'Profilo',
    ),
    'Updates': (
        'Updates',
        'Mises à jour',
        'Actualizaciones',
        'Aggiornamenti',
    ),
    'Window': (
        'Fenster',
        'Fenêtre',
        'Ventana',
        'Finestra',
    ),
    'Point to a setting to see what it does.': (
        'Zeige auf eine Einstellung, um zu sehen, was sie bewirkt.',
        "Pointez un réglage pour voir ce qu'il fait.",
        'Señala un ajuste para ver qué hace.',
        "Punta un'impostazione per vedere cosa fa.",
    ),
    "How wide single player's view is: 65 is the original, wider shows more around Bond. Multiplayer has its own, on the Multiplayer tab, as it does its frame rate.": (
        'Wie weit die Sicht im Einzelspieler ist: 65 ist der Standardwert, weiter zeigt mehr um Bond herum. Der Mehrspielermodus hat seine eigene, im Tab Mehrspieler, wie auch seine eigene Bildrate.',
        "La largeur de la vue en solo : 65 est la valeur d'origine, plus large montre davantage autour de Bond. Le multijoueur a la sienne, dans l'onglet Multijoueur, comme sa fréquence d'images.",
        'Lo amplia que es la vista en un jugador: 65 es el original; más amplia muestra más alrededor de Bond. El multijugador tiene la suya, en la pestaña Multijugador, como su tasa de fotogramas.',
        "Quanto è ampia la visuale nel giocatore singolo: 65 è l'originale, più ampia mostra di più attorno a Bond. Il multigiocatore ha la sua, nella scheda Multigiocatore, come la sua frequenza dei fotogrammi.",
    ),
    "Multiplayer's own: 65 is the original. Wider shows more at the edges of the screen, so it can be an advantage over players with a narrower view.": (
        'Die eigene des Mehrspielermodus: 65 ist der Standardwert. Weiter zeigt mehr an den Bildschirmrändern und kann so ein Vorteil gegenüber Spielern mit engerer Sicht sein.',
        "Celui du multijoueur : 65 est la valeur d'origine. Plus large montre davantage sur les bords de l'écran, ce qui peut être un avantage sur les joueurs à la vue plus étroite.",
        'El propio del multijugador: 65 es el original. Más amplio muestra más en los bordes de la pantalla, así que puede ser una ventaja frente a jugadores con una vista más estrecha.',
        "Quello del multigiocatore: 65 è l'originale. Più ampio mostra di più ai bordi dello schermo, quindi può essere un vantaggio sui giocatori con una visuale più stretta.",
    ),
    "Install again builds the game again from your disc image or extracted folder: for another language's disc, or after a problem. Locate install uses a game already installed somewhere else, such as after moving it. Your saves and settings stay either way.": (
        'Neu installieren baut das Spiel erneut aus deinem Disc-Image oder entpackten Ordner: für die Disc einer anderen Sprache oder nach einem Problem. Installation suchen verwendet ein Spiel, das schon woanders installiert ist, etwa nachdem du es verschoben hast. Deine Spielstände und Einstellungen bleiben in beiden Fällen erhalten.',
        "Réinstaller reconstruit le jeu à partir de votre image disque ou dossier extrait : pour le disque d'une autre langue, ou après un problème. Localiser l'installation utilise un jeu déjà installé ailleurs, par exemple après l'avoir déplacé. Vos sauvegardes et réglages restent dans les deux cas.",
        'Volver a instalar crea el juego de nuevo a partir de tu imagen de disco o carpeta extraída: para el disco de otro idioma o tras un problema. Buscar instalación usa un juego ya instalado en otro sitio, por ejemplo después de moverlo. Tus partidas guardadas y ajustes se conservan en ambos casos.',
        "Reinstalla ricrea il gioco dalla tua immagine del disco o cartella estratta: per il disco di un'altra lingua o dopo un problema. Trova installazione usa un gioco già installato altrove, ad esempio dopo averlo spostato. I salvataggi e le impostazioni restano in entrambi i casi.",
    ),
    # 0.3.0 Overview tab and Play in the header (user, 6 Dec).
    'Overview': (
        'Übersicht',
        'Aperçu',
        'Resumen',
        'Panoramica',
    ),
    'Backed up automatically: {date}': (
        'Automatisch gesichert: {date}',
        'Sauvegardé automatiquement : {date}',
        'Copia automática: {date}',
        'Backup automatico: {date}',
    ),
    'Change disc': (
        'Disc wechseln',
        'Changer de disque',
        'Cambiar disco',
        'Cambia disco',
    ),
    'Cheats on': (
        'Cheats an',
        'Triches actives',
        'Trucos activados',
        'Trucchi attivi',
    ),
    'Cheats tab': (
        'Tab Cheats',
        'Onglet Codes de triche',
        'Pestaña Trucos',
        'Scheda Trucchi',
    ),
    'DLC': (
        'DLC',
        'DLC',
        'DLC',
        'DLC',
    ),
    'Disc': (
        'Disc',
        'Disque',
        'Disco',
        'Disco',
    ),
    'FOV {fov}°': (
        'Sichtfeld {fov}°',
        'Champ {fov}°',
        'Campo {fov}°',
        'Campo {fov}°',
    ),
    'Last backup: {date}': (
        'Letzte Sicherung: {date}',
        'Dernière sauvegarde : {date}',
        'Última copia: {date}',
        'Ultimo backup: {date}',
    ),
    'Last save': (
        'Letzter Spielstand',
        'Dernière sauvegarde',
        'Última partida guardada',
        'Ultimo salvataggio',
    ),
    'Latest: {name}': (
        'Zuletzt: {name}',
        'Dernier : {name}',
        'Último: {name}',
        'Ultimo: {name}',
    ),
    'Launcher {version} · up to date': (
        'Launcher {version} · aktuell',
        'Launcher {version} · à jour',
        'Launcher {version} · actualizado',
        'Launcher {version} · aggiornato',
    ),
    'Multiplayer tab': (
        'Tab Mehrspieler',
        'Onglet Multijoueur',
        'Pestaña Multijugador',
        'Scheda Multigiocatore',
    ),
    'No backup yet': (
        'Noch keine Sicherung',
        'Pas encore de sauvegarde',
        'Aún no hay copia',
        'Nessun backup ancora',
    ),
    'No saves yet': (
        'Noch keine Spielstände',
        'Pas encore de sauvegarde',
        'Aún no hay partidas guardadas',
        'Nessun salvataggio ancora',
    ),
    'None': (
        'Keine',
        'Aucun',
        'Ninguno',
        'Nessuno',
    ),
    'Progress': (
        'Fortschritt',
        'Progression',
        'Progreso',
        'Progressi',
    ),
    'Saves tab': (
        'Tab Spielstände',
        'Onglet Sauvegardes',
        'Pestaña Partidas',
        'Scheda Salvataggi',
    ),
    'System Link': (
        'System Link',
        'System Link',
        'System Link',
        'System Link',
    ),
    'Version': (
        'Version',
        'Version',
        'Versión',
        'Versione',
    ),
    'Version {version} is out: "Download and update" on the Overview tab.': (
        'Version {version} ist da: „Herunterladen und aktualisieren“ im Tab Übersicht.',
        "La version {version} est sortie : « Télécharger et mettre à jour » dans l'onglet Aperçu.",
        'Ya está la versión {version}: «Descargar y actualizar» en la pestaña Resumen.',
        'È uscita la versione {version}: «Scarica e aggiorna» nella scheda Panoramica.',
    ),
    'Xbox LIVE: {server}': (
        'Xbox LIVE: {server}',
        'Xbox LIVE : {server}',
        'Xbox LIVE: {server}',
        'Xbox LIVE: {server}',
    ),
    'Your game': (
        'Dein Spiel',
        'Votre jeu',
        'Tu juego',
        'Il tuo gioco',
    ),
    'Your setup': (
        'Deine Einstellungen',
        'Votre configuration',
        'Tu configuración',
        'La tua configurazione',
    ),
    "{cheats}: achievements can't be earned while a cheat is on.": (
        '{cheats}: Solange ein Cheat an ist, können keine Erfolge freigeschaltet werden.',
        "{cheats} : les succès ne peuvent pas être obtenus tant qu'une triche est active.",
        '{cheats}: no se pueden conseguir logros mientras haya un truco activado.',
        '{cheats}: gli obiettivi non si possono sbloccare finché un trucco è attivo.',
    ),
    '{fps} FPS': (
        '{fps} FPS',
        '{fps} FPS',
        '{fps} FPS',
        '{fps} FPS',
    ),
    '{got} of {total} unlocked · {score} of {max} G': (
        '{got} von {total} freigeschaltet · {score} von {max} G',
        '{got} sur {total} débloqués · {score} sur {max} G',
        '{got} de {total} desbloqueados · {score} de {max} G',
        '{got} su {total} sbloccati · {score} su {max} G',
    ),
    '{n} map packs': (
        '{n} Kartenpakete',
        '{n} packs de cartes',
        '{n} packs de mapas',
        '{n} pacchetti di mappe',
    ),
    '{version} available (you have {current})': (
        '{version} verfügbar (du hast {current})',
        '{version} disponible (vous avez la {current})',
        '{version} disponible (tienes la {current})',
        '{version} disponibile (hai la {current})',
    ),
    'Version {version} is out: "Download and update" on the Game Setup tab.': (
        'Version {version} ist da: „Herunterladen und aktualisieren“ im Tab Spieleinrichtung.',
        "La version {version} est sortie : « Télécharger et mettre à jour » dans l'onglet Configuration du jeu.",
        'Ya está la versión {version}: «Descargar y actualizar» en la pestaña Configuración del juego.',
        'È uscita la versione {version}: «Scarica e aggiorna» nella scheda Configurazione del gioco.',
    ),
    "The language of the game's speech, menus and subtitles, and of the launcher.": (
        'Die Sprache der Sprachausgabe, Menüs und Untertitel des Spiels und des Launchers.',
        "La langue des voix, des menus et des sous-titres du jeu, et du launcher.",
        'El idioma de las voces, menús y subtítulos del juego, y del launcher.',
        "La lingua del parlato, dei menu e dei sottotitoli del gioco, e del launcher.",
    ),
    'Display mode': ('Anzeigemodus', "Mode d'affichage", 'Modo de pantalla', 'Modalità di visualizzazione'),
    'Borderless': ('Randlos', 'Sans bordure', 'Sin bordes', 'Senza bordi'),
    'Windowed': ('Fenster', 'Fenêtré', 'Ventana', 'Finestra'),
    "Fullscreen switches your screen to the output resolution: the screen may go black for a moment at the start and on Alt+Tab. Borderless covers the screen and keeps your desktop's resolution: quick to Alt+Tab out of. Windowed plays in a window the size of the output resolution.": (
        'Vollbild stellt deinen Bildschirm auf die Ausgabeauflösung um: Beim Start und bei Alt+Tab kann er kurz schwarz werden. Randlos füllt den Bildschirm und behält die Auflösung deines Desktops: schnell per Alt+Tab verlassen. Fenster spielt in einem Fenster in der Größe der Ausgabeauflösung.',
        "Plein écran passe votre écran à la résolution de sortie : l'écran peut devenir noir un instant au démarrage et avec Alt+Tab. Sans bordure couvre l'écran et garde la résolution du bureau : on en sort vite avec Alt+Tab. Fenêtré joue dans une fenêtre de la taille de la résolution de sortie.",
        'Pantalla completa cambia tu pantalla a la resolución de salida: puede quedarse en negro un momento al empezar y con Alt+Tab. Sin bordes cubre la pantalla y mantiene la resolución del escritorio: se sale rápido con Alt+Tab. Ventana juega en una ventana del tamaño de la resolución de salida.',
        "Schermo intero porta lo schermo alla risoluzione di uscita: può diventare nero per un attimo all'avvio e con Alt+Tab. Senza bordi copre lo schermo e mantiene la risoluzione del desktop: si esce in fretta con Alt+Tab. Finestra gioca in una finestra grande quanto la risoluzione di uscita.",
    ),
    'Graphics card': (
        'Grafikkarte',
        'Carte graphique',
        'Tarjeta gráfica',
        'Scheda grafica',
    ),
    'Auto uses a dedicated graphics card before a built-in one. Pick one if the game starts on the wrong card (laptops with two).': (
        'Auto nimmt eine eigene Grafikkarte vor einer eingebauten. Wähle eine aus, wenn das Spiel auf der falschen Karte startet (Laptops mit zwei).',
        'Auto utilise une carte graphique dédiée avant une carte intégrée. Choisissez-en une si le jeu démarre sur la mauvaise carte (portables à deux cartes).',
        'Auto usa una tarjeta gráfica dedicada antes que una integrada. Elige una si el juego arranca en la tarjeta equivocada (portátiles con dos).',
        'Auto usa una scheda grafica dedicata prima di una integrata. Scegline una se il gioco parte sulla scheda sbagliata (portatili con due).',
    ),
    # The screen the game opens on (user, 13 Dec): from Wanted: Weapons of Fate's launcher.
    'Main': ('Hauptbildschirm', 'Principal', 'Principal', 'Principale'),
    'Display {n}': ('Bildschirm {n}', 'Écran {n}', 'Pantalla {n}', 'Schermo {n}'),
    "The display the game opens on, in Windows' order (Settings > System > Display numbers them).": ('Der Bildschirm, auf dem das Spiel startet, in der Reihenfolge von Windows (Einstellungen > System > Bildschirm nummeriert sie).', "L'écran sur lequel le jeu s'ouvre, dans l'ordre de Windows (Paramètres > Système > Écran les numérote).", 'La pantalla en la que se abre el juego, en el orden de Windows (Configuración > Sistema > Pantalla las numera).', "Lo schermo su cui si apre il gioco, nell'ordine di Windows (Impostazioni > Sistema > Schermo li numera)."),
    # Gyro aiming (user, 13 Dec).
    'Gyro aiming': ('Gyro-Zielen', 'Visée gyroscopique', 'Apuntado con giroscopio', 'Mira giroscopica'),
    'Gyro sensitivity (%)': ('Gyro-Empfindlichkeit (%)', 'Sensibilité du gyroscope (%)', 'Sensibilidad del giroscopio (%)', 'Sensibilità giroscopio (%)'),
    'Invert gyro up/down': ('Gyro oben/unten umkehren', 'Inverser le gyroscope haut/bas', 'Invertir giroscopio arriba/abajo', 'Inverti giroscopio su/giù'),
    '100 turns the view as far as the controller turns (less while zoomed in).': ('Bei 100 dreht sich die Sicht so weit wie der Controller (beim Heranzoomen weniger).', 'À 100, la vue tourne autant que la manette (moins en zoomant).', 'Con 100 la vista gira tanto como el mando (menos con zoom).', 'A 100 la visuale ruota quanto il controller (meno con lo zoom).'),
    'Gyro aiming (PS only)': ('Gyro-Zielen (nur PS)', 'Visée gyroscopique (PS uniquement)', 'Apuntado con giroscopio (solo PS)', 'Mira giroscopica (solo PS)'),
    'Only while aiming down sights': ('Nur beim Zielen über Kimme und Korn', 'Seulement en visant', 'Solo al apuntar con la mira', 'Solo mirando con il mirino'),
    'The gyro turns the view only while L2 is held.': ('Das Gyroskop dreht die Sicht nur, solange L2 gedrückt ist.', 'Le gyroscope ne tourne la vue que tant que L2 est enfoncée.', 'El giroscopio solo gira la vista mientras mantienes L2.', 'Il giroscopio ruota la visuale solo mentre tieni premuto L2.'),
    "Aim by turning the controller: a DualShock 4 or DualSense (Xbox controllers have no gyro). If Steam is running, turn Steam Input off for the game, or Steam keeps the gyro.": ('Ziele, indem du den Controller drehst: mit einem DualShock 4 oder DualSense (Xbox-Controller haben kein Gyroskop). Läuft Steam, schalte Steam Input für das Spiel aus, sonst behält Steam das Gyroskop.', "Visez en tournant la manette : une DualShock 4 ou une DualSense (les manettes Xbox n'ont pas de gyroscope). Si Steam est lancé, désactivez Steam Input pour le jeu, sinon Steam garde le gyroscope.", 'Apunta girando el mando: un DualShock 4 o DualSense (los mandos de Xbox no tienen giroscopio). Si Steam está abierto, desactiva Steam Input para el juego o Steam se quedará el giroscopio.', 'Mira ruotando il controller: un DualShock 4 o un DualSense (i controller Xbox non hanno il giroscopio). Se Steam è aperto, disattiva Steam Input per il gioco, altrimenti Steam si tiene il giroscopio.'),
    # Discord Rich Presence (user, 13 Dec).
    'Discord activity': ('Discord-Aktivität', 'Activité Discord', 'Actividad en Discord', 'Attività su Discord'),
    "While Discord is running, your profile shows what you're doing: the mission and difficulty, or the multiplayer mode and map.": ('Während Discord läuft, zeigt dein Profil, was du gerade tust: die Mission und den Schwierigkeitsgrad oder den Mehrspielermodus und die Karte.', "Tant que Discord est lancé, votre profil montre ce que vous faites : la mission et la difficulté, ou le mode et la carte en multijoueur.", 'Mientras Discord esté abierto, tu perfil muestra lo que haces: la misión y la dificultad, o el modo y el mapa del multijugador.', 'Mentre Discord è aperto, il tuo profilo mostra cosa stai facendo: la missione e la difficoltà, oppure la modalità e la mappa del multigiocatore.'),
    # The new layout (user, 13 Dec: sidebar, settings in rows, saved as they change).
    'Settings': ('Einstellungen', 'Paramètres', 'Ajustes', 'Impostazioni'),
    'PC PORT': ('PC-PORTIERUNG', 'PORTAGE PC', 'PORT PARA PC', 'PORT PER PC'),
    'Ready to play': ('Bereit zum Spielen', 'Prêt à jouer', 'Listo para jugar', 'Pronto per giocare'),
    'Saved as you change them. The game uses them the next time it starts.': ('Werden beim Ändern gespeichert. Das Spiel verwendet sie beim nächsten Start.', 'Enregistrés dès que vous les modifiez. Le jeu les utilise à son prochain lancement.', 'Se guardan al cambiarlos. El juego los usa la próxima vez que se inicie.', 'Vengono salvate mentre le cambi. Il gioco le usa al prossimo avvio.'),
    'Find a setting…': ('Einstellung suchen…', 'Chercher un paramètre…', 'Buscar un ajuste…', 'Cerca un’impostazione…'),
    'Saved': ('Gespeichert', 'Enregistré', 'Guardado', 'Salvato'),
    'Saving…': ('Wird gespeichert…', 'Enregistrement…', 'Guardando…', 'Salvataggio…'),
    'Reset tab': ('Tab zurücksetzen', 'Réinitialiser l’onglet', 'Restablecer pestaña', 'Ripristina scheda'),
    'Put the {tab} settings back to their defaults?': ('Die Einstellungen unter {tab} auf die Standardwerte zurücksetzen?', 'Remettre les paramètres de l’onglet {tab} à leurs valeurs par défaut ?', '¿Restablecer los ajustes de {tab} a sus valores predeterminados?', 'Ripristinare i valori predefiniti delle impostazioni di {tab}?'),
    'No settings match “{query}”.': ('Keine Einstellung passt zu „{query}“.', 'Aucun paramètre ne correspond à « {query} ».', 'Ningún ajuste coincide con «{query}».', 'Nessuna impostazione corrisponde a «{query}».'),
    'Launcher theme': ('Launcher-Design', 'Thème du lanceur', 'Tema del lanzador', 'Tema del launcher'),
    'Dark': ('Dunkel', 'Sombre', 'Oscuro', 'Scuro'),
    'Light': ('Hell', 'Clair', 'Claro', 'Chiaro'),
    "Couldn't save the settings: {error}": ('Die Einstellungen konnten nicht gespeichert werden: {error}', "Impossible d'enregistrer les paramètres : {error}", 'No se pudieron guardar los ajustes: {error}', 'Impossibile salvare le impostazioni: {error}'),
    # Play's quick settings; single player's and multiplayer's frame rate and view on Display (user, 13 Dec).
    'Quick settings': ('Schnelleinstellungen', 'Réglages rapides', 'Ajustes rápidos', 'Impostazioni rapide'),
    'All settings': ('Alle Einstellungen', 'Tous les paramètres', 'Todos los ajustes', 'Tutte le impostazioni'),
    'Borderless is quick to Alt+Tab out of. Fullscreen switches your screen to the output resolution.': ('Randlos lässt sich schnell per Alt+Tab verlassen. Vollbild stellt deinen Bildschirm auf die Ausgabeauflösung um.', "Sans bordure se quitte vite avec Alt+Tab. Plein écran passe votre écran à la résolution de sortie.", 'Sin bordes permite salir rápido con Alt+Tab. Pantalla completa cambia tu pantalla a la resolución de salida.', "Senza bordi si lascia in fretta con Alt+Tab. Schermo intero porta lo schermo alla risoluzione di uscita."),
    'The size of the picture on your screen.': ('Die Größe des Bildes auf deinem Bildschirm.', "La taille de l'image sur votre écran.", 'El tamaño de la imagen en tu pantalla.', "La dimensione dell'immagine sullo schermo."),
    "What the renderer draws the game's 720p at.": ('Die Auflösung, in der der Renderer die 720p des Spiels zeichnet.', 'La résolution à laquelle le moteur de rendu dessine le 720p du jeu.', 'La resolución a la que el renderizador dibuja los 720p del juego.', 'La risoluzione a cui il renderer disegna i 720p del gioco.'),
    'Single player frame rate': ('Bildrate Einzelspieler', "Fréquence d'images en solo", 'Fotogramas por segundo (un jugador)', 'Frequenza fotogrammi giocatore singolo'),
    'Multiplayer frame rate': ('Bildrate Mehrspieler', "Fréquence d'images en multijoueur", 'Fotogramas por segundo (multijugador)', 'Frequenza fotogrammi multigiocatore'),
    'Single player field of view (degrees)': ('Sichtfeld Einzelspieler (Grad)', 'Champ de vision en solo (degrés)', 'Campo de visión (un jugador, grados)', 'Campo visivo giocatore singolo (gradi)'),
    'Multiplayer field of view (degrees)': ('Sichtfeld Mehrspieler (Grad)', 'Champ de vision en multijoueur (degrés)', 'Campo de visión (multijugador, grados)', 'Campo visivo multigiocatore (gradi)'),
    '30 is the original. 90 and 120 are experimental.': ('30 ist das Original. 90 und 120 sind experimentell.', "30 est l'original. 90 et 120 sont expérimentaux.", '30 es el original. 90 y 120 son experimentales.', "30 è l'originale. 90 e 120 sono sperimentali."),
    'Auto matches the buttons on screen to your controller.': ('Auto passt die Tasten auf dem Bildschirm an deinen Controller an.', "Auto adapte les boutons affichés à votre manette.", 'Auto ajusta los botones en pantalla a tu mando.', 'Auto adatta i tasti a schermo al tuo controller.'),
    '30 is the original. The game runs at normal speed at any rate, but some scripted moments may misbehave above 30. 90 and 120 are experimental: busy scenes can drop below them.': ('30 ist das Original. Das Spiel läuft bei jeder Bildrate in normaler Geschwindigkeit, aber manche geskriptete Momente können über 30 fehlerhaft sein. 90 und 120 sind experimentell: In belebten Szenen kann die Bildrate darunter fallen.', "30 est l'original. Le jeu tourne à vitesse normale quelle que soit la fréquence, mais certains moments scriptés peuvent mal se comporter au-delà de 30. 90 et 120 sont expérimentaux : les scènes chargées peuvent descendre en dessous.", '30 es el original. El juego va a velocidad normal a cualquier frecuencia, pero algunos momentos programados pueden fallar por encima de 30. 90 y 120 son experimentales: las escenas cargadas pueden bajar de ellos.', "30 è l'originale. Il gioco va a velocità normale a qualsiasi frequenza, ma alcuni momenti scriptati possono comportarsi male sopra i 30. 90 e 120 sono sperimentali: le scene affollate possono scendere sotto."),
    "How wide single player's view is: 65 is the original, wider shows more around Bond.": ('Wie breit die Sicht im Einzelspieler ist: 65 ist das Original, breiter zeigt mehr um Bond herum.', "La largeur de la vue en solo : 65 est l'original, plus large montre davantage autour de Bond.", 'Lo amplia que es la vista en un jugador: 65 es el original; más amplia muestra más alrededor de Bond.', "Quanto è ampia la visuale in giocatore singolo: 65 è l'originale, più ampia mostra di più intorno a Bond."),
    'Single player': ('Einzelspieler', 'Solo', 'Un jugador', 'Giocatore singolo'),
    # Play's line about the PC (user, 13 Dec).
    'No Vulkan graphics card found': ('Keine Vulkan-Grafikkarte gefunden', 'Aucune carte graphique Vulkan trouvée', 'No se encontró ninguna tarjeta gráfica Vulkan', 'Nessuna scheda grafica Vulkan trovata'),
    'Game folder': ('Spielordner', 'Dossier du jeu', 'Carpeta del juego', 'Cartella del gioco'),
    'Reinstall needed': ('Neuinstallation nötig', 'Réinstallation nécessaire', 'Hace falta reinstalar', 'Reinstallazione necessaria'),
    'Game build {version}': ('Spiel-Build {version}', 'Version du jeu {version}', 'Compilación del juego {version}', 'Build del gioco {version}'),
    'Control maps': ('Tastenbelegung', 'Schéma des touches', 'Esquema de botones', 'Schema dei tasti'),
    # Auto with keyboard and mouse (user, 14 Dec).
    'Auto plays with a controller or the keyboard and mouse, whichever you use: the buttons on screen follow it, Xbox or PlayStation to match the controller.': ('Auto spielt mit Controller oder Tastatur und Maus, je nachdem, was du benutzt: Die Tasten auf dem Bildschirm folgen dem Gerät, Xbox oder PlayStation passend zum Controller.', "Auto joue avec une manette ou le clavier et la souris, selon ce que vous utilisez : les boutons affichés suivent l'appareil, Xbox ou PlayStation selon la manette.", 'Auto juega con un mando o con teclado y ratón, según lo que uses: los botones en pantalla siguen al dispositivo, Xbox o PlayStation según el mando.', 'Auto gioca con un controller o con tastiera e mouse, a seconda di cosa usi: i tasti a schermo seguono il dispositivo, Xbox o PlayStation in base al controller.'),
    'Auto: a controller or the keyboard and mouse, the buttons on screen following the one you use.': ('Auto: Controller oder Tastatur und Maus, die Tasten auf dem Bildschirm folgen dem, was du benutzt.', "Auto : une manette ou le clavier et la souris, les boutons affichés suivant ce que vous utilisez.", 'Auto: un mando o teclado y ratón; los botones en pantalla siguen al que uses.', 'Auto: un controller o tastiera e mouse; i tasti a schermo seguono quello che usi.'),
    # Import PS3 save (user, 20 Dec).
    'Import PS3 save...': ('PS3-Spielstand importieren...', 'Importer une sauvegarde PS3...', 'Importar partida de PS3...', 'Importa salvataggio PS3...'),
    'Import PS3 save': ('PS3-Spielstand importieren', 'Importer une sauvegarde PS3', 'Importar partida de PS3', 'Importa salvataggio PS3'),
    'That folder has several saves of the game ({folders}): choose one of them.': ('Dieser Ordner enthält mehrere Spielstände des Spiels ({folders}): Wähle einen davon.', 'Ce dossier contient plusieurs sauvegardes du jeu ({folders}) : choisissez-en une.', 'Esa carpeta tiene varias partidas del juego ({folders}): elige una de ellas.', 'Quella cartella contiene più salvataggi del gioco ({folders}): scegline uno.'),
    "PARAM.PFD in that folder isn't a PS3 save's.": ('PARAM.PFD in diesem Ordner gehört zu keinem PS3-Spielstand.', "Le PARAM.PFD de ce dossier n'est pas celui d'une sauvegarde PS3.", 'El PARAM.PFD de esa carpeta no es de una partida de PS3.', 'Il PARAM.PFD in quella cartella non è di un salvataggio PS3.'),
    "The save has no {file}: it isn't a Quantum of Solace save, or it's incomplete.": ('Dem Spielstand fehlt {file}: Er ist kein Quantum of Solace-Spielstand oder unvollständig.', "Il manque {file} à la sauvegarde : ce n'est pas une sauvegarde de Quantum of Solace, ou elle est incomplète.", 'A la partida le falta {file}: no es de Quantum of Solace o está incompleta.', 'Nel salvataggio manca {file}: non è un salvataggio di Quantum of Solace, oppure è incompleto.'),
    "{file} doesn't match the save's PARAM.PFD: the save is from another game, or damaged.": ('{file} passt nicht zu PARAM.PFD des Spielstands: Der Spielstand ist von einem anderen Spiel oder beschädigt.', "{file} ne correspond pas au PARAM.PFD de la sauvegarde : elle vient d'un autre jeu, ou elle est endommagée.", '{file} no coincide con el PARAM.PFD de la partida: es de otro juego o está dañada.', '{file} non corrisponde al PARAM.PFD del salvataggio: è di un altro gioco, oppure è danneggiato.'),
    "That key didn't decrypt the save: check the PS3 save data key.": ('Mit diesem Schlüssel ließ sich der Spielstand nicht entschlüsseln: Prüfe den PS3-Spielstandschlüssel.', "Cette clé n'a pas déchiffré la sauvegarde : vérifiez la clé des sauvegardes PS3.", 'Esa clave no ha descifrado la partida: comprueba la clave de partidas de PS3.', 'Quella chiave non ha decifrato il salvataggio: controlla la chiave dei salvataggi PS3.'),
    "Couldn't read the save: {error}": ('Der Spielstand konnte nicht gelesen werden: {error}', 'Impossible de lire la sauvegarde : {error}', 'No se pudo leer la partida: {error}', 'Impossibile leggere il salvataggio: {error}'),
    "Couldn't import the save: {error}": ('Der Spielstand konnte nicht importiert werden: {error}', "Impossible d'importer la sauvegarde : {error}", 'No se pudo importar la partida: {error}', 'Impossibile importare il salvataggio: {error}'),
    "Imported your progress from {folder}: finished missions, difficulty and settings.\n\nYour checkpoint can't come over from the PS3 (its game scripts are a different build), so start your current mission again from Mission Select.": ('Dein Fortschritt aus {folder} wurde importiert: abgeschlossene Missionen, Schwierigkeitsgrad und Einstellungen.\n\nDein Checkpoint lässt sich nicht von der PS3 übernehmen (ihre Spielskripte sind ein anderer Build). Starte deine aktuelle Mission daher über die Missionsauswahl neu.', "Votre progression de {folder} a été importée : missions terminées, difficulté et réglages.\n\nVotre point de contrôle ne peut pas venir de la PS3 (ses scripts de jeu sont d'une autre version) : recommencez votre mission en cours depuis la sélection des missions.", 'Se ha importado tu progreso de {folder}: misiones completadas, dificultad y ajustes.\n\nTu punto de control no puede pasar desde la PS3 (sus scripts del juego son de otra versión), así que vuelve a empezar tu misión actual desde la selección de misiones.', "I tuoi progressi da {folder} sono stati importati: missioni completate, difficoltà e impostazioni.\n\nIl checkpoint non può essere trasferito dalla PS3 (i suoi script di gioco sono di un'altra build), quindi ricomincia la missione in corso dalla selezione missioni."),
    "PS3 saves are encrypted. Decrypting one takes the PS3's save data key, which this launcher doesn't include: enter it here (32 hexadecimal digits). It isn't stored.": ('PS3-Spielstände sind verschlüsselt. Zum Entschlüsseln braucht es den Spielstandschlüssel der PS3, den dieser Launcher nicht enthält: Gib ihn hier ein (32 Hexadezimalziffern). Er wird nicht gespeichert.', "Les sauvegardes PS3 sont chiffrées. Pour en déchiffrer une, il faut la clé des sauvegardes de la PS3, que ce lanceur n'inclut pas : saisissez-la ici (32 chiffres hexadécimaux). Elle n'est pas conservée.", 'Las partidas de PS3 están cifradas. Para descifrar una hace falta la clave de partidas de la PS3, que este lanzador no incluye: escríbela aquí (32 dígitos hexadecimales). No se guarda.', 'I salvataggi PS3 sono cifrati. Per decifrarne uno serve la chiave dei salvataggi della PS3, che questo launcher non include: inseriscila qui (32 cifre esadecimali). Non viene salvata.'),
    "That isn't 32 hexadecimal digits.": ('Das sind keine 32 Hexadezimalziffern.', 'Ce ne sont pas 32 chiffres hexadécimaux.', 'No son 32 dígitos hexadecimales.', 'Non sono 32 cifre esadecimali.'),
    'Cancel': ('Abbrechen', 'Annuler', 'Cancelar', 'Annulla'),
    'Import': ('Importieren', 'Importer', 'Importar', 'Importa'),
    "{file} doesn't have the key: choose Apollo's source/pfd_util.c.": ('{file} enthält den Schlüssel nicht: Wähle source/pfd_util.c von Apollo.', "{file} ne contient pas la clé : choisissez le source/pfd_util.c d'Apollo.", '{file} no tiene la clave: elige el source/pfd_util.c de Apollo.', '{file} non contiene la chiave: scegli source/pfd_util.c di Apollo.'),
    'Key read from {file}.': ('Schlüssel aus {file} gelesen.', 'Clé lue dans {file}.', 'Clave leída de {file}.', 'Chiave letta da {file}.'),
    'Browse...': ('Durchsuchen...', 'Parcourir...', 'Examinar...', 'Sfoglia...'),
    "Couldn't read {file}: {error}": ('{file} konnte nicht gelesen werden: {error}', 'Impossible de lire {file} : {error}', 'No se pudo leer {file}: {error}', 'Impossibile leggere {file}: {error}'),
    'PS3 save': ('PS3-Spielstand', 'Sauvegarde PS3', 'Partida de PS3', 'Salvataggio PS3'),
    "Choose Apollo's pfd_util.c, or a .zip with it": ('pfd_util.c von Apollo wählen oder eine .zip, die sie enthält', "Choisissez le pfd_util.c d'Apollo, ou un .zip qui le contient", 'Elige el pfd_util.c de Apollo o un .zip que lo contenga', 'Scegli il pfd_util.c di Apollo, oppure un .zip che lo contiene'),
    'pfd_util.c or a .zip': ('pfd_util.c oder eine .zip', 'pfd_util.c ou un .zip', 'pfd_util.c o un .zip', 'pfd_util.c o un .zip'),
    "Or download pfd_util.c from Apollo Save Tool's source, or the whole source as a .zip, and choose it with Browse: the key is read from it.": ('Oder lade pfd_util.c aus dem Quellcode von Apollo Save Tool herunter, oder den ganzen Quellcode als .zip, und wähle die Datei mit Durchsuchen: Der Schlüssel wird daraus gelesen.', "Ou téléchargez pfd_util.c depuis le code source d'Apollo Save Tool, ou tout le code source en .zip, et choisissez-le avec Parcourir : la clé y est lue.", 'O descarga pfd_util.c del código fuente de Apollo Save Tool, o todo el código fuente como .zip, y elígelo con Examinar: la clave se lee de ahí.', 'Oppure scarica pfd_util.c dal codice sorgente di Apollo Save Tool, o tutto il sorgente come .zip, e sceglilo con Sfoglia: la chiave viene letta da lì.'),
    "Replace your profile with the PS3 save's? The profile holds your finished missions, difficulty progress and settings; your saved checkpoints stay as they are.\n\nYour current saves are backed up first, so you can go back to them.": ('Dein Profil durch das des PS3-Spielstands ersetzen? Das Profil enthält deine abgeschlossenen Missionen, den Fortschritt bei den Schwierigkeitsgraden und die Einstellungen; deine gespeicherten Checkpoints bleiben, wie sie sind.\n\nDeine aktuellen Spielstände werden vorher gesichert, damit du zu ihnen zurückkehren kannst.', "Remplacer votre profil par celui de la sauvegarde PS3 ? Le profil contient vos missions terminées, votre progression dans les difficultés et vos réglages ; vos points de contrôle sauvegardés restent tels quels.\n\nVos sauvegardes actuelles sont d'abord copiées, pour que vous puissiez y revenir.", '¿Sustituir tu perfil por el de la partida de PS3? El perfil guarda tus misiones completadas, tu progreso en las dificultades y los ajustes; tus puntos de control guardados se quedan como están.\n\nAntes se hace una copia de tus partidas actuales, para que puedas volver a ellas.', 'Sostituire il tuo profilo con quello del salvataggio PS3? Il profilo contiene le missioni completate, i progressi nelle difficoltà e le impostazioni; i checkpoint salvati restano come sono.\n\nPrima viene fatto un backup dei salvataggi attuali, così puoi tornare a quelli.'),
    'Missions completed': ('Abgeschlossene Missionen', 'Missions terminées', 'Misiones completadas', 'Missioni completate'),
    'From the PS3 save {save}': ('Aus dem PS3-Spielstand {save}', 'De la sauvegarde PS3 {save}', 'De la partida de PS3 {save}', 'Dal salvataggio PS3 {save}'),
    "This game's": ('Aus diesem Spiel', 'Celui de ce jeu', 'El de este juego', 'Quello di questo gioco'),
    '{n} of {total}': ('{n} von {total}', '{n} sur {total}', '{n} de {total}', '{n} su {total}'),
    "None yet: it's made when you first play": ('Noch keines: Es wird beim ersten Spielen angelegt', "Aucun pour l'instant : il est créé à votre première partie", 'Aún no hay: se crea la primera vez que juegas', 'Ancora nessuno: viene creato la prima volta che giochi'),
    'Saved games': ('Gespeicherte Spiele', 'Parties sauvegardées', 'Partidas guardadas', 'Partite salvate'),
    "There's no PS3 save in {folder}: choose GPAD0_SP.PRF or PARAM.PFD in the game's save folder (in RPCS3: dev_hdd0\\home\\00000001\\savedata\\BLUS30198-AUTO- or similar), or a .zip of that folder.": ('In {folder} ist kein PS3-Spielstand: Wähle GPAD0_SP.PRF oder PARAM.PFD im Spielstandordner des Spiels (in RPCS3: dev_hdd0\\home\\00000001\\savedata\\BLUS30198-AUTO- oder ähnlich) oder eine .zip dieses Ordners.', "Il n'y a pas de sauvegarde PS3 dans {folder} : choisissez GPAD0_SP.PRF ou PARAM.PFD dans le dossier de sauvegarde du jeu (dans RPCS3 : dev_hdd0\\home\\00000001\\savedata\\BLUS30198-AUTO- ou similaire), ou un .zip de ce dossier.", 'No hay ninguna partida de PS3 en {folder}: elige GPAD0_SP.PRF o PARAM.PFD en la carpeta de partidas del juego (en RPCS3: dev_hdd0\\home\\00000001\\savedata\\BLUS30198-AUTO- o similar) o un .zip de esa carpeta.', "In {folder} non c'è un salvataggio PS3: scegli GPAD0_SP.PRF o PARAM.PFD nella cartella dei salvataggi del gioco (in RPCS3: dev_hdd0\\home\\00000001\\savedata\\BLUS30198-AUTO- o simile), oppure un .zip di quella cartella."),
    'Choose the PS3 save: GPAD0_SP.PRF or PARAM.PFD, or a .zip of it': ('PS3-Spielstand wählen: GPAD0_SP.PRF oder PARAM.PFD oder eine .zip davon', 'Choisissez la sauvegarde PS3 : GPAD0_SP.PRF ou PARAM.PFD, ou un .zip de celle-ci', 'Elige la partida de PS3: GPAD0_SP.PRF o PARAM.PFD, o un .zip de ella', 'Scegli il salvataggio PS3: GPAD0_SP.PRF o PARAM.PFD, oppure un .zip'),
    'The save is encrypted: it takes the PS3 save data key.': ('Der Spielstand ist verschlüsselt: Er braucht den PS3-Spielstandschlüssel.', 'La sauvegarde est chiffrée : il faut la clé des sauvegardes PS3.', 'La partida está cifrada: hace falta la clave de partidas de PS3.', 'Il salvataggio è cifrato: serve la chiave dei salvataggi PS3.'),
    # Screen ratio (user, 23 Dec).
    'Screen ratio': ('Seitenverhältnis', "Format d'image", 'Relación de aspecto', 'Proporzioni dello schermo'),
    '21:9 is for ultrawide screens and shows more at the sides. The HUD, menu text and videos stay in the middle. Experimental: tell us if something looks wrong.': ('21:9 ist für Ultrawide-Bildschirme und zeigt an den Seiten mehr. HUD, Menütexte und Videos bleiben in der Mitte. Experimentell: Sag uns, wenn etwas falsch aussieht.', '21:9 est destiné aux écrans ultralarges et montre plus de choses sur les côtés. Le HUD, les textes des menus et les vidéos restent au centre. Expérimental : dites-nous si quelque chose semble anormal.', '21:9 es para pantallas ultrapanorámicas y muestra más a los lados. El HUD, los textos de los menús y los vídeos se quedan en el centro. Experimental: dinos si algo se ve mal.', "21:9 è per gli schermi ultrawide e mostra di più ai lati. L'HUD, i testi dei menu e i video restano al centro. Sperimentale: dicci se qualcosa non va."),
    "What the renderer draws the game's 540 lines at.": ('Die Auflösung, in der der Renderer die 540 Zeilen des Spiels zeichnet.', 'La définition à laquelle le moteur de rendu dessine les 540 lignes du jeu.', 'La resolución a la que el renderizador dibuja las 540 líneas del juego.', 'La risoluzione a cui il renderer disegna le 540 linee del gioco.'),
    # The launcher's new layout (0.5.0; user, 24 Dec).
    'Local network': ('Lokales Netzwerk', 'Réseau local', 'Red local', 'Rete locale'),
    'Host addresses': ('Host-Adressen', "Adresses d'hôtes", 'Direcciones de host', 'Indirizzi degli host'),
    'Xbox LIVE server': ('Xbox-LIVE-Server', 'Serveur Xbox LIVE', 'Servidor de Xbox LIVE', 'Server Xbox LIVE'),
    'The typeface of the FPS overlay and the achievement pop-ups. SIL Open Font License.': ('Die Schrift der FPS-Anzeige und der Erfolgsmeldungen. SIL Open Font License.', 'La police du compteur FPS et des notifications de succès. SIL Open Font License.', 'La tipografía del contador de FPS y de los avisos de logros. SIL Open Font License.', 'Il carattere del contatore FPS e degli avvisi degli obiettivi. SIL Open Font License.'),
    'Your install': ('Deine Installation', 'Votre installation', 'Tu instalación', 'La tua installazione'),
    'Saves and settings stay when you install again.': ('Spielstände und Einstellungen bleiben beim erneuten Installieren erhalten.', 'Les sauvegardes et les réglages restent quand vous réinstallez.', 'Las partidas y los ajustes se conservan al volver a instalar.', 'Salvataggi e impostazioni restano quando reinstalli.'),
    'Original look': ('Originales Aussehen', "Aspect d'origine", 'Aspecto original', 'Aspetto originale'),
    'The defaults keep the picture as the game drew it in 2008.': ('Mit den Standardwerten sieht das Bild aus wie 2008.', "Les valeurs par défaut gardent l'image telle que le jeu la dessinait en 2008.", 'Los valores predeterminados mantienen la imagen como la dibujaba el juego en 2008.', "I valori predefiniti mantengono l'immagine come il gioco la disegnava nel 2008."),
    'Sound': ('Ton', 'Son', 'Sonido', 'Audio'),
    'Changes are heard the next time the game starts.': ('Änderungen sind ab dem nächsten Spielstart zu hören.', "Les changements s'entendent au prochain démarrage du jeu.", 'Los cambios se oyen la próxima vez que se inicie el juego.', 'Le modifiche si sentono al prossimo avvio del gioco.'),
    'In the game': ('Im Spiel', 'Dans le jeu', 'En el juego', 'Nel gioco'),
    'The buttons on screen change with the device you use.': ('Die Tasten auf dem Bildschirm richten sich nach dem Gerät, das du benutzt.', 'Les boutons affichés changent selon le périphérique que vous utilisez.', 'Los botones en pantalla cambian según el dispositivo que uses.', 'I tasti a schermo cambiano in base al dispositivo che usi.'),
    'Good to know': ('Gut zu wissen', 'Bon à savoir', 'Conviene saber', 'Buono a sapersi'),
    'W A S D also does takedowns and lockpicking. A and D keep your balance on beams.': ('W A S D dient auch für Überwältigungen und zum Schlösserknacken. Mit A und D hältst du auf Balken das Gleichgewicht.', "W A S D sert aussi aux neutralisations et au crochetage. A et D gardent l'équilibre sur les poutres.", 'W A S D también sirve para los derribos y para forzar cerraduras. A y D mantienen el equilibrio en las vigas.', "W A S D serve anche per le neutralizzazioni e per scassinare. A e D tengono l'equilibrio sulle travi."),
    'Single player only': ('Nur im Einzelspieler', 'Solo uniquement', 'Solo para un jugador', 'Solo giocatore singolo'),
    "While any cheat is on, achievements can't be earned.": ('Solange ein Cheat an ist, lassen sich keine Erfolge freischalten.', "Tant qu'une triche est activée, les succès ne peuvent pas être obtenus.", 'Mientras haya algún truco activado, no se pueden conseguir logros.', 'Finché un trucco è attivo, non si possono ottenere obiettivi.'),
    'Backups': ('Sicherungen', 'Copies de sauvegarde', 'Copias de seguridad', 'Backup'),
    'Back up before you import or restore. A copy is also made on its own before every import. Double-click a save to open its folder.': ('Sichere, bevor du importierst oder wiederherstellst. Vor jedem Import wird auch automatisch eine Kopie angelegt. Doppelklicke auf einen Spielstand, um seinen Ordner zu öffnen.', "Faites une copie avant d'importer ou de restaurer. Une copie est aussi faite automatiquement avant chaque importation. Double-cliquez sur une sauvegarde pour ouvrir son dossier.", 'Haz una copia antes de importar o restaurar. También se hace una automáticamente antes de cada importación. Haz doble clic en una partida para abrir su carpeta.', 'Fai un backup prima di importare o ripristinare. Una copia viene fatta anche in automatico prima di ogni importazione. Fai doppio clic su un salvataggio per aprirne la cartella.'),
    'Unlocked as you play': ('Beim Spielen freigeschaltet', 'Débloqués en jouant', 'Se desbloquean al jugar', 'Sbloccati giocando'),
    "Kept on this PC. They can't be earned while a cheat is on.": ('Werden auf diesem PC gespeichert. Solange ein Cheat an ist, lassen sie sich nicht freischalten.', "Conservés sur ce PC. Ils ne peuvent pas être obtenus tant qu'une triche est activée.", 'Se guardan en este PC. No se pueden conseguir mientras haya un truco activado.', 'Restano su questo PC. Non si possono ottenere mentre un trucco è attivo.'),
    'Two ways in': ('Zwei Wege hinein', 'Deux façons de jouer', 'Dos formas de entrar', 'Due modi per entrare'),
    "Multiplayer below starts it on its own; leaving it closes the game. MULTIPLAYER on the game's main menu works too: leaving it then returns to single player.": ('„Mehrspieler“ unten startet ihn direkt; beim Verlassen wird das Spiel geschlossen. MULTIPLAYER im Hauptmenü des Spiels geht auch: Beim Verlassen kommst du dann zum Einzelspieler zurück.', '« Multijoueur » ci-dessous le lance directement ; en le quittant, le jeu se ferme. MULTIPLAYER dans le menu principal du jeu fonctionne aussi : en le quittant, vous revenez alors au solo.', '«Multijugador», aquí abajo, lo inicia directamente; al salir se cierra el juego. MULTIPLAYER en el menú principal del juego también funciona: al salir vuelves a un jugador.', '«Multigiocatore» qui sotto lo avvia direttamente; uscendo, il gioco si chiude. Funziona anche MULTIPLAYER nel menu principale del gioco: uscendo si torna al giocatore singolo.'),
    'Trademarks': ('Marken', 'Marques', 'Marcas', 'Marchi'),
    "Install again builds the game again from your disc image or extracted folder: for another language's disc, or after a problem. Locate install uses a game already installed somewhere else.": ('„Neu installieren“ erstellt das Spiel erneut aus deinem Disc-Image oder entpackten Ordner: für eine Disc in einer anderen Sprache oder nach einem Problem. „Installation suchen“ nutzt ein anderswo schon installiertes Spiel.', "« Réinstaller » recompile le jeu depuis votre image disque ou votre dossier extrait : pour le disque d'une autre langue, ou après un problème. « Localiser » utilise un jeu déjà installé ailleurs.", '«Reinstalar» vuelve a crear el juego desde tu imagen de disco o carpeta extraída: para el disco de otro idioma o después de un problema. «Buscar instalación» usa un juego ya instalado en otro sitio.', "«Reinstalla» ricrea il gioco dall'immagine del disco o dalla cartella estratta: per il disco di un'altra lingua, o dopo un problema. «Trova installazione» usa un gioco già installato altrove."),
    'The logo videos at start-up.': ('Die Logo-Videos beim Start.', 'Les vidéos des logos au démarrage.', 'Los vídeos de logotipos del inicio.', "I video dei loghi all'avvio."),
    'Shown when you unlock one.': ('Erscheinen, wenn du einen freischaltest.', 'Affichées quand vous en débloquez un.', 'Aparecen cuando desbloqueas uno.', 'Compaiono quando ne sblocchi uno.'),
    'Where on the screen it shows.': ('Wo auf dem Bildschirm sie erscheinen.', "À quel endroit de l'écran elle s'affiche.", 'En qué parte de la pantalla aparece.', 'In che punto dello schermo compare.'),
    "Your profile shows what you're playing.": ('Dein Profil zeigt, was du spielst.', 'Votre profil montre à quoi vous jouez.', 'Tu perfil muestra a qué estás jugando.', 'Il tuo profilo mostra a cosa stai giocando.'),
    'Shader cache': ('Shader-Cache', 'Cache des shaders', 'Caché de shaders', 'Cache degli shader'),
    "Built at the first start, so levels don't pop in.": ('Wird beim ersten Start erstellt, damit in den Leveln nichts aufploppt.', "Créé au premier démarrage, pour que rien n'apparaisse d'un coup dans les niveaux.", 'Se crea en el primer inicio, para que nada aparezca de golpe en los niveles.', 'Creata al primo avvio, così nei livelli non compare nulla di colpo.'),
    'Clearing makes the next start build it again, a few seconds longer.': ('Nach dem Leeren wird er beim nächsten Start neu erstellt; der dauert dann ein paar Sekunden länger.', 'Une fois vidé, il est recréé au prochain démarrage, qui dure quelques secondes de plus.', 'Al borrarla, se vuelve a crear en el siguiente inicio, que tarda unos segundos más.', 'Se la svuoti, viene ricreata al prossimo avvio, che dura qualche secondo in più.'),
    'Game settings file': ('Einstellungsdatei des Spiels', 'Fichier de réglages du jeu', 'Archivo de ajustes del juego', 'File delle impostazioni del gioco'),
    'Settings changed in the game are kept.': ('Im Spiel geänderte Einstellungen bleiben erhalten.', 'Les réglages modifiés dans le jeu sont conservés.', 'Los ajustes cambiados en el juego se conservan.', 'Le impostazioni cambiate nel gioco vengono mantenute.'),
    "A setting changed in qos.toml or in the game's debug menu is kept until you change it here. This puts all of the launcher's settings back at the next start.": ('Eine in qos.toml oder im Debug-Menü des Spiels geänderte Einstellung gilt, bis du sie hier änderst. Damit gelten ab dem nächsten Start wieder alle Einstellungen des Launchers.', "Un réglage modifié dans qos.toml ou dans le menu de débogage du jeu est conservé jusqu'à ce que vous le changiez ici. Ceci remet tous les réglages du lanceur au prochain démarrage.", 'Un ajuste cambiado en qos.toml o en el menú de depuración del juego se conserva hasta que lo cambies aquí. Esto vuelve a poner todos los ajustes del lanzador en el siguiente inicio.', "Un'impostazione cambiata in qos.toml o nel menu di debug del gioco resta finché non la cambi qui. Questo rimette tutte le impostazioni del launcher al prossimo avvio."),
    'Logs': ('Protokolle', 'Journaux', 'Registros', 'Log'),
    'What happened, if the game misbehaves.': ('Was passiert ist, falls das Spiel Probleme macht.', "Ce qui s'est passé, si le jeu se comporte mal.", 'Lo que ha pasado, si el juego falla.', 'Cosa è successo, se il gioco dà problemi.'),
    'Report a problem': ('Problem melden', 'Signaler un problème', 'Informar de un problema', 'Segnala un problema'),
    'Copy the report into your message, or attach the crash report.': ('Füge den kopierten Bericht in deine Nachricht ein oder hänge den Absturzbericht an.', 'Collez le rapport copié dans votre message, ou joignez le rapport de plantage.', 'Pega el informe copiado en tu mensaje o adjunta el informe de error.', 'Incolla il rapporto copiato nel tuo messaggio, oppure allega il rapporto di arresto anomalo.'),
    "Copy report has your version, PC, changed settings and the end of the last log. Folders, names and network addresses are taken out. Save crash report puts the full logs and any crash dump in one file on your desktop; that one isn't cleaned.": ('Der kopierte Bericht enthält deine Version, deinen PC, geänderte Einstellungen und das Ende des letzten Protokolls. Ordner, Namen und Netzwerkadressen werden entfernt. „Absturzbericht speichern“ legt die vollständigen Protokolle und einen eventuellen Absturzabzug in einer Datei auf dem Desktop ab; daraus wird nichts entfernt.', "Le rapport copié contient votre version, votre PC, les réglages modifiés et la fin du dernier journal. Les dossiers, les noms et les adresses réseau sont retirés. « Enregistrer un rapport de plantage » met les journaux complets et l'éventuel vidage mémoire dans un fichier sur votre bureau ; rien n'y est retiré.", 'El informe copiado incluye tu versión, tu PC, los ajustes cambiados y el final del último registro. Se quitan las carpetas, los nombres y las direcciones de red. «Guardar informe de error» pone los registros completos y el posible volcado de memoria en un archivo en el escritorio; de ese no se quita nada.', "Il rapporto copiato contiene la versione, il PC, le impostazioni modificate e la fine dell'ultimo log. Cartelle, nomi e indirizzi di rete vengono tolti. «Salva rapporto di arresto anomalo» mette i log completi e l'eventuale dump in un file sul desktop; da quello non viene tolto nulla."),
    'Copy report': ('Bericht kopieren', 'Copier le rapport', 'Copiar informe', 'Copia rapporto'),
    "Couldn't copy the report: {error}": ('Der Bericht konnte nicht kopiert werden: {error}', 'Impossible de copier le rapport : {error}', 'No se pudo copiar el informe: {error}', 'Impossibile copiare il rapporto: {error}'),
    'Report copied. Paste it into your bug report.': ('Bericht kopiert. Füge ihn in deine Fehlermeldung ein.', 'Rapport copié. Collez-le dans votre signalement.', 'Informe copiado. Pégalo en tu aviso de error.', 'Rapporto copiato. Incollalo nella tua segnalazione.'),
    'Desktop shortcut': ('Desktopverknüpfung', 'Raccourci sur le bureau', 'Acceso directo del escritorio', 'Collegamento sul desktop'),
    'Starts this launcher.': ('Startet diesen Launcher.', 'Démarre ce lanceur.', 'Abre este lanzador.', 'Avvia questo launcher.'),
    "Makes the shortcut again if it's gone or doesn't work. A broken one is also repaired when the launcher starts; one you deleted stays deleted.": ('Erstellt die Verknüpfung neu, wenn sie fehlt oder nicht funktioniert. Eine defekte wird auch beim Start des Launchers repariert; eine von dir gelöschte bleibt gelöscht.', "Recrée le raccourci s'il a disparu ou ne fonctionne plus. Un raccourci cassé est aussi réparé au démarrage du lanceur ; celui que vous avez supprimé le reste.", 'Vuelve a crear el acceso directo si falta o no funciona. Uno roto también se repara al abrir el lanzador; uno que hayas borrado sigue borrado.', "Ricrea il collegamento se manca o non funziona. Uno guasto viene riparato anche all'avvio del launcher; uno che hai eliminato resta eliminato."),
    'Make shortcut': ('Verknüpfung erstellen', 'Créer le raccourci', 'Crear acceso directo', 'Crea collegamento'),
    'Making the desktop shortcut...': ('Desktopverknüpfung wird erstellt...', 'Création du raccourci...', 'Creando el acceso directo...', 'Creazione del collegamento...'),
    'The desktop shortcut is ready.': ('Die Desktopverknüpfung ist fertig.', 'Le raccourci est prêt.', 'El acceso directo está listo.', 'Il collegamento è pronto.'),
    "Couldn't make the desktop shortcut.": ('Die Desktopverknüpfung konnte nicht erstellt werden.', 'Impossible de créer le raccourci.', 'No se pudo crear el acceso directo.', 'Impossibile creare il collegamento.'),
    "Your desktop shortcut was missing or broken, so it was made again.": ('Deine Desktopverknüpfung fehlte oder war defekt und wurde neu erstellt.', 'Votre raccourci manquait ou ne fonctionnait plus : il a été recréé.', 'Tu acceso directo faltaba o no funcionaba, así que se ha vuelto a crear.', 'Il collegamento sul desktop mancava o non funzionava, quindi è stato ricreato.'),
    'Only when a developer asks for them.': ('Nur, wenn ein Entwickler danach fragt.', 'Seulement si un développeur les demande.', 'Solo cuando los pida un desarrollador.', 'Solo quando li chiede uno sviluppatore.'),
    'Borderless is quick to Alt+Tab out of.': ('Randlos wechselst du mit Alt+Tab schnell heraus.', 'Sans bordure : on en sort vite avec Alt+Tab.', 'Sin bordes permite salir rápido con Alt+Tab.', 'Senza bordi si esce rapidamente con Alt+Tab.'),
    '21:9 shows more at the sides.': ('21:9 zeigt an den Seiten mehr.', '21:9 montre plus de choses sur les côtés.', '21:9 muestra más a los lados.', '21:9 mostra di più ai lati.'),
    'Stops tearing.': ('Verhindert Tearing.', "Évite les déchirures de l'image.", 'Evita que la imagen se parta.', "Evita lo strappo dell'immagine."),
    'Render resolution': ('Renderauflösung', 'Définition de rendu', 'Resolución de renderizado', 'Risoluzione di rendering'),
    'What the renderer draws the game at.': ('Die Auflösung, in der der Renderer das Spiel zeichnet.', 'La définition à laquelle le moteur dessine le jeu.', 'La resolución a la que el renderizador dibuja el juego.', 'La risoluzione a cui il renderer disegna il gioco.'),
    'Smooths jagged edges.': ('Glättet gezackte Kanten.', 'Lisse les bords crénelés.', 'Suaviza los bordes dentados.', 'Ammorbidisce i bordi seghettati.'),
    'SMAA is the sharper of the two. FXAA is lighter and a little softer.': ('SMAA ist das schärfere der beiden. FXAA ist sparsamer und etwas weicher.', 'SMAA est le plus net des deux. FXAA est plus léger et un peu plus doux.', 'SMAA es el más nítido de los dos. FXAA es más ligero y algo más suave.', "SMAA è il più nitido dei due. FXAA è più leggero e un po' più morbido."),
    '30 is the original.': ('30 ist das Original.', "30 est la valeur d'origine.", '30 es la original.', "30 è l'originale."),
    'Field of view': ('Sichtfeld', 'Champ de vision', 'Campo de visión', 'Campo visivo'),
    '65° is the original.': ('65° ist das Original.', "65° est la valeur d'origine.", '65° es el original.', "65° è l'originale."),
    'Everyone in a match should use the same.': ('Alle in einem Match sollten dieselbe nutzen.', "Tous les joueurs d'une partie devraient avoir la même.", 'Todos en una partida deberían usar la misma.', 'Tutti in una partita dovrebbero usare la stessa.'),
    'Shown in the top left corner.': ('Erscheint oben links.', 'Affiché en haut à gauche.', 'Aparece arriba a la izquierda.', 'Compare in alto a sinistra.'),
    'Box opacity': ('Deckkraft des Kastens', 'Opacité du cadre', 'Opacidad del recuadro', 'Opacità del riquadro'),
    'Off: they stay full screen.': ('Aus: Sie bleiben im Vollbild.', 'Désactivé : elles restent en plein écran.', 'Desactivado: se quedan a pantalla completa.', 'Disattivato: restano a schermo intero.'),
    'Brightness': ('Helligkeit', 'Luminosité', 'Brillo', 'Luminosità'),
    'Sharper floors and walls at an angle.': ('Schärfere Böden und Wände bei schrägem Blick.', 'Sols et murs plus nets vus de biais.', 'Suelos y paredes más nítidos en ángulo.', 'Pavimenti e pareti più nitidi di sbieco.'),
    'How far away things keep their detail.': ('Wie weit entfernt Dinge ihre Details behalten.', "Jusqu'à quelle distance les détails sont conservés.", 'Hasta qué distancia se conservan los detalles.', 'Fino a che distanza restano i dettagli.'),
    'How far from you shadows are drawn.': ('Wie weit von dir entfernt Schatten gezeichnet werden.', "Jusqu'à quelle distance les ombres sont dessinées.", 'Hasta qué distancia se dibujan las sombras.', 'Fino a che distanza vengono disegnate le ombre.'),
    'Blur in cutscenes and when aiming.': ('Unschärfe in Zwischensequenzen und beim Zielen.', 'Flou dans les cinématiques et en visant.', 'Desenfoque en las escenas y al apuntar.', 'Sfocatura nelle scene e quando miri.'),
    'Original: only during takedowns.': ('Original: nur bei Überwältigungen.', 'Original : seulement pendant les neutralisations.', 'Original: solo en los derribos.', 'Originale: solo durante le neutralizzazioni.'),
    'When Bond is hurt.': ('Wenn Bond verletzt ist.', 'Quand Bond est blessé.', 'Cuando Bond está herido.', 'Quando Bond è ferito.'),
    'The glow around lights.': ('Das Leuchten um Lichter.', 'Le halo autour des lumières.', 'El resplandor alrededor de las luces.', 'Il bagliore attorno alle luci.'),
    'The mark when a shot hits an enemy.': ('Die Markierung, wenn ein Schuss einen Gegner trifft.', 'La marque quand un tir touche un ennemi.', 'La marca cuando un disparo da a un enemigo.', 'Il segno quando un colpo raggiunge un nemico.'),
    'Auto picks for your PC.': ('Auto wählt passend zu deinem PC.', 'Auto choisit selon votre PC.', 'Auto elige según tu PC.', 'Auto sceglie in base al tuo PC.'),
    'Auto follows Windows.': ('Auto richtet sich nach Windows.', 'Auto suit Windows.', 'Auto sigue a Windows.', 'Auto segue Windows.'),
    'Raise if the sound crackles.': ('Erhöhen, wenn der Ton knackt.', 'À augmenter si le son grésille.', 'Súbelo si el sonido crepita.', "Aumentalo se l'audio gracchia."),
    'Speech clearer over gunfire and music.': ('Sprache deutlicher über Schüssen und Musik.', 'Voix plus claires malgré les tirs et la musique.', 'Voces más claras sobre disparos y música.', 'Voci più chiare sopra spari e musica.'),
    "No sound while you're in another window.": ('Kein Ton, während du in einem anderen Fenster bist.', 'Pas de son quand vous êtes dans une autre fenêtre.', 'Sin sonido mientras estás en otra ventana.', "Nessun suono mentre sei in un'altra finestra."),
    'The buttons on screen follow it.': ('Die Tasten auf dem Bildschirm richten sich danach.', 'Les boutons affichés le suivent.', 'Los botones en pantalla lo siguen.', 'I tasti a schermo lo seguono.'),
    'Extra stick dead zone': ('Zusätzliche Stick-Totzone', 'Zone morte supplémentaire des sticks', 'Zona muerta adicional de los sticks', 'Zona morta aggiuntiva delle levette'),
    "On top of the game's own.": ('Zusätzlich zu der des Spiels.', 'En plus de celle du jeu.', 'Además de la del propio juego.', 'In aggiunta a quella del gioco.'),
    'The view follows a target while you move.': ('Die Sicht folgt einem Ziel, während du dich bewegst.', 'La vue suit une cible pendant que vous bougez.', 'La vista sigue a un objetivo mientras te mueves.', 'La visuale segue un bersaglio mentre ti muovi.'),
    'Aiming slows down over an enemy.': ('Das Zielen wird über einem Gegner langsamer.', 'La visée ralentit sur un ennemi.', 'La mira va más lenta sobre un enemigo.', 'La mira rallenta su un nemico.'),
    'Aiming turns to a nearby enemy.': ('Beim Zielen dreht sich die Sicht zu einem nahen Gegner.', 'La visée se tourne vers un ennemi proche.', 'Al apuntar, se gira hacia un enemigo cercano.', 'Mirando, la visuale si gira verso un nemico vicino.'),
    'DualShock 4 and DualSense only.': ('Nur DualShock 4 und DualSense.', 'DualShock 4 et DualSense uniquement.', 'Solo DualShock 4 y DualSense.', 'Solo DualShock 4 e DualSense.'),
    'Gyro sensitivity': ('Gyro-Empfindlichkeit', 'Sensibilité du gyroscope', 'Sensibilidad del giroscopio', 'Sensibilità del giroscopio'),
    'Mouse sensitivity': ('Mausempfindlichkeit', 'Sensibilité de la souris', 'Sensibilidad del ratón', 'Sensibilità del mouse'),
    "Bond's health never runs out.": ('Bonds Gesundheit geht nie zu Ende.', "La santé de Bond ne s'épuise jamais.", 'La salud de Bond nunca se agota.', 'La salute di Bond non finisce mai.'),
    'Firing never uses up ammo.': ('Schießen verbraucht keine Munition.', "Tirer n'utilise jamais de munitions.", 'Disparar nunca gasta munición.', 'Sparare non consuma munizioni.'),
    "They don't see or attack Bond.": ('Sie sehen Bond nicht und greifen ihn nicht an.', "Ils ne voient pas Bond et ne l'attaquent pas.", 'No ven ni atacan a Bond.', 'Non vedono e non attaccano Bond.'),
    'Auto takedowns': ('Automatische Überwältigungen', 'Neutralisations automatiques', 'Derribos automáticos', 'Neutralizzazioni automatiche'),
    'Takedown buttons are pressed for you.': ('Die Tasten bei Überwältigungen werden für dich gedrückt.', 'Les touches des neutralisations sont pressées pour vous.', 'Los botones de los derribos se pulsan solos.', 'I pulsanti delle neutralizzazioni vengono premuti per te.'),
    'You start a takedown as usual, and the buttons it then asks for are pressed for you. Boss fights work the same way.': ('Du beginnst eine Überwältigung wie immer, und die Tasten, die dann verlangt werden, werden für dich gedrückt. Bosskämpfe funktionieren genauso.', "Vous lancez une neutralisation comme d'habitude, et les touches demandées ensuite sont pressées pour vous. Les combats de boss fonctionnent de la même façon.", 'Empiezas un derribo como siempre, y los botones que pide después se pulsan solos. Los combates contra jefes funcionan igual.', 'Inizi una neutralizzazione come sempre, e i pulsanti richiesti dopo vengono premuti per te. Gli scontri con i boss funzionano allo stesso modo.'),
    'Auto lockpick': ('Automatisches Schlossknacken', 'Crochetage automatique', 'Ganzúa automática', 'Scasso automatico'),
    'Locks open without the lockpick screen.': ('Schlösser öffnen sich ohne den Bildschirm zum Schlossknacken.', "Les serrures s'ouvrent sans l'écran de crochetage.", 'Las cerraduras se abren sin la pantalla de la ganzúa.', 'Le serrature si aprono senza la schermata di scasso.'),
    'Use a keypad or a lock as usual, and it opens by itself after a moment.': ('Benutze ein Tastenfeld oder ein Schloss wie immer, und es öffnet sich kurz darauf von selbst.', "Utilisez un clavier ou une serrure comme d'habitude : l'ouverture se fait toute seule après un instant.", 'Usa un teclado o una cerradura como siempre, y se abre solo al cabo de un momento.', 'Usa un tastierino o una serratura come sempre: si apre da solo dopo un momento.'),
    'Auto balance': ('Automatisches Balancieren', 'Équilibre automatique', 'Equilibrio automático', 'Equilibrio automatico'),
    "Bond doesn't sway on balance beams.": ('Bond schwankt auf Balken nicht.', 'Bond ne vacille pas sur les poutres.', 'Bond no se tambalea en las vigas.', 'Bond non vacilla sulle travi.'),
    'You only walk forward. You can still be shot at.': ('Du gehst nur vorwärts. Auf dich kann trotzdem geschossen werden.', "Il suffit d'avancer. On peut toujours vous tirer dessus.", 'Solo tienes que avanzar. Aún pueden dispararte.', 'Devi solo avanzare. Possono comunque spararti.'),
    'F5, or both sticks together.': ('F5 oder beide Sticks zusammen.', 'F5, ou les deux sticks ensemble.', 'F5 o los dos sticks a la vez.', 'F5, oppure entrambe le levette insieme.'),
    'Fly anywhere, through walls and floors. On makes the hotkey work in the game; the hotkey turns it on and off while you play.': ('Fliege überallhin, durch Wände und Böden. „An“ macht die Taste im Spiel nutzbar; mit ihr schaltest du es beim Spielen ein und aus.', "Volez partout, à travers murs et sols. « Activé » rend la touche utilisable dans le jeu ; elle l'active et le désactive pendant la partie.", 'Vuela por todas partes, a través de paredes y suelos. «Activado» hace que la tecla funcione en el juego; con ella lo activas y desactivas mientras juegas.', 'Vola ovunque, attraverso muri e pavimenti. «Attivato» fa funzionare il tasto nel gioco; il tasto lo attiva e disattiva mentre giochi.'),
    'F6, or right on the D-pad.': ('F6 oder rechts auf dem Steuerkreuz.', 'F6, ou droite sur la croix directionnelle.', 'F6 o derecha en la cruceta.', 'F6, oppure destra sulla croce direzionale.'),
    'Up to 15 letters, digits and spaces.': ('Bis zu 15 Buchstaben, Ziffern und Leerzeichen.', "Jusqu'à 15 lettres, chiffres et espaces.", 'Hasta 15 letras, números y espacios.', 'Fino a 15 lettere, cifre e spazi.'),
    'Connection': ('Verbindung', 'Connexion', 'Conexión', 'Connessione'),
    'How you find other players.': ('Wie du andere Spieler findest.', 'Comment vous trouvez les autres joueurs.', 'Cómo encuentras a otros jugadores.', 'Come trovi gli altri giocatori.'),
    'Local network finds System Link games at home by itself, and over ZeroTier. Host addresses is for a VPN such as Tailscale. Xbox LIVE server is optional and experimental.': ('„Lokales Netzwerk“ findet System-Link-Spiele zu Hause von selbst, auch über ZeroTier. „Host-Adressen“ ist für ein VPN wie Tailscale. „Xbox-LIVE-Server“ ist optional und experimentell.', "« Réseau local » trouve seul les parties System Link à la maison, et via ZeroTier. « Adresses d'hôtes » sert avec un VPN comme Tailscale. « Serveur Xbox LIVE » est facultatif et expérimental.", '«Red local» encuentra solo las partidas de System Link en casa, y por ZeroTier. «Direcciones de host» es para una VPN como Tailscale. «Servidor de Xbox LIVE» es opcional y experimental.', '«Rete locale» trova da sola le partite System Link in casa, e tramite ZeroTier. «Indirizzi degli host» è per una VPN come Tailscale. «Server Xbox LIVE» è facoltativo e sperimentale.'),
    "The host's IP address, or several separated by commas.": ('Die IP-Adresse des Hosts oder mehrere, durch Kommas getrennt.', "L'adresse IP de l'hôte, ou plusieurs séparées par des virgules.", 'La dirección IP del host, o varias separadas por comas.', "L'indirizzo IP dell'host, o più di uno separati da virgole."),
    'Server address': ('Serveradresse', 'Adresse du serveur', 'Dirección del servidor', 'Indirizzo del server'),
    'A Xenia Web Services server.': ('Ein Xenia-Web-Services-Server.', 'Un serveur Xenia Web Services.', 'Un servidor de Xenia Web Services.', 'Un server Xenia Web Services.'),
    'Multiplayer signs in to Xbox LIVE through this server.': ('Der Mehrspieler meldet sich über diesen Server bei Xbox LIVE an.', 'Le multijoueur se connecte à Xbox LIVE via ce serveur.', 'El multijugador inicia sesión en Xbox LIVE a través de este servidor.', 'Il multigiocatore accede a Xbox LIVE tramite questo server.'),
    "The folder with your DLC packages (the map pack's file, as copied from an Xbox 360 drive, or a whole Content folder). Everyone in a game needs the same DLC to play its maps. Remove takes a pack out the next time multiplayer starts; your file is kept.": ('Der Ordner mit deinen DLC-Paketen (die Datei des Kartenpakets, wie von einer Xbox-360-Festplatte kopiert, oder ein ganzer Content-Ordner). Alle in einem Spiel brauchen dieselben DLCs für deren Karten. „Entfernen“ nimmt ein Paket beim nächsten Start des Mehrspielers heraus; deine Datei bleibt erhalten.', "Le dossier de vos DLC (le fichier du pack de cartes, copié d'un disque Xbox 360, ou tout un dossier Content). Tous les joueurs d'une partie doivent avoir les mêmes DLC pour jouer leurs cartes. « Retirer » enlève un pack au prochain démarrage du multijoueur ; votre fichier est conservé.", 'La carpeta con tus DLC (el archivo del paquete de mapas, copiado de un disco de Xbox 360, o una carpeta Content entera). Todos en una partida necesitan los mismos DLC para jugar sus mapas. «Quitar» retira un paquete la próxima vez que se inicie el multijugador; tu archivo se conserva.', "La cartella con i tuoi DLC (il file del pacchetto di mappe, copiato da un disco Xbox 360, o un'intera cartella Content). Tutti in una partita devono avere gli stessi DLC per giocarne le mappe. «Rimuovi» toglie un pacchetto al prossimo avvio del multigiocatore; il tuo file resta."),
    'Built on': ('Basiert auf', 'Basé sur', 'Basado en', 'Basato su'),
    'Reset {tab}': ('{tab} zurücksetzen', 'Réinitialiser {tab}', 'Restablecer {tab}', 'Ripristina {tab}'),
    'Saves folder': ('Spielstandordner', 'Dossier des sauvegardes', 'Carpeta de partidas', 'Cartella dei salvataggi'),
    'On this PC': ('Auf diesem PC', 'Sur ce PC', 'En este PC', 'Su questo PC'),
    'Back up puts your saves in one zip. Restore puts a backup back, and keeps a copy of what was there.': ('„Sichern“ packt deine Spielstände in eine ZIP-Datei. „Wiederherstellen“ holt eine Sicherung zurück und behält eine Kopie des vorherigen Stands.', "« Sauvegarder » met vos sauvegardes dans un zip. « Restaurer » remet une copie en place et garde une copie de ce qu'il y avait.", '«Hacer copia» mete tus partidas en un zip. «Restaurar» vuelve a poner una copia y guarda otra de lo que había.', "«Backup» mette i salvataggi in uno zip. «Ripristina» rimette un backup e conserva una copia di ciò che c'era."),
    'Find a setting': ('Einstellung suchen', 'Chercher un réglage', 'Buscar un ajuste', "Cerca un'opzione"),
    '{output}, {fps} FPS.': ('{output}, {fps} FPS.', '{output}, {fps} FPS.', '{output}, {fps} FPS.', '{output}, {fps} FPS.'),
    '{render} to {output}, {fps} FPS.': ('{render} auf {output}, {fps} FPS.', '{render} vers {output}, {fps} FPS.', '{render} a {output}, {fps} FPS.', '{render} a {output}, {fps} FPS.'),
    'This PC': ('Dieser PC', 'Ce PC', 'Este PC', 'Questo PC'),
    'Saved as you change them. Used the next time the game starts.': ('Änderungen werden sofort gespeichert und gelten ab dem nächsten Spielstart.', 'Enregistrés dès que vous les changez. Utilisés au prochain démarrage du jeu.', 'Se guardan al cambiarlos. Se usan la próxima vez que se inicie el juego.', 'Salvate appena le cambi. Usate al prossimo avvio del gioco.'),
    'Nothing found. Try another word.': ('Nichts gefunden. Versuch ein anderes Wort.', 'Rien trouvé. Essayez un autre mot.', 'No se ha encontrado nada. Prueba con otra palabra.', "Nessun risultato. Prova con un'altra parola."),
    'The display the game opens on.': ('Der Bildschirm, auf dem das Spiel startet.', "L'écran sur lequel le jeu s'ouvre.", 'La pantalla en la que se abre el juego.', 'Lo schermo su cui si apre il gioco.'),
    'How the picture is scaled to your screen.': ('Wie das Bild auf deinen Bildschirm skaliert wird.', "Comment l'image est mise à l'échelle de votre écran.", 'Cómo se escala la imagen a tu pantalla.', "Come l'immagine viene adattata allo schermo."),
    'The one the game runs on.': ('Die, auf der das Spiel läuft.', 'Celle sur laquelle le jeu tourne.', 'La que usa el juego.', 'Quella su cui gira il gioco.'),
    'Your name': ('Dein Name', 'Votre nom', 'Tu nombre', 'Il tuo nome'),
    'You have {current}. Your saves and settings stay.': ('Du hast {current}. Spielstände und Einstellungen bleiben erhalten.', 'Vous avez la {current}. Vos sauvegardes et réglages restent.', 'Tienes la {current}. Tus partidas y ajustes se conservan.', 'Hai la {current}. Salvataggi e impostazioni restano.'),
    'Saved {file} to {folder}.\n\nTo put it back, use Restore on this page.': ('{file} wurde in {folder} gespeichert.\n\nZum Zurückholen nimm „Wiederherstellen“ auf dieser Seite.', '{file} enregistré dans {folder}.\n\nPour le remettre, utilisez « Restaurer » sur cette page.', '{file} se ha guardado en {folder}.\n\nPara volver a ponerla, usa «Restaurar» en esta página.', '{file} salvato in {folder}.\n\nPer rimetterlo, usa «Ripristina» in questa pagina.'),
    '32 hexadecimal digits': ('32 Hexadezimalziffern', '32 chiffres hexadécimaux', '32 dígitos hexadecimales', '32 cifre esadecimali'),
    'Your PS3 key is saved on this PC.': ('Dein PS3-Schlüssel ist auf diesem PC gespeichert.', 'Votre clé PS3 est enregistrée sur ce PC.', 'Tu clave de PS3 está guardada en este PC.', 'La tua chiave PS3 è salvata su questo PC.'),
    "Import won't ask for the key again. Forget key removes it from this PC.": ('„Importieren“ fragt nicht mehr nach dem Schlüssel. „Schlüssel vergessen“ entfernt ihn von diesem PC.', '« Importer » ne redemandera pas la clé. « Oublier la clé » la supprime de ce PC.', '«Importar» no volverá a pedir la clave. «Olvidar clave» la borra de este PC.', '«Importa» non chiederà più la chiave. «Dimentica chiave» la rimuove da questo PC.'),
    'Bring your progress over from the PS3 version.': ('Hol deinen Fortschritt aus der PS3-Version herüber.', 'Récupérez votre progression de la version PS3.', 'Trae tu progreso de la versión de PS3.', 'Porta qui i progressi della versione PS3.'),
    "The save's own files or a zip. The launcher checks the save and asks for a key only if it's encrypted, as saves from a real PS3 are.": ('Die Dateien des Spielstands oder eine ZIP-Datei. Der Launcher prüft ihn und fragt nur dann nach einem Schlüssel, wenn er verschlüsselt ist, wie es Spielstände einer echten PS3 sind.', "Les fichiers de la sauvegarde ou un zip. Le lanceur vérifie la sauvegarde et ne demande une clé que si elle est chiffrée, comme le sont celles d'une vraie PS3.", 'Los archivos de la partida o un zip. El lanzador la comprueba y solo pide una clave si está cifrada, como las de una PS3 real.', 'I file del salvataggio o uno zip. Il launcher lo controlla e chiede una chiave solo se è cifrato, come quelli di una vera PS3.'),
    'Playing at {render}': ('Spiel in {render}', 'Jeu en {render}', 'Juego a {render}', 'Gioco a {render}'),
    'Results for “{query}”': ('Ergebnisse für „{query}“', 'Résultats pour « {query} »', 'Resultados de «{query}»', 'Risultati per «{query}»'),
    'Show all': ('Alle anzeigen', 'Tout afficher', 'Mostrar todo', 'Mostra tutto'),
    'Show changed ({n})': ('Geänderte ({n})', 'Modifiés ({n})', 'Cambiados ({n})', 'Modificate ({n})'),
    'Install again': ('Neu installieren', 'Réinstaller', 'Reinstalar', 'Reinstalla'),
    'Locate install': ('Installation suchen', 'Localiser', 'Buscar instalación', 'Trova installazione'),
    'Clear single player': ('Einzelspieler leeren', 'Vider le solo', 'Borrar un jugador', 'Svuota singolo'),
    'Clear multiplayer': ('Mehrspieler leeren', 'Vider le multijoueur', 'Borrar multijugador', 'Svuota multigiocatore'),
    "Use the launcher's": ('Die des Launchers nutzen', 'Utiliser ceux du lanceur', 'Usar los del lanzador', 'Usa quelle del launcher'),
    'Choose folder': ('Ordner wählen', 'Choisir un dossier', 'Elegir carpeta', 'Scegli cartella'),
    '{version} is available': ('{version} ist verfügbar', '{version} est disponible', '{version} está disponible', '{version} è disponibile'),
    'Open folder': ('Ordner öffnen', 'Ouvrir le dossier', 'Abrir carpeta', 'Apri cartella'),
    'Back up': ('Sichern', 'Sauvegarder', 'Hacer copia', 'Backup'),
    'Restore': ('Wiederherstellen', 'Restaurer', 'Restaurar', 'Ripristina'),
    'Game build': ('Spiel-Build', 'Version du jeu', 'Versión del juego', 'Build del gioco'),
    'The game draws at {render} and the picture is shown at {output}, one to one.': ('Das Spiel zeichnet in {render}, und das Bild wird in {output} gezeigt, eins zu eins.', "Le jeu dessine en {render} et l'image est affichée en {output}, à l'identique.", 'El juego dibuja a {render} y la imagen se muestra a {output}, uno a uno.', "Il gioco disegna a {render} e l'immagine viene mostrata a {output}, uno a uno."),
    'The game draws at {render} and the picture is shown at {output}, scaled with {scaling}.': ('Das Spiel zeichnet in {render}, und das Bild wird mit {scaling} auf {output} skaliert.', "Le jeu dessine en {render} et l'image est affichée en {output}, mise à l'échelle avec {scaling}.", 'El juego dibuja a {render} y la imagen se muestra a {output}, escalada con {scaling}.', "Il gioco disegna a {render} e l'immagine viene mostrata a {output}, scalata con {scaling}."),
    'Changed settings': ('Geänderte Einstellungen', 'Réglages modifiés', 'Ajustes cambiados', 'Impostazioni modificate'),
    "This save is encrypted. Opening it takes the PS3's save data key, which the launcher doesn't include. You only need to enter it once.": ('Dieser Spielstand ist verschlüsselt. Zum Öffnen braucht es den Spielstandschlüssel der PS3, den der Launcher nicht enthält. Du musst ihn nur einmal eingeben.', "Cette sauvegarde est chiffrée. Pour l'ouvrir, il faut la clé des sauvegardes de la PS3, que le lanceur n'inclut pas. Vous ne devez la saisir qu'une fois.", 'Esta partida está cifrada. Para abrirla hace falta la clave de partidas de la PS3, que el lanzador no incluye. Solo tienes que escribirla una vez.', 'Questo salvataggio è cifrato. Per aprirlo serve la chiave dei salvataggi della PS3, che il launcher non include. Devi inserirla una volta sola.'),
    "Paste the key, or choose pfd_util.c from Apollo Save Tool's source (a .zip of it works too) and the key is read from it. It's saved on this PC only, and used for every import after this.": ('Füge den Schlüssel ein, oder wähle pfd_util.c aus dem Quellcode von Apollo Save Tool (eine .zip davon geht auch), dann wird er daraus gelesen. Er wird nur auf diesem PC gespeichert und für alle weiteren Importe genutzt.', "Collez la clé, ou choisissez pfd_util.c dans le code source d'Apollo Save Tool (un .zip convient aussi) et la clé y est lue. Elle n'est enregistrée que sur ce PC et sert à toutes les importations suivantes.", 'Pega la clave o elige pfd_util.c del código fuente de Apollo Save Tool (también vale un .zip) y se lee de ahí. Solo se guarda en este PC y se usa en todas las importaciones siguientes.', 'Incolla la chiave, oppure scegli pfd_util.c dal codice sorgente di Apollo Save Tool (va bene anche uno .zip) e viene letta da lì. Viene salvata solo su questo PC e usata per tutte le importazioni successive.'),
    'Browse': ('Durchsuchen', 'Parcourir', 'Examinar', 'Sfoglia'),
    'Save and import': ('Speichern und importieren', 'Enregistrer et importer', 'Guardar e importar', 'Salva e importa'),
    'Forget key': ('Schlüssel vergessen', 'Oublier la clé', 'Olvidar clave', 'Dimentica chiave'),
    'Version {version} is out.': ('Version {version} ist da.', 'La version {version} est sortie.', 'Ya está la versión {version}.', 'È uscita la versione {version}.'),
    '{render} picture, shown at full size': ('Bild in {render}, in voller Größe', 'Image {render}, affichée en taille réelle', 'Imagen de {render}, a tamaño completo', 'Immagine a {render}, a grandezza piena'),
    '{render} picture, scaled to {output}': ('Bild in {render}, auf {output} skaliert', "Image {render}, mise à l'échelle en {output}", 'Imagen de {render}, escalada a {output}', 'Immagine a {render}, scalata a {output}'),
    'Your disc': ('Deine Disc', 'Votre disque', 'Tu disco', 'Il tuo disco'),
    'Your folder': ('Dein Ordner', 'Votre dossier', 'Tu carpeta', 'La tua cartella'),
    'What the installer does': ('Was der Installer macht', "Ce que fait l'installateur", 'Qué hace el instalador', "Cosa fa l'installer"),
    'Source': ('Quelle', 'Source', 'Origen', 'Origine'),
    'An image of the disc, or a folder you extracted it into.': ('Ein Image der Disc oder ein Ordner, in den du sie entpackt hast.', "Une image du disque, ou un dossier où vous l'avez extrait.", 'Una imagen del disco o una carpeta en la que lo hayas extraído.', "Un'immagine del disco, o una cartella in cui l'hai estratto."),
    'Installing': ('Installation läuft', 'Installation en cours', 'Instalando', 'Installazione in corso'),
    'Install the game': ('Spiel installieren', 'Installer le jeu', 'Instalar el juego', 'Installa il gioco'),
    'Keep this window open. You can use your PC meanwhile.': ('Lass dieses Fenster offen. Du kannst deinen PC solange benutzen.', 'Gardez cette fenêtre ouverte. Vous pouvez utiliser votre PC en attendant.', 'Deja esta ventana abierta. Mientras tanto puedes usar el PC.', 'Tieni aperta questa finestra. Intanto puoi usare il PC.'),
    'Change': ('Ändern', 'Modifier', 'Cambiar', 'Cambia'),
    'Extracted folder location': ('Speicherort des entpackten Ordners', 'Emplacement du dossier extrait', 'Ubicación de la carpeta extraída', 'Posizione della cartella estratta'),
    'Disc image location': ('Speicherort des Disc-Images', "Emplacement de l'image disque", 'Ubicación de la imagen de disco', "Posizione dell'immagine del disco"),
    'Ready to install': ('Bereit zur Installation', 'Prêt à installer', 'Listo para instalar', 'Pronto per installare'),
    'The game is built on this PC from your own disc.': ('Das Spiel wird auf diesem PC aus deiner eigenen Disc erstellt.', 'Le jeu est compilé sur ce PC à partir de votre propre disque.', 'El juego se crea en este PC a partir de tu propio disco.', 'Il gioco viene creato su questo PC dal tuo disco.'),
    'Choose another install location': ('Wähle einen anderen Installationsort', "Choisissez un autre emplacement d'installation", 'Elige otra ubicación de instalación', "Scegli un'altra posizione di installazione"),
    'Installed': ('Installiert', 'Installé', 'Instalado', 'Installato'),
    'Quality preset': ('Qualitätsvorgabe', 'Préréglage de qualité', 'Ajuste de calidad', 'Preimpostazione di qualità'),
    'Built-in graphics': ('Integrierte Grafik', 'Puce intégrée', 'Gráficos integrados', 'Grafica integrata'),
    'Balanced': ('Ausgewogen', 'Équilibré', 'Equilibrado', 'Bilanciato'),
    'Quality': ('Qualität', 'Qualité', 'Calidad', 'Qualità'),
    'Custom': ('Eigene', 'Personnalisé', 'Personalizado', 'Personalizzato'),
    'Your own mix': ('Deine Mischung', 'Vos propres réglages', 'Tu propia mezcla', 'Il tuo mix'),
    'For this PC': ('Für diesen PC', 'Pour ce PC', 'Para este PC', 'Per questo PC'),
    '{render} · {fps} FPS': ('{render} · {fps} FPS', '{render} · {fps} FPS', '{render} · {fps} FPS', '{render} · {fps} FPS'),
    'Was {value}': ('Vorher: {value}', 'Avant : {value}', 'Antes: {value}', 'Prima: {value}'),
    'For laptops and handhelds without a separate graphics card.': ('Für Laptops und Handhelds ohne eigene Grafikkarte.', 'Pour les portables et consoles portables sans carte graphique dédiée.', 'Para portátiles y consolas portátiles sin tarjeta gráfica dedicada.', 'Per portatili e console portatili senza scheda grafica dedicata.'),
    'The picture as the game drew it in 2008.': ('Das Bild, wie das Spiel es 2008 zeichnete.', "L'image telle que le jeu la dessinait en 2008.", 'La imagen tal como la dibujaba el juego en 2008.', "L'immagine come la disegnava il gioco nel 2008."),
    'A sharper picture for most graphics cards.': ('Ein schärferes Bild für die meisten Grafikkarten.', 'Une image plus nette pour la plupart des cartes graphiques.', 'Una imagen más nítida para la mayoría de las tarjetas gráficas.', "Un'immagine più nitida per la maggior parte delle schede grafiche."),
    "The sharpest picture, at your screen's own resolution. For a strong graphics card.": ('Das schärfste Bild, in der Auflösung deines Bildschirms. Für eine starke Grafikkarte.', "L'image la plus nette, à la définition de votre écran. Pour une carte graphique puissante.", 'La imagen más nítida, a la resolución de tu pantalla. Para una tarjeta gráfica potente.', "L'immagine più nitida, alla risoluzione del tuo schermo. Per una scheda grafica potente."),
    "Your own mix. Change any of a preset's settings below and it's kept here.": ('Deine eigene Mischung. Ändere unten eine Einstellung einer Vorgabe, und sie bleibt hier gespeichert.', "Vos propres réglages. Modifiez ci-dessous un réglage d'un préréglage et il est conservé ici.", 'Tu propia mezcla. Cambia abajo cualquier ajuste y se guarda aquí.', "Il tuo mix. Cambia qui sotto un'impostazione e viene conservata qui."),
}
