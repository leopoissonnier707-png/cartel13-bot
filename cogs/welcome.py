"""
Cog Welcome — Message de bienvenue automatique pour les nouveaux membres
"""

import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime

from utils.helpers import cartel_embed, format_message


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        guild = member.guild
        await self.db.upsert_member(
            member.id, guild.id,
            grade="Prospect",
            last_seen=datetime.utcnow().isoformat()
        )

        # Message dans le salon bienvenue
        welcome_channel_id = await self.config.get(guild.id, "welcome_channel")
        if welcome_channel_id:
            channel = guild.get_channel(welcome_channel_id)
            if channel:
                custom_msg = await self.db.get_message(guild.id, "bienvenue", None)
                default_msg = (
                    f"🔫 **Bienvenue dans le Cartel 13, {member.mention} !**\n\n"
                    f"Tu viens d'entrer dans l'un des cartels les plus redoutés de Nova Life.\n\n"
                    f"• Lis les règles du serveur\n"
                    f"• Ouvre un ticket **Recrutement** pour rejoindre le cartel\n"
                    f"• Enregistre ton pseudo IG avec `/membre <pseudo>`\n\n"
                    f"*Fais tes preuves et peut-être qu'on te fera une place.* 🩸"
                )
                msg = format_message(
                    custom_msg or default_msg,
                    user=member.mention,
                    serveur=guild.name,
                    date=datetime.utcnow().strftime("%d/%m/%Y")
                )
                embed = cartel_embed(
                    title=f"👋 Nouveau sur le serveur",
                    description=msg
                )
                embed.set_thumbnail(url=member.display_avatar.url)
                embed.set_footer(text=f"Membre #{guild.member_count} • Cartel 13")
                await channel.send(embed=embed)

        # DM de bienvenue
        try:
            dm_embed = cartel_embed(
                title="🔫 Bienvenue dans le Discord du Cartel 13",
                description=(
                    f"Salut **{member.display_name}** !\n\n"
                    f"Tu viens de rejoindre le serveur Discord officiel du **Cartel 13** sur Nova Life.\n\n"
                    f"**Par où commencer :**\n"
                    f"• Lis les règles du serveur\n"
                    f"• Enregistre ton pseudo in-game : `/membre <ton pseudo>`\n"
                    f"• Postule pour rejoindre le cartel : `/recrutement postuler`\n\n"
                    f"*On te regarde.* 👁️"
                )
            )
            await member.send(embed=dm_embed)
        except discord.Forbidden:
            pass

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        log_channel_id = await self.config.get(member.guild.id, "log_channel")
        if not log_channel_id:
            return
        channel = member.guild.get_channel(log_channel_id)
        if channel:
            embed = cartel_embed(
                title="🚪 Membre parti",
                description=f"**{member}** ({member.mention}) a quitté le serveur.\nMembres restants : {member.guild.member_count}",
                color=0x95A5A6
            )
            embed.set_thumbnail(url=member.display_avatar.url)
            await channel.send(embed=embed)

    @app_commands.command(name="bienvenue", description="Envoyer manuellement un message de bienvenue")
    @app_commands.describe(membre="Membre à accueillir")
    @app_commands.default_permissions(manage_messages=True)
    async def manual_welcome(self, interaction: discord.Interaction, membre: discord.Member):
        await self.on_member_join(membre)
        await interaction.response.send_message(f"✅ Message de bienvenue envoyé pour {membre.mention}.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Welcome(bot))
