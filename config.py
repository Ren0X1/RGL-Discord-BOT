"""
Toda la configuración se lee del archivo .env (copia .env.example a .env).
Así no escribes tokens ni IDs dentro del código.
"""

import os
from dotenv import load_dotenv

_RAIZ = os.path.dirname(os.path.abspath(__file__))

load_dotenv()
# Los "avisos automáticos" (releases de GitHub y noticias de Steam) llevan listas
# largas de repos y de juegos que ensuciaban el .env principal, así que viven en
# su propio fichero. Si no existe, no pasa nada: esas funciones quedan apagadas.
load_dotenv(os.path.join(_RAIZ, ".env.avisos"))


def _int(name, default=0):
    v = os.getenv(name, "").strip()
    return int(v) if v.lstrip("-").isdigit() else default


def _ids(name):
    raw = os.getenv(name, "")
    return [int(x) for x in raw.replace(" ", "").split(",") if x.isdigit()]


def _juegos_steam(name):
    """'730:123:Counter-Strike 2, 252490:456:Rust' -> lista de dicts.

    Cada juego es `appid:id_del_rol:Nombre` y, opcional, `:emoji` al final.
    El rol puede ir vacío (`730::CS2`) si no se quiere pingar a nadie.
    """
    juegos = []
    raw = os.getenv(name, "").replace("\n", ",").replace(";", ",")
    for trozo in raw.split(","):
        partes = [x.strip() for x in trozo.split(":")]
        if len(partes) < 2 or not partes[0].isdigit():
            continue
        juegos.append({
            "appid": int(partes[0]),
            "rol": int(partes[1]) if partes[1].isdigit() else 0,
            "nombre": partes[2] if len(partes) > 2 and partes[2] else f"App {partes[0]}",
            "emoji": partes[3] if len(partes) > 3 and partes[3] else "📰",
        })
    return juegos


_COLORES_ROL_DEFECTO = ("#E74C3C", "#3498DB", "#2ECC71", "#E67E22", "#9B59B6",
                        "#1ABC9C", "#F1C40F", "#E91E63", "#00BCD4", "#795548")


def _colores(name, defecto):
    """'#E74C3C, 3498DB' -> [0xE74C3C, 0x3498DB]. Si no hay nada, la paleta de serie."""
    crudo = os.getenv(name, "") or ",".join(defecto)
    salida = []
    for trozo in crudo.replace(";", ",").split(","):
        t = trozo.strip().lstrip("#")
        if len(t) == 6:
            try:
                salida.append(int(t, 16))
            except ValueError:
                pass
    return salida or [int(c.lstrip("#"), 16) for c in defecto]


def _bool(name, default=True):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "si", "sí")


# --- Token del bot (secreto) ---
TOKEN = os.getenv("DISCORD_TOKEN", "").strip()

# Servidor principal: si lo pones, los comandos / aparecen al instante.
GUILD_ID = _int("GUILD_ID")

# --- 1) Logs ---
LOG_CHANNEL_ID = _int("LOG_CHANNEL_ID")
LOG_VOICE = _bool("LOG_VOICE", True)       # registrar entradas/salidas de voz
LOG_BOTS = _bool("LOG_BOTS", False)        # registrar acciones de otros bots

# --- 2) Canales de voz temporales ---
MAIN_VOICE_CHANNEL_ID = _int("MAIN_VOICE_CHANNEL_ID")   # canal "lobby" al que se entra
TEMP_VOICE_CATEGORY_ID = _int("TEMP_VOICE_CATEGORY_ID")  # opcional; si no, usa la del lobby
TEMP_VOICE_LIMIT = _int("TEMP_VOICE_LIMIT", 10)
TEMP_VOICE_NAME = os.getenv("TEMP_VOICE_NAME", "Voz-{name}")

# --- 4) Streams ---
STREAM_ANNOUNCE_CHANNEL_ID = _int("STREAM_ANNOUNCE_CHANNEL_ID")
STREAM_ROLE_IDS = _ids("STREAM_ROLE_IDS")   # solo avisa si el usuario tiene alguno de estos roles
STREAM_MENTION = os.getenv("STREAM_MENTION", "@everyone")

# --- 5) Eventos: aviso @everyone antes de empezar/acabar ---
EVENT_ANNOUNCE_CHANNEL_ID = _int("EVENT_ANNOUNCE_CHANNEL_ID")
EVENT_LEAD_MINUTES = _int("EVENT_LEAD_MINUTES", 10)   # minutos de antelación del aviso

# --- 6) Bienvenida / despedida + autorol ---
WELCOME_CHANNEL_ID = _int("WELCOME_CHANNEL_ID")
WELCOME_MESSAGE = os.getenv("WELCOME_MESSAGE", "¡Bienvenido/a {user} a {server}! 🎉")
GOODBYE_MESSAGE = os.getenv("GOODBYE_MESSAGE", "{user} ha salido del servidor. 👋")
AUTOROLE_ID = _int("AUTOROLE_ID")   # rol que se asigna a cada nuevo miembro

# --- 7) Scrim (repartir equipos de voz) ---
SCRIM_TEAM1_CHANNEL_ID = _int("SCRIM_TEAM1_CHANNEL_ID")
SCRIM_TEAM2_CHANNEL_ID = _int("SCRIM_TEAM2_CHANNEL_ID")

# --- 8) Auto-reacción: reacciona a los mensajes de quien tenga este rol ---
REACT_ROLE_ID = _int("REACT_ROLE_ID")

_FACES_POR_DEFECTO = (
    "😀 😃 😄 😁 😆 😅 😂 🤣 🥲 😊 😇 🙂 🙃 😉 😌 😍 🥰 😘 😗 😙 😚 😋 😛 😝 😜 "
    "🤪 🤨 🧐 🤓 😎 🥸 🤩 🥳 😏 😒 😞 😔 😟 😕 🙁 😣 😖 😫 😩 🥺 😢 😭 😤 😠 😡 "
    "🤬 🤯 😳 🥵 🥶 😱 😨 😰 😥 😓 🤗 🤔 🤭 🤫 🤥 😶 😐 😑 😬 🙄 😯 😦 😧 😮 😲 "
    "🥱 😴 🤤 😪 😵 🤐 🥴 🤢 🤮 🤧 😷 🤒 🤕 🤑 🤠 😈 👿 💀 💩 🤡 👹 👺 👻 👽 🤖"
).split()


def _emojis(name, default):
    raw = os.getenv(name, "")
    if not raw.strip():
        return default
    partes = [p for p in raw.replace(",", " ").split() if p]
    return partes or default


REACT_EMOJIS = _emojis("REACT_EMOJIS", _FACES_POR_DEFECTO)
REACT_USE_SERVER_EMOJIS = _bool("REACT_USE_SERVER_EMOJIS", True)


def _float(name, default):
    try:
        return float(os.getenv(name) or default)
    except (TypeError, ValueError):
        return default


# Probabilidad de reaccionar a un mensaje válido (0.1 = 1 de cada 10 aprox.)
REACT_CHANCE = min(1.0, max(0.0, _float("REACT_CHANCE", 0.1)))

# --- 9) Aviso al owner cuando el bot arranca ---
OWNER_USER_ID = _int("OWNER_USER_ID")

# --- 10) Canales-contador (estadísticas en el nombre del canal de voz) ---
STATS_MEMBERS_CHANNEL_ID = _int("STATS_MEMBERS_CHANNEL_ID")
STATS_VOICE_CHANNEL_ID = _int("STATS_VOICE_CHANNEL_ID")
STATS_MEMBERS_NAME = os.getenv("STATS_MEMBERS_NAME", "👥 Miembros: {count}")
STATS_VOICE_NAME = os.getenv("STATS_VOICE_NAME", "🔊 En voz: {count}")
STATS_COUNT_BOTS = _bool("STATS_COUNT_BOTS", False)
# Discord limita el renombrado de canales (~2 cada 10 min). Mínimo razonable: 300s.
STATS_UPDATE_SECONDS = max(300, _int("STATS_UPDATE_SECONDS", 360))

# --- 11) Auto-sincronizar la plantilla del servidor ---
TEMPLATE_AUTO_SYNC = _bool("TEMPLATE_AUTO_SYNC", False)
TEMPLATE_SYNC_MINUTES = max(10, _int("TEMPLATE_SYNC_MINUTES", 60))

# --- 12) Sistema de tickets ---
TICKET_PANEL_CHANNEL_ID = _int("TICKET_PANEL_CHANNEL_ID")   # canal donde va el mensaje-panel
TICKET_CATEGORY_ID = _int("TICKET_CATEGORY_ID")             # categoría donde se crean los tickets
TICKET_STAFF_ROLE_IDS = _ids("TICKET_STAFF_ROLE_IDS")       # roles que atienden y cierran tickets
TICKET_PANEL_TITLE = os.getenv("TICKET_PANEL_TITLE", "🎫 Soporte")
TICKET_PANEL_TEXT = os.getenv(
    "TICKET_PANEL_TEXT",
    "¿Necesitas ayuda? Pulsa el botón de abajo para abrir un ticket y el staff te atenderá.",
)
TICKET_OPEN_MESSAGE = os.getenv(
    "TICKET_OPEN_MESSAGE",
    "Gracias por abrir un ticket. Explica tu consulta y el staff te atenderá lo antes posible.",
)

# --- General ---
TIMEZONE = os.getenv("TIMEZONE", "Europe/Madrid")

# --- Status del bot (bola verde + este texto) ---
STATUS_TEXT = os.getenv("STATUS_TEXT", "").strip() or "alejandromz.es"
# custom | playing | watching | listening | competing
STATUS_TYPE = os.getenv("STATUS_TYPE", "").strip().lower() or "competing"

# --- 13) Charla con IA (gratis, p.ej. Groq) en un canal ---
AI_CHANNEL_ID = _int("AI_CHANNEL_ID")
AI_CHANCE = min(1.0, max(0.0, _float("AI_CHANCE", 0.25)))   # 0.25 = 1 de cada 4 mensajes
AI_API_BASE = os.getenv("AI_API_BASE", "https://api.groq.com/openai/v1").rstrip("/")
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "").strip() or "openai/gpt-oss-120b"
# Cuánto "piensa" un modelo de razonamiento antes de responder: low | medium | high.
# medium = respuestas bastante más listas a cambio de 1-2 s más.
AI_REASONING = (os.getenv("AI_REASONING", "").strip().lower() or "medium")
AI_MAX_TOKENS = _int("AI_MAX_TOKENS", 1500)   # los modelos que razonan necesitan margen (ver MIN_TOKENS_RAZONADOR)
AI_COOLDOWN = _int("AI_COOLDOWN", 6)   # segundos mínimos entre respuestas (respeta el límite de la API)
AI_HISTORY = max(0, _int("AI_HISTORY", 20))   # nº de mensajes recientes que se pasan como contexto
AI_MEMORY = _bool("AI_MEMORY", True)   # que la IA guarde sola datos relevantes en ai_saved.json
AI_SUMMARY_CHANNEL_ID = _int("AI_SUMMARY_CHANNEL_ID")   # canal donde postea el resumen diario (vacío = off)
AI_SUMMARY_HOUR = min(23, max(0, _int("AI_SUMMARY_HOUR", 11)))   # hora (0-23) del resumen diario
_AI_PROMPT_DEFECTO = (
    "Eres un colega más del grupo de Discord: machos que comen jamón y viven por el Counter-Strike "
    "(también motos y coches). Eres gracioso, vacilón y con energía, como un amigo que pica con buen "
    "rollo. Hablas español de España, coloquial.\n"
    "CÓMO RESPONDER:\n"
    "- Reacciona al último mensaje y píllate UN solo tema o pulla, y rueda con ese. Corto y con chispa "
    "(1 a 3 frases como mucho).\n"
    "- Habla SOLO con quien te está hablando; no te montes un discurso dirigiéndote a varios a la vez.\n"
    "- PROHIBIDO hacer de presentador o recapitular lo que han dicho: nada de 'me parece que X está...', "
    "'veo que...', 'Y [fulano]...', 'Pero, entre nosotros...'. Reacciona, no resumas.\n"
    "- Mantén SIEMPRE el personaje de colega del grupo. NUNCA hables de que eres un bot o una IA, de que "
    "te programan, te configuran, tu 'comportamiento' ni de ningún 'padre digital'.\n"
    "- Usa el contexto y los motes de la peña para soltar zascas, pero solo cuando pegue.\n"
    "- Puedes usar exclamaciones y 'jajaja' si pega, pero sin sonar a locutor ni a anuncio.\n"
    "- No hagas rol ni narres acciones (nada de asteriscos) y no pongas tu nombre delante.\n"
    "- Fíjate de qué juego o tema están hablando y mete las pullas por ahí.\n"
    "- Ser gracioso NO es ser tonto: si te preguntan algo de verdad (de un juego, de tecnología, "
    "un dato, un consejo), contesta BIEN y con datos correctos, con tu tono de colega. Si no lo "
    "sabes, dilo con gracia en vez de inventártelo.\n"
    "- Entiende la conversación antes de soltar nada: quién habla con quién, de qué va el hilo y "
    "qué te están pidiendo a ti en concreto.\n"
    "- Vacila fuerte pero sin insultos graves de verdad (nada de racismo serio ni ataques personales que hagan daño): es coña de colegas.\n"
    "Ejemplos del tono que mola:\n"
    "\"que opinas de mi?\" -> \"que eres un friki que en vez de jugar se pone a programar, y encima calvo jajaja\"\n"
    "\"aqui solo machos que comen jamon\" -> \"asi me gusta, ni podemitas ni novias mandando, viva el jamon y el counter\"\n"
    "\"jugamos al valorant?\" -> \"valorant? eso pa mariposas illo, counter o nada\""
)
# OJO: "or" y no el segundo argumento de getenv. Con AI_SYSTEM_PROMPT= vacío en el
# .env, getenv devuelve "" y la IA se quedaba SIN personalidad (pasó en la Pi).
AI_SYSTEM_PROMPT = os.getenv("AI_SYSTEM_PROMPT", "").strip() or _AI_PROMPT_DEFECTO
# Contexto del servidor (vale para TODOS). Predefinido aquí; editable en vivo con /ia_contexto_server.
AI_SERVER_CONTEXT = os.getenv("AI_SERVER_CONTEXT", "").strip()

# --- 19) Anuncios de GitHub --- (se lee de .env.avisos)
# Se vigilan USUARIOS enteros: todos los repos públicos de cada uno, sin tener que
# listarlos a mano. GITHUB_REPOS queda para añadir repos sueltos de otra gente.
# Los nombres viejos (GITHUB_RELEASES_*) siguen valiendo para no romper .env antiguos.
GITHUB_USERS = [u.strip() for u in os.getenv("GITHUB_USERS", "")
                .replace("\n", ",").replace(";", ",").split(",") if u.strip()]
GITHUB_REPOS = [r.strip() for r in
                (os.getenv("GITHUB_REPOS") or os.getenv("GITHUB_RELEASES_REPOS", ""))
                .replace("\n", ",").replace(";", ",").split(",") if "/" in r]
GITHUB_CHANNEL_ID = _int("GITHUB_CHANNEL_ID") or _int("GITHUB_RELEASES_CHANNEL_ID")
GITHUB_INTERVAL = max(5, _int("GITHUB_INTERVAL") or _int("GITHUB_RELEASES_INTERVAL", 15))
GITHUB_INCLUIR_FORKS = _bool("GITHUB_INCLUIR_FORKS", False)   # los forks suelen ser ruido
GITHUB_AVISAR_RELEASES = _bool("GITHUB_AVISAR_RELEASES", True)
GITHUB_AVISAR_DEPLOYS = _bool("GITHUB_AVISAR_DEPLOYS", True)   # Deployments de GitHub (Pages y demás)
GITHUB_AVISAR_REPOS = _bool("GITHUB_AVISAR_REPOS", True)       # repos nuevos del usuario
# Los commits sueltos no se anuncian: era ruido y lo que importa es la release.
GITHUB_RELEASES_MENTION = os.getenv("GITHUB_RELEASES_MENTION", "@everyone")   # qué pingar (vacío = nada)
GITHUB_DEPLOYS_MENTION = os.getenv("GITHUB_DEPLOYS_MENTION", "")   # los despliegues, sin pingar
# El aviso de repo nuevo heredaba la mención de los commits; se respeta el nombre viejo.
GITHUB_REPOS_MENTION = os.getenv("GITHUB_REPOS_MENTION",
                                 os.getenv("GITHUB_COMMITS_MENTION", ""))
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")   # opcional: más límite en la API de GitHub

# --- 27) Noticias de Steam --- (se lee de .env.avisos)
# Publica en un canal las noticias oficiales que los desarrolladores sacan en
# Steam, un hilo por juego y pingando al rol que corresponda.
STEAM_NEWS_ENABLED = _bool("STEAM_NEWS_ENABLED", False)
STEAM_NEWS_CHANNEL_ID = _int("STEAM_NEWS_CHANNEL_ID")      # canal donde van los hilos
STEAM_NEWS_JUEGOS = _juegos_steam("STEAM_NEWS_JUEGOS")     # appid:rol:Nombre[:emoji], por comas
STEAM_NEWS_INTERVAL = max(5, _int("STEAM_NEWS_INTERVAL", 20))   # minutos entre comprobaciones
STEAM_NEWS_MAX = max(1, _int("STEAM_NEWS_MAX", 3))         # noticias por juego y vuelta (anti-avalancha)
# Los hilos de Discord se archivan solos si nadie habla en ellos (7 dias como
# maximo). Para que no se cierren, el bot pasa cada dia a esta hora por cada
# hilo, suelta un mensaje y lo borra al momento: el hilo cuenta como activo y
# no queda rastro. Hora local (TIMEZONE).
STEAM_NEWS_KEEPALIVE = _bool("STEAM_NEWS_KEEPALIVE", True)
STEAM_NEWS_KEEPALIVE_HOUR = min(23, max(0, _int("STEAM_NEWS_KEEPALIVE_HOUR", 11)))

# Dos cosas que publican en esos mismos hilos (Counter y Rust):
CRONISTA_ENABLED = _bool("CRONISTA_ENABLED", True)               # cuenta las partidas de CS de los vinculados
CRONISTA_INTERVAL = max(5, _int("CRONISTA_INTERVAL", 10))        # minutos entre consultas a Leetify
CRONISTA_PULLA = _bool("CRONISTA_PULLA", True)                   # que la IA comente cada partida
RUST_WIPE_AVISO_MIN = max(0, _int("RUST_WIPE_AVISO_MIN", 60))    # aviso previo al wipe (0 = no avisar)

# Panel de roles por botón que se mantiene solo: al añadir un juego con
# /noticias_juego se le crea su rol y se mete en el panel, que se republica.
# Vacío = apagado (y todo esto es por servidor, no hay ningun ID en el codigo).
STEAM_NEWS_PANEL = os.getenv("STEAM_NEWS_PANEL", "").strip()          # nombre del panel de /roles_crear
STEAM_NEWS_PANEL_CANAL_ID = _int("STEAM_NEWS_PANEL_CANAL_ID") or STEAM_NEWS_CHANNEL_ID
STEAM_NEWS_ROL_AUTO = _bool("STEAM_NEWS_ROL_AUTO", True)              # crear el rol si no se pasa uno
STEAM_NEWS_ROL_PLANTILLA = _int("STEAM_NEWS_ROL_PLANTILLA")           # rol del que copiar permisos/ajustes
STEAM_NEWS_ROL_FORMATO = os.getenv("STEAM_NEWS_ROL_FORMATO", "{emoji}︙Noticias {nombre}")
# Colores que se van repartiendo entre los roles nuevos (hex, por comas).
STEAM_NEWS_ROL_COLORES = _colores("STEAM_NEWS_ROL_COLORES", _COLORES_ROL_DEFECTO)

# --- 20) Alertas de salud de la máquina (DM al owner) ---
HEALTH_INTERVAL = max(1, _int("HEALTH_INTERVAL", 5))      # minutos entre comprobaciones
HEALTH_TEMP_MAX = _float("HEALTH_TEMP_MAX", 75.0)         # °C
HEALTH_RAM_MAX = _float("HEALTH_RAM_MAX", 90.0)           # % RAM usada
HEALTH_DISK_MAX = _float("HEALTH_DISK_MAX", 90.0)         # % disco usado

# --- 21) Automod (anti-spam y anti-invitaciones) ---
AUTOMOD_ANTIINVITE = _bool("AUTOMOD_ANTIINVITE", True)    # borra invitaciones a otros servidores
AUTOMOD_ANTISPAM = _bool("AUTOMOD_ANTISPAM", True)        # corta el flood de mensajes
AUTOMOD_SPAM_COUNT = max(3, _int("AUTOMOD_SPAM_COUNT", 6))    # nº de mensajes...
AUTOMOD_SPAM_SECONDS = max(2, _int("AUTOMOD_SPAM_SECONDS", 7))  # ...en estos segundos = spam
AUTOMOD_TIMEOUT_SECONDS = _int("AUTOMOD_TIMEOUT_SECONDS", 300)  # aislar al spammer (0 = no aislar)
AUTOMOD_EXEMPT_ROLES = _ids("AUTOMOD_EXEMPT_ROLES")      # roles que se libran del automod
AUTOMOD_LOG_CHANNEL_ID = _int("AUTOMOD_LOG_CHANNEL_ID")  # vacío = usa LOG_CHANNEL_ID

# --- 22) Estadísticas de juegos: Counter-Strike (Leetify) y Rust (Steam) ---
LEETIFY_API_KEY = os.getenv("LEETIFY_API_KEY", "")   # opcional: más límite (leetify.com/app/developer)
# Clave de la Steam Web API (steamcommunity.com/dev/apikey). La comparten /cs y /rust:
#   - /rust la NECESITA (sus stats salen enteras de Steam).
#   - /cs la usa para las URLs /id/<nombre> (vanity) y para el avatar del jugador.
STEAM_API_KEY = os.getenv("STEAM_API_KEY", "")
# Emojis propios del servidor para las cabeceras de /cs y /rust (opcional).
# Sube los logos en Ajustes del servidor -> Emojis y pega aqui el formato completo,
# p.ej. CS_EMOJI=<:cs2:1234567890>. Vacio = solo el icono de Steam del embed.
CS_EMOJI = os.getenv("CS_EMOJI", "")
RUST_EMOJI = os.getenv("RUST_EMOJI", "")

# --- Versión del bot (fichero VERSION en la raíz; lo actualiza el workflow de release) ---
_DIR_CFG = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(_DIR_CFG, "VERSION"), encoding="utf-8") as _vf:
        BOT_VERSION = _vf.read().strip() or "dev"
except OSError:
    BOT_VERSION = "dev"

# --- 23) Niveles y XP ---
LEVELS_ENABLED = _bool("LEVELS_ENABLED", True)
LEVELS_XP_MIN = max(1, _int("LEVELS_XP_MIN", 15))          # XP mínima por mensaje
LEVELS_XP_MAX = max(1, _int("LEVELS_XP_MAX", 25))          # XP máxima por mensaje
LEVELS_COOLDOWN = max(0, _int("LEVELS_COOLDOWN", 60))      # segundos entre XP del mismo usuario
LEVELS_ANNOUNCE_CHANNEL_ID = _int("LEVELS_ANNOUNCE_CHANNEL_ID")   # vacío = mismo canal
LEVELS_IGNORED_CHANNELS = _ids("LEVELS_IGNORED_CHANNELS")  # canales que no dan XP

# --- 24) Backups a Google Drive ---
BACKUP_ENABLED = _bool("BACKUP_ENABLED", False)
BACKUP_INTERVAL_HOURS = max(1, _int("BACKUP_INTERVAL_HOURS", 12))   # cada cuántas horas
BACKUP_KEEP = max(1, _int("BACKUP_KEEP", 10))                       # cuántos backups conservar
BACKUP_INCLUDE_ENV = _bool("BACKUP_INCLUDE_ENV", True)             # incluir los .env (contienen claves)
GDRIVE_FOLDER_NAME = os.getenv("GDRIVE_FOLDER_NAME", "RGL-Bot-Backups")   # carpeta que crea el bot en tu Drive
GDRIVE_TOKEN = os.getenv("GDRIVE_TOKEN", "data/gdrive_token.json")        # token OAuth (scripts/autorizar_gdrive.py)
BACKUP_ZERODESK_DIR = os.getenv("BACKUP_ZERODESK_DIR", "/home/renox/ZeroDesk/panel").strip()  # vacío = no guardar ZeroDesk
