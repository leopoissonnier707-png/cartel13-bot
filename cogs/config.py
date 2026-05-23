"""
Cog Config — Panneau de configuration interactif pour le Cartel 13
Tout paramétrable via /config
"""

import discord
from discord import app_commands
from discord.ext import commands
import json

from utils.helpers import cartel_embed, success_embed, error_embed, CARTEL_COLOR
from utils.config_manager import DEFAULTS


class ConfigView(discord.ui.View):
    def __init__(self, cog, guild_id: int):
        super().__init__(timeout=120)
        self.cog = cog
        self.guild_id = guild_id

    @discord.ui.select(
        placeholder="Choisir une section à configurer...",
        options=[
            discord.SelectOption(label="Salons", value="channels", emoji="📢", description="Configurer les salons du bot"),
            discord.SelectOption(label="Rôles", value="roles", emoji="🎖️", description="Configurer les rôles staff/officiers"),
            discord.SelectOption(label="Tickets", value="tickets", emoji="🎫", description="Options du système de tickets"),
            discord.SelectOption(label="Activité", value="activity", emoji="📊", description="Seuils d'inactivité"),
            discord.SelectOption(label="Recrutement", value="recruitment", emoji="📋", description="Options de recrutement"),
            discord.SelectOption(label="Messages", value="messages", emoji="💬", description="Personnaliser les messages du bot"),
        ]
    )
    async def section_select(self, interaction: discord.Interaction, select: discord.ui.Select):
        section = select.values[0]
        cog = interaction.client.cogs.get("Config")
        if cog:
            await cog.show_section(interaction, section)


class Config(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config

    config_group = app_commands.Group(name="config", description="Configuration du bot Cartel 13")

    @config_group.command(name="panel", description="Ouvre le panneau de configuration principal")
    @app_commands.default_permissions(administrator=True)
    async def config_panel(self, interaction: discord.Interaction):
        embed = cartel_embed(
            title="⚙️ Panneau de configuration — Cartel 13",
            description=(
                "Bienvenue dans le panneau de configuration du bot.\n\n"
                "Sélectionne une section ci-dessous pour la configurer :\n\n"
                "📢 **Salons** — Définir les salons logs, tickets, archive...\n"
                "🎖️ **Rôles** — Configurer les rôles staff et officiers\n"
                "🎫 **Tickets** — Délais, catégories, messages\n"
                "📊 **Activité** — Seuils d'avertissement et d'exclusion\n"
                "📋 **Recrutement** — Questions, votes requis\n"
                "💬 **Messages** — Personnaliser les messages automatiques"
            )
        )
        view = ConfigView(self, interaction.guild_id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    async def show_section(self, interaction: discord.Interaction, section: str):
        handlers = {
            "channels": self._show_channels,
            "roles": self._show_roles,
            "tickets": self._show_tickets,
            "activity": self._show_activity,
            "recruitment": self._show_recruitment,
            "messages": self._show_messages,
        }
        if section in handlers:
            await handlers[section](interaction)

    async def _show_channels(self, interaction: discord.Interaction):
        g = interaction.guild_id
        ticket_cat = await self.config.get(g, "ticket_category_id")
        log_ch = await self.config.get(g, "log_channel")
        welcome_ch = await self.config.get(g, "welcome_channel")
        app_ch = await self.config.get(g, "application_channel")
        archive_ch = await self.config.get(g, "archive_channel")

        def ch(cid): return f"<#{cid}>" if cid else "❌ Non configuré"

        embed = cartel_embed(
            title="📢 Configuration des salons",
            description=(
                f"**Catégorie tickets :** {ch(ticket_cat)}\n"
                f"**Salon logs :** {ch(log_ch)}\n"
                f"**Salon bienvenue :** {ch(welcome_ch)}\n"
                f"**Salon candidatures :** {ch(app_ch)}\n"
                f"**Salon archives :** {ch(archive_ch)}\n\n"
                f"Utilisez les commandes ci-dessous pour modifier :"
            )
        )
        embed.add_field(name="Commandes", value=(
            "`/config salon logs #salon`\n"
            "`/config salon bienvenue #salon`\n"
            "`/config salon tickets #categorie`\n"
            "`/config salon candidatures #salon`\n"
            "`/config salon archives #salon`"
        ), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _show_tickets(self, interaction: discord.Interaction):
        g = interaction.guild_id
        auto_close = await self.config.get(g, "ticket_auto_close_hours")
        warn_hours = await self.config.get(g, "ticket_warn_hours")
        max_tickets = await self.config.get(g, "ticket_max_per_user")
        categories = await self.config.get(g, "ticket_categories")

        embed = cartel_embed(
            title="🎫 Configuration des tickets",
            description=(
                f"**Auto-fermeture :** {auto_close}h d'inactivité\n"
                f"**Avertissement :** après {warn_hours}h d'inactivité\n"
                f"**Max tickets/personne :** {max_tickets}\n"
                f"**Catégories :** {', '.join(categories)}"
            )
        )
        embed.add_field(name="Commandes", value=(
            "`/ticket setdelay <heures>`\n"
            "`/config ticket categories <cat1,cat2,...>`\n"
            "`/config ticket maxperuser <nombre>`\n"
            "`/config ticket warnhours <heures>`"
        ), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _show_activity(self, interaction: discord.Interaction):
        g = interaction.guild_id
        enabled = await self.config.get(g, "activity_check_enabled")
        warn_days = await self.config.get(g, "activity_warn_days")
        kick_days = await self.config.get(g, "activity_kick_days")

        embed = cartel_embed(
            title="📊 Configuration de l'activité",
            description=(
                f"**Vérification active :** {'✅ Oui' if enabled else '❌ Non'}\n"
                f"**Avertissement DM :** après {warn_days} jours d'inactivité\n"
                f"**Exclusion auto :** après {kick_days} jours d'inactivité"
            )
        )
        embed.add_field(name="Commandes", value=(
            "`/activite config jours_warn:<n> jours_kick:<n>`\n"
            "`/config activite toggle`"
        ), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _show_recruitment(self, interaction: discord.Interaction):
        g = interaction.guild_id
        enabled = await self.config.get(g, "recruitment_enabled")
        min_votes = await self.config.get(g, "recruitment_min_votes")
        questions = await self.config.get(g, "recruitment_questions")

        embed = cartel_embed(
            title="📋 Configuration du recrutement",
            description=(
                f"**Recrutement ouvert :** {'✅ Oui' if enabled else '❌ Non'}\n"
                f"**Votes requis :** {min_votes}\n"
                f"**Questions ({len(questions)}) :**\n" +
                "\n".join(f"{i+1}. {q}" for i, q in enumerate(questions[:5]))
            )
        )
        embed.add_field(name="Commandes", value=(
            "`/config recrutement toggle`\n"
            "`/config recrutement minvotes <n>`"
        ), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _show_roles(self, interaction: discord.Interaction):
        g = interaction.guild_id
        staff = await self.config.get(g, "staff_roles") or []
        officers = await self.config.get(g, "officer_roles") or []
        member_role = await self.config.get(g, "member_role")

        def roles_str(ids):
            if not ids:
                return "❌ Non configuré"
            return " ".join(f"<@&{r}>" for r in ids)

        embed = cartel_embed(
            title="🎖️ Configuration des rôles",
            description=(
                f"**Rôles staff :** {roles_str(staff)}\n"
                f"**Rôles officiers :** {roles_str(officers)}\n"
                f"**Rôle membre :** {f'<@&{member_role}>' if member_role else '❌ Non configuré'}"
            )
        )
        embed.add_field(name="Commandes", value=(
            "`/config role staff @role`\n"
            "`/config role officier @role`\n"
            "`/config role membre @role`"
        ), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _show_messages(self, interaction: discord.Interaction):
        embed = cartel_embed(
            title="💬 Messages personnalisables",
            description=(
                "Variables disponibles : `{user}`, `{grade}`, `{date}`, `{ticket_id}`, `{serveur}`\n\n"
                "**Messages configurables :**\n"
                "• `bienvenue` — Message d'accueil\n"
                "• `ticket_welcome` — Accueil dans un ticket\n"
                "• `ticket_close` — Fermeture de ticket\n"
                "• `inactif_warn` — Avertissement inactivité\n"
                "• `recrutement_accept` — Candidature acceptée\n"
                "• `recrutement_refuse` — Candidature refusée"
            )
        )
        embed.add_field(
            name="Commande",
            value="`/msg edit <clé> <nouveau texte>`\n`/msg voir <clé>`",
            inline=False
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ─── Sous-commandes config salon ──────────────────────────────────────

    salon_group = app_commands.Group(
        name="salon", description="Configurer les salons du bot",
        parent=config_group
    )

    @salon_group.command(name="logs", description="Définir le salon de logs")
    @app_commands.default_permissions(administrator=True)
    async def set_logs(self, interaction: discord.Interaction, salon: discord.TextChannel):
        await self.config.set(interaction.guild_id, "log_channel", salon.id)
        await interaction.response.send_message(f"✅ Salon de logs : {salon.mention}", ephemeral=True)

    @salon_group.command(name="bienvenue", description="Définir le salon de bienvenue")
    @app_commands.default_permissions(administrator=True)
    async def set_welcome(self, interaction: discord.Interaction, salon: discord.TextChannel):
        await self.config.set(interaction.guild_id, "welcome_channel", salon.id)
        await interaction.response.send_message(f"✅ Salon de bienvenue : {salon.mention}", ephemeral=True)

    @salon_group.command(name="candidatures", description="Définir le salon des candidatures")
    @app_commands.default_permissions(administrator=True)
    async def set_applications(self, interaction: discord.Interaction, salon: discord.TextChannel):
        await self.config.set(interaction.guild_id, "application_channel", salon.id)
        await interaction.response.send_message(f"✅ Salon candidatures : {salon.mention}", ephemeral=True)

    @salon_group.command(name="archives", description="Définir le salon d'archivage des tickets")
    @app_commands.default_permissions(administrator=True)
    async def set_archives(self, interaction: discord.Interaction, salon: discord.TextChannel):
        await self.config.set(interaction.guild_id, "archive_channel", salon.id)
        await interaction.response.send_message(f"✅ Salon archives : {salon.mention}", ephemeral=True)

    @salon_group.command(name="tickets", description="Définir la catégorie Discord pour les tickets")
    @app_commands.default_permissions(administrator=True)
    async def set_ticket_category(self, interaction: discord.Interaction, categorie: discord.CategoryChannel):
        await self.config.set(interaction.guild_id, "ticket_category_id", categorie.id)
        await interaction.response.send_message(f"✅ Catégorie tickets : **{categorie.name}**", ephemeral=True)

    # ─── Sous-commandes config role ────────────────────────────────────────

    role_group = app_commands.Group(
        name="role", description="Configurer les rôles du bot",
        parent=config_group
    )

    @role_group.command(name="staff", description="Ajouter/retirer un rôle staff")
    @app_commands.default_permissions(administrator=True)
    async def set_staff_role(self, interaction: discord.Interaction, role: discord.Role):
        roles = await self.config.get(interaction.guild_id, "staff_roles") or []
        if role.id in roles:
            roles.remove(role.id)
            msg = f"✅ Rôle staff retiré : {role.mention}"
        else:
            roles.append(role.id)
            msg = f"✅ Rôle staff ajouté : {role.mention}"
        await self.config.set(interaction.guild_id, "staff_roles", roles)
        await interaction.response.send_message(msg, ephemeral=True)

    @role_group.command(name="officier", description="Ajouter/retirer un rôle officier (vote candidatures)")
    @app_commands.default_permissions(administrator=True)
    async def set_officer_role(self, interaction: discord.Interaction, role: discord.Role):
        roles = await self.config.get(interaction.guild_id, "officer_roles") or []
        if role.id in roles:
            roles.remove(role.id)
            msg = f"✅ Rôle officier retiré : {role.mention}"
        else:
            roles.append(role.id)
            msg = f"✅ Rôle officier ajouté : {role.mention}"
        await self.config.set(interaction.guild_id, "officer_roles", roles)
        await interaction.response.send_message(msg, ephemeral=True)

    @role_group.command(name="membre", description="Définir le rôle attribué aux recrues acceptées")
    @app_commands.default_permissions(administrator=True)
    async def set_member_role(self, interaction: discord.Interaction, role: discord.Role):
        await self.config.set(interaction.guild_id, "member_role", role.id)
        await interaction.response.send_message(f"✅ Rôle membre : {role.mention}", ephemeral=True)

    # ─── Commandes /msg ───────────────────────────────────────────────────

    msg_group = app_commands.Group(name="msg", description="Gérer les messages personnalisés du bot")

    @msg_group.command(name="edit", description="Modifier un message personnalisé")
    @app_commands.describe(cle="Clé du message (ex: bienvenue)", texte="Nouveau texte")
    @app_commands.default_permissions(administrator=True)
    async def msg_edit(self, interaction: discord.Interaction, cle: str, texte: str):
        valid_keys = ["bienvenue", "ticket_welcome", "ticket_close", "inactif_warn",
                      "recrutement_accept", "recrutement_refuse"]
        if cle not in valid_keys:
            await interaction.response.send_message(
                f"❌ Clé invalide. Clés disponibles : {', '.join(valid_keys)}", ephemeral=True
            )
            return
        await self.db.set_message(interaction.guild_id, cle, texte)
        await interaction.response.send_message(f"✅ Message `{cle}` mis à jour.", ephemeral=True)

    @msg_group.command(name="voir", description="Voir le contenu d'un message personnalisé")
    @app_commands.describe(cle="Clé du message")
    async def msg_view(self, interaction: discord.Interaction, cle: str):
        content = await self.db.get_message(interaction.guild_id, cle, None)
        if not content:
            await interaction.response.send_message(f"ℹ️ Message `{cle}` non personnalisé (valeur par défaut utilisée).", ephemeral=True)
            return
        embed = cartel_embed(title=f"💬 Message — {cle}", description=content)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ─── /status ──────────────────────────────────────────────────────────

    @app_commands.command(name="status", description="Voir l'état global du bot et de la config")
    @app_commands.default_permissions(manage_guild=True)
    async def bot_status(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        g = interaction.guild_id
        cfg = await self.config.get_all(g)

        checks = {
            "Salon logs": bool(cfg.get("log_channel")),
            "Salon tickets": bool(cfg.get("ticket_category_id")),
            "Salon bienvenue": bool(cfg.get("welcome_channel")),
            "Salon candidatures": bool(cfg.get("application_channel")),
            "Rôles staff": bool(cfg.get("staff_roles")),
            "Rôles officiers": bool(cfg.get("officer_roles")),
        }

        ok = sum(checks.values())
        total = len(checks)
        lines = "\n".join(f"{'✅' if v else '❌'} {k}" for k, v in checks.items())

        embed = cartel_embed(
            title="📊 Statut du bot — Cartel 13",
            description=f"**Configuration : {ok}/{total}**\n\n{lines}"
        )
        embed.add_field(
            name="Paramètres actifs",
            value=(
                f"🎫 Auto-fermeture tickets : **{cfg.get('ticket_auto_close_hours')}h**\n"
                f"📊 Avertissement inactivité : **{cfg.get('activity_warn_days')} jours**\n"
                f"🚪 Kick inactivité : **{cfg.get('activity_kick_days')} jours**\n"
                f"📋 Recrutement : **{'Ouvert' if cfg.get('recruitment_enabled') else 'Fermé'}**"
            ),
            inline=False
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Config(bot))
