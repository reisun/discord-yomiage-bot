import logging
import os

import discord
from discord.ext import commands

from bot.cogs.yomiage import setup as setup_yomiage
from bot.llm.ollama import OllamaClient
from bot.tts.voicevox import VoicevoxClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
VOICEVOX_HOST = os.environ.get("VOICEVOX_HOST", "http://voicevox-engine:50021")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://host.docker.internal:11434")
DEFAULT_SPEAKER_ID = int(os.environ.get("DEFAULT_SPEAKER_ID", "3"))

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)
voicevox = VoicevoxClient(host=VOICEVOX_HOST)
ollama = OllamaClient(host=OLLAMA_HOST) if OLLAMA_HOST.strip() else None


@bot.event
async def on_ready():
    if ollama is not None:
        await ollama.warmup()
    else:
        logger.info("Ollama disabled; using VOICEVOX without inference")
    await setup_yomiage(bot, voicevox, ollama, DEFAULT_SPEAKER_ID)
    for guild in bot.guilds:
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
    bot.tree.clear_commands(guild=None)
    await bot.tree.sync()
    logger.info("Bot ready as %s — synced commands to %d guilds", bot.user, len(bot.guilds))


def main():
    bot.run(DISCORD_TOKEN)


if __name__ == "__main__":
    main()
