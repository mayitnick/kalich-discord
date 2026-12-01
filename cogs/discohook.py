import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS
from db import get_connection

NAMED_COLORS = {
    "green": 0x2ECC71,
    "red": 0xE74C3C,
    "blue": 0x3498DB,
    "orange": 0xFF9F1C,
    "amber": 0xFF9F1C,
    "purple": 0x9B59B6,
    "gold": 0xF1C40F,
    "gray": 0x95A5A6,
}


def _parse_color(value: str) -> int:
    val = value.strip().lower()
    if val in NAMED_COLORS:
        return NAMED_COLORS[val]
    try:
        return int(val.lstrip("#"), 16)
    except ValueError:
        return 0xFF9F1C


def parse_inline_message(raw: str) -> tuple[str | None, list[nextcord.Embed]]:
    """Парсит простой inline-формат (---embed) в content и список Embed-ов."""
    parts = raw.split("---embed")
    content = parts[0].strip() or None
    embeds: list[nextcord.Embed] = []

    for block in parts[1:]:
        lines = block.strip().splitlines()
        if not lines:
            continue

        color = 0xFF9F1C
        # Первая строка может содержать параметры, например: color=green
        first_line = lines[0].strip()
        start_idx = 0
        if first_line.startswith("color="):
            color = _parse_color(first_line.split("=", 1)[1])
            start_idx = 1

        title = None
        footer = None
        image_url = None
        thumb_url = None
        desc_lines = []

        for line in lines[start_idx:]:
            low = line.lower()
            if low.startswith("title:"):
                title = line.split(":", 1)[1].strip()
            elif low.startswith("footer:"):
                footer = line.split(":", 1)[1].strip()
            elif low.startswith("image:"):
                image_url = line.split(":", 1)[1].strip()
            elif low.startswith("thumb:"):
                thumb_url = line.split(":", 1)[1].strip()
            else:
                desc_lines.append(line)

        description = "\n".join(desc_lines).strip() or None
        embed = nextcord.Embed(title=title, description=description, color=color)
        if footer:
            embed.set_footer(text=footer)
        if image_url:
            embed.set_image(url=image_url)
        if thumb_url:
            embed.set_thumbnail(url=thumb_url)
        embeds.append(embed)

    return content, embeds[:10]


class InlineMessageModal(nextcord.ui.Modal):
    """Модальное окно для ввода inline-разметки поста."""

    def __init__(self, webhook: nextcord.Webhook | None = None, username: str | None = None, avatar_url: str | None = None):
        super().__init__(title="📝 Отправить пост (Inline Embed)")
        self.webhook = webhook
        self.username = username
        self.avatar_url = avatar_url

        self.body = nextcord.ui.TextInput(
            label="Текст и ---embed блоки",
            style=nextcord.TextInputStyle.paragraph,
            placeholder=(
                "@everyone\n"
                "---embed color=green\n"
                "title: Всем Привет!\n"
                "Тут основной текст\n"
                "footer: тут подвал"
            ),
            required=True,
            max_length=4000
        )
        self.add_item(self.body)

    async def callback(self, interaction: Interaction):
        content, embeds = parse_inline_message(self.body.value)
        if not content and not embeds:
            await interaction.response.send_message(
                f"Пост пустой! Напиши текст или блок `---embed` `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        if self.webhook:
            await self.webhook.send(
                content=content,
                embeds=embeds,
                username=self.username or "Калич",
                avatar_url=self.avatar_url or None
            )
        else:
            await interaction.channel.send(content=content, embeds=embeds)

        await interaction.response.send_message(
            f"Пост отправлен! `{EMOTIONS['happy']}`", ephemeral=True
        )


class AddButtonModal(nextcord.ui.Modal):
    """Модальное окно для добавления кнопки-ссылки к сообщению."""

    def __init__(self, message: nextcord.Message):
        super().__init__(title="🔗 Добавить кнопку к сообщению")
        self.message = message

        self.label_input = nextcord.ui.TextInput(
            label="Текст на кнопке",
            placeholder="Например: Наш сайт",
            required=True,
            max_length=80
        )
        self.url_input = nextcord.ui.TextInput(
            label="Ссылка (URL)",
            placeholder="https://example.com",
            required=True,
            max_length=300
        )
        self.add_item(self.label_input)
        self.add_item(self.url_input)

    async def callback(self, interaction: Interaction):
        url = self.url_input.value.strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            await interaction.response.send_message(
                f"Ссылка должна начинаться с `http://` или `https://` `{EMOTIONS['error']}`",
                ephemeral=True
            )
            return

        view = nextcord.ui.View()
        view.add_item(nextcord.ui.Button(label=self.label_input.value.strip(), url=url))

        try:
            await self.message.edit(view=view)
            await interaction.response.send_message(
                f"Кнопка добавлена! `{EMOTIONS['happy']}`", ephemeral=True
            )
        except nextcord.Forbidden:
            await interaction.response.send_message(
                f"Я могу добавлять кнопки только к своим сообщениям! `{EMOTIONS['shock']}`",
                ephemeral=True
            )


class DiscohookCog(commands.Cog):
    """Вебхуки, кнопки, приветствия (Welcomer) и автопубликация."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==================== LISTENERS ====================

    @commands.Cog.listener()
    async def on_member_join(self, member: nextcord.Member):
        """Отправляет приветствие при входе нового участника (/welcomer)."""
        with get_connection() as conn:
            row = conn.execute(
                "SELECT channel_id, message FROM welcomer_settings WHERE guild_id = ?",
                (member.guild.id,)
            ).fetchone()

        if not row:
            return

        channel = member.guild.get_channel(row["channel_id"])
        if not channel:
            return

        text = (
            row["message"]
            .replace("{user}", member.mention)
            .replace("{server}", member.guild.name)
            .replace("{count}", str(member.guild.member_count))
        )

        embed = nextcord.Embed(
            title=f"👋 Добро пожаловать, {member.display_name}!",
            description=text,
            color=0xFF9F1C
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Участник #{member.guild.member_count} • {EMOTIONS['cozy']}")

        try:
            await channel.send(embed=embed)
        except nextcord.Forbidden:
            pass

    @commands.Cog.listener()
    async def on_message(self, message: nextcord.Message):
        """Автопубликация сообщений в новостных каналах (/autopublish)."""
        if not message.guild or message.channel.type != nextcord.ChannelType.news:
            return

        with get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM autopublish_channels WHERE channel_id = ?",
                (message.channel.id,)
            ).fetchone()

        if row:
            try:
                await message.publish()
            except (nextcord.Forbidden, nextcord.HTTPException):
                pass

    # ==================== WEBHOOKS (/webhook) ====================

    @nextcord.slash_command(name="webhook", description="Управление вебхуками канала")
    @commands.has_permissions(manage_webhooks=True)
    async def webhook(self, interaction: Interaction):
        pass

    @webhook.subcommand(name="create", description="Создать вебхук в текущем канале")
    async def webhook_create(
        self,
        interaction: Interaction,
        name: str = SlashOption(description="Имя вебхука", max_length=80)
    ):
        wh = await interaction.channel.create_webhook(name=name)
        await interaction.response.send_message(
            f"Вебхук **{wh.name}** создан! `{EMOTIONS['happy']}`\n"
            f"**URL (никому не показывай):** ||{wh.url}||",
            ephemeral=True
        )

    @webhook.subcommand(name="list", description="Список вебхуков в текущем канале (с URL)")
    async def webhook_list(self, interaction: Interaction):
        webhooks = await interaction.channel.webhooks()
        if not webhooks:
            await interaction.response.send_message(
                f"В этом канале пока нет вебхуков `{EMOTIONS['cozy']}`",
                ephemeral=True
            )
            return

        lines = [
            f"• **{wh.name}** — ||{wh.url}||" if wh.token else f"• **{wh.name}** (внешний, без URL)"
            for wh in webhooks[:10]
        ]
        embed = nextcord.Embed(
            title=f"🪝 Вебхуки канала #{interaction.channel.name}",
            description="\n".join(lines),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @webhook.subcommand(name="send", description="Отправить красивый пост (с ---embed) от имени вебхука")
    async def webhook_send(
        self,
        interaction: Interaction,
        name: str = SlashOption(description="Имя отправителя", default="Калич"),
        avatar_url: str = SlashOption(description="Ссылка на аватарку (необязательно)", required=False)
    ):
        webhooks = await interaction.channel.webhooks()
        wh = next((w for w in webhooks if w.name == "Kalich Proxy" and w.token), None)
        if not wh:
            wh = await interaction.channel.create_webhook(name="Kalich Proxy")

        await interaction.response.send_modal(
            InlineMessageModal(webhook=wh, username=name, avatar_url=avatar_url)
        )

    @nextcord.slash_command(name="send", description="Отправить пост с inline-разметкой (---embed) от бота")
    @commands.has_permissions(manage_messages=True)
    async def send_inline(self, interaction: Interaction):
        await interaction.response.send_modal(InlineMessageModal())

    # ==================== WELCOMER (/welcomer) ====================

    @nextcord.slash_command(name="welcomer", description="Настройка приветствий для новых участников")
    @commands.has_permissions(manage_guild=True)
    async def welcomer(self, interaction: Interaction):
        pass

    @welcomer.subcommand(name="set", description="Включить приветствия в выбранном канале")
    async def welcomer_set(
        self,
        interaction: Interaction,
        channel: nextcord.TextChannel = SlashOption(description="Канал для приветствий"),
        message: str = SlashOption(
            description="Текст (можно использовать {user}, {server}, {count})",
            default="Привет, {user}! Добро пожаловать на **{server}**~ [^ v ^]"
        )
    ):
        with get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO welcomer_settings (guild_id, channel_id, message) VALUES (?, ?, ?)",
                (interaction.guild.id, channel.id, message)
            )
            conn.commit()

        await interaction.response.send_message(
            f"Приветствия настроены в {channel.mention}! `{EMOTIONS['happy']}`",
            ephemeral=True
        )

    @welcomer.subcommand(name="off", description="Отключить приветствия на сервере")
    async def welcomer_off(self, interaction: Interaction):
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM welcomer_settings WHERE guild_id = ?",
                (interaction.guild.id,)
            )
            conn.commit()

        await interaction.response.send_message(
            f"Приветствия отключены `{EMOTIONS['cozy']}`",
            ephemeral=True
        )

    # ==================== AUTOPUBLISH (/autopublish) ====================

    @nextcord.slash_command(name="autopublish", description="Вкл/выкл автопубликацию в текущем новостном канале")
    @commands.has_permissions(manage_channels=True)
    async def autopublish(self, interaction: Interaction):
        if interaction.channel.type != nextcord.ChannelType.news:
            await interaction.response.send_message(
                f"Эта команда работает только в новостных каналах (Announcement)! `{EMOTIONS['shock']}`",
                ephemeral=True
            )
            return

        with get_connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM autopublish_channels WHERE channel_id = ?",
                (interaction.channel.id,)
            ).fetchone()

            if exists:
                conn.execute("DELETE FROM autopublish_channels WHERE channel_id = ?", (interaction.channel.id,))
                conn.commit()
                await interaction.response.send_message(
                    f"Автопубликация в {interaction.channel.mention} **отключена** `{EMOTIONS['cozy']}`",
                    ephemeral=True
                )
            else:
                conn.execute("INSERT INTO autopublish_channels (channel_id) VALUES (?)", (interaction.channel.id,))
                conn.commit()
                await interaction.response.send_message(
                    f"Автопубликация в {interaction.channel.mention} **включена**! `{EMOTIONS['happy']}`",
                    ephemeral=True
                )

    # ==================== CONTEXT MENU (ПКМ -> Приложения) ====================

    @nextcord.message_command(name="Добавить кнопку")
    @commands.has_permissions(manage_messages=True)
    async def ctx_add_button(self, interaction: Interaction, message: nextcord.Message):
        await interaction.response.send_modal(AddButtonModal(message))


def setup(bot: commands.Bot):
    bot.add_cog(DiscohookCog(bot))
