"""
Notification Service Module
ระบบส่งการแจ้งเตือนเข้า LINE
รองรับทั้ง LINE Notify API และ LINE Messaging API (Channel Access Token + Push)
พร้อมระบบบันทึก Log และการตรวจสอบความถูกต้อง
"""

from typing import Optional, Dict, Any
import time
import requests

from logger import get_logger
from config import config

logger = get_logger("NotificationService")


class LineNotifier:
    """
    คลาสจัดการการส่งข้อความผ่าน LINE
    รองรับ:
    1. LINE Messaging API (Push Message) -> แนะนำ เพราะไม่มีวันหมดอายุ
    2. LINE Notify API (Token) -> ทางเลือกคลาสสิก
    """

    LINE_NOTIFY_API_URL = "https://notify-api.line.me/api/notify"
    LINE_PUSH_API_URL = "https://api.line.me/v2/bot/message/push"
    LINE_QUOTA_URL = "https://api.line.me/v2/bot/message/quota"
    LINE_QUOTA_CONSUMPTION_URL = "https://api.line.me/v2/bot/message/quota/consumption"
    # แคชผลโควต้าไว้ชั่วคราว เพื่อไม่ต้องเรียก LINE API ซ้ำ 2 รอบในทุกข้อความที่ส่ง
    QUOTA_CACHE_SECONDS = 3600  # 1 ชั่วโมง (ตัวเลขโควต้าไม่ค่อยเปลี่ยน)

    def __init__(
        self,
        notify_token: Optional[str] = None,
        channel_access_token: Optional[str] = None,
        user_id: Optional[str] = None,
    ):
        self.notify_token = notify_token or config.line.notify_token
        self.channel_access_token = channel_access_token or config.line.channel_access_token
        self.user_id = user_id or config.line.user_id
        self._quota_cache: Optional[Dict[str, Any]] = None
        self._quota_cache_time: float = 0.0
        self._consumption_cache: Optional[Dict[str, Any]] = None
        self._consumption_cache_time: float = 0.0

    def send_via_line_notify(self, message: str) -> bool:
        """ส่งข้อความผ่าน LINE Notify Service"""
        if not self.notify_token:
            logger.debug("ไม่ได้ตั้งค่า LINE_NOTIFY_TOKEN")
            return False

        headers = {
            "Authorization": f"Bearer {self.notify_token}",
        }
        payload = {"message": message}

        try:
            logger.info("กำลังส่งแจ้งเตือนผ่าน LINE Notify...")
            response = requests.post(
                self.LINE_NOTIFY_API_URL,
                headers=headers,
                data=payload,
                timeout=10,
            )
            if response.status_code == 200:
                logger.info("✅ ส่งข้อความผ่าน LINE Notify สำเร็จ")
                return True
            else:
                logger.error(
                    f"❌ ส่ง LINE Notify ล้มเหลว! รหัส HTTP: {response.status_code}, ข้อความ: {response.text}"
                )
                return False
        except Exception as e:
            logger.error(f"❌ เกิดข้อผิดพลาดขณะส่ง LINE Notify: {e}")
            return False

    def send_flex_message(self, alt_text: str, flex_contents: Dict[str, Any]) -> bool:
        """
        ส่งข้อความ Flex Message ผ่าน LINE Messaging API
        :param alt_text: ข้อความสำรองที่แสดงในหน้าคุยถ้าไม่รองรับ Flex
        :param flex_contents: JSON Body ของ Flex Message (Bubble/BubbleContainer)
        :return: True หากส่งสำเร็จ
        """
        if not self.channel_access_token or not self.user_id:
            logger.debug("ไม่ได้ตั้งค่า LINE_CHANNEL_ACCESS_TOKEN / LINE_USER_ID ข้ามการส่ง Flex")
            return False

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.channel_access_token}",
        }
        payload: Dict[str, Any] = {
            "to": self.user_id,
            "messages": [
                {
                    "type": "flex",
                    "altText": alt_text,
                    "contents": flex_contents,
                }
            ],
        }

        try:
            logger.info("กำลังส่งข้อความ Flex Message ผ่าน LINE Messaging API...")
            response = requests.post(self.LINE_PUSH_API_URL, headers=headers, json=payload, timeout=10)
            if response.status_code == 200:
                logger.info("✅ ส่งข้อความ Flex Message สำเร็จ")
                return True
            else:
                logger.error(
                    f"❌ ส่ง Flex Message ล้มเหลว! รหัส HTTP: {response.status_code}, ข้อความ: {response.text}"
                )
                return False
        except Exception as e:
            logger.error(f"❌ เกิดข้อผิดพลาดขณะส่ง Flex Message: {e}")
            return False

    def send_via_messaging_api(self, message: str) -> bool:
        """ส่งข้อความผ่าน LINE Messaging API (Push Message ไปยัง User ID)"""
        if not self.channel_access_token or not self.user_id:
            logger.debug("ไม่ได้ตั้งค่า LINE_CHANNEL_ACCESS_TOKEN หรือ LINE_USER_ID")
            return False

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.channel_access_token}",
        }
        payload: Dict[str, Any] = {
            "to": self.user_id,
            "messages": [
                {
                    "type": "text",
                    "text": message,
                }
            ],
        }

        try:
            logger.info(f"กำลังส่งข้อความผ่าน LINE Messaging API ไปยัง User ID: {self.user_id[:6]}***...")
            response = requests.post(
                self.LINE_PUSH_API_URL,
                headers=headers,
                json=payload,
                timeout=10,
            )
            if response.status_code == 200:
                logger.info("✅ ส่งข้อความผ่าน LINE Messaging API สำเร็จ")
                return True
            else:
                logger.error(
                    f"❌ ส่ง LINE Messaging API ล้มเหลว! รหัส HTTP: {response.status_code}, ข้อความ: {response.text}"
                )
                return False
        except Exception as e:
            logger.error(f"❌ เกิดข้อผิดพลาดขณะส่ง LINE Messaging API: {e}")
            return False

    def _quota_footer(self) -> str:
        """
        สร้างส่วนท้ายข้อความแสดงจำนวนข้อความ LINE ที่ใช้ไปแล้ว / เหลือ / วันรีเซ็ต
        ใช้ได้เฉพาะ LINE Messaging API ถ้าไม่ตั้งค่าหรือเรียกไม่ได้จะคืนค่าว่าง
        """
        try:
            usage = self.get_consumption()
            if usage is None:
                return ""
            used = int(usage.get("totalUsage", 0) or 0)
            quota = self.get_quota()
            if quota is None:
                return ""
            if quota.get("type") == "none":
                return (
                    "\n\n📊 สถานะข้อความ LINE\n"
                    f"📨 ใช้ไปแล้ว: {used} ข้อความ (แผนนี้ไม่มีวงเงิน)"
                )
            total = int(quota.get("value", 0) or 0)
            remaining = max(total - used, 0)
            return (
                "\n\n📊 สถานะข้อความ LINE (เดือนนี้)\n"
                f"📨 ใช้ไปแล้ว: {used} / {total} ข้อความ\n"
                f"✅ เหลือ: {remaining} ข้อความ\n"
                f"🔄 รีเซ็ต: วันที่ 1 ของทุกเดือน"
            )
        except Exception as e:
            logger.debug(f"ไม่สามารถแนบสรุปยอดโควต้าได้: {e}")
            return ""

    def send(self, message: str) -> bool:
        """
        ส่งข้อความไปยัง LINE โดยจะพยายามส่งทั้ง LINE Messaging API และ LINE Notify ที่มี
        :param message: เนื้อหาข้อความ
        :return: True หากส่งผ่านช่องทางใดช่องทางหนึ่งสำเร็จ
        """
        success = False

        # ต่อท้ายส่วนสรุปยอดโควต้า (เฉพาะเมื่อตรวจได้)
        footer = self._quota_footer()
        full_message = message + footer if footer else message

        # 1. พยายามส่งผ่าน LINE Messaging API (หากมี Access Token & User ID)
        if self.channel_access_token and self.user_id:
            if self.send_via_messaging_api(full_message):
                success = True

        # 2. หากมี LINE Notify Token ให้ส่งด้วย
        if self.notify_token:
            if self.send_via_line_notify(full_message):
                success = True

        if not success:
            logger.warning("⚠️ ไม่สามารถส่งข้อความได้เนื่องจากไม่มี Token หรือ Token ไม่ถูกต้อง")

        return success

    def get_quota(self, use_cache: bool = True) -> Optional[Dict[str, Any]]:
        """
        ดึงวงเงิน (Target Limit) การส่งข้อความประจำเดือนของ LINE Messaging API
        :return: {"type": "limited", "value": 200} หรือ {"type": "none"} (ไม่มีวงเงิน) หรือ None
        """
        if not self.channel_access_token:
            logger.debug("ไม่ได้ตั้งค่า LINE_CHANNEL_ACCESS_TOKEN ข้ามการตรวจโควต้า")
            return None
        # ใช้แคชถ้ายังไม่หมดอายุ ป้องกันการเรียก API ซ้ำในทุกข้อความที่ส่ง
        if use_cache and self._quota_cache and (time.time() - self._quota_cache_time) < self.QUOTA_CACHE_SECONDS:
            return self._quota_cache
        try:
            headers = {"Authorization": f"Bearer {self.channel_access_token}"}
            resp = requests.get(self.LINE_QUOTA_URL, headers=headers, timeout=10)
            if resp.status_code != 200:
                logger.error(f"ดึงโควต้าไม่สำเร็จ HTTP {resp.status_code}: {resp.text}")
                return None
            data = resp.json()
            logger.info(f"โควต้า LINE API: {data}")
            if use_cache:
                self._quota_cache = data
                self._quota_cache_time = time.time()
            return data
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดการดึงโควต้า: {e}")
            return None

    def get_consumption(self, use_cache: bool = True) -> Optional[Dict[str, Any]]:
        """
        ดึงจำนวนข้อความที่ส่งไปแล้วในเดือนนี้ (ใช้ผ่าน LINE Messaging API)
        :return: {"totalUsage": 5} หรือ None
        """
        if not self.channel_access_token:
            logger.debug("ไม่ได้ตั้งค่า LINE_CHANNEL_ACCESS_TOKEN ข้ามการตรวจการใช้ข้อความ")
            return None
        # ใช้แคชถ้ายังไม่หมดอายุ
        if use_cache and self._consumption_cache and (time.time() - self._consumption_cache_time) < self.QUOTA_CACHE_SECONDS:
            return self._consumption_cache
        try:
            headers = {"Authorization": f"Bearer {self.channel_access_token}"}
            resp = requests.get(self.LINE_QUOTA_CONSUMPTION_URL, headers=headers, timeout=10)
            if resp.status_code != 200:
                logger.error(f"ดึงยอดใช้ข้อความไม่สำเร็จ HTTP {resp.status_code}: {resp.text}")
                return None
            data = resp.json()
            logger.info(f"ยอดใช้ข้อความ LINE API เดือนนี้: {data}")
            if use_cache:
                self._consumption_cache = data
                self._consumption_cache_time = time.time()
            return data
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดการดึงยอดใช้ข้อความ: {e}")
            return None


class NotificationService:
    """
    คลาส Facade ประสานงานระบบแจ้งเตือนทั้งหมดของแอพพลิเคชัน
    """

    def __init__(self, notifier: Optional[LineNotifier] = None):
        self.notifier = notifier or LineNotifier()

    def send_weekly_news_alert(self, formatted_message: str) -> bool:
        """ส่งการแจ้งเตือนสรุปข่าวสีแดงประจำสัปดาห์"""
        logger.info("🔔 กำลังส่งการแจ้งเตือนสรุปข่าวแดงประจำสัปดาห์...")
        return self.notifier.send(formatted_message)

    def send_monthly_market_holiday_alert(self, message: str) -> bool:
        """ส่งสรุปวันหยุดตลาดสหรัฐฯ ประจำเดือน (วันที่ 1 ของทุกเดือน)"""
        logger.info("🔔 กำลังส่งสรุปวันหยุดตลาดสหรัฐฯ ประจำเดือน...")
        return self.notifier.send(message)

    def send_weekly_market_holiday_alert(self, message: str) -> bool:
        """ส่งแจ้งเตือนวันหยุดตลาดสหรัฐฯ ประจำสัปดาห์"""
        logger.info("🔔 กำลังส่งแจ้งเตือนวันหยุดตลาดสหรัฐฯ ประจำสัปดาห์...")
        return self.notifier.send(message)

    def send_price_alert(self, alert_message: str) -> bool:
        """ส่งการแจ้งเตือนราคาที่ผู้ใช้ตั้งไว้ (แตะราคาเป้าหมาย)"""
        logger.info("🔔 กำลังส่งการแจ้งเตือนราคาเป้าหมาย...")
        return self.notifier.send(alert_message)

    def send_london_session_warning(self, warning_message: str) -> bool:
        """ส่งคำเตือนห้ามเทรดช่วงเริ่ม London Session ในวันที่มีข่าวสีแดง"""
        logger.info("🔕 กำลังส่งคำเตือนห้ามเทรดช่วง London Session (วันมีข่าวแดง)...")
        return self.notifier.send(warning_message)

    def send_news_release_alert(
        self, alt_text: str, flex_contents: Dict[str, Any], text_message: str
    ) -> bool:
        """
        ส่งแจ้งเตือนผลข่าวจริง (Actual) หลังข่าวออกแล้ว:
        1) ชอบส่ง Flex Message (ตัวเลขค่าจริงมีสีจริง 🟢🔴⚪) ผ่าน LINE Messaging API
        2) ถ้าไม่มี Messaging API -> Fallback ส่งข้อความตัวอักษร (สีแสดงเป็นอีโมจิ) ผ่าน LINE Notify หรือ text push
        """
        # 1) Flex Message มีสีตัวหนังสือจริง ช่องทาง Messaging API
        if self.notifier.channel_access_token and self.notifier.user_id:
            if self.notifier.send_flex_message(alt_text, flex_contents):
                return True

        # 2) Fallback: LINE Notify รองรับแค่ข้อความตัวอักษร
        if self.notifier.notify_token:
            logger.info("🔔 กำลังส่งแจ้งเตือนผลข่าวจริงแบบข้อความ (Fallback) ผ่าน LINE Notify...")
            success = self.notifier.send_via_line_notify(text_message)
            return success

        # 3) สุดท้าย: ส่งเป็นข้อความตัวอักษรธรรมดาผ่าน Messaging API
        logger.info("🔔 กำลังส่งแจ้งเตือนผลข่าวจริงแบบข้อความผ่าน LINE Messaging API...")
        return self.notifier.send(text_message)

    def send_test_message(self) -> bool:
        """ส่งข้อความทดสอบการเชื่อมต่อระบบแจ้งเตือน"""
        test_msg = (
            "🔔 [Test Alert] ทดสอบการเชื่อมต่อระบบแจ้งเตือน\n"
            "ระบบผู้ช่วยเทรด Forex (Trading Assistant & Alert System)\n"
            "สถานะ: ระบบทำงานปกติ พร้อมส่งข่าวเศรษฐกิจและการแจ้งเตือนราคาครับ 🚀"
        )
        return self.notifier.send(test_msg)

    def get_message_usage_summary(self) -> Optional[Dict[str, Any]]:
        """
        สรุปการใช้งานข้อความ LINE API ประจำเดือน (เฉพาะ LINE Messaging API)
        :return: dict เช่น {"type": "limited", "total": 200, "used": 5, "remaining": 195}
                 หรือ {"type": "none", "usage": 5} (แผนไม่มีวงเงิน)
                 หรือ None (ไม่มี Messaging API / เรียกไม่สำเร็จ)
        """
        quota = self.notifier.get_quota()
        usage = self.notifier.get_consumption()
        if quota is None or usage is None:
            return None

        used = int(usage.get("totalUsage", 0) or 0)
        if quota.get("type") == "none":
            return {"type": "none", "used": used}

        total = int(quota.get("value", 0) or 0)
        return {
            "type": "limited",
            "total": total,
            "used": used,
            "remaining": max(total - used, 0),
        }
