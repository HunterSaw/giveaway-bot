from datetime import datetime, timedelta
from typing import Optional, List, Dict
from database import db


def format_time_remaining(end_time_str: str) -> str:
    """Format remaining time until giveaway ends"""
    end_time = datetime.fromisoformat(end_time_str.replace('Z', '+00:00'))
    now = datetime.now()
    if end_time <= now:
        return "⏰ Время вышло!"
    diff = end_time - now
    days = diff.days
    hours = diff.seconds // 3600
    minutes = (diff.seconds % 3600) // 60
    parts = []
    if days > 0:
        parts.append(f"{days}д")
    if hours > 0:
        parts.append(f"{hours}ч")
    if minutes > 0:
        parts.append(f"{minutes}м")
    return "⏳ " + " ".join(parts) if parts else "⏳ Меньше минуты"


def format_user(user: Dict) -> str:
    """Format user mention"""
    if user.get('username'):
        return f"@{user['username']}"
    name = user.get('first_name', '')
    if user.get('last_name'):
        name += f" {user['last_name']}"
    return name or f"ID: {user['user_id']}"


def format_giveaway(giveaway: Dict, user_id: int = None, show_join_button: bool = True) -> str:
    """Format giveaway message"""
    status_emoji = {
        'active': '🟢',
        'finished': '✅',
        'cancelled': '❌',
        'pending': '🟡'
    }
    emoji = status_emoji.get(giveaway['status'], '⚪')

    creator = db.get_user(giveaway['creator_id'])
    creator_name = format_user(creator) if creator else "Неизвестно"

    participant_count = db.get_participant_count(giveaway['id'])
    time_remaining = format_time_remaining(giveaway['end_time'])

    text = f"""
{emoji} <b>Розыгрыш #{giveaway['id']}</b>

🎁 <b>Приз:</b> {giveaway['prize']}
👤 <b>Создатель:</b> {creator_name}
🏆 <b>Победителей:</b> {giveaway['winners_count']}
👥 <b>Участников:</b> {participant_count}
{time_remaining}
"""

    if giveaway['description']:
        text += f"\n📄 <b>Описание:</b>\n{giveaway['description']}\n"

    if giveaway['channel_username']:
        text += f"\n📢 <b>Канал:</b> @{giveaway['channel_username']}"

    if giveaway['required_subscription']:
        text += "\n🔒 <b>Требуется подписка на канал</b>"

    if giveaway['status'] == 'finished':
        winners = db.get_winners(giveaway['id'])
        if winners:
            text += "\n\n🏆 <b>Победители:</b>"
            for w in winners:
                user = db.get_user(w['user_id'])
                text += f"\n  {w['place']}. {format_user(user)}"

    return text.strip()


def format_giveaway_short(giveaway: Dict) -> str:
    """Short format for giveaway lists"""
    status_emoji = {
        'active': '🟢',
        'finished': '✅',
        'cancelled': '❌',
        'pending': '🟡'
    }
    emoji = status_emoji.get(giveaway['status'], '⚪')
    participant_count = db.get_participant_count(giveaway['id'])
    time_remaining = format_time_remaining(giveaway['end_time'])

    return f"{emoji} <b>#{giveaway['id']}</b> | 🎁 {giveaway['prize'][:30]}... | 👥 {participant_count} | {time_remaining}"


def format_winner_announcement(giveaway: Dict, winners: List[Dict]) -> str:
    """Format winner announcement for channel"""
    text = f"""
🎉 <b>Розыгрыш завершён!</b> 🎉

🎁 <b>Приз:</b> {giveaway['prize']}
🏆 <b>Победителей:</b> {len(winners)}

"""
    for i, w in enumerate(winners, 1):
        user = db.get_user(w['user_id'])
        text += f"🥇 <b>Место {i}:</b> {format_user(user)}\n"

    text += f"\n🎊 Поздравляем победителей! Приз будет выдан в ближайшее время."
    return text.strip()


def format_participant_list(giveaway_id: int, page: int = 1, per_page: int = 10) -> str:
    """Format participant list"""
    participants = db.get_participants(giveaway_id)
    total = len(participants)
    total_pages = (total + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = min(start + per_page, total)
    page_participants = participants[start:end]

    giveaway = db.get_giveaway(giveaway_id)
    text = f"👥 <b>Участники розыгрыша #{giveaway_id}</b> ({total} всего)\n"
    text += f"📄 Страница {page}/{total_pages}\n\n"

    for i, p in enumerate(page_participants, start + 1):
        winner_mark = " 🏆" if p['is_winner'] else ""
        text += f"{i}. {format_user(p)}{winner_mark}\n"

    return text.strip()


def format_stats(user_id: int = None) -> str:
    """Format statistics"""
    stats = db.get_stats()
    text = f"""
📊 <b>Статистика бота</b>

👥 <b>Всего пользователей:</b> {stats['total_users']}
🎁 <b>Всего розыгрышей:</b> {stats['total_giveaways']}
🟢 <b>Активных:</b> {stats['active_giveaways']}
✅ <b>Завершённых:</b> {stats['finished_giveaways']}
👤 <b>Всего участников:</b> {stats['total_participants']}
📢 <b>Активных каналов:</b> {stats['active_channels']}
"""
    if user_id:
        user_giveaways = db.get_user_giveaways(user_id)
        active = [g for g in user_giveaways if g['status'] == 'active']
        finished = [g for g in user_giveaways if g['status'] == 'finished']
        text += f"""
📈 <b>Ваша статистика:</b>
🎁 Создано розыгрышей: {len(user_giveaways)}
🟢 Активных: {len(active)}
✅ Завершённых: {len(finished)}
"""
    return text.strip()


def format_admin_stats() -> str:
    """Format admin statistics"""
    stats = db.get_stats()
    admins = db.get_all_admins()
    text = f"""
👑 <b>Админ-панель: Статистика</b>

👥 <b>Пользователей:</b> {stats['total_users']}
👑 <b>Админов:</b> {len(admins)}
🎁 <b>Всего розыгрышей:</b> {stats['total_giveaways']}
🟢 <b>Активных:</b> {stats['active_giveaways']}
✅ <b>Завершённых:</b> {stats['finished_giveaways']}
❌ <b>Отменённых:</b> {stats['total_giveaways'] - stats['active_giveaways'] - stats['finished_giveaways']}
👤 <b>Всего участников:</b> {stats['total_participants']}
📢 <b>Каналов:</b> {stats['active_channels']}
"""
    return text.strip()


def format_user_profile(user: Dict) -> str:
    """Format user profile"""
    admin_mark = " 👑" if user['is_admin'] else ""
    banned_mark = " 🚫" if user['is_banned'] else ""
    created = datetime.fromisoformat(user['created_at']).strftime('%d.%m.%Y %H:%M') if user['created_at'] else 'Неизвестно'

    text = f"""
👤 <b>Профиль пользователя</b>

🆔 <b>ID:</b> <code>{user['user_id']}</code>
👤 <b>Имя:</b> {user['first_name'] or 'Не указано'}
📛 <b>Фамилия:</b> {user['last_name'] or 'Не указана'}
🔗 <b>Username:</b> @{user['username'] or 'Не указан'}
{admin_mark}{banned_mark}
🌐 <b>Язык:</b> {user['language_code'] or 'ru'}
📅 <b>Регистрация:</b> {created}
"""
    return text.strip()


def format_channel_info(channel: Dict) -> str:
    """Format channel info"""
    admin_mark = " ✅ Бот админ" if channel['bot_is_admin'] else " ❌ Бот не админ"
    active_mark = " 🟢 Активен" if channel['is_active'] else " 🔴 Неактивен"

    text = f"""
📢 <b>Информация о канале</b>

🆔 <b>ID:</b> <code>{channel['channel_id']}</code>
📛 <b>Название:</b> {channel['channel_title'] or 'Не указано'}
🔗 <b>Username:</b> @{channel['channel_username'] or 'Не указан'}
{admin_mark}
{active_mark}
👤 <b>Добавил:</b> {channel['added_by']}
📅 <b>Добавлен:</b> {channel['created_at']}
"""
    return text.strip()


def format_help() -> str:
    """Format help message"""
    return """
🤖 <b>Помощь по боту</b>

<b>Основные команды:</b>
/start - Главное меню
/help - Эта справка
/menu - Открыть меню

<b>Для пользователей:</b>
• Создавайте свои розыгрыши кнопкой «🎁 Создать розыгрыш»
• Участвуйте в розыгрышах других пользователей
• Следите за своими розыгрышами в «📋 Мои розыгрыши»
• Просматривайте активные розыгрыши

<b>Создание розыгрыша:</b>
1. Нажмите «🎁 Создать розыгрыш»
2. Заполните данные: приз, описание, победителей, длительность
3. (Опционально) Выберите канал для публикации
4. Нажмите «🚀 Создать розыгрыш»

<b>Для админов:</b>
• /admin - Открыть админ-панель
• Управление пользователями (бан, админка)
• Управление каналами
• Рассылки
• Просмотр логов и статистики

<b>Советы:</b>
• Бот должен быть админом в канале для публикации
• Для обязательной подписки бот проверяет участие в канале
• Победители выбираются случайно автоматически
"""


def format_welcome() -> str:
    """Welcome message"""
    return """
🎉 <b>Добро пожаловать в Giveaway Bot!</b> 🎉

Этот бот поможет вам создавать и проводить розыгрыши прямо в Telegram.

✨ <b>Что умеет бот:</b>
• 🎁 Создание розыгрышей с гибкими настройками
• 👥 Участие в розыгрышах одним нажатием
• 🏆 Автоматический выбор победителей
• 📢 Публикация в каналах и объявление победителей
• 👑 Админ-панель для управления ботом

👇 <b>Начните с кнопки ниже:</b>
"""


def format_giveaway_created(giveaway: Dict) -> str:
    """Format giveaway created confirmation"""
    time_remaining = format_time_remaining(giveaway['end_time'])
    return f"""
✅ <b>Розыгрыш создан!</b>

🎁 <b>Приз:</b> {giveaway['prize']}
🏆 <b>Победителей:</b> {giveaway['winners_count']}
{time_remaining}
🆔 <b>ID розыгрыша:</b> #{giveaway['id']}

{giveaway['channel_username'] and f"📢 Опубликован в канале @{giveaway['channel_username']}" or ''}

Поделитесь ссылкой на розыгрыш с друзьями!
"""


def format_broadcast_confirm(count: int, target: str) -> str:
    """Format broadcast confirmation"""
    targets = {
        'all': 'всем пользователям',
        'participants': 'участникам розыгрышей',
        'admins': 'администраторам'
    }
    return f"""
📢 <b>Подтверждение рассылки</b>

📝 Сообщение будет отправлено: <b>{targets.get(target, target)}</b>
👥 Примерное количество получателей: <b>{count}</b>

⚠️ Убедитесь, что сообщение корректно перед отправкой.
"""