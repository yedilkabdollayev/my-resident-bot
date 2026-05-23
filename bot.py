import telebot
from telebot import types
import json
import os
import datetime
from admin1 import register_admin_handlers 

# загрузка настроек токена и айдишников из файла json
with open('poroli.json', 'r', encoding='utf-8') as f:
    config = json.load(f) # Превращаем текстовый JSON-файл в удобный словарь Python
# Извлекаем настройки через .get
TOKEN = config.get("token")
ADMINS = config.get("admins", [])
GUARDS = config.get("guards", []) 
bot = telebot.TeleBot(TOKEN) # Инициализируем бота

# временная память
user_data = {} 


# родительский базовый класс для обычного пешеходного пропуска
class BasePass:
    def __init__(self, apt, guest_name):
        self.apt = apt
        self.guest_name = guest_name
        self.date_str = datetime.date.today().strftime("%Y-%m-%d")
        self.pass_type = "Пешеходный"

    # переводим данные пропуска в словарь чтобы сохранить в json файл
    def to_dict(self):
        return {
            "apt": self.apt,
            "guest_name": self.guest_name,
            "date_str": self.date_str,
            "pass_type": self.pass_type
        }

    # собираем красивую строку с инфо для вывода охраннику
    def get_details(self):
        return f"🚶‍♂️ {self.pass_type} | Кв. {self.apt} | Гость: {self.guest_name}"


# дочерний класс автомобильного пропуска который наследует базовый класс
class VehiclePass(BasePass): 
    def __init__(self, apt, guest_name, car_brand, car_number):
        # super вызывает конструктор родителя чтобы не дублировать код
        super().__init__(apt, guest_name) 
        self.car_brand = car_brand
        self.car_number = car_number
        self.pass_type = "Автомобильный"

    # добавляем данные машины к словарю родительского класса
    def to_dict(self):
        data = super().to_dict()
        data.update({
            "car_brand": self.car_brand,
            "car_number": self.car_number
        })
        return data

    # переопределяем метод родителя чтобы выводить еще и госномер с маркой
    def get_details(self):
        return f"🚗 {self.pass_type} | Кв. {self.apt} | Гость: {self.guest_name} | Машина: {self.car_brand} ({self.car_number})"


# функция записи нового пользователя в текстовый файл базы жителей
def register_user(user_id):
    user_id = str(user_id)
    if not os.path.exists('users.txt'):
        open('users.txt', 'w').close()
    with open('users.txt', 'r+') as f:
        users = f.read().splitlines()
        if user_id not in users:
            f.write(user_id + '\n')

# обработка команд старт и главная для вывода основного меню
@bot.message_handler(commands=['start', 'main'])
def start_command(message):
    register_user(message.chat.id)
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("Экстра вызов", "Поломки", "Часто задаваемые вопросы")
    markup.add("🏢 О нашем ЖК", "💬 Чат жителей") 
    
    # проверяем через if роли пользователя чтобы показать скрытые кнопки
    if message.chat.id in ADMINS:
        markup.add("🔐 Admin панель")
    if message.chat.id in GUARDS:
        markup.add("🛡 Панель охраны")
        
    bot.send_message(message.chat.id, "🏢 <b>Добро пожаловать в систему ЖК!</b>\nВыберите нужный раздел в меню ниже:", reply_markup=markup, parse_mode='HTML')

# блок панели охраны. func=lambda проверяет текст сообщения, если он совпадает с кнопкой, то запускает функцию
@bot.message_handler(func=lambda m: m.text == "🛡 Панель охраны")
def guard_panel(message):
    if message.chat.id in GUARDS:
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("📋 Пропуски на сегодня", "⬅️ Назад")
        bot.send_message(message.chat.id, "👮‍♂️ <b>РЕЖИМ ОХРАНЫ</b>\nДобро пожаловать на пост управления пропусками.", reply_markup=markup, parse_mode='HTML')

# показ списка сегодняшних гостей для охраны
@bot.message_handler(func=lambda m: m.text == "📋 Пропуски на сегодня")
def show_today_passes(message):
    if message.chat.id not in GUARDS:
        return
        
    if not os.path.exists('passes.json'):
        bot.send_message(message.chat.id, "📭 На сегодня пропусков ещё не заказывали.")
        return
        
    with open('passes.json', 'r', encoding='utf-8') as f:
        all_passes = json.load(f)
        
    today = datetime.date.today().strftime("%Y-%m-%d")
    today_passes_text = f"📋 <b>СПИСОК ПРОПУСКОВ НА СЕГОДНЯ ({today}):</b>\n\n"
    count = 0
    
    # перебираем все пропуски и через if фильтруем только на сегодняшнюю дату
    for p in all_passes:
        if p.get("date_str") == today:
            count += 1
            # восстанавливаем объекты классов на основе типа пропуска в базе
            if p.get("pass_type") == "Автомобильный":
                pass_obj = VehiclePass(p['apt'], p['guest_name'], p['car_brand'], p['car_number'])
            else:
                pass_obj = BasePass(p['apt'], p['guest_name'])
                
            today_passes_text += f"{count}. {pass_obj.get_details()}\n"
            
    if count == 0:
        bot.send_message(message.chat.id, "📭 На сегодня актуальных пропусков нет.")
    else:
        bot.send_message(message.chat.id, today_passes_text, parse_mode='HTML')

# меню информации о жилом комплексе с инлайн кнопками
@bot.message_handler(func=lambda m: m.text == "🏢 О нашем ЖК")
def about_jk_menu(message):
    text = "🏢 <b>ИНФОРМАЦИЯ О НАШЕМ ЖК</b>\n\nВыберите нужный подраздел:"
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("📋 Правила дома и тишины", callback_data="jk_rules"))
    markup.add(types.InlineKeyboardButton("📞 Контакты и ОСИ", callback_data="jk_contacts"))
    markup.add(types.InlineKeyboardButton("🚗 Заказать гостевой пропуск", callback_data="jk_pass"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='HTML')

# обработчик кликов по инлайн кнопкам раздела о жк
@bot.callback_query_handler(func=lambda call: call.data in ["jk_rules", "jk_contacts", "jk_pass"])
def jk_sections_callback(call):
    bot.answer_callback_query(call.id)
    
    if call.data == "jk_rules":
        text = (
            "📋 <b>ПРАВИЛА НАШЕГО ДОМА:</b>\n\n"
            "🔊 <b>Режим тишины:</b> Ремонтные работы разрешены в будни с 09:00 до 18:00, в субботу с 10:00 до 17:00. В воскресенье шуметь нельзя.\n"
            "🤫 <b>Тихий час:</b> Каждый день с 13:00 до 15:00."
        )
        bot.send_message(call.message.chat.id, text, parse_mode='HTML')
    elif call.data == "jk_contacts":
        text = "📞 <b>КОНТАКТЫ:</b>\n\n👤 Председатель ОСИ: +77771112233\n🧾 Бухгалтерия: +77774445566"
        bot.send_message(call.message.chat.id, text, parse_mode='HTML')
    elif call.data == "jk_pass":
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("⬅️ Назад")
        msg = bot.send_message(call.message.chat.id, "🚪 <b>Шаг 1:</b> Введите номер вашей квартиры:", reply_markup=markup, parse_mode='HTML')
        # register_next_step_handler включает пошаговый опрос и передает ответ в следующую функцию
        bot.register_next_step_handler(msg, process_pass_apt)

# шаг 1: ловим номер квартиры и запрашиваем имя гостя
def process_pass_apt(message):
    if message.text == "⬅️ Назад":
        start_command(message)
        return
    user_data[message.chat.id] = {"apt": message.text}
    msg = bot.send_message(message.chat.id, "👤 <b>Шаг 2:</b> Введите Имя и Фамилию гостя:", parse_mode='HTML')
    bot.register_next_step_handler(msg, process_pass_name)

# шаг 2: ловим имя гостя и спрашиваем через инлайн кнопки про машину
def process_pass_name(message):
    if message.text == "⬅️ Назад":
        start_command(message)
        return
    user_data[message.chat.id]["guest_name"] = message.text
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Да, на машине 🚗", callback_data="car_yes"),
               types.InlineKeyboardButton("Нет, пешком 🚶‍♂️", callback_data="car_no"))
    bot.send_message(message.chat.id, "❓ <b>Шаг 3:</b> Гость будет на машине?", reply_markup=markup, parse_mode='HTML')

# шаг 3: обработка выбора пользователя (пешком или на авто) через if-else
@bot.callback_query_handler(func=lambda call: call.data in ["car_yes", "car_no"])
def process_car_choice(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id
    
    if chat_id not in user_data:
        bot.send_message(chat_id, "Ошибка сессии. Начните заново.")
        return

    # если пешком, то создаем базовый объект и сразу сохраняем
    if call.data == "car_no":
        new_pass = BasePass(user_data[chat_id]['apt'], user_data[chat_id]['guest_name'])
        save_pass_to_file(new_pass.to_dict())
        
        bot.send_message(chat_id, "✅ <b>Пешеходный пропуск успешно добавлен в базу охраны!</b>", parse_mode='HTML')
        del user_data[chat_id]
        
    # если на машине, запрашиваем данные гос номера и марки
    elif call.data == "car_yes":
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("⬅️ Назад")
        msg = bot.send_message(chat_id, "✍️ Введите <b>марку и гос. номер</b> машины (например: <i>Toyota Camry 777AAA01</i>):", reply_markup=markup, parse_mode='HTML')
        bot.register_next_step_handler(msg, process_pass_car_info)

# шаг 4: сохранение автомобильного пропуска через дочерний класс
def process_pass_car_info(message):
    chat_id = message.chat.id
    if message.text == "⬅️ Назад":
        start_command(message)
        return
        
    if chat_id not in user_data:
        return
        
    car_details = message.text
    # используем наследование: передаем данные в дочерний класс VehiclePass
    new_pass = VehiclePass(user_data[chat_id]['apt'], user_data[chat_id]['guest_name'], "Авто", car_details)
    save_pass_to_file(new_pass.to_dict())
    
    bot.send_message(chat_id, "✅ <b>Автомобильный пропуск успешно внесен в базу охраны!</b>", parse_mode='HTML')
    del user_data[chat_id]
    start_command(message)

# функция добавления данных пропуска в файл сохранения passes.json
def save_pass_to_file(pass_dict):
    if os.path.exists('passes.json'):
        with open('passes.json', 'r', encoding='utf-8') as f: data = json.load(f)
    else: data = []
    data.append(pass_dict)
    with open('passes.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

# блок для выдачи ссылки на чат общения жителей ЖК
@bot.message_handler(func=lambda m: m.text == "💬 Чат жителей")
def resident_chat_link(message):
    text = (
        "💬 <b>ОБЩИЙ ЧАТ ЖИТЕЛЕЙ НАШЕГО ЖК</b>\n\n"
        "Добро пожаловать в соседское сообщество! Здесь вы можете:\n"
        "• Обсуждать новости дома и двора 🏡\n"
        "• Просить о помощи или делиться контактами мастеров 👨‍🔧\n\n"
        "⚠️ <b>Правила чата:</b> Будьте вежливы, не спамьте рекламой и уважайте своих соседей."
    )
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔗 Войти в чат соседей", url="https://t.me/+QkRsLpJ-GfFmZjRi"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='HTML')

# вывод номеров телефонов аварийных и экстренных служб дома
@bot.message_handler(func=lambda m: m.text == "Экстра вызов")
def extra_call(message):
    text = (
        "🆘 <b>ЭКСТРЕННЫЕ СЛУЖБЫ ЖК:</b>\n\n"
        "👨‍🔧 <b>Дежурный Сантехник:</b> <code>+7 (707) 777-09-08</code>\n"
        "⚡ <b>Дежурный Электрик:</b> <code>+7 (707) 123-45-67</code>\n"
        "🛡 <b>Пост охраны (круглосуточно):</b> <code>+7 (707) 999-88-77</code>\n"
        "🛗 <b>Лифтовая служба:</b> <code>+7 (707) 555-44-33</code>\n\n"
        "<i>Нажмите на номер телефона, чтобы скопировать его автоматически.</i>"
    )
    bot.send_message(message.chat.id, text, parse_mode='HTML')

# раздел часто задаваемых вопросов (FAQ)
@bot.message_handler(func=lambda m: m.text == "Часто задаваемые вопросы")
def faq(message):
    text = (
        "❓ <b>ЧАСТО ЗАДАВАЕМЫЕ ВОПРОСЫ (FAQ):</b>\n\n"
        "<b>1️⃣ Как оплатить коммунальные услуги?</b>\n"
        "Оплата производится через приложение Kaspi.kz в разделе 'Платежи' -> 'ЖКХ' -> Поиск по названию нашего ОСИ.\n\n"
        "<b>2️⃣ Что делать, если что-то сломалось в подъезде?</b>\n"
        "Перейдите в главное меню, нажмите кнопку 'Поломки', отправьте фотографию и краткое описание. Заявка сразу уйдет администрации.\n\n"
        "<b>3️⃣ Как заказать пропуск для гостей или авто?</b>\n"
        "В меню '🏢 О нашем ЖК' выберите 'Заказать гостевой пропуск' и следуйте подсказкам бота."
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("❓ Задать другой вопрос", callback_data="ask_custom"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='HTML')

# инлайн кнопка для отправки кастомного вопроса администрации
@bot.callback_query_handler(func=lambda call: call.data == "ask_custom")
def ask_custom_callback(call):
    bot.answer_callback_query(call.id)
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("⬅️ Назад")
    msg = bot.send_message(call.message.chat.id, "✍️ Напишите ваш вопрос администрации:", reply_markup=markup)
    bot.register_next_step_handler(msg, save_question_logic)

# сохранение текста вопроса от жителя в файл json
def save_question_logic(message):
    if message.text == "⬅️ Назад":
        start_command(message)
        return
    q_data = {"user_id": message.chat.id, "name": message.from_user.first_name, "text": message.text}
    if os.path.exists('questions.json'):
        with open('questions.json', 'r', encoding='utf-8') as f: data = json.load(f)
    else: data = []
    data.append(q_data)
    with open('questions.json', 'w', encoding='utf-8') as f: json.dump(data, f, ensure_ascii=False, indent=4)
    bot.send_message(message.chat.id, "✅ <b>Ваш вопрос передан!</b>", parse_mode='HTML')
    start_command(message)

# начало сценария отправки заявки о поломке ЖК
@bot.message_handler(func=lambda m: m.text == "Поломки")
def start_report(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("⬅️ Назад")
    bot.send_message(message.chat.id, "📸 Пришлите ФОТО поломки:", reply_markup=markup, parse_mode='HTML')
    bot.register_next_step_handler(message, get_report_photo)

# ловим фотографию поломки и проверяем тип сообщения через if
def get_report_photo(message):
    if message.text == "⬅️ Назад": start_command(message); return
    if not message.photo:
        msg = bot.send_message(message.chat.id, "❌ Нужна фотография:")
        bot.register_next_step_handler(msg, get_report_photo)
        return
    user_data[message.chat.id] = {'photo': message.photo[-1].file_id}
    bot.send_message(message.chat.id, "✍️ Напишите описание:")
    bot.register_next_step_handler(message, get_report_desc)

# ловим описание и рассылаем фото с текстом всем админам из списка ADMINS
def get_report_desc(message):
    if message.text == "⬅️ Назад": start_command(message); return
    photo = user_data[message.chat.id]['photo']
    for admin_id in ADMINS:
        try: bot.send_photo(admin_id, photo, caption=f"🚨 Заявка от {message.from_user.first_name}: {message.text}")
        except: pass
    bot.send_message(message.chat.id, "✅ Заявка принята!")
    del user_data[message.chat.id]
    start_command(message)

# универсальный обработчик для текстовых кнопок возврата в главное меню
@bot.message_handler(func=lambda m: m.text == "⬅️ Назад" or m.text == "⬅️ Выйти из админки")
def back_handler(message):
    start_command(message)

# передача управления хендлерами в файл импортированной админки admin1.py
register_admin_handlers(bot, ADMINS)

# Команда для того, чтобы узнать свой личный Telegram ID
@bot.message_handler(commands=['id'])
def get_my_id(message):
    text = f"👤 <b>Твой Telegram ID:</b> <code>{message.chat.id}</code>\n\n<i>Нажми на цифры, чтобы скопировать их в один клик.</i>"
    bot.send_message(message.chat.id, text, parse_mode='HTML')
    
# запуск постоянного опроса серверов телеграма на новые сообщения
if __name__ == "__main__":
    bot.polling(none_stop=True)