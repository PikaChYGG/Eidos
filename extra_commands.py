"""Дополнительные команды Eidos. Срабатывают только на точные фразы."""
import os
import random
import re
import shutil
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

import confirm
import user_commands
from app_paths import workspace_dir

MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля",
          "августа", "сентября", "октября", "ноября", "декабря")
DAYS = ("понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье")

# Чтобы добавить окно настроек или программу, допишите строку.
SITES = {
    "открой гитхаб": "https://github.com",
    "открой переводчик": "https://translate.yandex.ru",
    "открой погоду": "https://yandex.ru/pogoda",
    "открой карты": "https://yandex.ru/maps",
    "открой телеграм веб": "https://web.telegram.org",
    "открой музыку": "https://music.yandex.ru",
}

WINDOWS_PAGES = {
    "открой персонализацию": "ms-settings:personalization",
    "открой настройки питания": "ms-settings:powersleep",
    "открой приложения": "ms-settings:appsfeatures",
    "открой настройки микрофона": "ms-settings:privacy-microphone",
    "открой настройки мыши": "ms-settings:mousetouchpad",
    "открой панель управления": "control.exe",
    "открой монитор ресурсов": "resmon.exe",
    "открой командную строку": "cmd.exe",
    "открой экранную клавиатуру": "osk.exe",
    "открой лупу": "magnify.exe",
    "открой параметры": "ms-settings:",
    "открой настройки звука": "ms-settings:sound",
    "открой настройки экрана": "ms-settings:display",
    "открой настройки вайфая": "ms-settings:network-wifi",
    "открой настройки блютуз": "ms-settings:bluetooth",
    "открой обновления windows": "ms-settings:windowsupdate",
    "открой диспетчер задач": "taskmgr.exe",
    "открой диспетчер устройств": "devmgmt.msc",
    "открой ножницы": "ms-screenclip:",
    "открой пейнт": "mspaint.exe",
}

# Поиск: начало фразы и адрес. Чтобы добавить сайт, допишите строку.
SEARCHES = {
    "найди в яндексе": "https://ya.ru/search/?text=",
    "найди в браузере": "https://www.google.com/search?q=",
    "найди в википедии": "https://ru.wikipedia.org/w/index.php?search=",
    "найди на гитхабе": "https://github.com/search?q=",
    "найди на карте": "https://yandex.ru/maps/?text=",
    "найди картинки": "https://yandex.ru/images/search?text=",
}

HOTKEYS = {
    "открой историю буфера": ("win", "v"),
    "открой эмодзи": ("win", "."),
    "все окна": ("win", "tab"),
    "новый рабочий стол": ("win", "ctrl", "d"),
    "следующий рабочий стол": ("win", "ctrl", "right"),
    "предыдущий рабочий стол": ("win", "ctrl", "left"),
    "добавь в закладки": ("ctrl", "d"),
    "открой историю": ("ctrl", "h"),
    "открой загрузки браузера": ("ctrl", "j"),
    "режим инкогнито": ("ctrl", "shift", "n"),
    "найди на странице": ("ctrl", "f"),
    "скопируй": ("ctrl", "c"),
    "вставь": ("ctrl", "v"),
    "вырежи": ("ctrl", "x"),
    "отмени действие": ("ctrl", "z"),
    "повтори действие": ("ctrl", "y"),
    "выдели всё": ("ctrl", "a"),
    "выдели все": ("ctrl", "a"),
    "сохрани файл": ("ctrl", "s"),
}


def _notes_file():
    return Path(workspace_dir()) / "notes.txt"


def _calculate(low, text):
    """Два числа и одно действие, без eval."""
    expression = text.lower().strip().rstrip(".?!")
    match = re.search(
        r"посчитай\s+(-?\d{1,12}(?:[.,]\d+)?)\s*"
        r"(плюс|\+|минус|-|умножить на|\*|х|x|разделить на|/|процентов от|% от)\s*"
        r"(-?\d{1,12}(?:[.,]\d+)?)$", expression)
    if not match:
        return "Босс, скажите, например: посчитай 15 умножить на 4."
    a, sign, b = match.groups()
    a, b = float(a.replace(",", ".")), float(b.replace(",", "."))
    if sign in ("плюс", "+"):
        result = a + b
    elif sign in ("минус", "-"):
        result = a - b
    elif sign in ("умножить на", "*", "х", "x"):
        result = a * b
    elif sign in ("процентов от", "% от"):
        result = a * b / 100
    elif b == 0:
        return "Босс, на ноль делить нельзя."
    else:
        result = a / b
    return f"Босс, получается {round(result, 4):.15g}."


def _system_info(low):
    if low in ("сколько работает компьютер", "время работы компьютера"):
        import psutil
        minutes = int(datetime.now().timestamp() - psutil.boot_time()) // 60
        return f"Босс, компьютер работает {minutes // 60} ч {minutes % 60} мин."
    if low in ("заряд батареи", "сколько заряда"):
        import psutil
        battery = psutil.sensors_battery()
        if battery is None:
            return "Босс, батарея не обнаружена."
        plugged = ", идёт зарядка" if battery.power_plugged else ""
        return f"Босс, заряд {round(battery.percent)}%{plugged}."
    if low in ("загрузка процессора", "нагрузка на процессор"):
        import psutil
        return f"Босс, процессор загружен на {round(psutil.cpu_percent(interval=0.5))}%."
    if low in ("сколько памяти занято", "оперативная память"):
        import psutil
        memory = psutil.virtual_memory()
        return f"Босс, занято {round(memory.percent)}% оперативной памяти."
    if low in ("сколько места на диске", "свободное место"):
        free = shutil.disk_usage(Path.home()).free / 1024 ** 3
        return f"Босс, на системном диске свободно {free:.0f} ГБ."
    return None


def handle_extra_command(low, text):
    """low: фраза в нижнем регистре без знаков; text: исходная фраза."""
    own = user_commands.run(text)
    if own is not None:
        return own

    now = datetime.now()
    if low in ("который час", "сколько времени", "скажи время"):
        return f"Босс, сейчас {now:%H:%M}."
    if low in ("какое сегодня число", "какая сегодня дата", "какой сегодня день"):
        return (f"Босс, сегодня {now.day} {MONTHS[now.month - 1]} {now.year} года, "
                f"{DAYS[now.weekday()]}.")

    for prefix, address in SEARCHES.items():
        if low.startswith(prefix + " "):
            query = low[len(prefix):].strip()
            webbrowser.open(address + quote_plus(query), new=2)
            return f"Босс, ищу: {query}."

    if low in SITES:
        webbrowser.open(SITES[low], new=2)
        return "Босс, открываю."

    if low.startswith("посчитай "):
        return _calculate(low, text)

    if low in ("что ты умеешь", "список команд"):
        return ("Босс, я умею: время и дата, состояние компьютера, поиск, сайты, "
                "настройки Windows, окна и вкладки, калькулятор, заметки и файлы.")

    info = _system_info(low)
    if info:
        return info

    if low in WINDOWS_PAGES:
        os.startfile(WINDOWS_PAGES[low])
        return "Босс, открываю."

    if low in ("заблокируй компьютер", "заблокируй экран"):
        import ctypes
        if not ctypes.windll.user32.LockWorkStation():
            return "Босс, не удалось заблокировать компьютер."
        return "Босс, блокирую компьютер."

    if low in HOTKEYS:
        import pyautogui
        pyautogui.hotkey(*HOTKEYS[low])
        return "Босс, готово."

    match = re.fullmatch(r"\s*запиши заметку[\s:,]+(.+?)\s*", text, re.IGNORECASE | re.DOTALL)
    if match:
        note = match.group(1)

        def save_note():
            path = _notes_file()
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as notes:
                notes.write(f"{datetime.now():%d.%m.%Y %H:%M}  {note}\n")
            return "Босс, заметка записана."

        return confirm.ask(f"записать заметку «{note}»", save_note)
    if low in ("прочитай заметки", "покажи заметки"):
        path = _notes_file()
        if not path.is_file():
            return "Босс, заметок пока нет."
        lines = path.read_text(encoding="utf-8").splitlines()[-5:]
        return "Последние заметки:\n" + "\n".join(lines)

    if low in ("подбрось монетку", "орёл или решка", "орел или решка"):
        return random.choice(("Босс, орёл.", "Босс, решка."))
    match = re.fullmatch(r"случайное число от (\d{1,9}) до (\d{1,9})", low)
    if match:
        first, last = sorted(map(int, match.groups()))
        return f"Босс, {random.randint(first, last)}."
    return None
