from typing import List, Optional
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from database import db


def get_main_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Main menu keyboard"""
    is_admin = db.is_admin(user_id)
    keyboard = [
        [InlineKeyboardButton("🎁 Создать розыгрыш", callback_data="create_giveaway")],
        [InlineKeyboardButton("📋 Мои розыгрыши", callback_data="my_giveaways"),
         InlineKeyboardButton("🏆 Активные розыгрыши", callback_data="active_giveaways")],
        [InlineKeyboardButton("📊 Статистика", callback_data="stats"),
         InlineKeyboardButton("ℹ️ Помощь", callback_data="help")],
    ]
    if is_admin:
        keyboard.append([InlineKeyboardButton("👑 Админ-панель", callback_data="admin_panel")])
    return InlineKeyboardMarkup(keyboard)


def get_admin_keyboard() -> InlineKeyboardMarkup:
    """Admin panel keyboard"""
    keyboard = [
        [InlineKeyboardButton("👥 Управление пользователями", callback_data="admin_users"),
         InlineKeyboardButton("📢 Управление каналами", callback_data="admin_channels")],
        [InlineKeyboardButton("📊 Статистика бота", callback_data="admin_stats"),
         InlineKeyboardButton("📝 Логи админа", callback_data="admin_logs")],
        [InlineKeyboardButton("📢 Рассылка", callback_data="admin_broadcast"),
         InlineKeyboardButton("⚙️ Настройки", callback_data="admin_settings")],
        [InlineKeyboardButton("🔙 Назад в меню", callback_data="main_menu")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_giveaway_creation_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for giveaway creation steps"""
    keyboard = [
        [InlineKeyboardButton("📝 Указать приз", callback_data="set_prize")],
        [InlineKeyboardButton("📄 Добавить описание", callback_data="set_description")],
        [InlineKeyboardButton("👥 Количество победителей", callback_data="set_winners")],
        [InlineKeyboardButton("⏱ Длительность (минуты)", callback_data="set_duration")],
        [InlineKeyboardButton("📢 Канал для публикации", callback_data="set_channel")],
        [InlineKeyboardButton("✅ Подписка обязательна", callback_data="toggle_subscription")],
        [InlineKeyboardButton("🚀 Создать розыгрыш", callback_data="confirm_create")],
        [InlineKeyboardButton("❌ Отмена", callback_data="cancel_create")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_giveaway_keyboard(giveaway_id: int, user_id: int, is_creator: bool = False,
                          is_admin: bool = False, status: str = "active") -> InlineKeyboardMarkup:
    """Keyboard for giveaway view"""
    keyboard = []
    giveaway = db.get_giveaway(giveaway_id)

    if status == "active":
        is_participant = db.is_participant(giveaway_id, user_id)
        if is_participant:
            keyboard.append([InlineKeyboardButton("❌ Участвую • Отменить", callback_data=f"leave_giveaway:{giveaway_id}")])
        else:
            keyboard.append([InlineKeyboardButton("✅ Участвовать", callback_data=f"join_giveaway:{giveaway_id}")])

        keyboard.append([
            InlineKeyboardButton(f"👥 Участников: {db.get_participant_count(giveaway_id)}", callback_data=f"participants:{giveaway_id}"),
            InlineKeyboardButton("🔗 Поделиться", callback_data=f"share_giveaway:{giveaway_id}")
        ])

    if is_creator or is_admin:
        if status == "active":
            keyboard.append([
                InlineKeyboardButton("🏁 Завершить досрочно", callback_data=f"finish_giveaway:{giveaway_id}"),
                InlineKeyboardButton("❌ Отменить", callback_data=f"cancel_giveaway:{giveaway_id}")
            ])
        elif status == "finished":
            keyboard.append([InlineKeyboardButton("🏆 Победители", callback_data=f"winners:{giveaway_id}")])

    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main_menu")])
    return InlineKeyboardMarkup(keyboard)


def get_participants_keyboard(giveaway_id: int, page: int = 1, per_page: int = 10) -> InlineKeyboardMarkup:
    """Keyboard for participants list"""
    participants = db.get_participants(giveaway_id)
    total_pages = (len(participants) + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = start + per_page
    page_participants = participants[start:end]

    keyboard = []
    for p in page_participants:
        username = f"@{p['username']}" if p['username'] else p['first_name']
        winner_mark = " 🏆" if p['is_winner'] else ""
        keyboard.append([InlineKeyboardButton(f"{username}{winner_mark}", callback_data=f"user_profile:{p['user_id']}")])

    nav = []
    if page > 1:
        nav.append(InlineKeyboardButton("◀️ Назад", callback_data=f"participants:{giveaway_id}:{page-1}"))
    if page < total_pages:
        nav.append(InlineKeyboardButton("Вперед ▶️", callback_data=f"participants:{giveaway_id}:{page+1}"))
    if nav:
        keyboard.append(nav)

    keyboard.append([InlineKeyboardButton("🔙 К розыгрышу", callback_data=f"view_giveaway:{giveaway_id}")])
    return InlineKeyboardMarkup(keyboard)


def get_user_management_keyboard(page: int = 1, per_page: int = 10) -> InlineKeyboardMarkup:
    """Keyboard for user management in admin panel"""
    users, total = db.get_all_users(page, per_page)
    total_pages = (total + per_page - 1) // per_page

    keyboard = []
    for user in users:
        admin_mark = " 👑" if user['is_admin'] else ""
        banned_mark = " 🚫" if user['is_banned'] else ""
        username = f"@{user['username']}" if user['username'] else f"ID: {user['user_id']}"
        keyboard.append([InlineKeyboardButton(f"{username}{admin_mark}{banned_mark}", callback_data=f"admin_user:{user['user_id']}")])

    nav = []
    if page > 1:
        nav.append(InlineKeyboardButton("◀️ Назад", callback_data=f"admin_users:{page-1}"))
    if page < total_pages:
        nav.append(InlineKeyboardButton("Вперед ▶️", callback_data=f"admin_users:{page+1}"))
    if nav:
        keyboard.append(nav)

    keyboard.append([InlineKeyboardButton("🔙 Админ-панель", callback_data="admin_panel")])
    return InlineKeyboardMarkup(keyboard)


def get_user_action_keyboard(target_user_id: int, is_admin: bool, is_banned: bool) -> InlineKeyboardMarkup:
    """Keyboard for individual user actions"""
    keyboard = []
    if is_admin:
        keyboard.append([InlineKeyboardButton("👑 Снять админа", callback_data=f"revoke_admin:{target_user_id}")])
    else:
        keyboard.append([InlineKeyboardButton("👑 Назначить админа", callback_data=f"grant_admin:{target_user_id}")])
    if is_banned:
        keyboard.append([InlineKeyboardButton("✅ Разбанить", callback_data=f"unban_user:{target_user_id}")])
    else:
        keyboard.append([InlineKeyboardButton("🚫 Забанить", callback_data=f"ban_user:{target_user_id}")])
    keyboard.append([InlineKeyboardButton("🔙 К списку", callback_data="admin_users:1")])
    return InlineKeyboardMarkup(keyboard)


def get_channel_management_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for channel management"""
    channels = db.get_channels()
    keyboard = []
    for ch in channels:
        admin_mark = " ✅" if ch['bot_is_admin'] else " ❌"
        title = ch['channel_title'] or ch['channel_username'] or f"ID: {ch['channel_id']}"
        keyboard.append([InlineKeyboardButton(f"{title}{admin_mark}", callback_data=f"admin_channel:{ch['channel_id']}")])
    keyboard.append([InlineKeyboardButton("➕ Добавить канал", callback_data="add_channel")])
    keyboard.append([InlineKeyboardButton("➕ Добавить бота в канал", callback_data="show_add_bot_button")])
    keyboard.append([InlineKeyboardButton("🔙 Админ-панель", callback_data="admin_panel")])
    return InlineKeyboardMarkup(keyboard)


def get_channel_action_keyboard(channel_id: int, bot_is_admin: bool) -> InlineKeyboardMarkup:
    """Keyboard for channel actions"""
    keyboard = [
        [InlineKeyboardButton("🔄 Проверить права бота", callback_data=f"check_channel_admin:{channel_id}")],
        [InlineKeyboardButton("🗑 Удалить канал", callback_data=f"remove_channel:{channel_id}")],
        [InlineKeyboardButton("🔙 К каналам", callback_data="admin_channels")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_confirm_keyboard(action: str, giveaway_id: int = None, user_id: int = None) -> InlineKeyboardMarkup:
    """Confirmation keyboard"""
    callback_yes = f"confirm_{action}"
    callback_no = f"cancel_{action}"
    if giveaway_id:
        callback_yes += f":{giveaway_id}"
        callback_no += f":{giveaway_id}"
    if user_id:
        callback_yes += f":{user_id}"
        callback_no += f":{user_id}"

    keyboard = [
        [InlineKeyboardButton("✅ Да, подтверждаю", callback_data=callback_yes)],
        [InlineKeyboardButton("❌ Нет, отмена", callback_data=callback_no)],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_winners_keyboard(giveaway_id: int) -> InlineKeyboardMarkup:
    """Keyboard for winners view"""
    keyboard = [
        [InlineKeyboardButton("📢 Объявить в канале", callback_data=f"announce_winners:{giveaway_id}")],
        [InlineKeyboardButton("🔙 К розыгрышу", callback_data=f"view_giveaway:{giveaway_id}")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_broadcast_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for broadcast confirmation"""
    keyboard = [
        [InlineKeyboardButton("📤 Отправить всем", callback_data="broadcast_confirm:all")],
        [InlineKeyboardButton("📤 Только участникам", callback_data="broadcast_confirm:participants")],
        [InlineKeyboardButton("📤 Только админам", callback_data="broadcast_confirm:admins")],
        [InlineKeyboardButton("❌ Отмена", callback_data="admin_panel")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_back_keyboard(callback: str = "main_menu") -> InlineKeyboardMarkup:
    """Simple back button"""
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data=callback)]])


def get_pagination_keyboard(current_page: int, total_pages: int, base_callback: str) -> InlineKeyboardMarkup:
    """Generic pagination keyboard"""
    keyboard = []
    nav = []
    if current_page > 1:
        nav.append(InlineKeyboardButton("◀️", callback_data=f"{base_callback}:{current_page-1}"))
    nav.append(InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="noop"))
    if current_page < total_pages:
        nav.append(InlineKeyboardButton("▶️", callback_data=f"{base_callback}:{current_page+1}"))
    keyboard.append(nav)
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main_menu")])
    return InlineKeyboardMarkup(keyboard)


def get_add_bot_to_channel_keyboard() -> InlineKeyboardMarkup:
    """Keyboard with button to add bot to channel"""
    keyboard = [
        [InlineKeyboardButton(
            "➕ Добавить бота в канал",
            url="https://t.me/hsgiveaway_bot?startchannel=true"
        )],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_channels")],
    ]
    return InlineKeyboardMarkup(keyboard)