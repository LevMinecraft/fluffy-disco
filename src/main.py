import warnings
# Скрываем предупреждение о версии Python, чтобы не пугало
warnings.filterwarnings("ignore", category=FutureWarning)

import flet as ft
import datetime
import pyrebase

# ==========================================
# 1. НАСТРОЙКА FIREBASE
# ==========================================
config = {
    "apiKey": "AIzaSyB4Ari33PZQhU0DUFU_yiqzFc5VwGnmbTI",
    "authDomain": "messenger-8b3b0.firebaseapp.com",
    "databaseURL": "https://messenger-8b3b0-default-rtdb.europe-west1.firebasedatabase.app",
    "projectId": "messenger-8b3b0",
    "storageBucket": "messenger-8b3b0.firebasestorage.app",
    "messagingSenderId": "925229645716",
    "appId": "1:925229645716:web:a9190c65bde9aa11a0d981"
}

firebase = pyrebase.initialize_app(config)
db = firebase.database()


# ==========================================
# 2. ИНТЕРФЕЙС ПРИЛОЖЕНИЯ (FLET)
# ==========================================
def main(page: ft.Page):
    page.title = "Flet Messenger"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 20

    # Список для отображения сообщений
    chat = ft.Column(auto_scroll=True, expand=True)

    # Поле ввода и кнопка
    new_message = ft.TextField(
        hint_text="Введите сообщение...", 
        expand=True, 
        on_submit=lambda e: send_click(e)
    )
    send_button = ft.Button("Отправить")    
    # Функция отправки сообщения
    def send_click(e):
        text = new_message.value.strip()
        if not text:
            return

        # Отправляем сообщение в Firebase
        db.child("messages").push({
            "user": "Гость",
            "text": text,
            "timestamp": datetime.datetime.now().isoformat()
        })
        
        # Очищаем поле ввода
        new_message.value = ""
        page.update()

    send_button.on_click = send_click

    # Функция, которая срабатывает при получении нового сообщения из Firebase
    def on_message_added(message):
        if message["event"] == "put" and message["data"] is not None:
            data = message["data"]
            
            # Добавляем текст сообщения в интерфейс
            chat.controls.append(
                ft.Text(f"{data['user']}: {data['text']}", size=16)
            )
            page.update()

    # Подписываемся на изменения в узле /messages
    db.child("messages").stream(on_message_added)

    # Добавляем элементы на страницу
    page.add(
        ft.Text("Общий чат", size=24, weight=ft.FontWeight.BOLD),
        ft.Divider(),
        chat,
        ft.Row(controls=[new_message, send_button])
    )


# ==========================================
# 3. ЗАПУСК ПРИЛОЖЕНИЯ
# ==========================================
if __name__ == "__main__":
    ft.run(main)