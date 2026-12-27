"""
Configuration Module for Forex Trading Assistant & Alert System
โหลดและจัดการการตั้งค่าจากไฟล์ .env อย่างปลอดภัยและเป็นระบบ
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

# โหลด Environment Variables จากไฟล์ .env ในไดเรกทอรีปัจจุบัน
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# ฟังก์ชันช่วยอ่านค่า: ค้นหาใน Streamlit Secrets ก่อน แล้วค่อยเป็น Environment Variables
def _get_secret(key: str, default: str = "") -> str:
    """
    อ่านค่าจาก Streamlit Secrets (สำหรับ Streamlit Cloud) หรือ Environment Variables
    ลำดับการค้นหา: 1) Streamlit Secrets  2) os.environ  3) default

    ออกแบบให้ปลอดภัยกับ Streamlit ทุกเวอร์ชัน:
    - บางเวอร์ชัน st.secrets เป็น dict รองรับ .get() / [] ทั้งคู่
    - บางเวอร์ชันไม่มี .get() หรือเข้าถึงแล้วโยน exception ตอนยังไม่มี runtime
    ทำ try/except ทุกทาง เพื่อไม่ให้การ import config หน้าเว็บพลาดได้
    """
    try:
        import streamlit as st

        secs = getattr(st, "secrets", None)
        if secs is not None:
            try:
                value = secs.get(key, None)
            except Exception:
                value = None
            if value is None:
                try:
                    value = secs[key]
                except Exception:
                    value = None
            if value is not None and str(value).strip() and str(value) not in ("your_channel_access_token", "your_user_id"):
                return str(value)
    except Exception:
        pass

    env_value = os.getenv(key)
    if env_value and env_value.strip() and env_value not in ("your_channel_access_token", "your_user_id"):
        return env_value

    return default


def _get_env(key: str, default: str = "") -> str:
    """อ่านค่า Environment Variable ตามปกติ"""
    value = os.getenv(key)
    if value and value.strip() and value not in ("your_channel_access_token", "your_user_id"):
        return value
    return default


@dataclass(frozen=True)
class MT5Config:
    """
    การตั้งค่าสัญลักษณ์และ Timeframe
    (เปลี่ยนจาก MT5Config เดิม - ลบ MT5 login ออก ใช้สำหรับ PriceService แทน)
    """
    symbol: str = field(default_factory=lambda: os.getenv("SYMBOL", "XAUUSDm"))
    timeframe: str = field(default_factory=lambda: os.getenv("TIMEFRAME", "M5"))


@dataclass(frozen=True)
class IndicatorConfig:
    """การตั้งค่าอินดิเคเตอร์ EMA"""
    ema_fast: int = field(default_factory=lambda: int(os.getenv("EMA_FAST", "50")))
    ema_slow: int = field(default_factory=lambda: int(os.getenv("EMA_SLOW", "150")))
    bars_count: int = field(default_factory=lambda: int(os.getenv("BARS_COUNT", "300")))


@dataclass(frozen=True)
class LineConfig:
    """
    การตั้งค่าการแจ้งเตือน LINE
    รองรับทั้ง LINE Notify Token ดั้งเดิม และ LINE Messaging API (Official Account)
    """
    notify_token: str = field(default_factory=lambda: _get_secret("LINE_NOTIFY_TOKEN", ""))
    channel_access_token: str = field(default_factory=lambda: _get_secret("LINE_CHANNEL_ACCESS_TOKEN", ""))
    user_id: str = field(default_factory=lambda: _get_secret("LINE_USER_ID", ""))


@dataclass(frozen=True)
class NewsConfig:
    """การตั้งค่าระบบดึงข่าว ForexFactory"""
    timezone: str = field(default_factory=lambda: os.getenv("TIMEZONE", "Asia/Bangkok"))
    weekly_alert_day: str = field(default_factory=lambda: os.getenv("WEEKLY_ALERT_DAY", "monday"))
    weekly_alert_time: str = field(default_factory=lambda: os.getenv("WEEKLY_ALERT_TIME", "06:30"))  # 06:30 เช้าวันจันทร์ ก่อนตลาดเปิด
    # สกุลเงินที่ต้องการแจ้งเตือนใน LINE (คั่นด้วย , เช่น "USD,EUR") ค่าเริ่มต้นเฉพาะ USD
    # อ่านผ่าน _get_secret เพื่อให้ตั้งค่าใน Streamlit Secrets ได้ด้วย
    weekly_alert_currencies: str = field(default_factory=lambda: _get_secret("WEEKLY_ALERT_CURRENCIES", "USD"))
    # คำเตือนห้ามเทรดช่วงเริ่ม London Session (14:00 น. เวลาไทย) ในวันที่มีข่าวสีแดง
    # - ตลาดจะ Sideway ตั้งแต่ 14:00 จนถึงเวลาข่าวจริงออก โอกาสแพ้สูง -> ส่งเตือนให้รอข่าวจริงก่อนเข้าเทรด
    london_alert_enabled: bool = field(default_factory=lambda: os.getenv("LONDON_ALERT_ENABLED", "true").lower() == "true")
    london_alert_time: str = field(default_factory=lambda: os.getenv("LONDON_ALERT_TIME", "14:00"))  # เวลาส่งเตือน (เวลาไทย)
    # แจ้งเตือนผลข่าวจริง (Actual) หลังข่าวแดงออกแล้ว delay นาที
    # - ส่งเป็น Flex Message ที่ตัวเลขค่าจริงเป็นสีเขียว (ดีกว่าคาด) / แดง (แย่กว่าคาด) / เทา (ปกติ)
    news_release_alert_enabled: bool = field(default_factory=lambda: os.getenv("NEWS_RELEASE_ALERT_ENABLED", "true").lower() == "true")
    news_release_alert_delay_minutes: int = field(default_factory=lambda: int(os.getenv("NEWS_RELEASE_ALERT_DELAY_MINUTES", "5")))
    holiday_alert_enabled: bool = field(default_factory=lambda: os.getenv("HOLIDAY_ALERT_ENABLED", "true").lower() == "true")
    monthly_holiday_alert_time: str = field(default_factory=lambda: os.getenv("MONTHLY_HOLIDAY_ALERT_TIME", "08:00"))
    weekly_holiday_alert_day: str = field(default_factory=lambda: os.getenv("WEEKLY_HOLIDAY_ALERT_DAY", "monday"))
    weekly_holiday_alert_time: str = field(default_factory=lambda: os.getenv("WEEKLY_HOLIDAY_ALERT_TIME", "06:35"))


@dataclass(frozen=True)
class AppConfig:
    """คลาสศูนย์รวมการตั้งค่าทั้งหมดของระบบ (Centralized Configuration)"""
    mt5: MT5Config = field(default_factory=MT5Config)
    indicator: IndicatorConfig = field(default_factory=IndicatorConfig)
    line: LineConfig = field(default_factory=LineConfig)
    news: NewsConfig = field(default_factory=NewsConfig)
    poll_interval_seconds: int = field(default_factory=lambda: int(os.getenv("POLL_INTERVAL_SECONDS", "30")))
    # แหล่งข้อมูลราคา: "yahoo" (ค่าเริ่มต้น, GC=F futures) หรือ "twelvedata" (XAU/USD spot)
    price_source: str = field(default_factory=lambda: os.getenv("PRICE_SOURCE", "yahoo").strip().lower())
    twelvedata_api_key: str = field(default_factory=lambda: _get_secret("TWELVEDATA_API_KEY", ""))


# สร้าง Global Config Object พร้อมใช้งาน
config = AppConfig()
