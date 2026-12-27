"""
Scheduler Service Module
จัดการตารางเวลาการส่งสรุปข่าวแดงทุกเช้าวันจันทร์
และแจ้งเตือนวันหยุดตลาดสหรัฐฯ รายเดือน/รายสัปดาห์
"""

import datetime
import time
import threading
from typing import Callable, Optional
import schedule

from logger import get_logger
from config import config

logger = get_logger("SchedulerService")


class AlertScheduler:
    """
    คลาสควบคุมตารางเวลา (Scheduler) ตามหลัก OOP
    - ส่งสรุปข่าวแดงทุกเช้าวันจันทร์
    """

    def __init__(
        self,
        news_job_callback: Callable[[], None],
        london_alert_callback: Optional[Callable[[], None]] = None,
        release_alert_callback: Optional[Callable[[], None]] = None,
        monthly_holiday_callback: Optional[Callable[[], None]] = None,
        weekly_holiday_callback: Optional[Callable[[], None]] = None,
    ):
        self.news_job_callback = news_job_callback
        self.london_alert_callback = london_alert_callback
        self.release_alert_callback = release_alert_callback
        self.monthly_holiday_callback = monthly_holiday_callback
        self.weekly_holiday_callback = weekly_holiday_callback
        self._is_running = False
        self._thread: Optional[threading.Thread] = None

    def setup_schedules(self) -> None:
        """ตั้งค่าตารางงานสำหรับส่งสรุปข่าวและตรวจสัญญาณ"""
        schedule.clear()

        # 1. งานส่งสรุปข่าวแดง: สัปดาห์ละ 1 ครั้ง ในทุกๆ เช้าวันจันทร์ (เช่น 06:30 น.)
        alert_day = config.news.weekly_alert_day.lower()
        alert_time = config.news.weekly_alert_time

        logger.info(f"📅 กำหนดตารางส่งสรุปข่าวแดง: ทุกวัน {alert_day.capitalize()} เวลา {alert_time} น.")

        if alert_day == "monday":
            schedule.every().monday.at(alert_time).do(self._safe_run_news_job)
        elif alert_day == "sunday":
            schedule.every().sunday.at(alert_time).do(self._safe_run_news_job)
        else:
            schedule.every().monday.at(alert_time).do(self._safe_run_news_job)

        # 2. คำเตือนห้ามเทรดช่วง London Session (14:00 น.) เฉพาะวันที่มีข่าวสีแดง
        if config.news.london_alert_enabled and self.london_alert_callback is not None:
            london_time = config.news.london_alert_time
            logger.info(f"⏰ กำหนดตารางเตือนห้ามเทรดช่วง London Session: ทุกวัน เวลา {london_time} น. (เฉพาะวันที่มีข่าวแดง)")
            schedule.every().day.at(london_time).do(self._safe_run_london_job)

        # 3. ตรวจผลข่าวจริง (Actual) หลังข่าวแดงออก -- วนตรวจทุก 1 นาที (มี delay+dedup กันส่งซ้ำ)
        if config.news.news_release_alert_enabled and self.release_alert_callback is not None:
            logger.info(f"⏰ กำหนดตารางตรวจผลข่าวจริง: ทุก 1 นาที (ส่งหลังข่าวออก {config.news.news_release_alert_delay_minutes} นาที)")
            schedule.every(1).minutes.do(self._safe_run_release_job)

        # 4. แจ้งเตือนวันหยุดตลาดสหรัฐฯ (วันที่ 1 ของทุกเดือน + ทุกสัปดาห์)
        if config.news.holiday_alert_enabled:
            if self.monthly_holiday_callback is not None:
                monthly_time = config.news.monthly_holiday_alert_time
                logger.info(f"🏦 กำหนดตารางสรุปวันหยุดตลาดสหรัฐฯ รายเดือน: วันที่ 1 เวลา {monthly_time} น.")
                schedule.every().day.at(monthly_time).do(self._safe_run_monthly_holiday_job)

            if self.weekly_holiday_callback is not None:
                holiday_day = config.news.weekly_holiday_alert_day.lower()
                holiday_time = config.news.weekly_holiday_alert_time
                logger.info(f"🏦 กำหนดตารางแจ้งเตือนวันหยุดตลาดสหรัฐฯ รายสัปดาห์: ทุกวัน {holiday_day.capitalize()} เวลา {holiday_time} น.")
                day_scheduler = schedule.every().sunday if holiday_day == "sunday" else schedule.every().monday
                day_scheduler.at(holiday_time).do(self._safe_run_weekly_holiday_job)

    def _safe_run_news_job(self) -> None:
        """เรียกใช้งานฟังก์ชันส่งข่าวพร้อมดักจับ Exception"""
        logger.info("⏰ ถึงเวลาส่งสรุปข่าวประจำสัปดาห์ตามตารางนัดหมาย!")
        try:
            self.news_job_callback()
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดในการรันงานสรุปข่าว: {e}", exc_info=True)

    def _safe_run_london_job(self) -> None:
        """เรียกใช้งานฟังก์ชันเตือน London Session พร้อมดักจับ Exception"""
        logger.info("⏰ ถึงเวลาตรวจสอบคำเตือน London Session ตามกำหนดเวลา...")
        try:
            if self.london_alert_callback is not None:
                self.london_alert_callback()
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดในการรันงานเตือน London Session: {e}", exc_info=True)

    def _safe_run_release_job(self) -> None:
        """เรียกใช้งานฟังก์ชันตรวจผลข่าวจริง พร้อมดักจับ Exception"""
        try:
            if self.release_alert_callback is not None:
                self.release_alert_callback()
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดในการรันงานตรวจผลข่าวจริง: {e}", exc_info=True)

    def _safe_run_monthly_holiday_job(self) -> None:
        """ส่งสรุปวันหยุดประจำเดือน เฉพาะวันที่ 1 ของเดือน"""
        if datetime.date.today().day != 1:
            return
        logger.info("🏦 ถึงเวลาส่งสรุปวันหยุดตลาดสหรัฐฯ ประจำเดือน!")
        try:
            if self.monthly_holiday_callback is not None:
                self.monthly_holiday_callback()
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดในการรันงานสรุปวันหยุดรายเดือน: {e}", exc_info=True)

    def _safe_run_weekly_holiday_job(self) -> None:
        """ส่งแจ้งเตือนวันหยุดประจำสัปดาห์"""
        logger.info("🏦 ถึงเวลาส่งแจ้งเตือนวันหยุดตลาดสหรัฐฯ ประจำสัปดาห์!")
        try:
            if self.weekly_holiday_callback is not None:
                self.weekly_holiday_callback()
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดในการรันงานแจ้งเตือนวันหยุดรายสัปดาห์: {e}", exc_info=True)

    def start_background(self) -> None:
        """เริ่มการทำงาน Scheduler ใน Background Thread"""
        if self._is_running:
            logger.warning("Scheduler กำลังทำงานอยู่แล้ว")
            return

        self.setup_schedules()
        self._is_running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="SchedulerThread")
        self._thread.start()
        logger.info("🚀 Scheduler เริ่มทำงานใน Background Thread เรียบร้อยแล้ว")

    def _run_loop(self) -> None:
        """ลูปหลักในการรัน Schedule"""
        while self._is_running:
            try:
                schedule.run_pending()
                time.sleep(1)
            except Exception as e:
                logger.error(f"ข้อผิดพลาดที่ไม่คาดคิดใน Scheduler Loop: {e}")
                time.sleep(5)

    def stop(self) -> None:
        """หยุดการทำงานของ Scheduler"""
        logger.info("กำลังหยุดการทำงานของ Scheduler...")
        self._is_running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        schedule.clear()
        logger.info("Scheduler หยุดทำงานแล้ว")
