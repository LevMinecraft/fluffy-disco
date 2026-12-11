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
    page.padding = 10
    
    # --- НАСТРОЙКА ТЕМ ---
    # Темная: черно-синяя с оранжевым контуром
    page.dark_theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            primary="#FFA500",        # Оранжевый
            secondary="#FF8C00",
            surface="#0B132B",        # Темно-синий/черный
            on_surface="white",
        )
    )
    # Светлая: светло-серая с синими и фиолетовыми контурами
    page.theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            primary="#5A67D8",        # Синий
            secondary="#9F7AEA",      # Светло-фиолетовый
            surface="#F0F2F5",        # Светло-серый
            on_surface="black",
        )
    )
    page.theme_mode = ft.ThemeMode.DARK # По умолчанию темная
    page.vertical_alignment = ft.MainAxisAlignment.CENTER

    # Переменные сессии
    user_info = None
    current_email = ""
    current_uid = ""
    current_name = ""

    # --- ЭКРАН АВТОРИЗАЦИИ ---
    email_input = ft.TextField(label="Email", width=300)
    pass_input = ft.TextField(label="Пароль", password=True, can_reveal_password=True, width=300)
    
    def login_click(e):
        nonlocal user_info, current_email, current_uid, current_name
        try:
            user_info = auth.sign_in_with_email_and_password(email_input.value, pass_input.value)
            current_email = user_info['email']
            current_uid = user_info['localId']
            
            # Пытаемся получить имя из базы
            try:
                user_data = db.child("users").child(current_uid).get().val()
                if user_data and "display_name" in user_data:
                    current_name = user_data["display_name"]
                else:
                    current_name = current_email.split("@")[0]
            except:
                current_name = current_email.split("@")[0]

            show_chat()
        except Exception as ex:
            page.snack_bar = ft.SnackBar(ft.Text("Ошибка: Неверный email или пароль"))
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

    # --- ЭКРАН ЧАТА ---
    def show_chat():
        page.clean()
        page.vertical_alignment = ft.MainAxisAlignment.START

        chat_list = ft.Column(auto_scroll=True, expand=True, spacing=10)
        new_message = ft.TextField(hint_text="Введите сообщение...", expand=True, on_submit=lambda e: send_click(e))
        send_button = ft.Button("Отправить")

        # --- ДИАЛОГ НАСТРОЕК ---
        def close_settings(e):
            settings_dialog.open = False
            page.update()

        def save_settings(e):
            nonlocal current_name
            new_name = name_field.value.strip()
            new_pass = pass_field.value.strip()
            
            if new_name:
                try:
                    db.child("users").child(current_uid).child("display_name").set(new_name)
                    current_name = new_name
                    name_field.value = ""
                    page.snack_bar = ft.SnackBar(ft.Text("Имя обновлено!"))
                    page.snack_bar.open = True
                except Exception as ex:
                    page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка имени: {ex}"))
                    page.snack_bar.open = True

            if new_pass:
                try:
                    auth.change_password(user_info['idToken'], new_pass)
                    pass_field.value = ""
                    page.snack_bar = ft.SnackBar(ft.Text("Пароль обновлен!"))
                    page.snack_bar.open = True
                except Exception as ex:
                    page.snack_bar = ft.SnackBar(ft.Text("Ошибка пароля: минимум 6 символов"))
                    page.snack_bar.open = True

            settings_dialog.open = False
            page.update()

        name_field = ft.TextField(label="Новое имя", value=current_name)
        pass_field = ft.TextField(label="Новый пароль", password=True, can_reveal_password=True)
        
        settings_dialog = ft.AlertDialog(
            title=ft.Text("Настройки аккаунта"),
            content=ft.Column([name_field, pass_field], tight=True, spacing=15),
            actions=[
                ft.TextButton("Отмена", on_click=close_settings),
                ft.Button("Сохранить", on_click=save_settings)
            ]
        )

        def open_settings(e):
            page.overlay.append(settings_dialog)
            settings_dialog.open = True
            page.update()

        # --- ПЕРЕКЛЮЧАТЕЛЬ ТЕМ ---
        def toggle_theme(e):
            page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
            page.update()

        theme_icon = ft.Icons.LIGHT_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.DARK_MODE

        def send_click(e):
            text = new_message.value.strip()
            if not text:
                return
            db.child("messages").push({
                "user": current_name,
                "email": current_email,
                "text": text,
                "timestamp": datetime.datetime.now().isoformat()
            })
            new_message.value = ""
            page.update()

        send_button.on_click = send_click

        # --- ОТРИСОВКА ПУЗЫРЕЙ ---
        def create_bubble(data):
            is_own = (data.get('email') == current_email)
            try:
                time_str = datetime.datetime.fromisoformat(data['timestamp']).strftime("%H:%M")
            except:
                time_str = ""

            if page.theme_mode == ft.ThemeMode.DARK:
                bg = "#FFA500" if is_own else "#1C2541"
                txt_color = "black" if is_own else "white"
                border = None if is_own else ft.border.all(1, "#FFA500")
            else:
                bg = "#5A67D8" if is_own else "white"
                txt_color = "white" if is_own else "black"
                border = ft.border.all(1, "#9F7AEA") if not is_own else None

            bubble = ft.Container(
                content=ft.Column([
                    ft.Text(data['user'], size=12, weight=ft.FontWeight.BOLD, color=txt_color),
                    ft.Text(data['text'], size=16, color=txt_color),
                    ft.Text(time_str, size=10, color=txt_color, opacity=0.8)
                ], spacing=2),
                bgcolor=bg,
                border=border,
                border_radius=15,
                padding=10
            )
            return ft.Row([bubble], alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START)

        def on_message_added(message):
            if message["event"] == "put" and message["data"] is not None:
                data = message["data"]
                try:
                    if "text" in data:
                        chat_list.controls.append(create_bubble(data))
                        chat_list.update()
                    else:
                        chat_list.controls.clear()
                        sorted_msgs = sorted(data.values(), key=lambda x: x.get('timestamp', ''))
                        for msg in sorted_msgs:
                            if isinstance(msg, dict) and "text" in msg:
                                chat_list.controls.append(create_bubble(msg))
                        chat_list.update()
                except Exception as ex:
                    print("UI Error:", ex)

        def logout_click(e):
            page.clean()
            main(page)
            page.update()

        # Верхняя панель
        app_bar = ft.Row([
            ft.Text(f"Чат ({current_name})", size=20, weight=ft.FontWeight.BOLD),
            ft.Row([
                ft.IconButton(icon=theme_icon, on_click=toggle_theme, tooltip="Сменить тему"),
                ft.IconButton(icon=ft.Icons.SETTINGS, on_click=open_settings, tooltip="Настройки"),
                ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout_click, tooltip="Выйти")
            ])
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        page.add(app_bar, ft.Divider(), chat_list, ft.Row([new_message, send_button]))
        page.update()

        db.child("messages").stream(on_message_added)

    # --- СБОРКА ЭКРАНА ВХОДА ---
    page.clean()
    page.add(
        ft.Text("Вход в Messenger", size=28, weight=ft.FontWeight.BOLD),
        email_input,
        pass_input,
        ft.Row([
            ft.Button("Войти", on_click=login_click, width=140),
            ft.Button("Регистрация", on_click=register_click, width=140)
        ], alignment=ft.MainAxisAlignment.CENTER)
    )

if __name__ == "__main__":
    ft.run(main)
