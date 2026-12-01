import time

import nextcord
from nextcord import Interaction, SlashOption
from nextcord.ext import commands

from config import EMOTIONS
from db import get_connection


class TempVoiceControlView(nextcord.ui.View):
    """Панель управления приватным голосовым каналом."""

    def __init__(self, owner_id: int):
        super().__init__(timeout=None)
        self.owner_id = owner_id
        self.is_locked = False

    @nextcord.ui.button(label="Закрыть/Открыть", style=nextcord.ButtonStyle.secondary, emoji="🔒")
    async def toggle_lock(self, button: nextcord.ui.Button, interaction: Interaction):
        if interaction.user.id != self.owner_id:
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

    @nextcord.ui.button(label="Лимит: 5", style=nextcord.ButtonStyle.secondary, emoji="👥")
    async def set_limit_5(self, button: nextcord.ui.Button, interaction: Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                f"Только владелец комнаты может ей управлять! `{EMOTIONS['shock']}`", ephemeral=True
            )
            return

        new_limit = 0 if interaction.channel.user_limit == 5 else 5
        await interaction.channel.edit(user_limit=new_limit)
        text = "лимит снят" if new_limit == 0 else "лимит: **5 мест**"
        await interaction.response.send_message(f"Готово: {text} `{EMOTIONS['happy']}`", ephemeral=True)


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
                    "SELECT lobby_channel_id FROM tempvoice_settings WHERE guild_id = ?",
                    (member.guild.id,)
                ).fetchone()

            if row and after.channel.id == row["lobby_channel_id"]:
                category = after.channel.category
                new_channel = await member.guild.create_voice_channel(
                    name=f"🎙️ {member.display_name}",
                    category=category
                )
                await member.move_to(new_channel)
                with get_connection() as conn:
                    conn.execute(
                        "INSERT INTO tempvoice_channels (channel_id, owner_id) VALUES (?, ?)",
                        (new_channel.id, member.id)
                    )
                    conn.commit()
                try:
                    await new_channel.send(
                        f"Привет, {member.mention}! Это твоя личная комната `{EMOTIONS['cozy']}`",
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

    @tempvoice.subcommand(name="setup", description="Выбрать голосовой канал-лобби для создания приваток")
    async def tempvoice_setup(
        self,
        interaction: Interaction,
        lobby: nextcord.VoiceChannel = SlashOption(description="Канал, при входе в который создаётся комната")
    ):
        with get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO tempvoice_settings (guild_id, lobby_channel_id) VALUES (?, ?)",
                (interaction.guild.id, lobby.id)
            )
            conn.commit()
        await interaction.response.send_message(
            f"Готово! При входе в {lobby.mention} Калич будет создавать приватную комнату `{EMOTIONS['happy']}`",
            ephemeral=True
        )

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
