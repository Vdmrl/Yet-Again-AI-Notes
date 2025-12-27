import os
import telebot
from telebot import types
from dotenv import load_dotenv

from utils.db import (init_db, create_folder, get_user_folders,
                      set_user_current_folder, get_user_current_folder,
                      get_folder_info, delete_folder, get_folder_notes,
                      delete_note, get_folder_tags)
from utils.ai_agent import get_ai_response, generate_folder_report
from utils.transcriber import transcribe_audio

load_dotenv()
bot = telebot.TeleBot(os.getenv("TELEGRAM_BOT_TOKEN"))
init_db()

steps_data = {}


# Отображение главного меню
def show_main_menu(chat_id, user_id):
    set_user_current_folder(str(user_id), None)
    folders = get_user_folders(str(user_id))

    markup = types.InlineKeyboardMarkup(row_width=1)
    for f_id, f_name in folders:
        markup.add(types.InlineKeyboardButton(f"📂 {f_name}", callback_data=f"open_{f_id}"))
    markup.add(types.InlineKeyboardButton("➕ Создать новую папку", callback_data="create_new"))

    bot.send_message(chat_id, "<b>🗂 ВАШИ ПАПКИ</b>", reply_markup=markup, parse_mode="HTML")


@bot.message_handler(commands=['start'])
def start_handler(message):
    show_main_menu(message.chat.id, message.from_user.id)


# Создание новой папки
@bot.callback_query_handler(func=lambda call: call.data == "create_new")
def start_creation(call):
    msg = bot.send_message(call.message.chat.id, "Название папки:")
    bot.register_next_step_handler(msg, process_folder_name)


def process_folder_name(message):
    user_id = message.from_user.id
    steps_data[user_id] = {'name': message.text}
    text = "Опиши, как группировать записи (теги, темы) и роль AI:"
    msg = bot.send_message(message.chat.id, text)
    bot.register_next_step_handler(msg, process_folder_prompt)


def process_folder_prompt(message):
    user_id = message.from_user.id
    data = steps_data.get(user_id)
    if data:
        create_folder(str(user_id), data['name'], message.text)
        bot.send_message(message.chat.id, "✅ Папка создана.")
        show_main_menu(message.chat.id, user_id)


# Вход в папку и меню управления
@bot.callback_query_handler(func=lambda call: call.data.startswith("open_"))
def open_folder(call):
    folder_id = int(call.data.split("_")[1])
    set_user_current_folder(str(call.from_user.id), folder_id)

    info = get_folder_info(folder_id)
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("🏷 Теги", "📜 Все записи")
    markup.add("📊 Отчет", "❌ Удалить")
    markup.add("⬅️ Меню", "🗑 Удалить папку")

    text = f"📂 <b>{info[0]}</b>\n🎯 {info[1]}"
    bot.send_message(call.message.chat.id, text, reply_markup=markup, parse_mode="HTML")
    bot.answer_callback_query(call.id)


@bot.message_handler(func=lambda message: message.text == "⬅️ Меню")
def exit_folder(message):
    bot.send_message(message.chat.id, "...", reply_markup=types.ReplyKeyboardRemove())
    show_main_menu(message.chat.id, message.from_user.id)


@bot.message_handler(func=lambda message: message.text == "🗑 Удалить папку")
def delete_folder_handler(message):
    user_id = str(message.from_user.id)
    folder_id = get_user_current_folder(user_id)
    if folder_id:
        delete_folder(folder_id)
        bot.send_message(message.chat.id, "Удалено.", reply_markup=types.ReplyKeyboardRemove())
        show_main_menu(message.chat.id, user_id)


# Работа с тегами и фильтрация
@bot.message_handler(func=lambda message: message.text == "🏷 Теги")
def show_tags_menu(message):
    user_id = str(message.from_user.id)
    folder_id = get_user_current_folder(user_id)
    if not folder_id: return

    tags = get_folder_tags(folder_id)
    if not tags:
        bot.send_message(message.chat.id, "Тегов пока нет.")
        return

    markup = types.InlineKeyboardMarkup(row_width=2)
    for tag in tags:
        markup.add(types.InlineKeyboardButton(f"#{tag}", callback_data=f"tag_{tag}"))

    bot.send_message(message.chat.id, "Выберите тег:", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("tag_"))
def filter_by_tag(call):
    tag = call.data.split("_", 1)[1]
    user_id = str(call.from_user.id)
    folder_id = get_user_current_folder(user_id)

    notes = get_folder_notes(folder_id, tag_filter=tag)

    text = f"<b>Записи по тегу #{tag}:</b>\n\n"
    for idx, (nid, content, date, ntag) in enumerate(notes, 1):
        text += f"{idx}. {content}\n"

    bot.send_message(call.message.chat.id, text, parse_mode="HTML")
    bot.answer_callback_query(call.id)


# Просмотр списка и удаление записей
@bot.message_handler(func=lambda message: message.text == "📜 Все записи")
def show_all_notes(message):
    folder_id = get_user_current_folder(str(message.from_user.id))
    if not folder_id: return

    notes = get_folder_notes(folder_id)
    if not notes:
        bot.send_message(message.chat.id, "Пусто.")
        return

    text = "<b>Все записи:</b>\n\n"
    for idx, (nid, content, date, tag) in enumerate(notes, 1):
        text += f"<b>{idx}. [{tag}]</b> {content}\n"

    bot.send_message(message.chat.id, text, parse_mode="HTML")


@bot.message_handler(func=lambda message: message.text == "❌ Удалить")
def ask_delete_note(message):
    folder_id = get_user_current_folder(str(message.from_user.id))
    if not folder_id: return

    notes = get_folder_notes(folder_id)
    if not notes:
        bot.send_message(message.chat.id, "Пусто.")
        return

    text = "Напишите <b>НОМЕР</b> для удаления:\n\n"
    for idx, (nid, content, date, tag) in enumerate(notes, 1):
        text += f"<b>{idx}.</b> {content}\n"

    msg = bot.send_message(message.chat.id, text, parse_mode="HTML")
    bot.register_next_step_handler(msg, process_delete_note, notes)


def process_delete_note(message, notes):
    try:
        num = int(message.text)
        if 1 <= num <= len(notes):
            delete_note(notes[num - 1][0])
            bot.send_message(message.chat.id, "✅ Удалено.")
        else:
            bot.send_message(message.chat.id, "Неверный номер.")
    except:
        bot.send_message(message.chat.id, "Нужно число.")


# Генерация отчета
@bot.message_handler(func=lambda message: message.text == "📊 Отчет")
def handle_report(message):
    folder_id = get_user_current_folder(str(message.from_user.id))
    if not folder_id: return

    info = get_folder_info(folder_id)
    notes = get_folder_notes(folder_id)
    if not notes:
        bot.send_message(message.chat.id, "Нет данных.")
        return

    bot.send_message(message.chat.id, "⏳ Анализ...")
    bot.send_chat_action(message.chat.id, 'typing')
    try:
        report = generate_folder_report(info[0], info[1], notes)
        bot.send_message(message.chat.id, report)
    except Exception as e:
        bot.send_message(message.chat.id, f"Ошибка: {e}")


# Обработка голосовых сообщений
@bot.message_handler(content_types=['voice'])
def handle_voice(message):
    user_id = str(message.from_user.id)
    folder_id = get_user_current_folder(user_id)
    if not folder_id:
        bot.reply_to(message, "Войдите в папку.")
        return

    try:
        file_info = bot.get_file(message.voice.file_id)
        data = bot.download_file(file_info.file_path)
        fname = f"voice_{user_id}.ogg"
        with open(fname, 'wb') as f:
            f.write(data)

        text = transcribe_audio(fname)
        os.remove(fname)
        bot.reply_to(message, f"🗣: {text}")

        tags = get_folder_tags(folder_id)
        info = get_folder_info(folder_id)
        bot.send_chat_action(message.chat.id, 'typing')
        resp = get_ai_response(text, folder_id, info[0], info[1], tags)
        bot.send_message(message.chat.id, resp)
    except Exception as e:
        bot.reply_to(message, f"Ошибка: {e}")


# Обработка текстовых сообщений
@bot.message_handler(func=lambda message: True)
def handle_text(message):
    user_id = str(message.from_user.id)
    folder_id = get_user_current_folder(user_id)
    if not folder_id:
        show_main_menu(message.chat.id, user_id)
        return

    tags = get_folder_tags(folder_id)
    info = get_folder_info(folder_id)
    bot.send_chat_action(message.chat.id, 'typing')
    try:
        resp = get_ai_response(message.text, folder_id, info[0], info[1], tags)
        bot.reply_to(message, resp)
    except Exception as e:
        bot.reply_to(message, f"Ошибка: {e}")


if __name__ == "__main__":
    print("Бот запущен...")
    bot.set_my_commands([types.BotCommand("start", "Меню")])
    bot.infinity_polling()