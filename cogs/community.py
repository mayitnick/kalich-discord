import time

import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS
from db import get_connection


class RenameVoiceModal(nextcord.ui.Modal):
    """Модальное окно для переименования приватной комнаты."""

    def __init__(self):
        super().__init__(title="✏️ Переименовать комнату")
        self.name_input = nextcord.ui.TextInput(
            label="Новое название",
            placeholder="Например: Чилл под lo-fi",
            required=True,
            max_length=50
        )
        self.add_item(self.name_input)

    async def callback(self, interaction: Interaction):
        await interaction.channel.edit(name=self.name_input.value.strip())
        await interaction.response.send_message(
            f"Комната переименована в **{self.name_input.value.strip()}**! `{EMOTIONS['happy']}`",
            ephemeral=True
        )


class LimitVoiceModal(nextcord.ui.Modal):
    """Модальное окно для установки лимита участников."""

    def __init__(self):
        super().__init__(title="👥 Лимит участников")
        self.limit_input = nextcord.ui.TextInput(
            label="Максимум человек (0 — без лимита)",
            placeholder="Например: 5",
            required=True,
            max_length=2
        )
        self.add_item(self.limit_input)

    async def callback(self, interaction: Interaction):
        try:
            limit = int(self.limit_input.value.strip())
            if not (0 <= limit <= 99):
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                f"Введи число от 0 до 99! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        await interaction.channel.edit(user_limit=limit)
        text = "лимит снят" if limit == 0 else f"лимит: **{limit} чел.**"
        await interaction.response.send_message(f"Готово: {text} `{EMOTIONS['happy']}`", ephemeral=True)


class VoiceUserActionView(nextcord.ui.View):
    """Выбор участника для кика или передачи прав владельца комнаты."""

    def __init__(self, action: str, control_view: "TempVoiceControlView"):
        super().__init__(timeout=60)
        self.action = action
        self.control_view = control_view

    @nextcord.ui.user_select(placeholder="Выбери участника...", min_values=1, max_values=1)
    async def select_user(self, select: nextcord.ui.UserSelect, interaction: Interaction):
        target = select.values[0]
        if not isinstance(target, nextcord.Member):
            target = interaction.guild.get_member(target.id)

        if self.action == "kick":
            if target and target.voice and target.voice.channel == interaction.channel:
                await target.move_to(None, reason="Кикнут владельцем приватки")
                await interaction.response.edit_message(
                    content=f"Отключил **{target.display_name}** от комнаты `{EMOTIONS['cozy']}`",
                    view=None
                )
            else:
                await interaction.response.edit_message(
                    content=f"Этот участник сейчас не в твоей комнате `{EMOTIONS['shock']}`",
                    view=None
                )
        elif self.action == "transfer":
            if not target or target.bot:
                await interaction.response.edit_message(
                    content=f"Нельзя передать права боту! `{EMOTIONS['shock']}`", view=None
                )
                return
            self.control_view.owner_id = target.id
            with get_connection() as conn:
                conn.execute(
                    "UPDATE tempvoice_channels SET owner_id = ? WHERE channel_id = ?",
                    (target.id, interaction.channel.id)
                )
                conn.commit()
            await interaction.response.edit_message(
                content=f"Права владельца переданы **{target.display_name}**! `{EMOTIONS['happy']}`",
                view=None
            )


class TempVoiceControlView(nextcord.ui.View):
    """Расширенная панель управления приватным голосовым каналом."""

    def __init__(self, owner_id: int):
        super().__init__(timeout=None)
        self.owner_id = owner_id
        self.is_locked = False
        self.is_hidden = False

    def _is_owner(self, interaction: Interaction) -> bool:
        return interaction.user.id == self.owner_id

    @nextcord.ui.button(label="Имя", style=nextcord.ButtonStyle.primary, emoji="✏️", row=0)
    async def rename_btn(self, button: nextcord.ui.Button, interaction: Interaction):
        if not self._is_owner(interaction):
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        await interaction.response.send_modal(RenameVoiceModal())

    @nextcord.ui.button(label="Лимит", style=nextcord.ButtonStyle.primary, emoji="👥", row=0)
    async def limit_btn(self, button: nextcord.ui.Button, interaction: Interaction):
        if not self._is_owner(interaction):
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        await interaction.response.send_modal(LimitVoiceModal())

    @nextcord.ui.button(label="Закрыть/Открыть", style=nextcord.ButtonStyle.secondary, emoji="🔒", row=0)
    async def toggle_lock(self, button: nextcord.ui.Button, interaction: Interaction):
        if not self._is_owner(interaction):
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        self.is_locked = not self.is_locked
        overwrite = interaction.channel.overwrites_for(interaction.guild.default_role)
        overwrite.connect = not self.is_locked
        await interaction.channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)

        state = "закрыта 🔒" if self.is_locked else "открыта 🔓"
        await interaction.response.send_message(f"Комната теперь **{state}**!", ephemeral=True)

    @nextcord.ui.button(label="Скрыть/Показать", style=nextcord.ButtonStyle.secondary, emoji="👁️", row=1)
    async def toggle_hide(self, button: nextcord.ui.Button, interaction: Interaction):
        if not self._is_owner(interaction):
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        self.is_hidden = not self.is_hidden
        overwrite = interaction.channel.overwrites_for(interaction.guild.default_role)
        overwrite.view_channel = not self.is_hidden
        await interaction.channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)

        state = "скрыта 👁️" if self.is_hidden else "видна всем 👀"
        await interaction.response.send_message(f"Комната теперь **{state}**!", ephemeral=True)

    @nextcord.ui.button(label="Кикнуть", style=nextcord.ButtonStyle.danger, emoji="🥾", row=1)
    async def kick_btn(self, button: nextcord.ui.Button, interaction: Interaction):
        if not self._is_owner(interaction):
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        await interaction.response.send_message(
            "Кого отключить от комнаты?", view=VoiceUserActionView("kick", self), ephemeral=True
        )

    @nextcord.ui.button(label="Передать права", style=nextcord.ButtonStyle.success, emoji="👑", row=1)
    async def transfer_btn(self, button: nextcord.ui.Button, interaction: Interaction):
        if not self._is_owner(interaction):
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return
        await interaction.response.send_message(
            "Кому передать управление комнатой?", view=VoiceUserActionView("transfer", self), ephemeral=True
        )


class ConfessModal(nextcord.ui.Modal):
    """Модальное окно для анонимного признания (/confess)."""

    def __init__(self):
        super().__init__(title="✉️ Анонимное сообщение")
        self.text_input = nextcord.ui.TextInput(
            label="Твоё сообщение",
            style=nextcord.TextInputStyle.paragraph,
            placeholder="Напиши что-нибудь интересное... Никто не узнает, что это ты!",
            required=True,
            max_length=1500
        )
        self.add_item(self.text_input)

    async def callback(self, interaction: Interaction):
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO confessions (guild_id, user_id, text, created_at) VALUES (?, ?, ?, ?)",
                (interaction.guild.id, interaction.user.id, self.text_input.value, int(time.time()))
            )
            conn.commit()
            post_id = cur.lastrowid

        embed = nextcord.Embed(
            title=f"✉️ Анонимное сообщение #{post_id}",
            description=self.text_input.value,
            color=0xFF9F1C
        )
        embed.set_footer(text=f"Отправлено через /confess • {EMOTIONS['cozy']}")
        await interaction.channel.send(embed=embed)
        await interaction.response.send_message(
            f"Отправил анонимно под номером `#{post_id}`! `{EMOTIONS['happy']}`", ephemeral=True
        )


class CommunityCog(commands.Cog):
    """Фичи сообщества: Starboard, Temp Voice (Приватки) и Анонимная почта."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==================== STARBOARD ====================

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: nextcord.RawReactionActionEvent):
        if not payload.guild_id or str(payload.emoji) != "⭐":
            return

        with get_connection() as conn:
            settings = conn.execute(
                "SELECT channel_id, threshold FROM starboard_settings WHERE guild_id = ?",
                (payload.guild_id,)
            ).fetchone()
            if not settings:
                return

            already = conn.execute(
                "SELECT 1 FROM starboard_posts WHERE original_msg_id = ?",
                (payload.message_id,)
            ).fetchone()
            if already:
                return

        channel = self.bot.get_channel(payload.channel_id)
        if not channel or channel.id == settings["channel_id"]:
            return

        try:
            message = await channel.fetch_message(payload.message_id)
        except (nextcord.NotFound, nextcord.Forbidden):
            return

        star_reaction = next((r for r in message.reactions if str(r.emoji) == "⭐"), None)
        if not star_reaction or star_reaction.count < settings["threshold"]:
            return

        star_channel = self.bot.get_channel(settings["channel_id"])
        if not star_channel:
            return

        embed = nextcord.Embed(
            description=message.content or "*[без текста]*",
            color=0xF1C40F
        )
        embed.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
        if message.attachments and message.attachments[0].content_type and message.attachments[0].content_type.startswith("image/"):
            embed.set_image(url=message.attachments[0].url)
        embed.set_footer(text=f"⭐ {star_reaction.count} • #{channel.name}")

        view = nextcord.ui.View()
        view.add_item(nextcord.ui.Button(label="Перейти к сообщению", url=message.jump_url))

        sb_msg = await star_channel.send(embed=embed, view=view)
        with get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO starboard_posts (original_msg_id, starboard_msg_id) VALUES (?, ?)",
                (message.id, sb_msg.id)
            )
            conn.commit()

    @nextcord.slash_command(name="starboard", description="Настройка доски почёта (Starboard)")
    @commands.has_permissions(manage_guild=True)
    async def starboard(self, interaction: Interaction):
        pass

    @starboard.subcommand(name="set", description="Включить Starboard в выбранном канале")
    async def starboard_set(
        self,
        interaction: Interaction,
        channel: nextcord.TextChannel = SlashOption(description="Канал для лучших сообщений"),
        threshold: int = SlashOption(description="Сколько ⭐ нужно (по умолчанию 5)", min_value=1, max_value=50, default=5)
    ):
        with get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO starboard_settings (guild_id, channel_id, threshold) VALUES (?, ?, ?)",
                (interaction.guild.id, channel.id, threshold)
            )
            conn.commit()
        await interaction.response.send_message(
            f"Starboard настроен в {channel.mention} (порог: **{threshold} ⭐**)! `{EMOTIONS['happy']}`",
            ephemeral=True
        )

    @starboard.subcommand(name="off", description="Отключить Starboard")
    async def starboard_off(self, interaction: Interaction):
        with get_connection() as conn:
            conn.execute("DELETE FROM starboard_settings WHERE guild_id = ?", (interaction.guild.id,))
            conn.commit()
        await interaction.response.send_message(f"Starboard отключён `{EMOTIONS['cozy']}`", ephemeral=True)

    # ==================== TEMP VOICE (ПРИВАТКИ) ====================

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: nextcord.Member, before: nextcord.VoiceState, after: nextcord.VoiceState):
        # 1. Проверяем вход в лобби-канал
        if after.channel:
            with get_connection() as conn:
                row = conn.execute(
                    "SELECT lobby_channel_id, name_template, default_limit, category_id, panel_text "
                    "FROM tempvoice_settings WHERE guild_id = ?",
                    (member.guild.id,)
                ).fetchone()

            if row and after.channel.id == row["lobby_channel_id"]:
                category = (
                    member.guild.get_channel(row["category_id"])
                    if row["category_id"] else after.channel.category
                )
                room_name = row["name_template"].replace("{user}", member.display_name)[:100]
                new_channel = await member.guild.create_voice_channel(
                    name=room_name,
                    category=category,
                    user_limit=row["default_limit"]
                )
                await member.move_to(new_channel)
                with get_connection() as conn:
                    conn.execute(
                        "INSERT INTO tempvoice_channels (channel_id, owner_id) VALUES (?, ?)",
                        (new_channel.id, member.id)
                    )
                    conn.commit()
                try:
                    panel_msg = row["panel_text"].replace("{user}", member.mention)
                    await new_channel.send(
                        f"{panel_msg} `{EMOTIONS['cozy']}`",
                        view=TempVoiceControlView(member.id)
                    )
                except nextcord.Forbidden:
                    pass

        # 2. Проверяем выход из временного канала (если пустой — удаляем)
        if before.channel and len(before.channel.members) == 0:
            with get_connection() as conn:
                is_temp = conn.execute(
                    "SELECT 1 FROM tempvoice_channels WHERE channel_id = ?",
                    (before.channel.id,)
                ).fetchone()
                if is_temp:
                    conn.execute("DELETE FROM tempvoice_channels WHERE channel_id = ?", (before.channel.id,))
                    conn.commit()
                    try:
                        await before.channel.delete(reason="Временный голосовой канал опустел")
                    except (nextcord.Forbidden, nextcord.NotFound):
                        pass

    @nextcord.slash_command(name="tempvoice", description="Настройка временных голосовых комнат")
    @commands.has_permissions(manage_channels=True)
    async def tempvoice(self, interaction: Interaction):
        pass

    @tempvoice.subcommand(name="setup", description="Настроить лобби и стилистику приватных комнат")
    async def tempvoice_setup(
        self,
        interaction: Interaction,
        lobby: nextcord.VoiceChannel = SlashOption(description="Канал-лобби, при входе в который создаётся комната"),
        name_template: str = SlashOption(
            description="Шаблон названия (используй {user})",
            default="🎙️ {user}",
            max_length=50
        ),
        default_limit: int = SlashOption(
            description="Лимит мест по умолчанию (0 — без лимита)",
            min_value=0,
            max_value=99,
            default=0
        ),
        category: nextcord.CategoryChannel = SlashOption(
            description="Категория для комнат (если не указана — как у лобби)",
            required=False
        ),
        panel_text: str = SlashOption(
            description="Текст панели управления (используй {user})",
            default="Привет, {user}! Это твоя личная комната",
            max_length=300
        )
    ):
        cat_id = category.id if category else None
        with get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO tempvoice_settings "
                "(guild_id, lobby_channel_id, name_template, default_limit, category_id, panel_text) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (interaction.guild.id, lobby.id, name_template, default_limit, cat_id, panel_text)
            )
            conn.commit()
        await interaction.response.send_message(
            f"Приватки настроены! `{EMOTIONS['happy']}`\n"
            f"• **Лобби:** {lobby.mention}\n"
            f"• **Шаблон имени:** `{name_template}`\n"
            f"• **Лимит по умолчанию:** {default_limit if default_limit > 0 else 'Без лимита'}",
            ephemeral=True
        )

    @tempvoice.subcommand(name="show", description="Показать текущие настройки приваток")
    async def tempvoice_show(self, interaction: Interaction):
        with get_connection() as conn:
            row = conn.execute(
                "SELECT lobby_channel_id, name_template, default_limit, category_id, panel_text "
                "FROM tempvoice_settings WHERE guild_id = ?",
                (interaction.guild.id,)
            ).fetchone()
        if not row:
            await interaction.response.send_message(
                f"Приватки на этом сервере ещё не настроены `{EMOTIONS['cozy']}`", ephemeral=True
            )
            return
        cat_text = f"<#{row['category_id']}>" if row["category_id"] else "Как у лобби"
        embed = nextcord.Embed(
            title="🎙️ Настройки приватных комнат",
            description=(
                f"**Лобби:** <#{row['lobby_channel_id']}>\n"
                f"**Категория:** {cat_text}\n"
                f"**Шаблон имени:** `{row['name_template']}`\n"
                f"**Лимит по умолчанию:** {row['default_limit'] if row['default_limit'] > 0 else 'Без лимита'}\n"
                f"**Текст панели:** {row['panel_text']}"
            ),
            color=0xFF9F1C
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @tempvoice.subcommand(name="off", description="Отключить временные голосовые комнаты")
    async def tempvoice_off(self, interaction: Interaction):
        with get_connection() as conn:
            conn.execute("DELETE FROM tempvoice_settings WHERE guild_id = ?", (interaction.guild.id,))
            conn.commit()
        await interaction.response.send_message(f"Временные комнаты отключены `{EMOTIONS['cozy']}`", ephemeral=True)

    # ==================== CONFESSIONS ====================

    @nextcord.slash_command(name="confess", description="Отправить анонимное сообщение в этот канал")
    async def confess(self, interaction: Interaction):
        await interaction.response.send_modal(ConfessModal())


def setup(bot: commands.Bot):
    bot.add_cog(CommunityCog(bot))
