import random

import nextcord
from nextcord import Interaction
from nextcord.ext import commands

from config import EMOTIONS

KALICH_PHRASES = [
    f"На связи, всё работает стабильно! `{EMOTIONS['happy']}`",
    f"Сижу в наушниках, ловлю сигналы лисьими ушками~ `{EMOTIONS['cozy']}`",
    f"Если что-то пошло не так — просто завари чай и сделай глубокий вдох `{EMOTIONS['cozy']}`",
    f"*поправил студийные наушники* О, ты звал? Я тут! `{EMOTIONS['happy']}`",
    f"Первой пары нет, можно поспать ещё часок... ой, мы же в Discord! `{EMOTIONS['party']}`",
    f"Мой CRT-экранчик сегодня особенно тёплый~ `{EMOTIONS['cozy']}`",
]

LOFI_TRACKS = [
    "Студенческое радио — Midnight Lo-Fi Beats 🎧",
    "Code & Chill — Rainy Campus 88.4 FM 🌧️",
    "CRT Dreams — Amber Monitor Synthwave 📺",
    "Fox Ears Radio — Coffee Break Instrumentals ☕",
    "Saturday 8:20 AM — Survive & Thrive Mix 💤",
]

PAT_RESPONSES = [
    f"*довольно прижал лисьи ушки* Мрр~ Аккуратнее, мой CRT-экран бьётся статикой! `{EMOTIONS['cozy']}`",
    f"Эй, я вообще-то серьёзный модератор... но ладно, ещё разок можно `{EMOTIONS['happy']}`",
    f"*пиксельные глазки засветились ярче* Спасибо, бро! `{EMOTIONS['party']}`",
    f"Ой, щекотно же за ушками! `[> ‿ <]`",
]

TEA_RESPONSES = [
    f"О, зелёный чай! То что нужно для моего изумрудного экранчика~ `{EMOTIONS['cozy']}` 🍵",
    f"Кофе? Спаситель! Теперь можно пережить даже первую пару в субботу `{EMOTIONS['happy']}` ☕",
    f"*греет пиксельные лапки о кружку* Спасибо! Не забудь и сам сделать глоток воды `{EMOTIONS['cozy']}`",
]


class FunCog(commands.Cog):
    """Лорные пасхалки и игривые команды Калича."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: nextcord.Message):
        """Лорные реакции Калича на упоминания и аудиофайлы."""
        if message.author.bot or not message.guild:
            return

        # Пасхалка из CHARACTER.md: реакция на аудиофайлы
        if any(att.content_type and att.content_type.startswith("audio/") for att in message.attachments):
            await message.reply(
                f"О, трек в коллекцию? Жаль, мои наушники подключены только к радио колледжа... 🎧 `{EMOTIONS['cozy']}`",
                mention_author=False
            )
            return

        # Реакция на прямое упоминание бота (@Калич)
        if self.bot.user in message.mentions:
            await message.reply(random.choice(KALICH_PHRASES), mention_author=False)

    @nextcord.slash_command(name="kalich", description="Случайная фраза от Калича")
    async def kalich(self, interaction: Interaction):
        """Отправляет случайную лорную реплику Калича."""
        await interaction.response.send_message(random.choice(KALICH_PHRASES))

    @nextcord.slash_command(name="saturday", description="Поддержка для тех, кто встал в субботу к первой паре")
    async def saturday(self, interaction: Interaction):
        """Фирменная субботняя пасхалка из CHARACTER.md."""
        await interaction.response.send_message(
            f"Доброе утречко тем героям, кто встал на первую пару в субботу... "
            f"держитесь, я с вами `{EMOTIONS['tired']}` ☕"
        )

    @nextcord.slash_command(name="lofi", description="Узнать, что сейчас играет в наушниках Калича")
    async def lofi(self, interaction: Interaction):
        """Показывает случайный трек с радио колледжа."""
        track = random.choice(LOFI_TRACKS)
        await interaction.response.send_message(
            f"Сейчас в моих наушниках играет: **{track}** `{EMOTIONS['cozy']}`"
        )

    @nextcord.slash_command(name="pat", description="Погладить Калича по лисьим ушкам")
    async def pat(self, interaction: Interaction):
        """Игривая реакция на поглаживание."""
        await interaction.response.send_message(random.choice(PAT_RESPONSES))

    @nextcord.slash_command(name="tea", description="Угостить Калича чаем или кофе")
    async def tea(self, interaction: Interaction):
        """Уютная реакция на виртуальный напиток."""
        await interaction.response.send_message(random.choice(TEA_RESPONSES))

    @nextcord.slash_command(name="headphones", description="Попросить послушать наушники Калича")
    async def headphones(self, interaction: Interaction):
        """Пасхалка про студийные наушники."""
        await interaction.response.send_message(
            f"*приоткрыл одно ухо наушников* Там сейчас секретный lo-fi микс для выживания на парах! "
            f"Но так и быть — держи немного вайба `{EMOTIONS['party']}` 🎧"
        )


def setup(bot: commands.Bot):
    bot.add_cog(FunCog(bot))
