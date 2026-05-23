"""
Cog Tickets — Système complet de gestion des tickets pour le Cartel 13
- Ouverture par bouton avec catégories
- Auto-fermeture après inactivité configurable
- Transcription HTML à la fermeture
- Archivage en base de données
- Panneau configurable via /ticket setup
"""

import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta
import asyncio
import io

from utils.helpers import (
    cartel_embed, success_embed, error_embed, warning_embed,
    generate_transcript, has_staff_role, send_log, format_message,
    CARTEL_COLOR
)


class TicketOpenSelect(discord.ui.Select):
    def __init__(self, categories: list):
        options = [
            discord.SelectOption(
                label=cat,
                value=cat,
                emoji=self._get_emoji(cat)
            )
            for cat in categories
        ]
        super().__init__(
            placeholder="Choisir le type de ticket...",
            min_values=1,
            max_values=1,
            options=options
        )

    def _get_emoji(self, cat: str) -> str:
        emojis = {
            "Général": "💬", "Recrutement": "📋", "Plainte": "⚠️",
            "Partenariat": "🤝", "Urgence": "🚨",
        }
        return emojis.get(cat, "🎫")

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cog = interaction.client.cogs.get("Tickets")
        if cog:
            await cog.open_ticket(interaction, self.values[0])


class TicketOpenView(discord.ui.View):
    def __init__(self, categories: list):
        super().__init__(timeout=None)
        self.add_item(TicketOpenSelect(categories))


class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Fermer le ticket", style=discord.ButtonStyle.danger,
                       emoji="🔒", custom_id="ticket_close")
    async def close_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = interaction.client.cogs.get("Tickets")
        if cog:
            await cog.close_ticket(interaction)

    @discord.ui.button(label="Assigner à moi", style=discord.ButtonStyle.secondary,
                       emoji="✋", custom_id="ticket_assign")
    async def assign_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = interaction.client.cogs.get("Tickets")
        if cog:
            await cog.assign_ticket(interaction)

    @discord.ui.button(label="Marquer résolu", style=discord.ButtonStyle.success,
                       emoji="✅", custom_id="ticket_resolve")
    async def resolve_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = interaction.client.cogs.get("Tickets")
        if cog:
            await cog.resolve_ticket(interaction)


class TicketCloseConfirmView(discord.ui.View):
    def __init__(self, cog, interaction_ref):
        super().__init__(timeout=30)
        self.cog = cog
        self.iref = interaction_ref

    @discord.ui.button(label="Confirmer la fermeture", style=discord.ButtonStyle.danger, emoji="🔒")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog._do_close_ticket(interaction.channel, interaction.user)
        await interaction.response.send_message("✅ Ticket fermé.", ephemeral=True)
        self.stop()

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("❌ Fermeture annulée.", ephemeral=True)
        self.stop()


class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.config = bot.config
        self.check_inactive_tickets.start()

    def cog_unload(self):
        self.check_inactive_tickets.cancel()

    # ─── Commandes slash ──────────────────────────────────────────────────

    ticket_group = app_commands.Group(name="ticket", description="Gestion des tickets du Cartel 13")

    @ticket_group.command(name="setup", description="Crée le panneau d'ouverture de tickets")
    @app_commands.describe(salon="Le salon où afficher le panneau de tickets")
    @app_commands.default_permissions(administrator=True)
    async def ticket_setup(self, interaction: discord.Interaction, salon: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)
        categories = await self.config.get(interaction.guild_id, "ticket_categories")

        embed = cartel_embed(
            title="🎫 Support & Tickets — Cartel 13",
            description=(
                "**Besoin d'aide ou d'un contact avec le staff ?**\n\n"
                "Sélectionne le type de ticket ci-dessous et un membre du staff "
                "prendra en charge ta demande dans les plus brefs délais.\n\n"
                "```\n"
                "📋 Recrutement  → Rejoindre le Cartel\n"
                "💬 Général      → Question / renseignement\n"
                "⚠️ Plainte       → Signaler un problème\n"
                "🤝 Partenariat  → Proposition de deal\n"
                "🚨 Urgence      → Situation critique\n"
                "```"
            )
        )
        embed.set_footer(text="Un seul ticket actif par personne • Cartel 13")

        view = TicketOpenView(categories)
        await salon.send(embed=embed, view=view)
        await interaction.followup.send(f"✅ Panneau de tickets créé dans {salon.mention}!", ephemeral=True)

    @ticket_group.command(name="close", description="Ferme le ticket actuel")
    async def ticket_close_cmd(self, interaction: discord.Interaction):
        await self.close_ticket(interaction)

    @ticket_group.command(name="add", description="Ajoute un utilisateur au ticket")
    @app_commands.describe(member="Membre à ajouter")
    async def ticket_add(self, interaction: discord.Interaction, member: discord.Member):
        ticket = await self.db.get_ticket_by_channel(interaction.channel_id)
        if not ticket:
            await interaction.response.send_message("❌ Ce salon n'est pas un ticket.", ephemeral=True)
            return
        await interaction.channel.set_permissions(member, read_messages=True, send_messages=True)
        embed = success_embed(f"{member.display_name} a été ajouté au ticket.")
        await interaction.response.send_message(embed=embed)

    @ticket_group.command(name="remove", description="Retire un utilisateur du ticket")
    @app_commands.describe(member="Membre à retirer")
    async def ticket_remove(self, interaction: discord.Interaction, member: discord.Member):
        ticket = await self.db.get_ticket_by_channel(interaction.channel_id)
        if not ticket:
            await interaction.response.send_message("❌ Ce salon n'est pas un ticket.", ephemeral=True)
            return
        await interaction.channel.set_permissions(member, overwrite=None)
        embed = success_embed(f"{member.display_name} a été retiré du ticket.")
        await interaction.response.send_message(embed=embed)

    @ticket_group.command(name="list", description="Liste tous les tickets ouverts")
    @app_commands.default_permissions(manage_channels=True)
    async def ticket_list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        tickets = await self.db.get_open_tickets(interaction.guild_id)
        if not tickets:
            await interaction.followup.send("ℹ️ Aucun ticket ouvert.", ephemeral=True)
            return
        embed = cartel_embed("📋 Tickets ouverts", f"**{len(tickets)} ticket(s) actif(s)**")
        for t in tickets[:25]:
            user = interaction.guild.get_member(t["user_id"])
            name = user.display_name if user else f"ID:{t['user_id']}"
            chan = interaction.guild.get_channel(t["channel_id"])
            chan_mention = chan.mention if chan else "Salon supprimé"
            created = t["created_at"][:10]
            embed.add_field(
                name=f"#{t['id']} — {t['category']}",
                value=f"👤 {name} • {chan_mention} • {created}",
                inline=False
            )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @ticket_group.command(name="setdelay", description="Configure le délai d'auto-fermeture (en heures)")
    @app_commands.describe(heures="Heures d'inactivité avant fermeture automatique")
    @app_commands.default_permissions(administrator=True)
    async def ticket_setdelay(self, interaction: discord.Interaction, heures: int):
        await self.config.set(interaction.guild_id, "ticket_auto_close_hours", heures)
        await interaction.response.send_message(
            f"✅ Auto-fermeture configurée à **{heures}h** d'inactivité.", ephemeral=True
        )

    # ─── Logique principale ───────────────────────────────────────────────

    async def open_ticket(self, interaction: discord.Interaction, category: str):
        guild = interaction.guild
        user = interaction.user
        guild_id = guild.id

        # Vérif ticket déjà ouvert
        max_tickets = await self.config.get(guild_id, "ticket_max_per_user")
        open_tickets = await self.db.get_open_tickets(guild_id)
        user_open = [t for t in open_tickets if t["user_id"] == user.id]
        if len(user_open) >= max_tickets:
            await interaction.followup.send(
                f"❌ Tu as déjà un ticket ouvert ! Ferme-le avant d'en ouvrir un nouveau.",
                ephemeral=True
            )
            return

        # Récupérer la catégorie Discord
        category_id = await self.config.get(guild_id, "ticket_category_id")
        discord_category = guild.get_channel(category_id) if category_id else None

        staff_roles_ids = await self.config.get(guild_id, "staff_roles")

        # Créer le salon
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(
                read_messages=True, send_messages=True, attach_files=True
            ),
            guild.me: discord.PermissionOverwrite(
                read_messages=True, send_messages=True, manage_channels=True
            ),
        }
        for role_id in staff_roles_ids:
            role = guild.get_role(role_id)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    read_messages=True, send_messages=True, manage_channels=True
                )

        channel_name = f"ticket-{user.name[:16].lower().replace(' ', '-')}"
        try:
            channel = await guild.create_text_channel(
                name=channel_name,
                category=discord_category,
                overwrites=overwrites,
                topic=f"Ticket {category} | {user.display_name} | {datetime.utcnow().strftime('%d/%m/%Y')}"
            )
        except discord.Forbidden:
            await interaction.followup.send("❌ Je n'ai pas la permission de créer un salon.", ephemeral=True)
            return

        ticket_id = await self.db.create_ticket(guild_id, channel.id, user.id, category)

        # Message de bienvenue
        welcome_tpl = await self.config.get(guild_id, "ticket_welcome_message")
        welcome_msg = format_message(
            welcome_tpl,
            user=user.mention,
            category=category,
            date=datetime.utcnow().strftime("%d/%m/%Y"),
            ticket_id=ticket_id
        )

        embed = cartel_embed(
            title=f"🎫 Ticket #{ticket_id} — {category}",
            description=f"{welcome_msg}\n\n**Catégorie :** {category}\n**Ouvert par :** {user.mention}"
        )
        embed.add_field(
            name="📌 Instructions",
            value="Décris ta demande en détail. Le staff répondra dès que possible.\nUtilise les boutons ci-dessous pour gérer ce ticket.",
            inline=False
        )

        view = TicketControlView()
        await channel.send(content=user.mention, embed=embed, view=view)
        await interaction.followup.send(f"✅ Ticket créé : {channel.mention}", ephemeral=True)

        # Log
        log_channel_id = await self.config.get(guild_id, "log_channel")
        log_embed = cartel_embed(
            title="🎫 Nouveau ticket ouvert",
            description=f"**Ticket #{ticket_id}** — {category}\n👤 {user.mention} ({user})\n📁 {channel.mention}"
        )
        await send_log(self.bot, guild, log_embed, log_channel_id)

    async def close_ticket(self, interaction: discord.Interaction):
        ticket = await self.db.get_ticket_by_channel(interaction.channel_id)
        if not ticket:
            await interaction.response.send_message("❌ Ce salon n'est pas un ticket.", ephemeral=True)
            return

        staff_roles = await self.config.get(interaction.guild_id, "staff_roles")
        is_staff = await has_staff_role(interaction.user, staff_roles)
        is_owner = ticket["user_id"] == interaction.user.id

        if not (is_staff or is_owner):
            await interaction.response.send_message("❌ Tu n'as pas la permission de fermer ce ticket.", ephemeral=True)
            return

        view = TicketCloseConfirmView(self, interaction)
        await interaction.response.send_message(
            "⚠️ Es-tu sûr de vouloir fermer ce ticket ?",
            view=view, ephemeral=True
        )

    async def _do_close_ticket(self, channel: discord.TextChannel, closed_by: discord.Member):
        ticket = await self.db.get_ticket_by_channel(channel.id)
        if not ticket:
            return

        # Générer le transcript
        transcript = await generate_transcript(channel)
        await self.db.close_ticket(channel.id, transcript)

        # Envoyer le transcript dans le salon d'archive
        guild = channel.guild
        archive_id = await self.config.get(guild.id, "archive_channel")
        archive_channel = guild.get_channel(archive_id) if archive_id else None

        if archive_channel:
            embed = cartel_embed(
                title=f"📁 Ticket #{ticket['id']} archivé",
                description=(
                    f"**Catégorie :** {ticket['category']}\n"
                    f"**Ouvert par :** <@{ticket['user_id']}>\n"
                    f"**Fermé par :** {closed_by.mention}\n"
                    f"**Créé le :** {ticket['created_at'][:10]}\n"
                    f"**Fermé le :** {datetime.utcnow().strftime('%d/%m/%Y')}"
                )
            )
            file = discord.File(
                io.BytesIO(transcript.encode()),
                filename=f"ticket-{ticket['id']}-transcript.html"
            )
            await archive_channel.send(embed=embed, file=file)

        # Notifier l'auteur
        user = guild.get_member(ticket["user_id"])
        if user:
            try:
                dm_embed = cartel_embed(
                    title="🔒 Ticket fermé — Cartel 13",
                    description=(
                        f"Ton ticket **#{ticket['id']}** ({ticket['category']}) a été fermé par **{closed_by.display_name}**.\n\n"
                        "Le transcript a été sauvegardé. Si tu as besoin d'aide, ouvre un nouveau ticket."
                    )
                )
                await user.send(embed=dm_embed)
            except discord.Forbidden:
                pass

        # Log
        log_channel_id = await self.config.get(guild.id, "log_channel")
        log_embed = cartel_embed(
            title="🔒 Ticket fermé",
            description=f"**Ticket #{ticket['id']}** — {ticket['category']}\n👤 Auteur: <@{ticket['user_id']}>\n🔒 Fermé par: {closed_by.mention}"
        )
        await send_log(self.bot, guild, log_embed, log_channel_id)

        # Supprimer le salon avec délai
        await channel.send(embed=success_embed("Ticket fermé", "Ce salon sera supprimé dans 5 secondes..."))
        await asyncio.sleep(5)
        try:
            await channel.delete(reason=f"Ticket #{ticket['id']} fermé par {closed_by}")
        except discord.NotFound:
            pass

    async def assign_ticket(self, interaction: discord.Interaction):
        ticket = await self.db.get_ticket_by_channel(interaction.channel_id)
        if not ticket:
            await interaction.response.send_message("❌ Ce salon n'est pas un ticket.", ephemeral=True)
            return
        await self.db.db.execute(
            "UPDATE tickets SET assigned_to=? WHERE channel_id=?",
            (interaction.user.id, interaction.channel_id)
        )
        await self.db.db.commit()
        embed = success_embed(f"Ticket assigné à {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed)

    async def resolve_ticket(self, interaction: discord.Interaction):
        embed = cartel_embed(
            title="✅ Ticket marqué comme résolu",
            description=f"Résolu par **{interaction.user.display_name}**. Le ticket sera fermé automatiquement.",
            color=0x2ECC71
        )
        await interaction.response.send_message(embed=embed)
        await asyncio.sleep(3)
        await self._do_close_ticket(interaction.channel, interaction.user)

    # ─── Événements ───────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        ticket = await self.db.get_ticket_by_channel(message.channel.id)
        if ticket and ticket["status"] == "open":
            await self.db.update_ticket_activity(message.channel.id)

    # ─── Tâche auto-fermeture ─────────────────────────────────────────────

    @tasks.loop(minutes=15)
    async def check_inactive_tickets(self):
        for guild in self.bot.guilds:
            try:
                await self._check_guild_tickets(guild)
            except Exception as e:
                pass

    async def _check_guild_tickets(self, guild: discord.Guild):
        auto_close_hours = await self.config.get(guild.id, "ticket_auto_close_hours")
        warn_hours = await self.config.get(guild.id, "ticket_warn_hours")
        open_tickets = await self.db.get_open_tickets(guild.id)
        now = datetime.utcnow()

        for ticket in open_tickets:
            last_activity = datetime.fromisoformat(ticket["last_activity"])
            hours_inactive = (now - last_activity).total_seconds() / 3600
            channel = guild.get_channel(ticket["channel_id"])
            if not channel:
                continue

            if hours_inactive >= auto_close_hours:
                embed = warning_embed(
                    "Fermeture automatique",
                    f"Ce ticket est inactif depuis **{int(hours_inactive)}h**. Il va être fermé et archivé automatiquement."
                )
                await channel.send(embed=embed)
                await asyncio.sleep(3)
                bot_member = guild.get_member(self.bot.user.id)
                await self._do_close_ticket(channel, bot_member)

            elif hours_inactive >= warn_hours:
                # Vérifier si on a déjà averti récemment
                embed = warning_embed(
                    "Ticket inactif ⚠️",
                    f"Ce ticket est inactif depuis **{int(hours_inactive)}h**.\n"
                    f"Sans réponse, il sera automatiquement fermé dans **{int(auto_close_hours - hours_inactive)}h**.\n\n"
                    f"<@{ticket['user_id']}> — Es-tu toujours là ?"
                )
                try:
                    await channel.send(embed=embed)
                except Exception:
                    pass

    @check_inactive_tickets.before_loop
    async def before_check(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Tickets(bot))
