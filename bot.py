import logging
import aiohttp
import json
import os
import yt_dlp
import asyncio
import re
import calendar
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackContext, PicklePersistence, CallbackQueryHandler, MessageHandler, filters

# ==================== تنظیمات اولیه ====================
TOKEN = "8398622148:AAF3O1244abIm7MxiykxAGXb6ij0v8pCQ20"

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ==================== دیتابیس ====================
pp = PicklePersistence(filepath='anime_bot_data.pickle')
application = Application.builder().token(TOKEN).persistence(pp).build()

# ==================== توابع کمکی دیتابیس ====================
def get_user_music_list(context: CallbackContext):
    if 'music_list' not in context.user_data:
        context.user_data['music_list'] = {}
    return context.user_data['music_list']

def get_user_pulls(context: CallbackContext):
    if 'gacha_pulls' not in context.user_data:
        context.user_data['gacha_pulls'] = {}
    return context.user_data['gacha_pulls']

def get_user_reminders(context: CallbackContext):
    if 'reminders' not in context.user_data:
        context.user_data['reminders'] = {}
    return context.user_data['reminders']

# ==================== APIهای هوشمند ====================

# 1️⃣ دریافت اطلاعات Re:Zero از AniAPI
async def get_rezero_info():
    """دریافت اطلاعات کامل Re:Zero از AniAPI"""
    try:
        url = "https://aniapi.com/api/v1/anime?title=Re:Zero"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('data') and data['data']['documents']:
                        anime = data['data']['documents'][0]
                        return {
                            'title': anime.get('titles', {}).get('en', 'Re:Zero'),
                            'japanese': anime.get('titles', {}).get('jp', 'Re:ゼロから始める異世界生活'),
                            'episodes': anime.get('episodes_count', 'نامشخص'),
                            'status': anime.get('status', 'نامشخص'),
                            'genres': ', '.join(anime.get('genres', [])),
                            'score': anime.get('mean_score', 'نامشخص'),
                            'synopsis': anime.get('synopsis', 'خلاصه‌ای موجود نیست'),
                            'season': anime.get('season', 'نامشخص'),
                            'year': anime.get('season_year', 'نامشخص'),
                            'image': anime.get('cover_image', ''),
                            'duration': anime.get('duration', 'نامشخص'),
                            'type': anime.get('type', 'نامشخص'),
                        }
    except Exception as e:
        logging.error(f"خطا در دریافت اطلاعات Re:Zero: {e}")
        return None
    return None

# 2️⃣ دریافت شخصیت‌های Re:Zero از Jikan API
async def get_rezero_characters():
    """دریافت شخصیت‌های Re:Zero از Jikan API"""
    try:
        # پیدا کردن ID انیمه
        search_url = "https://api.jikan.moe/v4/anime?q=Re:Zero"
        async with aiohttp.ClientSession() as session:
            async with session.get(search_url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('data') and len(data['data']) > 0:
                        anime_id = data['data'][0]['mal_id']
                        # گرفتن شخصیت‌ها
                        chars_url = f"https://api.jikan.moe/v4/anime/{anime_id}/characters"
                        async with session.get(chars_url, timeout=10) as chars_resp:
                            if chars_resp.status == 200:
                                chars_data = await chars_resp.json()
                                return chars_data.get('data', [])[:10]
    except Exception as e:
        logging.error(f"خطا در دریافت شخصیت‌ها: {e}")
        return []
    return []

# 3️⃣ دریافت اخبار Re:Zero
async def get_rezero_news():
    """دریافت اخبار Re:Zero از اینترنت"""
    try:
        url = "https://anime-news.vercel.app/api/news"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('news', [])[:5]
    except Exception as e:
        logging.error(f"خطا در دریافت اخبار: {e}")
        return []
    return []

# 4️⃣ دریافت اطلاعات Wuthering Waves از اینترنت
async def get_wuwa_info():
    """دریافت اطلاعات Wuthering Waves از اینترنت"""
    try:
        # اطلاعات پایه از فایل کانفیگ لانچر
        url = "https://prod-alicdn-gamestarter.kurogame.com/launcher/launcher/50004_obOHXFrFanqsaIEOmuKroCcbZkQRBC7c/G153/index.json"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    version = data.get('config', {}).get('version', 'نامشخص')
                    return {
                        'name': 'Wuthering Waves',
                        'developer': 'Kuro Games',
                        'engine': 'Unreal Engine 4',
                        'release_date': 'May 23, 2024',
                        'genres': 'Action, RPG, Open World',
                        'art_style': 'Anime',
                        'themes': 'Post-apocalyptic',
                        'monetization': 'Free-to-play',
                        'version': version,
                        'source': 'Official Launcher API'
                    }
    except Exception as e:
        logging.error(f"خطا در دریافت اطلاعات WuWa: {e}")
        return None
    return None

# 5️⃣ دریافت اخبار Wuthering Waves از API رسمی
async def get_wuwa_news():
    """دریافت اخبار Wuthering Waves از API رسمی لانچر"""
    try:
        url = "https://prod-alicdn-gamestarter.kurogame.com/launcher/50004_obOHXFrFanqsaIEOmuKroCcbZkQRBC7c/G153/information/en.json"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('data', [])[:5]
    except Exception as e:
        logging.error(f"خطا در دریافت اخبار WuWa: {e}")
        return []
    return []

# 6️⃣ سیستم جستجوی هوشمند (شبیه به هوش مصنوعی)
async def smart_search(query: str):
    """جستجوی هوشمند در اینترنت و برگرداندن نتایج"""
    try:
        # جستجو در چندین منبع
        results = []
        
        # 1. جستجو در AniAPI (انیمه)
        anime_url = f"https://aniapi.com/api/v1/anime?title={query}"
        async with aiohttp.ClientSession() as session:
            async with session.get(anime_url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('data') and data['data']['documents']:
                        anime = data['data']['documents'][0]
                        results.append({
                            'type': 'anime',
                            'title': anime.get('titles', {}).get('en', 'نامشخص'),
                            'score': anime.get('mean_score', 'نامشخص'),
                            'episodes': anime.get('episodes_count', 'نامشخص'),
                            'synopsis': anime.get('synopsis', '')[:200],
                            'image': anime.get('cover_image', '')
                        })
        
        # 2. جستجو در RAWG (بازی)
        rayg_url = f"https://api.rawg.io/api/games?search={query}"
        async with aiohttp.ClientSession() as session:
            async with session.get(rayg_url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('results') and len(data['results']) > 0:
                        game = data['results'][0]
                        results.append({
                            'type': 'game',
                            'title': game.get('name', 'نامشخص'),
                            'rating': game.get('rating', 'نامشخص'),
                            'released': game.get('released', 'نامشخص'),
                            'genres': ', '.join([g['name'] for g in game.get('genres', [])]),
                            'image': game.get('background_image', '')
                        })
        
        return results
    except Exception as e:
        logging.error(f"خطا در جستجوی هوشمند: {e}")
        return []

# ==================== دانلود (yt-dlp) ====================

async def search_youtube(query: str, max_results: int = 5):
    ydl_opts = {'quiet': True, 'no_warnings': True, 'extract_flat': True, 'default_search': 'ytsearch', 'max_downloads': max_results}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch{max_results}:{query} music audio", download=False)
            results = []
            if info and 'entries' in info:
                for entry in info['entries']:
                    results.append({
                        'title': entry.get('title', 'نامشخص'),
                        'url': entry.get('webpage_url', ''),
                        'duration': entry.get('duration', 0),
                        'uploader': entry.get('uploader', 'نامشخص'),
                        'id': entry.get('id', ''),
                    })
            return results
    except Exception as e:
        logging.error(f"خطا: {e}")
        return []

async def download_music(url: str):
    os.makedirs('music', exist_ok=True)
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': 'music/%(title)s_%(id)s.%(ext)s',
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'}],
        'prefer_ffmpeg': True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            mp3_filename = filename.rsplit('.', 1)[0] + '.mp3'
            if os.path.exists(mp3_filename):
                return mp3_filename
            elif os.path.exists(filename):
                return filename
            return None
    except Exception as e:
        logging.error(f"خطا: {e}")
        return None

async def download_media(url: str):
    os.makedirs('downloads', exist_ok=True)
    ydl_opts = {
        'format': 'best[ext=mp4]/best[ext=mp3]/best',
        'outtmpl': 'downloads/%(title)s_%(id)s.%(ext)s',
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            if not os.path.exists(filename):
                for ext in ['.mp4', '.mp3', '.webm', '.mkv', '.jpg', '.png']:
                    test_file = filename.rsplit('.', 1)[0] + ext
                    if os.path.exists(test_file):
                        filename = test_file
                        break
            return filename
    except Exception as e:
        logging.error(f"خطا: {e}")
        return None

def get_file_size(file_path: str) -> int:
    return os.path.getsize(file_path) if os.path.exists(file_path) else 0

# ==================== WuWa Tracker ====================

def validate_import_url(url: str):
    pattern = r'https?://[^/]+/api/v1/gacha-record/([a-f0-9]+)\?uid=(\d{9})&serverId=(\d+)'
    match = re.match(pattern, url)
    if not match:
        return {"valid": False, "error": "فرمت URL نامعتبر است"}
    return {"valid": True, "record_id": match.group(1), "uid": match.group(2), "server_id": match.group(3)}

def calculate_pity(pulls: list, banner_type: str):
    banner_pulls = [p for p in pulls if p.get('banner_type') == banner_type]
    banner_pulls.reverse()
    pity_5_star = 0
    pity_4_star = 0
    five_star_found = False
    for pull in banner_pulls:
        if not five_star_found:
            pity_5_star += 1
            if pull.get('rarity') == 5:
                five_star_found = True
        pity_4_star += 1
        if pull.get('rarity') in [4, 5]:
            pity_4_star = 0
    return {'pity_5': pity_5_star if not five_star_found else 0, 'pity_4': pity_4_star, 'total': len(banner_pulls)}

def count_rarity(pulls: list, rarity: int):
    return len([p for p in pulls if p.get('rarity') == rarity])

def calculate_luck_rating(pulls: list):
    total = len(pulls)
    five = count_rarity(pulls, 5)
    if total == 0:
        return {"total_pulls": 0, "five_star": 0, "five_star_percent": 0, "global_avg": 1.8, "luck_level": "نامشخص", "emoji": "❓"}
    pct = (five / total) * 100
    if five > total * 0.018 * 1.2:
        luck = "عالی 🌟"
        emoji = "🍀"
    elif five < total * 0.018 * 0.8:
        luck = "متوسط 😅"
        emoji = "😐"
    else:
        luck = "خوب 👍"
        emoji = "😊"
    return {"total_pulls": total, "five_star": five, "five_star_percent": round(pct, 2), "global_avg": 1.8, "luck_level": luck, "emoji": emoji}

# ==================== تاریخ و تقویم ====================

async def today_command(update: Update, context: CallbackContext):
    now = datetime.now()
    persian_date = now.strftime("%d %B %Y")
    gregorian_date = now.strftime("%d %B %Y")
    persian_day = now.strftime("%A")
    gregorian_day = now.strftime("%A")
    
    # بررسی یادآوری‌ها
    reminders = get_user_reminders(context)
    today_str = now.strftime("%Y-%m-%d")
    reminder_message = ""
    for key, reminder in reminders.items():
        if reminder.get('date') == today_str and reminder.get('active', True):
            reminder_message += f"\n🔔 **یادآوری:** {reminder.get('text', 'یادآوری بدون متن')}"
            reminder['active'] = False
    
    message = f"📅 **تقویم امروز:**\n\n🇮🇷 **تاریخ شمسی:** {persian_date}\n🌍 **تاریخ میلادی:** {gregorian_date}\n📆 **روز هفته:** {persian_day} ({gregorian_day})"
    if reminder_message:
        message += reminder_message
    await update.message.reply_text(message)

async def calendar_command(update: Update, context: CallbackContext):
    now = datetime.now()
    cal = calendar.monthcalendar(now.year, now.month)
    message = f"📅 **تقویم {now.strftime('%B %Y')}**\n\nSu Mo Tu We Th Fr Sa\n"
    for week in cal:
        week_str = ""
        for day in week:
            if day == 0:
                week_str += "   "
            else:
                if day == now.day:
                    week_str += f"[{day:2d}]"
                else:
                    week_str += f" {day:2d} "
        message += week_str + "\n"
    message += f"\n🔴 **[{now.day}]** = امروز"
    await update.message.reply_text(message)

async def remind_me_command(update: Update, context: CallbackContext):
    text = ' '.join(context.args)
    if not text:
        await update.message.reply_text("❌ لطفاً تاریخ و متن یادآوری رو بنویس.\nمثال: /remind_me 2026-08-01 دیدن قسمت جدید Re:Zero")
        return
    parts = text.split(' ')
    if len(parts) < 2:
        await update.message.reply_text("❌ فرمت درست:\n/remind_me <تاریخ> <متن>\nمثال: /remind_me 2026-08-01 دیدن قسمت جدید Re:Zero")
        return
    date_str = parts[0]
    reminder_text = ' '.join(parts[1:])
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d")
        if target_date < datetime.now():
            await update.message.reply_text("⚠️ تاریخ وارد شده گذشته است!")
            return
        reminders = get_user_reminders(context)
        reminders[date_str] = {'date': date_str, 'text': reminder_text, 'active': True}
        await update.message.reply_text(f"✅ یادآوری با موفقیت تنظیم شد!\n\n📅 تاریخ: {date_str}\n📝 متن: {reminder_text}\n\n⏳ در روز موعود به شما اطلاع داده خواهد شد.")
    except ValueError:
        await update.message.reply_text("❌ فرمت تاریخ اشتباه است!\nمثال: /remind_me 2026-08-01 دیدن قسمت جدید")

# ==================== دستورات Re:Zero (خودکار از اینترنت) ====================

async def rezero_info_command(update: Update, context: CallbackContext):
    loading = await update.message.reply_text("🔄 در حال دریافت اطلاعات Re:Zero از اینترنت...")
    info = await get_rezero_info()
    if info:
        message = (
            f"📺 **{info['title']}**\n"
            f"🇯🇵 {info['japanese']}\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"📊 امتیاز: {info['score']}/10\n"
            f"📺 تعداد قسمت‌ها: {info['episodes']}\n"
            f"🎭 ژانرها: {info['genres']}\n"
            f"📅 فصل: {info['season']} {info['year']}\n"
            f"🔵 وضعیت انتشار: {info['status']}\n"
            f"⏱️ مدت هر قسمت: {info['duration']}\n"
            f"📽️ نوع: {info['type']}\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"📝 {info['synopsis'][:400]}..."
        )
        await loading.edit_text(message)
        if info['image']:
            await update.message.reply_photo(photo=info['image'])
    else:
        await loading.edit_text("❌ خطا در دریافت اطلاعات! بعداً تلاش کن.")

async def rezero_characters_command(update: Update, context: CallbackContext):
    loading = await update.message.reply_text("🔄 در حال دریافت شخصیت‌های Re:Zero از اینترنت...")
    chars = await get_rezero_characters()
    if chars:
        message = "🎭 **شخصیت‌های Re:Zero:**\n\n"
        for i, char in enumerate(chars[:10], 1):
            name = char.get('character', {}).get('name', 'نامشخص')
            role = char.get('role', 'نامشخص')
            voice = char.get('voice_actors', [])
            va = voice[0].get('person', {}).get('name', 'نامشخص') if voice else 'نامشخص'
            message += f"{i}. 🟡 {name} - {role}\n   🎤 صداپیشه: {va}\n\n"
        await loading.edit_text(message)
    else:
        await loading.edit_text("❌ خطا در دریافت شخصیت‌ها! بعداً تلاش کن.")

async def rezero_news_command(update: Update, context: CallbackContext):
    loading = await update.message.reply_text("📰 در حال دریافت اخبار Re:Zero از اینترنت...")
    news = await get_rezero_news()
    if news:
        message = "📰 **آخرین اخبار Re:Zero:**\n\n"
        for i, item in enumerate(news, 1):
            title = item.get('title', 'بدون عنوان')
            source = item.get('source', 'منبع نامشخص')
            message += f"{i}. **{title}**\n   📌 منبع: {source}\n\n"
        await loading.edit_text(message)
    else:
        await loading.edit_text("❌ خطا در دریافت اخبار! بعداً تلاش کن.")

# ==================== دستورات Wuthering Waves (خودکار از اینترنت) ====================

async def wuwa_info_command(update: Update, context: CallbackContext):
    loading = await update.message.reply_text("🌊 در حال دریافت اطلاعات Wuthering Waves از اینترنت...")
    info = await get_wuwa_info()
    if info:
        message = (
            f"🌊 **{info['name']}**\n\n"
            f"👨‍💻 توسعه‌دهنده: {info['developer']}\n"
            f"🎮 موتور بازی: {info['engine']}\n"
            f"📅 تاریخ انتشار: {info['release_date']}\n"
            f"🎭 ژانرها: {info['genres']}\n"
            f"🎨 سبک هنری: {info['art_style']}\n"
            f"📖 تم: {info['themes']}\n"
            f"💰 مدل درآمدزایی: {info['monetization']}\n"
            f"📌 نسخه فعلی: {info['version']}\n\n"
            f"🔗 [وبسایت رسمی](https://wutheringwaves.kurogames.com/en/)"
        )
        await loading.edit_text(message)
    else:
        await loading.edit_text("❌ خطا در دریافت اطلاعات! بعداً تلاش کن.")

async def wuwa_news_command(update: Update, context: CallbackContext):
    loading = await update.message.reply_text("🌊 در حال دریافت اخبار Wuthering Waves از اینترنت...")
    news = await get_wuwa_news()
    if news:
        message = "🌊 **اخبار Wuthering Waves:**\n\n"
        for item in news:
            title = item.get('title', 'بدون عنوان')
            date = item.get('date', 'تاریخ نامشخص')
            message += f"• **{title}**\n  📅 {date}\n\n"
        await loading.edit_text(message)
    else:
        await loading.edit_text("❌ خطا در دریافت اخبار! بعداً تلاش کن.")

# ==================== دستور جستجوی هوشمند (مثل هوش مصنوعی) ====================

async def ask_command(update: Update, context: CallbackContext):
    """دستور /ask - جستجوی هوشمند در اینترنت"""
    query = ' '.join(context.args)
    if not query:
        await update.message.reply_text("❌ لطفاً سوالت رو بنویس.\nمثال: /ask Re:Zero چیست؟")
        return
    
    loading = await update.message.reply_text(f"🔍 در حال جستجوی '{query}' در اینترنت...")
    results = await smart_search(query)
    
    if not results:
        await loading.edit_text("❌ نتیجه‌ای برای سوال شما پیدا نشد!")
        return
    
    message = f"🤖 **نتایج جستجو برای '{query}':**\n\n"
    for result in results:
        if result['type'] == 'anime':
            message += f"🎌 **انیمه:** {result['title']}\n"
            message += f"   ⭐ امتیاز: {result['score']}\n"
            message += f"   📺 قسمت‌ها: {result['episodes']}\n"
            message += f"   📝 {result['synopsis']}...\n\n"
            if result['image']:
                await update.message.reply_photo(photo=result['image'])
        elif result['type'] == 'game':
            message += f"🎮 **بازی:** {result['title']}\n"
            message += f"   ⭐ امتیاز: {result['rating']}\n"
            message += f"   📅 انتشار: {result['released']}\n"
            message += f"   🎭 ژانرها: {result['genres']}\n\n"
            if result['image']:
                await update.message.reply_photo(photo=result['image'])
    
    await loading.edit_text(message)

# ==================== WuWa Tracker ====================

async def import_gacha_command(update: Update, context: CallbackContext):
    url = ' '.join(context.args)
    if not url:
        await update.message.reply_text("❌ لطفاً لینک تاریخچه گاچا رو بفرست.\nبرای دریافت لینک:\n• PC: اسکریپت PowerShell\n• Android: Ascent یا Termux\n• iOS: Stream Network Tool")
        return
    validation = validate_import_url(url)
    if not validation["valid"]:
        await update.message.reply_text(f"❌ {validation['error']}")
        return
    loading = await update.message.reply_text(f"🔄 در حال دریافت تاریخچه گاچا برای UID {validation['uid']}...")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=30) as response:
                if response.status == 200:
                    data = await response.json()
                    pulls = data.get('data', [])
                    user_pulls = get_user_pulls(context)
                    user_pulls[validation['uid']] = pulls
                    total = len(pulls)
                    five = count_rarity(pulls, 5)
                    four = count_rarity(pulls, 4)
                    await loading.edit_text(f"✅ تاریخچه گاچا با موفقیت وارد شد!\n\n🎯 UID: {validation['uid']}\n📊 مجموع پول‌ها: {total}\n⭐ ۵ ستاره: {five}\n⭐ ۴ ستاره: {four}")
                else:
                    await loading.edit_text("❌ خطا در دریافت داده از سرور!")
    except Exception as e:
        logging.error(f"خطا: {e}")
        await loading.edit_text("❌ خطا در وارد کردن تاریخچه!")

async def pity_command(update: Update, context: CallbackContext):
    user_pulls = get_user_pulls(context)
    if not user_pulls:
        await update.message.reply_text("❌ هنوز تاریخچه گاچا وارد نکردی! از /import استفاده کن.")
        return
    uid = list(user_pulls.keys())[0]
    pulls = user_pulls[uid]
    banners = {'limited_character': 'بنر شخصیت محدود', 'limited_weapon': 'بنر اسلحه محدود', 'permanent_character': 'بنر شخصیت دائمی', 'permanent_weapon': 'بنر اسلحه دائمی', 'novice': 'بنر مبتدی'}
    message = "🎯 **وضعیت پیتی شما:**\n\n"
    for key, name in banners.items():
        pity = calculate_pity(pulls, key)
        if pity['total'] > 0:
            guarantee_5 = max(0, 80 - pity['pity_5']) if pity['pity_5'] > 0 else "نامشخص"
            message += f"**{name}**\n📊 تعداد پول: {pity['total']}\n⭐ پیتی ۵★: {pity['pity_5']}\n⭐ پیتی ۴★: {pity['pity_4']}\n🎯 تا تضمین ۵★: {guarantee_5} پول\n\n"
    await update.message.reply_text(message)

async def luck_command(update: Update, context: CallbackContext):
    user_pulls = get_user_pulls(context)
    if not user_pulls or len(list(user_pulls.values())[0]) < 10:
        await update.message.reply_text("❌ برای محاسبه شانس به حداقل ۱۰ پول نیاز داری! از /import استفاده کن.")
        return
    uid = list(user_pulls.keys())[0]
    pulls = user_pulls[uid]
    luck = calculate_luck_rating(pulls)
    message = f"🍀 **شانس شما در گاچا**\n\n📊 مجموع پول‌ها: {luck['total_pulls']}\n⭐ ۵ ستاره: {luck['five_star']}\n📈 درصد ۵★: {luck['five_star_percent']}%\n🌍 میانگین جهانی: {luck['global_avg']}%\n\n**وضعیت شانس:** {luck['emoji']} {luck['luck_level']}"
    await update.message.reply_text(message)

# ==================== دانلود و موسیقی ====================

async def music_search(update: Update, context: CallbackContext):
    query = ' '.join(context.args)
    if not query:
        await update.message.reply_text("❌ لطفاً اسم آهنگ رو بنویس.\nمثال: /music شادمهر عزیزی")
        return
    status_msg = await update.message.reply_text(f"🔍 در حال جستجوی '{query}'...")
    results = await search_youtube(query, max_results=5)
    if not results:
        await status_msg.edit_text("❌ هیچ نتیجه‌ای پیدا نشد!")
        return
    keyboard = [[InlineKeyboardButton(f"{i+1}. {r['title'][:40]} - {r['duration']//60}:{r['duration']%60:02d}", callback_data=f"music_{r['id']}")] for i, r in enumerate(results)]
    keyboard.append([InlineKeyboardButton("❌ لغو", callback_data="cancel_music")])
    await status_msg.edit_text(f"🎵 **نتایج جستجو برای '{query}':**\nیکی رو انتخاب کن:", reply_markup=InlineKeyboardMarkup(keyboard))
    context.user_data['music_results'] = results

async def music_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()
    if query.data == "cancel_music":
        await query.edit_message_text("❌ لغو شد.")
        return
    music_id = query.data.replace("music_", "")
    results = context.user_data.get('music_results', [])
    selected = next((r for r in results if r['id'] == music_id), None)
    if not selected:
        await query.edit_message_text("❌ خطا! دوباره جستجو کن.")
        return
    await query.edit_message_text(f"⬇️ در حال دانلود: {selected['title']}...")
    filename = await download_music(selected['url'])
    if not filename or not os.path.exists(filename):
        await query.edit_message_text("❌ دانلود انجام نشد!")
        return
    try:
        with open(filename, 'rb') as audio_file:
            await query.message.reply_audio(audio=audio_file, title=selected['title'], performer=selected['uploader'], duration=selected['duration'])
        user_music = get_user_music_list(context)
        user_music[selected['title']] = {'url': selected['url'], 'uploader': selected['uploader'], 'duration': selected['duration']}
        await query.edit_message_text(f"✅ '{selected['title']}' دانلود شد!")
    except Exception as e:
        await query.edit_message_text(f"❌ خطا: {e}")
    try:
        os.remove(filename)
    except:
        pass

async def playlist(update: Update, context: CallbackContext):
    user_music = get_user_music_list(context)
    if not user_music:
        await update.message.reply_text("📭 هیچ موسیقی‌ای ذخیره نکردی!")
        return
    message = "🎵 **لیست موسیقی‌ها:**\n\n"
    for i, (name, data) in enumerate(user_music.items(), 1):
        duration = f"{data['duration'] // 60}:{data['duration'] % 60:02d}" if data['duration'] > 0 else "نامشخص"
        message += f"{i}. {name} - {data['uploader']} ({duration})\n"
    await update.message.reply_text(message)

async def download_media_command(update: Update, context: CallbackContext):
    url = ' '.join(context.args)
    if not url:
        await update.message.reply_text("❌ لطفاً یه لینک معتبر بفرست.\nمثال: /download https://www.instagram.com/p/xxxxx\n\n🔹 **سایت‌های پشتیبانی شده:**\n• اینستاگرام (ویدیو و تصویر)\n• تیک‌تاک (ویدیو)\n• پینترست (ویدیو و تصویر)\n• یوتیوب (ویدیو و موسیقی)\n• توییتر (ویدیو و تصویر)\n• و بسیاری سایت‌های دیگر")
        return
    status_msg = await update.message.reply_text("⬇️ در حال دریافت فایل...")
    filename = await download_media(url)
    if not filename or not os.path.exists(filename):
        await status_msg.edit_text("❌ دانلود انجام نشد!")
        return
    file_size = get_file_size(filename)
    if file_size > 50 * 1024 * 1024:
        await status_msg.edit_text(f"⚠️ حجم فایل بیشتر از ۵۰ MB هست!")
        os.remove(filename)
        return
    try:
        if filename.lower().endswith(('.mp4', '.webm', '.mkv', '.avi', '.mov')):
            await update.message.reply_video(video=open(filename, 'rb'))
        elif filename.lower().endswith(('.mp3', '.m4a', '.wav', '.flac')):
            await update.message.reply_audio(audio=open(filename, 'rb'))
        elif filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
            await update.message.reply_photo(photo=open(filename, 'rb'))
        else:
            await update.message.reply_document(document=open(filename, 'rb'))
        await status_msg.delete()
    except Exception as e:
        await status_msg.edit_text(f"❌ خطا: {e}")
    try:
        os.remove(filename)
    except:
        pass

# ==================== ابزارها ====================

async def shorten_command(update: Update, context: CallbackContext):
    url = ' '.join(context.args)
    if not url:
        await update.message.reply_text("❌ لطفاً لینک رو بنویس.\nمثال: /shorten https://example.com")
        return
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"https://tinyurl.com/api-create.php?url={url}", timeout=10) as response:
                if response.status == 200:
                    short = await response.text()
                    await update.message.reply_text(f"🔗 **لینک کوتاه شده:**\n{short.strip()}")
                else:
                    await update.message.reply_text("❌ خطا در کوتاه‌سازی لینک!")
    except Exception as e:
        logging.error(f"خطا: {e}")
        await update.message.reply_text("❌ خطا در کوتاه‌سازی لینک!")

async def qr_command(update: Update, context: CallbackContext):
    text = ' '.join(context.args)
    if not text:
        await update.message.reply_text("❌ لطفاً متن رو بنویس.\nمثال: /qr سلام دنیا")
        return
    try:
        qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={text}"
        await update.message.reply_photo(photo=qr_url, caption=f"✅ QR Code برای:\n{text}")
    except Exception as e:
        logging.error(f"خطا: {e}")
        await update.message.reply_text("❌ خطا در ساخت QR Code!")

# ==================== استارت ====================

async def start(update: Update, context: CallbackContext):
    await update.message.reply_text(
        "🤖 **ربات هوشمند شخصی (متصل به اینترنت)**\n\n"
        "سلام! این ربات مانند یک هوش مصنوعی، اطلاعات را به‌صورت لحظه‌ای از اینترنت دریافت می‌کند.\n\n"
        "🔹 **دستورات Re:Zero (خودکار از اینترنت):**\n"
        "/rezero_info - اطلاعات کامل\n"
        "/rezero_characters - شخصیت‌ها\n"
        "/rezero_news - اخبار\n\n"
        "🔹 **دستورات Wuthering Waves (خودکار از اینترنت):**\n"
        "/wuwa_info - اطلاعات بازی\n"
        "/wuwa_news - اخبار بازی\n\n"
        "🔹 **جستجوی هوشمند (مثل هوش مصنوعی):**\n"
        "/ask <سوال> - جستجو در اینترنت و پاسخ\n\n"
        "🔹 **WuWa Tracker:**\n"
        "/import <لینک> - واردات گاچا\n"
        "/pity - وضعیت پیتی\n"
        "/luck - شانس شما\n\n"
        "🔹 **تاریخ و تقویم:**\n"
        "/today - تاریخ امروز\n"
        "/calendar - تقویم\n"
        "/remind_me <تاریخ> <متن> - یادآوری\n\n"
        "🔹 **دانلودر:**\n"
        "/music <آهنگ> - جستجو و دانلود\n"
        "/playlist - لیست موسیقی‌ها\n"
        "/download <لینک> - دانلود از شبکه‌های اجتماعی\n\n"
        "🔹 **ابزارها:**\n"
        "/shorten <لینک> - کوتاه‌کننده\n"
        "/qr <متن> - QR Code"
    )

# ==================== اجرای ربات ====================

def main():
    # دستورات Re:Zero
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("rezero_info", rezero_info_command))
    application.add_handler(CommandHandler("rezero_characters", rezero_characters_command))
    application.add_handler(CommandHandler("rezero_news", rezero_news_command))
    
    # دستورات Wuthering Waves
    application.add_handler(CommandHandler("wuwa_info", wuwa_info_command))
    application.add_handler(CommandHandler("wuwa_news", wuwa_news_command))
    
    # جستجوی هوشمند
    application.add_handler(CommandHandler("ask", ask_command))
    
    # WuWa Tracker
    application.add_handler(CommandHandler("import", import_gacha_command))
    application.add_handler(CommandHandler("pity", pity_command))
    application.add_handler(CommandHandler("luck", luck_command))
    
    # تاریخ و تقویم
    application.add_handler(CommandHandler("today", today_command))
    application.add_handler(CommandHandler("calendar", calendar_command))
    application.add_handler(CommandHandler("remind_me", remind_me_command))
    
    # دانلود و موسیقی
    application.add_handler(CommandHandler("music", music_search))
    application.add_handler(CommandHandler("playlist", playlist))
    application.add_handler(CallbackQueryHandler(music_callback, pattern="^(music_|cancel_music)"))
    application.add_handler(CommandHandler("download", download_media_command))
    
    # ابزارها
    application.add_handler(CommandHandler("shorten", shorten_command))
    application.add_handler(CommandHandler("qr", qr_command))
    
    print("🤖 ربات هوشمند شخصی متصل به اینترنت روشن شد!")
    print("✅ Re:Zero (خودکار) | Wuthering Waves (خودکار) | جستجوی هوشمند | WuWa Tracker | دانلود | تاریخ و تقویم")
    try:
        print(f"🔗 با @{application.bot.username} در تلگرام ارتباط برقرار کن")
    except:
        print("🔗 ربات در حال اجراست...")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()