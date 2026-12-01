import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS
from db import get_connection


class TupperCog(commands.Cog):
    """Модуль тапперов (проксирование сообщений через вебхуки в стиле Tupperbox)."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Кэш авторов прокси-сообщений: {message_id: user_id}
        self.proxy_authors: dict[int, int] = {}
        # Автопрокси: {user_id: tupper_id}
        self.autoproxy: dict[int, int] = {}

    async def _get_or_create_webhook(self, channel: nextcord.TextChannel) -> nextcord.Webhook | None:
        """Находит вебхук Калича в канале или создаёт новый."""
        try:
            webhooks = await channel.webhooks()
            for wh in webhooks:
                if wh.name == "Kalich Proxy" and wh.token:
                    return wh
            return await channel.create_webhook(name="Kalich Proxy")
        except nextcord.Forbidden:
            return None

    @commands.Cog.listener()
    async def on_message(self, message: nextcord.Message):
        """Перехватывает сообщения с префиксом таппера и отправляет через вебхук."""
        if message.author.bot or not message.guild or not message.content:
            return

        with get_connection() as conn:
            tuppers = conn.execute(
                "SELECT id, name, prefix, avatar_url FROM tuppers WHERE user_id = ?",
                (message.author.id,)
            ).fetchall()

        if not tuppers:
            return

        for t in tuppers:
            prefix = t["prefix"]
            if message.content.startswith(prefix):
                text = message.content[len(prefix):].strip()
                if not text and not message.attachments:
                    return

                webhook = await self._get_or_create_webhook(message.channel)
                if not webhook:
                    return

                try:
                    await message.delete()
                except nextcord.Forbidden:
                    pass

                files = [await att.to_file() for att in message.attachments]
                sent_msg = await webhook.send(
                    content=text or None,
                    username=t["name"],
                    avatar_url=t["avatar_url"] or None,
                    files=files,
                    wait=True
                )
                self.proxy_authors[sent_msg.id] = message.author.id
                return

        # Если включён автопрокси и сообщение не начинается с '\'
        auto_id = self.autoproxy.get(message.author.id)
        if auto_id and not message.content.startswith("\\"):
            t = next((row for row in tuppers if row["id"] == auto_id), None)
            if t:
                webhook = await self._get_or_create_webhook(message.channel)
                if webhook:
                    try:
                        await message.delete()
                    except nextcord.Forbidden:
                        pass
                    files = [await att.to_file() for att in message.attachments]
                    sent_msg = await webhook.send(
                        content=message.content or None,
                        username=t["name"],
                        avatar_url=t["avatar_url"] or None,
                        files=files,
                        wait=True
                    )
                    self.proxy_authors[sent_msg.id] = message.author.id

    # ==================== SLASH COMMANDS (/tupper) ====================

    @nextcord.slash_command(name="tupper", description="Управление персонажами (тапперами)")
    async def tupper(self, interaction: Interaction):
        pass

    @tupper.subcommand(name="create", description="Создать нового персонажа")
    async def tupper_create(
        self,
        interaction: Interaction,
        name: str = SlashOption(description="Имя персонажа (до 80 символов)", max_length=80),
        prefix: str = SlashOption(description="Триггер в начале сообщения (например: snee:)"),
        avatar_url: str = SlashOption(description="Ссылка на аватарку (необязательно)", required=False)
    ):
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO tuppers (user_id, name, prefix, avatar_url) VALUES (?, ?, ?, ?)",
                (interaction.user.id, name, prefix, avatar_url)
            )
            conn.commit()

        await interaction.response.send_message(
            f"Персонаж **{name}** создан! `{EMOTIONS['happy']}`\n"
            f"Чтобы писать от его лица, просто начинай сообщение с `{prefix} текст`",
            ephemeral=True
        )

    @tupper.subcommand(name="list", description="Список твоих персонажей")
    async def tupper_list(self, interaction: Interaction):
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, name, prefix FROM tuppers WHERE user_id = ? ORDER BY id ASC",
                (interaction.user.id,)
            ).fetchall()

        if not rows:
            await interaction.response.send_message(
                f"У тебя пока нет персонажей. Создай первого через `/tupper create`! `{EMOTIONS['cozy']}`",
                ephemeral=True
            )
            return

        lines = [f"`#{r['id']}` — **{r['name']}** (триггер: `{r['prefix']}`)" for r in rows]
        embed = nextcord.Embed(
            title=f"🎭 Твои персонажи ({len(rows)})",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @tupper.subcommand(name="delete", description="Удалить персонажа по его ID")
    async def tupper_delete(
        self,
        interaction: Interaction,
        tupper_id: int = SlashOption(description="Номер (#ID) персонажа из /tupper list")
    ):
        with get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM tuppers WHERE id = ? AND user_id = ?",
                (tupper_id, interaction.user.id)
            )
            conn.commit()

        if cur.rowcount == 0:
            await interaction.response.send_message(
                f"Не нашёл у тебя персонажа `#{tupper_id}` `{EMOTIONS['shock']}`",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"Персонаж `#{tupper_id}` удалён `{EMOTIONS['cozy']}`",
                ephemeral=True
            )

    @tupper.subcommand(name="auto", description="Включить или выключить автопрокси для персонажа")
    async def tupper_auto(
        self,
        interaction: Interaction,
        tupper_id: int = SlashOption(description="ID персонажа (или 0 чтобы выключить)", default=0)
    ):
        if tupper_id == 0:
            self.autoproxy.pop(interaction.user.id, None)
            await interaction.response.send_message(
                f"Автопрокси выключен! `{EMOTIONS['cozy']}`", ephemeral=True
            )
            return

        with get_connection() as conn:
            row = conn.execute(
                "SELECT name FROM tuppers WHERE id = ? AND user_id = ?",
                (tupper_id, interaction.user.id)
            ).fetchone()

        if not row:
            await interaction.response.send_message(
                f"Не нашёл у тебя персонажа `#{tupper_id}` `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        self.autoproxy[interaction.user.id] = tupper_id
        await interaction.response.send_message(
            f"Автопрокси включён для **{row['name']}**! `{EMOTIONS['happy']}`\n"
            f"*(Чтобы написать от себя, начни сообщение с `\\`. Выключить: `/tupper auto 0`)*",
            ephemeral=True
        )

    # ==================== CONTEXT MENU (ПКМ -> Приложения) ====================

    @nextcord.message_command(name="Кто автор?")
    async def ctx_who_sent(self, interaction: Interaction, message: nextcord.Message):
        author_id = self.proxy_authors.get(message.id)
        if not author_id:
            await interaction.response.send_message(
                f"Не нашёл это сообщение в памяти прокси `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return
        await interaction.response.send_message(
            f"За этим персонажем стоит <@{author_id}> `{EMOTIONS['cozy']}`",
            ephemeral=True
        )

    @nextcord.message_command(name="Удалить сообщение таппера")
    async def ctx_delete_proxy(self, interaction: Interaction, message: nextcord.Message):
        author_id = self.proxy_authors.get(message.id)
        if author_id != interaction.user.id and not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(
                f"Ты можешь удалять только свои сообщения таппера! `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        try:
            await message.delete()
            self.proxy_authors.pop(message.id, None)
            await interaction.response.send_message(
                f"Сообщение таппера удалено `{EMOTIONS['cozy']}`", ephemeral=True
            )
        except nextcord.NotFound:
            await interaction.response.send_message(
                f"Сообщение уже удалено `{EMOTIONS['tired']}`", ephemeral=True
            )


def setup(bot: commands.Bot):
    bot.add_cog(TupperCog(bot))
