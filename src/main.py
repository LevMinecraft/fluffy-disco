# -*- coding: utf-8 -*-
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import flet as ft
import datetime
import asyncio
import requests
import json

API_KEY = "AIzaSyB4Ari33PZQhU0DUFU_yiqzFc5VwGnmbTI"
DB_URL = "https://messenger-8b3b0-default-rtdb.europe-west1.firebasedatabase.app"
CURRENT_VERSION = 1
APP_VERSION = "1.0.0"
UPDATE_URL = "https://github.com/LevMinecraft/fluffy-disco/releases/latest/download/messenger.apk"

def main(page: ft.Page):
    page.title = "Aiva"
    page.padding = 0
    page.dark_theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#FFA500", secondary="#FF8C00", surface="#0B132B", on_surface="white"))
    page.theme = ft.Theme(color_scheme=ft.ColorScheme(primary="#5A67D8", secondary="#9F7AEA", surface="#F0F2F5", on_surface="black"))
    page.theme_mode = ft.ThemeMode.DARK

    user_info, current_email, current_uid, current_name, active_chat_id = None, "", "", "", None
    is_maintenance = False

    def post_req(url, data): return requests.post(url, json=data)
    def get_req(url): return requests.get(url)
    def put_req(url, data): return requests.put(url, json=data)

    def save_session(token, email, uid, name):
        try: page.client_storage.set("flet_messenger_session", json.dumps({"token": token, "email": email, "uid": uid, "name": name}))
        except Exception: pass

    def load_session():
        try:
            data = page.client_storage.get("flet_messenger_session")
            if data: return json.loads(data)
        except Exception: pass
        return None

    def clear_session():
        try: page.client_storage.remove("flet_messenger_session")
        except Exception: pass

    def show_maintenance():
        nonlocal active_chat_id, is_maintenance
        is_maintenance = True; active_chat_id = None
        page.clean(); page.padding = 10
        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("🛠️", size=80), ft.Text("Технические работы.", size=28, weight=ft.FontWeight.BOLD), ft.Text("Скоро все починим!", size=20)], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    async def maintenance_kick():
        nonlocal is_maintenance
        try:
            flag = (await asyncio.to_thread(get_req, f"{DB_URL}/settings/maintenance.json")).json()
        except Exception:
            return False
        if flag in [1, "1"]:
            is_maintenance = True; active_chat_id = None
            clear_session()
            show_maintenance()
            return True
        return False

    def version_tuple(v):
        try:
            return tuple(int(x) for x in str(v).strip().split("."))
        except Exception:
            return (0,)

    update_prompted = False

    def show_update_dialog(db_ver):
        def later(e):
            update_dialog.open = False
            page.update()
        update_dialog = ft.AlertDialog(
            title=ft.Text("Доступно обновление"),
            content=ft.Text(f"Версия в базе: {db_ver}, у вас: {APP_VERSION}. Установить новую версию приложения?"),
            actions=[ft.Button("Установить", url=UPDATE_URL, bgcolor=ft.Colors.BLUE_400, color="white"), ft.TextButton("Позже", on_click=later)],
        )
        page.overlay.append(update_dialog)
        update_dialog.open = True
        page.update()

    async def check_update():
        nonlocal update_prompted
        try:
            db_ver = (await asyncio.to_thread(get_req, f"{DB_URL}/settings/version.json")).json()
        except Exception:
            return
        if not db_ver or update_prompted:
            return
        try:
            if version_tuple(db_ver) > version_tuple(APP_VERSION):
                update_prompted = True
                show_update_dialog(str(db_ver))
        except Exception:
            pass

    def show_login(error_msg=None):
        nonlocal is_maintenance
        is_maintenance = False
        page.clean(); page.padding = 10
        
        email_input = ft.TextField(label="Email")
        pass_input = ft.TextField(label="Пароль", password=True, can_reveal_password=True)
        loading_ring = ft.ProgressRing(visible=False, width=40, height=40)
        btn_login = ft.Button("Войти", width=140, height=45)
        btn_register = ft.Button("Регистрация", width=140, height=45)
        error_banner = ft.Container(content=ft.Text(error_msg if error_msg else "", color=ft.Colors.WHITE, size=14), bgcolor=ft.Colors.RED_400, padding=10, border_radius=8, visible=bool(error_msg))

        def show_error(msg):
            error_banner.content.value = msg; error_banner.visible = True; page.update()

        async def do_login(e):
            nonlocal user_info, current_email, current_uid, current_name
            if await maintenance_kick(): return
            try:
                res = await asyncio.to_thread(post_req, f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}", {"email": email_input.value, "password": pass_input.value, "returnSecureToken": True})
                if res.status_code != 200:
                    code = res.json().get("error", {}).get("message", "")
                    if code == "USER_DISABLED": raise Exception("Аккаунт заблокирован!")
                    elif code in ["INVALID_PASSWORD", "EMAIL_NOT_FOUND"]: raise Exception("Неверный email или пароль")
                    else: raise Exception(f"Ошибка: {code}")
                
                data = res.json()
                user_info, current_email, current_uid = data, data['email'], data['localId']
                u_data = (await asyncio.to_thread(get_req, f"{DB_URL}/users/{current_uid}.json")).json()
                current_name = u_data["display_name"] if u_data and "display_name" in u_data else current_email.split("@")[0]
                save_session(data['refreshToken'], current_email, current_uid, current_name)
                build_main_layout()
            except Exception as ex: show_error(str(ex))
            finally:
                try:
                    if loading_ring.page is not None:
                        loading_ring.visible = False; btn_login.disabled = False; btn_register.disabled = False; email_input.disabled = False; pass_input.disabled = False; page.update()
                except RuntimeError: pass

        async def do_register(e):
            nonlocal user_info, current_email, current_uid, current_name
            if await maintenance_kick(): return
            try:
                res = await asyncio.to_thread(post_req, f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={API_KEY}", {"email": email_input.value, "password": pass_input.value, "returnSecureToken": True})
                if res.status_code != 200: raise Exception(res.json().get("error", {}).get("message", "Ошибка регистрации"))
                data = res.json()
                user_info, current_email, current_uid = data, data['email'], data['localId']
                current_name = current_email.split("@")[0]
                save_session(data['refreshToken'], current_email, current_uid, current_name)
                await asyncio.to_thread(put_req, f"{DB_URL}/users/{current_uid}.json", {"display_name": current_name, "email": current_email})
                build_main_layout()
            except Exception as ex: show_error(str(ex))
            finally:
                try:
                    if loading_ring.page is not None:
                        loading_ring.visible = False; btn_login.disabled = False; btn_register.disabled = False; email_input.disabled = False; pass_input.disabled = False; page.update()
                except RuntimeError: pass

        btn_login.on_click = lambda e: (loading_ring.update(), page.run_task(do_login, e))
        btn_register.on_click = lambda e: (loading_ring.update(), page.run_task(do_register, e))

        page.add(ft.SafeArea(ft.Container(content=ft.Column([ft.Text("Вход в Aiva", size=28, weight=ft.FontWeight.BOLD), ft.Container(height=20), email_input, pass_input, error_banner, ft.Container(height=10), ft.Row([btn_login, btn_register], alignment=ft.MainAxisAlignment.CENTER, spacing=10), ft.Container(height=20), loading_ring], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER), alignment=ft.Alignment.CENTER, expand=True), expand=True))
        page.update()

    async def check_session():
        if is_maintenance: return False
        if not user_info or "idToken" not in user_info: return False
        try:
            res = await asyncio.to_thread(post_req, f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={API_KEY}", {"idToken": user_info["idToken"]})
            if res.status_code == 200:
                data = res.json()
                users = data.get("users") or []
                if not users: return False
                return not users[0].get("disabled", False)
            if res.status_code == 400 and user_info.get("refreshToken"):
                r = await asyncio.to_thread(post_req, f"https://securetoken.googleapis.com/v1/token?key={API_KEY}", {"grant_type": "refresh_token", "refresh_token": user_info["refreshToken"]})
                if r.status_code == 200:
                    _nd = r.json()
                    user_info["idToken"] = _nd["id_token"]
                    if _nd.get("refresh_token"):
                        user_info["refreshToken"] = _nd["refresh_token"]
                        _s = load_session()
                        if _s: save_session(_nd["refresh_token"], _s["email"], _s["uid"], _s["name"])
                    return True
            return False
        except Exception:
            return True

    def build_main_layout():
        try:
            page.clean(); page.padding = 0
            
            sidebar = ft.Column(spacing=0)
            sidebar_container = ft.Container(content=sidebar, width=0, bgcolor="#1C2541" if page.theme_mode == ft.ThemeMode.DARK else "#F7F8FA", clip_behavior=ft.ClipBehavior.HARD_EDGE)
            
            def toggle_sidebar(e):
                sidebar_container.width = 260 if sidebar_container.width == 0 else 0
                page.update()

            chat_area = ft.Container(expand=True)
            active_chat_title = ft.Text("Общий чат", size=18, weight=ft.FontWeight.BOLD, expand=True)
            chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
            new_message = ft.TextField(hint_text="Сообщение...", expand=True, border_radius=20)
            send_button = ft.IconButton(icon=ft.Icons.SEND, icon_color=ft.Colors.BLUE)

            def create_bubble(data, users_map=None):
                _u = (users_map or {}).get(data.get('uid'), {}) if data.get('uid') else {}
                nick = (_u or {}).get('display_name') or data.get('user', 'Гость')
                is_own = (data.get('email') == current_email)
                try: time_str = datetime.datetime.fromisoformat(data.get('timestamp', '')).strftime("%H:%M")
                except: time_str = ""
                bg, txt_color, border = ("#FFA500", "black", None) if is_own else ("#1C2541", "white", ft.Border.all(1, "#FFA500")) if page.theme_mode == ft.ThemeMode.DARK else ("#5A67D8", "white", None) if is_own else ("white", "black", ft.Border.all(1, "#9F7AEA"))
                return ft.Row([ft.Container(content=ft.Column([ft.Text(nick, size=12, color=txt_color), ft.Text(data.get('text', ''), size=16, color=txt_color), ft.Text(time_str, size=10, color=txt_color)], spacing=2), bgcolor=bg, border=border, border_radius=15, padding=10)], wrap=True, alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START, run_alignment=ft.MainAxisAlignment.END if is_own else ft.MainAxisAlignment.START)

            async def load_chats_sidebar():
                sidebar.controls.clear()
                sidebar.controls.append(ft.Container(content=ft.Column([ft.Text(current_name, size=20, weight=ft.FontWeight.BOLD, color="#FFFFFF" if page.theme_mode == ft.ThemeMode.DARK else "#2D3748"), ft.Row([ft.IconButton(icon=ft.Icons.SEARCH, on_click=open_search_dialog), ft.IconButton(icon=ft.Icons.LIGHT_MODE, on_click=lambda e: page.run_task(toggle_theme)), ft.IconButton(icon=ft.Icons.SETTINGS, on_click=open_settings), ft.IconButton(icon=ft.Icons.LOGOUT, on_click=logout)])]), padding=15))
                
                def go_global(e): sidebar_container.width = 0; page.update(); page.run_task(switch_chat, "global", "Общий чат")
                _fg = "#FFFFFF" if page.theme_mode == ft.ThemeMode.DARK else "#2D3748"
                _is_g = (active_chat_id == "global")
                _gbg = ft.Colors.BLUE_900 if (_is_g and page.theme_mode == ft.ThemeMode.DARK) else ("#5A67D8" if _is_g else None)
                _gtc = "#FFFFFF" if _is_g else _fg
                sidebar.controls.append(ft.ListTile(leading=ft.Icon(ft.Icons.GROUPS, color=_gtc), title=ft.Text("Общий чат", color=_gtc), bgcolor=_gbg, on_click=go_global))
                sidebar.controls.append(ft.Divider(height=1))

                try:
                    dms_data = (await asyncio.to_thread(get_req, f"{DB_URL}/dms.json")).json()
                    all_users = (await asyncio.to_thread(get_req, f"{DB_URL}/users.json")).json() or {}
                    if dms_data:
                        for dm_key in dms_data.keys():
                            if current_uid in dm_key:
                                other_uid = dm_key.replace(current_uid, "").replace("_", "")
                                if other_uid:
                                    other_name = all_users.get(other_uid, {}).get("display_name", "Неизвестный")
                                    def go_dm(e, u=other_uid, n=other_name): sidebar_container.width = 0; page.update(); page.run_task(switch_chat, u, n)
                                    _dtc = "#FFFFFF" if active_chat_id == other_uid else ("#FFFFFF" if page.theme_mode == ft.ThemeMode.DARK else "#2D3748")
                                    sidebar.controls.append(ft.ListTile(leading=ft.Icon(ft.Icons.PERSON, color=_dtc), title=ft.Text(other_name, color=_dtc), bgcolor=(ft.Colors.BLUE_900 if active_chat_id == other_uid and page.theme_mode == ft.ThemeMode.DARK else ("#5A67D8" if active_chat_id == other_uid else None)), on_click=go_dm))
                    if active_chat_id and active_chat_id != "global" and (not dms_data or not any(current_uid in k and active_chat_id in k for k in (dms_data or {}).keys())):
                        sidebar.controls.append(ft.ListTile(leading=ft.Icon(ft.Icons.PERSON, color="#FFFFFF"), title=ft.Text(active_chat_title.value or "Диалог", color="#FFFFFF"), bgcolor=(ft.Colors.BLUE_900 if page.theme_mode == ft.ThemeMode.DARK else "#5A67D8")))
                except: pass
                sidebar.update()

            async def switch_chat(chat_id, title):
                nonlocal active_chat_id
                active_chat_id = chat_id
                active_chat_title.value = title
                try: clear_menu_button.visible = (chat_id != "global")
                except Exception: pass
                chat_list.controls.clear(); page.update()
                await load_chats_sidebar()
                db_path = f"{DB_URL}/messages" if chat_id == "global" else f"{DB_URL}/dms/{'_'.join(sorted([current_uid, chat_id]))}/messages"
                page.run_task(poll_messages, chat_id, db_path)

            async def poll_messages(chat_id, db_path):
                nonlocal active_chat_id
                polls_count = 0
                while active_chat_id == chat_id and not is_maintenance:
                    try:
                        if await maintenance_kick(): return
                        polls_count += 1
                        if polls_count % 15 == 0: await check_update()
                        if not await check_session():
                            active_chat_id = None; clear_session(); show_login("Сессия устарела!"); return
                        try: users_map = (await asyncio.to_thread(get_req, f"{DB_URL}/users.json")).json() or {}
                        except Exception: users_map = {}
                        data = (await asyncio.to_thread(get_req, f"{db_path}.json")).json()
                        if data and isinstance(data, dict) and "text" not in data:
                            chat_list.controls.clear()
                            for msg in sorted(data.values(), key=lambda x: x.get('timestamp', '')):
                                if isinstance(msg, dict) and "text" in msg: chat_list.controls.append(create_bubble(msg, users_map))
                            if chat_list.page: chat_list.update()
                        else:
                            if chat_list.page and not chat_list.controls:
                                hint = "Начните переписку — это личный диалог" if active_chat_id != "global" else "Сообщений пока нет — напишите первым!"
                                chat_list.controls.append(ft.Container(content=ft.Text(hint, size=14, color="#8B9BB4" if page.theme_mode == ft.ThemeMode.DARK else "#6B7280", text_align=ft.TextAlign.CENTER), alignment=ft.Alignment.CENTER))
                                chat_list.update()
                    except: pass
                    await asyncio.sleep(2)

            async def do_send(e):
                if not new_message.value.strip(): return
                if await maintenance_kick(): return
                try:
                    data = {"user": current_name, "uid": current_uid, "email": current_email, "text": new_message.value.strip(), "timestamp": datetime.datetime.now().isoformat()}
                    if active_chat_id == "global": await asyncio.to_thread(post_req, f"{DB_URL}/messages.json", data)
                    else: await asyncio.to_thread(post_req, f"{DB_URL}/dms/{'_'.join(sorted([current_uid, active_chat_id]))}/messages.json", data)
                    new_message.value = ""; page.update()
                except: pass
            
            send_button.on_click = lambda e: page.run_task(do_send, e)
            new_message.on_submit = lambda e: page.run_task(do_send, e)

            async def toggle_theme():
                page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
                try: sidebar_container.bgcolor = "#1C2541" if page.theme_mode == ft.ThemeMode.DARK else "#F7F8FA"
                except Exception: pass
                page.update(); await load_chats_sidebar(); page.run_task(switch_chat, active_chat_id, active_chat_title.value)

            def logout(e):
                nonlocal active_chat_id
                active_chat_id = None; clear_session(); show_login()

            def open_search_dialog(e):
                search_input = ft.TextField(label="Введите никнейм")
                results_list = ft.Column(spacing=5, scroll=ft.ScrollMode.AUTO, visible=False)
                
                def close_search(e):
                    search_dialog.open = False
                    page.update()
                    
                def start_dm(uid, name):
                    search_dialog.open = False
                    page.update()
                    page.run_task(switch_chat, uid, name)

                async def do_search(e):
                    query = search_input.value.strip().lower(); results_list.controls.clear()
                    if not query: results_list.visible = False; page.update(); return
                    try:
                        all_users = (await asyncio.to_thread(get_req, f"{DB_URL}/users.json")).json()
                        if all_users:
                            for uid, data in all_users.items():
                                if uid != current_uid and query in data.get("display_name", "").lower():
                                    results_list.controls.append(ft.ListTile(title=ft.Text(data.get("display_name", "Неизвестный")), on_click=lambda e, u=uid, n=data.get("display_name"): start_dm(u, n)))
                        if not results_list.controls: results_list.controls.append(ft.Text("Ничего не найдено"))
                        results_list.visible = True
                    except Exception as ex: results_list.controls.append(ft.Text(f"Ошибка: {ex}")); results_list.visible = True
                    page.update()

                search_dialog = ft.AlertDialog(title=ft.Text("Поиск"), content=ft.Column([search_input, ft.Row([ft.Button("Найти", on_click=lambda e: page.run_task(do_search, e)), ft.TextButton("Закрыть", on_click=close_search)]), results_list], tight=True))
                
                page.overlay.append(search_dialog)
                search_dialog.open = True
                page.update()

            def open_settings(e):
                name_field = ft.TextField(label="Новое имя", value=current_name)
                pass_field = ft.TextField(label="Новый пароль", password=True)
                
                def close_settings(e):
                    settings_dialog.open = False
                    page.update()
                    
                async def save_settings(e):
                    nonlocal current_name
                    try:
                        if name_field.value.strip():
                            await asyncio.to_thread(put_req, f"{DB_URL}/users/{current_uid}.json", {"display_name": name_field.value.strip()})
                            current_name = name_field.value.strip(); page.snack_bar = ft.SnackBar(ft.Text("Имя обновлено")); page.snack_bar.open = True
                        if pass_field.value.strip():
                            res = await asyncio.to_thread(post_req, f"https://identitytoolkit.googleapis.com/v1/accounts:update?key={API_KEY}", {"idToken": user_info['idToken'], "password": pass_field.value.strip()})
                            if res.status_code == 200: page.snack_bar = ft.SnackBar(ft.Text("Пароль обновлен")); page.snack_bar.open = True
                    except: pass
                    settings_dialog.open = False
                    page.update()
                    await load_chats_sidebar()

                settings_dialog = ft.AlertDialog(title=ft.Text("Настройки"), content=ft.Column([name_field, pass_field], tight=True), actions=[ft.TextButton("Закрыть", on_click=close_settings), ft.Button("Сохранить", on_click=lambda e: page.run_task(save_settings, e))])
                
                page.overlay.append(settings_dialog)
                settings_dialog.open = True
                page.update()

            async def do_clear_history(e):
                chat_id = active_chat_id
                clear_dialog.open = False
                if not chat_id or chat_id == "global": return
                try:
                    await asyncio.to_thread(requests.delete, f"{DB_URL}/dms/{'_'.join(sorted([current_uid, chat_id]))}/messages.json")
                    chat_list.controls.clear()
                except Exception: pass
                page.update()

            def open_clear_dialog(e):
                clear_dialog.open = True
                page.update()

            def close_clear_dialog(e):
                clear_dialog.open = False
                page.update()

            clear_dialog = ft.AlertDialog(
                title=ft.Text("Вы точно хотите очистить переписку с этим пользователем?"),
                actions=[ft.Button("Удалить", on_click=do_clear_history, bgcolor=ft.Colors.RED_400, color="white"), ft.TextButton("Отмена", on_click=close_clear_dialog)],
            )
            page.overlay.append(clear_dialog)

            clear_menu_button = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, visible=False, items=[ft.PopupMenuItem(content=ft.Text("Очистить историю"), on_click=open_clear_dialog)])

            chat_area.content = ft.Column([
                ft.Container(content=ft.Row([ft.IconButton(icon=ft.Icons.MENU, on_click=toggle_sidebar), active_chat_title, clear_menu_button]), padding=10),
                chat_list,
                ft.Container(content=ft.Row([new_message, send_button]), padding=10)
            ], expand=True)

            page.add(ft.Row([sidebar_container, chat_area], expand=True))
            page.update()
            page.run_task(switch_chat, "global", "Общий чат")
            page.run_task(check_update)
        except Exception as ex:
            print(f"CRITICAL ERROR in build_main_layout: {ex}")

    async def init_app():
        nonlocal user_info, current_email, current_uid, current_name
        try:
            if (await asyncio.to_thread(get_req, f"{DB_URL}/settings/maintenance.json")).json() in [1, "1"]:
                show_maintenance(); return
        except: pass
        
        session = load_session()
        if session:
            try:
                res = await asyncio.to_thread(post_req, f"https://securetoken.googleapis.com/v1/token?key={API_KEY}", {"grant_type": "refresh_token", "refresh_token": session["token"]})
                if res.status_code == 200:
                    _nd = res.json()
                    user_info = {"idToken": _nd["id_token"], "refreshToken": _nd.get("refresh_token", session["token"])}
                    current_email, current_uid, current_name = session["email"], session["uid"], session["name"]
                    build_main_layout(); return
            except Exception: pass
            clear_session()
        show_login()

    page.run_task(init_app)

if __name__ == "__main__":
    ft.run(main)
