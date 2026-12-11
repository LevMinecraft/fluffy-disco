import warnings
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
auth = firebase.auth()
db = firebase.database()

# ==========================================
# 2. ИНТЕРФЕЙС (FLET)
# ==========================================
def main(page: ft.Page):
    page.title = "Flet Messenger"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 20
    page.vertical_alignment = ft.MainAxisAlignment.CENTER

    # --- ЭКРАН АВТОРИЗАЦИИ ---
    email_input = ft.TextField(label="Email", width=300)
    pass_input = ft.TextField(label="Пароль", password=True, can_reveal_password=True, width=300)
    
    def login_click(e):
        try:
            user = auth.sign_in_with_email_and_password(email_input.value, pass_input.value)
            show_chat(user['email'])
        except Exception as ex:
            page.snack_bar = ft.SnackBar(ft.Text("Ошибка входа: Неверный email или пароль"))
            page.snack_bar.open = True
            page.update()

    def register_click(e):
        try:
            auth.create_user_with_email_and_password(email_input.value, pass_input.value)
            page.snack_bar = ft.SnackBar(ft.Text("Аккаунт создан! Теперь войдите."))
            page.snack_bar.open = True
            page.update()
        except Exception as ex:
            page.snack_bar = ft.SnackBar(ft.Text("Ошибка: email занят или пароль < 6 символов."))
            page.snack_bar.open = True
            page.update()

    btn_login = ft.Button("Войти", on_click=login_click, width=140)
    btn_register = ft.Button("Регистрация", on_click=register_click, width=140)

    # --- ЭКРАН ЧАТА ---
    def show_chat(user_email):
        page.clean()
        page.vertical_alignment = ft.MainAxisAlignment.START

        username = user_email.split("@")[0] 

        chat = ft.Column(auto_scroll=True, expand=True)
        new_message = ft.TextField(hint_text="Введите сообщение...", expand=True, on_submit=lambda e: send_click(e))
        send_button = ft.Button("Отправить")

        def send_click(e):
            text = new_message.value.strip()
            if not text:
                return
            db.child("messages").push({
                "user": username,
                "text": text,
                "timestamp": datetime.datetime.now().isoformat()
            })
            new_message.value = ""
            page.update()

        send_button.on_click = send_click

        def on_message_added(message):
            # Если пришло новое сообщение или вся история
            if message["event"] == "put" and message["data"] is not None:
                data = message["data"]
                try:
                    # 1. Пришло ОДНО сообщение
                    if "text" in data and "user" in data:
                        chat.controls.append(ft.Text(f"{data['user']}: {data['text']}", size=16))
                        chat.update()
                    # 2. Пришла вся история при входе
                    else:
                        chat.controls.clear()
                        for k, v in data.items():
                            if isinstance(v, dict) and "text" in v:
                                chat.controls.append(ft.Text(f"{v['user']}: {v['text']}", size=16))
                        chat.update()
                except Exception as ex:
                    print("Ошибка обновления UI:", ex)

        def logout_click(e):
            page.clean()
            main(page)
            page.update()

        # Сначала добавляем элементы на экран
        page.add(
            ft.Row([
                ft.Text("Общий чат", size=24, weight=ft.FontWeight.BOLD),
                ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout_click, tooltip="Выйти")
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Divider(),
            chat,
            ft.Row(controls=[new_message, send_button])
        )
        page.update()

        # И ТОЛЬКО ПОСЛЕ этого запускаем прослушивание Firebase
        db.child("messages").stream(on_message_added)

    # --- СБОРКА ЭКРАНА ВХОДА ---
    page.add(
        ft.Text("Вход в Messenger", size=28, weight=ft.FontWeight.BOLD),
        email_input,
        pass_input,
        ft.Row([btn_login, btn_register], alignment=ft.MainAxisAlignment.CENTER)
    )

if __name__ == "__main__":
    ft.run(main)
