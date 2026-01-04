import discord
from discord import app_commands
from discord.ext import commands
import sqlite3
import time
import os
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN not set")



COOLDOWN = 24 * 60 * 60  # 24 hours

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

db = sqlite3.connect("bicks.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS bicks (
    guild_id INTEGER,
    user_id INTEGER,
    size INTEGER DEFAULT 0,
    last_grow INTEGER,
    PRIMARY KEY (guild_id, user_id)
)
""")
db.commit()

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user}")

@bot.tree.command(name="growdigbick", description="Grow your Dick Big (1 inch per day)")
async def grow(interaction: discord.Interaction):
    guild_id = interaction.guild.id
    user_id = interaction.user.id
    now = int(time.time())

    cursor.execute(
        "SELECT size, last_grow FROM bicks WHERE guild_id=? AND user_id=?",
        (guild_id, user_id)
    )
    row = cursor.fetchone()

    if row:
        size, last_grow = row
        if last_grow and now - last_grow < COOLDOWN:
            remaining = COOLDOWN - (now - last_grow)
            hours = remaining // 3600
            await interaction.response.send_message(
                f"🛑 Daily growth already claimed.\n⏳ Try again in {hours}h.",
                ephemeral=True
            )
            return
    else:
        size = 0

    growth = 1
    new_size = size + growth

    cursor.execute("""
        INSERT INTO bicks (guild_id, user_id, size, last_grow)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(guild_id, user_id)
        DO UPDATE SET size=?, last_grow=?
    """, (guild_id, user_id, new_size, now, new_size, now))
    db.commit()

    await interaction.response.send_message(
        f"🍆 Your Dick has grown by **+1 inch**.\n"
        f"📏 Total size: **{new_size} inches**"
        f"❓ Yes my dick is small now what to do ?"
    )

@bot.tree.command(name="bickboard", description="Top Big Dicks in this server")
async def leaderboard(interaction: discord.Interaction):
    guild_id = interaction.guild.id

    cursor.execute("""
        SELECT user_id, size FROM bicks
        WHERE guild_id=?
        ORDER BY size DESC
        LIMIT 10
    """, (guild_id,))
    rows = cursor.fetchall()

    if not rows:
        await interaction.response.send_message("No dicks grown yet.")
        return

    lines = []
    for i, (user_id, size) in enumerate(rows, start=1):
        user = await bot.fetch_user(user_id)
        lines.append(f"**{i}.** {user.name} — {size} inches")

    await interaction.response.send_message(
        "🏆 **Big Dick Leaderboard** 🏆\n" + "\n".join(lines)
    )

@bot.tree.command(name="fight", description="Fight another user (steal 1 inch)")
@app_commands.describe(opponent="User you want to fight")
async def fight(interaction: discord.Interaction, opponent: discord.Member):
    if opponent.bot or opponent.id == interaction.user.id:
        await interaction.response.send_message("❌ Invalid opponent.", ephemeral=True)
        return

    guild_id = interaction.guild.id
    attacker_id = interaction.user.id
    defender_id = opponent.id
    now = int(time.time())

    cursor.execute(
        "SELECT size, last_fight FROM bicks WHERE guild_id=? AND user_id=?",
        (guild_id, attacker_id)
    )
    attacker = cursor.fetchone()

    cursor.execute(
        "SELECT size FROM bicks WHERE guild_id=? AND user_id=?",
        (guild_id, defender_id)
    )
    defender = cursor.fetchone()

    if not attacker or not defender:
        await interaction.response.send_message("❌ Both players must have grown at least once.", ephemeral=True)
        return

    attacker_size, last_fight = attacker
    defender_size = defender[0]

    if last_fight and now - last_fight < COOLDOWN:
        await interaction.response.send_message("🛑 You can only fight once per day.", ephemeral=True)
        return

    # Probability-based outcome
    total = attacker_size + defender_size
    chance = attacker_size / total if total > 0 else 0.5

    import random
    attacker_wins = random.random() < chance

    if attacker_wins:
        attacker_size += 1
        defender_size = max(0, defender_size - 1)
        result = f"⚔️ **{interaction.user.name}** wins!\n🥇 +1 inch\n💀 {opponent.name} loses 1 inch."
    else:
        attacker_size = max(0, attacker_size - 1)
        defender_size += 1
        result = f"⚔️ **{opponent.name}** wins!\n🥇 +1 inch\n💀 {interaction.user.name} loses 1 inch."

    cursor.execute("""
        UPDATE bicks SET size=?, last_fight=?
        WHERE guild_id=? AND user_id=?
    """, (attacker_size, now, guild_id, attacker_id))

    cursor.execute("""
        UPDATE bicks SET size=?
        WHERE guild_id=? AND user_id=?
    """, (defender_size, guild_id, defender_id))

    db.commit()

    await interaction.response.send_message(result)


bot.run(TOKEN)
