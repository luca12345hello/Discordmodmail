import discord
from discord import app_commands
from discord.ext import commands
import json
import os
from datetime import datetime, timezone

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
THREADS_FILE = os.path.join(os.path.dirname(__file__), "threads.json")


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}


def save_config(config: dict) -> None:
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def load_threads() -> dict:
    if os.path.exists(THREADS_FILE):
        with open(THREADS_FILE, "r") as f:
            return json.load(f)
    return {}


def save_threads(threads: dict) -> None:
    with open(THREADS_FILE, "w") as f:
        json.dump(threads, f, indent=2)


intents = discord.Intents.default()
intents.message_content = True   # Must be enabled in Discord Developer Portal → Bot → Privileged Gateway Intents
intents.messages = True
intents.dm_messages = True
intents.guilds = True
# intents.members is intentionally NOT set — it's a privileged intent we don't need

bot = commands.Bot(command_prefix="!", intents=intents)


# ─────────────────────────────────────────────
#  Ready
# ─────────────────────────────────────────────

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} slash command(s).")
    except Exception as e:
        print(f"Failed to sync commands: {e}")


# ─────────────────────────────────────────────
#  /setup
# ─────────────────────────────────────────────

@bot.tree.command(name="setup", description="Set up the modmail system for this server.")
@app_commands.describe(channel="The channel where modmail messages will be sent.")
@app_commands.default_permissions(administrator=True)
async def setup(interaction: discord.Interaction, channel: discord.TextChannel):
    config = load_config()
    config["mod_guild_id"] = interaction.guild_id
    config["mod_channel_id"] = channel.id
    if "pingers" not in config:
        config["pingers"] = {"roles": [], "members": []}
    save_config(config)

    embed = discord.Embed(
        title="Modmail Setup Complete",
        description=(
            f"Modmail messages will be forwarded to {channel.mention}.\n\n"
            "**Next steps:**\n"
            "• `/addpinger` — add roles or members to ping on new tickets\n"
            "• `/listpingers` — see who gets pinged\n"
            "• `/close` — close a modmail thread from inside it"
        ),
        color=discord.Color.green(),
        timestamp=datetime.now(timezone.utc),
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ─────────────────────────────────────────────
#  /addpinger
# ─────────────────────────────────────────────

@bot.tree.command(name="addpinger", description="Add a role or member to ping when new modmail arrives.")
@app_commands.describe(
    role="A role to ping (optional).",
    member="A member to ping (optional).",
)
@app_commands.default_permissions(administrator=True)
async def addpinger(
    interaction: discord.Interaction,
    role: discord.Role = None,
    member: discord.Member = None,
):
    if not role and not member:
        await interaction.response.send_message(
            "Please provide at least a role or a member.", ephemeral=True
        )
        return

    config = load_config()
    if "pingers" not in config:
        config["pingers"] = {"roles": [], "members": []}

    added: list[str] = []
    already: list[str] = []

    if role:
        if role.id not in config["pingers"]["roles"]:
            config["pingers"]["roles"].append(role.id)
            added.append(f"Role: {role.mention}")
        else:
            already.append(f"Role: {role.mention}")

    if member:
        if member.id not in config["pingers"]["members"]:
            config["pingers"]["members"].append(member.id)
            added.append(f"Member: {member.mention}")
        else:
            already.append(f"Member: {member.mention}")

    save_config(config)

    lines: list[str] = []
    if added:
        lines.append("**Added:**\n" + "\n".join(added))
    if already:
        lines.append("**Already in list:**\n" + "\n".join(already))

    embed = discord.Embed(
        title="Pingers Updated",
        description="\n\n".join(lines),
        color=discord.Color.green(),
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ─────────────────────────────────────────────
#  /removepinger
# ─────────────────────────────────────────────

@bot.tree.command(name="removepinger", description="Remove a role or member from the pingers list.")
@app_commands.describe(
    role="A role to remove (optional).",
    member="A member to remove (optional).",
)
@app_commands.default_permissions(administrator=True)
async def removepinger(
    interaction: discord.Interaction,
    role: discord.Role = None,
    member: discord.Member = None,
):
    if not role and not member:
        await interaction.response.send_message(
            "Please provide at least a role or a member.", ephemeral=True
        )
        return

    config = load_config()
    if "pingers" not in config:
        config["pingers"] = {"roles": [], "members": []}

    removed: list[str] = []
    not_found: list[str] = []

    if role:
        if role.id in config["pingers"]["roles"]:
            config["pingers"]["roles"].remove(role.id)
            removed.append(f"Role: {role.mention}")
        else:
            not_found.append(f"Role: {role.mention}")

    if member:
        if member.id in config["pingers"]["members"]:
            config["pingers"]["members"].remove(member.id)
            removed.append(f"Member: {member.mention}")
        else:
            not_found.append(f"Member: {member.mention}")

    save_config(config)

    lines: list[str] = []
    if removed:
        lines.append("**Removed:**\n" + "\n".join(removed))
    if not_found:
        lines.append("**Not in list:**\n" + "\n".join(not_found))

    embed = discord.Embed(
        title="Pingers Updated",
        description="\n\n".join(lines),
        color=discord.Color.orange(),
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ─────────────────────────────────────────────
#  /listpingers
# ─────────────────────────────────────────────

@bot.tree.command(name="listpingers", description="List all roles and members set to be pinged on new modmail.")
@app_commands.default_permissions(administrator=True)
async def listpingers(interaction: discord.Interaction):
    config = load_config()
    pingers = config.get("pingers", {"roles": [], "members": []})

    role_mentions = [f"<@&{rid}>" for rid in pingers.get("roles", [])]
    member_mentions = [f"<@{mid}>" for mid in pingers.get("members", [])]

    embed = discord.Embed(title="Current Pingers", color=discord.Color.blurple())
    embed.add_field(
        name="Roles",
        value="\n".join(role_mentions) if role_mentions else "None",
        inline=False,
    )
    embed.add_field(
        name="Members",
        value="\n".join(member_mentions) if member_mentions else "None",
        inline=False,
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ─────────────────────────────────────────────
#  /close
# ─────────────────────────────────────────────

@bot.tree.command(name="close", description="Close the current modmail thread and notify the user.")
@app_commands.default_permissions(manage_messages=True)
async def close(interaction: discord.Interaction):
    if not isinstance(interaction.channel, discord.Thread):
        await interaction.response.send_message(
            "This command can only be used inside a modmail thread.", ephemeral=True
        )
        return

    threads = load_threads()
    thread_id = str(interaction.channel.id)

    if thread_id not in threads:
        await interaction.response.send_message(
            "This thread is not a tracked modmail thread.", ephemeral=True
        )
        return

    user_id = threads[thread_id]

    try:
        user = await bot.fetch_user(user_id)
        close_embed = discord.Embed(
            title="Ticket Closed",
            description=(
                "Your support ticket has been closed by the team.\n"
                "Feel free to DM again if you need further help."
            ),
            color=discord.Color.red(),
            timestamp=datetime.now(timezone.utc),
        )
        await user.send(embed=close_embed)
    except Exception:
        pass

    del threads[thread_id]
    save_threads(threads)

    await interaction.response.send_message(
        "Ticket closed and user notified.", ephemeral=True
    )
    await interaction.channel.edit(archived=True, locked=True)


# ─────────────────────────────────────────────
#  DM & thread message handling
# ─────────────────────────────────────────────

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if isinstance(message.channel, discord.DMChannel):
        await handle_dm(message)
        return

    if isinstance(message.channel, discord.Thread):
        threads = load_threads()
        thread_id = str(message.channel.id)
        if thread_id in threads:
            await forward_to_user(message, threads[thread_id])
        return

    await bot.process_commands(message)


async def handle_dm(message: discord.Message):
    config = load_config()

    if "mod_channel_id" not in config:
        err = discord.Embed(
            title="Modmail Not Configured",
            description="The support system is not set up yet. Please try again later.",
            color=discord.Color.red(),
        )
        await message.channel.send(embed=err)
        return

    mod_channel = bot.get_channel(config["mod_channel_id"])
    if not mod_channel:
        return

    threads = load_threads()

    existing_thread_id = next(
        (int(tid) for tid, uid in threads.items() if uid == message.author.id), None
    )

    embed = discord.Embed(
        description=message.content or "_[no text]_",
        color=discord.Color.gold(),
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_author(
        name=f"{message.author} ({message.author.id})",
        icon_url=message.author.display_avatar.url,
    )
    if message.attachments:
        embed.add_field(
            name="Attachments",
            value="\n".join(a.url for a in message.attachments),
            inline=False,
        )

    try:
        if existing_thread_id:
            thread = mod_channel.get_thread(existing_thread_id)
            if thread and not thread.archived:
                await thread.send(embed=embed)
                ack = discord.Embed(
                    description="Your message was sent to the support team.",
                    color=discord.Color.green(),
                )
                await message.channel.send(embed=ack)
                return

        pingers = config.get("pingers", {"roles": [], "members": []})
        ping_parts = [f"<@&{rid}>" for rid in pingers.get("roles", [])]
        ping_parts += [f"<@{mid}>" for mid in pingers.get("members", [])]
        ping_str = " ".join(ping_parts) if ping_parts else None

        header_embed = discord.Embed(
            title=f"New Modmail — {message.author}",
            color=discord.Color.gold(),
            timestamp=datetime.now(timezone.utc),
        )
        header_embed.set_footer(text=f"User ID: {message.author.id}")

        first_msg = await mod_channel.send(
            content=ping_str,
            embed=header_embed,
        )
        thread = await first_msg.create_thread(
            name=f"modmail · {message.author.name}",
            auto_archive_duration=1440,
        )
        await thread.send(embed=embed)

        threads[str(thread.id)] = message.author.id
        save_threads(threads)

        ack = discord.Embed(
            title="Ticket Opened",
            description=(
                "Your message has been sent to the support team.\n"
                "Replies will appear here in DMs."
            ),
            color=discord.Color.green(),
        )
        await message.channel.send(embed=ack)

    except discord.Forbidden:
        await message.channel.send(
            "I don't have permission to post in the mod channel. Please contact an admin."
        )
    except Exception as e:
        await message.channel.send(f"Something went wrong: {e}")


async def forward_to_user(message: discord.Message, user_id: int):
    try:
        user = await bot.fetch_user(user_id)
        embed = discord.Embed(
            description=message.content or "_[no text]_",
            color=discord.Color.blurple(),
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(
            name=f"Support — {message.author.display_name}",
            icon_url=message.author.display_avatar.url,
        )
        if message.attachments:
            embed.add_field(
                name="Attachments",
                value="\n".join(a.url for a in message.attachments),
                inline=False,
            )
        await user.send(embed=embed)
    except discord.Forbidden:
        await message.channel.send(
            "Could not DM the user — they may have DMs disabled."
        )
    except Exception as e:
        await message.channel.send(f"Failed to forward message: {e}")


# ─────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────

TOKEN = os.environ.get("DISCORD_TOKEN")
if not TOKEN:
    print("ERROR: DISCORD_TOKEN environment variable is not set.")
    print("Run:  export DISCORD_TOKEN=your_bot_token_here")
    raise SystemExit(1)

bot.run(TOKEN)
