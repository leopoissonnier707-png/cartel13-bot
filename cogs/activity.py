"""
Cog Activité — Suivi de l'activité des membres, rappels automatiques, kick inactifs
"""

import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta

from utils.helpers import cartel_embed, warning_embed, send_log


class Activity(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config
        self.check_activity.start()

    def cog_unload(self):
        self.check_activity.cancel()

    # ─── Événements ───────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        await self.db.upsert_member(
            message.author.id, message.guild.id,
            last_seen=datetime.utcnow().isoformat()
        )

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before, after):
        if after.channel:
            await self.db.upsert_member(
                member.id, member.guild.id,
                last_seen=datetime.utcnow().isoformat()
            )

    # ─── Commandes slash ──────────────────────────────────────────────────

    activity_group = app_commands.Group(name="activite", description="Gestion de l'activité des membres")

    @activity_group.command(name="check", description="Vérifie l'activité de tous les membres")
    @app_commands.default_permissions(manage_roles=True)
    async def activity_check(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        warn_days = await self.config.get(interaction.guild_id, "activity_warn_days")
        members = await self.db.get_inactive_members(interaction.guild_id, warn_days * 24)

        if not members:
            await interaction.followup.send("✅ Tous les membres sont actifs !", ephemeral=True)
            return

        embed = cartel_embed(
            title=f"⚠️ Membres inactifs (+{warn_days} jours)",
            description=f"**{len(members)} membre(s)** sans activité depuis plus de {warn_days} jours :"
        )
        for m in members[:20]:
            user = interaction.guild.get_member(m["user_id"])
            name = user.mention if user else f"ID:{m['user_id']}"
            last = m["last_seen"][:10] if m["last_seen"] else "Jamais"
            embed.add_field(name=name, value=f"Dernière activité : {last}", inline=True)

        await interaction.followup.send(embed=embed, ephemeral=True)

    @activity_group.command(name="voir", description="Voir la dernière activité d'un membre")
    @app_commands.describe(membre="Membre à vérifier")
    async def activity_view(self, interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        data = await self.db.get_member(target.id, interaction.guild_id)
        if not data or not data["last_seen"]:
            await interaction.response.send_message(
                f"ℹ️ Aucune donnée d'activité pour {target.display_name}.", ephemeral=True
            )
            return
        last = datetime.fromisoformat(data["last_seen"])
        delta = datetime.utcnow() - last
        days = delta.days
        hours = delta.seconds // 3600

        embed = cartel_embed(
            title=f"📊 Activité — {target.display_name}",
            description=(
                f"**Dernière activité :** {last.strftime('%d/%m/%Y à %H:%M')} UTC\n"
                f"**Inactif depuis :** {days}j {hours}h\n"
                f"**Grade :** {data['grade'] or 'Non classé'}"
            )
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @activity_group.command(name="config", description="Configure les seuils d'inactivité")
    @app_commands.describe(
        jours_warn="Jours avant avertissement DM",
        jours_kick="Jours avant exclusion automatique"
    )
    @app_commands.default_permissions(administrator=True)
    async def activity_config(self, interaction: discord.Interaction,
                               jours_warn: int = None, jours_kick: int = None):
        if jours_warn:
            await self.config.set(interaction.guild_id, "activity_warn_days", jours_warn)
        if jours_kick:
            await self.config.set(interaction.guild_id, "activity_kick_days", jours_kick)

        warn = await self.config.get(interaction.guild_id, "activity_warn_days")
        kick = await self.config.get(interaction.guild_id, "activity_kick_days")
        await interaction.response.send_message(
            f"✅ Config activité mise à jour :\n• Avertissement : **{warn} jours**\n• Exclusion : **{kick} jours**",
            ephemeral=True
        )

    @activity_group.command(name="noter", description="Ajouter une note sur un membre")
    @app_commands.describe(membre="Membre", note="Note à enregistrer")
    @app_commands.default_permissions(manage_roles=True)
    async def activity_note(self, interaction: discord.Interaction, membre: discord.Member, note: str):
        await self.db.upsert_member(membre.id, interaction.guild_id, notes=note)
        await interaction.response.send_message(
            f"✅ Note enregistrée pour **{membre.display_name}** : *{note}*", ephemeral=True
        )

    # ─── Tâche périodique ─────────────────────────────────────────────────

    @tasks.loop(hours=6)
    async def check_activity(self):
        for guild in self.bot.guilds:
            try:
                await self._check_guild_activity(guild)
            except Exception:
                pass

    async def _check_guild_activity(self, guild: discord.Guild):
        enabled = await self.config.get(guild.id, "activity_check_enabled")
        if not enabled:
            return

        warn_days = await self.config.get(guild.id, "activity_warn_days")
        kick_days = await self.config.get(guild.id, "activity_kick_days")
        exempt_roles = await self.config.get(guild.id, "activity_exempt_roles") or []
        log_channel_id = await self.config.get(guild.id, "log_channel")

        now = datetime.utcnow()
        members = await self.db.get_all_members(guild.id)

        for m in members:
            user = guild.get_member(m["user_id"])
            if not user:
                continue

            # Vérifier exemption
            user_role_ids = {r.id for r in user.roles}
            if user_role_ids.intersection(set(exempt_roles)):
                continue

            last_seen = datetime.fromisoformat(m["last_seen"]) if m["last_seen"] else None
            if not last_seen:
                continue

            days_inactive = (now - last_seen).days

            if days_inactive >= kick_days:
                # Auto-kick
                try:
                    dm_embed = cartel_embed(
                        title="🚪 Exclusion pour inactivité — Cartel 13",
                        description=(
                            f"Tu as été exclu du serveur Discord du Cartel 13 pour **inactivité** "
                            f"({days_inactive} jours sans activité).\n\n"
                            "Si tu souhaites revenir, contacte un officier."
                        )
                    )
                    await user.send(embed=dm_embed)
                except discord.Forbidden:
                    pass

                try:
                    await guild.kick(user, reason=f"Inactivité : {days_inactive} jours")
                except discord.Forbidden:
                    pass

                log_embed = cartel_embed(
                    title="🚪 Kick automatique — Inactivité",
                    description=f"👤 {user} | Inactif depuis **{days_inactive} jours**",
                    color=0xE74C3C
                )
                await send_log(self.bot, guild, log_embed, log_channel_id)
                await self.db.add_mod_log(guild.id, self.bot.user.id, user.id, "auto_kick", f"Inactivité {days_inactive}j")

            elif days_inactive >= warn_days and not m["warned"]:
                # Envoyer DM d'avertissement
                try:
                    dm_embed = warning_embed(
                        "Inactivité détectée — Cartel 13",
                        f"Bonjour **{user.display_name}** !\n\n"
                        f"Tu n'as pas donné signe de vie depuis **{days_inactive} jours** sur le serveur Discord du Cartel 13.\n\n"
                        f"⚠️ Sans activité dans les prochains jours, tu risques d'être exclu automatiquement.\n\n"
                        f"Reviens nous dire un mot ! 🔫"
                    )
                    await user.send(embed=dm_embed)
                    await self.db.upsert_member(user.id, guild.id, warned=1)
                except discord.Forbidden:
                    pass

                log_embed = cartel_embed(
                    title="⚠️ Avertissement inactivité envoyé",
                    description=f"👤 {user.mention} | Inactif depuis **{days_inactive} jours**",
                    color=0xF39C12
                )
                await send_log(self.bot, guild, log_embed, log_channel_id)

            elif days_inactive < warn_days and m["warned"]:
                # Réinitialiser le flag warned si le membre est redevenu actif
                await self.db.upsert_member(user.id, guild.id, warned=0)

    @check_activity.before_loop
    async def before_activity(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Activity(bot))
