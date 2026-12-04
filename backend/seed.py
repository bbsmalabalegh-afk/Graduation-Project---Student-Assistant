"""بيانات تجريبية للعرض والمناقشة.

من التيرمنال:
    python -m backend.seed --admin-email admin@univ.edu --admin-password "StrongPass123"
    python -m backend.seed --demo --doctor-password "Doctor12345"

وعلى السيرفر الأونلاين بتتعمل تلقائي لو SEED_DEMO=1 وقاعدة البيانات فاضية (شوف backend/bootstrap.py).
"""
import argparse

from . import services
from .database import connect, init_db

# (الرقم الجامعي، الاسم، القسم، الفرقة، الدرجات)
DEMO_STUDENTS = [
    ("20210001", "أحمد محمد علي", "Computer Science", 3,
     dict(admission_grade=150, sem1_enrolled=6, sem1_approved=6, sem1_grade=14.5, sem2_enrolled=6,
          sem2_approved=6, sem2_grade=15.0, age_at_enrollment=18, tuition_up_to_date=True, scholarship_holder=True)),
    ("20210002", "سارة علي حسن", "Information Systems", 2,
     dict(admission_grade=120, sem1_enrolled=6, sem1_approved=4, sem1_grade=11.0, sem2_enrolled=6,
          sem2_approved=3, sem2_grade=10.2, age_at_enrollment=20, tuition_up_to_date=True, scholarship_holder=False)),
    ("20210003", "محمود حسن إبراهيم", "Computer Science", 2,
     dict(admission_grade=105, sem1_enrolled=6, sem1_approved=1, sem1_grade=6.0, sem2_enrolled=6,
          sem2_approved=0, sem2_grade=0.0, age_at_enrollment=27, tuition_up_to_date=False, scholarship_holder=False)),
    ("20210004", "منة الله خالد", "Information Technology", 1,
     dict(admission_grade=140, sem1_enrolled=6, sem1_approved=6, sem1_grade=13.2, sem2_enrolled=6,
          sem2_approved=5, sem2_grade=12.8, age_at_enrollment=18, tuition_up_to_date=True, scholarship_holder=False)),
    ("20210005", "يوسف عبد الله", "Information Systems", 3,
     dict(admission_grade=118, sem1_enrolled=7, sem1_approved=3, sem1_grade=10.1, sem2_enrolled=7,
          sem2_approved=2, sem2_grade=9.0, age_at_enrollment=21, tuition_up_to_date=False, scholarship_holder=False)),
    ("20210006", "نور الهدى سمير", "Computer Science", 4,
     dict(admission_grade=162, sem1_enrolled=6, sem1_approved=6, sem1_grade=16.0, sem2_enrolled=6,
          sem2_approved=6, sem2_grade=16.4, age_at_enrollment=18, tuition_up_to_date=True, scholarship_holder=True)),
    ("20210007", "عمر طارق", "Information Technology", 2,
     dict(admission_grade=112, sem1_enrolled=6, sem1_approved=2, sem1_grade=8.5, sem2_enrolled=5,
          sem2_approved=1, sem2_grade=6.0, age_at_enrollment=24, tuition_up_to_date=True, scholarship_holder=False)),
    ("20210008", "مريم أشرف", "Information Systems", 1,
     dict(admission_grade=131, sem1_enrolled=6, sem1_approved=5, sem1_grade=12.0, sem2_enrolled=6,
          sem2_approved=5, sem2_grade=12.5, age_at_enrollment=19, tuition_up_to_date=True, scholarship_holder=False)),
    ("20210009", "كريم سامح", "Computer Science", 3,
     dict(admission_grade=125, sem1_enrolled=6, sem1_approved=4, sem1_grade=11.5, sem2_enrolled=6,
          sem2_approved=2, sem2_grade=8.0, age_at_enrollment=22, tuition_up_to_date=True, scholarship_holder=False)),
    ("20210010", "هاجر مصطفى", "Information Technology", 4,
     dict(admission_grade=100, sem1_enrolled=5, sem1_approved=0, sem1_grade=0.0, sem2_enrolled=5,
          sem2_approved=0, sem2_grade=0.0, age_at_enrollment=30, tuition_up_to_date=False, scholarship_holder=False)),
]


def seed_demo(con, doctor_email, doctor_password, predictor=None):
    """يعمل دكتور تجريبي + الطلاب + درجاتهم، ولو الموديل متاح يحسب نتيجة لكل طالب."""
    try:
        doc = services.create_user(con, "د. حساب تجريبي", doctor_email, doctor_password, role="doctor")
    except services.Conflict:
        doc = None
    created = 0
    for code, name, dept, level, rec in DEMO_STUDENTS:
        try:
            s = services.create_student(con, dict(student_code=code, full_name=name, department=dept, level=level),
                                        created_by=doc and doc["id"])
        except services.Conflict:
            continue
        record = services.add_record(con, s["id"], rec, created_by=doc and doc["id"])
        if predictor is not None:
            result = predictor.predict(record).to_dict()
            services.save_prediction(con, result, predictor.version, student_id=s["id"],
                                     record_id=record["id"], created_by=doc and doc["id"])
        created += 1
    return created


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--admin-email")
    ap.add_argument("--admin-password")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--doctor-email", default="doctor@univ.edu")
    ap.add_argument("--doctor-password", default="Doctor12345")
    a = ap.parse_args()
    init_db()
    con = connect()
    if a.admin_email and a.admin_password:
        print("admin:", services.ensure_admin(con, a.admin_email, a.admin_password)["email"])
    if a.demo:
        try:
            from .ml.predictor import get_predictor
            predictor = get_predictor()
        except Exception as e:  # noqa: BLE001
            print("[WARN] model not available, seeding without predictions:", e)
            predictor = None
        n = seed_demo(con, a.doctor_email, a.doctor_password, predictor)
        print(f"doctor: {a.doctor_email} / {a.doctor_password}  — {n} demo students added")
    con.close()


if __name__ == "__main__":
    main()
