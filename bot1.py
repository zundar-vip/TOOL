import uuid
import json
import logging
import os
import asyncio

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes,
)
from telegram.constants import ParseMode
from telegram import Bot as _TgBot

from config import (
    BOT1_TOKEN, BOT2_TOKEN, ADMIN_CHAT_ID,
    ACCOUNT_NAME as BANK_NAME, ACCOUNT_NO as BANK_ACC,
)
import db, pay, svc, hook

log = logging.getLogger(__name__)

# ─── CUSTOM EMOJI IDS ───────────────────────────────────────
CUSTOM_EMOJI = {
    "tiktok":    "6105176443669457173",
    "facebook":  "6104951988678576218",
    "instagram": "6105003450976707167",
    "telegram":  "6104658930175058594",
    "youtube":   "6105043505841710442",
    "follower":  "🔵",
    "tim_video": "❤️",
    "view_video":"👁️",
    "binh_luan": "💬",
    "share_luu": "🔁",
}


def _btn(text: str, cb: str, icon_key: str) -> InlineKeyboardButton:
    icon_id = CUSTOM_EMOJI.get(icon_key, "")
    if icon_id and icon_id.isdigit():
        return InlineKeyboardButton(
            text, callback_data=cb,
            api_kwargs={"icon_custom_emoji_id": icon_id},
        )
    if icon_id:
        return InlineKeyboardButton(f"{icon_id} {text}", callback_data=cb)
    return InlineKeyboardButton(text, callback_data=cb)


# ─── TIKTOK PACKAGE DATA ─────────────────────────────────────────────────────
TIKTOK_PACKAGES = {
    "follower": {
        "label": "FOLLOWER",
        "example_link": "https://www.tiktok.com/@username hoặc https://vt.tiktok.com/...",
        "servers": [
            {"id": "tk_fw_01", "name": "Tăng follow Việt Nam 🇻🇳", "price": "30.000₫", "qty": "500"},
            {"id": "tk_fw_02", "name": "Tăng follow Việt Nam 🇻🇳", "price": "43.000₫", "qty": "1k"},
            {"id": "tk_fw_03", "name": "Tăng follow Việt Nam 🇻🇳", "price": "50.000₫", "qty": "1,2k"},
            {"id": "tk_fw_04", "name": "Tăng follow Việt Nam 🇻🇳", "price": "74.300₫", "qty": "1,85k"},
            {"id": "tk_fw_05", "name": "Tăng follow Việt Nam 🇻🇳", "price": "102.170₫", "qty": "2,5k"},
            {"id": "tk_fw_06", "name": "Tăng follow Tây 🌐",        "price": "48.000₫", "qty": "1k"},
            {"id": "tk_fw_07", "name": "Tăng follow Tây 🌐",        "price": "58.800₫", "qty": "1,5k"},
            {"id": "tk_fw_08", "name": "Tăng follow Tây 🌐",        "price": "85.200₫", "qty": "2,3k"},
            {"id": "tk_fw_09", "name": "Tăng follow Tây 🌐",        "price": "100.000₫", "qty": "3,5k"},
        ],
    },
    "tim_video": {
        "label": "Tim Video",
        "example_link": "https://www.tiktok.com/@username/video/... hoặc https://vt.tiktok.com/...",
        "servers": [
            {"id": "tk_tv_01", "name": "[7980] TikTok Likes Việt Nam 🇻🇳 | P",   "price": "15.400đ", "qty": "1k"},
            {"id": "tk_tv_02", "name": "[7691] ❤️ TikTok Likes | Hidden Acc",    "price": "20.900đ", "qty": "1k"},
            {"id": "tk_tv_03", "name": "[7626] ❤️ TikTok Likes | Hidden Acc",    "price": "17.300đ", "qty": "1k"},
            {"id": "tk_tv_04", "name": "[7966] ❤️ TikTok Likes | Hidden Acc",    "price": "17.400đ", "qty": "1k"},
            {"id": "tk_tv_05", "name": "[7595] ❤️ TikTok Likes | HQ Account",   "price": "18.000đ", "qty": "1k"},
            {"id": "tk_tv_06", "name": "[3054] TikTok Story Likes - Brazil",      "price": "19.000đ", "qty": "1k"},
            {"id": "tk_tv_07", "name": "[7553] ❤️ TikTok Likes | HQ Account",   "price": "19.400đ", "qty": "1k"},
            {"id": "tk_tv_08", "name": "[3055] TikTok Story Likes + Views 🌍",   "price": "19.400đ", "qty": "1k"},
            {"id": "tk_tv_09", "name": "[7965] ❤️ TikTok Likes | HQ Account",   "price": "19.700đ", "qty": "1k"},
            {"id": "tk_tv_10", "name": "[7690] ❤️ TikTok Likes | HQ Account",   "price": "20.800đ", "qty": "1k"},
            {"id": "tk_tv_11", "name": "[6843] Tim Việt + View Ổn Định 🚫",      "price": "22.000đ", "qty": "1k"},
            {"id": "tk_tv_12", "name": "[7686] ❤️ TikTok Likes | Ads Promot",   "price": "33.300đ", "qty": "1k"},
        ],
    },
    "view_video": {
        "label": "View Video",
        "example_link": "link video tiktok",
        "servers": [
            {"id": "tk_vw_01", "name": "[6770] 👁️ View TikTok | 100% Phone V",    "price": "845đ",           "qty": "1k"},
            {"id": "tk_vw_02", "name": "[6426] 👁️ View TikTok | 100% Phone V",    "price": "1.000đ",         "qty": "1k"},
            {"id": "tk_vw_03", "name": "[6769] 🔥 Từ 8k Đến 18k Lược Xem Lên",   "price": "64.970.100đ",    "qty": "1k"},
            {"id": "tk_vw_04", "name": "[6768] 🔥 Từ 18k Đến 36k Lược Xem Lê",   "price": "139.073.600đ",   "qty": "1k"},
            {"id": "tk_vw_05", "name": "[5437] 🔥 Từ 30k Đến 60k Lược Xem Lê",   "price": "258.336.000đ",   "qty": "1k"},
            {"id": "tk_vw_06", "name": "[2963] 🔥 Từ 45k - 100k Lược Xem Lên",   "price": "339.066.000đ",   "qty": "1k"},
            {"id": "tk_vw_07", "name": "[7692] TikTok Lưu Video - 500k/ngày",     "price": "135đ",            "qty": "1k"},
            {"id": "tk_vw_08", "name": "[7519] TikTok Lưu Video - 500k/ngày",     "price": "154đ",            "qty": "1k"},
            {"id": "tk_vw_09", "name": "[6900] TikTok Lưu Video - 500k/ngày",     "price": "214đ",            "qty": "1k"},
            {"id": "tk_vw_10", "name": "[3689] TikTok Lưu Video - 500k/ngày",     "price": "298đ",            "qty": "1k"},
            {"id": "tk_vw_11", "name": "[8031] 👁️ TikTok Views | 10M/Ngày",      "price": "571đ",            "qty": "1k"},
            {"id": "tk_vw_12", "name": "[7517] TikTok Lưu Video - 500k/ngày",     "price": "579đ",            "qty": "1k"},
        ],
    },
    "binh_luan": {
        "label": "Tăng Bình Luận",
        "example_link": "link video tiktok",
        "servers": [
            {"id": "tk_bl_01", "name": "[7388] TikTok Thả Tim Cho Bình Luận",  "price": "1.800đ",  "qty": "1k"},
            {"id": "tk_bl_02", "name": "[7389] TikTok Thả Tim Cho Bình Luận",  "price": "2.000đ",  "qty": "1k"},
            {"id": "tk_bl_03", "name": "[6823] TikTok Thả Tim Cho Bình Luận",  "price": "5.500đ",  "qty": "1k"},
            {"id": "tk_bl_04", "name": "[6173] TikTok Thả Tim Cho Bình Luận",  "price": "10.100đ", "qty": "1k"},
        ],
    },
    "share_luu": {
        "label": "Tăng Share & Lưu Video",
        "example_link": "link video tiktok",
        "servers": [
            {"id": "tk_sl_01", "name": "[7692] TikTok Lưu Video - 500k/ngày",     "price": "135đ",   "qty": "1k"},
            {"id": "tk_sl_02", "name": "[7519] TikTok Lưu Video - 500k/ngày",     "price": "154đ",   "qty": "1k"},
            {"id": "tk_sl_03", "name": "[6900] TikTok Lưu Video - 500k/ngày",     "price": "214đ",   "qty": "1k"},
            {"id": "tk_sl_04", "name": "[3689] TikTok Lưu Video - 500k/ngày",     "price": "298đ",   "qty": "1k"},
            {"id": "tk_sl_05", "name": "[7517] TikTok Lưu Video - 500k/ngày",     "price": "579đ",   "qty": "1k"},
            {"id": "tk_sl_06", "name": "[7915] TikTok Lưu Video - 40k/ngày",      "price": "652đ",   "qty": "1k"},
            {"id": "tk_sl_07", "name": "[7751] TikTok Live Stream Shares",         "price": "752đ",   "qty": "1k"},
            {"id": "tk_sl_08", "name": "[7914] TikTok Lưu Video - 50k/ngày",      "price": "1.200đ", "qty": "1k"},
            {"id": "tk_sl_09", "name": "[7515] TikTok Lưu Video - 500k/ngày",     "price": "1.500đ", "qty": "1k"},
            {"id": "tk_sl_10", "name": "[8013] 🚀 TĂNG CHIA SẺ TIKTOK TOÀN C",   "price": "1.600đ", "qty": "1k"},
            {"id": "tk_sl_11", "name": "[7516] TikTok Lưu Video - 500k/ngày",     "price": "1.700đ", "qty": "1k"},
            {"id": "tk_sl_12", "name": "[7916] TikTok Lưu Video - 800k/ngày",     "price": "2.100đ", "qty": "1k"},
        ],
    },
}

# ─── FACEBOOK PACKAGE DATA ───────────────────────────────────────────────────
FACEBOOK_PACKAGES = {
    "like": {
        "label": "Like & Cảm Xúc",
        "example_link": "Link bài viết Facebook",
        "servers": [
            {"id": "fb_lk_01", "name": "[7047] Facebook - Post - Thích+ Yêu",   "price": "12.000đ", "qty": "1k"},
            {"id": "fb_lk_02", "name": "[4882] Facebook - Post Reaction 👍",    "price": "12.000đ", "qty": "1k"},
            {"id": "fb_lk_03", "name": "[4883] Facebook - Post Reaction 👍",    "price": "12.000đ", "qty": "1k"},
            {"id": "fb_lk_04", "name": "[4884] Facebook - Post Reaction 👍",    "price": "12.000đ", "qty": "1k"},
            {"id": "fb_lk_05", "name": "[7376] Facebook - Post - Thích+ Yêu",   "price": "12.500đ", "qty": "1k"},
            {"id": "fb_lk_06", "name": "[7377] Facebook - Post Reaction 👍",    "price": "12.500đ", "qty": "1k"},
            {"id": "fb_lk_07", "name": "[7731] Facebook - Post - Thích+ Yêu",   "price": "13.000đ", "qty": "1k"},
            {"id": "fb_lk_08", "name": "[7732] Facebook - Post - Thích+ Yêu",   "price": "13.000đ", "qty": "1k"},
            {"id": "fb_lk_09", "name": "[7733] Facebook - Post - Thích+ Yêu",   "price": "13.000đ", "qty": "1k"},
            {"id": "fb_lk_10", "name": "[7734] Facebook - Post - Thích+ Yêu",   "price": "13.000đ", "qty": "1k"},
            {"id": "fb_lk_11", "name": "[3158] Facebook - Post - Thích+ Yêu",   "price": "14.000đ", "qty": "1k"},
            {"id": "fb_lk_12", "name": "[3159] Facebook - Post - Thích+ Yêu",   "price": "14.000đ", "qty": "1k"},
        ],
    },
    "follow": {
        "label": "Follower Cá Nhân/Page",
        "example_link": "Link Profile hoặc Page Facebook",
        "servers": [
            {"id": "fb_fw_01", "name": "[7632] Follow Fb/Page - Tài Nguyên",   "price": "16.000đ", "qty": "1k"},
            {"id": "fb_fw_02", "name": "[7693] Facebook Profile/Page Follow",  "price": "18.000đ", "qty": "1k"},
            {"id": "fb_fw_03", "name": "[7703] Follow Fb/Page - Tài Nguyên",   "price": "22.000đ", "qty": "1k"},
            {"id": "fb_fw_04", "name": "[7605] Follow Fb/Page - Tài Nguyên",   "price": "24.000đ", "qty": "1k"},
            {"id": "fb_fw_05", "name": "[6624] Follow Fb/Page - Tài Nguyên",   "price": "38.000đ", "qty": "1k"},
            {"id": "fb_fw_06", "name": "[8026] Facebook Follow | Cá Nhân/Page","price": "3.500đ",  "qty": "1k"},
            {"id": "fb_fw_07", "name": "[8027] Facebook Follow | Cá Nhân/Page","price": "4.500đ",  "qty": "1k"},
            {"id": "fb_fw_08", "name": "[7748] Facebook Theo Dõi | Cá Nhân/",  "price": "4.800đ",  "qty": "1k"},
            {"id": "fb_fw_09", "name": "[8019] Facebook Theo Dõi | Cá Nhân/",  "price": "5.000đ",  "qty": "1k"},
            {"id": "fb_fw_10", "name": "[7721] Facebook Theo Dõi | Cá Nhân/",  "price": "5.500đ",  "qty": "1k"},
            {"id": "fb_fw_11", "name": "[7094] Facebook Theo Dõi | Cá Nhân/",  "price": "6.000đ",  "qty": "1k"},
            {"id": "fb_fw_12", "name": "[7674] Facebook Theo Dõi | Cá Nhân/",  "price": "6.500đ",  "qty": "1k"},
        ],
    },
    "member": {
        "label": "Thành Viên Nhóm",
        "example_link": "Link nhóm Facebook",
        "servers": [
            {"id": "fb_mb_01", "name": "[8042] Facebook | Tăng Member Group",   "price": "8.000đ",  "qty": "1k"},
            {"id": "fb_mb_02", "name": "[7119] Facebook | Tăng Member Group",   "price": "32.000đ", "qty": "1k"},
            {"id": "fb_mb_03", "name": "[7120] Facebook | Tăng Member Group",   "price": "35.000đ", "qty": "1k"},
            {"id": "fb_mb_04", "name": "[8022] Facebook Group Member Đa Quốc",  "price": "7.000đ",  "qty": "1k"},
            {"id": "fb_mb_05", "name": "[7112] ⭐ Facebook Group Members | W",   "price": "10.000đ", "qty": "1k"},
            {"id": "fb_mb_06", "name": "[7054] Facebook Group Member Đa Quốc",  "price": "12.500đ", "qty": "1k"},
            {"id": "fb_mb_07", "name": "[6886] Facebook Group Member Đa Quốc",  "price": "15.000đ", "qty": "1k"},
            {"id": "fb_mb_08", "name": "[7920] Facebook Group Member Đa Quốc",  "price": "15.500đ", "qty": "1k"},
            {"id": "fb_mb_09", "name": "[5651] Facebook Group Member Đa Quốc",  "price": "16.000đ", "qty": "1k"},
            {"id": "fb_mb_10", "name": "[7919] Facebook Group Member Bot Da",   "price": "17.000đ", "qty": "1k"},
            {"id": "fb_mb_11", "name": "[7917] Facebook Group Member Bot Da",   "price": "18.000đ", "qty": "1k"},
            {"id": "fb_mb_12", "name": "[6325] Facebook Group Member | Đa Q",   "price": "23.000đ", "qty": "1k"},
        ],
    },
    "view": {
        "label": "View Video / Reels",
        "example_link": "Link video / Reels Facebook",
        "servers": [
            {"id": "fb_vw_01", "name": "[3868] Facebook Story Views Việt Na",   "price": "9.500đ",  "qty": "1k"},
            {"id": "fb_vw_02", "name": "[6348] Facebook - Video/Reels Plays",   "price": "1.200đ",  "qty": "1k"},
            {"id": "fb_vw_03", "name": "[7681] Facebook – Tăng View Video/R",   "price": "1.300đ",  "qty": "1k"},
            {"id": "fb_vw_04", "name": "[6349] Facebook - Video/Reels Plays",   "price": "1.300đ",  "qty": "1k"},
            {"id": "fb_vw_05", "name": "[4050] Facebook Views | Max Unlimit",   "price": "1.500đ",  "qty": "1k"},
            {"id": "fb_vw_06", "name": "[3715] Facebook - Video/Reels Plays",   "price": "2.000đ",  "qty": "1k"},
            {"id": "fb_vw_07", "name": "[6351] Facebook - Video/Reels Plays",   "price": "3.000đ",  "qty": "1k"},
            {"id": "fb_vw_08", "name": "[7497] Facebook - Video/Reels Plays",   "price": "3.500đ",  "qty": "1k"},
            {"id": "fb_vw_09", "name": "[6352] Facebook - Video/Reels Plays",   "price": "4.000đ",  "qty": "1k"},
            {"id": "fb_vw_10", "name": "[7738] Facebook Lượt Xem + Tương Tá",   "price": "4.500đ",  "qty": "1k"},
            {"id": "fb_vw_11", "name": "[7739] Facebook Lượt Xem + Tương Tá",   "price": "5.500đ",  "qty": "1k"},
            {"id": "fb_vw_12", "name": "[7737] Facebook Lượt Xem + Tương Tá",   "price": "6.000đ",  "qty": "1k"},
        ],
    },
    "live": {
        "label": "Mắt Xem Livestream",
        "example_link": "Link Livestream Facebook",
        "servers": [
            {"id": "fb_lv_01", "name": "[5154] Facebook Live Stream Viewers",  "price": "15.000đ", "qty": "1k"},
            {"id": "fb_lv_02", "name": "[6255] Facebook Live Stream Viewers",  "price": "15.500đ", "qty": "1k"},
            {"id": "fb_lv_03", "name": "[7332] Livestream Facebook — Tăng M",  "price": "18.000đ", "qty": "1k"},
            {"id": "fb_lv_04", "name": "[6728] Facebook Live Stream Viewers",  "price": "23.000đ", "qty": "1k"},
            {"id": "fb_lv_05", "name": "[7886] Facebook Live Stream Viewers",  "price": "23.000đ", "qty": "1k"},
            {"id": "fb_lv_06", "name": "[6256] Facebook Live Stream Viewers",  "price": "28.000đ", "qty": "1k"},
            {"id": "fb_lv_07", "name": "[5155] Facebook Live Stream Viewers",  "price": "28.000đ", "qty": "1k"},
            {"id": "fb_lv_08", "name": "[7333] Livestream Facebook — Tăng M",  "price": "35.000đ", "qty": "1k"},
            {"id": "fb_lv_09", "name": "[7872] Facebook Live Organic Viewer",  "price": "38.000đ", "qty": "1k"},
            {"id": "fb_lv_10", "name": "[6711] Facebook - Live Stream Views",  "price": "38.000đ", "qty": "1k"},
            {"id": "fb_lv_11", "name": "[5156] Facebook Live Stream Viewers",  "price": "42.000đ", "qty": "1k"},
            {"id": "fb_lv_12", "name": "[6729] Facebook Live Stream Viewers",  "price": "45.000đ", "qty": "1k"},
        ],
    },
    "comment": {
        "label": "Like Bình Luận",
        "example_link": "Link bài viết có bình luận cần like",
        "servers": [
            {"id": "fb_cm_01", "name": "[7935] Facebook Comment Reaction 👍",  "price": "9.000đ",  "qty": "1k"},
            {"id": "fb_cm_02", "name": "[7936] Facebook Comment Reaction ❤️",  "price": "9.000đ",  "qty": "1k"},
            {"id": "fb_cm_03", "name": "[7937] Facebook Comment Reaction 😂",  "price": "9.000đ",  "qty": "1k"},
            {"id": "fb_cm_04", "name": "[7938] Facebook Comment Reaction 😮",  "price": "9.000đ",  "qty": "1k"},
            {"id": "fb_cm_05", "name": "[7939] Facebook Comment Reaction 😢",  "price": "9.000đ",  "qty": "1k"},
            {"id": "fb_cm_06", "name": "[7940] Facebook Comment Reaction 😡",  "price": "9.000đ",  "qty": "1k"},
            {"id": "fb_cm_07", "name": "[7409] Facebook | Cảm Súc Bình Luận",  "price": "13.000đ", "qty": "1k"},
            {"id": "fb_cm_08", "name": "[7410] Facebook | Cảm Súc Bình Luận",  "price": "13.000đ", "qty": "1k"},
            {"id": "fb_cm_09", "name": "[7411] Facebook | Cảm Súc Bình Luận",  "price": "13.000đ", "qty": "1k"},
            {"id": "fb_cm_10", "name": "[7412] Facebook | Cảm Súc Bình Luận",  "price": "13.000đ", "qty": "1k"},
            {"id": "fb_cm_11", "name": "[7413] Facebook | Cảm Súc Bình Luận",  "price": "13.000đ", "qty": "1k"},
            {"id": "fb_cm_12", "name": "[7414] Facebook | Cảm Súc Bình Luận",  "price": "13.000đ", "qty": "1k"},
        ],
    },
    "share": {
        "label": "Tăng Chia Sẻ (Share)",
        "example_link": "Link bài viết Facebook",
        "servers": [
            {"id": "fb_sh_01", "name": "[6804] Facebook Chia Sẻ - Ảnh - Bài", "price": "7.000đ",  "qty": "1k"},
            {"id": "fb_sh_02", "name": "[4950] Facebook Chia Sẻ Ảnh/Bài Viết", "price": "7.500đ",  "qty": "1k"},
            {"id": "fb_sh_03", "name": "[7924] Facebook Chía Sẻ - Ảnh/Bài V",  "price": "10.000đ", "qty": "1k"},
            {"id": "fb_sh_04", "name": "[4949] Facebook Chia Sẻ - Ảnh/bài V",  "price": "18.000đ", "qty": "1k"},
            {"id": "fb_sh_05", "name": "[7688] Facebook Chía Sẻ - Video/Ảnh/", "price": "21.000đ", "qty": "1k"},
            {"id": "fb_sh_06", "name": "[1780] Facebook Shares ~ All Links",   "price": "22.000đ", "qty": "1k"},
            {"id": "fb_sh_07", "name": "[7921] Facebook Chía Sẻ - Video/Ảnh/", "price": "22.500đ", "qty": "1k"},
            {"id": "fb_sh_08", "name": "[7687] Facebook Chía Sẻ - Video/Ảnh/", "price": "26.000đ", "qty": "1k"},
            {"id": "fb_sh_09", "name": "[7925] Facebook Chía Sẻ - Video/Ảnh/", "price": "48.000đ", "qty": "1k"},
            {"id": "fb_sh_10", "name": "[7926] Facebook Chía Sẻ - Ảnh/Bài V",  "price": "48.000đ", "qty": "1k"},
            {"id": "fb_sh_11", "name": "[7923] Facebook Chía Sẻ - Video/Ảnh/", "price": "50.000đ", "qty": "1k"},
            {"id": "fb_sh_12", "name": "[7922] Facebook Chía Sẻ - Video/Ảnh/", "price": "55.000đ", "qty": "1k"},
        ],
    },
}

# ─── TELEGRAM PACKAGE DATA ───────────────────────────────────────────────────
TELEGRAM_PACKAGES = {
    "member": {
        "label": "Member Kênh / Nhóm",
        "example_link": "Link kênh/nhóm Telegram (VD: t.me/...)",
        "servers": [
            {"id": "tg_mb_01", "name": "[8015] Telegram - Channel/Group Mem", "price": "3.000đ", "qty": "1k"},
            {"id": "tg_mb_02", "name": "[7700] Telegram - Channel/Group Mem", "price": "5.000đ", "qty": "1k"},
            {"id": "tg_mb_03", "name": "[8028] Telegram - Channel/Group Mem", "price": "5.500đ", "qty": "1k"},
            {"id": "tg_mb_04", "name": "[5675] Telegram - Channel/Group Mem", "price": "6.000đ", "qty": "1k"},
            {"id": "tg_mb_05", "name": "[7369] Telegram - Channel/Group Mem", "price": "6.500đ", "qty": "1k"},
            {"id": "tg_mb_06", "name": "[8014] Telegram - Channel/Group Mem", "price": "7.000đ", "qty": "1k"},
            {"id": "tg_mb_07", "name": "[7762] Telegram - Channel/Group Mem", "price": "7.500đ", "qty": "1k"},
            {"id": "tg_mb_08", "name": "[7701] Telegram - Channel/Group Mem", "price": "9.000đ", "qty": "1k"},
            {"id": "tg_mb_09", "name": "[6760] Telegram - Channel/Group Mem", "price": "13.000đ", "qty": "1k"},
            {"id": "tg_mb_10", "name": "[5674] Telegram - Channel/Group Mem", "price": "22.000đ", "qty": "1k"},
            {"id": "tg_mb_11", "name": "[5676] Telegram - Channel/Group Mem", "price": "22.000đ", "qty": "1k"},
            {"id": "tg_mb_12", "name": "[5673] Telegram - Channel/Group Mem", "price": "25.000đ", "qty": "1k"},
        ],
    },
    "view": {
        "label": "View Bài Viết",
        "example_link": "Link bài viết Telegram (VD: t.me/.../123)",
        "servers": [
            {"id": "tg_vw_01", "name": "[7151] Telegram Last Post Views | M", "price": "100đ", "qty": "1k"},
            {"id": "tg_vw_02", "name": "[7156] Telegram Post Views [Last 1",  "price": "120đ", "qty": "1k"},
            {"id": "tg_vw_03", "name": "[5698] Telegram Post Views [Last 1",  "price": "150đ", "qty": "1k"},
            {"id": "tg_vw_04", "name": "[7069] Telegram Post Views | Max 10", "price": "160đ", "qty": "1k"},
            {"id": "tg_vw_05", "name": "[7171] Telegram Single Post Views",   "price": "170đ", "qty": "1k"},
            {"id": "tg_vw_06", "name": "[7148] Telegram Last Post Views | M", "price": "180đ", "qty": "1k"},
            {"id": "tg_vw_07", "name": "[7172] Telegram Single Post Views",   "price": "190đ", "qty": "1k"},
            {"id": "tg_vw_08", "name": "[7071] Telegram Post Views | 50k/ng", "price": "200đ", "qty": "1k"},
            {"id": "tg_vw_09", "name": "[7150] Telegram Last Post Views | M", "price": "210đ", "qty": "1k"},
            {"id": "tg_vw_10", "name": "[7147] Telegram Last Post Views | M", "price": "250đ", "qty": "1k"},
            {"id": "tg_vw_11", "name": "[7070] Telegram Post Views | Max 1M", "price": "260đ", "qty": "1k"},
            {"id": "tg_vw_12", "name": "[7763] [ Mix Positive ]",             "price": "400đ", "qty": "1k"},
        ],
    },
    "reaction": {
        "label": "Thả Cảm Xúc Bài Viết",
        "example_link": "Link bài viết Telegram cần thả cảm xúc",
        "servers": [
            {"id": "tg_rc_01", "name": "[7763] [ Mix Positive ]",        "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_02", "name": "[7764] [ Mix Negative ]",        "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_03", "name": "[7770] [ 👍 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_04", "name": "[7771] [ 👎 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_05", "name": "[7772] [ ❤️ ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_06", "name": "[7773] [ 🔥 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_07", "name": "[7774] [ 🥰 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_08", "name": "[7775] [ 👏 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_09", "name": "[7776] [ 😁 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_10", "name": "[7777] [ 🤔 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_11", "name": "[7778] [ 🤯 ] Post Reaction",   "price": "450đ", "qty": "1k"},
            {"id": "tg_rc_12", "name": "[7779] [ 🤩 ] Post Reaction",   "price": "450đ", "qty": "1k"},
        ],
    },
    "share": {
        "label": "Chia Sẻ Bài Viết",
        "example_link": "Link bài viết Telegram cần share",
        "servers": [
            {"id": "tg_sh_01", "name": "[7977] Telegram Post Share + Views", "price": "600đ",   "qty": "1k"},
            {"id": "tg_sh_02", "name": "[7170] Telegram Post Share ~ 100K/D", "price": "650đ",   "qty": "1k"},
            {"id": "tg_sh_03", "name": "[6659] Telegram Post Share - Max 10", "price": "700đ",   "qty": "1k"},
            {"id": "tg_sh_04", "name": "[7131] Telegram Combo Mix Target",    "price": "5.000đ", "qty": "1k"},
        ],
    },
}

# ─── INSTAGRAM PACKAGE DATA ──────────────────────────────────────────────────
INSTAGRAM_PACKAGES = {
    "follow": {
        "label": "Follower Instagram",
        "example_link": "Link Profile Instagram",
        "servers": [
            {"id": "ig_fw_01", "name": "[8041] Instagram Followers Việt Nam", "price": "35.000đ", "qty": "1k"},
            {"id": "ig_fw_02", "name": "[7465] Instagram Followers Việt Nam", "price": "48.000đ", "qty": "1k"},
            {"id": "ig_fw_03", "name": "[7967] Instagram Followers Việt Nam", "price": "62.000đ", "qty": "1k"},
            {"id": "ig_fw_04", "name": "[7467] Instagram Followers Việt Nam", "price": "70.000đ", "qty": "1k"},
            {"id": "ig_fw_05", "name": "[7973] Instagram Followers | App Da", "price": "15.500đ", "qty": "1k"},
            {"id": "ig_fw_06", "name": "[7974] Instagram Followers | App Da", "price": "17.000đ", "qty": "1k"},
            {"id": "ig_fw_07", "name": "[7351] Instagram Followers | Mixed",  "price": "20.000đ", "qty": "1k"},
            {"id": "ig_fw_08", "name": "[7352] Instagram Followers | App Da", "price": "20.000đ", "qty": "1k"},
            {"id": "ig_fw_09", "name": "[7975] Instagram Followers | App Da", "price": "21.000đ", "qty": "1k"},
            {"id": "ig_fw_10", "name": "[7578] Instagram Followers | App Da", "price": "23.000đ", "qty": "1k"},
            {"id": "ig_fw_11", "name": "[7461] Instagram Followers - HQ Acc", "price": "24.000đ", "qty": "1k"},
            {"id": "ig_fw_12", "name": "[7976] Instagram Followers | App Da", "price": "29.000đ", "qty": "1k"},
        ],
    },
    "like": {
        "label": "Like Bài Viết",
        "example_link": "Link bài viết Instagram",
        "servers": [
            {"id": "ig_lk_01", "name": "[8040] Instagram Like | Việt Nam 🇻🇳", "price": "13.500đ", "qty": "1k"},
            {"id": "ig_lk_02", "name": "[444] Instagram - Likes | Việt Nam",   "price": "45.000đ", "qty": "1k"},
            {"id": "ig_lk_03", "name": "[443] Instagram - Likes | Việt Nam",   "price": "55.000đ", "qty": "1k"},
            {"id": "ig_lk_04", "name": "[6930] Instagram Likes ~ HQ - Max 1",  "price": "2.500đ",  "qty": "1k"},
            {"id": "ig_lk_05", "name": "[7331] instagram Likes ~ HQ - Max 1",  "price": "3.800đ",  "qty": "1k"},
            {"id": "ig_lk_06", "name": "[7356] Instagram Likes | Real Mixed",  "price": "4.000đ",  "qty": "1k"},
            {"id": "ig_lk_07", "name": "[7765] instagram Likes ~ HQ - Max 1",  "price": "4.200đ",  "qty": "1k"},
            {"id": "ig_lk_08", "name": "[7907] instagram Likes ~ HQ - Max 1",  "price": "9.800đ",  "qty": "1k"},
            {"id": "ig_lk_09", "name": "[8018] Instagram Likes - HQ - Max 1",  "price": "12.500đ", "qty": "1k"},
            {"id": "ig_lk_10", "name": "[7596] Instagram Likes - USA HQ - M",  "price": "16.000đ", "qty": "1k"},
            {"id": "ig_lk_11", "name": "[7591] Instagram Like | Vietnamese",   "price": "44.000đ", "qty": "1k"},
        ],
    },
    "view": {
        "label": "View Video / Reels",
        "example_link": "Link Video / Reels Instagram",
        "servers": [
            {"id": "ig_vw_01", "name": "[7533] 👁️ Lượt Xem Instagram | Tắt", "price": "300đ",    "qty": "1k"},
            {"id": "ig_vw_02", "name": "[7906] 👁️ Lượt Xem Instagram | Tắt", "price": "320đ",    "qty": "1k"},
            {"id": "ig_vw_03", "name": "[7509] 👁️ Lượt Xem Instagram | Tắt", "price": "350đ",    "qty": "1k"},
            {"id": "ig_vw_04", "name": "[7510] 👁️ Lượt Xem Instagram | Tắt", "price": "400đ",    "qty": "1k"},
            {"id": "ig_vw_05", "name": "[7508] 👁️ Lượt Xem Instagram | Tắt", "price": "450đ",    "qty": "1k"},
            {"id": "ig_vw_06", "name": "[7534] 👁️ Lượt Xem Instagram | Tắt", "price": "700đ",    "qty": "1k"},
            {"id": "ig_vw_07", "name": "[7358] Instagram Lượt Xem Story | T", "price": "1.500đ",  "qty": "1k"},
            {"id": "ig_vw_08", "name": "[7359] Instagram Lượt Xem Story | T", "price": "2.000đ",  "qty": "1k"},
            {"id": "ig_vw_09", "name": "[7360] Instagram Lượt Xem Story | T", "price": "6.000đ",  "qty": "1k"},
            {"id": "ig_vw_10", "name": "[5109] Lượt xem story Instagram - M", "price": "4.500đ",  "qty": "1k"},
        ],
    },
    "story": {
        "label": "View Story",
        "example_link": "Link Story Instagram",
        "servers": [
            {"id": "ig_st_01", "name": "[7358] Instagram Lượt Xem Story | T", "price": "1.500đ",  "qty": "1k"},
            {"id": "ig_st_02", "name": "[7359] Instagram Lượt Xem Story | T", "price": "2.000đ",  "qty": "1k"},
            {"id": "ig_st_03", "name": "[7360] Instagram Lượt Xem Story | T", "price": "6.000đ",  "qty": "1k"},
            {"id": "ig_st_04", "name": "[5109] Lượt xem story Instagram - M", "price": "4.500đ",  "qty": "1k"},
            {"id": "ig_st_05", "name": "[6059] Instagram Story Poll Votes",   "price": "24.000đ", "qty": "1k"},
            {"id": "ig_st_06", "name": "[6060] Instagram Story Poll Votes",   "price": "24.000đ", "qty": "1k"},
        ],
    },
}


# Mapping lookup dictionary
_SMM_LOOKUP = {}
for _cat_key, _cat in TIKTOK_PACKAGES.items():
    for _srv in _cat["servers"]:
        _SMM_LOOKUP[_srv["id"]] = ("tiktok", _cat_key, _srv)

for _cat_key, _cat in FACEBOOK_PACKAGES.items():
    for _srv in _cat["servers"]:
        _SMM_LOOKUP[_srv["id"]] = ("facebook", _cat_key, _srv)

for _cat_key, _cat in TELEGRAM_PACKAGES.items():
    for _srv in _cat["servers"]:
        _SMM_LOOKUP[_srv["id"]] = ("telegram", _cat_key, _srv)

for _cat_key, _cat in INSTAGRAM_PACKAGES.items():
    for _srv in _cat["servers"]:
        _SMM_LOOKUP[_srv["id"]] = ("instagram", _cat_key, _srv)


def _parse_price(price_str: str) -> int:
    s = str(price_str).strip()
    for tok in ("₫", "đ", "Đ", "$", "VND", "vnd", " "):
        s = s.replace(tok, "")
    s = s.replace(".", "").replace(",", "")
    try:
        return int(s)
    except (TypeError, ValueError):
        return 0


_admin_bot = _TgBot(token=BOT2_TOKEN)

TOOL_PRICE     = svc.TOOL_PRICE
TOOL_NAME      = svc.TOOL_NAME
KEO_CALL_PRICE = svc.KEO_CALL_PRICE
KEO_CALL_NAME  = svc.KEO_CALL_NAME

SOURCE_BANKVIP_PRICE = svc.SOURCE_BANKVIP_PRICE
SOURCE_BANKVIP_NAME  = svc.SOURCE_BANKVIP_NAME
SOURCE_KIEMLUA_PRICE = svc.SOURCE_KIEMLUA_PRICE
SOURCE_KIEMLUA_NAME  = svc.SOURCE_KIEMLUA_NAME
SOURCE_ATDRAK_PRICE  = svc.SOURCE_ATDRAK_PRICE
SOURCE_ATDRAK_NAME   = svc.SOURCE_ATDRAK_NAME
SOURCE_CATALOG       = svc.SOURCE_CATALOG


# ─── Source helpers ───────────────────────────────────────────────
def _get_source_path(key: str) -> str:
    _, _, filename = SOURCE_CATALOG[key]
    return os.path.join(os.path.dirname(__file__), "file", filename)


async def _deliver_source(bot, uid: int, key: str, amount: int):
    _, src_name, filename = SOURCE_CATALOG[key]
    msg = (
        f"🎉 <b>THANH TOÁN THÀNH CÔNG!</b>\n"
        f"─────────────────────────────\n"
        f"📂 Source: <b>{src_name}</b>\n"
        f"💵 Đã thanh toán: <b>{pay.fmt(amount)}</b>\n"
        f"─────────────────────────────\n"
        f"📥 File source được gửi ngay bên dưới."
    )
    await bot.send_message(uid, msg, parse_mode=ParseMode.HTML, reply_markup=kb_main())
    try:
        with open(_get_source_path(key), "rb") as f:
            await bot.send_document(
                uid, document=f, filename=filename,
                caption=f"📂 <b>{src_name}</b>\n💵 Đã thanh toán: <b>{pay.fmt(amount)}</b>",
                parse_mode=ParseMode.HTML,
            )
    except FileNotFoundError:
        log.error(f"Source file không tồn tại — {filename}")
        await bot.send_message(uid, "⚠️ File source đang được bảo trì, admin sẽ gửi lại sớm.")
    except Exception as e:
        log.error(f"send_document source {key} → {uid}: {e}")


async def _notify_admin_source_sold(uid: int, amount: int, ref: str, via: str, src_name: str):
    user  = db.get_user(uid)
    uname = (user.get("username") or "─") if user else "─"
    fname = (user.get("full_name") or "─") if user else "─"
    await _send_admin(
        f"📂 <b>SOURCE ĐÃ BÁN — {via}</b>\n"
        f"─────────────────────────────\n"
        f"📦 Source: <b>{src_name}</b>\n"
        f"👤 @{uname} (<code>{uid}</code>) — {fname}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📌 Ref: <code>{ref}</code>"
    )


async def show_qr_source(update: Update, ctx: ContextTypes.DEFAULT_TYPE, key: str, amount: int):
    src_price, src_name, _ = SOURCE_CATALOG[key]
    user   = await ensure_user(update)
    ref    = f"SRC{key.upper()}{uuid.uuid4().hex[:8].upper()}"
    qr_img = pay.qr_url(amount, ref)
    caption = (
        f"💳 <b>THANH TOÁN MUA SOURCE</b>\n"
        f"─────────────────────────────\n"
        f"📂 Source: <b>{src_name}</b>\n"
        f"💰 Số tiền: <b>{pay.fmt(amount)}</b>\n"
        f"🏦 Ngân hàng: <b>TPBank</b>\n"
        f"👤 Chủ TK: <b>{BANK_NAME}</b>\n"
        f"🔢 Số TK: <code>{BANK_ACC}</code>\n"
        f"─────────────────────────────\n"
        f"📌 <b>NỘI DUNG CHUYỂN KHOẢN (BẮT BUỘC):</b>\n<code>{ref}</code>\n"
        f"─────────────────────────────\n"
        f"⏰ QR hết hạn sau <b>15 phút</b>\n"
        f"✅ Hệ thống tự gửi file source ngay khi nhận tiền"
    )
    kb = kb_payment(ref)
    await _cleanup_old_qr(ctx, user["user_id"], f"SRC{key.upper()}")
    pmt_id = db.new_payment(user["user_id"], amount, ref, {"source_key": key}, 0)
    chat_id = update.effective_chat.id
    sent_msg = None
    try:
        sent_msg = await ctx.bot.send_photo(chat_id=chat_id, photo=qr_img, caption=caption, reply_markup=kb, parse_mode=ParseMode.HTML)
    except Exception as e:
        log.warning(f"QR source photo failed ({e}) — text fallback")
        fallback = caption + f"\n\n🔗 <a href='{qr_img}'>Nhấn đây để xem mã QR</a>"
        try:
            sent_msg = await ctx.bot.send_message(chat_id, fallback, reply_markup=kb, parse_mode=ParseMode.HTML)
        except Exception as e2:
            log.error(f"QR source text fallback failed: {e2}")
    if sent_msg:
        db.set_payment_msg_id(pmt_id, sent_msg.message_id)
    asyncio.create_task(hook.watch_payment_ref(ref, user["user_id"]))
    await _send_admin(
        f"🔔 <b>QR SOURCE ĐANG CHỜ THANH TOÁN</b>\n"
        f"📂 Source: <b>{src_name}</b>\n"
        f"👤 UID: <code>{user['user_id']}</code>  @{user.get('username','─')}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📌 Ref: <code>{ref}</code>"
    )


def _get_tool_path() -> str:
    base = os.path.join(os.path.dirname(__file__), "file")
    for name in ("lc79md5.html", "lc79.html"):
        p = os.path.join(base, name)
        if os.path.exists(p):
            return p
    return os.path.join(base, "lc79md5.html")

LC79_PATH = _get_tool_path()


async def _send_admin(text: str):
    try:
        await _admin_bot.send_message(ADMIN_CHAT_ID, text, parse_mode=ParseMode.HTML)
    except Exception as e:
        log.warning(f"_send_admin → {ADMIN_CHAT_ID}: {e}")


async def notify_admin_tx(amount: int, desc: str, user: dict | None, ref: str | None, matched: bool):
    if matched and user:
        uname = user.get("username") or "─"
        fname = user.get("full_name") or "─"
        uid = user["user_id"]
        balance = user.get("balance", 0)
        user_txt = f"👤 <b>User:</b>\n🆔 <code>{uid}</code>\n📛 @{uname} — {fname}\n💰 Số dư: <b>{pay.fmt(balance)}</b>"
        status_txt = f"✅ Khớp: <code>{ref}</code>"
        icon = "✅"
    else:
        user_txt = "👤 <b>User:</b> Không xác định"
        status_txt = "─"
        icon = "⚠️"
    text = (
        f"💰 <b>TIỀN VÀO</b> {icon}\n"
        f"─────────────────────────────\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📝 <code>{desc[:120]}</code>\n"
        f"📌 {status_txt}\n"
        f"─────────────────────────────\n{user_txt}"
    )
    await _send_admin(text)


async def _notify_admin_tool_sold(uid: int, amount: int, ref: str, via: str):
    user  = db.get_user(uid)
    uname = (user.get("username") or "─") if user else "─"
    fname = (user.get("full_name") or "─") if user else "─"
    await _send_admin(
        f"🛠️ <b>TOOL ĐÃ BÁN — {via}</b>\n"
        f"─────────────────────────────\n"
        f"👤 @{uname} (<code>{uid}</code>) — {fname}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📌 Ref: <code>{ref}</code>"
    )


async def _notify_admin_keocall_sold(uid: int, amount: int, ref: str, via: str, oid: str):
    user  = db.get_user(uid)
    uname = (user.get("username") or "─") if user else "─"
    fname = (user.get("full_name") or "─") if user else "─"
    await _send_admin(
        f"🎯 <b>ĐƠN KÉO CALL — {via}</b>\n"
        f"─────────────────────────────\n"
        f"👤 @{uname} (<code>{uid}</code>) — {fname}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📦 Order: <code>{oid}</code>\n"
        f"📌 Ref: <code>{ref}</code>\n"
        f"⚡ <i>Admin liên hệ user để xử lý đơn.</i>"
    )


def txt_welcome(u: dict) -> str:
    name = u.get("full_name") or u.get("username") or "Khách"
    return (
        "╔═══════════════════════════╗\n"
        "║                🛠️ AI DEV SHOP  ║\n"
        "╚═══════════════════════════╝\n\n"
        f"👋 Chào <b>{name}</b>!\n\n"
        f"🆔 ID: <code>{u['user_id']}</code>\n"
        f"💰 Số dư: <b>{pay.fmt(u['balance'])}</b>\n"
        f"📦 Tổng đơn: <b>{u['total_orders']}</b>\n\n"
        "⬇️ Chọn thao tác bên dưới:"
    )


def txt_profile(u: dict) -> str:
    return (
        "👤 <b>THÔNG TIN TÀI KHOẢN</b>\n"
        "─────────────────────────────\n"
        f"🆔 ID: <code>{u['user_id']}</code>\n"
        f"👤 Tên: <b>{u.get('full_name','─')}</b>\n"
        f"📛 Username: @{u.get('username','─')}\n"
        f"💰 Số dư: <b>{pay.fmt(u['balance'])}</b>\n"
        f"📦 Tổng đơn: <b>{u['total_orders']}</b>\n"
        f"💸 Đã chi: <b>{pay.fmt(u['total_spent'])}</b>\n"
        "─────────────────────────────"
    )


def kb_main() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🛠️  Mua Tool — {pay.fmt(TOOL_PRICE)}", callback_data="buy_tool")],
        [InlineKeyboardButton(f"🎯  Kéo Call Đọc Bài — {pay.fmt(KEO_CALL_PRICE)}", callback_data="buy_keocall")],
        [InlineKeyboardButton("📂  Mua Source Code",         callback_data="menu:source")],
        [InlineKeyboardButton("🌐  Buff Mạng Xã Hội",        callback_data="menu:buff_mxh")],
        [InlineKeyboardButton("💎  Mua Gemini Pro 3 Tháng",  callback_data="menu:gemini")],
        [
            InlineKeyboardButton("💳 Nạp Tiền",  callback_data="menu:topup"),
            InlineKeyboardButton("👤 Tài Khoản", callback_data="menu:profile"),
        ],
    ])


def kb_confirm_tool(ref: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Xác Nhận & Mua", callback_data=f"confirm_tool:{ref}"),
        InlineKeyboardButton("❌ Huỷ",             callback_data="back:main"),
    ]])


def kb_confirm_keocall(ref: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Xác Nhận & Mua", callback_data=f"confirm_keocall:{ref}"),
        InlineKeyboardButton("❌ Huỷ",             callback_data="back:main"),
    ]])


def kb_payment(ref: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Kiểm Tra Thanh Toán", callback_data=f"chkpay:{ref}")],
        [InlineKeyboardButton("❌ Huỷ Thanh Toán",      callback_data=f"cancelpay:{ref}")],
    ])


def kb_topup() -> InlineKeyboardMarkup:
    amounts = [50_000, 100_000, 200_000, 500_000, 1_000_000]
    rows, row = [], []
    for a in amounts:
        row.append(InlineKeyboardButton(pay.fmt(a), callback_data=f"tamt:{a}"))
        if len(row) == 3:
            rows.append(row); row = []
    if row:
        rows.append(row)
    rows += [
        [InlineKeyboardButton("✏️ Nhập Số Tiền Khác", callback_data="tamt:custom")],
        [InlineKeyboardButton("◀️ Quay Lại",          callback_data="back:main")],
    ]
    return InlineKeyboardMarkup(rows)


def kb_back(target: str = "main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("◀️ Quay Lại", callback_data=f"back:{target}")]])


def kb_confirm_source(key: str, ref: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Xác Nhận & Mua", callback_data=f"confirm_source:{key}:{ref}"),
        InlineKeyboardButton("❌ Huỷ",             callback_data="back:main"),
    ]])


def kb_source() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💎  Source BankVIP — {pay.fmt(SOURCE_BANKVIP_PRICE)}", callback_data="buy_source:bankvip")],
        [InlineKeyboardButton(f"💰  Source KiemLua — {pay.fmt(SOURCE_KIEMLUA_PRICE)}", callback_data="buy_source:kiemlua")],
        [InlineKeyboardButton(f"📱  Source AtDrak (MiniApp) — {pay.fmt(SOURCE_ATDRAK_PRICE)}", callback_data="buy_source:atdrak")],
        [InlineKeyboardButton("◀️ Quay Lại", callback_data="back:main")],
    ])


# ─── Buff MXH keyboards ─────────────────────────────────────
def kb_buff_mxh() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [_btn("TikTok",    "buff_platform:tiktok",    "tiktok")],
        [_btn("YouTube",   "buff_platform:youtube",   "youtube")],
        [_btn("Telegram",  "buff_platform:telegram",  "telegram")],
        [_btn("Facebook",  "buff_platform:facebook",  "facebook")],
        [_btn("Instagram", "buff_platform:instagram", "instagram")],
        [InlineKeyboardButton("◀️ Quay Lại", callback_data="back:main")],
    ])


def kb_tiktok_types() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [_btn("FOLLOWER",               "tiktok_cat:follower",   "follower")],
        [_btn("Tim Video",              "tiktok_cat:tim_video",  "tim_video")],
        [_btn("View Video",             "tiktok_cat:view_video", "view_video")],
        [_btn("Tăng Bình Luận",         "tiktok_cat:binh_luan",  "binh_luan")],
        [_btn("Tăng Share & Lưu Video", "tiktok_cat:share_luu",  "share_luu")],
        [InlineKeyboardButton("◀️ Quay Lại", callback_data="back:buff_mxh")],
    ])


def kb_facebook_types() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("❤️ Tăng Like & Cảm Xúc", callback_data="fb_cat:like"),
            InlineKeyboardButton("👥 Tăng Follower",       callback_data="fb_cat:follow")
        ],
        [
            InlineKeyboardButton("👥 Thành Viên Nhóm",     callback_data="fb_cat:member"),
            InlineKeyboardButton("👁️ View Video / Reels",  callback_data="fb_cat:view")
        ],
        [
            InlineKeyboardButton("👁️ Mắt Xem Livestream",  callback_data="fb_cat:live"),
            InlineKeyboardButton("💬 Like Bình Luận",      callback_data="fb_cat:comment")
        ],
        [InlineKeyboardButton("🔄 Tăng Chia Sẻ (Share)",   callback_data="fb_cat:share")],
        [InlineKeyboardButton("◀️ Đổi nền tảng khác",      callback_data="back:buff_mxh")],
    ])


def kb_telegram_types() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👥 Tăng Member Kênh / Nhóm", callback_data="tg_cat:member"),
            InlineKeyboardButton("👁️ Tăng View Bài Viết",      callback_data="tg_cat:view")
        ],
        [
            InlineKeyboardButton("👍 Thả Cảm Xúc Bài Viết",    callback_data="tg_cat:reaction"),
            InlineKeyboardButton("🔄 Chia Sẻ Bài Viết",        callback_data="tg_cat:share")
        ],
        [InlineKeyboardButton("◀️ Đổi nền tảng khác",          callback_data="back:buff_mxh")],
    ])


def kb_instagram_types() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👥 Tăng Follower Instagram", callback_data="ig_cat:follow"),
            InlineKeyboardButton("❤️ Tăng Like Bài Viết",      callback_data="ig_cat:like")
        ],
        [
            InlineKeyboardButton("👁️ Tăng View Video / Reels", callback_data="ig_cat:view"),
            InlineKeyboardButton("👁️ Tăng View Story",         callback_data="ig_cat:story")
        ],
        [InlineKeyboardButton("◀️ Đổi nền tảng khác",          callback_data="back:buff_mxh")],
    ])


def kb_smm_servers(platform: str, cat_key: str) -> InlineKeyboardMarkup:
    if platform == "tiktok":
        cat = TIKTOK_PACKAGES[cat_key]
    elif platform == "facebook":
        cat = FACEBOOK_PACKAGES[cat_key]
    elif platform == "telegram":
        cat = TELEGRAM_PACKAGES[cat_key]
    else:
        cat = INSTAGRAM_PACKAGES[cat_key]
        
    rows = []
    for srv in cat["servers"]:
        label = f"{srv['name']} ( {srv['price']}/{srv['qty']} )"
        rows.append([InlineKeyboardButton(label, callback_data=f"smm_srv:{srv['id']}")])
        
    back_target = f"back:{platform}"
    rows.append([InlineKeyboardButton("◀️ Quay Lại", callback_data=back_target)])
    return InlineKeyboardMarkup(rows)


def kb_srv_detail(platform: str, srv_id: str, cat_key: str) -> InlineKeyboardMarkup:
    back_target = f"back:{platform}cat:{cat_key}"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛒 Đặt Đơn Ngay", callback_data=f"smm_order:{srv_id}")],
        [InlineKeyboardButton("◀️ Quay Lại",      callback_data=back_target)],
    ])


def kb_confirm_smm(platform: str, srv_id: str, cat_key: str, ref: str) -> InlineKeyboardMarkup:
    back_target = f"back:{platform}cat:{cat_key}"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Xác Nhận & Đặt", callback_data=f"confirm_smm:{srv_id}:{ref}")],
        [InlineKeyboardButton("❌ Huỷ",             callback_data=back_target)],
    ])


def txt_buff_mxh() -> str:
    return (
        "🌐 <b>DỊCH VỤ TĂNG TƯƠNG TÁC MẠNG XÃ HỘI</b>\n"
        "Hệ thống máy chủ tự động 24/7 - Giá siêu rẻ - Tốc độ cực nhanh!\n\n"
        "Bảo hành uy tín, hỗ trợ đầy đủ các nền tảng phổ biến:\n"
        "• <b>TikTok:</b> Follower, Thả tim, View video, Mắt livestream...\n"
        "• <b>Facebook:</b> Like bài viết, Follow, Thành viên nhóm, View Reels...\n"
        "• <b>Telegram:</b> Member nhóm/kênh, View post, Thả Reaction...\n"
        "• <b>Instagram & YouTube:</b> Follower, Sub, Like, View, 4000h...\n\n"
        "👇 Vui lòng chọn nền tảng bạn muốn tăng tương tác:"
    )


def txt_tiktok_types() -> str:
    return (
        "🌐 <b>TĂNG TƯƠNG TÁC TIKTOK</b>\n"
        "─────────────────────────────\n"
        "Vui lòng chọn hình thức tương tác bạn muốn tăng:"
    )


def txt_facebook_types() -> str:
    return (
        "🌐 <b>TĂNG TƯƠNG TÁC 👍 FACEBOOK</b>\n"
        "Vui lòng chọn hình thức tương tác bạn muốn tăng:"
    )

def txt_telegram_types() -> str:
    return (
        "🌐 <b>TĂNG TƯƠNG TÁC ✈️ TELEGRAM</b>\n"
        "Vui lòng chọn hình thức tương tác bạn muốn tăng:"
    )
    
def txt_instagram_types() -> str:
    return (
        "🌐 <b>TĂNG TƯƠNG TÁC 📸 INSTAGRAM</b>\n"
        "Vui lòng chọn hình thức tương tác bạn muốn tăng:"
    )


def txt_srv_list(platform: str, cat_key: str) -> str:
    if platform == "tiktok":
        cat = TIKTOK_PACKAGES[cat_key]
        pname = "TikTok"
    elif platform == "facebook":
        cat = FACEBOOK_PACKAGES[cat_key]
        pname = "Facebook"
    elif platform == "telegram":
        cat = TELEGRAM_PACKAGES[cat_key]
        pname = "Telegram"
    else:
        cat = INSTAGRAM_PACKAGES[cat_key]
        pname = "Instagram"
        
    label = cat["label"]
    return (
        f"⚡ <b>DANH SÁCH MÁY CHỦ ({pname} - {label}):</b>\n"
        "Bấm vào máy chủ để xem chi tiết và đặt đơn:"
    )


def txt_srv_detail(platform: str, cat_key: str, srv: dict) -> str:
    if platform == "tiktok":
        cat = TIKTOK_PACKAGES[cat_key]
        pname = "TikTok"
    elif platform == "facebook":
        cat = FACEBOOK_PACKAGES[cat_key]
        pname = "Facebook"
    elif platform == "telegram":
        cat = TELEGRAM_PACKAGES[cat_key]
        pname = "Telegram"
    else:
        cat = INSTAGRAM_PACKAGES[cat_key]
        pname = "Instagram"
        
    label = cat["label"]
    ex    = cat["example_link"]
    return (
        "📦 <b>CHI TIẾT DỊCH VỤ</b>\n"
        "─────────────────────────────\n"
        f"🏷 <b>Tên gói:</b> {pname} {label} | ỔN ĐỊNH🔥\n"
        f"📁 <b>Phân loại:</b> {pname} | {label}\n\n"
        f"💵 <b>Đơn giá:</b> {srv['price']} / {srv['qty']} lượt\n"
        "⚡ <b>Trạng thái:</b> 🟢 Hoạt động tự động 24/7\n\n"
        "📝 <b>Hướng dẫn:</b>\n"
        "• <b>Link:</b> Nhập link bài viết / video / profile cần tăng.\n"
        "• <b>Lưu ý:</b> Tài khoản/Bài viết phải để <b>CÔNG KHAI</b>.\n"
        f"• <b>Ví dụ:</b> <code>{ex}</code>"
    )


async def ensure_user(update: Update) -> dict:
    u    = update.effective_user
    user = db.get_user(u.id)
    if not user:
        user = db.upsert_user(u.id, u.username or "", u.full_name or "")
    return user


async def reply(update: Update, text: str, kb: InlineKeyboardMarkup | None = None, parse_mode: str = ParseMode.HTML):
    try:
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=kb, parse_mode=parse_mode)
        else:
            await update.message.reply_text(text, reply_markup=kb, parse_mode=parse_mode)
    except Exception:
        target = update.callback_query.message if update.callback_query else update.message
        await target.reply_text(text, reply_markup=kb, parse_mode=parse_mode)


async def show_main(update: Update, _: ContextTypes.DEFAULT_TYPE):
    user = await ensure_user(update)
    await reply(update, txt_welcome(user), kb_main())


async def _deliver_tool(bot, uid: int, amount: int):
    msg = (
        "🎉 <b>THANH TOÁN THÀNH CÔNG!</b>\n"
        "─────────────────────────────\n"
        f"🛠️ Sản phẩm: <b>{TOOL_NAME}</b>\n"
        f"💵 Số tiền: <b>{pay.fmt(amount)}</b>\n"
        "─────────────────────────────\n"
        "📥 File tool được gửi kèm bên dưới.\n"
        "⚠️ <b>Không chia sẻ cho người khác!</b>"
    )
    await bot.send_message(uid, msg, parse_mode=ParseMode.HTML, reply_markup=kb_main())
    try:
        with open(LC79_PATH, "rb") as f:
            await bot.send_document(
                uid, document=f, filename="lc79md5.html",
                caption=f"🛠️ <b>{TOOL_NAME}</b>\n💵 Đã thanh toán: <b>{pay.fmt(amount)}</b>\n\n📌 Mở file bằng trình duyệt để dùng tool.",
                parse_mode=ParseMode.HTML,
            )
    except FileNotFoundError:
        log.error("Tool file không tồn tại — kiểm tra lc79md5.html")
        await bot.send_message(uid, "⚠️ File tool đang được bảo trì, admin sẽ gửi lại sớm.")
    except Exception as e:
        log.error(f"send_document tool → {uid}: {e}")


async def _deliver_keocall(bot, uid: int, amount: int, ref: str) -> str:
    oid = db.new_order(uid, "KEOCALL", KEO_CALL_NAME, amount, ref)
    db.set_order_status(oid, "processing", "Chờ admin xử lý")
    msg = (
        "🎉 <b>ĐẶT MUA THÀNH CÔNG!</b>\n"
        "─────────────────────────────\n"
        f"🎯 Dịch vụ: <b>{KEO_CALL_NAME}</b>\n"
        f"💵 Số tiền: <b>{pay.fmt(amount)}</b>\n"
        f"📦 Mã đơn: <code>{oid}</code>\n"
        "─────────────────────────────\n"
        "⏳ Đơn đang được xử lý.\n"
        "📞 Admin sẽ liên hệ bạn sớm!"
    )
    try:
        await bot.send_message(uid, msg, parse_mode=ParseMode.HTML, reply_markup=kb_main())
    except Exception as e:
        log.error(f"deliver_keocall notify uid={uid}: {e}")
    return oid


async def _cleanup_old_qr(ctx: ContextTypes.DEFAULT_TYPE, uid: int, prefix: str, skip_pmt_id: str = ""):
    for old in db.get_user_pending_payments(uid, prefix):
        if skip_pmt_id and old["payment_id"] == skip_pmt_id:
            continue
        if not db.expire_payment(old["payment_id"]):
            continue
        if old.get("message_id"):
            try:
                await ctx.bot.delete_message(chat_id=uid, message_id=old["message_id"])
            except Exception:
                pass


async def show_qr_tool(update: Update, ctx: ContextTypes.DEFAULT_TYPE, amount: int):
    user = await ensure_user(update)
    ref = f"TOOL{uuid.uuid4().hex[:8].upper()}"
    qr_img = pay.qr_url(amount, ref)
    caption = (
        "💳 <b>THANH TOÁN MUA TOOL</b>\n"
        "─────────────────────────────\n"
        f"🛠️ Sản phẩm: <b>{TOOL_NAME}</b>\n"
        f"💰 Số tiền: <b>{pay.fmt(amount)}</b>\n"
        f"🏦 Ngân hàng: <b>TPBank</b>\n"
        f"👤 Chủ TK: <b>{BANK_NAME}</b>\n"
        f"🔢 Số TK: <code>{BANK_ACC}</code>\n"
        "─────────────────────────────\n"
        "📌 <b>NỘI DUNG CHUYỂN KHOẢN (BẮT BUỘC):</b>\n"
        f"<code>{ref}</code>\n"
        "─────────────────────────────\n"
        "⏰ QR hết hạn sau <b>15 phút</b>\n"
        "✅ Hệ thống tự gửi file tool ngay khi nhận tiền"
    )
    kb = kb_payment(ref)
    await _cleanup_old_qr(ctx, user["user_id"], "TOOL")
    pmt_id = db.new_payment(user["user_id"], amount, ref, {"tool": True}, 0)
    chat_id = update.effective_chat.id
    sent_msg = None
    try:
        sent_msg = await ctx.bot.send_photo(chat_id=chat_id, photo=qr_img, caption=caption, reply_markup=kb, parse_mode=ParseMode.HTML)
    except Exception as e:
        log.warning(f"QR photo failed ({e}) — text fallback")
        fallback = caption + f"\n\n🔗 <a href='{qr_img}'>Nhấn đây để xem mã QR</a>"
        try:
            sent_msg = await ctx.bot.send_message(chat_id, fallback, reply_markup=kb, parse_mode=ParseMode.HTML)
        except Exception as e2:
            log.error(f"QR text fallback failed: {e2}")
    if sent_msg:
        db.set_payment_msg_id(pmt_id, sent_msg.message_id)
    asyncio.create_task(hook.watch_payment_ref(ref, user["user_id"]))
    await _send_admin(
        f"🔔 <b>QR TOOL ĐANG CHỜ THANH TOÁN</b>\n"
        f"👤 UID: <code>{user['user_id']}</code>  @{user.get('username','─')}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📌 Ref: <code>{ref}</code>"
    )


async def show_qr_keocall(update: Update, ctx: ContextTypes.DEFAULT_TYPE, amount: int):
    user = await ensure_user(update)
    ref = f"KEOCALL{uuid.uuid4().hex[:8].upper()}"
    qr_img = pay.qr_url(amount, ref)
    caption = (
        "💳 <b>THANH TOÁN MUA KÉO CALL</b>\n"
        "─────────────────────────────\n"
        f"🎯 Dịch vụ: <b>{KEO_CALL_NAME}</b>\n"
        f"💰 Số tiền: <b>{pay.fmt(amount)}</b>\n"
        f"🏦 Ngân hàng: <b>TPBank</b>\n"
        f"👤 Chủ TK: <b>{BANK_NAME}</b>\n"
        f"🔢 Số TK: <code>{BANK_ACC}</code>\n"
        "─────────────────────────────\n"
        "📌 <b>NỘI DUNG CHUYỂN KHOẢN (BẮT BUỘC):</b>\n"
        f"<code>{ref}</code>\n"
        "─────────────────────────────\n"
        "⏰ QR hết hạn sau <b>15 phút</b>\n"
        "✅ Admin sẽ liên hệ xử lý ngay khi nhận tiền"
    )
    kb = kb_payment(ref)
    await _cleanup_old_qr(ctx, user["user_id"], "KEOCALL")
    pmt_id = db.new_payment(user["user_id"], amount, ref, {"keocall": True}, 0)
    chat_id = update.effective_chat.id
    sent_msg = None
    try:
        sent_msg = await ctx.bot.send_photo(chat_id=chat_id, photo=qr_img, caption=caption, reply_markup=kb, parse_mode=ParseMode.HTML)
    except Exception as e:
        log.warning(f"QR keocall photo failed ({e}) — text fallback")
        fallback = caption + f"\n\n🔗 <a href='{qr_img}'>Nhấn đây để xem mã QR</a>"
        try:
            sent_msg = await ctx.bot.send_message(chat_id, fallback, reply_markup=kb, parse_mode=ParseMode.HTML)
        except Exception as e2:
            log.error(f"QR keocall text fallback failed: {e2}")
    if sent_msg:
        db.set_payment_msg_id(pmt_id, sent_msg.message_id)
    asyncio.create_task(hook.watch_payment_ref(ref, user["user_id"]))
    await _send_admin(
        f"🔔 <b>QR KÉO CALL ĐANG CHỜ THANH TOÁN</b>\n"
        f"👤 UID: <code>{user['user_id']}</code>  @{user.get('username','─')}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"📌 Ref: <code>{ref}</code>"
    )


async def show_qr_topup(update: Update, ctx: ContextTypes.DEFAULT_TYPE, amount: int):
    user = await ensure_user(update)
    ref = f"NAPTIEN{uuid.uuid4().hex[:8].upper()}"
    qr_img = pay.qr_url(amount, ref)
    caption = (
        "💳 <b>NẠP TIỀN VÀO SỐ DƯ</b>\n"
        "─────────────────────────────\n"
        f"💰 Số tiền: <b>{pay.fmt(amount)}</b>\n"
        f"🏦 Ngân hàng: <b>TPBank</b>\n"
        f"👤 Chủ TK: <b>{BANK_NAME}</b>\n"
        f"🔢 Số TK: <code>{BANK_ACC}</code>\n"
        "─────────────────────────────\n"
        "📌 <b>NỘI DUNG CHUYỂN KHOẢN (BẮT BUỘC):</b>\n"
        f"<code>{ref}</code>\n"
        "─────────────────────────────\n"
        "⏰ Hết hạn sau <b>15 phút</b>\n"
        "✅ Số dư tự cộng sau khi nhận tiền"
    )
    kb = kb_payment(ref)
    await _cleanup_old_qr(ctx, user["user_id"], "NAPTIEN")
    pmt_id = db.new_payment(user["user_id"], amount, ref, {}, 0)
    chat_id = update.effective_chat.id
    sent_msg = None
    try:
        sent_msg = await ctx.bot.send_photo(chat_id=chat_id, photo=qr_img, caption=caption, reply_markup=kb, parse_mode=ParseMode.HTML)
    except Exception as e:
        log.warning(f"Topup QR photo failed ({e})")
        fallback = caption + f"\n\n🔗 <a href='{qr_img}'>Xem mã QR</a>"
        try:
            sent_msg = await ctx.bot.send_message(chat_id, fallback, reply_markup=kb, parse_mode=ParseMode.HTML)
        except Exception as e2:
            log.error(f"Topup QR fallback failed: {e2}")
    if sent_msg:
        db.set_payment_msg_id(pmt_id, sent_msg.message_id)
    asyncio.create_task(hook.watch_payment_ref(ref, user["user_id"]))


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = await ensure_user(update)
    if user.get("is_banned"):
        await update.message.reply_text("⛔ Tài khoản của bạn đã bị khoá.")
        return
    await show_main(update, ctx)


async def cmd_balance(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = await ensure_user(update)
    await update.message.reply_text(f"💰 Số dư: <b>{pay.fmt(user['balance'])}</b>", parse_mode=ParseMode.HTML)


async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q    = update.callback_query
    user = await ensure_user(update)
    if user.get("is_banned"):
        await q.answer("⛔ Tài khoản bị khoá!", show_alert=True)
        return
    await q.answer()
    data = q.data

    if data.startswith("back:"):
        ctx.user_data["await"] = None
        ctx.user_data.pop("smm_pending", None)
        target = data[5:]
        
        if target == "main":
            await show_main(update, ctx)
        elif target == "buff_mxh":
            await reply(update, txt_buff_mxh(), kb_buff_mxh())
        elif target == "tiktok":
            await reply(update, txt_tiktok_types(), kb_tiktok_types())
        elif target == "facebook":
            await reply(update, txt_facebook_types(), kb_facebook_types())
        elif target == "telegram":
            await reply(update, txt_telegram_types(), kb_telegram_types())
        elif target == "instagram":
            await reply(update, txt_instagram_types(), kb_instagram_types())
        elif target.startswith("tiktokcat:"):
            cat_key = target[10:]
            if cat_key in TIKTOK_PACKAGES:
                await reply(update, txt_srv_list("tiktok", cat_key), kb_smm_servers("tiktok", cat_key))
        elif target.startswith("facebookcat:"):
            cat_key = target[12:]
            if cat_key in FACEBOOK_PACKAGES:
                await reply(update, txt_srv_list("facebook", cat_key), kb_smm_servers("facebook", cat_key))
        elif target.startswith("telegramcat:"):
            cat_key = target[12:]
            if cat_key in TELEGRAM_PACKAGES:
                await reply(update, txt_srv_list("telegram", cat_key), kb_smm_servers("telegram", cat_key))
        elif target.startswith("instagramcat:"):
            cat_key = target[13:]
            if cat_key in INSTAGRAM_PACKAGES:
                await reply(update, txt_srv_list("instagram", cat_key), kb_smm_servers("instagram", cat_key))
        return

    if data == "buy_tool":
        bal = user["balance"]
        can_pay = bal >= TOOL_PRICE
        status = "✅ <b>Số dư đủ — sẽ trừ trực tiếp</b>" if can_pay else f"⚠️ <b>Thiếu {pay.fmt(TOOL_PRICE - bal)} → thanh toán QR</b>"
        ref = f"TOOL{uuid.uuid4().hex[:8].upper()}"
        ctx.user_data["tool_pending"] = {"ref": ref}
        txt = (
            "🛠️ <b>XÁC NHẬN MUA TOOL</b>\n"
            "─────────────────────────────\n"
            f"📦 Sản phẩm: <b>{TOOL_NAME}</b>\n"
            f"💵 Giá: <b>{pay.fmt(TOOL_PRICE)}</b>\n"
            "─────────────────────────────\n"
            f"💼 Số dư của bạn: <b>{pay.fmt(bal)}</b>\n"
            f"{status}\n\n"
            "📥 File tool được gửi ngay sau khi thanh toán xong."
        )
        await reply(update, txt, kb_confirm_tool(ref))
        return

    if data == "buy_keocall":
        bal = user["balance"]
        can_pay = bal >= KEO_CALL_PRICE
        status = "✅ <b>Vốn đủ — sẽ trừ trực tiếp</b>" if can_pay else f"⚠️ <b>Thiếu {pay.fmt(KEO_CALL_PRICE - bal)} → thanh toán QR</b>"
        ref = f"KEOCALL{uuid.uuid4().hex[:8].upper()}"
        ctx.user_data["keocall_pending"] = {"ref": ref}
        txt = (
            "🎯 <b>XÁC NHẬN MUA KÉO CALL</b>\n"
            "─────────────────────────────\n"
            f"📦 Dịch vụ: <b>{KEO_CALL_NAME}</b>\n"
            f"💵 Giá: <b>{pay.fmt(KEO_CALL_PRICE)}</b>\n"
            "─────────────────────────────\n"
            f"💼 Vốn hiện tại: <b>{pay.fmt(bal)}</b>\n"
            f"{status}\n\n"
            "⏳ Sau khi thanh toán, admin sẽ liên hệ xử lý đơn."
        )
        await reply(update, txt, kb_confirm_keocall(ref))
        return

    if data.startswith("buy_source:"):
        key = data[11:]
        if key not in SOURCE_CATALOG:
            await q.answer("Source không tồn tại!", show_alert=True)
            return
        src_price, src_name, _ = SOURCE_CATALOG[key]
        bal = user["balance"]
        can_pay = bal >= src_price
        status = "✅ <b>Số dư đủ — sẽ trừ trực tiếp</b>" if can_pay else f"⚠️ <b>Thiếu {pay.fmt(src_price - bal)} → thanh toán QR</b>"
        ref = f"SRC{key.upper()}{uuid.uuid4().hex[:8].upper()}"
        ctx.user_data["source_pending"] = {"key": key, "ref": ref}
        txt = (
            f"📂 <b>XÁC NHẬN MUA SOURCE</b>\n"
            f"─────────────────────────────\n"
            f"📦 Source: <b>{src_name}</b>\n"
            f"💵 Giá: <b>{pay.fmt(src_price)}</b>\n"
            f"─────────────────────────────\n"
            f"💼 Số dư của bạn: <b>{pay.fmt(bal)}</b>\n"
            f"{status}\n\n"
            f"📥 File source được gửi ngay sau khi thanh toán xong."
        )
        await reply(update, txt, kb_confirm_source(key, ref))
        return

    if data.startswith("confirm_source:"):
        parts = data.split(":", 2)
        if len(parts) != 3:
            await q.answer("Dữ liệu lỗi!", show_alert=True); return
        _, key, ref = parts
        if key not in SOURCE_CATALOG:
            await q.answer("Source không tồn tại!", show_alert=True); return
        pend = ctx.user_data.get("source_pending")
        if not pend or pend.get("ref") != ref or pend.get("key") != key:
            await q.answer("Phiên hết hạn, chọn lại!", show_alert=True); return
        src_price, src_name, _ = SOURCE_CATALOG[key]
        ok = db.deduct(user["user_id"], src_price, ref_id=ref, desc=f"Mua {src_name}")
        if not ok:
            try: await q.message.delete()
            except Exception: pass
            await show_qr_source(update, ctx, key, src_price)
            return
        oid = db.new_order(user["user_id"], "SOURCE", src_name, src_price, ref)
        db.set_order_status(oid, "completed", "Mua bằng số dư")
        try: await q.message.delete()
        except Exception: pass
        await _deliver_source(ctx.bot, user["user_id"], key, src_price)
        await _notify_admin_source_sold(user["user_id"], src_price, ref, "Số dư", src_name)
        ctx.user_data.pop("source_pending", None)
        return

    if data == "menu:source":
        txt = (
            "📂 <b>MUA SOURCE CODE</b>\n"
            "─────────────────────────────\n"
            "💎 <b>Source BankVIP</b> — " + pay.fmt(SOURCE_BANKVIP_PRICE) + "\n   └ Source trang web giả ngân hàng\n\n"
            "💰 <b>Source KiemLua</b> — " + pay.fmt(SOURCE_KIEMLUA_PRICE) + "\n   └ Source tool kiếm lua tự động\n\n"
            "📱 <b>Source AtDrak (MiniApp)</b> — " + pay.fmt(SOURCE_ATDRAK_PRICE) + "\n   └ Source mini app\n"
            "─────────────────────────────\n⬇️ Chọn source muốn mua:"
        )
        await reply(update, txt, kb_source())
        return

    if data.startswith("confirm_tool:"):
        ref  = data[13:]
        pend = ctx.user_data.get("tool_pending")
        if not pend or pend.get("ref") != ref:
            await q.answer("Phiên hết hạn, chọn lại!", show_alert=True); return
        ok = db.deduct(user["user_id"], TOOL_PRICE, ref_id=ref, desc=f"Mua {TOOL_NAME}")
        if not ok:
            try: await q.message.delete()
            except Exception: pass
            await show_qr_tool(update, ctx, TOOL_PRICE)
            return
        oid = db.new_order(user["user_id"], "TOOL", TOOL_NAME, TOOL_PRICE, ref)
        db.set_order_status(oid, "completed", "Mua bằng số dư")
        try: await q.message.delete()
        except Exception: pass
        await _deliver_tool(ctx.bot, user["user_id"], TOOL_PRICE)
        await _notify_admin_tool_sold(user["user_id"], TOOL_PRICE, ref, "Số dư")
        ctx.user_data.pop("tool_pending", None)
        return

    if data.startswith("confirm_keocall:"):
        ref  = data[16:]
        pend = ctx.user_data.get("keocall_pending")
        if not pend or pend.get("ref") != ref:
            await q.answer("Phiên hết hạn, chọn lại!", show_alert=True); return
        ok = db.deduct(user["user_id"], KEO_CALL_PRICE, ref_id=ref, desc=f"Mua {KEO_CALL_NAME}")
        if not ok:
            try: await q.message.delete()
            except Exception: pass
            await show_qr_keocall(update, ctx, KEO_CALL_PRICE)
            return
        try: await q.message.delete()
        except Exception: pass
        oid = await _deliver_keocall(ctx.bot, user["user_id"], KEO_CALL_PRICE, ref)
        await _notify_admin_keocall_sold(user["user_id"], KEO_CALL_PRICE, ref, "Số dư", oid)
        ctx.user_data.pop("keocall_pending", None)
        return

    # ── Buff Mạng Xã Hội ─────────────────────────────────────
    if data == "menu:buff_mxh":
        await reply(update, txt_buff_mxh(), kb_buff_mxh())
        return

    if data == "menu:gemini":
        await reply(update,
            "💎 <b>MUA GEMINI PRO 3 THÁNG</b>\n─────────────────────────────\n⏳ Dịch vụ đang được cập nhật.\nVui lòng liên hệ admin để được hỗ trợ.",
            kb_back("main"))
        return

    if data.startswith("buff_platform:"):
        platform = data[14:]
        if platform == "tiktok":
            await reply(update, txt_tiktok_types(), kb_tiktok_types())
        elif platform == "facebook":
            await reply(update, txt_facebook_types(), kb_facebook_types())
        elif platform == "telegram":
            await reply(update, txt_telegram_types(), kb_telegram_types())
        elif platform == "instagram":
            await reply(update, txt_instagram_types(), kb_instagram_types())
        else:
            names = {"youtube": "YouTube"}
            pname = names.get(platform, platform.capitalize())
            await reply(update,
                f"🌐 <b>BUFF {pname.upper()}</b>\n─────────────────────────────\n⏳ Nền tảng này đang được cập nhật.\nVui lòng liên hệ admin hoặc thử lại sau.",
                kb_back("buff_mxh"))
        return

    if data.startswith("tiktok_cat:"):
        cat_key = data[11:]
        if cat_key not in TIKTOK_PACKAGES:
            await q.answer("Danh mục không tồn tại!", show_alert=True); return
        await reply(update, txt_srv_list("tiktok", cat_key), kb_smm_servers("tiktok", cat_key))
        return

    if data.startswith("fb_cat:"):
        cat_key = data[7:]
        if cat_key not in FACEBOOK_PACKAGES:
            await q.answer("Danh mục không tồn tại!", show_alert=True); return
        await reply(update, txt_srv_list("facebook", cat_key), kb_smm_servers("facebook", cat_key))
        return

    if data.startswith("tg_cat:"):
        cat_key = data[7:]
        if cat_key not in TELEGRAM_PACKAGES:
            await q.answer("Danh mục không tồn tại!", show_alert=True); return
        await reply(update, txt_srv_list("telegram", cat_key), kb_smm_servers("telegram", cat_key))
        return

    if data.startswith("ig_cat:"):
        cat_key = data[7:]
        if cat_key not in INSTAGRAM_PACKAGES:
            await q.answer("Danh mục không tồn tại!", show_alert=True); return
        await reply(update, txt_srv_list("instagram", cat_key), kb_smm_servers("instagram", cat_key))
        return

    if data.startswith("smm_srv:"):
        srv_id = data[8:]
        if srv_id not in _SMM_LOOKUP:
            await q.answer("Máy chủ không tồn tại!", show_alert=True); return
        platform, cat_key, srv = _SMM_LOOKUP[srv_id]
        await reply(update, txt_srv_detail(platform, cat_key, srv), kb_srv_detail(platform, srv_id, cat_key))
        return

    if data.startswith("smm_order:"):
        srv_id = data[10:]
        if srv_id not in _SMM_LOOKUP:
            await q.answer("Máy chủ không tồn tại!", show_alert=True); return
        platform, cat_key, srv = _SMM_LOOKUP[srv_id]
        price = _parse_price(srv["price"])
        if price <= 0:
            await q.answer("Giá không hợp lệ, liên hệ admin!", show_alert=True); return
        ref = f"SMM{uuid.uuid4().hex[:8].upper()}"
        ctx.user_data["smm_pending"] = {"srv_id": srv_id, "ref": ref, "price": price, "platform": platform, "cat_key": cat_key}
        bal = user["balance"]
        can_pay = bal >= price
        status = "✅ <b>Số dư đủ — sẽ trừ trực tiếp</b>" if can_pay else f"⚠️ <b>Thiếu {pay.fmt(price - bal)} → nạp thêm rồi đặt lại</b>"
        txt = (
            "🛒 <b>XÁC NHẬN ĐẶT ĐƠN</b>\n"
            "─────────────────────────────\n"
            f"📦 Gói: <b>{srv['name']}</b>\n"
            f"💵 Giá: <b>{srv['price']}/{srv['qty']}</b>\n"
            "─────────────────────────────\n"
            f"💼 Số dư của bạn: <b>{pay.fmt(bal)}</b>\n"
            f"{status}\n\n"
            "📥 Nhập link ngay sau khi xác nhận."
        )
        await reply(update, txt, kb_confirm_smm(platform, srv_id, cat_key, ref))
        return

    if data.startswith("confirm_smm:"):
        parts = data.split(":", 2)
        if len(parts) != 3:
            await q.answer("Dữ liệu lỗi!", show_alert=True); return
        _, srv_id, ref = parts
        pend = ctx.user_data.get("smm_pending")
        if not pend or pend.get("ref") != ref or pend.get("srv_id") != srv_id:
            await q.answer("Phiên hết hạn, chọn lại!", show_alert=True); return
        if srv_id not in _SMM_LOOKUP:
            await q.answer("Gói không tồn tại!", show_alert=True); return
        
        platform, cat_key, srv = _SMM_LOOKUP[srv_id]
        
        if platform == "tiktok":
            cat = TIKTOK_PACKAGES[cat_key]
        elif platform == "facebook":
            cat = FACEBOOK_PACKAGES[cat_key]
        elif platform == "telegram":
            cat = TELEGRAM_PACKAGES[cat_key]
        else:
            cat = INSTAGRAM_PACKAGES[cat_key]
            
        price = pend["price"]
        if user["balance"] < price:
            back_target = f"back:{platform}cat:{cat_key}"
            await reply(update,
                "⚠️ <b>SỐ DƯ KHÔNG ĐỦ</b>\n"
                "─────────────────────────────\n"
                f"📦 Gói: <b>{srv['name']}</b>\n"
                f"💵 Cần: <b>{pay.fmt(price)}</b>\n"
                f"💼 Có: <b>{pay.fmt(user['balance'])}</b>\n"
                f"📉 Thiếu: <b>{pay.fmt(price - user['balance'])}</b>\n\n"
                "Vui lòng nạp thêm rồi đặt lại.",
                InlineKeyboardMarkup([
                    [InlineKeyboardButton("💳 Nạp Tiền", callback_data="menu:topup")],
                    [InlineKeyboardButton("◀️ Quay Lại", callback_data=back_target)]
                ]))
            return
        
        ctx.user_data["await"]          = "smm_link"
        ctx.user_data["smm_srv_id"]     = srv_id
        ctx.user_data["smm_ref"]        = ref
        ctx.user_data["smm_price"]      = price
        ctx.user_data["smm_platform"]   = platform
        ctx.user_data["smm_cat_key"]    = cat_key
        ctx.user_data["prompt_msg_id"]  = q.message.message_id
        ctx.user_data["prompt_chat_id"] = q.message.chat_id
        ctx.user_data.pop("smm_pending", None)
        
        back_target = f"back:{platform}cat:{cat_key}"
        await reply(update,
            "🔗 <b>NHẬP LINK CẦN TĂNG</b>\n"
            "─────────────────────────────\n"
            f"📦 Gói: <b>{srv['name']}</b>\n"
            f"💵 Giá: <b>{pay.fmt(price)}</b>\n"
            f"💼 Số dư: <b>{pay.fmt(user['balance'])}</b>\n\n"
            f"Nhập link {cat['label']}:\n"
            f"<i>Ví dụ: {cat['example_link']}</i>",
            InlineKeyboardMarkup([[InlineKeyboardButton("❌ Huỷ", callback_data=back_target)]]))
        return

    if data == "menu:topup":
        await reply(update, "💳 <b>NẠP TIỀN VÀO SỐ DƯ</b>\n\nChọn mệnh giá muốn nạp:", kb_topup())
        return

    if data == "menu:profile":
        await reply(update, txt_profile(user), kb_back("main"))
        return

    if data.startswith("chkpay:"):
        ref = data[7:]
        pmt = db.get_payment_by_ref(ref)
        if not pmt:
            await q.answer("Đơn không tồn tại hoặc đã xử lý xong!", show_alert=True); return
        await q.answer("⏳ Đang kiểm tra SePay...", show_alert=False)
        found = await hook.check_payment_now(ref)
        await q.answer("✅ Đã tìm thấy giao dịch!" if found else "⏳ Chưa thấy. Chờ 1–2 phút rồi thử lại.", show_alert=True)
        return

    if data.startswith("cancelpay:"):
        ref = data[10:]
        pmt = db.get_payment_by_ref(ref)
        if pmt:
            db.expire_payment(pmt["payment_id"])
        await reply(update, "❌ <b>Đã huỷ thanh toán.</b>\n\nBạn có thể mua lại bất cứ lúc nào.", kb_main())
        return

    if data.startswith("tamt:"):
        val = data[5:]
        if val == "custom":
            ctx.user_data["await"]          = "topup_custom"
            ctx.user_data["prompt_msg_id"]  = q.message.message_id
            ctx.user_data["prompt_chat_id"] = q.message.chat_id
            await reply(update,
                "✏️ <b>NHẬP SỐ TIỀN NẠP</b>\n\nTối thiểu: <b>10.000đ</b>\n\nNhập số tiền (VD: 150000 hoặc 150K):",
                InlineKeyboardMarkup([[InlineKeyboardButton("❌ Huỷ", callback_data="back:main")]]))
            return
        try: await q.message.delete()
        except Exception: pass
        await show_qr_topup(update, ctx, int(val))
        return


async def on_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    state = ctx.user_data.get("await")
    if not state:
        await show_main(update, ctx)
        return
    user = await ensure_user(update)
    text = update.message.text.strip()

    def clean_num(s: str) -> str:
        return s.replace(".", "").replace(",", "").replace("k", "000").replace("K", "000")

    if state == "topup_custom":
        cleaned = clean_num(text)
        if not cleaned.isdigit():
            await update.message.reply_text("❌ Nhập số tiền hợp lệ!")
            return
        amount = int(cleaned)
        if amount < 10_000:
            await update.message.reply_text("❌ Tối thiểu <b>10.000đ</b>!", parse_mode=ParseMode.HTML)
            return
        ctx.user_data["await"] = None
        try: await update.message.delete()
        except Exception: pass
        pmid = ctx.user_data.pop("prompt_msg_id", None)
        pcid = ctx.user_data.pop("prompt_chat_id", None)
        if pmid and pcid:
            try: await ctx.bot.delete_message(chat_id=pcid, message_id=pmid)
            except Exception: pass
        await show_qr_topup(update, ctx, amount)
        return

    if state == "smm_link":
        link     = text.strip()
        srv_id   = ctx.user_data.pop("smm_srv_id", None)
        ref      = ctx.user_data.pop("smm_ref", None)
        price    = ctx.user_data.pop("smm_price", 0)
        platform = ctx.user_data.pop("smm_platform", "tiktok")
        cat_key  = ctx.user_data.pop("smm_cat_key", "")
        
        ctx.user_data["await"] = None
        pmid = ctx.user_data.pop("prompt_msg_id", None)
        pcid = ctx.user_data.pop("prompt_chat_id", None)
        if pmid and pcid:
            try: await ctx.bot.delete_message(chat_id=pcid, message_id=pmid)
            except Exception: pass
        try: await update.message.delete()
        except Exception: pass
        
        if not srv_id or srv_id not in _SMM_LOOKUP or not ref or price <= 0:
            await ctx.bot.send_message(update.effective_chat.id, "⚠️ Phiên đặt hàng hết hạn, vui lòng chọn lại.", parse_mode=ParseMode.HTML, reply_markup=kb_main())
            return
        if not (link.startswith("http://") or link.startswith("https://") or link.startswith("t.me/")):
            await ctx.bot.send_message(update.effective_chat.id,
                "⚠️ Link không hợp lệ. Vui lòng bắt đầu bằng <code>http://</code>, <code>https://</code> hoặc <code>t.me/</code>",
                parse_mode=ParseMode.HTML, reply_markup=kb_main())
            return
        
        _, _, srv = _SMM_LOOKUP[srv_id]
        pname = "TikTok" if platform == "tiktok" else ("Facebook" if platform == "facebook" else ("Telegram" if platform == "telegram" else "Instagram"))
        
        ok = db.deduct(user["user_id"], price, ref_id=ref, desc=f"SMM {pname} {srv['name']}")
        if not ok:
            await ctx.bot.send_message(update.effective_chat.id,
                "⚠️ <b>SỐ DƯ KHÔNG ĐỦ</b>\n─────────────────────────────\n"
                f"📦 Gói: <b>{srv['name']}</b>\n"
                f"💵 Cần: <b>{pay.fmt(price)}</b>\n"
                "Vui lòng nạp thêm rồi đặt lại.",
                parse_mode=ParseMode.HTML, reply_markup=kb_main())
            return
        
        oid = db.new_order(user["user_id"], "SMM", f"{pname} {srv['name']}", price, ref)
        db.set_order_status(oid, "processing", "SMM — chờ xử lý")
        fresh = db.get_user(user["user_id"]) or user
        
        confirm_txt = (
            "✅ <b>ĐẶT ĐƠN THÀNH CÔNG!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🎉 <b>Cảm ơn bạn đã tin tưởng và sử dụng dịch vụ!</b>\n\n"
            f"📦 <b>Gói:</b> {srv['name']}\n"
            f"💵 <b>Đã thanh toán:</b> {pay.fmt(price)}\n"
            f"💼 <b>Số dư còn lại:</b> {pay.fmt(fresh['balance'])}\n"
            f"🔗 <b>Link:</b> <code>{link}</code>\n"
            f"📌 <b>Mã đơn:</b> <code>{oid}</code>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "⏳ <b>Trạng thái:</b> Đơn hàng đang được xử lý tự động.\n"
            "🚀 Hệ thống sẽ hoàn thành trong thời gian sớm nhất.\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🙏 <i>Cảm ơn bạn đã lựa chọn AI DEV SHOP!</i>"
        )
        
        reply_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("◀️ Quay Lại Menu Chính", callback_data="back:main")]
        ])
        
        await ctx.bot.send_message(
            update.effective_chat.id, 
            confirm_txt, 
            parse_mode=ParseMode.HTML, 
            reply_markup=reply_kb
        )
        
        await _send_admin(
            f"📲 <b>ĐƠN SMM MỚI ({pname})</b>\n─────────────────────────────\n"
            f"📦 Gói: <b>{srv['name']}</b>\n"
            f"💵 <b>{pay.fmt(price)}</b>\n"
            f"🔗 Link: <code>{link}</code>\n"
            f"👤 UID: <code>{user['user_id']}</code>  @{user.get('username','─')}\n"
            f"📌 Order: <code>{oid}</code>\n"
            f"📌 Ref: <code>{ref}</code>"
        )
        return

    await show_main(update, ctx)


_app: Application = None


async def credit_from_webhook(uid: int, amount: int, ref: str, pmt_id: str):
    pmt = db.get_payment_by_id(pmt_id)
    if not pmt:
        log.warning(f"credit_from_webhook: payment not found: {pmt_id}")
        return
    if not _app:
        log.error("credit_from_webhook: _app chưa khởi tạo")
        return
    if not db.complete_payment(pmt_id):
        return
    bot    = _app.bot
    msg_id = pmt.get("message_id", 0) or 0
    if msg_id:
        try: await bot.delete_message(chat_id=uid, message_id=msg_id)
        except Exception as e: log.warning(f"delete QR msg {msg_id}: {e}")
    if ref.startswith("NAPTIEN"):
        prefix = "NAPTIEN"
    elif ref.startswith("KEOCALL"):
        prefix = "KEOCALL"
    else:
        prefix = "TOOL"
    for old in db.get_user_pending_payments(uid, prefix):
        if old["payment_id"] == pmt_id:
            continue
        if db.expire_payment(old["payment_id"]):
            try:
                if old.get("message_id"):
                    await bot.delete_message(chat_id=uid, message_id=old["message_id"])
            except Exception:
                pass
    if ref.startswith("SRC"):
        matched_key = None
        for k in SOURCE_CATALOG:
            if ref.startswith(f"SRC{k.upper()}"):
                matched_key = k
                break
        if matched_key is None:
            log.warning(f"credit_from_webhook: unknown SRC ref {ref}")
            return
        src_price, src_name, _ = SOURCE_CATALOG[matched_key]
        if amount < pmt["amount"]:
            await _send_admin(
                f"⚠️ <b>THANH TOÁN THIẾU — KHÔNG GIAO SOURCE</b>\n"
                f"📂 Source: <b>{src_name}</b>\n"
                f"👤 UID: <code>{uid}</code>\n"
                f"📌 Ref: <code>{ref}</code>\n"
                f"💵 Cần: <b>{pay.fmt(pmt['amount'])}</b>\n"
                f"💵 Nhận: <b>{pay.fmt(amount)}</b>")
            return
        oid = db.new_order(uid, "SOURCE", src_name, amount, ref)
        db.set_order_status(oid, "completed", "Auto — giao source")
        try: await _deliver_source(bot, uid, matched_key, amount)
        except Exception as e: log.error(f"deliver_source {matched_key} uid={uid}: {e}")
        await _notify_admin_source_sold(uid, amount, ref, "QR", src_name)
        return
    if ref.startswith("TOOL"):
        if amount < pmt["amount"]:
            await _send_admin(
                f"⚠️ <b>THANH TOÁN THIẾU — KHÔNG GIAO TOOL</b>\n"
                f"👤 UID: <code>{uid}</code>\n"
                f"📌 Ref: <code>{ref}</code>\n"
                f"💵 Cần: <b>{pay.fmt(pmt['amount'])}</b>\n"
                f"💵 Nhận: <b>{pay.fmt(amount)}</b>")
            return
        oid = db.new_order(uid, "TOOL", TOOL_NAME, amount, ref)
        db.set_order_status(oid, "completed", "Auto — giao tool")
        try: await _deliver_tool(bot, uid, amount)
        except Exception as e: log.error(f"deliver_tool uid={uid}: {e}")
        await _notify_admin_tool_sold(uid, amount, ref, "QR")
        return
    if ref.startswith("KEOCALL"):
        if amount < pmt["amount"]:
            await _send_admin(
                f"⚠️ <b>THANH TOÁN THIẾU — KHÔNG XỬ LÝ KÉO CALL</b>\n"
                f"👤 UID: <code>{uid}</code>\n"
                f"📌 Ref: <code>{ref}</code>\n"
                f"💵 Cần: <b>{pay.fmt(pmt['amount'])}</b>\n"
                f"💵 Nhận: <b>{pay.fmt(amount)}</b>")
            return
        oid = await _deliver_keocall(bot, uid, amount, ref)
        await _notify_admin_keocall_sold(uid, amount, ref, "QR", oid)
        return
    db.credit(uid, amount, ref_id=ref, desc="Nạp tiền QR")
    user = db.get_user(uid)
    if not user:
        return
    try:
        await bot.send_message(uid,
            "✅ <b>NẠP TIỀN THÀNH CÔNG!</b>\n"
            "─────────────────────────────\n"
            f"💰 Số tiền: <b>{pay.fmt(amount)}</b>\n"
            f"💼 Số dư mới: <b>{pay.fmt(user['balance'])}</b>\n"
            f"📌 Ref: <code>{ref}</code>",
            parse_mode=ParseMode.HTML, reply_markup=kb_main())
    except Exception as e:
        log.error(f"notify topup uid={uid}: {e}")
    await _send_admin(
        f"✅ <b>NẠP TIỀN THÀNH CÔNG</b>\n"
        f"👤 UID: <code>{uid}</code>  @{user.get('username','─')}\n"
        f"💵 <b>{pay.fmt(amount)}</b>\n"
        f"💼 Số dư mới: <b>{pay.fmt(user['balance'])}</b>\n"
        f"📌 Ref: <code>{ref}</code>"
    )


def build_app() -> Application:
    global _app
    app = Application.builder().token(BOT1_TOKEN).build()
    app.add_handler(CommandHandler("start",   cmd_start))
    app.add_handler(CommandHandler("balance", cmd_balance))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    _app = app
    return app