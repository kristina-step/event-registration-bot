import os
import re
from datetime import datetime, timedelta

import gspread
import telebot
from dotenv import load_dotenv
from telebot import types
import threading
import time
from zoneinfo import ZoneInfo




EVENT_NAME = 'Лекция «Как не сойти с ума»'
EVENT_DATE = "15.08.2026"
EVENT_TIME = "19:00"

ALMATY_TZ = ZoneInfo("Asia/Almaty")

EVENT_DATETIME = datetime(
    year=2026,
    month=8,
    day=15,
    hour=19,
    minute=0,
    tzinfo=ALMATY_TZ,
)

REMINDER_3_DAYS_TEXT = (
    "Привет! 👋\n\n"
    f"Напоминаем, что уже через 3 дня состоится "
    f"{EVENT_NAME}.\n\n"
    f"📅 Дата: {EVENT_DATE}\n"
    f"🕐 Время: {EVENT_TIME}"
)

REMINDER_1_DAY_TEXT = (
    "Привет! 👋\n\n"
    f"Уже завтра состоится {EVENT_NAME}!\n\n"
    f"📅 Дата: {EVENT_DATE}\n"
    f"🕐 Время: {EVENT_TIME}\n\n"
    "До встречи ✨"
)


def send_reminders() -> None:
    """
    Проверяет таблицу и отправляет напоминания участникам.

    Столбцы:
    B — Telegram ID
    G — напоминание за 3 дня
    H — напоминание за 1 день
    """
    now = datetime.now(ALMATY_TZ)

    reminder_3_days_time = EVENT_DATETIME - timedelta(days=3)
    reminder_1_day_time = EVENT_DATETIME - timedelta(days=1)

    rows = worksheet.get_all_values()

    for row_number, row in enumerate(rows[1:], start=2):
        try:
            telegram_id = row[1].strip()

            reminder_3_days_status = (
                row[6].strip().lower()
                if len(row) > 6
                else "нет"
            )

            reminder_1_day_status = (
                row[7].strip().lower()
                if len(row) > 7
                else "нет"
            )

            if not telegram_id:
                continue

            if (
                now >= reminder_3_days_time
                and reminder_3_days_status != "да"
            ):
                bot.send_message(
                    int(telegram_id),
                    REMINDER_3_DAYS_TEXT,
                )

                worksheet.update_cell(
                    row_number,
                    7,
                    "Да",
                )

                print(
                    f"Отправлено напоминание за 3 дня: "
                    f"{telegram_id}"
                )

            if (
                now >= reminder_1_day_time
                and reminder_1_day_status != "да"
            ):
                bot.send_message(
                    int(telegram_id),
                    REMINDER_1_DAY_TEXT,
                )

                worksheet.update_cell(
                    row_number,
                    8,
                    "Да",
                )

                print(
                    f"Отправлено напоминание за 1 день: "
                    f"{telegram_id}"
                )

        except telebot.apihelper.ApiTelegramException as error:
            print(
                f"Не удалось отправить сообщение "
                f"пользователю из строки {row_number}: {error}"
            )

        except (ValueError, IndexError) as error:
            print(
                f"Ошибка данных в строке {row_number}: {error}"
            )

        except gspread.exceptions.APIError as error:
            print(
                f"Ошибка Google Таблицы: {error}"
            )

load_dotenv()

def reminder_worker() -> None:
    """
    Фоновый поток, который проверяет напоминания
    каждые пять минут.
    """
    while True:
        try:
            send_reminders()
        except Exception as error:
            print(f"Ошибка проверки напоминаний: {error}")

        time.sleep(300)

BOT_TOKEN = os.getenv("BOT_TOKEN")
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")

if not BOT_TOKEN:
    raise ValueError("В файле .env отсутствует BOT_TOKEN")

if not SPREADSHEET_ID:
    raise ValueError("В файле .env отсутствует SPREADSHEET_ID")


bot = telebot.TeleBot(BOT_TOKEN)

google_client = gspread.service_account(
    filename="credentials.json"
)

spreadsheet = google_client.open_by_key(SPREADSHEET_ID)
worksheet = spreadsheet.sheet1

user_data: dict[int, dict[str, str]] = {}


def get_main_keyboard() -> types.ReplyKeyboardMarkup:
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=False,
    )

    keyboard.add(
        types.KeyboardButton("🎟 Записаться")
    )

    keyboard.add(
        types.KeyboardButton("ℹ️ О мероприятии")
    )

    return keyboard


def get_phone_keyboard() -> types.ReplyKeyboardMarkup:
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=True,
    )

    keyboard.add(
        types.KeyboardButton(
            text="📱 Отправить номер телефона",
            request_contact=True,
        )
    )

    keyboard.add(
        types.KeyboardButton("❌ Отмена")
    )

    return keyboard


def get_confirmation_keyboard() -> types.ReplyKeyboardMarkup:
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=True,
    )

    keyboard.row(
        types.KeyboardButton("✅ Подтвердить"),
        types.KeyboardButton("✏️ Заполнить заново"),
    )

    keyboard.add(
        types.KeyboardButton("❌ Отмена")
    )

    return keyboard


# ============================================================
# РАБОТА С GOOGLE ТАБЛИЦЕЙ
# ============================================================

def get_registered_telegram_ids() -> set[str]:
    """
    Получает из второго столбца таблицы Telegram ID
    всех зарегистрированных пользователей.
    """
    telegram_ids = worksheet.col_values(2)

    # Первый элемент — заголовок Telegram ID.
    return set(telegram_ids[1:])


def is_user_registered(user_id: int) -> bool:
    return str(user_id) in get_registered_telegram_ids()


def save_registration(message: telebot.types.Message) -> None:
    user_id = message.from_user.id
    registration = user_data[user_id]

    username = message.from_user.username

    if username:
        username_text = f"@{username}"
    else:
        username_text = "нет username"

    worksheet.append_row(
        [
            datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
            str(user_id),
            username_text,
            registration["name"],
            registration["phone"],
            registration["email"],
            "Нет",
            "Нет",
        ],
        value_input_option="USER_ENTERED",
    )


# ============================================================
# ПРОВЕРКА ДАННЫХ
# ============================================================

def is_valid_name(name: str) -> bool:
    name = name.strip()

    if len(name) < 2:
        return False

    # В имени должна быть хотя бы одна буква.
    return bool(re.search(r"[A-Za-zА-Яа-яЁё]", name))


def is_valid_phone(phone: str) -> bool:
    """
    Оставляет только цифры и проверяет,
    что их от 10 до 15.
    """
    digits = re.sub(r"\D", "", phone)

    return 10 <= len(digits) <= 15


def is_valid_email(email: str) -> bool:
    email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    return bool(
        re.fullmatch(email_pattern, email.strip())
    )


# ============================================================
# ОСНОВНЫЕ КОМАНДЫ
# ============================================================

@bot.message_handler(commands=["start"])
def start_command(message: telebot.types.Message) -> None:
    first_name = message.from_user.first_name or "друг"

    bot.send_message(
        message.chat.id,
        (
            f"Привет, {first_name}! 👋\n\n"
            f"Здесь можно зарегистрироваться на мероприятие "
            f"{EVENT_NAME}."
        ),
        reply_markup=get_main_keyboard(),
    )


@bot.message_handler(commands=["cancel"])
def cancel_command(message: telebot.types.Message) -> None:
    cancel_registration(message)


@bot.message_handler(
    func=lambda message: message.text == "ℹ️ О мероприятии"
)
def show_event_information(
    message: telebot.types.Message,
) -> None:
    bot.send_message(
        message.chat.id,
        (
            f"✨ {EVENT_NAME}\n\n"
            f"📅 Дата: {EVENT_DATE}\n"
            f"🕐 Время: {EVENT_TIME}\n\n"
            "Чтобы зарегистрироваться, нажми "
            "«🎟 Записаться»."
        ),
        reply_markup=get_main_keyboard(),
    )


# ============================================================
# ШАГ 1: НАЧАЛО РЕГИСТРАЦИИ
# ============================================================

@bot.message_handler(
    func=lambda message: message.text == "🎟 Записаться"
)
def begin_registration(
    message: telebot.types.Message,
) -> None:
    user_id = message.from_user.id

    try:
        if is_user_registered(user_id):
            bot.send_message(
                message.chat.id,
                (
                    "Ты уже зарегистрирована на мероприятие 🎉\n\n"
                    "Повторно заполнять форму не нужно."
                ),
                reply_markup=get_main_keyboard(),
            )
            return

    except gspread.exceptions.APIError:
        bot.send_message(
            message.chat.id,
            (
                "Не удалось проверить регистрацию в таблице. "
                "Попробуй немного позже."
            ),
        )
        return

    user_data[user_id] = {}

    sent_message = bot.send_message(
        message.chat.id,
        (
            "Начинаем регистрацию ✨\n\n"
            "Напиши своё имя и фамилию."
        ),
        reply_markup=types.ReplyKeyboardRemove(),
    )

    bot.register_next_step_handler(
        sent_message,
        process_name,
    )


# ============================================================
# ШАГ 2: ИМЯ
# ============================================================

def process_name(message: telebot.types.Message) -> None:
    if check_cancel(message):
        return

    user_id = message.from_user.id
    name = message.text.strip() if message.text else ""

    if not is_valid_name(name):
        sent_message = bot.send_message(
            message.chat.id,
            (
                "Не получилось распознать имя 😔\n\n"
                "Напиши имя и фамилию текстом."
            ),
        )

        bot.register_next_step_handler(
            sent_message,
            process_name,
        )
        return

    user_data.setdefault(user_id, {})
    user_data[user_id]["name"] = name

    sent_message = bot.send_message(
        message.chat.id,
        (
            "Теперь отправь номер телефона.\n\n"
            "Можно нажать кнопку ниже или написать номер вручную."
        ),
        reply_markup=get_phone_keyboard(),
    )

    bot.register_next_step_handler(
        sent_message,
        process_phone,
    )


# ============================================================
# ШАГ 3: ТЕЛЕФОН
# ============================================================

def process_phone(message: telebot.types.Message) -> None:
    if check_cancel(message):
        return

    user_id = message.from_user.id

    if message.contact:
        phone = message.contact.phone_number
    elif message.text:
        phone = message.text.strip()
    else:
        phone = ""

    if not is_valid_phone(phone):
        sent_message = bot.send_message(
            message.chat.id,
            (
                "Кажется, номер указан неверно 😔\n\n"
                "Напиши номер ещё раз или нажми кнопку ниже."
            ),
            reply_markup=get_phone_keyboard(),
        )

        bot.register_next_step_handler(
            sent_message,
            process_phone,
        )
        return

    user_data.setdefault(user_id, {})
    user_data[user_id]["phone"] = phone

    sent_message = bot.send_message(
        message.chat.id,
        "Теперь напиши адрес электронной почты.",
        reply_markup=types.ReplyKeyboardRemove(),
    )

    bot.register_next_step_handler(
        sent_message,
        process_email,
    )


# ============================================================
# ШАГ 4: EMAIL
# ============================================================

def process_email(message: telebot.types.Message) -> None:
    if check_cancel(message):
        return

    user_id = message.from_user.id
    email = message.text.strip() if message.text else ""

    if not is_valid_email(email):
        sent_message = bot.send_message(
            message.chat.id,
            (
                "Похоже, в адресе есть ошибка 😔\n\n"
                "Напиши почту в формате:\n"
                "example@mail.ru"
            ),
        )

        bot.register_next_step_handler(
            sent_message,
            process_email,
        )
        return

    user_data.setdefault(user_id, {})
    user_data[user_id]["email"] = email.lower()

    show_confirmation(message)


# ============================================================
# ПОДТВЕРЖДЕНИЕ
# ============================================================

def show_confirmation(
    message: telebot.types.Message,
) -> None:
    user_id = message.from_user.id
    registration = user_data[user_id]

    bot.send_message(
        message.chat.id,
        (
            "Проверь введённые данные:\n\n"
            f"👤 Имя: {registration['name']}\n"
            f"📱 Телефон: {registration['phone']}\n"
            f"📧 Email: {registration['email']}\n\n"
            f"Мероприятие: {EVENT_NAME}\n"
            f"Дата: {EVENT_DATE}\n"
            f"Время: {EVENT_TIME}\n\n"
            "Всё правильно?"
        ),
        reply_markup=get_confirmation_keyboard(),
    )


@bot.message_handler(
    func=lambda message: message.text == "✅ Подтвердить"
)
def confirm_registration(
    message: telebot.types.Message,
) -> None:
    user_id = message.from_user.id

    if user_id not in user_data:
        bot.send_message(
            message.chat.id,
            (
                "У меня нет незавершённой регистрации.\n\n"
                "Нажми «🎟 Записаться»."
            ),
            reply_markup=get_main_keyboard(),
        )
        return

    try:
        if is_user_registered(user_id):
            user_data.pop(user_id, None)

            bot.send_message(
                message.chat.id,
                "Ты уже зарегистрирована на мероприятие.",
                reply_markup=get_main_keyboard(),
            )
            return

        save_registration(message)

    except gspread.exceptions.APIError as error:
        print(f"Ошибка Google Sheets: {error}")

        bot.send_message(
            message.chat.id,
            (
                "Не удалось сохранить данные 😔\n\n"
                "Попробуй подтвердить регистрацию ещё раз."
            ),
        )
        return

    user_data.pop(user_id, None)

    bot.send_message(
        message.chat.id,
        (
            "Готово! Регистрация подтверждена 🎉\n\n"
            f"✨ {EVENT_NAME}\n"
            f"📅 {EVENT_DATE}\n"
            f"🕐 {EVENT_TIME}\n\n"
            "Мы пришлём напоминания за 3 дня "
            "и за 1 день до мероприятия."
        ),
        reply_markup=get_main_keyboard(),
    )


@bot.message_handler(
    func=lambda message: message.text == "✏️ Заполнить заново"
)
def restart_registration(
    message: telebot.types.Message,
) -> None:
    user_id = message.from_user.id
    user_data[user_id] = {}

    sent_message = bot.send_message(
        message.chat.id,
        "Хорошо, начнём заново. Напиши имя и фамилию.",
        reply_markup=types.ReplyKeyboardRemove(),
    )

    bot.register_next_step_handler(
        sent_message,
        process_name,
    )


# ============================================================
# ОТМЕНА
# ============================================================

def check_cancel(message: telebot.types.Message) -> bool:
    if message.text == "❌ Отмена":
        cancel_registration(message)
        return True

    return False


@bot.message_handler(
    func=lambda message: message.text == "❌ Отмена"
)
def cancel_registration(
    message: telebot.types.Message,
) -> None:
    user_data.pop(message.from_user.id, None)

    bot.clear_step_handler_by_chat_id(
        chat_id=message.chat.id
    )

    bot.send_message(
        message.chat.id,
        "Регистрация отменена.",
        reply_markup=get_main_keyboard(),
    )


# ============================================================
# НЕИЗВЕСТНЫЕ СООБЩЕНИЯ
# ============================================================

@bot.message_handler(func=lambda message: True)
def unknown_message(
    message: telebot.types.Message,
) -> None:
    bot.send_message(
        message.chat.id,
        "Используй кнопки меню 👇",
        reply_markup=get_main_keyboard(),
    )


# ============================================================
# ЗАПУСК
# ============================================================

if __name__ == "__main__":
    print("Подключение к Google Таблице выполнено")
    print("Бот запущен")

    bot.infinity_polling(
        skip_pending=True,
        timeout=30,
        long_polling_timeout=30,
    )