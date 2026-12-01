import asyncio
import datetime
import random

import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS

DEFAULT_COLOR = 0xFF9F1C
DEFAULT_EMOJI = "🎉"


class GiveawayView(nextcord.ui.View):
    """Кнопка для участия в розыгрыше."""

    def __init__(self, emoji: str = DEFAULT_EMOJI):
        super().__init__(timeout=None)
        self.participants: set[int] = set()
        self.join_button.emoji = emoji

    @nextcord.ui.button(label="Участвовать! (0)", style=nextcord.ButtonStyle.success, emoji="🎉")
    async def join_button(self, button: nextcord.ui.Button, interaction: Interaction):
        user_id = interaction.user.id

        if user_id in self.participants:
            self.participants.remove(user_id)
            button.label = f"Участвовать! ({len(self.participants)})"
            await interaction.response.edit_message(view=self)
            await interaction.followup.send(
                f"Окей, убрал тебя из списка участников `{EMOTIONS['cozy']}`",
                ephemeral=True
            )
        else:
            self.participants.add(user_id)
            button.label = f"Участвовать! ({len(self.participants)})"
            await interaction.response.edit_message(view=self)
            await interaction.followup.send(
                f"Записал тебя в розыгрыш! Удачи~ `{EMOTIONS['happy']}`",
                ephemeral=True
            )


class GiveawayCreateModal(nextcord.ui.Modal):
    """Модальное окно для удобного создания розыгрыша (/gcreate)."""

    def __init__(self, cog: "GiveawayCog"):
        super().__init__(title="🎁 Создать розыгрыш")
        self.cog = cog

        self.prize = nextcord.ui.TextInput(
            label="Приз",
            placeholder="Например: Discord Nitro на 1 месяц",
            required=True,
            max_length=150
        )
        self.minutes = nextcord.ui.TextInput(
            label="Длительность (в минутах)",
            placeholder="Например: 60",
            required=True,
            max_length=6
        )
        self.winners = nextcord.ui.TextInput(
            label="Количество победителей",
            placeholder="1",
            default_value="1",
            required=True,
            max_length=2
        )

        self.add_item(self.prize)
        self.add_item(self.minutes)
        self.add_item(self.winners)

    async def callback(self, interaction: Interaction):
        try:
            minutes = int(self.minutes.value)
            winners = int(self.winners.value)
            if minutes < 1 or winners < 1:
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                f"Длительность и количество победителей должны быть числами больше 0! `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        await self.cog._start_giveaway(interaction, self.prize.value, minutes, winners)


class GiveawayCog(commands.Cog):
    """Полноценный модуль розыгрышей (Giveaway) в стиле Калича."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Активные розыгрыши: {message_id: {"guild_id", "prize", "winners", "end_ts", "view", "task", "message"}}
        self.active_giveaways: dict[int, dict] = {}
        # Завершённые розыгрыши для /greroll: {message_id: set(user_ids)}
        self.finished_giveaways: dict[int, set[int]] = {}
        # Настройки серверов: {guild_id: {"color": int, "emoji": str}}
        self.guild_settings: dict[int, dict] = {}

    def _get_settings(self, guild_id: int) -> dict:
        if guild_id not in self.guild_settings:
            self.guild_settings[guild_id] = {"color": DEFAULT_COLOR, "emoji": DEFAULT_EMOJI}
        return self.guild_settings[guild_id]

    async def _start_giveaway(self, interaction: Interaction, prize: str, minutes: int, winners: int):
        settings = self._get_settings(interaction.guild.id)
        end_time = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
        end_ts = int(end_time.timestamp())

        embed = nextcord.Embed(
            title=f"🎁 Розыгрыш: {prize}",
            description=(
                f"Жми на кнопку ниже, чтобы поучаствовать! `{EMOTIONS['happy']}`\n\n"
                f"**Победителей:** {winners}\n"
                f"**Закончится:** <t:{end_ts}:R> (<t:{end_ts}:t>)\n"
                f"**Организатор:** {interaction.user.mention}"
            ),
            color=settings["color"]
        )
        embed.set_footer(text="Калич следит за честностью розыгрыша 🎧")

        view = GiveawayView(emoji=settings["emoji"])
        await interaction.response.send_message(embed=embed, view=view)
        message = await interaction.original_message()

        task = self.bot.loop.create_task(self._wait_and_finish(message.id, minutes * 60))
        self.active_giveaways[message.id] = {
            "guild_id": interaction.guild.id,
            "prize": prize,
            "winners": winners,
            "end_ts": end_ts,
            "view": view,
            "task": task,
            "message": message,
        }

    async def _wait_and_finish(self, message_id: int, delay: int):
        await asyncio.sleep(delay)
        await self._finish_giveaway(message_id)

    async def _finish_giveaway(self, message_id: int):
        data = self.active_giveaways.pop(message_id, None)
        if not data:
            return

        message: nextcord.Message = data["message"]
        view: GiveawayView = data["view"]
        prize: str = data["prize"]
        winners_count: int = data["winners"]

        for item in view.children:
            item.disabled = True

        participants = list(view.participants)
        self.finished_giveaways[message.id] = view.participants.copy()

        if not participants:
            embed = nextcord.Embed(
                title=f"🎁 Розыгрыш завершён: {prize}",
                description=f"Эх, никто так и не нажал на кнопку... `{EMOTIONS['tired']}`",
                color=0x7F8C8D
            )
            await message.edit(embed=embed, view=view)
            await message.channel.send(
                f"Розыгрыш **{prize}** закончился, но участников не нашлось `{EMOTIONS['tired']}`"
            )
            return

        actual_winners = min(winners_count, len(participants))
        chosen_ids = random.sample(participants, actual_winners)
        winners_mentions = ", ".join(f"<@{uid}>" for uid in chosen_ids)

        embed = nextcord.Embed(
            title=f"🎉 Розыгрыш завершён: {prize}",
            description=(
                f"**Победители:** {winners_mentions}\n"
                f"**Всего участников:** {len(participants)}"
            ),
            color=0x2ECC71
        )
        embed.set_footer(text="Поздравляем от всей души! [^ v ^]")

        await message.edit(embed=embed, view=view)
        await message.channel.send(
            f"Барабанная дробь... `{EMOTIONS['party']}`\n"
            f"Поздравляем {winners_mentions}! Вы выиграли **{prize}**!"
        )

    # ==================== GENERAL COMMANDS ====================

    @nextcord.slash_command(name="ghelp", description="Справка по командам розыгрышей")
    async def ghelp(self, interaction: Interaction):
        embed = nextcord.Embed(
            title=f"🎉 Команды розыгрышей Калича `{EMOTIONS['happy']}`",
            color=DEFAULT_COLOR
        )
        embed.add_field(
            name="Общие",
            value="`/ghelp` `/gabout` `/gping` `/ginvite`",
            inline=False
        )
        embed.add_field(
            name="Создание",
            value="`/gstart` `/gcreate`",
            inline=False
        )
        embed.add_field(
            name="Управление (и ПКМ -> Приложения)",
            value="`/gend` `/gdelete` `/greroll` `/glist`",
            inline=False
        )
        embed.add_field(
            name="Настройки",
            value="`/gsettings show` `/gsettings set color` `/gsettings set emoji`",
            inline=False
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @nextcord.slash_command(name="gabout", description="О модуле розыгрышей Калича")
    async def gabout(self, interaction: Interaction):
        await interaction.response.send_message(
            f"Я **Калич**, и я провожу честные розыгрыши под lo-fi биты в наушниках! `{EMOTIONS['cozy']}` 🎧\n"
            "Используй `/gstart` или `/gcreate`, чтобы запустить свой первый розыгрыш!",
            ephemeral=True
        )

    @nextcord.slash_command(name="gping", description="Проверить задержку модуля розыгрышей")
    async def gping(self, interaction: Interaction):
        latency = round(self.bot.latency * 1000)
        await interaction.response.send_message(
            f"Понг! Всё работает стабильно~ `{EMOTIONS['happy']}` (**{latency} мс**)",
            ephemeral=True
        )

    @nextcord.slash_command(name="ginvite", description="Получить ссылку для приглашения Калича")
    async def ginvite(self, interaction: Interaction):
        url = nextcord.utils.oauth_url(
            self.bot.user.id,
            permissions=nextcord.Permissions(administrator=True),
            scopes=("bot", "applications.commands")
        )
        await interaction.response.send_message(
            f"Хочешь позвать меня на другой сервер? Держи ссылку~ `{EMOTIONS['cozy']}`\n{url}",
            ephemeral=True
        )

    # ==================== CREATION COMMANDS ====================

    @nextcord.slash_command(name="gstart", description="Быстро запустить розыгрыш")
    @commands.has_permissions(manage_messages=True)
    async def gstart(
        self,
        interaction: Interaction,
        minutes: int = SlashOption(description="Длительность в минутах", min_value=1, max_value=10080),
        winners: int = SlashOption(description="Количество победителей", min_value=1, max_value=20),
        prize: str = SlashOption(description="Что разыгрываем?")
    ):
        await self._start_giveaway(interaction, prize, minutes, winners)

    @nextcord.slash_command(name="gcreate", description="Создать розыгрыш через удобное окно")
    @commands.has_permissions(manage_messages=True)
    async def gcreate(self, interaction: Interaction):
        await interaction.response.send_modal(GiveawayCreateModal(self))

    # ==================== MANIPULATION COMMANDS ====================

    @nextcord.slash_command(name="gend", description="Досрочно завершить розыгрыш по ID сообщения")
    @commands.has_permissions(manage_messages=True)
    async def gend(
        self,
        interaction: Interaction,
        message_id: str = SlashOption(description="ID сообщения с розыгрышем")
    ):
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.response.send_message(
                f"Это не похоже на числовой ID сообщения `{EMOTIONS['error']}`", ephemeral=True
            )
            return

        if msg_id not in self.active_giveaways:
            await interaction.response.send_message(
                f"Не нашёл активный розыгрыш с таким ID `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        self.active_giveaways[msg_id]["task"].cancel()
        await interaction.response.send_message(f"Завершаю розыгрыш досрочно~ `{EMOTIONS['happy']}`", ephemeral=True)
        await self._finish_giveaway(msg_id)

    @nextcord.slash_command(name="gdelete", description="Удалить розыгрыш по ID сообщения")
    @commands.has_permissions(manage_messages=True)
    async def gdelete(
        self,
        interaction: Interaction,
        message_id: str = SlashOption(description="ID сообщения с розыгрышем")
    ):
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.response.send_message(
                f"Это не похоже на числовой ID сообщения `{EMOTIONS['error']}`", ephemeral=True
            )
            return

        if msg_id in self.active_giveaways:
            data = self.active_giveaways.pop(msg_id)
            data["task"].cancel()
            try:
                await data["message"].delete()
            except nextcord.NotFound:
                pass
            await interaction.response.send_message(f"Розыгрыш удалён! `{EMOTIONS['cozy']}`", ephemeral=True)
        elif msg_id in self.finished_giveaways:
            self.finished_giveaways.pop(msg_id, None)
            await interaction.response.send_message(
                f"Убрал завершённый розыгрыш из памяти `{EMOTIONS['cozy']}`", ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"Не нашёл розыгрыш с таким ID `{EMOTIONS['shock']}`", ephemeral=True
            )

    @nextcord.slash_command(name="greroll", description="Перевыбрать победителя розыгрыша")
    @commands.has_permissions(manage_messages=True)
    async def greroll(
        self,
        interaction: Interaction,
        message_id: str = SlashOption(description="ID сообщения с розыгрышем")
    ):
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.response.send_message(
                f"Это не похоже на числовой ID сообщения `{EMOTIONS['error']}`", ephemeral=True
            )
            return

        participants = self.finished_giveaways.get(msg_id)
        if not participants:
            await interaction.response.send_message(
                f"Не нашёл этот завершённый розыгрыш (или там не было участников) `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        new_winner_id = random.choice(list(participants))
        await interaction.response.send_message(
            f"Переигрываем! `{EMOTIONS['party']}` Новый победитель: <@{new_winner_id}>! Поздравляю~ 🎁"
        )

    @nextcord.slash_command(name="glist", description="Список активных розыгрышей на сервере")
    async def glist(self, interaction: Interaction):
        guild_giveaways = [
            (mid, data) for mid, data in self.active_giveaways.items()
            if data["guild_id"] == interaction.guild.id
        ]
        if not guild_giveaways:
            await interaction.response.send_message(
                f"Сейчас активных розыгрышей нет `{EMOTIONS['cozy']}`", ephemeral=True
            )
            return

        lines = [
            f"• **{d['prize']}** — закончится <t:{d['end_ts']}:R> (ID: `{mid}`)"
            for mid, d in guild_giveaways[:15]
        ]
        embed = nextcord.Embed(
            title=f"🎁 Активные розыгрыши ({len(guild_giveaways)})",
            description="\n".join(lines),
            color=self._get_settings(interaction.guild.id)["color"]
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ==================== CONTEXT MENU (ПКМ -> Приложения) ====================

    @nextcord.message_command(name="Завершить розыгрыш")
    @commands.has_permissions(manage_messages=True)
    async def ctx_end(self, interaction: Interaction, message: nextcord.Message):
        if message.id not in self.active_giveaways:
            await interaction.response.send_message(
                f"Это сообщение не является активным розыгрышем `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        self.active_giveaways[message.id]["task"].cancel()
        await interaction.response.send_message(f"Завершаю розыгрыш~ `{EMOTIONS['happy']}`", ephemeral=True)
        await self._finish_giveaway(message.id)

    @nextcord.message_command(name="Перевыбрать победителя")
    @commands.has_permissions(manage_messages=True)
    async def ctx_reroll(self, interaction: Interaction, message: nextcord.Message):
        participants = self.finished_giveaways.get(message.id)
        if not participants:
            await interaction.response.send_message(
                f"Не могу перевыбрать — розыгрыш не завершён или нет участников `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return
        new_winner_id = random.choice(list(participants))
        await interaction.response.send_message(
            f"Переигрываем! `{EMOTIONS['party']}` Новый победитель: <@{new_winner_id}>! 🎁"
        )

    @nextcord.message_command(name="Удалить розыгрыш")
    @commands.has_permissions(manage_messages=True)
    async def ctx_delete(self, interaction: Interaction, message: nextcord.Message):
        if message.id not in self.active_giveaways:
            await interaction.response.send_message(
                f"Это сообщение не является активным розыгрышем `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        data = self.active_giveaways.pop(message.id)
        data["task"].cancel()
        try:
            await message.delete()
        except nextcord.NotFound:
            pass
        await interaction.response.send_message(f"Розыгрыш удалён! `{EMOTIONS['cozy']}`", ephemeral=True)

    # ==================== SETTINGS COMMANDS ====================

    @nextcord.slash_command(name="gsettings", description="Настройки розыгрышей на сервере")
    @commands.has_permissions(manage_guild=True)
    async def gsettings(self, interaction: Interaction):
        pass

    @gsettings.subcommand(name="show", description="Показать текущие настройки розыгрышей")
    async def gsettings_show(self, interaction: Interaction):
        settings = self._get_settings(interaction.guild.id)
        embed = nextcord.Embed(
            title="⚙️ Настройки розыгрышей",
            description=(
                f"**Цвет Embed:** `#{settings['color']:06X}`\n"
                f"**Эмодзи кнопки:** {settings['emoji']}"
            ),
            color=settings["color"]
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @gsettings.subcommand(name="set", description="Изменить настройки розыгрышей")
    async def gsettings_set(self, interaction: Interaction):
        pass

    @gsettings_set.subcommand(name="color", description="Задать HEX-цвет для Embed розыгрышей")
    async def gsettings_set_color(
        self,
        interaction: Interaction,
        hex_color: str = SlashOption(description="Например: #FF9F1C")
    ):
        clean_hex = hex_color.strip().lstrip("#")
        try:
            color_int = int(clean_hex, 16)
            if not (0 <= color_int <= 0xFFFFFF):
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                f"Неверный HEX-цвет! Пример: `#FF9F1C` `{EMOTIONS['error']}`", ephemeral=True
            )
            return

        self._get_settings(interaction.guild.id)["color"] = color_int
        await interaction.response.send_message(
            f"Цвет розыгрышей обновлён на `#{color_int:06X}`! `{EMOTIONS['happy']}`", ephemeral=True
        )

    @gsettings_set.subcommand(name="emoji", description="Задать эмодзи для кнопки участия")
    async def gsettings_set_emoji(
        self,
        interaction: Interaction,
        emoji: str = SlashOption(description="Например: 🎉 или 🎁")
    ):
        self._get_settings(interaction.guild.id)["emoji"] = emoji.strip()
        await interaction.response.send_message(
            f"Эмодзи кнопки обновлён на {emoji.strip()}! `{EMOTIONS['happy']}`", ephemeral=True
        )


def setup(bot: commands.Bot):
    bot.add_cog(GiveawayCog(bot))
