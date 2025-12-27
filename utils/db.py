import sqlite3

DB_NAME = "notes.db"

def init_db():
    # Создаем таблицы с поддержкой тегов
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                system_prompt TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                folder_id INTEGER NOT NULL,
                tag TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(folder_id) REFERENCES folders(id) ON DELETE CASCADE
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_state (
                user_id TEXT PRIMARY KEY,
                current_folder_id INTEGER
            )
        ''')
        conn.commit()

# Создание и получение папок

def create_folder(user_id, name, prompt):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO folders (user_id, name, system_prompt) VALUES (?, ?, ?)",
                       (user_id, name, prompt))
        conn.commit()

def get_user_folders(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM folders WHERE user_id = ?", (user_id,))
        return cursor.fetchall()

def get_folder_info(folder_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name, system_prompt FROM folders WHERE id = ?", (folder_id,))
        return cursor.fetchone()

def delete_folder(folder_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM notes WHERE folder_id = ?", (folder_id,))
        cursor.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        conn.commit()

# Управление состоянием навигации

def set_user_current_folder(user_id, folder_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO user_state (user_id, current_folder_id) VALUES (?, ?)",
                       (user_id, folder_id))
        conn.commit()

def get_user_current_folder(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT current_folder_id FROM user_state WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        return result[0] if result else None

# Работа с заметками и тегами

def add_note(folder_id, content, tag):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        tag = tag.strip().capitalize()
        cursor.execute("INSERT INTO notes (folder_id, tag, content) VALUES (?, ?, ?)",
                       (folder_id, tag, content))
        conn.commit()

def get_folder_notes(folder_id, tag_filter=None):
    # Возвращает кортежи (id, content, date, tag)
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        if tag_filter:
            cursor.execute("SELECT id, content, created_at, tag FROM notes WHERE folder_id = ? AND tag = ?",
                           (folder_id, tag_filter))
        else:
            cursor.execute("SELECT id, content, created_at, tag FROM notes WHERE folder_id = ?",
                           (folder_id,))
        return cursor.fetchall()

def get_folder_tags(folder_id):
    # Получает список уникальных тегов в папке
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT tag FROM notes WHERE folder_id = ?", (folder_id,))
        return [row[0] for row in cursor.fetchall()]

def delete_note(note_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()