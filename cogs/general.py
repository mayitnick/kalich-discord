from collections import defaultdict

import nextcord
from nextcord import Interaction
from nextcord.ext import commands

from config import EMOTIONS


class GeneralCog(commands.Cog):
    """Общие команды и пасхалки Калича."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.ping_counter = defaultdict(int)

    @nextcord.slash_command(name="ping", description="Проверить, на связи ли Калич")
    async def ping(self, interaction: Interaction):
        """Проверка задержки бота с пасхалкой на частый спам."""
        user_id = interaction.user.id
        self.ping_counter[user_id] += 1

        latency_ms = round(self.bot.latency * 1000)

        if self.ping_counter[user_id] >= 5:
            self.ping_counter[user_id] = 0
            await interaction.response.send_message(
                f"Да слышу я, слышу, наушники не настолько громко играют! `{EMOTIONS['happy']}`\n"
                f"Всё отлично работает! Задержка: **{latency_ms} мс** 🎧"
            )
        else:
            await interaction.response.send_message(
                f"Да-да, я тут! Всё работает стабильно~ `{EMOTIONS['happy']}`\n"
                f"Пинг: **{latency_ms} мс**"
            )


def setup(bot: commands.Bot):
    bot.add_cog(GeneralCog(bot))
