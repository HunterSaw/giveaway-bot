import logging
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, ChatMember, MessageOriginChannel
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters
)
from telegram.constants import ParseMode
from telegram.error import TelegramError, BadRequest, Forbidden

from config import BOT_TOKEN, ADMIN_IDS, MAX_GIVEAWAY_DURATION_DAYS, MIN_GIVEAWAY_DURATION_MINUTES, MAX_WINNERS
from database import db
from keyboards import (
    get_main_keyboard, get_admin_keyboard, get_giveaway_creation_keyboard,
    get_giveaway_keyboard, get_participants_keyboard, get_user_management_keyboard,
    get_user_action_keyboard, get_channel_management_keyboard, get_channel_action_keyboard,
    get_confirm_keyboard, get_winners_keyboard, get_broadcast_keyboard,
    get_back_keyboard, get_pagination_keyboard
)
from messages import (
    format_giveaway, format_giveaway_short, format_winner_announcement,
    format_participant_list, format_stats, format_admin_stats,
    format_user_profile, format_channel_info, format_help,
    format_welcome, format_giveaway_created, format_broadcast_confirm
)

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
(
    CREATE_PRIZE, CREATE_DESCRIPTION, CREATE_WINNERS, CREATE_DURATION,
    CREATE_CHANNEL, BROADCAST_MESSAGE, BROADCAST_TARGET,
    ADD_CHANNEL_ID, ADD_ADMIN_ID, REMOVE_ADMIN_ID
) = range(10)

# Temporary storage for giveaway creation
giveaway_drafts: Dict[int, Dict] = {}
broadcast_data: Dict[int, Dict] = {}
# User awaiting states (user_id -> awaiting_type)
user_awaiting: Dict[int, str] = {}


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors"""
    logger.error(f"Update {update} caused error {context.error}")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    user = update.effective_user
    db.add_user(user.id, user.username, user.first_name, user.last_name, user.language_code or 'ru')

    # Check if user is in initial admin list
    if user.id in ADMIN_IDS:
        db.set_admin(user.id, True)

    is_admin = db.is_admin(user.id)
    keyboard = get_main_keyboard(user.id)

    if update.message:
        await update.message.reply_text(
            format_welcome(),
            reply_markup=keyboard,
            parse_mode=ParseMode.HTML
        )
    elif update.callback_query:
        await update.callback_query.edit_message_text(
            format_welcome(),
            reply_markup=keyboard,
            parse_mode=ParseMode.HTML
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command"""
    await update.message.reply_text(
        format_help(),
        parse_mode=ParseMode.HTML,
        reply_markup=get_back_keyboard()
    )


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin panel command"""
    user = update.effective_user
    if not db.is_admin(user.id):
        await update.message.reply_text("❌ У вас нет прав администратора.")
        return

    await update.message.reply_text(
        format_admin_stats(),
        reply_markup=get_admin_keyboard(),
        parse_mode=ParseMode.HTML
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Main button callback handler"""
    query = update.callback_query
    await query.answer()
    user = query.from_user
    data = query.data

    # Main menu
    if data == "main_menu":
        await query.edit_message_text(
            format_welcome(),
            reply_markup=get_main_keyboard(user.id),
            parse_mode=ParseMode.HTML
        )

    # Help
    elif data == "help":
        await query.edit_message_text(
            format_help(),
            reply_markup=get_back_keyboard(),
            parse_mode=ParseMode.HTML
        )

    # Stats
    elif data == "stats":
        await query.edit_message_text(
            format_stats(user.id),
            reply_markup=get_back_keyboard(),
            parse_mode=ParseMode.HTML
        )

    # Active giveaways
    elif data == "active_giveaways":
        await show_active_giveaways(query, user.id)

    # My giveaways
    elif data == "my_giveaways":
        await show_my_giveaways(query, user.id)

    # Admin panel
    elif data == "admin_panel":
        if not db.is_admin(user.id):
            await query.answer("❌ Нет доступа", show_alert=True)
            return
        await query.edit_message_text(
            format_admin_stats(),
            reply_markup=get_admin_keyboard(),
            parse_mode=ParseMode.HTML
        )

    # Create giveaway flow
    elif data == "create_giveaway":
        await start_giveaway_creation(query, user.id)

    elif data.startswith("set_"):
        await handle_giveaway_setting(query, user.id, data)

    elif data == "confirm_create":
        await confirm_create_giveaway(query, user.id)

    elif data == "cancel_create":
        giveaway_drafts.pop(user.id, None)
        user_awaiting.pop(user.id, None)
        await query.edit_message_text(
            "❌ Создание розыгрыша отменено.",
            reply_markup=get_main_keyboard(user.id),
            parse_mode=ParseMode.HTML
        )

    # Giveaway actions
    elif data.startswith("join_giveaway:"):
        giveaway_id = int(data.split(":")[1])
        await join_giveaway(query, user.id, giveaway_id)

    elif data.startswith("leave_giveaway:"):
        giveaway_id = int(data.split(":")[1])
        await leave_giveaway(query, user.id, giveaway_id)

    elif data.startswith("view_giveaway:"):
        giveaway_id = int(data.split(":")[1])
        await view_giveaway(query, user.id, giveaway_id)

    elif data.startswith("participants:"):
        parts = data.split(":")
        giveaway_id = int(parts[1])
        page = int(parts[2]) if len(parts) > 2 else 1
        await show_participants(query, giveaway_id, page)

    elif data.startswith("finish_giveaway:"):
        giveaway_id = int(data.split(":")[1])
        await confirm_finish_giveaway(query, user.id, giveaway_id)

    elif data.startswith("confirm_finish:"):
        giveaway_id = int(data.split(":")[1])
        await finish_giveaway(query, user.id, giveaway_id)

    elif data.startswith("cancel_giveaway:"):
        giveaway_id = int(data.split(":")[1])
        await confirm_cancel_giveaway(query, user.id, giveaway_id)

    elif data.startswith("confirm_cancel:"):
        giveaway_id = int(data.split(":")[1])
        await cancel_giveaway(query, user.id, giveaway_id)

    elif data.startswith("winners:"):
        giveaway_id = int(data.split(":")[1])
        await show_winners(query, giveaway_id)

    elif data.startswith("announce_winners:"):
        giveaway_id = int(data.split(":")[1])
        await announce_winners(query, user.id, giveaway_id)

    elif data.startswith("share_giveaway:"):
        giveaway_id = int(data.split(":")[1])
        await share_giveaway(query, giveaway_id)

    # Admin panel actions
    elif data == "admin_users":
        page = 1
        if ":" in data:
            page = int(data.split(":")[1])
        await show_admin_users(query, page)

    elif data == "admin_channels":
        await show_admin_channels(query)

    elif data == "show_add_bot_button":
        await query.edit_message_text(
            "📢 <b>Добавить бота в канал</b>\n\n"
            "Нажмите кнопку ниже, чтобы открыть Telegram и добавить бота "
            "как администратора в ваш канал.\n\n"
            "После добавления вернитесь сюда и нажмите "
            "\"🔄 Проверить права бота\" для канала.",
            reply_markup=get_add_bot_to_channel_keyboard(),
            parse_mode=ParseMode.HTML
        )

    elif data == "admin_stats":
        await query.edit_message_text(
            format_admin_stats(),
            reply_markup=get_admin_keyboard(),
            parse_mode=ParseMode.HTML
        )

    elif data == "admin_logs":
        await show_admin_logs(query, 1)

    elif data == "admin_broadcast":
        await start_broadcast(query, user.id)

    elif data == "admin_settings":
        await show_admin_settings(query)

    elif data.startswith("admin_user:"):
        target_id = int(data.split(":")[1])
        await show_admin_user_actions(query, target_id)

    elif data.startswith("grant_admin:"):
        target_id = int(data.split(":")[1])
        await grant_admin(query, user.id, target_id)

    elif data.startswith("revoke_admin:"):
        target_id = int(data.split(":")[1])
        await revoke_admin(query, user.id, target_id)

    elif data.startswith("ban_user:"):
        target_id = int(data.split(":")[1])
        await ban_user(query, user.id, target_id)

    elif data.startswith("unban_user:"):
        target_id = int(data.split(":")[1])
        await unban_user(query, user.id, target_id)

    elif data.startswith("admin_channel:"):
        channel_id = int(data.split(":")[1])
        await show_admin_channel_actions(query, channel_id)

    elif data == "add_channel":
        await start_add_channel(query, user.id)

    elif data.startswith("check_channel_admin:"):
        channel_id = int(data.split(":")[1])
        await check_channel_admin(query, channel_id)

    elif data.startswith("remove_channel:"):
        channel_id = int(data.split(":")[1])
        await confirm_remove_channel(query, channel_id)

    elif data.startswith("confirm_remove_channel:"):
        channel_id = int(data.split(":")[1])
        await remove_channel(query, channel_id)

    elif data.startswith("select_channel:"):
        channel_id = int(data.split(":")[1])
        await handle_channel_selection(query, user.id, channel_id)

    elif data == "add_custom_channel":
        await start_add_custom_channel(query, user.id)

    # Broadcast
    elif data.startswith("broadcast_confirm:"):
        target = data.split(":")[1]
        await confirm_broadcast(query, user.id, target)

    # Pagination
    elif data.startswith("admin_users:"):
        page = int(data.split(":")[1])
        await show_admin_users(query, page)

    elif data.startswith("admin_logs:"):
        page = int(data.split(":")[1])
        await show_admin_logs(query, page)


async def show_active_giveaways(query, user_id: int):
    """Show active giveaways list"""
    giveaways = db.get_active_giveaways()
    if not giveaways:
        await query.edit_message_text(
            "🟢 <b>Активных розыгрышей пока нет.</b>\n\nСоздайте первый розыгрыш!",
            reply_markup=get_main_keyboard(user_id),
            parse_mode=ParseMode.HTML
        )
        return

    text = "🟢 <b>Активные розыгрыши:</b>\n\n"
    keyboard = []
    for g in giveaways[:10]:
        text += format_giveaway_short(g) + "\n"
        keyboard.append([InlineKeyboardButton(f"#{g['id']} - {g['prize'][:30]}", callback_data=f"view_giveaway:{g['id']}")])

    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main_menu")])
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML)


async def show_my_giveaways(query, user_id: int):
    """Show user's giveaways"""
    giveaways = db.get_user_giveaways(user_id)
    if not giveaways:
        await query.edit_message_text(
            "📋 <b>У вас пока нет розыгрышей.</b>\n\nСоздайте первый розыгрыш кнопкой ниже!",
            reply_markup=get_main_keyboard(user_id),
            parse_mode=ParseMode.HTML
        )
        return

    text = "📋 <b>Ваши розыгрыши:</b>\n\n"
    keyboard = []
    for g in giveaways[:10]:
        text += format_giveaway_short(g) + "\n"
        keyboard.append([InlineKeyboardButton(f"#{g['id']} - {g['prize'][:30]}", callback_data=f"view_giveaway:{g['id']}")])

    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main_menu")])
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML)


async def view_giveaway(query, user_id: int, giveaway_id: int):
    """View giveaway details"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway:
        await query.answer("Розыгрыш не найден", show_alert=True)
        return

    is_creator = giveaway['creator_id'] == user_id
    is_admin = db.is_admin(user_id)

    text = format_giveaway(giveaway, user_id)
    keyboard = get_giveaway_keyboard(giveaway_id, user_id, is_creator, is_admin, giveaway['status'])

    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def show_participants(query, giveaway_id: int, page: int = 1):
    """Show participants list"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway:
        await query.answer("Розыгрыш не найден", show_alert=True)
        return

    text = format_participant_list(giveaway_id, page)
    keyboard = get_participants_keyboard(giveaway_id, page)
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def join_giveaway(query, user_id: int, giveaway_id: int):
    """Join giveaway"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway or giveaway['status'] != 'active':
        await query.answer("Розыгрыш недоступен", show_alert=True)
        return

    # Check channel subscription if required
    if giveaway['required_subscription'] and giveaway['channel_id']:
        try:
            member = await query.get_bot().get_chat_member(giveaway['channel_id'], user_id)
            if member.status in ['left', 'kicked']:
                await query.answer("❌ Нужно подписаться на канал!", show_alert=True)
                return
        except Exception:
            await query.answer("❌ Не удалось проверить подписку", show_alert=True)
            return

    if db.is_participant(giveaway_id, user_id):
        await query.answer("Вы уже участвуете!", show_alert=True)
        return

    db.add_user(user_id, query.from_user.username, query.from_user.first_name, query.from_user.last_name)
    db.add_participant(giveaway_id, user_id)
    await query.answer("✅ Вы участвуете в розыгрыше!")
    await view_giveaway(query, user_id, giveaway_id)


async def leave_giveaway(query, user_id: int, giveaway_id: int):
    """Leave giveaway"""
    db.remove_participant(giveaway_id, user_id)
    await query.answer("❌ Вы отменили участие")
    await view_giveaway(query, user_id, giveaway_id)


async def confirm_finish_giveaway(query, user_id: int, giveaway_id: int):
    """Confirm early finish"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway:
        await query.answer("Розыгрыш не найден", show_alert=True)
        return

    participant_count = db.get_participant_count(giveaway_id)
    text = f"⚠️ <b>Завершить розыгрыш #{giveaway_id} досрочно?</b>\n\n👥 Участников: {participant_count}\n🏆 Победителей: {giveaway['winners_count']}"
    keyboard = get_confirm_keyboard("finish", giveaway_id)
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def finish_giveaway(query, user_id: int, giveaway_id: int):
    """Finish giveaway and select winners"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway:
        await query.answer("Розыгрыш не найден", show_alert=True)
        return

    participants = db.get_participants(giveaway_id)
    if not participants:
        await query.edit_message_text(
            "❌ Нет участников для выбора победителя.",
            reply_markup=get_back_keyboard("view_giveaway:" + str(giveaway_id)),
            parse_mode=ParseMode.HTML
        )
        return

    winners = db.get_random_winners(giveaway_id, giveaway['winners_count'])
    db.finish_giveaway(giveaway_id, winners)
    db.log_admin_action(user_id, "finish_giveaway", target_giveaway_id=giveaway_id, details=f"Winners: {winners}")

    winner_users = [db.get_user(w) for w in winners]
    text = format_winner_announcement(giveaway, [{'user_id': w, 'place': i+1} for i, w in enumerate(winners)])
    await query.edit_message_text(text, reply_markup=get_winners_keyboard(giveaway_id), parse_mode=ParseMode.HTML)

    # Notify winners
    for winner in winner_users:
        if winner:
            try:
                await query.get_bot().send_message(
                    winner['user_id'],
                    f"🎉 <b>Поздравляем! Вы выиграли в розыгрыше #{giveaway_id}!</b>\n\n🎁 Приз: {giveaway['prize']}",
                    parse_mode=ParseMode.HTML
                )
            except Exception:
                pass


async def confirm_cancel_giveaway(query, user_id: int, giveaway_id: int):
    """Confirm cancellation"""
    text = f"⚠️ <b>Отменить розыгрыш #{giveaway_id}?</b>\n\nУчастники уведомлены не будут."
    keyboard = get_confirm_keyboard("cancel", giveaway_id)
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def cancel_giveaway(query, user_id: int, giveaway_id: int):
    """Cancel giveaway"""
    db.cancel_giveaway(giveaway_id)
    db.log_admin_action(user_id, "cancel_giveaway", target_giveaway_id=giveaway_id)
    await query.edit_message_text(
        f"❌ Розыгрыш #{giveaway_id} отменён.",
        reply_markup=get_main_keyboard(user_id),
        parse_mode=ParseMode.HTML
    )


async def show_winners(query, giveaway_id: int):
    """Show winners"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway or giveaway['status'] != 'finished':
        await query.answer("Розыгрыш не завершён", show_alert=True)
        return

    winners = db.get_winners(giveaway_id)
    text = format_winner_announcement(giveaway, winners)
    await query.edit_message_text(text, reply_markup=get_winners_keyboard(giveaway_id), parse_mode=ParseMode.HTML)


async def announce_winners(query, user_id: int, giveaway_id: int):
    """Announce winners in channel"""
    giveaway = db.get_giveaway(giveaway_id)
    if not giveaway or not giveaway['channel_id']:
        await query.answer("Канал не указан", show_alert=True)
        return

    winners = db.get_winners(giveaway_id)
    if not winners:
        await query.answer("Нет победителей", show_alert=True)
        return

    text = format_winner_announcement(giveaway, winners)
    try:
        await query.get_bot().send_message(
            giveaway['channel_id'],
            text,
            parse_mode=ParseMode.HTML
        )
        await query.answer("✅ Объявлено в канале!")
    except Exception as e:
        logger.error(f"Failed to announce in channel: {e}")
        await query.answer(f"❌ Ошибка: {e}", show_alert=True)


async def share_giveaway(query, giveaway_id: int):
    """Generate share link"""
    bot_username = (await query.get_bot().get_me()).username
    link = f"https://t.me/{bot_username}?start=giveaway_{giveaway_id}"
    await query.answer(f"Ссылка: {link}", show_alert=True)


# Giveaway creation flow
async def start_giveaway_creation(query, user_id: int):
    """Start giveaway creation"""
    await query.answer()
    giveaway_drafts[user_id] = {
        'prize': None,
        'description': '',
        'winners_count': 1,
        'duration_minutes': 60,
        'channel_id': None,
        'channel_username': None,
        'required_subscription': False
    }
    await show_giveaway_draft(query, user_id)


async def show_giveaway_draft(query, user_id: int):
    """Show current giveaway draft"""
    draft = giveaway_drafts.get(user_id, {})
    text = "🎁 <b>Создание розыгрыша</b>\n\n"
    text += f"🎁 Приз: {draft.get('prize') or '❌ Не указан'}\n"
    text += f"📄 Описание: {draft.get('description') or 'Не указано'}\n"
    text += f"🏆 Победителей: {draft.get('winners_count', 1)}\n"
    text += f"⏱ Длительность: {draft.get('duration_minutes', 60)} мин\n"
    text += f"📢 Канал: @{draft.get('channel_username') or 'Не выбран'}\n"
    text += f"🔒 Обязательная подписка: {'Да' if draft.get('required_subscription') else 'Нет'}\n"

    await query.edit_message_text(text, reply_markup=get_giveaway_creation_keyboard(), parse_mode=ParseMode.HTML)


async def handle_giveaway_setting(query, user_id: int, data: str):
    """Handle giveaway setting callbacks"""
    draft = giveaway_drafts.get(user_id)
    if not draft:
        await query.answer("Сессия истекла", show_alert=True)
        return

    setting = data[4:]  # Remove "set_"

    if setting == "prize":
        await query.edit_message_text(
            "🎁 <b>Введите название приза:</b>",
            reply_markup=get_back_keyboard("create_giveaway"),
            parse_mode=ParseMode.HTML
        )
        user_awaiting[user_id] = 'prize'

    elif setting == "description":
        await query.edit_message_text(
            "📄 <b>Введите описание розыгрыша (или '-' чтобы пропустить):</b>",
            reply_markup=get_back_keyboard("create_giveaway"),
            parse_mode=ParseMode.HTML
        )
        user_awaiting[user_id] = 'description'

    elif setting == "winners":
        await query.edit_message_text(
            f"🏆 <b>Введите количество победителей (1-{MAX_WINNERS}):</b>",
            reply_markup=get_back_keyboard("create_giveaway"),
            parse_mode=ParseMode.HTML
        )
        user_awaiting[user_id] = 'winners'

    elif setting == "duration":
        await query.edit_message_text(
            f"⏱ <b>Введите длительность в минутах ({MIN_GIVEAWAY_DURATION_MINUTES}-{MAX_GIVEAWAY_DURATION_DAYS*24*60}):</b>",
            reply_markup=get_back_keyboard("create_giveaway"),
            parse_mode=ParseMode.HTML
        )
        user_awaiting[user_id] = 'duration'

    elif setting == "channel":
        # Get user's channels first, then other channels
        user_channels = db.get_channels(active_only=True, user_id=user_id)
        other_channels = db.get_channels(active_only=True)
        # Filter out user's channels from other_channels
        user_channel_ids = {ch['channel_id'] for ch in user_channels}
        other_channels = [ch for ch in other_channels if ch['channel_id'] not in user_channel_ids]
        
        keyboard = []
        if user_channels:
            keyboard.append([InlineKeyboardButton("📁 Ваши каналы:", callback_data="noop")])
            for ch in user_channels:
                title = ch['channel_title'] or f"@{ch['channel_username']}"
                keyboard.append([InlineKeyboardButton(f"✅ {title}", callback_data=f"select_channel:{ch['channel_id']}")])
        
        if other_channels:
            if user_channels:
                keyboard.append([InlineKeyboardButton("📂 Другие каналы:", callback_data="noop")])
            for ch in other_channels:
                keyboard.append([InlineKeyboardButton(ch['channel_title'] or f"@{ch['channel_username']}", callback_data=f"select_channel:{ch['channel_id']}")])
        
        # Add button to add custom channel
        keyboard.append([InlineKeyboardButton("➕ Добавить свой канал", callback_data="add_custom_channel")])
        # Add button to add bot to channel (for regular users)
        keyboard.append([InlineKeyboardButton(
            "🤖 Добавить бота в канал",
            url="https://t.me/hsgiveaway_bot?startchannel=true"
        )])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="create_giveaway")])
        
        text = "📢 <b>Выберите канал для публикации:</b>\n\n"
        if not user_channels and not other_channels:
            text += "ℹ️ У вас пока нет сохранённых каналов. Нажмите кнопку ниже, чтобы добавить свой.\n\n"
        elif user_channels:
            text += "💡 Ваши сохранённые каналы отображаются сверху.\n\n"
        text += "💡 <i>Сначала добавьте бота админом в канал через кнопку ниже.</i>"
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.HTML
        )

    elif setting == "subscription":
        draft['required_subscription'] = not draft.get('required_subscription', False)
        await show_giveaway_draft(query, user_id)


async def handle_channel_selection(query, user_id: int, channel_id: int):
    """Handle channel selection for giveaway"""
    draft = giveaway_drafts.get(user_id)
    if not draft:
        return

    channel = db.get_channels()
    ch = next((c for c in channel if c['channel_id'] == channel_id), None)
    if ch:
        draft['channel_id'] = ch['channel_id']
        draft['channel_username'] = ch['channel_username']
        await show_giveaway_draft(query, user_id)


async def start_add_custom_channel(query, user_id: int):
    """Start adding custom channel for giveaway"""
    draft = giveaway_drafts.get(user_id)
    if not draft:
        await query.answer("Сессия истекла", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton(
            "🤖 Добавить бота в канал",
            url="https://t.me/hsgiveaway_bot?startchannel=true"
        )],
        [InlineKeyboardButton("🔙 Назад", callback_data="set_channel")],
    ]
    
    await query.edit_message_text(
        "📢 <b>Добавление вашего канала</b>\n\n"
        "1. Сначала <b>добавьте бота админом</b> в канал через кнопку ниже\n"
        "2. Затем перешлите любое сообщение из канала <b>или</b> введите @username канала\n\n"
        "⚠️ <b>Важно:</b> Бот должен быть администратором в канале с правом \"Отправка сообщений\".",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.HTML
    )
    user_awaiting[user_id] = 'add_custom_channel'


async def confirm_create_giveaway(query, user_id: int):
    """Confirm and create giveaway"""
    draft = giveaway_drafts.get(user_id)
    if not draft or not draft.get('prize'):
        await query.answer("Заполните обязательные поля!", show_alert=True)
        return

    giveaway_id = db.create_giveaway(
        creator_id=user_id,
        prize=draft['prize'],
        description=draft['description'],
        winners_count=draft['winners_count'],
        duration_minutes=draft['duration_minutes'],
        channel_id=draft['channel_id'],
        channel_username=draft['channel_username'],
        required_subscription=draft['required_subscription']
    )

    giveaway = db.get_giveaway(giveaway_id)
    giveaway_drafts.pop(user_id, None)

    # Post to channel if specified
    channel_posted = False
    if giveaway['channel_id']:
        try:
            text = format_giveaway(giveaway)
            keyboard = get_giveaway_keyboard(giveaway_id, user_id, True, False, 'active')
            msg = await query.get_bot().send_message(
                giveaway['channel_id'],
                text,
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )
            db.update_giveaway(giveaway_id, message_id=msg.message_id)
            channel_posted = True
        except Exception as e:
            logger.error(f"Failed to post to channel: {e}")

    # Build response text with channel posting status
    response_text = format_giveaway_created(giveaway)
    if giveaway['channel_id']:
        if channel_posted:
            response_text += "\n\n✅ <b>Розыгрыш опубликован в канале!</b>"
        else:
            response_text += (
                "\n\n⚠️ <b>Не удалось опубликовать в канале.</b>\n"
                "Проверьте: бот должен быть админом в канале с правом \"Отправка сообщений\".\n"
                "Можете опубликовать вручную: /admin → Управление каналами."
            )
    
    await query.edit_message_text(
        response_text,
        reply_markup=get_main_keyboard(user_id),
        parse_mode=ParseMode.HTML
    )


# Admin panel handlers
async def show_admin_users(query, page: int = 1):
    """Show admin users list"""
    text = "👥 <b>Управление пользователями</b>\n\nВыберите пользователя:"
    keyboard = get_user_management_keyboard(page)
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def show_admin_user_actions(query, target_id: int):
    """Show actions for specific user"""
    user = db.get_user(target_id)
    if not user:
        await query.answer("Пользователь не найден", show_alert=True)
        return

    text = format_user_profile(user)
    keyboard = get_user_action_keyboard(target_id, user['is_admin'], user['is_banned'])
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def grant_admin(query, admin_id: int, target_id: int):
    """Grant admin rights"""
    if target_id == admin_id:
        await query.answer("Нельзя назначить себя", show_alert=True)
        return

    db.set_admin(target_id, True)
    db.log_admin_action(admin_id, "grant_admin", target_user_id=target_id)
    await query.answer("✅ Админка выдана")
    await show_admin_user_actions(query, target_id)


async def revoke_admin(query, admin_id: int, target_id: int):
    """Revoke admin rights"""
    if target_id == admin_id:
        await query.answer("Нельзя снять себя", show_alert=True)
        return

    db.set_admin(target_id, False)
    db.log_admin_action(admin_id, "revoke_admin", target_user_id=target_id)
    await query.answer("✅ Админка снята")
    await show_admin_user_actions(query, target_id)


async def ban_user(query, admin_id: int, target_id: int):
    """Ban user"""
    if target_id == admin_id:
        await query.answer("Нельзя забанить себя", show_alert=True)
        return

    db.ban_user(target_id, True)
    db.log_admin_action(admin_id, "ban_user", target_user_id=target_id)
    await query.answer("🚫 Пользователь забанен")
    await show_admin_user_actions(query, target_id)


async def unban_user(query, admin_id: int, target_id: int):
    """Unban user"""
    db.ban_user(target_id, False)
    db.log_admin_action(admin_id, "unban_user", target_user_id=target_id)
    await query.answer("✅ Пользователь разбанен")
    await show_admin_user_actions(query, target_id)


async def show_admin_channels(query):
    """Show admin channels"""
    text = "📢 <b>Управление каналами</b>\n\nВыберите канал:"
    keyboard = get_channel_management_keyboard()
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def show_admin_channel_actions(query, channel_id: int):
    """Show channel actions"""
    channels = db.get_channels()
    channel = next((c for c in channels if c['channel_id'] == channel_id), None)
    if not channel:
        await query.answer("Канал не найден", show_alert=True)
        return

    text = format_channel_info(channel)
    keyboard = get_channel_action_keyboard(channel_id, channel['bot_is_admin'])
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def start_add_channel(query, user_id: int):
    """Start adding channel"""
    await query.edit_message_text(
        "📢 <b>Добавление канала</b>\n\n"
        "Перешлите любое сообщение из канала или введите @username канала.\n"
        "Бот должен быть администратором в канале.",
        reply_markup=get_back_keyboard("admin_channels"),
        parse_mode=ParseMode.HTML
    )
    user_awaiting[user_id] = 'add_channel'


async def check_channel_admin(query, channel_id: int):
    """Check if bot is admin in channel"""
    try:
        bot = query.get_bot()
        member = await bot.get_chat_member(channel_id, bot.id)
        is_admin = member.status in ['administrator', 'creator']
        db.update_channel_admin_status(channel_id, is_admin)
        await query.answer(f"✅ Бот {'админ' if is_admin else 'НЕ админ'} в канале")
        await show_admin_channel_actions(query, channel_id)
    except Exception as e:
        await query.answer(f"❌ Ошибка: {e}", show_alert=True)


async def confirm_remove_channel(query, channel_id: int):
    """Confirm channel removal"""
    keyboard = get_confirm_keyboard("remove_channel", channel_id=channel_id)
    await query.edit_message_text(
        "⚠️ <b>Удалить канал?</b>",
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML
    )


async def remove_channel(query, channel_id: int):
    """Remove channel"""
    db.remove_channel(channel_id)
    await query.answer("✅ Канал удалён")
    await show_admin_channels(query)


async def show_admin_logs(query, page: int = 1):
    """Show admin logs"""
    logs, total = db.get_admin_logs(page)
    total_pages = (total + 19) // 20

    text = f"📝 <b>Логи админа</b> (стр. {page}/{total_pages})\n\n"
    for log in logs:
        admin_name = f"@{log['admin_username']}" if log['admin_username'] else log['admin_first_name']
        target = ""
        if log['target_user_id']:
            target += f" пользователь {log['target_user_id']}"
        if log['target_giveaway_id']:
            target += f" розыгрыш #{log['target_giveaway_id']}"
        text += f"🕐 {log['created_at'][:19]} | {admin_name} | {log['action']}{target}\n"
        if log['details']:
            text += f"   📝 {log['details']}\n"

    keyboard = get_pagination_keyboard(page, total_pages, "admin_logs")
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def show_admin_settings(query):
    """Show admin settings"""
    text = """
⚙️ <b>Настройки бота</b>

Функция в разработке. Доступные настройки:
• Язык по умолчанию
• Макс. длительность розыгрыша
• Макс. количество победителей
• Обязательная подписка по умолчанию
"""
    await query.edit_message_text(text, reply_markup=get_back_keyboard("admin_panel"), parse_mode=ParseMode.HTML)


# Broadcast handlers
async def start_broadcast(query, user_id: int):
    """Start broadcast"""
    broadcast_data[user_id] = {}
    await query.edit_message_text(
        "📢 <b>Рассылка</b>\n\nВведите сообщение для рассылки (поддерживается HTML):",
        reply_markup=get_back_keyboard("admin_panel"),
        parse_mode=ParseMode.HTML
    )
    user_awaiting[user_id] = 'broadcast_message'


async def confirm_broadcast(query, user_id: int, target: str):
    """Confirm broadcast"""
    data = broadcast_data.get(user_id, {})
    message = data.get('message')
    if not message:
        await query.answer("Сообщение не задано", show_alert=True)
        return

    # Count recipients
    if target == 'all':
        count = db.get_stats()['total_users']
    elif target == 'admins':
        count = len(db.get_all_admins())
    else:
        count = db.get_stats()['total_participants']

    text = format_broadcast_confirm(count, target)
    broadcast_data[user_id]['target'] = target
    keyboard = get_broadcast_keyboard()
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


async def execute_broadcast(bot, user_id: int, message: str, target: str):
    """Execute broadcast"""
    users = []
    if target == 'all':
        users, _ = db.get_all_users(1, 10000)
    elif target == 'admins':
        users = db.get_all_admins()
    else:
        # Participants - get unique users from participants
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT u.* FROM users u
                JOIN participants p ON u.user_id = p.user_id
                WHERE u.is_banned = 0
            """)
            users = [dict(row) for row in cursor.fetchall()]

    sent = 0
    failed = 0
    for user in users:
        try:
            await bot.send_message(user['user_id'], message, parse_mode=ParseMode.HTML)
            sent += 1
            await asyncio.sleep(0.05)  # Rate limiting
        except Exception:
            failed += 1

    return sent, failed


# Message handler for conversation states
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages for conversation states"""
    user = update.effective_user
    awaiting = user_awaiting.get(user.id)

    if not awaiting:
        return

    text = update.message.text.strip()

    if awaiting == 'prize':
        if len(text) > 200:
            await update.message.reply_text("❌ Приз слишком длинный (макс. 200 символов)")
            return
        giveaway_drafts[user.id]['prize'] = text
        user_awaiting.pop(user.id, None)
        await update.message.reply_text("✅ Приз сохранён", reply_markup=get_giveaway_creation_keyboard())

    elif awaiting == 'description':
        if text == '-':
            text = ''
        if len(text) > 1000:
            await update.message.reply_text("❌ Описание слишком длинное (макс. 1000 символов)")
            return
        giveaway_drafts[user.id]['description'] = text
        user_awaiting.pop(user.id, None)
        await update.message.reply_text("✅ Описание сохранено", reply_markup=get_giveaway_creation_keyboard())

    elif awaiting == 'winners':
        try:
            count = int(text)
            if not 1 <= count <= MAX_WINNERS:
                raise ValueError
            giveaway_drafts[user.id]['winners_count'] = count
            user_awaiting.pop(user.id, None)
            await update.message.reply_text("✅ Количество победителей сохранено", reply_markup=get_giveaway_creation_keyboard())
        except ValueError:
            await update.message.reply_text(f"❌ Введите число от 1 до {MAX_WINNERS}")

    elif awaiting == 'duration':
        try:
            minutes = int(text)
            max_minutes = MAX_GIVEAWAY_DURATION_DAYS * 24 * 60
            if not MIN_GIVEAWAY_DURATION_MINUTES <= minutes <= max_minutes:
                raise ValueError
            giveaway_drafts[user.id]['duration_minutes'] = minutes
            user_awaiting.pop(user.id, None)
            await update.message.reply_text("✅ Длительность сохранена", reply_markup=get_giveaway_creation_keyboard())
        except ValueError:
            await update.message.reply_text(f"❌ Введите минуты от {MIN_GIVEAWAY_DURATION_MINUTES} до {max_minutes}")

    elif awaiting == 'add_channel':
        # Try to get channel from forwarded message or username
        channel_id = None
        channel_username = None
        channel_title = None

        # Handle forwarded messages (v20+ uses forward_origin)
        if update.message.forward_origin and isinstance(update.message.forward_origin, MessageOriginChannel):
            chat = update.message.forward_origin.chat
            if chat.type == 'channel':
                channel_id = chat.id
                channel_username = chat.username
                channel_title = chat.title
        # Fallback for older updates - safely check attribute existence
        elif getattr(update.message, 'forward_from_chat', None):
            chat = update.message.forward_from_chat
            if chat.type == 'channel':
                channel_id = chat.id
                channel_username = chat.username
                channel_title = chat.title
        elif text.startswith('@'):
            channel_username = text[1:]
            try:
                chat = await context.bot.get_chat(text)
                channel_id = chat.id
                channel_title = chat.title
            except Exception:
                pass
        elif text.lstrip('-').isdigit():
            channel_id = int(text)
            try:
                chat = await context.bot.get_chat(channel_id)
                channel_username = chat.username
                channel_title = chat.title
            except Exception:
                pass

        if not channel_id:
            await update.message.reply_text("❌ Не удалось определить канал. Перешлите сообщение из канала или введите @username")
            return

        # Check bot is admin
        try:
            member = await context.bot.get_chat_member(channel_id, context.bot.id)
            if member.status not in ['administrator', 'creator']:
                await update.message.reply_text("⚠️ Бот не является админом в этом канале. Добавьте бота как админа.")
                return
        except Exception:
            await update.message.reply_text("❌ Не удалось проверить права бота")
            return

        db.add_channel(channel_id, channel_username, channel_title, user.id, True)
        user_awaiting.pop(user.id, None)
        await update.message.reply_text(f"✅ Канал @{channel_username or channel_id} добавлен!", reply_markup=get_admin_keyboard())

    elif awaiting == 'add_custom_channel':
        # Try to get channel from forwarded message or username (for giveaway creation)
        channel_id = None
        channel_username = None
        channel_title = None

        # Handle forwarded messages (v20+ uses forward_origin)
        if update.message.forward_origin and isinstance(update.message.forward_origin, MessageOriginChannel):
            chat = update.message.forward_origin.chat
            if chat.type == 'channel':
                channel_id = chat.id
                channel_username = chat.username
                channel_title = chat.title
        # Fallback for older updates - safely check attribute existence
        elif getattr(update.message, 'forward_from_chat', None):
            chat = update.message.forward_from_chat
            if chat.type == 'channel':
                channel_id = chat.id
                channel_username = chat.username
                channel_title = chat.title
        elif text.startswith('@'):
            channel_username = text[1:]
            try:
                chat = await context.bot.get_chat(text)
                channel_id = chat.id
                channel_title = chat.title
            except Exception:
                pass
        elif text.lstrip('-').isdigit():
            channel_id = int(text)
            try:
                chat = await context.bot.get_chat(channel_id)
                channel_username = chat.username
                channel_title = chat.title
            except Exception:
                pass

        if not channel_id:
            await update.message.reply_text("❌ Не удалось определить канал. Перешлите сообщение из канала или введите @username")
            return

        # Check bot is admin
        try:
            member = await context.bot.get_chat_member(channel_id, context.bot.id)
            if member.status not in ['administrator', 'creator']:
                await update.message.reply_text("⚠️ Бот не является админом в этом канале. Добавьте бота как админа с правом \"Отправка сообщений\".")
                return
        except Exception:
            await update.message.reply_text("❌ Не удалось проверить права бота")
            return

        # Save channel to database for this user (so it appears in their list next time)
        db.add_channel(channel_id, channel_username, channel_title, user.id, True)

        # Save to current giveaway draft
        draft = giveaway_drafts.get(user.id)
        if draft:
            draft['channel_id'] = channel_id
            draft['channel_username'] = channel_username
            user_awaiting.pop(user.id, None)
            await update.message.reply_text(
                f"✅ Канал @{channel_username or channel_id} выбран для розыгрыша!",
                reply_markup=get_giveaway_creation_keyboard()
            )
        else:
            await update.message.reply_text("❌ Сессия создания розыгрыша истекла. Начните заново.", reply_markup=get_main_keyboard(user.id))

    elif awaiting == 'broadcast_message':
        broadcast_data[user.id]['message'] = text
        user_awaiting.pop(user.id, None)
        keyboard = get_broadcast_keyboard()
        await update.message.reply_text(
            format_broadcast_confirm(0, 'all').replace("📝 Сообщение будет отправлено: <b>всем пользователям</b>", ""),
            reply_markup=keyboard,
            parse_mode=ParseMode.HTML
        )

    # Deep linking for giveaway
    if text.startswith('/start giveaway_'):
        try:
            giveaway_id = int(text.split('_')[1])
            giveaway = db.get_giveaway(giveaway_id)
            if giveaway and giveaway['status'] == 'active':
                await view_giveaway(update, user.id, giveaway_id)
            else:
                await update.message.reply_text("Розыгрыш не найден или завершён", reply_markup=get_main_keyboard(user.id))
        except Exception:
            await start(update, context)


# Scheduled job to finish expired giveaways
async def check_expired_giveaways(context: ContextTypes.DEFAULT_TYPE):
    """Check and finish expired giveaways"""
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, creator_id, winners_count FROM giveaways
            WHERE status = 'active' AND end_time <= datetime('now')
        """)
        expired = cursor.fetchall()

    for giveaway_id, creator_id, winners_count in expired:
        participants = db.get_participants(giveaway_id)
        if participants:
            winners = db.get_random_winners(giveaway_id, winners_count)
            db.finish_giveaway(giveaway_id, winners)
            db.log_admin_action(0, "auto_finish", target_giveaway_id=giveaway_id, details=f"Winners: {winners}")

            # Announce in channel
            giveaway = db.get_giveaway(giveaway_id)
            if giveaway and giveaway['channel_id']:
                try:
                    winner_data = [{'user_id': w, 'place': i+1} for i, w in enumerate(winners)]
                    text = format_winner_announcement(giveaway, winner_data)
                    await context.bot.send_message(giveaway['channel_id'], text, parse_mode=ParseMode.HTML)
                except Exception as e:
                    logger.error(f"Failed to announce in channel: {e}")


def main():
    """Main function"""
    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("admin", admin_command))
    application.add_handler(CommandHandler("menu", start))

    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))

    # Add error handler
    application.add_error_handler(error_handler)

    # Schedule job to check expired giveaways
    application.job_queue.run_repeating(check_expired_giveaways, interval=60, first=10)

    # Run bot
    logger.info("Bot started!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()