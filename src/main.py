import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import flet as ft
import datetime
import pyrebase
import json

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

try:
    if db.child("settings").get().val() is None:
        db.child("settings").set({"maintenance": 0, "latest_version": 1, "apk_url": "https://github.com/LevMinecraft/fluffy-disco/releases/latest"})
except: pass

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
            "INVALID_EMAIL": "Некорректный формат email."
        }
        return translations.get(error_msg, f"Ошибка: {error_msg}")
    except: return "Ошибка сети или неверные данные."

def main(page: ft.Page):
    page.title = "Flet Messenger"
    page.padding = 10
    page.dark_theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#FFA500", secondary="#FF8C00", surface="#0B132B", on_surface="white"))
    page.theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#5A67D8", secondary="#9F7AEA", surface="#F0F2F5", on_surface="black"))
    page.theme_mode = ft.ThemeMode.DARK

    user_info, current_email, current_uid, current_name, active_stream = None, "", "", "", None

    def show_maintenance():
        page.clean()
        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("🛠️", size=80), ft.Text("Технические работы.", size=28, weight=ft.FontWeight.BOLD), ft.Text("Скоро все починим!", size=20)], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    def show_outdated():
        page.clean()
        try: url = db.child("settings").child("apk_url").get().val() or "https://github.com/"
        except: url = "https://github.com/"
        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("⚠️", size=80), ft.Text("Версия устарела", size=28, weight=ft.FontWeight.BOLD), ft.Text("Установите обновление.", size=16), ft.Container(height=20), ft.Button("Скачать", on_click=lambda e: page.launch_url(url), width=250, height=50)], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    def show_login():
        page.clean()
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
                    current_name = user_data["display_name"] if user_data and "display_name" in user_data else current_email.split("@")[0]
                except: current_name = current_email.split("@")[0]
                show_chat("global", "Общий чат")
            except Exception as ex:
                page.snack_bar = ft.SnackBar(ft.Text(parse_firebase_error(ex)))
                page.snack_bar.open = True
                page.update()

        def register_click(e):
            try:
                user = auth.create_user_with_email_and_password(email_input.value, pass_input.value)
                db.child("users").child(user['localId']).set({"display_name": email_input.value.split("@")[0]})
                page.snack_bar = ft.SnackBar(ft.Text("Аккаунт создан! Теперь войдите."))
                page.snack_bar.open = True
                page.update()
            except Exception as ex:
                page.snack_bar = ft.SnackBar(ft.Text(parse_firebase_error(ex)))
                page.snack_bar.open = True
                page.update()

        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("Вход в Messenger", size=28, weight=ft.FontWeight.BOLD), ft.Container(height=20), email_input, ft.Container(height=10), pass_input, ft.Container(height=20), ft.Row([ft.Button("Войти", on_click=login_click, width=140, height=45), ft.Button("Регистрация", on_click=register_click, width=140, height=45)], alignment=ft.MainAxisAlignment.CENTER)], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    def open_search_dialog(e):
        search_input = ft.TextField(label="Введите никнейм", width=250)
        results_list = ft.Column(spacing=5, scroll=ft.ScrollMode.AUTO, visible=False)
        def close_search(e): search_dialog.open = False; page.update()
        def start_dm(uid, name): search_dialog.open = False; page.update(); show_chat(uid, name)
        def search_user(e):
            query = search_input.value.strip().lower()
            results_list.controls.clear()
            if not query: results_list.visible = False; page.update(); return
            try:
                all_users = db.child("users").get().val()
                if all_users:
                    for uid, data in all_users.items():
                        if uid != current_uid and query in data.get("display_name", "").lower():
                            results_list.controls.append(ft.ListTile(title=ft.Text(data.get("display_name", "Неизвестный")), on_click=lambda e, u=uid, n=data.get("display_name"): start_dm(u, n)))
                results_list.controls.append(ft.Text("Ничего не найдено", text_align=ft.TextAlign.CENTER, width=250)) if not results_list.controls else None
                results_list.visible = True
            except Exception as ex: results_list.controls.append(ft.Text(f"Ошибка: {ex}")); results_list.visible = True
            page.update()

        search_dialog = ft.AlertDialog(title=ft.Text("Найти собеседника", size=18), content=ft.Container(content=ft.Column([search_input, ft.Row([ft.Button("Найти", on_click=search_user, width=110), ft.TextButton("Закрыть", on_click=close_search)], alignment=ft.MainAxisAlignment.CENTER), ft.Container(content=results_list, padding=ft.Padding.only(top=10))], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER), width=280), content_padding=ft.Padding.all(15))
        if search_dialog not in page.overlay: page.overlay.append(search_dialog)
        search_dialog.open = True
        page.update()

    def show_chat(chat_id, chat_title):
        nonlocal active_stream
        page.clean()
        page.overlay.clear()
        page.vertical_alignment = ft.MainAxisAlignment.START

        chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
        new_message = ft.TextField(hint_text="Сообщение...", expand=True, on_submit=lambda e: send_click(e))
        send_button = ft.Button("Отправить")

        def create_bubble(data):
            is_own = (data.get('email') == current_email)
            try: time_str = datetime.datetime.fromisoformat(data.get('timestamp', '')).strftime("%H:%M")
            except: time_str = ""
            bg, txt_color, border = ("#FFA500", "black", None) if is_own else ("#1C2541", "white", ft.Border.all(1, "#FFA500")) if page.theme_mode == ft.ThemeMode.DARK else ("#5A67D8", "white", None) if is_own else ("white", "black", ft.Border.all(1, "#9F7AEA"))
            return ft.Row([ft.Container(content=ft.Column([ft.Text(data.get('user', 'Гость'), size=12, weight=ft.FontWeight.BOLD, color=txt_color), ft.Text(data.get('text', ''), size=16, color=txt_color), ft.Text(time_str, size=10, color=txt_color, opacity=0.8)], spacing=2), bgcolor=bg, border=border, border_radius=15, padding=10)], alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START)

        theme_btn = ft.IconButton(icon=ft.Icons.LIGHT_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.DARK_MODE)
        def toggle_theme(e):
            page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
            theme_btn.icon = ft.Icons.DARK_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.LIGHT_MODE
            page.update()
            chat_list.controls = [create_bubble(msg) for msg in all_messages]
            chat_list.update()
        theme_btn.on_click = toggle_theme

        name_field = ft.TextField(label="Новое имя", value=current_name)
        pass_field = ft.TextField(label="Новый пароль", password=True, can_reveal_password=True)
        def close_settings(e): settings_dialog.open = False; page.update()
        def save_settings(e):
            nonlocal current_name
            if name_field.value.strip():
                try: db.child("users").child(current_uid).child("display_name").set(name_field.value.strip()); current_name = name_field.value.strip(); page.snack_bar = ft.SnackBar(ft.Text("Имя обновлено!")); page.snack_bar.open = True
                except Exception as ex: page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка: {ex}")); page.snack_bar.open = True
            if pass_field.value.strip():
                try: auth.change_password(user_info['idToken'], pass_field.value.strip()); page.snack_bar = ft.SnackBar(ft.Text("Пароль обновлен!")); page.snack_bar.open = True
                except Exception as ex: page.snack_bar = ft.SnackBar(ft.Text("Ошибка пароля")); page.snack_bar.open = True
            settings_dialog.open = False; page.update()

        settings_dialog = ft.AlertDialog(title=ft.Text("Настройки аккаунта"), content=ft.Column([name_field, pass_field], tight=True, spacing=15), actions=[ft.TextButton("Закрыть", on_click=close_settings), ft.Button("Сохранить", on_click=save_settings)])
        def open_settings(e):
            if settings_dialog not in page.overlay: page.overlay.append(settings_dialog)
            settings_dialog.open = True; page.update()

        def send_click(e):
            if not new_message.value.strip(): return
            data = {"user": current_name, "email": current_email, "text": new_message.value.strip(), "timestamp": datetime.datetime.now().isoformat()}
            if chat_id == "global": db.child("messages").push(data)
            else: db.child("dms").child("_".join(sorted([current_uid, chat_id]))).child("messages").push(data)
            new_message.value = ""; page.update()
        send_button.on_click = send_click

        all_messages = []
        def on_message_added(message):
            if message["event"] == "put" and message["data"] is not None:
                data = message["data"]
                try:
                    if "text" in data: all_messages.append(data); chat_list.controls.append(create_bubble(data)); chat_list.update()
                    else:
                        all_messages.clear(); chat_list.controls.clear()
                        for k, v in sorted(data.items(), key=lambda x: x[1].get('timestamp', '')):
                            if isinstance(v, dict) and "text" in v: all_messages.append(v); chat_list.controls.append(create_bubble(v))
                        chat_list.update()
                except: pass

        def logout_click(e):
            if active_stream:
                try: active_stream.close()
                except: pass
            show_login()

        app_bar = ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda e: show_chat("global", "Общий чат"), visible=(chat_id != "global")), ft.Text(chat_title, size=18, weight=ft.FontWeight.BOLD, expand=True), ft.Row([ft.IconButton(icon=ft.Icons.SEARCH, on_click=open_search_dialog), theme_btn, ft.IconButton(icon=ft.Icons.SETTINGS, on_click=open_settings), ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout_click)])], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        page.add(ft.SafeArea(content=ft.Column([app_bar, ft.Divider(height=1), chat_list, ft.Row([new_message, send_button])], expand=True), expand=True))
        page.update()

        if active_stream:
            try: active_stream.close()
            except: pass
        
        if chat_id == "global": active_stream = db.child("messages").stream(on_message_added)
        else: active_stream = db.child("dms").child("_".join(sorted([current_uid, chat_id]))).child("messages").stream(on_message_added)

    def check_app_status(message=None):
        try:
            if db.child("settings").child("maintenance").get().val() == 1: show_maintenance(); return
            latest_ver = db.child("settings").child("latest_version").get().val()
            if latest_ver:
                diff = int(latest_ver) - CURRENT_VERSION
                if diff >= 3: show_outdated(); return
                elif diff > 0 and message is None:
                    page.snack_bar = ft.SnackBar(content=ft.Row([ft.Text("Доступна новая версия!"), ft.TextButton("Скачать", on_click=lambda e: page.launch_url(db.child("settings").child("apk_url").get().val() or ""))])); page.snack_bar.open = True; page.update()
            if message is None: show_login()
        except: 
            if message is None: show_login()

    check_app_status()

if __name__ == "__main__":
    ft.run(main)
