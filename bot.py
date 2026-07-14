import asyncio
import logging
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

from config import BOT_TOKEN, OWNER_ID, CHANNEL_ID, DAILY_BONUS, REDEEM_COST, REFERRAL_BONUS
import database as db

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ---- Helper Functions ----
async def is_member(user_id, context):
    """Check if user is member of the required channel."""
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except:
        return False

def generate_referral_link(user_id):
    return f"https://t.me/{context.bot.username}?start={user_id}"

# ---- Command Handlers ----
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    
    # Check if user is already in DB
    db.create_user(user_id, user.username, user.first_name)
    
    # Check membership
    if not await is_member(user_id, context):
        keyboard = [[InlineKeyboardButton("📢 Join Must Join", url=f"https://t.me/{CHANNEL_ID[1:] if CHANNEL_ID.startswith('@') else CHANNEL_ID}")],
                    [InlineKeyboardButton("✅ I've joined – Verify", callback_data="verify_membership")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "🌟 Welcome! Please join our channel to unlock rewards.\n\n"
            "After joining, click the verify button.",
            reply_markup=reply_markup
        )
        return
    
    # If referral parameter exists (start=xxxx)
    if context.args:
        referrer_id = int(context.args[0])
        if referrer_id != user_id:
            # Add referral bonus
            db.add_referral(referrer_id, user_id)
            db.update_balance(referrer_id, REFERRAL_BONUS)
            db.add_transaction(referrer_id, REFERRAL_BONUS, "referral", f"Referred {user.first_name}")
    
    # Show main menu
    keyboard = [
        [InlineKeyboardButton("💰 Wallet", callback_data="wallet"),
         InlineKeyboardButton("🎁 Rewards", callback_data="rewards")],
        [InlineKeyboardButton("👥 Invite", callback_data="invite"),
         InlineKeyboardButton("📆 Daily", callback_data="daily")],
        [InlineKeyboardButton("📜 History", callback_data="history")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        f"Welcome aboard, {user.first_name}! 🎉\nUse the buttons below to navigate.",
        reply_markup=reply_markup
    )

async def verify_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if await is_member(user_id, context):
        await query.edit_message_text("✅ Verified! You have access to all features. Use /start again to see menu.")
        # Auto-show menu again
        keyboard = [
            [InlineKeyboardButton("💰 Wallet", callback_data="wallet"),
             InlineKeyboardButton("🎁 Rewards", callback_data="rewards")],
            [InlineKeyboardButton("👥 Invite", callback_data="invite"),
             InlineKeyboardButton("📆 Daily", callback_data="daily")],
            [InlineKeyboardButton("📜 History", callback_data="history")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text("Main Menu:", reply_markup=reply_markup)
    else:
        await query.edit_message_text("❌ You haven't joined the channel yet. Please join and click verify again.")

# ---- Feature Handlers ----
async def wallet_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user = db.get_user(user_id)
    balance = user[3] if user else 0
    lifetime = user[4] if user else 0
    text = f"💰 Wallet\n\nBalance: {balance} points\nLifetime earned: {lifetime}"
    await query.edit_message_text(text)

async def invite_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    referrer_id = user_id
    link = f"https://t.me/{context.bot.username}?start={referrer_id}"
    count = db.get_referral_count(referrer_id)
    text = f"👥 Invite Friends\n\nYour referral link:\n{link}\n\nInvited so far: {count}\nEarn {REFERRAL_BONUS} points per verified referral."
    keyboard = [[InlineKeyboardButton("📤 Share", switch_inline_query=f"Join me on this bot: {link}")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(text, reply_markup=reply_markup)

async def daily_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    last = db.get_last_daily(user_id)
    now = datetime.now()
    if last:
        last_date = datetime.fromisoformat(last)
        if (now - last_date) < timedelta(days=1):
            await query.edit_message_text("⏳ You already claimed your daily bonus today. Come back tomorrow!")
            return
    # Claim
    db.update_balance(user_id, DAILY_BONUS)
    db.add_transaction(user_id, DAILY_BONUS, "daily", "Daily bonus claimed")
    db.set_last_daily(user_id)
    await query.edit_message_text(f"✅ Daily bonus claimed!\n+{DAILY_BONUS} points added to your wallet.")

async def history_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    transactions = db.get_transactions(user_id, 10)
    if not transactions:
        await query.edit_message_text("📜 History\n\nNo activity yet.")
        return
    text = "📜 History (last 10):\n\n"
    for amt, typ, desc, ts in transactions:
        sign = "+" if amt > 0 else ""
        text += f"{ts[:10]} {typ}: {sign}{amt} pts - {desc}\n"
    await query.edit_message_text(text)

async def rewards_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    # Only one reward: cost 5 pts
    keyboard = [[InlineKeyboardButton(f"Redeem (Cost: {REDEEM_COST} pts)", callback_data="redeem")],
                [InlineKeyboardButton("🔙 Back", callback_data="back_to_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    text = "🎁 Rewards Catalog\n\nOnly one reward available:\n-  Code – 10 pts"
    await query.edit_message_text(text, reply_markup=reply_markup)

async def redeem_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user = db.get_user(user_id)
    balance = user[3] if user else 0
    
    if balance < REDEEM_COST:
        await query.edit_message_text(f"❌ Insufficient points! You have {balance} points, need {REDEEM_COST}.")
        return
    
    # Get an unused key from pool
    key_data = db.get_unused_key()
    if not key_data:
        await query.edit_message_text("❌ Sorry, no redemption keys available at the moment. Please contact admin.")
        return
    
    key_id, key_code = key_data
    
    # Deduct points
    db.update_balance(user_id, -REDEEM_COST)
    db.add_transaction(user_id, -REDEEM_COST, "redeem", f"Redeemed code: {key_code}")
    db.mark_key_used(key_id, user_id)
    db.add_redemption(user_id, key_id, REDEEM_COST)
    
    # Send code + channel link
    channel_link = f"https://t.me/{CHANNEL_ID[1:] if CHANNEL_ID.startswith('@') else CHANNEL_ID}"
    text = f"✅ Redemption successful!\n\nYour code: `{key_code}`\n\n🔗 Join our channel: {channel_link}\n\nThank you!"
    await query.edit_message_text(text, parse_mode="Markdown")

async def back_to_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    # Re-display main menu
    keyboard = [
        [InlineKeyboardButton("💰 Wallet", callback_data="wallet"),
         InlineKeyboardButton("🎁 Rewards", callback_data="rewards")],
        [InlineKeyboardButton("👥 Invite", callback_data="invite"),
         InlineKeyboardButton("📆 Daily", callback_data="daily")],
        [InlineKeyboardButton("📜 History", callback_data="history")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Main Menu:", reply_markup=reply_markup)

# ---- Owner Panel (Admin Commands) ----
async def addkey(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text("⛔ Unauthorized.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /addkey <key_code>")
        return
    key = " ".join(context.args)
    success = db.add_key(key)
    if success:
        await update.message.reply_text(f"✅ Key `{key}` added successfully.")
    else:
        await update.message.reply_text(f"❌ Key `{key}` already exists or invalid.")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text("⛔ Unauthorized.")
        return
    total = db.total_users()
    redeemed = db.total_redeemed()
    unused = db.unused_keys_count()
    text = f"📊 Statistics\n\nTotal Users: {total}\nTotal Redemptions: {redeemed}\nUnused Keys: {unused}"
    await update.message.reply_text(text)

async def listkeys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text("⛔ Unauthorized.")
        return
    keys = db.list_unused_keys(20)
    if not keys:
        await update.message.reply_text("No unused keys available.")
        return
    text = "🔑 Unused Keys (max 20):\n" + "\n".join(keys)
    await update.message.reply_text(text)

async def redeem_log(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text("⛔ Unauthorized.")
        return
    # Fetch last 10 redemptions
    conn = sqlite3.connect(db.DB_NAME)
    c = conn.cursor()
    c.execute('''SELECT r.timestamp, u.username, u.first_name, k.key, r.points_spent
                 FROM redemptions r
                 JOIN users u ON r.user_id = u.user_id
                 JOIN keys k ON r.key_id = k.id
                 ORDER BY r.timestamp DESC LIMIT 10''')
    rows = c.fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("No redemptions yet.")
        return
    text = "📋 Last 10 Redemptions:\n\n"
    for ts, username, fname, key, pts in rows:
        text += f"{ts[:10]} {fname} (@{username}) redeemed {key} for {pts} pts\n"
    await update.message.reply_text(text)

# ---- Fallback ----
async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Unknown command. Use /start to begin.")

# ---- Main ----
def main():
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Commands
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("addkey", addkey))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("listkeys", listkeys))
    application.add_handler(CommandHandler("redeemlog", redeem_log))
    
    # Callbacks
    application.add_handler(CallbackQueryHandler(verify_callback, pattern="^verify_membership$"))
    application.add_handler(CallbackQueryHandler(wallet_callback, pattern="^wallet$"))
    application.add_handler(CallbackQueryHandler(invite_callback, pattern="^invite$"))
    application.add_handler(CallbackQueryHandler(daily_callback, pattern="^daily$"))
    application.add_handler(CallbackQueryHandler(history_callback, pattern="^history$"))
    application.add_handler(CallbackQueryHandler(rewards_callback, pattern="^rewards$"))
    application.add_handler(CallbackQueryHandler(redeem_callback, pattern="^redeem$"))
    application.add_handler(CallbackQueryHandler(back_to_menu_callback, pattern="^back_to_menu$"))
    
    # Unknown
    application.add_handler(MessageHandler(filters.COMMAND, unknown))
    
    # Init DB
    db.init_db()
    
    print("Bot started...")
    application.run_polling()

if __name__ == "__main__":
    main()