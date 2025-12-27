import os
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent
from dotenv import load_dotenv
from utils.db import add_note, get_folder_notes

load_dotenv()

# Глобальный контекст для инструментов
CURRENT_CONTEXT_FOLDER_ID = None


# Инструмент сохранения с обязательным тегом
@tool
def save_note_tool(content: str, tag: str):
    """
    Сохраняет заметку.
    content: Текст заметки.
    tag: Категория (существительное). Выбирай из существующих или создай новый, если тема новая.
    """
    if CURRENT_CONTEXT_FOLDER_ID:
        add_note(CURRENT_CONTEXT_FOLDER_ID, content, tag)
        return f"Заметка сохранена в тег: {tag}"
    return "Ошибка: Не выбрана папка."


# Инструмент чтения для контекста
@tool
def read_notes_tool():
    """Читает все заметки в папке."""
    if CURRENT_CONTEXT_FOLDER_ID:
        notes = get_folder_notes(CURRENT_CONTEXT_FOLDER_ID)
        if not notes: return "Папка пуста."
        return "\n".join([f"[{n[3]}] {n[1]}" for n in notes])
    return "Ошибка папки."


# Настройка агента
llm = ChatOpenAI(model="gpt-4o", temperature=0)
tools = [save_note_tool, read_notes_tool]
agent_executor = create_react_agent(llm, tools)


def get_ai_response(user_input: str, folder_id: int, folder_name: str, custom_instruction: str,
                    existing_tags: list) -> str:
    global CURRENT_CONTEXT_FOLDER_ID
    CURRENT_CONTEXT_FOLDER_ID = folder_id

    tags_str = ", ".join(existing_tags) if existing_tags else "нет тегов"

    # Формируем инструкцию с учетом существующих тегов
    system_text = f"""
    ТЫ РАБОТАЕШЬ В ПАПКЕ: "{folder_name}".
    РОЛЬ: {custom_instruction}

    СУЩЕСТВУЮЩИЕ ТЕГИ: {tags_str}

    ПРАВИЛА:
    1. Сохраняй через save_note_tool(content, tag).
    2. Приоритет — использовать СУЩЕСТВУЮЩИЕ ТЕГИ, если они подходят по смыслу.
    3. Если тема новая — создай короткий тег (1 слово).
    4. Отвечай кратко.
    """

    messages = [SystemMessage(content=system_text), HumanMessage(content=user_input)]
    response = agent_executor.invoke({"messages": messages})
    return response["messages"][-1].content


def generate_folder_report(folder_name: str, folder_prompt: str, notes: list) -> str:
    if not notes: return "Нет данных."

    # Форматируем заметки для отчета
    notes_text = "\n".join([f"- [{n[3]}] {n[1]}" for n in notes])

    prompt = f"""
    Анализ папки "{folder_name}".
    Контекст: {folder_prompt}
    Записи:
    {notes_text}

    Сгруппируй по тегам. Сделай выводы и рекомендации.
    """
    return llm.invoke(prompt).content