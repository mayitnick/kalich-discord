import os
from dotenv import load_dotenv

load_dotenv()

# Токен бота из файла .env
TOKEN = os.getenv("DISCORD_TOKEN")

# Статус Калича в Discord
BOT_STATUS_TEXT = "lo-fi биты в наушниках 🎧"

# Пиксельные эмоции Калича (из CHARACTER.md)
EMOTIONS = {
    "happy": "[^ v ^]",      # Спокойствие / Радость
    "cozy": "(｡･ω･｡)",       # Доброта / Уют
    "tired": "[- _ -]",      # Усталость / Суббота
    "shock": "[o _ o]!",     # Удивление / Предупреждение
    "party": "[> ‿ <]",      # Ликование / Праздник
    "error": "[x _ x]",      # Ошибка / Сбой
}
