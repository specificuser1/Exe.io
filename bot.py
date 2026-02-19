import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite, requests, os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
API_KEY = os.getenv("EXE_API_KEY")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

BASE_URL = "https://exe.io/api"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ================= DATABASE =================
async def setup_db():
    async with aiosqlite.connect("links.db") as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS links(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            short TEXT,
            original TEXT,
            hidden INTEGER
        )
        """)
        await db.commit()

# ================= API FUNCTIONS =================
def create_link(url):
    try:
        r = requests.get(BASE_URL, params={"api": API_KEY, "url": url}, timeout=10)
        data = r.json()
        if data["status"] == "success":
            return True, data["shortenedUrl"]
        return False, data.get("message", "Unknown error")
    except Exception as e:
        return False, str(e)

# ================= BOT READY =================
@bot.event
async def on_ready():
    await setup_db()
    await tree.sync()
    print("🔥 Ultimate Bot Ready")

# ================= BUTTON CONTROL PANEL =================
class ControlPanel(discord.ui.View):

    @discord.ui.button(label="Create Link", style=discord.ButtonStyle.green)
    async def create(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(CreateModal())

    @discord.ui.button(label="My Links", style=discord.ButtonStyle.blurple)
    async def view(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect("links.db") as db:
            cursor = await db.execute(
                "SELECT short, original FROM links WHERE user_id=? AND hidden=0", 
                (interaction.user.id,)
            )
            rows = await cursor.fetchall()
        if not rows:
            await interaction.response.send_message("No links found.", ephemeral=True)
            return
        msg = "\n".join([f"{short} → {original}" for short, original in rows[:20]])
        await interaction.response.send_message(msg, ephemeral=True)

    @discord.ui.button(label="Leaderboard", style=discord.ButtonStyle.gold)
    async def leaderboard(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect("links.db") as db:
            cursor = await db.execute("""
            SELECT user_id, COUNT(*) as total FROM links
            GROUP BY user_id ORDER BY total DESC LIMIT 10
            """)
            rows = await cursor.fetchall()
        embed = discord.Embed(title="🏆 Top Link Creators", color=0xf1c40f)
        for i, (uid, total) in enumerate(rows, 1):
            embed.add_field(name=f"#{i}", value=f"<@{uid}> — {total} links", inline=False)
        await interaction.response.send_message(embed=embed)

# ================= MODAL =================
class CreateModal(discord.ui.Modal, title="Create Short Link"):
    url = discord.ui.TextInput(label="Enter URL")

    async def on_submit(self, interaction: discord.Interaction):
        success, result = create_link(self.url.value)
        if not success:
            await interaction.response.send_message(f"❌ {result}", ephemeral=True)
            return
        async with aiosqlite.connect("links.db") as db:
            await db.execute(
                "INSERT INTO links(user_id, short, original, hidden) VALUES(?,?,?,0)",
                (interaction.user.id, result, self.url.value)
            )
            await db.commit()
        await interaction.response.send_message(f"✅ Created: {result}", ephemeral=True)

# ================= SLASH COMMANDS =================
@tree.command(name="panel", description="Open the control panel")
async def panel(interaction: discord.Interaction):
    embed = discord.Embed(
        title="💰 Exe.io Control Panel",
        description="Use buttons below to manage links",
        color=0x2ecc71
    )
    await interaction.response.send_message(embed=embed, view=ControlPanel())

@tree.command(name="delete", description="Delete your link")
async def delete(interaction: discord.Interaction, link: str):
    async with aiosqlite.connect("links.db") as db:
        await db.execute(
            "DELETE FROM links WHERE short=? AND user_id=?",
            (link, interaction.user.id)
        )
        await db.commit()
    await interaction.response.send_message("🗑️ Link deleted", ephemeral=True)

@tree.command(name="edit", description="Edit your link's original URL")
async def edit(interaction: discord.Interaction, short: str, new_url: str):
    async with aiosqlite.connect("links.db") as db:
        await db.execute(
            "UPDATE links SET original=? WHERE short=? AND user_id=?",
            (new_url, short, interaction.user.id)
        )
        await db.commit()
    await interaction.response.send_message("✏️ Link updated", ephemeral=True)

bot.run(TOKEN)