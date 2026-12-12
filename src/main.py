import sys
if sys.platform == "emscripten":
    try:
        import pyodide_http
        pyodide_http.patch_all()
    except ImportError:
        pass

import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import flet as ft
import datetime
import pyrebase
import json
import asyncio

# ==========================================
# 1. НАСТРОЙКА FIREBASE И ВЕРСИЙ
# ==========================================
CURRENT_VERSION = 1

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

# Создаем настройки по умолчанию, если их нет
try:
    if db.child("settings").get().val() is None:
        db.child("settings").set({
            "maintenance": 0,
            "latest_version": 1,
            "apk_url": "https://github.com/LevMinecraft/fluffy-disco/releases/latest"
        })
except:
    pass

# --- ФУНКЦИЯ ДЛЯ РАСШИФРОВКИ ОШИБОК FIREBASE ---
def parse_firebase_error(ex):
    try:
        error_json = json.loads(ex.args[1])
        error_msg = error_json['error']['message']
        
        translations = {
            "EMAIL_NOT_FOUND": "Пользователь с таким email не найден.",
            "INVALID_PASSWORD": "Неверный пароль.",
            "INVALID_LOGIN_CREDENTIALS": "Неверный email или пароль.",
            "EMAIL_EXISTS": "Этот email уже зарегистрирован.",
            "WEAK_PASSWORD": "Пароль слишком короткий (минимум 6 символов).",
            "INVALID_EMAIL": "Некорректный формат email.",
            "TOO_MANY_ATTEMPTS_TRY_LATER": "Слишком много попыток. Попробуйте позже.",
            "MISSING_PASSWORD": "Введите пароль."
        }
        return translations.get(error_msg, f"Ошибка: {error_msg}")
    except:
        return "Ошибка сети или неверные данные. Проверьте подключение."

# ==========================================
# 2. ИНТЕРФЕЙС (FLET)
# ==========================================
def main(page: ft.Page):
    page.add(ft.Text("Загрузка Python...", size=30, text_align=ft.TextAlign.CENTER))
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.title = "Flet Messenger"
    page.padding = 10
    
    page.dark_theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            primary="#FFA500", secondary="#FF8C00", surface="#0B132B", on_surface="white",
        )
    )
    page.theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            primary="#5A67D8", secondary="#9F7AEA", surface="#F0F2F5", on_surface="black",
        )
    )
    page.theme_mode = ft.ThemeMode.DARK

    user_info = None
    current_email = ""
    current_uid = ""
    current_name = ""
    active_chat_id = None # Для остановки фоновых задач

    # --- ЭКРАН ТЕХНИЧЕСКИХ РАБОТ ---
    def show_maintenance():
        page.clean()
        page.overlay.clear()
        page.add(
            ft.SafeArea(
                ft.Container(
                    content=ft.Column([
                        ft.Text("🛠️", size=80),
                        ft.Text("Технические работы.", size=28, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                        ft.Text("Скоро все починим!", size=20, text_align=ft.TextAlign.CENTER),
                    ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment.CENTER,
                    expand=True
                ),
                expand=True
            )
        )
        page.update()

    # --- ЭКРАН УСТАРЕВШЕЙ ВЕРСИИ ---
    def show_outdated():
        page.clean()
        page.overlay.clear()
        
        try:
            url = db.child("settings").child("apk_url").get().val() or "https://github.com/"
        except:
            url = "https://github.com/"

        page.add(
            ft.SafeArea(
                ft.Container(
                    content=ft.Column([
                        ft.Text("⚠️", size=80),
                        ft.Text("Версия устарела", size=28, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                        ft.Text("Пожалуйста, обновите страницу (Ctrl+F5), чтобы загрузить новую версию.", text_align=ft.TextAlign.CENTER, size=16),
                        ft.Container(height=20),
                        ft.Button("Обновить", on_click=lambda e: page.launch_url(url), width=250, height=50)
                    ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment.CENTER,
                    expand=True
                ),
                expand=True
            )
        )
        page.update()

    # --- ЭКРАН АВТОРИЗАЦИИ ---
    def show_login():
        page.clean()
        page.overlay.clear()

        email_input = ft.TextField(label="Email", width=300)
        pass_input = ft.TextField(label="Пароль", password=True, can_reveal_password=True, width=300)
        
        def login_click(e):
            nonlocal user_info, current_email, current_uid, current_name
            try:
                user_info = auth.sign_in_with_email_and_password(email_input.value, pass_input.value)
                current_email = user_info['email']
                current_uid = user_info['localId']
                
                try:
                    user_data = db.child("users").child(current_uid).get().val()
                    if user_data and "display_name" in user_data:
                        current_name = user_data["display_name"]
                    else:
                        current_name = current_email.split("@")[0]
                except:
                    current_name = current_email.split("@")[0]

                show_chat("global", "Общий чат")
            except Exception as ex:
                err_msg = parse_firebase_error(ex)
                page.snack_bar = ft.SnackBar(ft.Text(err_msg))
                page.snack_bar.open = True
                page.update()

        def register_click(e):
            try:
                user = auth.create_user_with_email_and_password(email_input.value, pass_input.value)
                default_name = email_input.value.split("@")[0]
                db.child("users").child(user['localId']).set({"display_name": default_name})
                page.snack_bar = ft.SnackBar(ft.Text("Аккаунт создан! Теперь войдите."))
                page.snack_bar.open = True
                page.update()
            except Exception as ex:
                err_msg = parse_firebase_error(ex)
                page.snack_bar = ft.SnackBar(ft.Text(err_msg))
                page.snack_bar.open = True
                page.update()

        page.add(
            ft.SafeArea(
                ft.Container(
                    content=ft.Column([
                        ft.Text("Вход в Messenger", size=28, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                        ft.Container(height=20),
                        email_input,
                        ft.Container(height=10),
                        pass_input,
                        ft.Container(height=20),
                        ft.Row([
                            ft.Button("Войти", on_click=login_click, width=140, height=45),
                            ft.Button("Регистрация", on_click=register_click, width=140, height=45)
                        ], alignment=ft.MainAxisAlignment.CENTER)
                    ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment.CENTER,
                    expand=True
                ),
                expand=True
            )
        )
        page.update()

    # --- ПОИСК ПОЛЬЗОВАТЕЛЕЙ ---
    def open_search_dialog(e):
        search_input = ft.TextField(label="Введите никнейм", width=250)
        results_list = ft.Column(spacing=5, scroll=ft.ScrollMode.AUTO, visible=False)
        
        def close_search(e):
            search_dialog.open = False
            page.update()

        def start_dm(uid, name):
            search_dialog.open = False
            page.update()
            show_chat(uid, name)

        def search_user(e):
            query = search_input.value.strip().lower()
            results_list.controls.clear()
            
            if not query:
                results_list.visible = False
                page.update()
                return
                
            try:
                all_users = db.child("users").get().val()
                if all_users:
                    for uid, data in all_users.items():
                        if uid == current_uid:
                            continue
                        name = data.get("display_name", "").lower()
                        if query in name:
                            results_list.controls.append(
                                ft.ListTile(
                                    title=ft.Text(data.get("display_name", "Неизвестный")),
                                    on_click=lambda e, u=uid, n=data.get("display_name"): start_dm(u, n)
                                )
                            )
                
                if results_list.controls:
                    results_list.visible = True
                else:
                    results_list.controls.append(ft.Text("Ничего не найдено", text_align=ft.TextAlign.CENTER, width=250))
                    results_list.visible = True
                    
            except Exception as ex:
                results_list.controls.append(ft.Text(f"Ошибка поиска: {ex}"))
                results_list.visible = True
                
            page.update()

        search_dialog = ft.AlertDialog(
            title=ft.Text("Найти собеседника", size=18, text_align=ft.TextAlign.CENTER),
            content=ft.Container(
                content=ft.Column([
                    search_input,
                    ft.Row([
                        ft.Button("Найти", on_click=search_user, width=110),
                        ft.TextButton("Закрыть", on_click=close_search)
                    ], alignment=ft.MainAxisAlignment.CENTER),
                    ft.Container(
                        content=results_list,
                        padding=ft.Padding.only(top=10)
                    )
                ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                width=280
            ),
            content_padding=ft.Padding.all(15)
        )
        
        if search_dialog not in page.overlay:
            page.overlay.append(search_dialog)
        search_dialog.open = True
        page.update()

    # --- АСИНХРОННЫЙ ЦИКЛ ОПРОСА БАЗЫ (ВМЕСТО STREAM) ---
    async def poll_messages(chat_id, db_path, chat_list, all_messages, seen_messages, create_bubble_func):
        nonlocal active_chat_id
        while active_chat_id == chat_id:
            try:
                data = db_path.get().val()
                if data:
                    # Если пришла пачка сообщений (история)
                    if isinstance(data, dict) and "text" not in data:
                        all_messages.clear()
                        seen_messages.clear()
                        sorted_msgs = sorted(data.values(), key=lambda x: x.get('timestamp', ''))
                        for msg in sorted_msgs:
                            if isinstance(msg, dict) and "text" in msg:
                                msg_key = f"{msg.get('timestamp')}_{msg.get('text')}_{msg.get('user')}"
                                if msg_key not in seen_messages:
                                    seen_messages.add(msg_key)
                                    all_messages.append(msg)
                        chat_list.controls.clear()
                        for msg in all_messages:
                            chat_list.controls.append(create_bubble_func(msg))
                        if chat_list.page:
                            chat_list.update()
            except Exception as e:
                print("Poll error:", e)
            
            # Ждем 2 секунды перед следующим запросом
            await asyncio.sleep(2)

    # --- ЭКРАН ЧАТА ---
    def show_chat(chat_id, chat_title):
        nonlocal active_chat_id
        active_chat_id = chat_id # Отмечаем текущий активный чат
        
        page.clean()
        page.overlay.clear()
        page.vertical_alignment = ft.MainAxisAlignment.START

        chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
        all_messages = []
        seen_messages = set()
        
        new_message = ft.TextField(hint_text="Сообщение...", expand=True, on_submit=lambda e: send_click(e))
        send_button = ft.Button("Отправить")

        def create_bubble(data):
            is_own = (data.get('email') == current_email) or (data.get('email') is None and data.get('user') == current_name)
            try:
                time_str = datetime.datetime.fromisoformat(data.get('timestamp', '')).strftime("%H:%M")
            except:
                time_str = ""

            if page.theme_mode == ft.ThemeMode.DARK:
                bg = "#FFA500" if is_own else "#1C2541"
                txt_color = "black" if is_own else "white"
                border = None if is_own else ft.Border.all(1, "#FFA500")
            else:
                bg = "#5A67D8" if is_own else "white"
                txt_color = "white" if is_own else "black"
                border = ft.Border.all(1, "#9F7AEA") if not is_own else None

            bubble = ft.Container(
                content=ft.Column([
                    ft.Text(data.get('user', 'Гость'), size=12, weight=ft.FontWeight.BOLD, color=txt_color),
                    ft.Text(data.get('text', ''), size=16, color=txt_color),
                    ft.Text(time_str, size=10, color=txt_color, opacity=0.8)
                ], spacing=2),
                bgcolor=bg, border=border, border_radius=15, padding=10
            )
            return ft.Row([bubble], alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START)

        def refresh_chat_list():
            chat_list.controls.clear()
            for msg in all_messages:
                chat_list.controls.append(create_bubble(msg))
            if chat_list.page:
                chat_list.update()

        theme_btn = ft.IconButton(
            icon=ft.Icons.LIGHT_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.DARK_MODE
        )

        def toggle_theme(e):
            if page.theme_mode == ft.ThemeMode.DARK:
                page.theme_mode = ft.ThemeMode.LIGHT
                theme_btn.icon = ft.Icons.DARK_MODE
            else:
                page.theme_mode = ft.ThemeMode.DARK
                theme_btn.icon = ft.Icons.LIGHT_MODE
            page.update()
            refresh_chat_list()

        theme_btn.on_click = toggle_theme

        name_field = ft.TextField(label="Новое имя", value=current_name)
        pass_field = ft.TextField(label="Новый пароль", password=True, can_reveal_password=True)
        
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
                    page.snack_bar = ft.SnackBar(ft.Text("Имя обновлено!"))
                    page.snack_bar.open = True
                except Exception as ex:
                    page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка: {ex}"))
                    page.snack_bar.open = True

            if new_pass:
                try:
                    auth.change_password(user_info['idToken'], new_pass)
                    page.snack_bar = ft.SnackBar(ft.Text("Пароль обновлен!"))
                    page.snack_bar.open = True
                except Exception as ex:
                    page.snack_bar = ft.SnackBar(ft.Text("Ошибка пароля"))
                    page.snack_bar.open = True

            settings_dialog.open = False
            page.update()

        settings_dialog = ft.AlertDialog(
            title=ft.Text("Настройки аккаунта"),
            content=ft.Column([name_field, pass_field], tight=True, spacing=15),
            actions=[
                ft.TextButton("Закрыть", on_click=close_settings),
                ft.Button("Сохранить", on_click=save_settings)
            ]
        )

        def open_settings(e):
            if settings_dialog not in page.overlay:
                page.overlay.append(settings_dialog)
            settings_dialog.open = True
            page.update()

        def send_click(e):
            text = new_message.value.strip()
            if not text:
                return
            
            data = {
                "user": current_name,
                "email": current_email,
                "text": text,
                "timestamp": datetime.datetime.now().isoformat()
            }

            if chat_id == "global":
                db.child("messages").push(data)
            else:
                dm_key = "_".join(sorted([current_uid, chat_id]))
                db.child("dms").child(dm_key).child("messages").push(data)
                
            new_message.value = ""
            page.update()

        send_button.on_click = send_click

        def logout_click(e):
            nonlocal active_chat_id
            active_chat_id = None # Останавливаем цикл
            show_login()

        leading_icon = ft.IconButton(
            icon=ft.Icons.ARROW_BACK, 
            on_click=lambda e: show_chat("global", "Общий чат"),
            visible=(chat_id != "global")
        )

        app_bar = ft.Row([
            leading_icon,
            ft.Text(chat_title, size=18, weight=ft.FontWeight.BOLD, expand=True),
            ft.Row([
                ft.IconButton(icon=ft.Icons.SEARCH, on_click=open_search_dialog, tooltip="Найти человека"),
                theme_btn,
                ft.IconButton(icon=ft.Icons.SETTINGS, on_click=open_settings),
                ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout_click)
            ])
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        page.add(
            ft.SafeArea(
                content=ft.Column([
                    app_bar, 
                    ft.Divider(height=1), 
                    chat_list, 
                    ft.Row([new_message, send_button])
                ], expand=True),
                expand=True
            )
        )
        page.update()

        # Определяем путь к базе
        if chat_id == "global":
            db_path = db.child("messages")
        else:
            dm_key = "_".join(sorted([current_uid, chat_id]))
            db_path = db.child("dms").child(dm_key).child("messages")

        # Запускаем асинхронный цикл опроса
        page.run_task(poll_messages, chat_id, db_path, chat_list, all_messages, seen_messages, create_bubble)

    # --- ПРОВЕРКА ОБНОВЛЕНИЙ И ТЕХРАБОТ ---
    def check_app_status(message=None):
        try:
            val_maint = db.child("settings").child("maintenance").get().val()
            if val_maint == 1 or val_maint == "1":
                show_maintenance()
                return

            latest_ver = db.child("settings").child("latest_version").get().val()
            apk_url = db.child("settings").child("apk_url").get().val()

            if latest_ver:
                latest_ver = int(latest_ver)
                diff = latest_ver - CURRENT_VERSION
                
                if diff >= 3:
                    show_outdated()
                    return
                elif diff > 0 and message is None and apk_url:
                    page.snack_bar = ft.SnackBar(
                        content=ft.Row([
                            ft.Text("Доступна новая версия!"),
                            ft.TextButton("Скачать", on_click=lambda e: page.launch_url(apk_url))
                        ])
                    )
                    page.snack_bar.open = True
                    page.update()

            if message is None:
                show_login()
                
        except Exception as e:
            print(f"Status check failed: {e}")
            if message is None:
                show_login()

    check_app_status()

if __name__ == "__main__":
    ft.run(main)
