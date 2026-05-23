import discord
from datetime import datetime
from typing import Optional


CARTEL_COLOR = 0x8B0000  # Rouge sombre — couleur du Cartel 13
SUCCESS_COLOR = 0x2ECC71
WARNING_COLOR = 0xF39C12
ERROR_COLOR = 0xE74C3C
INFO_COLOR = 0x3498DB


def cartel_embed(
    title: str = None,
    description: str = None,
    color: int = CARTEL_COLOR,
    footer: str = "Cartel 13 • Nova Life RP",
    thumbnail: str = None,
) -> discord.Embed:
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.utcnow()
    )
    embed.set_footer(text=footer)
    if thumbnail:
        embed.set_thumbnail(url=thumbnail)
    return embed


def success_embed(title: str, description: str = None) -> discord.Embed:
    return cartel_embed(f"✅ {title}", description, SUCCESS_COLOR)


def error_embed(title: str, description: str = None) -> discord.Embed:
    return cartel_embed(f"❌ {title}", description, ERROR_COLOR)


def warning_embed(title: str, description: str = None) -> discord.Embed:
    return cartel_embed(f"⚠️ {title}", description, WARNING_COLOR)


def info_embed(title: str, description: str = None) -> discord.Embed:
    return cartel_embed(f"ℹ️ {title}", description, INFO_COLOR)


def format_message(template: str, **kwargs) -> str:
    """Remplace les variables {user}, {grade}, {date} etc. dans un message."""
    for key, val in kwargs.items():
        template = template.replace(f"{{{key}}}", str(val))
    return template


async def generate_transcript(channel: discord.TextChannel) -> str:
    """Génère un transcript HTML complet d'un salon."""
    messages = []
    async for msg in channel.history(limit=None, oldest_first=True):
        messages.append(msg)

    lines = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<style>body{font-family:Arial,sans-serif;background:#36393f;color:#dcddde;padding:20px;}",
        ".msg{margin:8px 0;padding:8px 12px;border-radius:4px;}",
        ".msg:hover{background:#2f3136;}",
        ".author{font-weight:bold;color:#fff;margin-right:8px;}",
        ".time{font-size:11px;color:#72767d;}.content{margin-top:4px;}",
        "h1{color:#8B0000;border-bottom:2px solid #8B0000;padding-bottom:8px;}",
        "</style></head><body>",
        f"<h1>🔫 Cartel 13 — Transcript #{channel.name}</h1>",
        f"<p style='color:#72767d'>Exporté le {datetime.utcnow().strftime('%d/%m/%Y à %H:%M')} UTC</p><hr>",
    ]

    for msg in messages:
        ts = msg.created_at.strftime("%d/%m/%Y %H:%M")
        content = discord.utils.escape_mentions(msg.content or "")
        attachments = ""
        for att in msg.attachments:
            attachments += f"<br><a href='{att.url}' style='color:#00aff4'>[Pièce jointe: {att.filename}]</a>"

        lines.append(
            f"<div class='msg'>"
            f"<span class='author'>{msg.author.display_name}</span>"
            f"<span class='time'>{ts}</span>"
            f"<div class='content'>{content}{attachments}</div>"
            f"</div>"
        )

    lines.append("</body></html>")
    return "\n".join(lines)


async def has_staff_role(member: discord.Member, staff_roles: list) -> bool:
    if member.guild_permissions.administrator:
        return True
    member_role_ids = {r.id for r in member.roles}
    return bool(member_role_ids.intersection(set(staff_roles)))


async def send_log(bot, guild: discord.Guild, embed: discord.Embed, log_channel_id: Optional[int]):
    if not log_channel_id:
        return
    channel = guild.get_channel(log_channel_id)
    if channel:
        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            pass
