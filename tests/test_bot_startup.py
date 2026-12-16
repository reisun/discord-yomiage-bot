import os
import unittest
from unittest.mock import AsyncMock, patch


class BotStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_skips_client_and_still_registers_commands(self):
        with patch.dict(os.environ, DISCORD_TOKEN="test", OLLAMA_HOST=""), \
                patch("bot.llm.ollama.OllamaClient") as client:
            from bot import main

            with patch.object(main, "setup_yomiage", new_callable=AsyncMock) as setup, \
                    patch.object(main.bot.tree, "sync", new_callable=AsyncMock):
                await main.on_ready()
                client.assert_not_called()
                setup.assert_awaited_once_with(
                    main.bot, main.voicevox, None, main.DEFAULT_SPEAKER_ID
                )
