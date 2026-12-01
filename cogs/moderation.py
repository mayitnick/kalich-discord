import datetime
import time

import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands, tasks

from config import EMOTIONS
from db import get_connection


class WarnReasonModal(nextcord.ui.Modal):
    """Модальное окно для указания причины варна через ПКМ -> Приложения."""

    def __init__(self, member: nextcord.Member):
        super().__init__(title=f"⚠️ Варн: {member.display_name[:30]}")
        self.member = member
        self.reason = nextcord.ui.TextInput(
            label="Причина предупреждения",
            placeholder="Например: Нарушение правил чата",
            default_value="Нарушение правил",
            required=True,
            max_length=200
        )
        self.add_item(self.reason)

    async def callback(self, interaction: Interaction):
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO warns (guild_id, user_id, moderator_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
                (interaction.guild.id, self.member.id, interaction.user.id, self.reason.value, int(time.time()))
            )
            conn.commit()
            count = conn.execute(
                "SELECT COUNT(*) FROM warns WHERE guild_id = ? AND user_id = ?",
                (interaction.guild.id, self.member.id)
            ).fetchone()[0]

        await interaction.response.send_message(
            f"**{self.member.display_name}** получил предупреждение (`#{count}`). `{EMOTIONS['shock']}`\n"
            f"**Причина:** {self.reason.value}"
        )


class ModerationCog(commands.Cog):
    """Модерация сервера: муты, баны, кики, варны, медленный режим и временные роли."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.check_temproles.start()

    def cog_unload(self):
        self.check_temproles.cancel()

    @tasks.loop(seconds=30)
    async def check_temproles(self):
        """Фоновая проверка и снятие истекших временных ролей."""
        now = int(time.time())
        with get_connection() as conn:
            expired = conn.execute(
                "SELECT id, guild_id, user_id, role_id FROM temproles WHERE expires_at <= ?",
                (now,)
            ).fetchall()

            for row in expired:
                guild = self.bot.get_guild(row["guild_id"])
                if guild:
                    member = guild.get_member(row["user_id"])
                    role = guild.get_role(row["role_id"])
                    if member and role and role in member.roles:
                        try:
                            await member.remove_roles(role, reason="Истёк срок временной роли")
                        except nextcord.Forbidden:
                            pass
                conn.execute("DELETE FROM temproles WHERE id = ?", (row["id"],))
            conn.commit()

    @check_temproles.before_loop
    async def before_check_temproles(self):
        await self.bot.wait_until_ready()

    @nextcord.slash_command(name="kick", description="Выгнать участника с сервера")
    @commands.has_permissions(kick_members=True)
    async def kick(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кого выгоняем?"),
        reason: str = SlashOption(description="Причина кика", default="Не указана")
    ):
        """Кик участника с сервера."""
        if member == interaction.user:
            await interaction.response.send_message(
                f"Эй, себя выгонять не надо! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                f"У этого участника роль не ниже твоей, тут я бессилен `{EMOTIONS['tired']}`",
                ephemeral=True
            )
            return

        await member.kick(reason=reason)
        await interaction.response.send_message(
            f"Готово! **{member.display_name}** отправлен за дверь. `{EMOTIONS['happy']}`\n"
            f"**Причина:** {reason}"
        )

    @nextcord.slash_command(name="ban", description="Забанить участника на сервере")
    @commands.has_permissions(ban_members=True)
    async def ban(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кого баним?"),
        reason: str = SlashOption(description="Причина бана", default="Не указана")
    ):
        """Бан участника на сервере."""
        if member == interaction.user:
            await interaction.response.send_message(
                f"Себя забанить? Ну уж нет, без меня тут нельзя! `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                f"Не могу забанить — роль слишком высокая `{EMOTIONS['tired']}`",
                ephemeral=True
            )
            return

        await member.ban(reason=reason)
        await interaction.response.send_message(
            f"**{member.display_name}** получил бан и улетел в цифровой архив. `{EMOTIONS['party']}`\n"
            f"**Причина:** {reason}"
        )

    @nextcord.slash_command(name="unban", description="Разбанить пользователя по его ID")
    @commands.has_permissions(ban_members=True)
    async def unban(
        self,
        interaction: Interaction,
        user_id: str = SlashOption(description="ID пользователя (число)")
    ):
        """Разбан пользователя по ID."""
        try:
            user = await self.bot.fetch_user(int(user_id))
            await interaction.guild.unban(user)
            await interaction.response.send_message(
                f"Амнистия! **{user.name}** снова может зайти на сервер~ `{EMOTIONS['cozy']}`"
            )
        except ValueError:
            await interaction.response.send_message(
                f"Хм, это не похоже на правильный числовой ID `{EMOTIONS['error']}`",
                ephemeral=True
            )
        except nextcord.NotFound:
            await interaction.response.send_message(
                f"Не нашёл такого пользователя в списке банов `{EMOTIONS['shock']}`",
                ephemeral=True
            )

    @nextcord.slash_command(name="mute", description="Отправить участника в таймаут (мут)")
    @commands.has_permissions(moderate_members=True)
    async def mute(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кому даём отдохнуть от чата?"),
        minutes: int = SlashOption(description="На сколько минут?", min_value=1, max_value=40320),
        reason: str = SlashOption(description="Причина мута", default="Не указана")
    ):
        """Выдача таймаута (мута) участнику."""
        if member == interaction.user:
            await interaction.response.send_message(
                f"Сам себя замутить решил? Отдыхай лучше без таймаута `{EMOTIONS['tired']}`",
                ephemeral=True
            )
            return

        duration = datetime.timedelta(minutes=minutes)
        await member.timeout(duration, reason=reason)
        await interaction.response.send_message(
            f"Тсс! **{member.display_name}** отправлен подумать на **{minutes} мин.** `{EMOTIONS['tired']}`\n"
            f"**Причина:** {reason}"
        )

    @nextcord.slash_command(name="unmute", description="Снять таймаут (мут) с участника")
    @commands.has_permissions(moderate_members=True)
    async def unmute(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="С кого снимаем мут?")
    ):
        """Снятие таймаута с участника."""
        await member.timeout(None)
        await interaction.response.send_message(
            f"Готово! **{member.display_name}** снова может писать в чат~ `{EMOTIONS['cozy']}`"
        )

    @nextcord.slash_command(name="mutes", description="Список участников в муте (таймауте)")
    @commands.has_permissions(moderate_members=True)
    async def mutes(self, interaction: Interaction):
        """Показывает всех участников сервера, у которых сейчас активен таймаут."""
        now = datetime.datetime.now(datetime.timezone.utc)
        muted_members = [
            m for m in interaction.guild.members
            if m.communication_disabled_until and m.communication_disabled_until > now
        ]

        if not muted_members:
            await interaction.response.send_message(
                f"Сейчас в муте никого нет! Все ведут себя хорошо~ `{EMOTIONS['happy']}`"
            )
            return

        lines = [
            f"• **{m.display_name}** — до <t:{int(m.communication_disabled_until.timestamp())}:R>"
            for m in muted_members[:20]
        ]
        embed = nextcord.Embed(
            title=f"🔇 Участники в муте ({len(muted_members)})",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="warn", description="Выдать предупреждение участнику")
    @commands.has_permissions(moderate_members=True)
    async def warn(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кому выдаём предупреждение?"),
        reason: str = SlashOption(description="Причина предупреждения", default="Нарушение правил")
    ):
        """Сохраняет предупреждение в базу SQLite."""
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO warns (guild_id, user_id, moderator_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
                (interaction.guild.id, member.id, interaction.user.id, reason, int(time.time()))
            )
            conn.commit()
            count = conn.execute(
                "SELECT COUNT(*) FROM warns WHERE guild_id = ? AND user_id = ?",
                (interaction.guild.id, member.id)
            ).fetchone()[0]

        await interaction.response.send_message(
            f"**{member.display_name}** получил предупреждение (`#{count}`). `{EMOTIONS['shock']}`\n"
            f"**Причина:** {reason}"
        )

    @nextcord.slash_command(name="warns", description="Посмотреть предупреждения участника")
    async def warns(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Чьи предупреждения смотрим?", required=False)
    ):
        """Показывает список предупреждений участника."""
        target = member or interaction.user
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, moderator_id, reason, created_at FROM warns WHERE guild_id = ? AND user_id = ? ORDER BY id DESC",
                (interaction.guild.id, target.id)
            ).fetchall()

        if not rows:
            await interaction.response.send_message(
                f"У **{target.display_name}** нет предупреждений! Чистая репутация~ `{EMOTIONS['happy']}`"
            )
            return

        lines = [
            f"`#{r['id']}` — **{r['reason']}** (от <@{r['moderator_id']}>, <t:{r['created_at']}:d>)"
            for r in rows[:15]
        ]
        embed = nextcord.Embed(
            title=f"⚠️ Предупреждения: {target.display_name} ({len(rows)})",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed)

    @nextcord.slash_command(name="remwarn", description="Удалить конкретное предупреждение по его ID")
    @commands.has_permissions(moderate_members=True)
    async def remwarn(
        self,
        interaction: Interaction,
        warn_id: int = SlashOption(description="Номер (#ID) предупреждения")
    ):
        """Удаляет одно предупреждение по ID."""
        with get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM warns WHERE id = ? AND guild_id = ?",
                (warn_id, interaction.guild.id)
            )
            conn.commit()

        if cur.rowcount == 0:
            await interaction.response.send_message(
                f"Не нашёл предупреждение `#{warn_id}` на этом сервере `{EMOTIONS['shock']}`",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"Снял предупреждение `#{warn_id}`~ `{EMOTIONS['cozy']}`"
            )

    @nextcord.slash_command(name="resetwarns", description="Сбросить все предупреждения участника")
    @commands.has_permissions(moderate_members=True)
    async def resetwarns(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кому обнуляем предупреждения?")
    ):
        """Удаляет все предупреждения участника на сервере."""
        with get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM warns WHERE guild_id = ? AND user_id = ?",
                (interaction.guild.id, member.id)
            )
            conn.commit()

        await interaction.response.send_message(
            f"Готово! Сбросил все предупреждения (**{cur.rowcount}**) у **{member.display_name}** `{EMOTIONS['happy']}`"
        )

    @nextcord.slash_command(name="clear", description="Очистить последние сообщения в канале")
    @commands.has_permissions(manage_messages=True)
    async def clear(
        self,
        interaction: Interaction,
        amount: int = SlashOption(description="Сколько сообщений удалить (1–100)?", min_value=1, max_value=100)
    ):
        """Удаление заданного количества сообщений в текущем канале."""
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(
            f"Уборка завершена! Смахнул **{len(deleted)}** сообщений с экрана `{EMOTIONS['happy']}` 🧹",
            ephemeral=True
        )

    @nextcord.slash_command(name="slowmode", description="Установить медленный режим в канале")
    @commands.has_permissions(manage_channels=True)
    async def slowmode(
        self,
        interaction: Interaction,
        seconds: int = SlashOption(description="Задержка в секундах (0 — отключить)", min_value=0, max_value=21600)
    ):
        """Настраивает slowmode для текущего текстового канала."""
        await interaction.channel.edit(slowmode_delay=seconds)
        if seconds == 0:
            await interaction.response.send_message(
                f"Медленный режим отключён! Можно общаться свободно~ `{EMOTIONS['happy']}`"
            )
        else:
            await interaction.response.send_message(
                f"Включил медленный режим: **1 сообщение раз в {seconds} сек.** `{EMOTIONS['tired']}`"
            )

    @nextcord.slash_command(name="temprole", description="Выдать временную роль участнику")
    @commands.has_permissions(manage_roles=True)
    async def temprole(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кому выдаём роль?"),
        role: nextcord.Role = SlashOption(description="Какую роль?"),
        minutes: int = SlashOption(description="На сколько минут?", min_value=1, max_value=43200)
    ):
        """Выдаёт роль на указанное время и сохраняет таймер в SQLite."""
        await member.add_roles(role, reason=f"Временная роль на {minutes} мин.")
        expires_at = int(time.time()) + minutes * 60

        with get_connection() as conn:
            conn.execute(
                "INSERT INTO temproles (guild_id, user_id, role_id, expires_at) VALUES (?, ?, ?, ?)",
                (interaction.guild.id, member.id, role.id, expires_at)
            )
            conn.commit()

        await interaction.response.send_message(
            f"Выдал роль {role.mention} участнику **{member.display_name}**! "
            f"Снимется <t:{expires_at}:R> `{EMOTIONS['happy']}`"
        )

    @nextcord.slash_command(name="temproles", description="Список активных временных ролей на сервере")
    @commands.has_permissions(manage_roles=True)
    async def temproles(self, interaction: Interaction):
        """Показывает активные временные роли из базы."""
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT user_id, role_id, expires_at FROM temproles WHERE guild_id = ? ORDER BY expires_at ASC",
                (interaction.guild.id,)
            ).fetchall()

        if not rows:
            await interaction.response.send_message(
                f"Активных временных ролей сейчас нет `{EMOTIONS['cozy']}`"
            )
            return

        lines = [
            f"• <@{r['user_id']}> — <@&{r['role_id']}> (до <t:{r['expires_at']}:R>)"
            for r in rows[:20]
        ]
        embed = nextcord.Embed(
            title=f"⏳ Временные роли ({len(rows)})",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed)

    # ==================== CONTEXT MENU (ПКМ -> Приложения) ====================

    @nextcord.user_command(name="Выдать мут (10 мин)")
    @commands.has_permissions(moderate_members=True)
    async def ctx_mute_10m(self, interaction: Interaction, member: nextcord.Member):
        if member == interaction.user:
            await interaction.response.send_message(
                f"Сам себя замутить решил? Отдыхай лучше без таймаута `{EMOTIONS['tired']}`",
                ephemeral=True
            )
            return
        await member.timeout(datetime.timedelta(minutes=10), reason="Быстрый мут (ПКМ)")
        await interaction.response.send_message(
            f"Тсс! **{member.display_name}** отправлен подумать на **10 мин.** `{EMOTIONS['tired']}`"
        )

    @nextcord.user_command(name="Снять мут")
    @commands.has_permissions(moderate_members=True)
    async def ctx_unmute(self, interaction: Interaction, member: nextcord.Member):
        await member.timeout(None)
        await interaction.response.send_message(
            f"Готово! **{member.display_name}** снова может писать в чат~ `{EMOTIONS['cozy']}`"
        )

    @nextcord.user_command(name="Выдать варн")
    @commands.has_permissions(moderate_members=True)
    async def ctx_warn(self, interaction: Interaction, member: nextcord.Member):
        await interaction.response.send_modal(WarnReasonModal(member))

    @nextcord.user_command(name="Посмотреть варны")
    async def ctx_warns(self, interaction: Interaction, member: nextcord.Member):
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, moderator_id, reason, created_at FROM warns WHERE guild_id = ? AND user_id = ? ORDER BY id DESC",
                (interaction.guild.id, member.id)
            ).fetchall()

        if not rows:
            await interaction.response.send_message(
                f"У **{member.display_name}** нет предупреждений! Чистая репутация~ `{EMOTIONS['happy']}`",
                ephemeral=True
            )
            return

        lines = [
            f"`#{r['id']}` — **{r['reason']}** (от <@{r['moderator_id']}>, <t:{r['created_at']}:d>)"
            for r in rows[:15]
        ]
        embed = nextcord.Embed(
            title=f"⚠️ Предупреждения: {member.display_name} ({len(rows)})",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @nextcord.user_command(name="Кикнуть")
    @commands.has_permissions(kick_members=True)
    async def ctx_kick(self, interaction: Interaction, member: nextcord.Member):
        if member == interaction.user:
            await interaction.response.send_message(
                f"Эй, себя выгонять не надо! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                f"У этого участника роль не ниже твоей, тут я бессилен `{EMOTIONS['tired']}`",
                ephemeral=True
            )
            return
        await member.kick(reason="Быстрый кик (ПКМ)")
        await interaction.response.send_message(
            f"Готово! **{member.display_name}** отправлен за дверь. `{EMOTIONS['happy']}`"
        )

    @nextcord.slash_command(name="nickname", description="Управление никнеймами участников")
    @commands.has_permissions(manage_nicknames=True)
    async def nickname(self, interaction: Interaction):
        pass

    @nickname.subcommand(name="set", description="Установить новый никнейм участнику")
    async def nickname_set(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кому меняем ник?"),
        new_nick: str = SlashOption(description="Новый никнейм", max_length=32)
    ):
        await member.edit(nick=new_nick)
        await interaction.response.send_message(
            f"Готово! Теперь **{member.name}** зовётся **{new_nick}**~ `{EMOTIONS['cozy']}`"
        )

    @nickname.subcommand(name="reset", description="Сбросить никнейм участника")
    async def nickname_reset(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Кому сбрасываем ник?")
    ):
        await member.edit(nick=None)
        await interaction.response.send_message(
            f"Сбросил никнейм для **{member.name}** `{EMOTIONS['happy']}`"
        )

    @nextcord.slash_command(name="purge", description="Выборочная очистка сообщений")
    @commands.has_permissions(manage_messages=True)
    async def purge(self, interaction: Interaction):
        pass

    @purge.subcommand(name="user", description="Удалить последние сообщения конкретного участника")
    async def purge_user(
        self,
        interaction: Interaction,
        member: nextcord.Member = SlashOption(description="Чьи сообщения удалить?"),
        amount: int = SlashOption(description="Сколько последних сообщений проверить (1–100)?", min_value=1, max_value=100, default=50)
    ):
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount, check=lambda m: m.author == member)
        await interaction.followup.send(
            f"Удалил **{len(deleted)}** сообщений от **{member.display_name}** `{EMOTIONS['happy']}` 🧹",
            ephemeral=True
        )

    @purge.subcommand(name="images", description="Удалить последние сообщения с картинками/файлами")
    async def purge_images(
        self,
        interaction: Interaction,
        amount: int = SlashOption(description="Сколько последних сообщений проверить (1–100)?", min_value=1, max_value=100, default=50)
    ):
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount, check=lambda m: bool(m.attachments))
        await interaction.followup.send(
            f"Удалил **{len(deleted)}** сообщений с вложениями `{EMOTIONS['happy']}` 🧹",
            ephemeral=True
        )


def setup(bot: commands.Bot):
    bot.add_cog(ModerationCog(bot))
