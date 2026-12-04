"""تجهيز السيرفر أول مرة: إنشاء الجداول + الأدمن + البيانات التجريبية.

بيتنادى من مكانين:
- وقت تشغيل السيرفر (lifespan في main.py)
- أول Request (من get_db) — عشان على Vercel ممكن السيرفر يقوم من غير lifespan.
آمن إنه يتنادى أكتر من مرة.
"""
import threading

from . import config, services
from .database import connect, init_db

_lock = threading.Lock()
_done = False


def ensure_ready():
    global _done
    if _done:
        return
    with _lock:
        if _done:
            return
        init_db()
        con = connect()
        try:
            if config.ADMIN_EMAIL and config.ADMIN_PASSWORD:
                services.ensure_admin(con, config.ADMIN_EMAIL, config.ADMIN_PASSWORD, config.ADMIN_NAME)
            empty = con.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 0
            if config.SEED_DEMO and config.DEMO_DOCTOR_PASSWORD and empty:
                from .ml.predictor import get_predictor
                from .seed import seed_demo
                try:
                    predictor = get_predictor()
                except RuntimeError as e:
                    print("[WARN]", e)
                    predictor = None
                seed_demo(con, config.DEMO_DOCTOR_EMAIL, config.DEMO_DOCTOR_PASSWORD, predictor)
        finally:
            con.close()
        _done = True


def reset_for_tests():
    global _done
    _done = False
