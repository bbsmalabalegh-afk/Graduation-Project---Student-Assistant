"""اختبار الموقع كله في متصفح حقيقي (Chromium) على سيرفر حقيقي (uvicorn).
بيجرب: الدخول، لوحة التحكم والرسومات، التنبؤ السريع، جدول الطلاب، إضافة طالب ودرجاته،
إنشاء حساب طالب، وصفحة الطالب.

محتاج:  pip install playwright && playwright install chromium
لو مش متسطب الاختبار بيتخطى.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

try:
    import fastapi  # noqa: F401
    import uvicorn  # noqa: F401
    from playwright.sync_api import expect, sync_playwright
except ImportError as e:
    raise unittest.SkipTest(f"e2e needs fastapi + uvicorn + playwright: {e}")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "e2e-screenshots")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class BrowserE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"
        env = dict(os.environ,
                   DB_PATH=os.path.join(tempfile.mkdtemp(), "e2e.db"),
                   SEED_DEMO="1", DEMO_DOCTOR_PASSWORD="DemoDoc12345",
                   ADMIN_EMAIL="admin@e2e.edu", ADMIN_PASSWORD="AdminE2E123",
                   SECRET_KEY="e2e-secret-key-that-is-long-enough-1234567890")
        cls.server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", str(cls.port)],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for _ in range(60):
            try:
                urllib.request.urlopen(cls.base + "/api/health", timeout=1)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        else:
            cls.server.kill()
            raise RuntimeError("server did not start:\n" + cls.server.stdout.read().decode())
        os.makedirs(SHOTS, exist_ok=True)
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.terminate()

    def new_page(self):
        page = self.browser.new_page(viewport={"width": 1300, "height": 1000})
        page.errors = []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        return page

    def login(self, page, email, password):
        page.goto(self.base + "/login.html")
        page.fill("#email", email)
        page.fill("#password", password)
        page.click("#loginBtn")
        page.wait_for_url("**/dashboard.html")

    def test_doctor_flow(self):
        page = self.new_page()
        # الصفحة محمية: من غير دخول بترجع للـ login
        page.goto(self.base + "/dashboard.html")
        page.wait_for_url("**/login.html")

        # باسورد غلط
        page.fill("#email", "doctor@univ.edu")
        page.fill("#password", "wrong-password")
        page.click("#loginBtn")
        expect(page.locator("#loginError")).to_be_visible()

        self.login(page, "doctor@univ.edu", "DemoDoc12345")
        expect(page.locator("#userName")).not_to_be_empty()

        # الإحصائيات والرسومات (10 طلاب تجريبيين)
        expect(page.locator("#statTotal")).to_have_text("10")
        expect(page.locator("#statAssessed")).to_have_text("10")
        page.wait_for_function("() => window.Chart && Chart.getChart('riskChart') && Chart.getChart('deptChart')")
        page.screenshot(path=os.path.join(SHOTS, "1-dashboard.png"), full_page=True)

        # تنبؤ سريع
        for k, v in dict(admission_grade="105", age_at_enrollment="27", sem1_enrolled="6", sem1_approved="1",
                         sem1_grade="6", sem2_enrolled="6", sem2_approved="0", sem2_grade="0").items():
            page.fill("#" + k, v)
        page.select_option("#tuition_up_to_date", "0")
        page.select_option("#scholarship_holder", "0")
        page.click("#predictBtn")
        expect(page.locator("#resultBox")).to_contain_text("خطر مرتفع")
        page.screenshot(path=os.path.join(SHOTS, "2-quick-predict.png"), full_page=True)

        # جدول الطلاب
        page.click("a[href='students.html'][data-staff-only]")
        page.wait_for_url("**/students.html")
        expect(page.locator("#studentsBody tr")).to_have_count(10)
        page.fill("#search", "سارة")
        expect(page.locator("#studentsBody tr")).to_have_count(1)
        page.fill("#search", "")
        expect(page.locator("#studentsBody tr")).to_have_count(10)
        page.select_option("#riskFilter", "High")
        expect(page.locator("#studentsBody tr").first).to_contain_text("خطر مرتفع")
        page.select_option("#riskFilter", "")

        # إضافة طالب + درجاته + تنبؤ
        page.click("#toggleAdd")
        page.fill("#newCode", "20249999")
        page.fill("#newName", "طالب اختبار")
        page.fill("#newEmail", "e2e.student@univ.edu")
        page.fill("#newDept", "Computer Science")
        page.fill("#newLevel", "2")
        page.click("#addBtn")
        expect(page.locator("#detailCard")).to_be_visible()
        expect(page.locator("#detailName")).to_contain_text("20249999")
        for k, v in dict(admission_grade="150", age_at_enrollment="18", sem1_enrolled="6", sem1_approved="6",
                         sem1_grade="15", sem2_enrolled="6", sem2_approved="6", sem2_grade="15").items():
            page.fill("#r_" + k, v)
        page.click("#predictBtn")
        expect(page.locator("#resultBox")).to_contain_text("خطر منخفض")
        expect(page.locator("#historyBox tr")).to_have_count(1)
        expect(page.locator("#studentsBody tr")).to_have_count(11)
        page.screenshot(path=os.path.join(SHOTS, "3-students.png"), full_page=True)

        # فتح طالب تجريبي: الفورم بيتملى بدرجاته
        page.locator("#studentsBody tr", has_text="20210003").locator("[data-open]").click()
        expect(page.locator("#detailName")).to_contain_text("20210003")
        expect(page.locator("#r_admission_grade")).to_have_value("105")

        # حذف (تأكيد على خطوتين)
        row = page.locator("#studentsBody tr", has_text="20249999")
        row.locator("[data-del]").click()
        expect(row.locator("[data-del]")).to_have_text("تأكيد الحذف؟")
        row.locator("[data-del]").click()
        expect(page.locator("#studentsBody tr")).to_have_count(10)

        self.assertEqual(page.errors, [], page.errors)

    def test_student_register_flow(self):
        # الدكتور يضيف الطالب بإيميله ويقيّمه
        page = self.new_page()
        self.login(page, "doctor@univ.edu", "DemoDoc12345")
        page.goto(self.base + "/students.html")
        page.click("#toggleAdd")
        page.fill("#newCode", "20248888")
        page.fill("#newName", "ليلى سامي")
        page.fill("#newEmail", "laila.e2e@univ.edu")
        page.click("#addBtn")
        expect(page.locator("#detailCard")).to_be_visible()
        for k, v in dict(admission_grade="120", age_at_enrollment="20", sem1_enrolled="6", sem1_approved="3",
                         sem1_grade="10", sem2_enrolled="6", sem2_approved="2", sem2_grade="9").items():
            page.fill("#r_" + k, v)
        page.click("#predictBtn")
        expect(page.locator("#historyBox tr")).to_have_count(1)
        page.click("#logoutBtn")

        # الطالبة تعمل حساب بنفس الإيميل → تدخل على طول وتشوف نتيجتها
        page.goto(self.base + "/register.html")
        page.fill("#fullName", "ليلى سامي")
        page.fill("#email", "laila.e2e@univ.edu")
        page.fill("#password", "Laila12345")
        page.fill("#password2", "Laila1234X")
        page.click("#registerBtn")
        expect(page.locator("#formError")).to_contain_text("مش زي بعض")
        page.fill("#password2", "Laila12345")
        page.click("#registerBtn")
        page.wait_for_url("**/dashboard.html")
        expect(page.locator("#myResults")).to_be_visible()
        expect(page.locator("#myResultsBody")).to_contain_text("آخر تقييم")
        # الطالب مش شايف الإحصائيات ولا رابط الطلاب
        expect(page.locator("#statsSection")).to_be_hidden()
        expect(page.locator("a[href='students.html'][data-staff-only]")).to_be_hidden()
        page.screenshot(path=os.path.join(SHOTS, "4-student-dashboard.png"), full_page=True)
        # ولو فتح صفحة الطلاب بيرجع للوحة
        page.goto(self.base + "/students.html")
        page.wait_for_url("**/dashboard.html")
        self.assertEqual(page.errors, [], page.errors)


if __name__ == "__main__":
    unittest.main()
