from utils.database import Database


DEFAULTS = {
    # Salons
    "ticket_category_id": None,
    "ticket_log_channel": None,
    "welcome_channel": None,
    "log_channel": None,
    "application_channel": None,
    "archive_channel": None,

    # Rôles
    "staff_roles": [],          # Rôles autorisés à gérer les tickets
    "officer_roles": [],        # Rôles qui peuvent voter candidatures
    "member_role": None,        # Rôle attribué automatiquement aux membres acceptés
    "muted_role": None,

    # Tickets
    "ticket_categories": ["Général", "Recrutement", "Plainte", "Partenariat", "Urgence"],
    "ticket_auto_close_hours": 24,
    "ticket_warn_hours": 12,
    "ticket_max_per_user": 1,
    "ticket_welcome_message": "Bonjour {user} ! Un membre du staff va prendre en charge votre ticket rapidement. ⏳",

    # Activité
    "activity_check_enabled": True,
    "activity_warn_days": 7,
    "activity_kick_days": 14,
    "activity_exempt_roles": [],

    # Hiérarchie
    "grades": [
        {"name": "Capo", "color": 0x8B0000, "permissions": "admin"},
        {"name": "Sous-Capo", "color": 0xC0392B, "permissions": "officer"},
        {"name": "Soldato", "color": 0xE74C3C, "permissions": "member"},
        {"name": "Associé", "color": 0xF39C12, "permissions": "member"},
        {"name": "Recrue", "color": 0x95A5A6, "permissions": "recruit"},
        {"name": "Prospect", "color": 0x7F8C8D, "permissions": "recruit"},
    ],

    # Recrutement
    "recruitment_enabled": True,
    "recruitment_min_votes": 3,
    "recruitment_questions": [
        "Comment t'appelles-tu en jeu (pseudo RP) ?",
        "Quel est ton âge ?",
        "Depuis combien de temps joues-tu à Nova Life ?",
        "Pourquoi veux-tu rejoindre le Cartel 13 ?",
        "As-tu déjà été dans un autre gang/cartel ? Si oui, lequel et pourquoi tu l'as quitté ?",
        "Qu'est-ce que tu peux apporter au Cartel ?",
    ],

    # Modération
    "automod_enabled": True,
    "warn_before_mute": 3,
}


class ConfigManager:
    def __init__(self, db: Database):
        self.db = db
        self._cache: dict = {}

    async def get(self, guild_id: int, key: str):
        cache_key = f"{guild_id}:{key}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        val = await self.db.get_config(guild_id, key, DEFAULTS.get(key))
        self._cache[cache_key] = val
        return val

    async def set(self, guild_id: int, key: str, value):
        await self.db.set_config(guild_id, key, value)
        self._cache[f"{guild_id}:{key}"] = value

    async def get_all(self, guild_id: int) -> dict:
        result = {}
        for key, default in DEFAULTS.items():
            result[key] = await self.get(guild_id, key)
        return result

    def invalidate(self, guild_id: int, key: str = None):
        if key:
            self._cache.pop(f"{guild_id}:{key}", None)
        else:
            keys = [k for k in self._cache if k.startswith(f"{guild_id}:")]
            for k in keys:
                del self._cache[k]
