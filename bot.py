"""
╔══════════════════════════════════════════════════════════════╗
║           CARTEL 13 — Bot Discord RP Nova Life               ║
║           Développé pour le serveur du Cartel Treize         ║
╚══════════════════════════════════════════════════════════════╝
"""

import discord
from discord.ext import commands, tasks
import asyncio
import os
import logging
from utils.database import Database
from utils.config_manager import ConfigManager

import os
os.makedirs("data", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("data/bot.log"),
        logging.StreamHandler()
    ]
)

intents = discord.Intents.all()

class Cartel13Bot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix="!",
            intents=intents,
            help_command=None,
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="le Cartel 13 🔫"
            )
        )
        self.db = Database("data/cartel13.db")
        self.config = ConfigManager(self.db)

    async def setup_hook(self):
        await self.db.init()
        cogs = [
            "cogs.tickets",
            "cogs.hierarchy",
            "cogs.activity",
            "cogs.moderation",
            "cogs.config",
            "cogs.welcome",
            "cogs.rp",
        ]
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logging.info(f"✅ Cog chargé : {cog}")
            except Exception as e:
                logging.error(f"❌ Erreur chargement {cog}: {e}")

        await self.tree.sync()
        logging.info("✅ Slash commands synchronisées")

    async def on_ready(self):
        logging.info(f"🔫 Cartel 13 Bot connecté en tant que {self.user} (ID: {self.user.id})")
        logging.info(f"📡 Présent sur {len(self.guilds)} serveur(s)")

bot = Cartel13Bot()

if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("❌ ERREUR : Variable d'environnement DISCORD_TOKEN introuvable.")
        print("   Créez un fichier .env avec : DISCORD_TOKEN=votre_token_ici")
        exit(1)
    bot.run(token)
