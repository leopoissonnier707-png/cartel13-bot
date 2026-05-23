"""
Cog Modération — Système complet de modération (warn, mute, kick, ban, logs)
"""

import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime, timedelta

from utils.helpers import (
    cartel_embed, success_embed, error_embed, warning_embed,
    has_staff_role, send_log, CARTEL_COLOR
)


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config

    async def _check_perms(self, interaction: discord.Interaction) -> bool:
        staff_roles = await self.config.get(interaction.guild_id, "staff_roles")
        if not await has_staff_role(interaction.user, staff_roles):
            await interaction.response.send_message("❌ Permission refusée.", ephemeral=True)
            return False
        return True

    async def _log_action(self, guild, mod, target, action, reason):
        await self.db.add_mod_log(guild.id, mod.id, target.id if target else None, action, reason)
        log_channel_id = await self.config.get(guild.id, "log_channel")
        embed = cartel_embed(
            title=f"🔨 Action de modération — {action.upper()}",
            description=(
                f"**Modérateur :** {mod.mention}\n"
                f"**Cible :** {target.mention if target else 'N/A'}\n"
                f"**Raison :** {reason or 'Aucune raison fournie'}\n"
                f"**Date :** {datetime.utcnow().strftime('%d/%m/%Y %H:%M')} UTC"
            ),
            color=0xE74C3C
        )
        await send_log(self.bot, guild, embed, log_channel_id)

    # ─── /warn ────────────────────────────────────────────────────────────

    @app_commands.command(name="warn", description="Avertir un membre")
    @app_commands.describe(membre="Membre à avertir", raison="Raison de l'avertissement")
    @app_commands.default_permissions(manage_messages=True)
    async def warn(self, interaction: discord.Interaction, membre: discord.Member, raison: str = "Comportement inapproprié"):
        if not await self._check_perms(interaction):
            return

        embed = warning_embed(
            f"Avertissement reçu",
            f"Tu as reçu un avertissement sur le serveur **{interaction.guild.name}**.\n\n"
            f"**Raison :** {raison}\n"
            f"**Par :** {interaction.user.display_name}"
        )
        try:
            await membre.send(embed=embed)
        except discord.Forbidden:
            pass

        await self._log_action(interaction.guild, interaction.user, membre, "warn", raison)
        await interaction.response.send_message(
            embed=success_embed(f"⚠️ {membre.display_name} averti", f"Raison : {raison}"),
            ephemeral=True
        )

    # ─── /mute ────────────────────────────────────────────────────────────

    @app_commands.command(name="mute", description="Mettre un membre en sourdine")
    @app_commands.describe(membre="Membre à muter", duree="Durée en minutes (0 = permanent)", raison="Raison")
    @app_commands.default_permissions(moderate_members=True)
    async def mute(self, interaction: discord.Interaction, membre: discord.Member,
                   duree: int = 60, raison: str = "Violation des règles"):
        if not await self._check_perms(interaction):
            return

        if membre.guild_permissions.administrator:
            await interaction.response.send_message("❌ Impossible de muter un administrateur.", ephemeral=True)
            return

        # Timeout Discord natif
        until = datetime.utcnow() + timedelta(minutes=duree) if duree > 0 else None
        try:
            await membre.timeout(until, reason=raison)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Je n'ai pas la permission.", ephemeral=True)
            return

        duree_str = f"{duree} minute(s)" if duree > 0 else "permanent"
        await self._log_action(interaction.guild, interaction.user, membre, "mute", f"{raison} ({duree_str})")

        try:
            dm = warning_embed(
                "Tu as été mis en sourdine",
                f"**Serveur :** {interaction.guild.name}\n**Durée :** {duree_str}\n**Raison :** {raison}"
            )
            await membre.send(embed=dm)
        except discord.Forbidden:
            pass

        await interaction.response.send_message(
            embed=success_embed(f"🔇 {membre.display_name} muté ({duree_str})", f"Raison : {raison}"),
            ephemeral=True
        )

    # ─── /unmute ──────────────────────────────────────────────────────────

    @app_commands.command(name="unmute", description="Retirer la sourdine d'un membre")
    @app_commands.describe(membre="Membre à démuter")
    @app_commands.default_permissions(moderate_members=True)
    async def unmute(self, interaction: discord.Interaction, membre: discord.Member):
        if not await self._check_perms(interaction):
            return
        try:
            await membre.timeout(None)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Permission refusée.", ephemeral=True)
            return
        await self._log_action(interaction.guild, interaction.user, membre, "unmute", None)
        await interaction.response.send_message(
            embed=success_embed(f"🔊 {membre.display_name} démute"), ephemeral=True
        )

    # ─── /kick ────────────────────────────────────────────────────────────

    @app_commands.command(name="kick", description="Expulser un membre du serveur")
    @app_commands.describe(membre="Membre à expulser", raison="Raison")
    @app_commands.default_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, membre: discord.Member,
                   raison: str = "Comportement contraire aux règles du Cartel"):
        if not await self._check_perms(interaction):
            return
        if membre.guild_permissions.administrator:
            await interaction.response.send_message("❌ Impossible d'expulser un administrateur.", ephemeral=True)
            return

        try:
            dm = error_embed(
                "Tu as été expulsé du serveur",
                f"**Serveur :** {interaction.guild.name}\n**Raison :** {raison}"
            )
            await membre.send(embed=dm)
        except discord.Forbidden:
            pass

        await membre.kick(reason=raison)
        await self._log_action(interaction.guild, interaction.user, membre, "kick", raison)
        await interaction.response.send_message(
            embed=success_embed(f"👢 {membre.display_name} expulsé", f"Raison : {raison}"),
            ephemeral=True
        )

    # ─── /ban ─────────────────────────────────────────────────────────────

    @app_commands.command(name="ban", description="Bannir un membre du serveur")
    @app_commands.describe(membre="Membre à bannir", raison="Raison", supprimer_messages="Jours de messages à supprimer")
    @app_commands.default_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, membre: discord.Member,
                  raison: str = "Violation grave des règles du Cartel", supprimer_messages: int = 1):
        if not await self._check_perms(interaction):
            return
        if membre.guild_permissions.administrator:
            await interaction.response.send_message("❌ Impossible de bannir un administrateur.", ephemeral=True)
            return

        try:
            dm = error_embed(
                "Tu as été banni du serveur",
                f"**Serveur :** {interaction.guild.name}\n**Raison :** {raison}"
            )
            await membre.send(embed=dm)
        except discord.Forbidden:
            pass

        await membre.ban(reason=raison, delete_message_days=min(supprimer_messages, 7))
        await self._log_action(interaction.guild, interaction.user, membre, "ban", raison)
        await interaction.response.send_message(
            embed=success_embed(f"🔨 {membre.display_name} banni", f"Raison : {raison}"),
            ephemeral=True
        )

    # ─── /unban ───────────────────────────────────────────────────────────

    @app_commands.command(name="unban", description="Débannir un utilisateur")
    @app_commands.describe(user_id="ID Discord de l'utilisateur")
    @app_commands.default_permissions(ban_members=True)
    async def unban(self, interaction: discord.Interaction, user_id: str):
        if not await self._check_perms(interaction):
            return
        try:
            user = await self.bot.fetch_user(int(user_id))
            await interaction.guild.unban(user)
            await self._log_action(interaction.guild, interaction.user, user, "unban", None)
            await interaction.response.send_message(
                embed=success_embed(f"✅ {user} débanni"), ephemeral=True
            )
        except (discord.NotFound, ValueError):
            await interaction.response.send_message("❌ Utilisateur introuvable.", ephemeral=True)

    # ─── /clear ───────────────────────────────────────────────────────────

    @app_commands.command(name="clear", description="Supprimer des messages en masse")
    @app_commands.describe(nombre="Nombre de messages à supprimer (1-100)")
    @app_commands.default_permissions(manage_messages=True)
    async def clear(self, interaction: discord.Interaction, nombre: int):
        if not await self._check_perms(interaction):
            return
        nombre = max(1, min(nombre, 100))
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=nombre)
        await self._log_action(interaction.guild, interaction.user, None, "clear", f"{len(deleted)} messages supprimés dans #{interaction.channel.name}")
        await interaction.followup.send(
            embed=success_embed(f"🗑️ {len(deleted)} message(s) supprimé(s)"), ephemeral=True
        )

    # ─── /logs ────────────────────────────────────────────────────────────

    @app_commands.command(name="logs", description="Afficher les derniers logs de modération")
    @app_commands.describe(limite="Nombre de logs à afficher")
    @app_commands.default_permissions(manage_messages=True)
    async def logs(self, interaction: discord.Interaction, limite: int = 10):
        if not await self._check_perms(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        logs = await self.db.get_mod_logs(interaction.guild_id, min(limite, 25))
        if not logs:
            await interaction.followup.send("ℹ️ Aucun log de modération.", ephemeral=True)
            return

        embed = cartel_embed(title=f"📋 Logs de modération ({len(logs)})")
        for log in logs:
            mod = interaction.guild.get_member(log["mod_id"])
            mod_name = mod.display_name if mod else f"ID:{log['mod_id']}"
            target = f"<@{log['target_id']}>" if log["target_id"] else "N/A"
            ts = log["timestamp"][:16].replace("T", " ")
            embed.add_field(
                name=f"{log['action'].upper()} — {ts}",
                value=f"🛡️ {mod_name} → {target}\n📝 {log['reason'] or 'Aucune raison'}",
                inline=False
            )
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
