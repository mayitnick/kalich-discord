# 🤖 AGENTS.md — Как работать с проектом Kalich Discord Bot

Максимально простой гайд: где что лежит и как добавлять новые команды.

---

## 📁 Структура проекта

Никаких лишних папок и сложных обёрток — только самое нужное:

```text
KalichDiscordBot/
├── bot.py              # Запуск бота и автоподключение модулей из cogs/
├── config.py           # Токен, статус и эмоции Калича
├── cogs/               # Папка с командами (каждый файл = отдельный модуль)
│   ├── general.py      # /ping и пасхалки
│   └── moderation.py   # /kick, /ban, /unban, /mute, /unmute, /clear
├── CHARACTER.md        # Характер и лор Калича
├── README.md           # Описание и инструкция по запуску
└── requirements.txt    # Библиотеки (nextcord, python-dotenv)
```

---

## 🧩 Как добавить новую команду или модуль

1. Создай новый `.py` файл в папке `cogs/` (например, `cogs/fun.py`).
2. Скопируй туда этот простой шаблон:
   ```python
   import nextcord
   from nextcord import Interaction
   from nextcord.ext import commands
   from config import EMOTIONS

   class FunCog(commands.Cog):
       def __init__(self, bot: commands.Bot):
           self.bot = bot

       @nextcord.slash_command(name="hello", description="Поздороваться с Каличем")
       async def hello(self, interaction: Interaction):
           await interaction.response.send_message(
               f"Привет-привет! Рад тебя видеть~ `{EMOTIONS['cozy']}`"
           )

   def setup(bot: commands.Bot):
       bot.add_cog(FunCog(bot))
   ```
3. **Готово!** `bot.py` сам найдёт новый файл при следующем запуске.

---

## 🦊 Стиль Калича

- **Пиши живо, без канцелярита** (подробности в [`CHARACTER.md`](./CHARACTER.md)).
- **Бери эмоции из `config.py` (`EMOTIONS`):**
  `happy` `[^ v ^]` · `cozy` `(｡･ω･｡)` · `tired` `[- _ -]` · `shock` `[o _ o]!` · `party` `[> ‿ <]` · `error` `[x _ x]`
- **Код:** пиши чисто по PEP 8, комментарии — на русском.
