"""
Market Calendar Service Module
คำนวณปฏิทินวันทำการและวันหยุดของตลาด/ธนาคารสหรัฐอเมริกา (NYSE / COMEX / US Banks)
เพื่อให้เว็บแสดงได้ชัดเจนว่า "วันไหนเทรดได้ปกติ" และ "วันไหนตลาดปิด (เช่น 25 ธันวาคม)"
"""

import datetime
from dataclasses import dataclass
from typing import Dict, List, Optional

from logger import get_logger

logger = get_logger("MarketCalendarService")


@dataclass(frozen=True)
class MarketHoliday:
    """ข้อมูลวันหยุด 1 วัน"""
    date: datetime.date
    name_en: str
    name_th: str
    closes_market: bool = True
    early_close: bool = False
    note: str = ""

    @property
    def day_name_th(self) -> str:
        return _DAY_NAMES_TH[self.date.weekday()]


_DAY_NAMES_TH = (
    "วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัสบดี",
    "วันศุกร์", "วันเสาร์", "วันอาทิตย์",
)

_MONTH_NAMES_TH = (
    "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
    "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม",
)


def _easter_sunday(year: int) -> datetime.date:
    """คำนวณวันอีสเตอร์ (Anonymous Gregorian algorithm) ใช้หา Good Friday"""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> datetime.date:
    """วัน weekday ตัวที่ n ของเดือน (เช่น วันจันทร์ที่ 3 ของมกราคม = MLK Day)"""
    first = datetime.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + datetime.timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> datetime.date:
    """วัน weekday ตัวสุดท้ายของเดือน (เช่น วันจันทร์สุดท้ายของพฤษภาคม = Memorial Day)"""
    if month == 12:
        last = datetime.date(year, 12, 31)
    else:
        last = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    return last - datetime.timedelta(days=(last.weekday() - weekday) % 7)


def _observed(day: datetime.date) -> datetime.date:
    """กฎเลื่อนวันหยุดที่ตรงกับสุดสัปดาห์: เสาร์ -> ศุกร์, อาทิตย์ -> จันทร์"""
    if day.weekday() == 5:
        return day - datetime.timedelta(days=1)
    if day.weekday() == 6:
        return day + datetime.timedelta(days=1)
    return day


class MarketCalendarService:
    """
    บริการคำนวณวันเทรดและวันหยุดสหรัฐฯ แบบอัตโนมัติตามกฎปฏิทินทุกปี
    (ไม่ต้องพึ่งไฟล์ภายนอกหรืออินเทอร์เน็ต)
    """

    def holidays(self, year: int) -> List[MarketHoliday]:
        """คืนรายการวันหยุดทั้งหมดของปี พร้อมวันปิดเร็ว (เรียงตามวันที่)"""
        ny = _observed(datetime.date(year, 1, 1))
        mlk = _nth_weekday(year, 1, 0, 3)
        presidents = _nth_weekday(year, 2, 0, 3)
        good_friday = _easter_sunday(year) - datetime.timedelta(days=2)
        memorial = _last_weekday(year, 5, 0)
        juneteenth = _observed(datetime.date(year, 6, 19))
        independence = _observed(datetime.date(year, 7, 4))
        labor = _nth_weekday(year, 9, 0, 1)
        columbus = _nth_weekday(year, 10, 0, 2)
        veterans = _observed(datetime.date(year, 11, 11))
        thanksgiving = _nth_weekday(year, 11, 3, 4)
        christmas = _observed(datetime.date(year, 12, 25))

        items: List[MarketHoliday] = [
            MarketHoliday(ny, "New Year's Day", "วันขึ้นปีใหม่สหรัฐฯ", True, False,
                          "ตลาดหุ้น/ทองคำ futures ปิด"),
            MarketHoliday(mlk, "Martin Luther King Jr. Day", "วันมาร์ติน ลูเธอร์ คิง จูเนียร์", True, False,
                          "ตลาดสหรัฐฯ ปิด"),
            MarketHoliday(presidents, "Presidents' Day", "วันประธานาธิบดี (Washington's Birthday)", True, False,
                          "ตลาดสหรัฐฯ ปิด"),
            MarketHoliday(good_friday, "Good Friday", "วันศุกร์ประเสริฐ", True, False,
                          "ตลาดหุ้น/ทองคำ futures ปิด"),
            MarketHoliday(memorial, "Memorial Day", "วันรำลึกทหารผ่านศึก (Memorial Day)", True, False,
                          "ตลาดสหรัฐฯ ปิด"),
            MarketHoliday(juneteenth, "Juneteenth", "วันปลดปล่อยทาส (Juneteenth)", True, False,
                          "ตลาดสหรัฐฯ ปิด"),
            MarketHoliday(independence, "Independence Day", "วันเอกราชสหรัฐฯ (4 กรกฎาคม)", True, False,
                          "ตลาดหุ้น/ทองคำ futures ปิด"),
            MarketHoliday(labor, "Labor Day", "วันแรงงานสหรัฐฯ", True, False,
                          "ตลาดสหรัฐฯ ปิด"),
            MarketHoliday(columbus, "Columbus Day", "วันโคลัมบัส", False, False,
                          "ธนาคาร/ตลาดพันธบัตรสหรัฐฯ ปิด — NYSE และ COMEX ยังเปิดปกติ สภาพคล่องอาจ thinner"),
            MarketHoliday(veterans, "Veterans Day", "วันทหารผ่านศึกสหรัฐฯ", False, False,
                          "ธนาคาร/ตลาดพันธบัตรสหรัฐฯ ปิด — NYSE และ COMEX ยังเปิดปกติ สภาพคล่องอาจ thinner"),
            MarketHoliday(thanksgiving, "Thanksgiving Day", "วันขอบคุณพระเจ้า", True, False,
                          "ตลาดหุ้น/ทองคำ futures ปิด"),
            MarketHoliday(christmas, "Christmas Day", "วันคริสต์มาส (25 ธันวาคม)", True, False,
                          "ตลาดหุ้น/ทองคำ futures ปิด — ทองคำเทรดไม่ได้"),
        ]

        early: List[MarketHoliday] = []
        day_after_tg = thanksgiving + datetime.timedelta(days=1)
        early.append(MarketHoliday(day_after_tg, "Day After Thanksgiving", "วันหลังวันขอบคุณพระเจ้า",
                                   False, True, "NYSE/COMEX ปิดเร็วเวลา 13:00 น. อเมริกา (01:00 น. ไทยถัดไป)"))
        dec24 = datetime.date(year, 12, 24)
        if dec24.weekday() < 5:
            early.append(MarketHoliday(dec24, "Christmas Eve", "วันก่อนคริสต์มาส",
                                       False, True, "NYSE/COMEX ปิดเร็วเวลา 13:00 น. อเมริกา"))
        jul3 = datetime.date(year, 7, 3)
        if jul3.weekday() < 5 and independence != jul3 and independence == datetime.date(year, 7, 4):
            early.append(MarketHoliday(jul3, "Day Before Independence Day", "วันก่อนวันเอกราช",
                                       False, True, "NYSE/COMEX ปิดเร็วเวลา 13:00 น. อเมริกา"))

        closed_dates = {h.date for h in items}
        merged = list(items) + [e for e in early if e.date not in closed_dates]
        merged.sort(key=lambda h: h.date)
        return merged

    def holiday_on(self, day: datetime.date) -> Optional[MarketHoliday]:
        """คืนข้อมูลวันหยุด/ปิดเร็วของวันที่ระบุ (หรือ None ถ้าเป็นวันปกติ)"""
        for h in self.holidays(day.year):
            if h.date == day:
                return h
        return None

    def get_day_status(self, day: datetime.date) -> Dict:
        """
        คืนสถานะของวันหนึ่ง ๆ สำหรับแสดงผลในเว็บ
        status: HOLIDAY | WEEKEND | EARLY_CLOSE | BANK_HOLIDAY | TRADING
        """
        holiday = self.holiday_on(day)
        thai = _DAY_NAMES_TH[day.weekday()]
        base = {
            "date": day,
            "day_name_th": thai,
            "holiday": holiday,
        }
        if holiday and holiday.closes_market:
            return {
                **base,
                "status": "HOLIDAY",
                "label": "⛔ ตลาดปิด (วันหยุดสหรัฐฯ)",
                "short": "ปิด",
                "color": "#ef4444",
                "bg": "rgba(239,68,68,0.22)",
                "can_trade": False,
                "detail": f"{holiday.name_th} ({holiday.name_en}) — {holiday.note}",
            }
        if day.weekday() >= 5:
            return {
                **base,
                "status": "WEEKEND",
                "label": "🗓️ วันหยุดสุดสัปดาห์",
                "short": "สุดสัปดาห์",
                "color": "#94a3b8",
                "bg": "rgba(148,163,184,0.12)",
                "can_trade": False,
                "detail": "ตลาด Forex และทองคำปิด จะกลับมาเปิดวันจันทร์ช่วงเช้า",
            }
        if holiday and holiday.early_close:
            return {
                **base,
                "status": "EARLY_CLOSE",
                "label": "⚠️ เปิดแต่ปิดเร็ว (Early Close)",
                "short": "ปิดเร็ว",
                "color": "#f59e0b",
                "bg": "rgba(245,158,11,0.18)",
                "can_trade": True,
                "detail": f"{holiday.name_th} — {holiday.note}",
            }
        if holiday:
            return {
                **base,
                "status": "BANK_HOLIDAY",
                "label": "✅ เทรดได้ (ธนาคารสหรัฐฯ ปิด)",
                "short": "ธนาคารปิด",
                "color": "#38bdf8",
                "bg": "rgba(56,189,248,0.16)",
                "can_trade": True,
                "detail": f"{holiday.name_th} ({holiday.name_en}) — {holiday.note}",
            }
        return {
            **base,
            "status": "TRADING",
            "label": "✅ เทรดได้ปกติ",
            "short": "เทรดปกติ",
            "color": "#10b981",
            "bg": "rgba(16,185,129,0.14)",
            "can_trade": True,
            "detail": "วันทำการปกติของตลาดสหรัฐฯ (NYSE / COMEX เปิดเต็มวัน)",
        }

    def month_days(self, year: int, month: int) -> List[Dict]:
        """คืนสถานะของทุกวันในเดือนที่ระบุ"""
        if month == 12:
            last_day = 31
        else:
            last_day = (datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)).day
        return [self.get_day_status(datetime.date(year, month, d)) for d in range(1, last_day + 1)]

    def next_closed_market_day(self, start: datetime.date) -> Optional[MarketHoliday]:
        """คืนวันหยุดที่ทำให้ตลาดปิดครั้งถัดไปจาก start (ไม่รวม start)"""
        for year in (start.year, start.year + 1):
            for h in self.holidays(year):
                if h.date > start and h.closes_market:
                    return h
        return None

    def next_trading_day(self, start: datetime.date) -> Optional[datetime.date]:
        """คืนวันเทรดได้ปกติครั้งถัดไปจาก start (รวม start ถ้าวันนี้เทรดได้)"""
        day = start
        for _ in range(15):
            if self.get_day_status(day)["can_trade"]:
                return day
            day += datetime.timedelta(days=1)
        return None

    def _format_day_line(self, info: Dict) -> str:
        d = info["date"]
        date_text = f"{info['day_name_th']}ที่ {d.day} {_MONTH_NAMES_TH[d.month - 1]} {d.year}"
        holiday = info.get("holiday")
        if holiday is not None:
            return f"• {date_text} — {holiday.name_th}"
        return f"• {date_text}"

    def format_monthly_alert_message(self, year: int, month: int) -> str:
        """สรุปวันที่ตลาด/ธนาคารสหรัฐฯ ปิดในเดือนที่ระบุ สำหรับส่งแจ้งเตือน LINE วันที่ 1 ของทุกเดือน"""
        days = self.month_days(year, month)
        closed = [d for d in days if d["status"] == "HOLIDAY"]
        early = [d for d in days if d["status"] == "EARLY_CLOSE"]
        bank_only = [d for d in days if d["status"] == "BANK_HOLIDAY"]
        trading = [d for d in days if d["status"] == "TRADING"]
        weekend = [d for d in days if d["status"] == "WEEKEND"]

        lines = [f"🏦 [สรุปวันหยุดตลาดสหรัฐฯ ประจำเดือน {_MONTH_NAMES_TH[month - 1]} {year}]", ""]

        lines.append(f"⛔ ตลาดปิด / เทรด XAUUSD ไม่ได้ ({len(closed)} วัน):")
        if closed:
            lines.extend(self._format_day_line(d) for d in closed)
        else:
            lines.append("• ไม่มี — เดือนนี้ตลาดไม่มีวันหยุด (ปิดเฉพาะเสาร์-อาทิตย์ตามปกติ)")

        lines.append("")
        lines.append(f"⚠️ เปิดแต่ปิดเร็ว ({len(early)} วัน):")
        if early:
            lines.extend(self._format_day_line(d) for d in early)
        else:
            lines.append("• ไม่มี")

        lines.append("")
        lines.append(f"ℹ️ ธนาคารปิดแต่ตลาดเปิดปกติ ({len(bank_only)} วัน):")
        if bank_only:
            lines.extend(self._format_day_line(d) for d in bank_only)
        else:
            lines.append("• ไม่มี")

        lines.append("")
        lines.append(
            f"🗓️ วันเทรดปกติ {len(trading)} วัน | วันหยุดสุดสัปดาห์ {len(weekend)} วัน"
        )
        lines.append("💡 อิงปฏิทิน NYSE / COMEX และธนาคารสหรัฐฯ กรุณาตรวจสอบก่อนเข้าเทรดช่วงวันหยุดครับ")
        return "\n".join(lines)

    def format_weekly_alert_message(self, start: datetime.date) -> str:
        """สรุปวันที่ตลาด/ธนาคารสหรัฐฯ ปิดในช่วง 7 วันนับจาก start สำหรับแจ้งเตือนรายสัปดาห์"""
        days = [self.get_day_status(start + datetime.timedelta(days=i)) for i in range(7)]
        end = days[-1]["date"]
        closed = [d for d in days if d["status"] == "HOLIDAY"]
        early = [d for d in days if d["status"] == "EARLY_CLOSE"]
        bank_only = [d for d in days if d["status"] == "BANK_HOLIDAY"]
        weekend = [d for d in days if d["status"] == "WEEKEND"]

        range_text = (
            f"{start.day} {_MONTH_NAMES_TH[start.month - 1]} {start.year} "
            f"→ {end.day} {_MONTH_NAMES_TH[end.month - 1]} {end.year}"
        )
        lines = [
            "🏦 [แจ้งเตือนวันหยุดตลาดสหรัฐฯ ประจำสัปดาห์]",
            f"📅 ช่วง {range_text}",
            "",
            f"⛔ ตลาดปิด / เทรด XAUUSD ไม่ได้ ({len(closed)} วัน):",
        ]
        if closed:
            lines.extend(self._format_day_line(d) for d in closed)
        else:
            lines.append("• ไม่มี — ตลาดไม่มีวันหยุดในสัปดาห์นี้ (ปิดเฉพาะเสาร์-อาทิตย์ตามปกติ)")

        lines.append("")
        lines.append(f"⚠️ เปิดแต่ปิดเร็ว ({len(early)} วัน):")
        if early:
            lines.extend(self._format_day_line(d) for d in early)
        else:
            lines.append("• ไม่มี")

        lines.append("")
        lines.append(f"ℹ️ ธนาคารปิดแต่ตลาดเปิดปกติ ({len(bank_only)} วัน):")
        if bank_only:
            lines.extend(self._format_day_line(d) for d in bank_only)
        else:
            lines.append("• ไม่มี")

        lines.append("")
        lines.append(f"🗓️ ปิดสุดสัปดาห์ {len(weekend)} วัน (เสาร์-อาทิตย์)")
        lines.append("💡 วันที่ NYSE / COMEX ปิด ทองคำ XAUUSD จะเทรดไม่ได้ครับ")
        return "\n".join(lines)
