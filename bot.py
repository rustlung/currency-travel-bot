import telebot
from telebot import types
from dotenv import load_dotenv
import os
import re
from typing import Optional, Dict
from database import Database
from currency_api import get_currency_rate, convert_currency, get_all_supported_currencies

load_dotenv()

# Проверка наличия токена
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not TELEGRAM_BOT_TOKEN:
    print("❌ ОШИБКА: TELEGRAM_BOT_TOKEN не найден в .env файле!")
    print("Создайте файл .env и добавьте: TELEGRAM_BOT_TOKEN=ваш_токен")
    exit(1)

# Инициализация бота и БД
try:
    bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)
    db = Database()
    print("✅ Бот и база данных инициализированы успешно")
except Exception as e:
    print(f"❌ Ошибка при инициализации: {e}")
    exit(1)

# Словарь для временного хранения состояний пользователей при создании путешествия
user_states = {}

# Словарь кодов валют по странам (основные)
COUNTRY_CURRENCIES = {
    'россия': 'RUB', 'russia': 'RUB',
    'сша': 'USD', 'usa': 'USD', 'америка': 'USD',
    'китай': 'CNY', 'china': 'CNY',
    'япония': 'JPY', 'japan': 'JPY',
    'великобритания': 'GBP', 'uk': 'GBP', 'britain': 'GBP',
    'европа': 'EUR', 'europe': 'EUR', 'германия': 'EUR', 'франция': 'EUR',
    'турция': 'TRY', 'turkey': 'TRY',
    'таиланд': 'THB', 'thailand': 'THB',
    'вьетнам': 'VND', 'vietnam': 'VND',
    'индия': 'INR', 'india': 'INR',
    'оаэ': 'AED', 'uae': 'AED', 'дубай': 'AED',
    'египет': 'EGP', 'egypt': 'EGP',
    'канада': 'CAD', 'canada': 'CAD',
    'австралия': 'AUD', 'australia': 'AUD',
    'южная корея': 'KRW', 'korea': 'KRW',
    'сингапур': 'SGD', 'singapore': 'SGD',
    'швейцария': 'CHF', 'switzerland': 'CHF',
    'польша': 'PLN', 'poland': 'PLN',
    'чехия': 'CZK', 'czech': 'CZK',
    'венгрия': 'HUF', 'hungary': 'HUF',
    'грузия': 'GEL', 'georgia': 'GEL',
    'армения': 'AMD', 'armenia': 'AMD',
    'казахстан': 'KZT', 'kazakhstan': 'KZT',
    'узбекистан': 'UZS', 'uzbekistan': 'UZS',
    'азербайджан': 'AZN', 'azerbaijan': 'AZN',
    'беларусь': 'BYN', 'belarus': 'BYN',
    'украина': 'UAH', 'ukraine': 'UAH',
    'мексика': 'MXN', 'mexico': 'MXN',
    'бразилия': 'BRL', 'brazil': 'BRL',
    'аргентина': 'ARS', 'argentina': 'ARS',
    'юар': 'ZAR', 'south africa': 'ZAR',
    'израиль': 'ILS', 'israel': 'ILS',
    'малайзия': 'MYR', 'malaysia': 'MYR',
    'индонезия': 'IDR', 'indonesia': 'IDR',
    'филиппины': 'PHP', 'philippines': 'PHP',
    'новая зеландия': 'NZD', 'new zealand': 'NZD',
    'норвегия': 'NOK', 'norway': 'NOK',
    'швеция': 'SEK', 'sweden': 'SEK',
    'дания': 'DKK', 'denmark': 'DKK',
}


# === ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ===

def get_currency_from_country(country: str) -> Optional[str]:
    """Определяет валюту по названию страны"""
    country_lower = country.lower().strip()
    return COUNTRY_CURRENCIES.get(country_lower)


def format_number(num: float) -> str:
    """Форматирует число с разделителями тысяч"""
    return "{:,.2f}".format(num).replace(',', ' ')


def create_main_menu() -> types.InlineKeyboardMarkup:
    """Создает главное меню с inline-кнопками"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🌍 Создать путешествие", callback_data="menu_newtrip"),
        types.InlineKeyboardButton("✈️ Мои путешествия", callback_data="menu_mytrips"),
        types.InlineKeyboardButton("💰 Баланс", callback_data="menu_balance"),
        types.InlineKeyboardButton("📊 История расходов", callback_data="menu_history"),
        types.InlineKeyboardButton("💱 Изменить курс", callback_data="menu_setrate"),
    )
    return markup


def create_yes_no_keyboard(expense_data: str) -> types.InlineKeyboardMarkup:
    """Создает клавиатуру Да/Нет для подтверждения расхода"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✅ Да", callback_data=f"expense_yes_{expense_data}"),
        types.InlineKeyboardButton("❌ Нет", callback_data="expense_no")
    )
    return markup


def create_rate_confirmation_keyboard(rate: float) -> types.InlineKeyboardMarkup:
    """Создает клавиатуру для подтверждения курса"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✅ Подходит", callback_data=f"rate_accept_{rate}"),
        types.InlineKeyboardButton("✏️ Ввести свой", callback_data="rate_custom")
    )
    return markup


# === КОМАНДЫ И ОБРАБОТЧИКИ START/HELP ===

@bot.message_handler(commands=['start'])
def start_command(message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    
    # Сохраняем пользователя в БД
    db.add_user(user_id, username, first_name)
    
    welcome_text = f"👋 Привет, {first_name}!\n\n" \
                   f"Я — твой личный помощник для управления финансами в путешествиях! 🌍\n\n" \
                   f"🎒 Создай путешествие, укажи начальную сумму, и я буду помогать " \
                   f"отслеживать твои расходы в разных валютах.\n\n" \
                   f"💡 Просто отправь мне число — я пойму его как расход в валюте страны пребывания!\n\n" \
                   f"Выбери действие из меню ниже:"
    
    bot.send_message(message.chat.id, welcome_text, reply_markup=create_main_menu())


@bot.message_handler(commands=['help'])
def help_command(message):
    """Обработчик команды /help"""
    help_text = "📖 <b>Как пользоваться ботом:</b>\n\n" \
                "1️⃣ <b>Создание путешествия:</b>\n" \
                "   • Нажми '🌍 Создать путешествие' или /newtrip\n" \
                "   • Укажи страну отправления и назначения\n" \
                "   • Подтверди или измени курс обмена\n" \
                "   • Введи начальную сумму в домашней валюте\n\n" \
                "2️⃣ <b>Учёт расходов:</b>\n" \
                "   • Просто отправь число (например, 100)\n" \
                "   • Бот покажет конвертацию и спросит подтверждение\n" \
                "   • Расход запишется и вычтется из баланса\n\n" \
                "3️⃣ <b>Просмотр информации:</b>\n" \
                "   • '💰 Баланс' — текущий баланс активного путешествия\n" \
                "   • '📊 История' — все твои расходы\n" \
                "   • '✈️ Мои путешествия' — переключение между путешествиями\n\n" \
                "4️⃣ <b>Изменение курса:</b>\n" \
                "   • '💱 Изменить курс' или /setrate\n" \
                "   • Введи новый курс обмена\n\n" \
                "💡 <b>Команды:</b>\n" \
                "/start — главное меню\n" \
                "/newtrip — создать путешествие\n" \
                "/balance — показать баланс\n" \
                "/history — история расходов\n" \
                "/switch — переключить путешествие\n" \
                "/setrate — изменить курс\n" \
                "/help — эта справка"
    
    bot.send_message(message.chat.id, help_text, parse_mode='HTML', reply_markup=create_main_menu())


# === СОЗДАНИЕ ПУТЕШЕСТВИЯ ===

@bot.message_handler(commands=['newtrip'])
def newtrip_command(message):
    """Обработчик команды /newtrip"""
    start_trip_creation(message.chat.id, message.from_user.id)


def start_trip_creation(chat_id: int, user_id: int):
    """Начинает процесс создания нового путешествия"""
    user_states[user_id] = {'step': 'from_country'}
    msg = bot.send_message(
        chat_id,
        "🌍 Создание нового путешествия\n\n"
        "Из какой страны ты отправляешься?\n"
        "(Например: Россия, США, Китай)"
    )


@bot.callback_query_handler(func=lambda call: call.data == "menu_newtrip")
def callback_newtrip(call):
    """Обработчик кнопки создания путешествия из меню"""
    start_trip_creation(call.message.chat.id, call.from_user.id)
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("rate_accept_"))
def callback_rate_accept(call):
    """Обработчик принятия предложенного курса"""
    user_id = call.from_user.id
    
    if user_id not in user_states:
        bot.answer_callback_query(call.id, "❌ Сессия истекла. Начни заново с /newtrip")
        return
    
    rate = float(call.data.split('_')[2])
    user_states[user_id]['exchange_rate'] = rate
    user_states[user_id]['step'] = 'initial_amount'
    
    from_curr = user_states[user_id]['from_currency']
    
    bot.edit_message_text(
        f"✅ Курс принят: {rate}\n\n"
        f"💵 Теперь введи начальную сумму в {from_curr}, которую берёшь с собой:\n"
        f"(Например: 50000)",
        call.message.chat.id,
        call.message.message_id
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "rate_custom")
def callback_rate_custom(call):
    """Обработчик ручного ввода курса"""
    user_id = call.from_user.id
    
    if user_id not in user_states:
        bot.answer_callback_query(call.id, "❌ Сессия истекла. Начни заново с /newtrip")
        return
    
    user_states[user_id]['step'] = 'custom_rate'
    
    from_curr = user_states[user_id]['from_currency']
    to_curr = user_states[user_id]['to_currency']
    
    bot.edit_message_text(
        f"✏️ Введи свой курс обмена\n\n"
        f"Сколько {to_curr} получишь за 1 {from_curr}?\n"
        f"(Например: 0.012)",
        call.message.chat.id,
        call.message.message_id
    )
    bot.answer_callback_query(call.id)


# === МОИ ПУТЕШЕСТВИЯ ===

@bot.message_handler(commands=['switch'])
def switch_command(message):
    """Обработчик команды /switch"""
    show_user_trips(message.chat.id, message.from_user.id)


def show_user_trips(chat_id: int, user_id: int):
    """Показывает список путешествий пользователя"""
    trips = db.get_user_trips(user_id)
    
    if not trips:
        bot.send_message(
            chat_id,
            "У тебя пока нет путешествий 😔\n\n"
            "Создай новое, нажав '🌍 Создать путешествие'",
            reply_markup=create_main_menu()
        )
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for trip in trips:
        active_emoji = "🟢" if trip['is_active'] else "⚪"
        button_text = f"{active_emoji} {trip['name']} ({trip['from_currency']} → {trip['to_currency']})"
        markup.add(types.InlineKeyboardButton(button_text, callback_data=f"switch_{trip['id']}"))
    
    markup.add(types.InlineKeyboardButton("🔙 Главное меню", callback_data="menu_main"))
    
    bot.send_message(
        chat_id,
        "✈️ <b>Твои путешествия:</b>\n\n"
        "🟢 — активное\n"
        "⚪ — неактивное\n\n"
        "Выбери путешествие для переключения:",
        parse_mode='HTML',
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data == "menu_mytrips")
def callback_mytrips(call):
    """Обработчик кнопки 'Мои путешествия'"""
    show_user_trips(call.message.chat.id, call.from_user.id)
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("switch_"))
def callback_switch_trip(call):
    """Обработчик переключения путешествия"""
    user_id = call.from_user.id
    trip_id = int(call.data.split('_')[1])
    
    if db.set_active_trip(user_id, trip_id):
        trip = db.get_trip(trip_id)
        bot.edit_message_text(
            f"✅ Переключено на путешествие:\n"
            f"<b>{trip['name']}</b>\n\n"
            f"💰 Текущий баланс:\n"
            f"{format_number(trip['current_balance_foreign'])} {trip['to_currency']} = "
            f"{format_number(trip['current_balance_home'])} {trip['from_currency']}",
            call.message.chat.id,
            call.message.message_id,
            parse_mode='HTML',
            reply_markup=create_main_menu()
        )
    else:
        bot.answer_callback_query(call.id, "❌ Не удалось переключить путешествие")


# === БАЛАНС ===

@bot.message_handler(commands=['balance'])
def balance_command(message):
    """Обработчик команды /balance"""
    show_balance(message.chat.id, message.from_user.id)


def show_balance(chat_id: int, user_id: int):
    """Показывает баланс активного путешествия"""
    trip = db.get_active_trip(user_id)
    
    if not trip:
        bot.send_message(
            chat_id,
            "❌ У тебя нет активного путешествия\n\n"
            "Создай новое или переключись на существующее",
            reply_markup=create_main_menu()
        )
        return
    
    total_expenses = db.get_trip_total_expenses(trip['id'])
    
    balance_text = f"💰 <b>Баланс путешествия</b>\n" \
                   f"<b>{trip['name']}</b>\n\n" \
                   f"🏠 Домашняя валюта: {trip['from_currency']}\n" \
                   f"🌍 Валюта пребывания: {trip['to_currency']}\n" \
                   f"💱 Курс: 1 {trip['from_currency']} = {trip['exchange_rate']} {trip['to_currency']}\n\n" \
                   f"💵 <b>Начальная сумма:</b>\n" \
                   f"{format_number(trip['initial_amount_home'])} {trip['from_currency']} = " \
                   f"{format_number(trip['initial_amount_foreign'])} {trip['to_currency']}\n\n" \
                   f"📊 <b>Потрачено:</b>\n" \
                   f"{format_number(total_expenses[0])} {trip['to_currency']} = " \
                   f"{format_number(total_expenses[1])} {trip['from_currency']}\n\n" \
                   f"💰 <b>Остаток:</b>\n" \
                   f"<b>{format_number(trip['current_balance_foreign'])} {trip['to_currency']}</b> = " \
                   f"<b>{format_number(trip['current_balance_home'])} {trip['from_currency']}</b>"
    
    bot.send_message(chat_id, balance_text, parse_mode='HTML', reply_markup=create_main_menu())


@bot.callback_query_handler(func=lambda call: call.data == "menu_balance")
def callback_balance(call):
    """Обработчик кнопки 'Баланс'"""
    show_balance(call.message.chat.id, call.from_user.id)
    bot.answer_callback_query(call.id)


# === ИСТОРИЯ РАСХОДОВ ===

@bot.message_handler(commands=['history'])
def history_command(message):
    """Обработчик команды /history"""
    show_history(message.chat.id, message.from_user.id)


def show_history(chat_id: int, user_id: int):
    """Показывает историю расходов активного путешествия"""
    trip = db.get_active_trip(user_id)
    
    if not trip:
        bot.send_message(
            chat_id,
            "❌ У тебя нет активного путешествия",
            reply_markup=create_main_menu()
        )
        return
    
    expenses = db.get_trip_expenses(trip['id'], limit=20)
    
    if not expenses:
        bot.send_message(
            chat_id,
            f"📊 <b>История расходов</b>\n"
            f"<b>{trip['name']}</b>\n\n"
            f"Пока нет расходов 🎉",
            parse_mode='HTML',
            reply_markup=create_main_menu()
        )
        return
    
    history_text = f"📊 <b>История расходов</b>\n" \
                   f"<b>{trip['name']}</b>\n\n" \
                   f"Последние {len(expenses)} расходов:\n\n"
    
    for i, exp in enumerate(expenses, 1):
        created_at = exp['created_at'].split('.')[0] if '.' in exp['created_at'] else exp['created_at']
        history_text += f"{i}. <code>{created_at}</code>\n" \
                       f"   {format_number(exp['amount_foreign'])} {trip['to_currency']} = " \
                       f"{format_number(exp['amount_home'])} {trip['from_currency']}\n\n"
    
    total_expenses = db.get_trip_total_expenses(trip['id'])
    history_text += f"💸 <b>Всего потрачено:</b>\n" \
                    f"{format_number(total_expenses[0])} {trip['to_currency']} = " \
                    f"{format_number(total_expenses[1])} {trip['from_currency']}"
    
    bot.send_message(chat_id, history_text, parse_mode='HTML', reply_markup=create_main_menu())


@bot.callback_query_handler(func=lambda call: call.data == "menu_history")
def callback_history(call):
    """Обработчик кнопки 'История расходов'"""
    show_history(call.message.chat.id, call.from_user.id)
    bot.answer_callback_query(call.id)


# === ИЗМЕНЕНИЕ КУРСА ===

@bot.message_handler(commands=['setrate'])
def setrate_command(message):
    """Обработчик команды /setrate"""
    start_rate_change(message.chat.id, message.from_user.id)


def start_rate_change(chat_id: int, user_id: int):
    """Начинает процесс изменения курса"""
    trip = db.get_active_trip(user_id)
    
    if not trip:
        bot.send_message(
            chat_id,
            "❌ У тебя нет активного путешествия",
            reply_markup=create_main_menu()
        )
        return
    
    user_states[user_id] = {'step': 'change_rate', 'trip_id': trip['id']}
    
    bot.send_message(
        chat_id,
        f"💱 <b>Изменение курса обмена</b>\n\n"
        f"Путешествие: <b>{trip['name']}</b>\n"
        f"Текущий курс: 1 {trip['from_currency']} = {trip['exchange_rate']} {trip['to_currency']}\n\n"
        f"Введи новый курс обмена:\n"
        f"(Сколько {trip['to_currency']} за 1 {trip['from_currency']})",
        parse_mode='HTML'
    )


@bot.callback_query_handler(func=lambda call: call.data == "menu_setrate")
def callback_setrate(call):
    """Обработчик кнопки 'Изменить курс'"""
    start_rate_change(call.message.chat.id, call.from_user.id)
    bot.answer_callback_query(call.id)


# === ОБРАБОТКА РАСХОДОВ ===

@bot.callback_query_handler(func=lambda call: call.data.startswith("expense_yes_"))
def callback_expense_yes(call):
    """Обработчик подтверждения расхода"""
    user_id = call.from_user.id
    
    # Извлекаем данные: amount_foreign|amount_home
    expense_data = call.data.replace("expense_yes_", "")
    parts = expense_data.split('|')
    
    if len(parts) != 2:
        bot.answer_callback_query(call.id, "❌ Ошибка данных")
        return
    
    amount_foreign = float(parts[0])
    amount_home = float(parts[1])
    
    trip = db.get_active_trip(user_id)
    
    if not trip:
        bot.answer_callback_query(call.id, "❌ Нет активного путешествия")
        return
    
    # Проверяем, что баланс достаточен
    if trip['current_balance_foreign'] < amount_foreign:
        bot.edit_message_text(
            f"❌ Недостаточно средств!\n\n"
            f"Твой баланс: {format_number(trip['current_balance_foreign'])} {trip['to_currency']}\n"
            f"Попытка списать: {format_number(amount_foreign)} {trip['to_currency']}",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=create_main_menu()
        )
        bot.answer_callback_query(call.id)
        return
    
    # Добавляем расход
    db.add_expense(trip['id'], amount_foreign, amount_home)
    
    # Обновляем баланс
    new_balance_foreign = trip['current_balance_foreign'] - amount_foreign
    new_balance_home = trip['current_balance_home'] - amount_home
    db.update_trip_balance(trip['id'], new_balance_home, new_balance_foreign)
    
    bot.edit_message_text(
        f"✅ Расход учтён!\n\n"
        f"💸 Потрачено:\n"
        f"{format_number(amount_foreign)} {trip['to_currency']} = "
        f"{format_number(amount_home)} {trip['from_currency']}\n\n"
        f"💰 Остаток:\n"
        f"<b>{format_number(new_balance_foreign)} {trip['to_currency']}</b> = "
        f"<b>{format_number(new_balance_home)} {trip['from_currency']}</b>",
        call.message.chat.id,
        call.message.message_id,
        parse_mode='HTML',
        reply_markup=create_main_menu()
    )
    bot.answer_callback_query(call.id, "✅ Расход добавлен")


@bot.callback_query_handler(func=lambda call: call.data == "expense_no")
def callback_expense_no(call):
    """Обработчик отмены расхода"""
    bot.edit_message_text(
        "❌ Расход отменён",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=create_main_menu()
    )
    bot.answer_callback_query(call.id, "Отменено")


@bot.callback_query_handler(func=lambda call: call.data == "menu_main")
def callback_main_menu(call):
    """Обработчик кнопки 'Главное меню'"""
    bot.edit_message_text(
        "🏠 Главное меню\n\nВыбери действие:",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=create_main_menu()
    )
    bot.answer_callback_query(call.id)


# === ОБРАБОТКА ТЕКСТОВЫХ СООБЩЕНИЙ ===

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    """Обработчик всех текстовых сообщений"""
    user_id = message.from_user.id
    text = message.text.strip()
    
    # Проверяем, находится ли пользователь в процессе создания путешествия или изменения курса
    if user_id in user_states:
        state = user_states[user_id]
        
        if state['step'] == 'from_country':
            # Получаем валюту страны отправления
            from_currency = get_currency_from_country(text)
            
            if not from_currency:
                bot.send_message(
                    message.chat.id,
                    f"❌ Не могу определить валюту для страны '{text}'\n\n"
                    f"Попробуй написать по-другому или введи код валюты напрямую (например, RUB, USD, EUR)"
                )
                return
            
            user_states[user_id]['from_country'] = text
            user_states[user_id]['from_currency'] = from_currency
            user_states[user_id]['step'] = 'to_country'
            
            bot.send_message(
                message.chat.id,
                f"✅ Страна отправления: {text} ({from_currency})\n\n"
                f"Куда направляешься?\n"
                f"(Например: Китай, Турция, Таиланд)"
            )
        
        elif state['step'] == 'to_country':
            # Получаем валюту страны назначения
            to_currency = get_currency_from_country(text)
            
            if not to_currency:
                bot.send_message(
                    message.chat.id,
                    f"❌ Не могу определить валюту для страны '{text}'\n\n"
                    f"Попробуй написать по-другому или введи код валюты напрямую"
                )
                return
            
            from_currency = user_states[user_id]['from_currency']
            
            if from_currency == to_currency:
                bot.send_message(
                    message.chat.id,
                    f"❌ Валюта отправления и назначения совпадают ({from_currency})\n\n"
                    f"Выбери другую страну"
                )
                return
            
            user_states[user_id]['to_country'] = text
            user_states[user_id]['to_currency'] = to_currency
            
            # Запрашиваем курс через API
            bot.send_message(message.chat.id, "⏳ Получаю текущий курс обмена...")
            
            try:
                result = convert_currency(1, from_currency, to_currency)
                print(f"📡 API ответ для {from_currency}->{to_currency}: {result}")
                
                if result.get('success'):
                    # Проверяем разные варианты структуры ответа
                    rate = None
                    
                    # Вариант 1: info.rate (для некоторых API)
                    if 'info' in result and 'rate' in result['info']:
                        rate = result['info']['rate']
                    # Вариант 2: info.quote (для currencylayer)
                    elif 'info' in result and 'quote' in result['info']:
                        rate = result['info']['quote']
                    # Вариант 3: result (прямое значение)
                    elif 'result' in result:
                        rate = result['result']
                    
                    print(f"💱 Извлечённый курс: {rate}")
                    
                    if rate and rate > 0:
                        user_states[user_id]['api_rate'] = rate
                        
                        bot.send_message(
                            message.chat.id,
                            f"✅ Страна назначения: {text} ({to_currency})\n\n"
                            f"💱 Текущий курс обмена:\n"
                            f"1 {from_currency} = {rate} {to_currency}\n\n"
                            f"Этот курс тебя устраивает?",
                            reply_markup=create_rate_confirmation_keyboard(rate)
                        )
                    else:
                        raise Exception("Получен нулевой курс или курс не найден в ответе")
                else:
                    error_info = result.get('error', {})
                    error_msg = error_info.get('info', error_info.get('type', 'Unknown error'))
                    raise Exception(f"{error_msg}")
                    
            except Exception as e:
                print(f"❌ Ошибка получения курса: {e}")
                bot.send_message(
                    message.chat.id,
                    f"⚠️ Не удалось получить курс из API: {str(e)}\n\n"
                    f"Введи курс обмена вручную:\n"
                    f"Сколько {to_currency} за 1 {from_currency}?"
                )
                user_states[user_id]['step'] = 'custom_rate'
        
        elif state['step'] == 'custom_rate':
            # Пользователь вводит свой курс
            try:
                custom_rate = float(text.replace(',', '.'))
                
                if custom_rate <= 0:
                    bot.send_message(message.chat.id, "❌ Курс должен быть положительным числом")
                    return
                
                user_states[user_id]['exchange_rate'] = custom_rate
                user_states[user_id]['step'] = 'initial_amount'
                
                from_curr = user_states[user_id]['from_currency']
                
                bot.send_message(
                    message.chat.id,
                    f"✅ Курс установлен: {custom_rate}\n\n"
                    f"💵 Теперь введи начальную сумму в {from_curr}, которую берёшь с собой:\n"
                    f"(Например: 50000)"
                )
            except ValueError:
                bot.send_message(message.chat.id, "❌ Пожалуйста, введи число (например: 0.012)")
        
        elif state['step'] == 'initial_amount':
            # Пользователь вводит начальную сумму
            try:
                initial_amount = float(text.replace(',', '.').replace(' ', ''))
                
                if initial_amount <= 0:
                    bot.send_message(message.chat.id, "❌ Сумма должна быть положительной")
                    return
                
                # Конвертируем начальную сумму в валюту назначения
                from_curr = user_states[user_id]['from_currency']
                to_curr = user_states[user_id]['to_currency']
                rate = user_states[user_id]['exchange_rate']
                
                converted_amount = initial_amount * rate
                
                # Создаём название путешествия
                trip_name = f"{user_states[user_id]['from_country']} → {user_states[user_id]['to_country']}"
                
                # Сохраняем путешествие в БД
                trip_id = db.create_trip(
                    user_id=user_id,
                    name=trip_name,
                    from_country=user_states[user_id]['from_country'],
                    to_country=user_states[user_id]['to_country'],
                    from_currency=from_curr,
                    to_currency=to_curr,
                    exchange_rate=rate,
                    initial_amount_home=initial_amount,
                    initial_amount_foreign=converted_amount
                )
                
                # Очищаем состояние
                del user_states[user_id]
                
                bot.send_message(
                    message.chat.id,
                    f"🎉 <b>Путешествие создано!</b>\n\n"
                    f"📍 {trip_name}\n"
                    f"💱 Курс: 1 {from_curr} = {rate} {to_curr}\n\n"
                    f"💵 <b>Начальный баланс:</b>\n"
                    f"{format_number(initial_amount)} {from_curr} = "
                    f"{format_number(converted_amount)} {to_curr}\n\n"
                    f"💡 Теперь просто отправляй мне числа — я буду считать их расходами в {to_curr}!",
                    parse_mode='HTML',
                    reply_markup=create_main_menu()
                )
            except ValueError:
                bot.send_message(message.chat.id, "❌ Пожалуйста, введи число (например: 50000)")
        
        elif state['step'] == 'change_rate':
            # Пользователь меняет курс
            try:
                new_rate = float(text.replace(',', '.'))
                
                if new_rate <= 0:
                    bot.send_message(message.chat.id, "❌ Курс должен быть положительным числом")
                    return
                
                trip_id = state['trip_id']
                db.update_exchange_rate(trip_id, new_rate)
                
                trip = db.get_trip(trip_id)
                
                # Очищаем состояние
                del user_states[user_id]
                
                bot.send_message(
                    message.chat.id,
                    f"✅ <b>Курс обновлён!</b>\n\n"
                    f"Путешествие: <b>{trip['name']}</b>\n"
                    f"Новый курс: 1 {trip['from_currency']} = {new_rate} {trip['to_currency']}\n\n"
                    f"⚠️ Важно: баланс не пересчитывается автоматически. "
                    f"Новый курс будет использоваться для будущих операций.",
                    parse_mode='HTML',
                    reply_markup=create_main_menu()
                )
            except ValueError:
                bot.send_message(message.chat.id, "❌ Пожалуйста, введи число (например: 0.012)")
    
    else:
        # Проверяем, является ли сообщение числом (расход)
        try:
            amount = float(text.replace(',', '.').replace(' ', ''))
            
            if amount <= 0:
                bot.send_message(message.chat.id, "❌ Сумма должна быть положительной")
                return
            
            trip = db.get_active_trip(user_id)
            
            if not trip:
                bot.send_message(
                    message.chat.id,
                    "❌ У тебя нет активного путешествия\n\n"
                    "Создай новое, нажав '🌍 Создать путешествие'",
                    reply_markup=create_main_menu()
                )
                return
            
            # Конвертируем сумму в домашнюю валюту
            amount_home = amount / trip['exchange_rate']
            
            expense_data = f"{amount}|{amount_home}"
            
            bot.send_message(
                message.chat.id,
                f"💸 <b>Новый расход</b>\n\n"
                f"{format_number(amount)} {trip['to_currency']} = "
                f"{format_number(amount_home)} {trip['from_currency']}\n\n"
                f"Учесть как расход?",
                parse_mode='HTML',
                reply_markup=create_yes_no_keyboard(expense_data)
            )
        
        except ValueError:
            # Если не число, показываем справку
            bot.send_message(
                message.chat.id,
                "❓ Я не понял команду\n\n"
                "Отправь мне число для записи расхода или выбери действие из меню",
                reply_markup=create_main_menu()
            )


# === ЗАПУСК БОТА ===

if __name__ == "__main__":
    print("🤖 Бот запускается...")
    print(f"📝 Токен начинается с: {TELEGRAM_BOT_TOKEN[:10]}..." if len(TELEGRAM_BOT_TOKEN) > 10 else "⚠️ Токен слишком короткий")
    
    try:
        print("🔄 Начинаю polling...")
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()

