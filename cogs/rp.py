"""
Cog RP — Commandes spécifiques au RP Nova Life pour le Cartel 13
"""

import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
import random

from utils.helpers import cartel_embed, CARTEL_COLOR


CARTEL_PHRASES = [
    "Le Cartel 13 ne pardonne pas. Le Cartel 13 n'oublie pas.",
    "La loyauté avant tout. La trahison se paie cash.",
    "Dans les rues de Nova Life, on respecte le Cartel ou on disparaît.",
    "Le sang lie, les affaires enrichissent.",
    "On monte ensemble ou on tombe séparément.",
]


class RP(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config

    rp_group = app_commands.Group(name="rp", description="Commandes RP pour Nova Life — Cartel 13")

    @rp_group.command(name="annonce", description="Publier une annonce officielle du Cartel")
    @app_commands.describe(
        titre="Titre de l'annonce",
        contenu="Contenu de l'annonce",
        mention="Mentionner @everyone ou @here"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def rp_annonce(self, interaction: discord.Interaction, titre: str, contenu: str,
                         mention: str = None):
        embed = cartel_embed(
            title=f"📢 {titre}",
            description=contenu
        )
        embed.set_author(
            name=f"Cartel 13 — Annonce officielle",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )
        embed.set_footer(text=f"Signé par {interaction.user.display_name} • {datetime.utcnow().strftime('%d/%m/%Y')}")

        content = mention if mention in ["@everyone", "@here"] else None
        await interaction.channel.send(content=content, embed=embed)
        await interaction.response.send_message("✅ Annonce publiée.", ephemeral=True)

    @rp_group.command(name="deal", description="Proposer ou enregistrer un deal RP")
    @app_commands.describe(
        partenaire="Avec qui ?",
        description="Détails du deal",
        valeur="Valeur estimée ($)"
    )
    async def rp_deal(self, interaction: discord.Interaction, partenaire: str,
                      description: str, valeur: str = "Non précisée"):
        embed = cartel_embed(
            title="🤝 Nouveau deal — Cartel 13",
            description=(
                f"**Partenaire :** {partenaire}\n"
                f"**Valeur :** {valeur}\n\n"
                f"**Description :**\n{description}"
            )
        )
        embed.set_footer(text=f"Proposé par {interaction.user.display_name} • {datetime.utcnow().strftime('%d/%m/%Y %H:%M')}")
        await interaction.response.send_message(embed=embed)

    @rp_group.command(name="alerte", description="Lancer une alerte RP (police, rival, etc.)")
    @app_commands.describe(type_alerte="Type d'alerte", zone="Zone concernée", details="Détails")
    async def rp_alerte(self, interaction: discord.Interaction,
                        type_alerte: str, zone: str, details: str = ""):
        colors = {"police": 0x3498DB, "rival": 0xE74C3C, "neutre": 0xF39C12}
        color = colors.get(type_alerte.lower(), CARTEL_COLOR)

        embed = discord.Embed(
            title=f"🚨 ALERTE — {type_alerte.upper()}",
            description=f"**Zone :** {zone}\n{'**Détails :** ' + details if details else ''}",
            color=color,
            timestamp=datetime.utcnow()
        )
        embed.set_footer(text=f"Signalé par {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed)

    @rp_group.command(name="fiche", description="Afficher la fiche RP complète d'un membre")
    @app_commands.describe(membre="Membre à consulter")
    async def rp_fiche(self, interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        data = await self.db.get_member(target.id, interaction.guild_id)

        grade = data["grade"] if data else "Inconnu"
        ig_name = data["in_game_name"] if data and data["in_game_name"] else "Non renseigné"
        joined = data["joined_cartel"][:10] if data and data["joined_cartel"] else "Inconnu"
        notes = data["notes"] if data and data["notes"] else "Aucune note"

        embed = cartel_embed(
            title=f"📋 Fiche RP — {target.display_name}",
            description=random.choice(CARTEL_PHRASES)
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="👤 Pseudo Discord", value=str(target), inline=True)
        embed.add_field(name="🎭 Pseudo IG", value=ig_name, inline=True)
        embed.add_field(name="🎖️ Grade", value=grade, inline=True)
        embed.add_field(name="📅 Dans le cartel depuis", value=joined, inline=True)
        embed.add_field(name="📝 Notes", value=notes, inline=False)
        embed.set_footer(text="Cartel 13 • Nova Life RP")

        await interaction.response.send_message(embed=embed)

    @rp_group.command(name="reuniondebriefing", description="Créer un post de réunion/débriefing")
    @app_commands.describe(titre="Sujet de la réunion", resume="Résumé / points abordés", decisions="Décisions prises")
    @app_commands.default_permissions(manage_messages=True)
    async def rp_meeting(self, interaction: discord.Interaction, titre: str, resume: str, decisions: str = ""):
        embed = cartel_embed(
            title=f"📝 Réunion — {titre}",
            description=f"**Date :** {datetime.utcnow().strftime('%d/%m/%Y à %H:%M')} UTC\n**Animée par :** {interaction.user.mention}"
        )
        embed.add_field(name="📋 Résumé", value=resume, inline=False)
        if decisions:
            embed.add_field(name="✅ Décisions prises", value=decisions, inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="ping", description="Vérifier la latence du bot")
    async def ping(self, interaction: discord.Interaction):
        latency = round(self.bot.latency * 1000)
        embed = cartel_embed(
            title="🏓 Pong !",
            description=f"Latence : **{latency}ms**"
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="aide", description="Afficher l'aide du bot Cartel 13")
    async def aide(self, interaction: discord.Interaction):
        embed = cartel_embed(
            title="📖 Aide — Bot Cartel 13",
            description="Voici toutes les commandes disponibles :"
        )
        embed.add_field(name="🎫 Tickets", value=(
            "`/ticket setup` — Créer le panneau\n"
            "`/ticket close` — Fermer un ticket\n"
            "`/ticket add/remove @membre`\n"
            "`/ticket list` — Voir les tickets ouverts\n"
            "`/ticket setdelay <h>` — Délai auto-fermeture"
        ), inline=False)
        embed.add_field(name="🎖️ Hiérarchie", value=(
            "`/grade set @membre <grade>` — Attribuer un grade\n"
            "`/grade info [@membre]` — Voir un grade\n"
            "`/grade list` — Liste des membres\n"
            "`/grade promo @membre <grade>` — Annoncer une promo\n"
            "`/membre <pseudo>` — Enregistrer son pseudo IG"
        ), inline=False)
        embed.add_field(name="📋 Recrutement", value=(
            "`/recrutement postuler` — Déposer une candidature"
        ), inline=False)
        embed.add_field(name="📊 Activité", value=(
            "`/activite check` — Voir les inactifs\n"
            "`/activite voir [@membre]`\n"
            "`/activite config` — Configurer les seuils"
        ), inline=False)
        embed.add_field(name="🛡️ Modération", value=(
            "`/warn /mute /unmute /kick /ban /unban /clear /logs`"
        ), inline=False)
        embed.add_field(name="🎭 RP Nova Life", value=(
            "`/rp annonce` `/rp deal` `/rp alerte`\n"
            "`/rp fiche` `/rp reuniondebriefing`"
        ), inline=False)
        embed.add_field(name="⚙️ Configuration (Admin)", value=(
            "`/config panel` — Panneau principal\n"
            "`/config salon logs/bienvenue/tickets/candidatures/archives`\n"
            "`/config role staff/officier/membre`\n"
            "`/msg edit/voir <clé>` — Messages perso\n"
            "`/status` — État du bot"
        ), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(RP(bot))
