import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import flet as ft
import datetime
import asyncio
import json
import sys
from pyodide.http import pyfetch

# Безопасное подключение localStorage
storage = None
if sys.platform == "emscripten":
    import js
    try: storage = js.localStorage
    except Exception:
        try: storage = js.window.localStorage
        except Exception: pass

API_KEY = "AIzaSyB4Ari33PZQhU0DUFU_yiqzFc5VwGnmbTI"
DB_URL = "https://messenger-8b3b0-default-rtdb.europe-west1.firebasedatabase.app"
CURRENT_VERSION = 1

def main(page: ft.Page):
    page.title = "Flet Messenger Web v3"
    page.padding = 0
    page.dark_theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#FFA500", secondary="#FF8C00", surface="#0B132B", on_surface="white"))
    page.theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#5A67D8", secondary="#9F7AEA", surface="#F0F2F5", on_surface="black"))
    page.theme_mode = ft.ThemeMode.DARK

    user_info, current_email, current_uid, current_name, active_chat_id = None, "", "", "", None
    is_maintenance = False

    # --- СЕССИЯ ---
    def save_session(refresh_token, email, uid, name):
        if storage:
            data = {"refreshToken": refresh_token, "email": email, "uid": uid, "name": name}
            storage.setItem("flet_messenger_session", json.dumps(data))

    def load_session():
        if storage:
            data = storage.getItem("flet_messenger_session")
            if data: return json.loads(data)
        return None

    def clear_session():
        if storage: storage.removeItem("flet_messenger_session")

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

    # --- ЭКРАН ТЕХРАБОТ ---
    def show_maintenance():
        nonlocal active_chat_id, is_maintenance
        is_maintenance = True
        active_chat_id = None
        page.clean()
        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("🛠️", size=80), ft.Text("Технические работы.", size=28, weight=ft.FontWeight.BOLD), ft.Text("Скоро все починим!", size=20)], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    # --- ЭКРАН ВХОДА ---
    def show_login(error_msg=None):
        nonlocal is_maintenance
        is_maintenance = False
        page.clean()
        page.padding = 10
        
        email_input = ft.TextField(label="Email", width=300)
        pass_input = ft.TextField(label="Пароль", password=True, can_reveal_password=True, width=300)
        
        loading_ring = ft.ProgressRing(visible=False, width=40, height=40)
        btn_login = ft.Button("Войти", width=140, height=45)
        btn_register = ft.Button("Регистрация", width=140, height=45)

        error_banner = ft.Container(
            content=ft.Text(error_msg if error_msg else "", color=ft.Colors.WHITE, text_align=ft.TextAlign.CENTER, size=14),
            bgcolor=ft.Colors.RED_400, padding=10, border_radius=8, visible=bool(error_msg), width=300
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
                user_info, current_email, current_uid = data, data['email'], data['localId']
                
                u_res = await get_req(f"{DB_URL}/users/{current_uid}.json")
                u_data = await u_res.json()
                current_name = u_data["display_name"] if u_data and "display_name" in u_data else current_email.split("@")[0]
                
                save_session(data['refreshToken'], current_email, current_uid, current_name)
                build_main_layout()
            except Exception as ex:
                show_error(str(ex))
            finally:
                if loading_ring.page is not None:
                    loading_ring.visible = False; btn_login.disabled = False; btn_register.disabled = False; email_input.disabled = False; pass_input.disabled = False; page.update()

        async def do_register(e):
            nonlocal user_info, current_email, current_uid, current_name
            try:
                res = await post_req(f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={API_KEY}", {"email": email_input.value, "password": pass_input.value, "returnSecureToken": True})
                if res.status != 200: raise Exception((await res.json()).get("error", {}).get("message", "Ошибка регистрации"))
                
                data = await res.json()
                user_info, current_email, current_uid = data, data['email'], data['localId']
                current_name = current_email.split("@")[0]
                
                await put_req(f"{DB_URL}/users/{current_uid}.json", {"display_name": current_name})
                save_session(data['refreshToken'], current_email, current_uid, current_name)
                build_main_layout()
            except Exception as ex:
                show_error(str(ex))
            finally:
                if loading_ring.page is not None:
                    loading_ring.visible = False; btn_login.disabled = False; btn_register.disabled = False; email_input.disabled = False; pass_input.disabled = False; page.update()

        btn_login.on_click = lambda e: (loading_ring.update(), page.run_task(do_login, e))
        btn_register.on_click = lambda e: (loading_ring.update(), page.run_task(do_register, e))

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

    # --- ОСНОВНОЙ МАКЕТ ---
    def build_main_layout():
        page.clean()
        page.padding = 0

        sidebar = ft.Column(width=260, spacing=0)
        chat_area = ft.Container(expand=True)
        
        active_chat_title = ft.Text("Общий чат", size=18, weight=ft.FontWeight.BOLD, expand=True)
        chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
        new_message = ft.TextField(hint_text="Сообщение...", expand=True, border_radius=20)
        send_button = ft.IconButton(icon=ft.Icons.SEND, icon_color=ft.Colors.BLUE)

        def create_bubble(data):
            is_own = (data.get('email') == current_email)
            try: time_str = datetime.datetime.fromisoformat(data.get('timestamp', '')).strftime("%H:%M")
            except: time_str = ""
            bg, txt_color, border = ("#FFA500", "black", None) if is_own else ("#1C2541", "white", ft.Border.all(1, "#FFA500")) if page.theme_mode == ft.ThemeMode.DARK else ("#5A67D8", "white", None) if is_own else ("white", "black", ft.Border.all(1, "#9F7AEA"))
            return ft.Row([ft.Container(content=ft.Column([ft.Text(data.get('user', 'Гость'), size=12, weight=ft.FontWeight.BOLD, color=txt_color), ft.Text(data.get('text', ''), size=16, color=txt_color), ft.Text(time_str, size=10, color=txt_color, opacity=0.8)], spacing=2), bgcolor=bg, border=border, border_radius=15, padding=10)], alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START)

        async def load_chats_sidebar():
            sidebar.controls.clear()
            
            # Шапка сайдбара
            sidebar.controls.append(ft.Container(
                content=ft.Column([
                    ft.Text(current_name, size=20, weight=ft.FontWeight.BOLD),
                    ft.Row([
                        ft.IconButton(icon=ft.Icons.SEARCH, on_click=open_search_dialog, tooltip="Поиск"),
                        ft.IconButton(icon=ft.Icons.LIGHT_MODE if page.theme_mode == ft.ThemeMode.DARK else ft.Icons.DARK_MODE, on_click=lambda e: page.run_task(toggle_theme)),
                        ft.IconButton(icon=ft.Icons.SETTINGS, on_click=open_settings),
                        ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, spacing=0)
                ]),
                padding=15, bgcolor=ft.Colors.with_opacity(0.05, ft.Colors.WHITE) if page.theme_mode == ft.ThemeMode.DARK else ft.Colors.with_opacity(0.05, ft.Colors.BLACK)
            ))

            # Кнопка общего чата
            def go_global(e): page.run_task(switch_chat, "global", "Общий чат")
            sidebar.controls.append(ft.ListTile(
                leading=ft.Icon(ft.Icons.GROUPS),
                title=ft.Text("Общий чат"),
                bgcolor=ft.Colors.BLUE_900 if active_chat_id == "global" and page.theme_mode == ft.ThemeMode.DARK else (ft.Colors.BLUE_100 if active_chat_id == "global" else None),
                on_click=go_global
            ))
            
            sidebar.controls.append(ft.Divider(height=1))

            # Загружаем ЛС
            try:
                res = await get_req(f"{DB_URL}/dms.json")
                dms_data = await res.json()
                u_res = await get_req(f"{DB_URL}/users.json")
                all_users = await u_res.json() or {}

                if dms_data:
                    for dm_key, msgs in dms_data.items():
                        if current_uid in dm_key:
                            other_uid = dm_key.replace(current_uid, "").replace("_", "")
                            if other_uid:
                                other_name = all_users.get(other_uid, {}).get("display_name", "Неизвестный")
                                def go_dm(e, u=other_uid, n=other_name): page.run_task(switch_chat, u, n)
                                
                                is_active = (active_chat_id == other_uid)
                                bg_col = ft.Colors.BLUE_900 if is_active and page.theme_mode == ft.ThemeMode.DARK else (ft.Colors.BLUE_100 if is_active else None)

                                sidebar.controls.append(ft.ListTile(
                                    leading=ft.CircleAvatar(content=ft.Text(other_name[0].upper() if other_name else "?")),
                                    title=ft.Text(other_name),
                                    bgcolor=bg_col,
                                    on_click=go_dm
                                ))
            except Exception as ex:
                print("Ошибка загрузки сайдбара:", ex)

            sidebar.update()

        async def switch_chat(chat_id, title):
            nonlocal active_chat_id
            active_chat_id = chat_id
            active_chat_title.value = title
            chat_list.controls.clear()
            chat_list.update()
            
            await load_chats_sidebar()
            
            db_path = f"{DB_URL}/messages" if chat_id == "global" else f"{DB_URL}/dms/{'_'.join(sorted([current_uid, chat_id]))}/messages"
            page.run_task(poll_messages, chat_id, db_path)

        async def poll_messages(chat_id, db_path):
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
                        sorted_msgs = sorted(data.values(), key=lambda x: x.get('timestamp', ''))
                        chat_list.controls.clear()
                        for msg in sorted_msgs:
                            if isinstance(msg, dict) and "text" in msg: 
                                chat_list.controls.append(create_bubble(msg))
                        if chat_list.page: chat_list.update()
                except Exception as e: 
                    pass
                await asyncio.sleep(2)

        async def do_send(e):
            if not new_message.value.strip(): return
            try:
                data = {"user": current_name, "email": current_email, "text": new_message.value.strip(), "timestamp": datetime.datetime.now().isoformat()}
                if active_chat_id == "global": await post_req(f"{DB_URL}/messages.json", data)
                else: await post_req(f"{DB_URL}/dms/{'_'.join(sorted([current_uid, active_chat_id]))}/messages.json", data)
                new_message.value = ""; page.update()
            except Exception as ex:
                print("Send error", ex)
        
        send_button.on_click = lambda e: page.run_task(do_send, e)
        new_message.on_submit = lambda e: page.run_task(do_send, e)

        async def toggle_theme():
            page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
            page.update()
            await load_chats_sidebar()
            page.run_task(switch_chat, active_chat_id, active_chat_title.value)

        def logout(e):
            nonlocal active_chat_id
            active_chat_id = None
            clear_session()
            show_login()

        # --- ПОИСК ---
        def open_search_dialog(e):
            search_input = ft.TextField(label="Введите никнейм", width=250)
            results_list = ft.Column(spacing=5, scroll=ft.ScrollMode.AUTO, visible=False)
            search_dialog = ft.AlertDialog(
                title=ft.Text("Найти собеседника", size=18), 
                content=ft.Container(content=ft.Column([search_input, ft.Row([ft.Button("Найти"), ft.TextButton("Закрыть")], alignment=ft.MainAxisAlignment.CENTER), ft.Container(content=results_list, padding=ft.Padding.only(top=10))], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER), width=280), 
                content_padding=ft.Padding.all(15)
            )
            
            def close_search(e): search_dialog.open = False; page.update()
            def start_dm(uid, name): search_dialog.open = False; page.update(); page.run_task(switch_chat, uid, name)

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

        # --- НАСТРОЙКИ ---
        def open_settings(e):
            name_field = ft.TextField(label="Новое имя", value=current_name)
            pass_field = ft.TextField(label="Новый пароль", password=True, can_reveal_password=True)
            
            settings_dialog = ft.AlertDialog(
                title=ft.Text("Настройки аккаунта"),
                content=ft.Column([name_field, pass_field], tight=True, spacing=15),
                actions=[]
            )
            
            def close_settings(e):
                settings_dialog.open = False
                page.update()
                
            async def save_settings(e):
                nonlocal current_name
                try:
                    if name_field.value.strip():
                        await put_req(f"{DB_URL}/users/{current_uid}.json", {"display_name": name_field.value.strip()})
                        current_name = name_field.value.strip()
                        session = load_session()
                        if session: save_session(session["refreshToken"], session["email"], session["uid"], current_name)
                        page.snack_bar = ft.SnackBar(ft.Text("Имя обновлено!")); page.snack_bar.open = True
                    if pass_field.value.strip():
                        res = await post_req(f"https://identitytoolkit.googleapis.com/v1/accounts:update?key={API_KEY}", {"idToken": user_info['idToken'], "password": pass_field.value.strip()})
                        if res.status == 200: page.snack_bar = ft.SnackBar(ft.Text("Пароль обновлен!")); page.snack_bar.open = True
                        else: raise Exception((await res.json()).get("error", {}).get("message", "Ошибка пароля"))
                except Exception as ex: 
                    page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка: {ex}")); page.snack_bar.open = True
                settings_dialog.open = False
                page.update()
                await load_chats_sidebar()

            def save_click(e): page.run_task(save_settings, e)
            settings_dialog.actions = [ft.TextButton("Закрыть", on_click=close_settings), ft.Button("Сохранить", on_click=save_click)]
            
            if settings_dialog not in page.overlay: page.overlay.append(settings_dialog)
            settings_dialog.open = True; page.update()

        # --- ВЕРСТКА ---
        chat_area.content = ft.Column([
            ft.Container(
                content=ft.Row([active_chat_title, ft.Icon(ft.Icons.MORE_VERT)]),
                padding=10, bgcolor=ft.Colors.with_opacity(0.05, ft.Colors.WHITE) if page.theme_mode == ft.ThemeMode.DARK else ft.Colors.with_opacity(0.05, ft.Colors.BLACK)
            ),
            chat_list,
            ft.Container(
                content=ft.Row([new_message, send_button]),
                padding=10
            )
        ], expand=True)

        page.add(ft.Row([sidebar, ft.VerticalDivider(width=1), chat_area], expand=True))
        page.update()

        page.run_task(switch_chat, "global", "Общий чат")

    # --- ИНИЦИАЛИЗАЦИЯ ---
    async def init_app():
        nonlocal user_info, current_email, current_uid, current_name
        
        try:
            res = await pyfetch(f"{DB_URL}/settings/maintenance.json", method="GET")
            if (await res.json()) in [1, "1"]:
                show_maintenance()
                return
        except: pass
        
        session = load_session()
        if session:
            try:
                res = await post_req(f"https://securetoken.googleapis.com/v1/token?key={API_KEY}", {"grant_type": "refresh_token", "refresh_token": session["refreshToken"]})
                if res.status == 200:
                    data = await res.json()
                    user_info = {"idToken": data["id_token"]}
                    current_email, current_uid, current_name = session["email"], session["uid"], session["name"]
                    build_main_layout()
                    return
            except: pass
            clear_session()
        
        show_login()

    page.run_task(init_app)

if __name__ == "__main__":
    ft.run(main)
