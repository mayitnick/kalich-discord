import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS
from db import get_guild_prefix, set_guild_prefix


class HelpSelect(nextcord.ui.Select):
    """Выпадающее меню для выбора раздела в /help."""

    def __init__(self):
        options = [
            nextcord.SelectOption(label="Информация", emoji="📋", description="Общие команды и настройка префикса"),
            nextcord.SelectOption(label="Модерирование", emoji="🛡️", description="Муты, баны, варны, очистка, временные роли"),
            nextcord.SelectOption(label="Утилиты", emoji="🔧", description="Напоминания, идеи, дни рождения, калькулятор"),
            nextcord.SelectOption(label="Розыгрыши", emoji="🎉", description="Giveaway-бот и кнопки участия"),
            nextcord.SelectOption(label="Тапперы и Вебхуки", emoji="🎭", description="Персонажи, /send, /welcomer, /autopublish"),
            nextcord.SelectOption(label="Пасхалки Калича", emoji="🎧", description="Уютные и игривые команды"),
        ]
        super().__init__(placeholder="Выбери раздел команд...", options=options)

    async def callback(self, interaction: Interaction):
        choice = self.values[0]
        embeds = {
            "Информация": nextcord.Embed(
                title="📋 Информация",
                description="`/help` `/info` `/serverinfo` `/user` `/inviteinfo` `/ping` `/prefix`",
                color=0xFF9F1C
            ),
            "Модерирование": nextcord.Embed(
                title="🛡️ Модерирование (и ПКМ -> Приложения)",
                description=(
                    "`/mute` `/unmute` `/mutes` `/ban` `/unban` `/kick`\n"
                    "`/warn` `/warns` `/remwarn` `/resetwarns`\n"
                    "`/clear` `/purge user` `/purge images` `/slowmode`\n"
                    "`/nickname set` `/nickname reset` `/temprole` `/temproles`"
                ),
                color=0xFF9F1C
            ),
            "Утилиты": nextcord.Embed(
                title="🔧 Утилиты",
                description=(
                    "`/avatar` `/rand` `/math` `/emote`\n"
                    "`/reminder create` `/reminder list` `/reminder remove`\n"
                    "`/suggest` `/birthday set` `/birthday view`"
                ),
                color=0xFF9F1C
            ),
            "Розыгрыши": nextcord.Embed(
                title="🎉 Розыгрыши (и ПКМ -> Приложения)",
                description=(
                    "`/ghelp` `/gabout` `/gping` `/ginvite`\n"
                    "`/gstart` `/gcreate` `/gend` `/gdelete` `/greroll` `/glist`\n"
                    "`/gsettings show` `/gsettings set color` `/gsettings set emoji`"
                ),
                color=0xFF9F1C
            ),
            "Тапперы и Вебхуки": nextcord.Embed(
                title="🎭 Тапперы и Вебхуки",
                description=(
                    "`/tupper create` `/tupper list` `/tupper delete` `/tupper auto`\n"
                    "`/send` `/webhook create` `/webhook list` `/webhook send`\n"
                    "`/welcomer set` `/welcomer off` `/autopublish`"
                ),
                color=0xFF9F1C
            ),
            "Пасхалки Калича": nextcord.Embed(
                title="🎧 Пасхалки Калича",
                description="`/kalich` `/saturday` `/lofi` `/pat` `/tea` `/headphones`",
                color=0xFF9F1C
            ),
        }
        embed = embeds[choice]
        embed.set_footer(text=f"Слушаю lo-fi биты в наушниках • {EMOTIONS['happy']}")
        await interaction.response.edit_message(embed=embed)


class HelpView(nextcord.ui.View):
    def __init__(self):
        super().__init__(timeout=120)
        self.add_item(HelpSelect())


class InfoCog(commands.Cog):
    """Информационные команды: /help, /info, /serverinfo, /user, /inviteinfo."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @nextcord.slash_command(name="help", description="Список всех команд Калича")
    async def help_cmd(self, interaction: Interaction):
        """Показывает категории и команды бота."""
        embed = nextcord.Embed(
            title=f"🦊 Команды Калича `{EMOTIONS['happy']}`",
            description="Да-да, я тут! Выбери нужный раздел в меню ниже, чтобы посмотреть команды~",
            color=0xFF9F1C
        )
        embed.set_footer(text="Слушаю lo-fi биты и слежу за порядком 🎧")
        await interaction.response.send_message(embed=embed, view=HelpView())

    @nextcord.slash_command(name="info", description="Информация о боте Каличе")
    async def info(self, interaction: Interaction):
        """Краткое досье на Калича."""
        latency = round(self.bot.latency * 1000)
        embed = nextcord.Embed(
            title=f"🦊 О Каличе `{EMOTIONS['cozy']}`",
            description=(
                "Привет! Я **Калич** — виртуальный чиби-компьютер с лисьими ушками и студийными наушниками.\n"
                "Слежу за порядком на сервере, провожу розыгрыши и помогаю с утилитами!"
            ),
            color=0xFF9F1C
        )
        embed.add_field(name="Серверов", value=str(len(self.bot.guilds)), inline=True)
        embed.add_field(name="Пинг", value=f"{latency} мс", inline=True)
        embed.add_field(name="Библиотека", value="nextcord", inline=True)
        embed.set_footer(text="Всё работает стабильно~ [^ v ^]")
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="serverinfo", description="Информация о текущем сервере")
    async def serverinfo(self, interaction: Interaction):
        """Статистика текущего Discord-сервера."""
        guild = interaction.guild
        created_ts = int(guild.created_at.timestamp())

        embed = nextcord.Embed(
            title=f"🏠 Сервер: {guild.name}",
            color=0xFF9F1C
        )
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        embed.add_field(name="Владелец", value=guild.owner.mention if guild.owner else "Неизвестен", inline=True)
        embed.add_field(name="Участников", value=str(guild.member_count), inline=True)
        embed.add_field(name="Ролей", value=str(len(guild.roles)), inline=True)
        embed.add_field(name="Каналов", value=str(len(guild.channels)), inline=True)
        embed.add_field(name="Создан", value=f"<t:{created_ts}:D>", inline=True)
        embed.set_footer(text=f"ID: {guild.id} • {EMOTIONS['happy']}")
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="user", description="Информация об участнике сервера")
    async def user(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="О ком показать инфу?", required=False)
    ):
        """Профиль участника: даты, роли, аватар."""
        target = member or interaction.user
        created_ts = int(target.created_at.timestamp())
        joined_ts = int(target.joined_at.timestamp()) if target.joined_at else None

        roles = [r.mention for r in target.roles if r != interaction.guild.default_role]
        roles_text = ", ".join(roles[:10]) if roles else "Нет ролей"
        if len(roles) > 10:
            roles_text += f" и ещё {len(roles) - 10}..."

        embed = nextcord.Embed(
            title=f"👤 Профиль: {target.display_name}",
            color=target.color if target.color.value else 0xFF9F1C
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="Имя", value=str(target), inline=True)
        embed.add_field(name="ID", value=str(target.id), inline=True)
        embed.add_field(name="Аккаунт создан", value=f"<t:{created_ts}:D>", inline=True)
        if joined_ts:
            embed.add_field(name="На сервере с", value=f"<t:{joined_ts}:D>", inline=True)
        embed.add_field(name="Роли", value=roles_text, inline=False)
        embed.set_footer(text=EMOTIONS["cozy"])
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="inviteinfo", description="Информация о приглашении на сервер")
    async def inviteinfo(
        self,
        interaction: Interaction,
        code: str = SlashOption(description="Код или ссылка-приглашение")
    ):
        """Показывает информацию по инвайт-ссылке Discord."""
        try:
            invite = await self.bot.fetch_invite(code, with_counts=True)
        except nextcord.NotFound:
            await interaction.response.send_message(
                f"Не нашёл такое приглашение... Может, оно уже истекло? `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return
        except Exception:
            await interaction.response.send_message(
                f"Не получилось проверить приглашение `{EMOTIONS['error']}`",
                ephemeral=True
            )
            return

        embed = nextcord.Embed(
            title=f"🔗 Приглашение: {invite.code}",
            color=0xFF9F1C
        )
        if invite.guild:
            embed.add_field(name="Сервер", value=invite.guild.name, inline=True)
            if invite.guild.icon:
                embed.set_thumbnail(url=invite.guild.icon.url)
        if invite.approximate_member_count is not None:
            embed.add_field(name="Участников", value=str(invite.approximate_member_count), inline=True)
        if invite.inviter:
            embed.add_field(name="Создал", value=str(invite.inviter), inline=True)
        embed.set_footer(text=EMOTIONS["happy"])
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="prefix", description="Настроить префикс для текстовых команд на сервере")
    @commands.has_permissions(manage_guild=True)
    async def prefix(
        self,
        interaction: Interaction,
        new_prefix: str = SlashOption(description="Новый префикс (например: ! или ? или k!)", max_length=5)
    ):
        """Меняет префикс бота на сервере."""
        set_guild_prefix(interaction.guild.id, new_prefix.strip())
        await interaction.response.send_message(
            f"Готово! Новый префикс на сервере: `{new_prefix.strip()}` `{EMOTIONS['happy']}`\n"
            f"Теперь команды можно вызывать и так: `{new_prefix.strip()}ping`, `{new_prefix.strip()}help`"
        )


def setup(bot: commands.Bot):
    bot.add_cog(InfoCog(bot))
