import itertools
import os
import shlex

import nextcord
from nextcord import Interaction
from nextcord.ext import commands, tasks

from config import EMOTIONS, TOKEN
from db import get_guild_prefix, init_db

# Настраиваем права (Intents) для работы модерации, тапперов и префикс-хука
intents = nextcord.Intents.default()
intents.members = True
intents.message_content = True


def get_prefix(bot_instance, message: nextcord.Message) -> str:
    """Динамический префикс для каждого сервера."""
    return get_guild_prefix(message.guild.id if message.guild else None)


bot = commands.Bot(command_prefix=get_prefix, intents=intents, help_command=None)

# Прикольные статусы Калича, которые сменяют друг друга
KALICH_STATUSES = itertools.cycle([
    (nextcord.ActivityType.listening, "lo-fi биты в наушниках 🎧"),
    (nextcord.ActivityType.watching, "за порядком на сервере 🦊"),
    (nextcord.ActivityType.playing, "в /help [^ v ^]"),
    (nextcord.ActivityType.listening, "радио колледжа 88.4 FM 📻"),
    (nextcord.ActivityType.watching, "за розыгрышами /gstart 🎁"),
])


class _FakeResponse:
    """Имитация interaction.response для работы слэш-команд через префикс."""

    def __init__(self, fake_interaction: "FakeInteraction"):
        self._fi = fake_interaction

    async def send_message(self, content=None, *, embed=None, view=None, ephemeral=False, **kwargs):
        msg = await self._fi.channel.send(content=content, embed=embed, view=view)
        self._fi._last_msg = msg
        return msg

    async def defer(self, ephemeral=False):
        pass


class _FakeFollowup:
    """Имитация interaction.followup для работы слэш-команд через префикс."""

    def __init__(self, fake_interaction: "FakeInteraction"):
        self._fi = fake_interaction

    async def send(self, content=None, *, embed=None, view=None, ephemeral=False, **kwargs):
        msg = await self._fi.channel.send(content=content, embed=embed, view=view)
        self._fi._last_msg = msg
        return msg


class FakeInteraction:
    """Лёгкая обёртка над Message, позволяющая вызывать слэш-команды по префиксу."""

    def __init__(self, message: nextcord.Message):
        self.message = message
        self.user = message.author
        self.guild = message.guild
        self.channel = message.channel
        self._last_msg = None
        self.response = _FakeResponse(self)
        self.followup = _FakeFollowup(self)

    async def original_message(self) -> nextcord.Message | None:
        return self._last_msg


def _convert_arg(raw: str, annotation, guild: nextcord.Guild | None):
    """Преобразует строковый аргумент префикс-команды в нужный тип."""
    if annotation is int:
        return int(raw)
    if annotation is nextcord.Member and guild:
        clean_id = raw.strip("<@!>")
        if clean_id.isdigit():
            return guild.get_member(int(clean_id))
        return nextcord.utils.find(
            lambda m: m.name.lower() == raw.lower() or m.display_name.lower() == raw.lower(),
            guild.members
        )
    if annotation is nextcord.Role and guild:
        clean_id = raw.strip("<@&>")
        if clean_id.isdigit():
            return guild.get_role(int(clean_id))
        return nextcord.utils.find(lambda r: r.name.lower() == raw.lower(), guild.roles)
    return raw


@tasks.loop(minutes=5)
async def rotate_status():
    """Автоматически меняет статус Калича каждые 5 минут."""
    act_type, text = next(KALICH_STATUSES)
    await bot.change_presence(
        status=nextcord.Status.online,
        activity=nextcord.Activity(type=act_type, name=text)
    )


@rotate_status.before_loop
async def before_rotate_status():
    await bot.wait_until_ready()


@bot.event
async def on_ready():
    """Автонастройка при запуске бота."""
    if not rotate_status.is_running():
        rotate_status.start()

    print("=" * 45)
    print(f"🦊 Калич на связи как {bot.user}!")
    print(f"📡 Серверов: {len(bot.guilds)} | Модулей: {len(bot.cogs)}")
    print(f"💚 Всё работает стабильно~ {EMOTIONS['happy']}")
    print("=" * 45)


@bot.event
async def on_message(message: nextcord.Message):
    """Хук для вызова слэш-команд через настраиваемый префикс."""
    if message.author.bot or not message.guild:
        return

    prefix = get_guild_prefix(message.guild.id)
    if not message.content.startswith(prefix):
        return

    body = message.content[len(prefix):].strip()
    if not body:
        return

    try:
        parts = shlex.split(body)
    except ValueError:
        parts = body.split()

    cmd_name = parts[0].lower()
    args_raw = parts[1:]

    # Ищем подходящую слэш-команду среди зарегистрированных в боте
    app_cmd = bot.get_all_application_commands()
    target_cmd = next(
        (c for c in app_cmd if isinstance(c, nextcord.SlashApplicationCommand) and c.name == cmd_name),
        None
    )
    if not target_cmd:
        return

    # Если у команды есть подкоманды (например, !birthday set или !purge user)
    if target_cmd.children and args_raw:
        sub_name = args_raw[0].lower()
        sub_cmd = target_cmd.children.get(sub_name)
        if sub_cmd:
            target_cmd = sub_cmd
            args_raw = args_raw[1:]

    fake_inter = FakeInteraction(message)
    kwargs = {}
    options = list(target_cmd.options.values())

    try:
        for i, opt in enumerate(options):
            if i < len(args_raw):
                kwargs[opt.name] = _convert_arg(args_raw[i], opt.type_annotation, message.guild)
            elif opt.required:
                await message.channel.send(
                    f"Не хватает аргумента `{opt.name}`! Используй `/{target_cmd.qualified_name}` `{EMOTIONS['shock']}`"
                )
                return

        await target_cmd.callback(target_cmd.self_argument, fake_inter, **kwargs)
    except Exception:
        await message.channel.send(
            f"*заслушался музыки в наушниках и не смог выполнить `{prefix}{cmd_name}`...* `{EMOTIONS['error']}` 🎧"
        )


@bot.event
async def on_application_command_error(interaction: Interaction, error: Exception):
    """Обработка ошибок команд в стиле Калича."""
    if isinstance(error, commands.MissingPermissions):
        await interaction.response.send_message(
            f"Ой, у тебя не хватает прав для этой команды! `{EMOTIONS['shock']}`",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            f"*заслушался музыки в наушниках и поймал ошибку...* `{EMOTIONS['error']}` 🎧\n"
            "Попробуй ещё разок или проверь права бота!",
            ephemeral=True
        )


if __name__ == "__main__":
    if not TOKEN:
        print(f"Ошибка {EMOTIONS['error']}: не найден DISCORD_TOKEN в файле .env!")
    else:
        init_db()
        # Автоматически подключаем все файлы из папки cogs/
        for file in os.listdir("cogs"):
            if file.endswith(".py"):
                bot.load_extension(f"cogs.{file[:-3]}")
                print(f"📦 Загружен модуль: {file}")

        bot.run(TOKEN)
