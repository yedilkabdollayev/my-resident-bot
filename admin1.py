
from telebot import types
import time
import json
import os

def register_admin_handlers(bot, admins_list):
    
    # --- ГЛАВНОЕ МЕНЮ АДМИНА ---
    # ИСПРАВЛЕНО: Добавлены все варианты написания кнопки, чтобы точно совпало с главным файлом
    @bot.message_handler(func=lambda m: m.text in ["🔐 Admin панель"])
    def enter_admin(message):
        if message.chat.id in admins_list:
            markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
            markup.add("📢 Рассылка всем", "📊 Статистика")
            markup.add("📩 Вопросы жильцов", "⬅️ Выйти из админки")
            bot.send_message(message.chat.id, "--- ПАНЕЛЬ УПРАВЛЕНИЯ ЖК ---", reply_markup=markup)

    # --- ЛОГИКА ВОПРОСОВ ЖИЛЬЦОВ ---
    @bot.message_handler(func=lambda m: m.chat.id in admins_list and m.text == "📩 Вопросы жильцов")
    def show_questions(message):
        if not os.path.exists('questions.json'):
            bot.send_message(message.chat.id, "📭 Вопросов нет.")
            return
        with open('questions.json', 'r', encoding='utf-8') as f:
            questions = json.load(f)
        if not questions:
            bot.send_message(message.chat.id, "📭 Пусто!")
            return
        markup = types.InlineKeyboardMarkup()
        for i, q in enumerate(questions):
            markup.add(types.InlineKeyboardButton(f"👤 {q['name']}: {q['text'][:20]}...", callback_data=f"answer_{i}"))
        bot.send_message(message.chat.id, "Выберите вопрос для ответа:", reply_markup=markup)

    # --- ОБРАБОТЧИК КЛАВИШ (CALLBACK) ---
    @bot.callback_query_handler(func=lambda call: call.data.startswith('style_') or call.data.startswith('answer_'))
    def handle_all_callbacks(call):
        if call.data.startswith('style_'):
            style_id = call.data.split('_')[1]
            markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
            markup.add("❌ Отменить рассылку")
            msg = bot.send_message(call.message.chat.id, f"✅ Выбран стиль {style_id}.\nВведите текст сообщения:", reply_markup=markup)
            bot.register_next_step_handler(msg, lambda m: send_broadcast_logic(m, bot, style_id))
        
        elif call.data.startswith('answer_'):
            q_index = int(call.data.split('_')[1])
            with open('questions.json', 'r', encoding='utf-8') as f: 
                questions = json.load(f)
            q = questions[q_index]
            markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
            markup.add("❌ Отменить ответ")
            msg = bot.send_message(call.message.chat.id, f"<b>📝 ОТВЕТ ДЛЯ {q['name']}</b>\nВопрос: <i>{q['text']}</i>\n\nВведите ответ:", reply_markup=markup, parse_mode='HTML')
            bot.register_next_step_handler(msg, lambda m: send_answer_to_user(m, bot, q_index))
            bot.delete_message(call.message.chat.id, call.message.message_id)

    # --- ОТПРАВКА ОТВЕТА ЖИЛЬЦУ ---
    def send_answer_to_user(message, bot, q_index):
        system_buttons = ["❌ Отменить ответ", "🔐 Админ панель", "🔐 Admin panel", "🔐 Admin панель", "⬅️ Выйти из админки", "📊 Статистика", "📩 Вопросы жильцов", "📢 Рассылка всем"]
        if message.text in system_buttons:
            bot.send_message(message.chat.id, "🚫 Отмена.")
            show_questions(message)
            enter_admin(message)
            return

        with open('questions.json', 'r', encoding='utf-8') as f: 
            questions = json.load(f)
        q = questions.pop(q_index)
        try:
            user_reply = message.text.replace('<', '&lt;').replace('>', '&gt;')
            ans = f"<b>✉️ ОТВЕТ АДМИНИСТРАЦИИ</b>\n────────────────────\n<b>Ваш вопрос:</b> {q['text']}\n<b>Ответ:</b> {user_reply}\n────────────────────"
            bot.send_message(q['user_id'], ans, parse_mode='HTML')
            with open('questions.json', 'w', encoding='utf-8') as f: 
                json.dump(questions, f, ensure_ascii=False, indent=4)
            bot.send_message(message.chat.id, "✅ Ответ отправлен!")
            enter_admin(message) 
        except Exception as e:
            print(f"❌ Ошибка отправки ответа: {e}")
            bot.send_message(message.chat.id, "❌ Не удалось отправить ответ жильцу.")
            enter_admin(message)

    # --- МЕНЮ РАССЫЛКИ ---
    @bot.message_handler(func=lambda m: m.chat.id in admins_list and m.text == "📢 Рассылка всем")
    def start_broadcast(message):
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("📝: Официальный", callback_data="style_1"))
        markup.add(types.InlineKeyboardButton("⚠️: Важное", callback_data="style_2"))
        markup.add(types.InlineKeyboardButton("👋: Дружелюбный", callback_data="style_3"))
        bot.send_message(message.chat.id, "Выберите стиль оформления:", reply_markup=markup)

    # --- ЛОГИКА РАССЫЛКИ ---
    def send_broadcast_logic(message, bot, style_id):
        forbidden = ["📢 Рассылка всем", "📊 Статистика", "📩 Вопросы жильцов", "⬅️ Выйти из админки", "🔐 Админ панель", "🔐 Admin panel", "🔐 Admin панель", "❌ Отменить рассылку"]
        if message.text in forbidden:
            bot.send_message(message.chat.id, "🚫 Рассылка отменена.")
            enter_admin(message)
            return

        if not os.path.exists('users.txt'):
            bot.send_message(message.chat.id, "❌ Файл базы пользователей (users.txt) не найден!")
            enter_admin(message)
            return

        with open('users.txt', 'r', encoding='utf-8') as f: 
            users = f.read().splitlines()
        
        bot.send_message(message.chat.id, "🚀 Запуск рассылки...")
        success = 0
        
        for uid in users:
            uid = uid.strip()
            if not uid: # Пропускаем случайные пустые строки в файле
                continue
            try:
                raw_content = message.caption if message.content_type == 'photo' else message.text
                if not raw_content:
                    continue
                
                # ИСПРАВЛЕНО: Экранируем HTML-теги во избежание падения Telegram API
                content = raw_content.replace('<', '&lt;').replace('>', '&gt;')
                
                if style_id == "1":
                    text = f"<b>🏙 ЖК SERVICES | ОБЪЯВЛЕНИЕ</b>\n────────────────────\n\n{content}\n\n────────────────────\nС заботой о вашем уюте ☘️"
                elif style_id == "2":
                    text = f"<b>🚨 ВНИМАНИЕ!</b>\n────────────────────\n\n<blockquote>{content}</blockquote>\n\nАдминистрация ЖК 🏢"
                else:
                    text = f"<b>👋 Соседи!</b>\n\n{content}\n\nХорошего вам дня! ✨"
                
                # ИСПРАВЛЕНО: Явное приведение к int(uid) гарантирует корректную отправку
                if message.content_type == 'photo':
                    bot.send_photo(int(uid), message.photo[-1].file_id, caption=text, parse_mode='HTML')
                else:
                    bot.send_message(int(uid), text, parse_mode='HTML')
                success += 1
                time.sleep(0.05)
            except Exception as e: 
                # ИСПРАВЛЕНО: Выводим настоящую причину ошибки в консоль компьютера
                print(f"❌ Ошибка рассылки для пользователя {uid}: {e}")
            
        bot.send_message(message.chat.id, f"✅ Готово! Доставлено: {success}")
        enter_admin(message)

    # --- СТАТИСТИКА ---
    @bot.message_handler(func=lambda m: m.chat.id in admins_list and m.text == "📊 Статистика")
    def show_stats(message):
        if not os.path.exists('users.txt'):
            bot.send_message(message.chat.id, "📊 В базе: 0 чел. (Файл users.txt отсутствует)")
            return
        with open('users.txt', 'r', encoding='utf-8') as f: 
            count = len([line for line in f.read().splitlines() if line.strip()])
        bot.send_message(message.chat.id, f"📊 В базе: {count} чел.")