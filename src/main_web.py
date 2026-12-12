import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import flet as ft
import datetime
import asyncio
import json
import sys
from pyodide.http import pyfetch

# Подключаем localStorage браузера (только для веба)
if sys.platform == "emscripten":
    from js import localStorage
else:
    localStorage = None

API_KEY = "AIzaSyB4Ari33PZQhU0DUFU_yiqzFc5VwGnmbTI"
DB_URL = "https://messenger-8b3b0-default-rtdb.europe-west1.firebasedatabase.app"
CURRENT_VERSION = 1

def main(page: ft.Page):
    page.title = "Flet Messenger Web"
    page.padding = 10
    page.dark_theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#FFA500", secondary="#FF8C00", surface="#0B132B", on_surface="white"))
    page.theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#5A67D8", secondary="#9F7AEA", surface="#F0F2F5", on_surface="black"))
    page.theme_mode = ft.ThemeMode.DARK

    user_info, current_email, current_uid, current_name, active_chat_id = None, "", "", "", None
    is_maintenance = False

    # --- РАБОТА С СЕССИЕЙ ---
    def save_session(refresh_token, email, uid, name):
        if localStorage:
            data = {"refreshToken": refresh_token, "email": email, "uid": uid, "name": name}
            localStorage.setItem("flet_messenger_session", json.dumps(data))

    def load_session():
        if localStorage:
            data = localStorage.getItem("flet_messenger_session")
            if data:
                return json.loads(data)
        return None

    def clear_session():
        if localStorage:
            localStorage.removeItem("flet_messenger_session")

    # --- СЕТЕВЫЕ ЗАПРОСЫ ---
    async def post_req(url, data):
        if is_maintenance: raise Exception("Идут технические работы")
        res = await pyfetch(url, method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(data))
        return res

    async def get_req(url):
        if is_maintenance: raise Exception("Идут технические работы")
        res = await pyfetch(url, method="GET")
        return res

    async def put_req(url, data):
        if is_maintenance: raise Exception("Идут технические работы")
        res = await pyfetch(url, method="PUT", headers={"Content-Type": "application/json"}, body=json.dumps(data))
        return res

    # --- ЭКРАН ТЕХНИЧЕСКИХ РАБОТ ---
    def show_maintenance():
        nonlocal active_chat_id, is_maintenance
        is_maintenance = True
        active_chat_id = None
        page.clean()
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

    # --- ЭКРАН АВТОРИЗАЦИИ ---
    def show_login(error_msg=None):
        nonlocal is_maintenance
        is_maintenance = False
        page.clean()
        email_input = ft.TextField(label="Email", width=300)
        pass_input = ft.TextField(label="Пароль", password=True, can_reveal_password=True, width=300)
        
        loading_ring = ft.ProgressRing(visible=False, width=40, height=40)
        btn_login = ft.Button("Войти", width=140, height=45)
        btn_register = ft.Button("Регистрация", width=140, height=45)

        error_banner = ft.Container(
            content=ft.Text(error_msg if error_msg else "", color=ft.Colors.WHITE, text_align=ft.TextAlign.CENTER, size=14),
            bgcolor=ft.Colors.RED_400, padding=10, border_radius=8,
            visible=bool(error_msg), width=300
        )

        def show_error(msg):
            error_banner.content.value = msg
            error_banner.visible = True
            page.update()

        async def do_login(e):
            nonlocal user_info, current_email, current_uid, current_name
            try:
                res = await post_req(f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}", {"email": email_input.value, "password": pass_input.value, "returnSecureToken": True})
                if res.status != 200:
                    err = await res.json()
                    code = err.get("error", {}).get("message", "")
                    if code == "USER_DISABLED": raise Exception("Аккаунт заблокирован, обратитесь к администратору!")
                    elif code in ["INVALID_PASSWORD", "EMAIL_NOT_FOUND", "INVALID_LOGIN_CREDENTIALS"]: raise Exception("Неверный email или пароль")
                    else: raise Exception(f"Ошибка: {code}")
                
                data = await res.json()
                user_info = data
                current_email = data['email']
                current_uid = data['localId']
                
                u_res = await get_req(f"{DB_URL}/users/{current_uid}.json")
                u_data = await u_res.json()
                current_name = u_data["display_name"] if u_data and "display_name" in u_data else current_email.split("@")[0]
                
                save_session(data['refreshToken'], current_email, current_uid, current_name)
                show_chat("global", "Общий чат")
            except Exception as ex:
                show_error(str(ex))
            finally:
                if loading_ring.page is not None:
                    loading_ring.visible = False
                    btn_login.disabled = False
                    btn_register.disabled = False
                    email_input.disabled = False
                    pass_input.disabled = False
                    page.update()

        async def do_register(e):
            nonlocal user_info, current_email, current_uid, current_name
            try:
                res = await post_req(f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={API_KEY}", {"email": email_input.value, "password": pass_input.value, "returnSecureToken": True})
                if res.status != 200: raise Exception((await res.json()).get("error", {}).get("message", "Ошибка регистрации"))
                
                data = await res.json()
                user_info = data
                current_email = data['email']
                current_uid = data['localId']
                current_name = current_email.split("@")[0]
                
                await put_req(f"{DB_URL}/users/{current_uid}.json", {"display_name": current_name})
                save_session(data['refreshToken'], current_email, current_uid, current_name)
                show_chat("global", "Общий чат")
            except Exception as ex:
                show_error(str(ex))
            finally:
                if loading_ring.page is not None:
                    loading_ring.visible = False
                    btn_login.disabled = False
                    btn_register.disabled = False
                    email_input.disabled = False
                    pass_input.disabled = False
                    page.update()

        def login_click(e):
            error_banner.visible = False; loading_ring.visible = True; btn_login.disabled = True; btn_register.disabled = True; email_input.disabled = True; pass_input.disabled = True; page.update(); page.run_task(do_login, e)

        def register_click(e):
            error_banner.visible = False; loading_ring.visible = True; btn_login.disabled = True; btn_register.disabled = True; email_input.disabled = True; pass_input.disabled = True; page.update(); page.run_task(do_register, e)

        btn_login.on_click = login_click
        btn_register.on_click = register_click

        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("Вход в Messenger", size=28, weight=ft.FontWeight.BOLD), ft.Container(height=20), email_input, ft.Container(height=10), pass_input, ft.Container(height=10), error_banner, ft.Container(height=10), ft.Row([btn_login, btn_register], alignment=ft.MainAxisAlignment.CENTER), ft.Container(height=20), loading_ring], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    async def check_session():
        if is_maintenance: return False
        try:
            res = await post_req(f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={API_KEY}", {"idToken": user_info['idToken']})
            if res.status != 200: return False
            data = await res.json()
            if "users" not in data or len(data["users"]) == 0: return False
            if data["users"][0].get("disabled", False): return False
            return True
        except: return False

    async def poll_messages(chat_id, db_path, chat_list, all_messages, create_bubble_func):
        nonlocal active_chat_id
        while active_chat_id == chat_id and not is_maintenance:
            try:
                if not await check_session():
                    active_chat_id = None
                    clear_session()
                    show_login("Сессия устарела, зайдите еще раз!")
                    return
                res = await get_req(f"{db_path}.json")
                data = await res.json()
                if data and isinstance(data, dict) and "text" not in data:
                    all_messages.clear()
                    sorted_msgs = sorted(data.values(), key=lambda x: x.get('timestamp', ''))
                    for msg in sorted_msgs:
                        if isinstance(msg, dict) and "text" in msg: all_messages.append(msg)
                    chat_list.controls.clear()
                    for msg in all_messages: chat_list.controls.append(create_bubble_func(msg))
                    if chat_list.page: chat_list.update()
            except Exception as e: 
                print("Poll error:", e)
            await asyncio.sleep(2)

    def show_chat(chat_id, chat_title):
        nonlocal active_chat_id, current_name
        if is_maintenance: return
        active_chat_id = chat_id
        page.clean()
        page.vertical_alignment = ft.MainAxisAlignment.START

        chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
        all_messages = []
        new_message = ft.TextField(hint_text="Сообщение...", expand=True)
        send_button = ft.Button("Отправить")

        def create_bubble(data):
            is_own = (data.get('email') == current_email)
            try: time_str = datetime.datetime.fromisoformat(data.get('timestamp', '')).strftime("%H:%M")
            except: time_str = ""
            bg, txt_color, border = ("#FFA500", "black", None) if is_own else ("#1C2541", "white", ft.Border.all(1, "#FFA500")) if page.theme_mode == ft.ThemeMode.DARK else ("#5A67D8", "white", None) if is_own else ("white", "black", ft.Border.all(1, "#9F7AEA"))
            return ft.Row([ft.Container(content=ft.Column([ft.Text(data.get('user', 'Гость'), size=12, weight=ft.FontWeight.BOLD, color=txt_color), ft.Text(data.get('text', ''), size=16, color=txt_color), ft.Text(time_str, size=10, color=txt_color, opacity=0.8)], spacing=2), bgcolor=bg, border=border, border_radius=15, padding=10)], alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START)

        # --- НАСТРОЙКИ ---
        name_field = ft.TextField(label="Новое имя", value=current_name)
        pass_field = ft.TextField(label="Новый пароль", password=True, can_reveal_password=True)
        settings_dialog = ft.AlertDialog(title=ft.Text("Настройки аккаунта"), content=ft.Column([name_field, pass_field], tight=True, spacing=15), actions=[])
        
        def close_settings(e): settings_dialog.open = False; page.update()
        
        async def save_settings(e):
            nonlocal current_name
            try:
                if name_field.value.strip():
                    await put_req(f"{DB_URL}/users/{current_uid}.json", {"display_name": name_field.value.strip()})
                    current_name = name_field.value.strip()
                    # Обновляем имя в сохраненной сессии
                    session = load_session()
                    if session:
                        session["name"] = current_name
                        save_session(session["refreshToken"], session["email"], session["uid"], current_name)
                    page.snack_bar = ft.SnackBar(ft.Text("Имя обновлено!")); page.snack_bar.open = True
                if pass_field.value.strip():
                    res = await post_req(f"https://identitytoolkit.googleapis.com/v1/accounts:update?key={API_KEY}", {"idToken": user_info['idToken'], "password": pass_field.value.strip()})
                    if res.status == 200: page.snack_bar = ft.SnackBar(ft.Text("Пароль обновлен!")); page.snack_bar.open = True
                    else: raise Exception((await res.json()).get("error", {}).get("message", "Ошибка пароля"))
            except Exception as ex: page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка: {ex}")); page.snack_bar.open = True
            settings_dialog.open = False; page.update()

        def save_click(e): page.run_task(save_settings, e)
        settings_dialog.actions = [ft.TextButton("Закрыть", on_click=close_settings), ft.Button("Сохранить", on_click=save_click)]
        
        def open_settings(e):
            if settings_dialog not in page.overlay: page.overlay.append(settings_dialog)
            settings_dialog.open = True; page.update()

        # --- ПОИСК ---
        def open_search_dialog(e):
            search_input = ft.TextField(label="Введите никнейм", width=250)
            results_list = ft.Column(spacing=5, scroll=ft.ScrollMode.AUTO, visible=False)
            search_dialog = ft.AlertDialog(title=ft.Text("Найти собеседника", size=18), content=ft.Container(content=ft.Column([search_input, ft.Row([ft.Button("Найти"), ft.TextButton("Закрыть")], alignment=ft.MainAxisAlignment.CENTER), ft.Container(content=results_list, padding=ft.Padding.only(top=10))], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER), width=280), content_padding=ft.Padding.all(15))
            
            def close_search(e): search_dialog.open = False; page.update()
            def start_dm(uid, name): search_dialog.open = False; page.update(); show_chat(uid, name)

            async def do_search(e):
                query = search_input.value.strip().lower(); results_list.controls.clear()
                if not query: results_list.visible = False; page.update(); return
                try:
                    res = await get_req(f"{DB_URL}/users.json")
                    all_users = await res.json()
                    if all_users:
                        for uid, data in all_users.items():
                            if uid != current_uid and query in data.get("display_name", "").lower():
                                results_list.controls.append(ft.ListTile(title=ft.Text(data.get("display_name", "Неизвестный")), on_click=lambda e, u=uid, n=data.get("display_name"): start_dm(u, n)))
                    if not results_list.controls: results_list.controls.append(ft.Text("Ничего не найдено", text_align=ft.TextAlign.CENTER, width=250))
                    results_list.visible = True
                except Exception as ex: results_list.controls.append(ft.Text(f"Ошибка: {ex}")); results_list.visible = True
                page.update()

            def search_click(e): page.run_task(do_search, e)
            search_dialog.content.content.controls[1].controls[0].on_click = search_click
            search_dialog.content.content.controls[1].controls[1].on_click = close_search
            
            if search_dialog not in page.overlay: page.overlay.append(search_dialog)
            search_dialog.open = True; page.update()

        # --- ТЕМА ---
        theme_btn = ft.IconButton(icon=ft.Icons.LIGHT_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.DARK_MODE)
        def toggle_theme(e):
            page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
            theme_btn.icon = ft.Icons.DARK_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.LIGHT_MODE
            page.update()
            chat_list.controls.clear()
            for msg in all_messages: chat_list.controls.append(create_bubble(msg))
            chat_list.update()
        theme_btn.on_click = toggle_theme

        async def do_send(e):
            if not new_message.value.strip(): return
            try:
                data = {"user": current_name, "email": current_email, "text": new_message.value.strip(), "timestamp": datetime.datetime.now().isoformat()}
                if chat_id == "global": await post_req(f"{DB_URL}/messages.json", data)
                else: await post_req(f"{DB_URL}/dms/{'_'.join(sorted([current_uid, chat_id]))}/messages.json", data)
                new_message.value = ""; page.update()
            except Exception as ex:
                page.snack_bar = ft.SnackBar(ft.Text(f"Не отправлено: {ex}"), bgcolor=ft.Colors.RED_400)
                page.snack_bar.open = True
                page.update()
        
        def send_click(e): page.run_task(do_send, e)
        send_button.on_click = send_click
        new_message.on_submit = send_click

        def logout_click(e):
            nonlocal active_chat_id
            active_chat_id = None
            clear_session() # Очищаем сессию при выходе
            show_login()

        app_bar = ft.Row([
            ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda e: show_chat("global", "Общий чат"), visible=(chat_id != "global")),
            ft.Text(chat_title, size=18, weight=ft.FontWeight.BOLD, expand=True),
            ft.Row([
                ft.IconButton(icon=ft.Icons.SEARCH, on_click=open_search_dialog, tooltip="Найти человека"),
                theme_btn,
                ft.IconButton(icon=ft.Icons.SETTINGS, on_click=open_settings),
                ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout_click)
            ])
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        page.add(ft.SafeArea(content=ft.Column([app_bar, ft.Divider(height=1), chat_list, ft.Row([new_message, send_button])], expand=True), expand=True))
        page.update()

        db_path = f"{DB_URL}/messages" if chat_id == "global" else f"{DB_URL}/dms/{'_'.join(sorted([current_uid, chat_id]))}/messages"
        page.run_task(poll_messages, chat_id, db_path, chat_list, all_messages, create_bubble)

    # --- ИНИЦИАЛИЗАЦИЯ И АВТОВХОД ---
    async def init_app():
        nonlocal user_info, current_email, current_uid, current_name
        
        # 1. Проверка техработ
        try:
            res = await pyfetch(f"{DB_URL}/settings/maintenance.json", method="GET")
            val = await res.json()
            if val == 1 or val == "1":
                show_maintenance()
                return
        except: pass
        
        # 2. Проверка сохраненной сессии
        session = load_session()
        if session:
            try:
                # Обновляем токен, чтобы сессия не истекала через час
                res = await post_req(f"https://securetoken.googleapis.com/v1/token?key={API_KEY}", {
                    "grant_type": "refresh_token",
                    "refresh_token": session["refreshToken"]
                })
                if res.status == 200:
                    data = await res.json()
                    user_info = {"idToken": data["id_token"]}
                    current_email = session["email"]
                    current_uid = session["uid"]
                    current_name = session["name"]
                    show_chat("global", "Общий чат")
                    return
            except: pass
            # Если токен протух или аккаунт удален - очищаем и идем на вход
            clear_session()
        
        show_login()

    page.run_task(init_app)

if __name__ == "__main__":
    ft.run(main)
