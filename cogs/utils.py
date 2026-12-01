import ast
import operator
import random
import re
import time

import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands, tasks

from config import EMOTIONS
from db import get_connection

# Безопасные операции для /math
SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
}


def safe_eval_math(expr: str) -> float | int:
    """Безопасно вычисляет простое математическое выражение без eval()."""
    def _eval(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_OPS:
            return SAFE_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in SAFE_OPS:
            return SAFE_OPS[type(node.op)](_eval(node.left), _eval(node.right))
        raise ValueError("Недопустимое выражение")

    tree = ast.parse(expr.strip(), mode="eval")
    return _eval(tree.body)


class UtilsCog(commands.Cog):
    """Утилиты: /avatar, /reminder, /rand, /math, /emote."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.check_reminders.start()

    def cog_unload(self):
        self.check_reminders.cancel()

    @tasks.loop(seconds=15)
    async def check_reminders(self):
        """Проверяет и отправляет наступившие напоминания."""
        now = int(time.time())
        with get_connection() as conn:
            due = conn.execute(
                "SELECT id, user_id, channel_id, text FROM reminders WHERE remind_at <= ?",
                (now,)
            ).fetchall()

            for row in due:
                channel = self.bot.get_channel(row["channel_id"])
                if channel:
                    try:
                        await channel.send(
                            f"⏰ <@{row['user_id']}>, напоминаю: **{row['text']}** `{EMOTIONS['happy']}`"
                        )
                    except nextcord.Forbidden:
                        pass
                conn.execute("DELETE FROM reminders WHERE id = ?", (row["id"],))
            conn.commit()

    @check_reminders.before_loop
    async def before_check_reminders(self):
        await self.bot.wait_until_ready()

    @nextcord.slash_command(name="avatar", description="Показать аватар участника в полном размере")
    async def avatar(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Чей аватар показать?", required=False)
    ):
        """Отправляет аватарку пользователя."""
        target = member or interaction.user
        embed = nextcord.Embed(
            title=f"🖼️ Аватар: {target.display_name}",
            color=0xFF9F1C
        )
        embed.set_image(url=target.display_avatar.url)
        embed.set_footer(text=EMOTIONS["cozy"])
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="rand", description="Случайное число в диапазоне")
    async def rand(
        self,
        interaction: Interaction,
        min_num: int = SlashOption(description="От какого числа?", default=1),
        max_num: int = SlashOption(description="До какого числа?", default=100)
    ):
        """Генерирует случайное число от min_num до max_num."""
        if min_num > max_num:
            min_num, max_num = max_num, min_num
        result = random.randint(min_num, max_num)
        await interaction.response.send_message(
            f"🎲 Выпало число: **{result}** (от {min_num} до {max_num}) `{EMOTIONS['happy']}`"
        )

    @nextcord.slash_command(name="math", description="Посчитать математическое выражение")
    async def math_cmd(
        self,
        interaction: Interaction,
        expression: str = SlashOption(description="Например: (15 + 5) * 2")
    ):
        """Безопасный калькулятор."""
        try:
            result = safe_eval_math(expression)
            await interaction.response.send_message(
                f"🧮 `{expression}` = **{result}** `{EMOTIONS['happy']}`"
            )
        except ZeroDivisionError:
            await interaction.response.send_message(
                f"На ноль делить нельзя, даже в цифровом мире! `{EMOTIONS['shock']}`",
                ephemeral=True
            )
        except Exception:
            await interaction.response.send_message(
                f"Не смог разобрать это выражение `{EMOTIONS['error']}` Используй числа и `+ - * / ** %`.",
                ephemeral=True
            )

    @nextcord.slash_command(name="emote", description="Увеличить кастомный эмодзи сервера")
    async def emote(
        self,
        interaction: Interaction,
        emoji: str = SlashOption(description="Вставь кастомный эмодзи")
    ):
        """Показывает картинку кастомного эмодзи в большом размере."""
        match = re.match(r"<(a?):(\w+):(\d+)>", emoji.strip())
        if not match:
            await interaction.response.send_message(
                f"Это не кастомный эмодзи Discord! Вставь обычный серверный смайлик `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        is_animated, name, emoji_id = match.groups()
        ext = "gif" if is_animated else "png"
        url = f"https://cdn.discordapp.com/emojis/{emoji_id}.{ext}?size=256"

        embed = nextcord.Embed(title=f"Эмодзи :{name}:", color=0xFF9F1C)
        embed.set_image(url=url)
        embed.set_footer(text=f"ID: {emoji_id} • {EMOTIONS['cozy']}")
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="reminder", description="Управление напоминаниями")
    async def reminder(self, interaction: Interaction):
        """Группа команд для напоминаний."""
        pass

    @reminder.subcommand(name="create", description="Создать напоминание")
    async def reminder_create(
        self,
        interaction: Interaction,
        minutes: int = SlashOption(description="Через сколько минут напомнить?", min_value=1, max_value=43200),
        text: str = SlashOption(description="О чём напомнить?")
    ):
        """Создаёт напоминание в базе SQLite."""
        remind_at = int(time.time()) + minutes * 60
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (user_id, channel_id, text, remind_at) VALUES (?, ?, ?, ?)",
                (interaction.user.id, interaction.channel.id, text, remind_at)
            )
            conn.commit()
            rem_id = cur.lastrowid

        await interaction.response.send_message(
            f"Записал напоминание `#{rem_id}`! Напомню <t:{remind_at}:R>: **{text}** `{EMOTIONS['happy']}`"
        )

    @reminder.subcommand(name="list", description="Список твоих активных напоминаний")
    async def reminder_list(self, interaction: Interaction):
        """Показывает все активные напоминания пользователя."""
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, text, remind_at FROM reminders WHERE user_id = ? ORDER BY remind_at ASC",
                (interaction.user.id,)
            ).fetchall()

        if not rows:
            await interaction.response.send_message(
                f"У тебя пока нет активных напоминаний `{EMOTIONS['cozy']}`",
                ephemeral=True
            )
            return

        lines = [f"`#{r['id']}` — **{r['text']}** (<t:{r['remind_at']}:R>)" for r in rows[:15]]
        embed = nextcord.Embed(
            title=f"⏰ Твои напоминания ({len(rows)})",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @reminder.subcommand(name="remove", description="Удалить напоминание по его ID")
    async def reminder_remove(
        self,
        interaction: Interaction,
        reminder_id: int = SlashOption(description="Номер (#ID) напоминания")
    ):
        """Удаляет напоминание пользователя."""
        with get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM reminders WHERE id = ? AND user_id = ?",
                (reminder_id, interaction.user.id)
            )
            conn.commit()

        if cur.rowcount == 0:
            await interaction.response.send_message(
                f"Не нашёл у тебя напоминание `#{reminder_id}` `{EMOTIONS['shock']}`",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"Удалил напоминание `#{reminder_id}`~ `{EMOTIONS['cozy']}`",
                ephemeral=True
            )

    @nextcord.slash_command(name="suggest", description="Предложить идею для сервера")
    async def suggest(
        self,
        interaction: Interaction,
        idea: str = SlashOption(description="Опиши свою идею")
    ):
        """Отправляет предложение с голосованием 👍 / 👎."""
        embed = nextcord.Embed(
            title=f"💡 Новое предложение! `{EMOTIONS['happy']}`",
            description=idea,
            color=0xFF9F1C
        )
        embed.set_author(
            name=interaction.user.display_name,
            icon_url=interaction.user.display_avatar.url
        )
        embed.set_footer(text="Голосуйте реакциями ниже!")
        await interaction.response.send_message(embed=embed)
        msg = await interaction.original_message()
        await msg.add_reaction("👍")
        await msg.add_reaction("👎")

    @nextcord.slash_command(name="birthday", description="Дни рождения участников")
    async def birthday(self, interaction: Interaction):
        pass

    @birthday.subcommand(name="set", description="Указать свой день рождения")
    async def birthday_set(
        self,
        interaction: Interaction,
        day: int = SlashOption(description="День (1–31)", min_value=1, max_value=31),
        month: int = SlashOption(description="Месяц (1–12)", min_value=1, max_value=12)
    ):
        with get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO birthdays (user_id, day, month) VALUES (?, ?, ?)",
                (interaction.user.id, day, month)
            )
            conn.commit()
        await interaction.response.send_message(
            f"Записал твой день рождения: **{day:02d}.{month:02d}**! `{EMOTIONS['party']}` 🎂",
            ephemeral=True
        )

    @birthday.subcommand(name="view", description="Посмотреть день рождения участника")
    async def birthday_view(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Чей день рождения посмотреть?", required=False)
    ):
        target = member or interaction.user
        with get_connection() as conn:
            row = conn.execute(
                "SELECT day, month FROM birthdays WHERE user_id = ?",
                (target.id,)
            ).fetchone()

        if not row:
            await interaction.response.send_message(
                f"**{target.display_name}** ещё не указал свой день рождения `{EMOTIONS['cozy']}`",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"🎂 День рождения **{target.display_name}**: **{row['day']:02d}.{row['month']:02d}** `{EMOTIONS['happy']}`"
            )


def setup(bot: commands.Bot):
    bot.add_cog(UtilsCog(bot))
