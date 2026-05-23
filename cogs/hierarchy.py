"""
Cog Hiérarchie — Gestion des grades, promotions et recrutement du Cartel 13
"""

import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime
import json

from utils.helpers import (
    cartel_embed, success_embed, error_embed, warning_embed, info_embed,
    has_staff_role, send_log, CARTEL_COLOR
)


class ApplicationModal(discord.ui.Modal, title="📋 Candidature — Cartel 13"):
    def __init__(self, questions: list):
        super().__init__()
        self.questions = questions
        for i, q in enumerate(questions[:5]):
            self.add_item(discord.ui.TextInput(
                label=q[:45],
                style=discord.TextStyle.paragraph if i >= 2 else discord.TextStyle.short,
                required=True,
                max_length=500
            ))

    async def on_submit(self, interaction: discord.Interaction):
        answers = {}
        for i, item in enumerate(self.children):
            answers[self.questions[i]] = item.value
        cog = interaction.client.cogs.get("Hierarchy")
        if cog:
            await cog.submit_application(interaction, answers)


class ApplicationVoteView(discord.ui.View):
    def __init__(self, app_id: int):
        super().__init__(timeout=None)
        self.app_id = app_id

    @discord.ui.button(label="Accepter", style=discord.ButtonStyle.success, emoji="✅", custom_id="vote_yes")
    async def vote_yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = interaction.client.cogs.get("Hierarchy")
        if cog:
            await cog.process_vote(interaction, self.app_id, "yes")

    @discord.ui.button(label="Refuser", style=discord.ButtonStyle.danger, emoji="❌", custom_id="vote_no")
    async def vote_no(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = interaction.client.cogs.get("Hierarchy")
        if cog:
            await cog.process_vote(interaction, self.app_id, "no")


class Hierarchy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config

    # ─── Groupe /grade ────────────────────────────────────────────────────

    grade_group = app_commands.Group(name="grade", description="Gestion des grades du Cartel 13")

    @grade_group.command(name="set", description="Attribue un grade à un membre")
    @app_commands.describe(membre="Membre à modifier", grade="Nouveau grade")
    @app_commands.default_permissions(manage_roles=True)
    async def grade_set(self, interaction: discord.Interaction, membre: discord.Member, grade: str):
        await interaction.response.defer(ephemeral=True)
        grades = await self.config.get(interaction.guild_id, "grades")
        grade_names = [g["name"] for g in grades]

        if grade not in grade_names:
            await interaction.followup.send(
                f"❌ Grade invalide. Grades disponibles : {', '.join(grade_names)}", ephemeral=True
            )
            return

        # Retirer les anciens rôles de grade
        for g in grades:
            role = discord.utils.get(interaction.guild.roles, name=g["name"])
            if role and role in membre.roles:
                await membre.remove_roles(role, reason=f"Changement de grade par {interaction.user}")

        # Ajouter le nouveau rôle
        new_role = discord.utils.get(interaction.guild.roles, name=grade)
        if not new_role:
            grade_data = next(g for g in grades if g["name"] == grade)
            new_role = await interaction.guild.create_role(
                name=grade,
                color=discord.Color(grade_data["color"]),
                reason="Création automatique du rôle de grade"
            )
        await membre.add_roles(new_role, reason=f"Grade attribué par {interaction.user}")

        # Mettre à jour en base
        await self.db.upsert_member(membre.id, interaction.guild_id, grade=grade)

        embed = success_embed(
            f"Grade modifié",
            f"**{membre.display_name}** est maintenant **{grade}** 🔫"
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

        # Log
        log_channel_id = await self.config.get(interaction.guild_id, "log_channel")
        log_embed = cartel_embed(
            title="🎖️ Changement de grade",
            description=f"👤 {membre.mention}\n🎖️ Nouveau grade : **{grade}**\n👮 Par : {interaction.user.mention}"
        )
        await send_log(self.bot, interaction.guild, log_embed, log_channel_id)
        await self.db.add_mod_log(interaction.guild_id, interaction.user.id, membre.id, f"grade:{grade}")

        # DM au membre
        try:
            dm_embed = cartel_embed(
                title="🎖️ Changement de grade — Cartel 13",
                description=f"Ton grade a été modifié par **{interaction.user.display_name}**.\n\n🆕 Nouveau grade : **{grade}**"
            )
            await membre.send(embed=dm_embed)
        except discord.Forbidden:
            pass

    @grade_group.command(name="info", description="Affiche le grade d'un membre")
    @app_commands.describe(membre="Membre à consulter")
    async def grade_info(self, interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        member_data = await self.db.get_member(target.id, interaction.guild_id)
        grade = member_data["grade"] if member_data else "Non enregistré"
        joined = member_data["joined_cartel"][:10] if member_data and member_data["joined_cartel"] else "Inconnu"
        ig_name = member_data["in_game_name"] if member_data and member_data["in_game_name"] else "Non renseigné"

        embed = cartel_embed(
            title=f"🎖️ Fiche — {target.display_name}",
            description=f"**Grade :** {grade}\n**Pseudo IG :** {ig_name}\n**Dans le cartel depuis :** {joined}"
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @grade_group.command(name="list", description="Liste tous les membres et leurs grades")
    async def grade_list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        members = await self.db.get_all_members(interaction.guild_id)
        if not members:
            await interaction.followup.send("ℹ️ Aucun membre enregistré.", ephemeral=True)
            return

        grades = await self.config.get(interaction.guild_id, "grades")
        grade_names = [g["name"] for g in grades]

        embed = cartel_embed(title="📋 Membres du Cartel 13", description=f"**{len(members)} membre(s) enregistré(s)**\n")

        by_grade = {}
        for m in members:
            g = m["grade"] or "Non classé"
            by_grade.setdefault(g, []).append(m)

        for grade_name in grade_names:
            if grade_name in by_grade:
                member_list = []
                for m in by_grade[grade_name]:
                    user = interaction.guild.get_member(m["user_id"])
                    name = user.display_name if user else f"ID:{m['user_id']}"
                    member_list.append(name)
                embed.add_field(
                    name=f"🎖️ {grade_name} ({len(member_list)})",
                    value="\n".join(f"• {n}" for n in member_list[:10]) or "—",
                    inline=True
                )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @grade_group.command(name="promo", description="Annonce une promotion en public")
    @app_commands.describe(membre="Membre promu", nouveau_grade="Nouveau grade", raison="Raison de la promotion")
    @app_commands.default_permissions(manage_roles=True)
    async def grade_promo(self, interaction: discord.Interaction, membre: discord.Member,
                          nouveau_grade: str, raison: str = "Mérites reconnus par la hiérarchie"):
        await self.grade_set.callback(self, interaction, membre, nouveau_grade)
        embed = cartel_embed(
            title="🎉 Promotion officielle — Cartel 13",
            description=(
                f"Le Cartel 13 est fier d'annoncer la promotion de {membre.mention} !\n\n"
                f"🎖️ **Nouveau grade :** {nouveau_grade}\n"
                f"📝 **Raison :** {raison}\n\n"
                f"*Félicitations, continue comme ça.* 🔫"
            )
        )
        embed.set_thumbnail(url=membre.display_avatar.url)
        await interaction.channel.send(embed=embed)

    # ─── Groupe /recrutement ──────────────────────────────────────────────

    recruit_group = app_commands.Group(name="recrutement", description="Système de recrutement du Cartel 13")

    @recruit_group.command(name="postuler", description="Déposer une candidature pour rejoindre le Cartel 13")
    async def apply(self, interaction: discord.Interaction):
        enabled = await self.config.get(interaction.guild_id, "recruitment_enabled")
        if not enabled:
            await interaction.response.send_message("❌ Le recrutement est actuellement fermé.", ephemeral=True)
            return

        # Vérifier si déjà dans le cartel
        member_data = await self.db.get_member(interaction.user.id, interaction.guild_id)
        if member_data and member_data["grade"] not in ["Prospect", None]:
            await interaction.response.send_message(
                "❌ Tu es déjà membre du Cartel 13.", ephemeral=True
            )
            return

        questions = await self.config.get(interaction.guild_id, "recruitment_questions")
        modal = ApplicationModal(questions)
        await interaction.response.send_modal(modal)

    async def submit_application(self, interaction: discord.Interaction, answers: dict):
        guild_id = interaction.guild_id
        app_id = await self.db.create_application(guild_id, interaction.user.id, answers)

        # Envoyer dans le salon de recrutement
        app_channel_id = await self.config.get(guild_id, "application_channel")
        app_channel = interaction.guild.get_channel(app_channel_id) if app_channel_id else None

        if not app_channel:
            await interaction.followup.send(
                "✅ Candidature envoyée ! Le staff va l'examiner bientôt.", ephemeral=True
            )
            return

        min_votes = await self.config.get(guild_id, "recruitment_min_votes")
        embed = cartel_embed(
            title=f"📋 Nouvelle candidature #{app_id}",
            description=f"**Candidat :** {interaction.user.mention} ({interaction.user})\n**Date :** {datetime.utcnow().strftime('%d/%m/%Y à %H:%M')}"
        )
        for question, answer in answers.items():
            embed.add_field(name=f"❓ {question[:256]}", value=answer[:1024] or "—", inline=False)
        embed.set_footer(text=f"Votes requis pour acceptation : {min_votes} • Cartel 13")
        embed.set_thumbnail(url=interaction.user.display_avatar.url)

        view = ApplicationVoteView(app_id)
        msg = await app_channel.send(embed=embed, view=view)

        # Sauvegarder le message_id
        await self.db.db.execute(
            "UPDATE applications SET message_id=? WHERE id=?", (msg.id, app_id)
        )
        await self.db.db.commit()

        await interaction.followup.send(
            f"✅ Ta candidature **#{app_id}** a été soumise ! Le staff va voter. Tu recevras une notification par DM.",
            ephemeral=True
        )

    async def process_vote(self, interaction: discord.Interaction, app_id: int, vote: str):
        guild_id = interaction.guild_id
        officer_roles = await self.config.get(guild_id, "officer_roles")
        is_officer = await has_staff_role(interaction.user, officer_roles)
        if not is_officer:
            await interaction.response.send_message("❌ Seuls les officiers peuvent voter.", ephemeral=True)
            return

        success = await self.db.vote_application(app_id, interaction.user.id, vote)
        if not success:
            await interaction.response.send_message("❌ Tu as déjà voté pour cette candidature.", ephemeral=True)
            return

        app = await self.db.get_application(app_id)
        min_votes = await self.config.get(guild_id, "recruitment_min_votes")
        yes = app["votes_yes"]
        no = app["votes_no"]

        await interaction.response.send_message(
            f"✅ Vote enregistré ! Résultat actuel : **{yes}** ✅ / **{no}** ❌",
            ephemeral=True
        )

        # Vérifier si seuil atteint
        if yes >= min_votes:
            await self._accept_application(interaction, app)
        elif no >= min_votes:
            await self._refuse_application(interaction, app)

    async def _accept_application(self, interaction: discord.Interaction, app):
        guild = interaction.guild
        user = guild.get_member(app["user_id"])
        if not user:
            return

        # Attribuer le rôle Recrue
        member_role_id = await self.config.get(guild.id, "member_role")
        if member_role_id:
            role = guild.get_role(member_role_id)
            if role:
                await user.add_roles(role, reason="Candidature acceptée")

        await self.db.upsert_member(user.id, guild.id, grade="Recrue")
        await self.db.db.execute(
            "UPDATE applications SET status='accepted' WHERE id=?", (app["id"],)
        )
        await self.db.db.commit()

        embed = cartel_embed(
            title="🎉 Candidature acceptée !",
            description=f"{user.mention} a été **accepté** dans le Cartel 13 !\n\nBienvenue dans la famille. 🔫",
            color=0x2ECC71
        )
        await interaction.channel.send(embed=embed)

        try:
            dm = cartel_embed(
                title="✅ Candidature acceptée — Cartel 13",
                description="Félicitations ! Ta candidature a été acceptée par le staff du Cartel 13.\n\nBienvenue dans la famille, Recrue. 🔫"
            )
            await user.send(embed=dm)
        except discord.Forbidden:
            pass

    async def _refuse_application(self, interaction: discord.Interaction, app):
        guild = interaction.guild
        user = guild.get_member(app["user_id"])

        await self.db.db.execute(
            "UPDATE applications SET status='refused' WHERE id=?", (app["id"],)
        )
        await self.db.db.commit()

        embed = cartel_embed(
            title="❌ Candidature refusée",
            description=f"La candidature de {f'<@{app[\"user_id\"]}>' } a été **refusée** par le staff.",
            color=0xE74C3C
        )
        await interaction.channel.send(embed=embed)

        if user:
            try:
                dm = cartel_embed(
                    title="❌ Candidature refusée — Cartel 13",
                    description="Malheureusement, ta candidature n'a pas été retenue cette fois-ci.\n\nTu peux retenter ta chance plus tard."
                )
                await user.send(embed=dm)
            except discord.Forbidden:
                pass

    # ─── Commande /membre ─────────────────────────────────────────────────

    @app_commands.command(name="membre", description="Enregistre ton pseudo en jeu dans le Cartel")
    @app_commands.describe(pseudo_ig="Ton pseudo in-game sur Nova Life")
    async def set_ig_name(self, interaction: discord.Interaction, pseudo_ig: str):
        await self.db.upsert_member(
            interaction.user.id, interaction.guild_id,
            in_game_name=pseudo_ig,
            last_seen=datetime.utcnow().isoformat()
        )
        await interaction.response.send_message(
            f"✅ Pseudo in-game enregistré : **{pseudo_ig}**", ephemeral=True
        )


async def setup(bot):
    await bot.add_cog(Hierarchy(bot))
