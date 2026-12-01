import random

import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS

CHOICES = {
    "rock": ("🪨 Камень", "scissors"),
    "scissors": ("✂️ Ножницы", "paper"),
    "paper": ("📄 Бумага", "rock"),
}


class RPSView(nextcord.ui.View):
    """Кнопки для игры в Камень-Ножницы-Бумага против Калича или участника."""

    def __init__(self, player1: nextcord.Member, player2: nextcord.Member | None = None):
        super().__init__(timeout=60)
        self.player1 = player1
        self.player2 = player2
        self.moves: dict[int, str] = {}

    async def _handle_move(self, interaction: Interaction, move: str):
        user = interaction.user
        if self.player2 is None:
            # Игра против Калича
            if user.id != self.player1.id:
                await interaction.response.send_message(
                    f"Это не твоя игра! Запусти свою через `/rps` `{EMOTIONS['shock']}`", ephemeral=True
                )
                return

            bot_move = random.choice(list(CHOICES.keys()))
            p_name, p_beats = CHOICES[move]
            b_name, _ = CHOICES[bot_move]

            if move == bot_move:
                result = f"Ничья! Мыслим одинаково~ `{EMOTIONS['cozy']}`"
            elif p_beats == bot_move:
                result = f"Ты победил! Красава~ `{EMOTIONS['party']}`"
            else:
                result = f"Я победил! *поправил наушники* `{EMOTIONS['happy']}` 🎧"

            for item in self.children:
                item.disabled = True
            await interaction.response.edit_message(
                content=f"**{user.display_name}:** {p_name} vs **Калич:** {b_name}\n{result}",
                view=self
            )
        else:
            # Дуэль между двумя участниками
            if user.id not in (self.player1.id, self.player2.id):
                await interaction.response.send_message(
                    f"Это дуэль между {self.player1.mention} и {self.player2.mention}! `{EMOTIONS['shock']}`",
                    ephemeral=True
                )
                return

            self.moves[user.id] = move
            if len(self.moves) < 2:
                await interaction.response.send_message(f"Ход принят! Ждём соперника~ `{EMOTIONS['cozy']}`", ephemeral=True)
                return

            m1 = self.moves[self.player1.id]
            m2 = self.moves[self.player2.id]
            n1, b1 = CHOICES[m1]
            n2, _ = CHOICES[m2]

            if m1 == m2:
                res = f"Ничья! `{EMOTIONS['cozy']}`"
            elif b1 == m2:
                res = f"Победил {self.player1.mention}! `{EMOTIONS['party']}`"
            else:
                res = f"Победил {self.player2.mention}! `{EMOTIONS['party']}`"

            for item in self.children:
                item.disabled = True
            await interaction.response.edit_message(
                content=f"**{self.player1.display_name}:** {n1} vs **{self.player2.display_name}:** {n2}\n{res}",
                view=self
            )

    @nextcord.ui.button(label="Камень", style=nextcord.ButtonStyle.primary, emoji="🪨")
    async def rock(self, button: nextcord.ui.Button, interaction: Interaction):
        await self._handle_move(interaction, "rock")

    @nextcord.ui.button(label="Ножницы", style=nextcord.ButtonStyle.primary, emoji="✂️")
    async def scissors(self, button: nextcord.ui.Button, interaction: Interaction):
        await self._handle_move(interaction, "scissors")

    @nextcord.ui.button(label="Бумага", style=nextcord.ButtonStyle.primary, emoji="📄")
    async def paper(self, button: nextcord.ui.Button, interaction: Interaction):
        await self._handle_move(interaction, "paper")


class GamesCog(commands.Cog):
    """Мини-игры на кнопках."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @nextcord.slash_command(name="rps", description="Сыграть в Камень-Ножницы-Бумага")
    async def rps(
        self,
        interaction: Interaction,
        opponent: nextcord.Member = SlashOption(description="Против кого? (оставь пустым, чтобы против Калича)", required=False)
    ):
        if opponent and opponent.bot:
            await interaction.response.send_message(
                f"Против других ботов нечестно — играй со мной! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        if opponent and opponent.id == interaction.user.id:
            await interaction.response.send_message(
                f"Сам с собой играть скучно! Выбирай меня `{EMOTIONS['cozy']}`", ephemeral=True
            )
            return

        title = (
            f"🎮 Дуэль: {interaction.user.mention} vs {opponent.mention}! Выбирайте:"
            if opponent else
            f"🎮 {interaction.user.mention}, сыграем в Камень-Ножницы-Бумага? Выбирай!"
        )
        await interaction.response.send_message(title, view=RPSView(interaction.user, opponent))


def setup(bot: commands.Bot):
    bot.add_cog(GamesCog(bot))
