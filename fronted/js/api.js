// =====================================================
// ربط الواجهات بالسيرفر (Back-End Integration) — عبد الرحمن
// كل الصفحات بتستخدم الملف ده عشان تكلم الـ API
// =====================================================

// عنوان السيرفر:
// - الطبيعي: نفس الدومين/البورت اللي الصفحة جاية منه (uvicorn أو Vercel بيعرضوا الصفحات بنفسهم).
// - لو الصفحة متفتحة كملف مباشر أو من VS Code Live Server (بورت 5500/5501) بنكلم السيرفر المحلي على 8000.
// - وتقدر تغيّره يدويًا:  localStorage.setItem("ssp_api_base", "http://127.0.0.1:9000")
const API_BASE = (() => {
  try {
    const custom = localStorage.getItem("ssp_api_base");
    if (custom) return custom.replace(/\/$/, "");
  } catch (e) { /* storage مش متاح */ }
  if (location.protocol === "file:" || ["5500", "5501"].includes(location.port)) return "http://127.0.0.1:8000";
  return "";
})();

const Auth = {
  get token() {
    try { return localStorage.getItem("ssp_token"); } catch (e) { return null; }
  },
  get user() {
    try { return JSON.parse(localStorage.getItem("ssp_user") || "null"); } catch (e) { return null; }
  },
  save(token, user) {
    try {
      localStorage.setItem("ssp_token", token);
      localStorage.setItem("ssp_user", JSON.stringify(user));
    } catch (e) { /* storage مش متاح */ }
  },
  clear() {
    try { localStorage.removeItem("ssp_token"); localStorage.removeItem("ssp_user"); } catch (e) {}
  },
  requireLogin() {
    if (!this.token) window.location.href = "login.html";
  },
};

// رسالة الخطأ اللي جاية من FastAPI ممكن تكون نص أو List (Validation errors)
function apiErrorMessage(data, status) {
  if (data && typeof data.detail === "string") return data.detail;
  if (data && Array.isArray(data.detail)) return data.detail.map(d => d.msg).join(" | ");
  return "حصل خطأ في الاتصال بالسيرفر (" + status + ")";
}

async function apiRequest(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (Auth.token) headers["Authorization"] = "Bearer " + Auth.token;

  let res;
  try {
    res = await fetch(API_BASE + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch (e) {
    throw new Error("السيرفر مش شغال أو مش متاح. اتأكد إنك مشغل uvicorn.");
  }

  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (res.status === 401 && path !== "/api/auth/login") {
    Auth.clear();
    window.location.href = "login.html";
  }
  if (!res.ok) throw new Error(apiErrorMessage(data, res.status));
  return data;
}

const API = {
  login: (email, password) => apiRequest("/api/auth/login", { method: "POST", body: { email, password } }),
  register: (full_name, email, password) => apiRequest("/api/auth/register", { method: "POST", body: { full_name, email, password } }),
  me: () => apiRequest("/api/auth/me"),
  predict: (record) => apiRequest("/api/predict", { method: "POST", body: record }),
  students: (params = "") => apiRequest("/api/students" + params),
  createStudent: (s) => apiRequest("/api/students", { method: "POST", body: s }),
  addRecord: (id, record) => apiRequest(`/api/students/${id}/records`, { method: "POST", body: record }),
  predictStudent: (id, record) => apiRequest(`/api/students/${id}/predict`, { method: "POST", body: record }),
  studentPredictions: (id) => apiRequest(`/api/students/${id}/predictions`),
  stats: () => apiRequest("/api/dashboard/stats"),
};

// =====================================================
// أدوات مشتركة للصفحات (Navbar + عرض النتايج + فورم الدرجات)
// =====================================================
const RISK = {
  High:   { ar: "خطر مرتفع", badge: "bg-danger",  box: "status-risk" },
  Medium: { ar: "خطر متوسط", badge: "bg-warning text-dark", box: "status-medium" },
  Low:    { ar: "خطر منخفض", badge: "bg-success", box: "status-safe" },
};

function escapeHtml(t) {
  const d = document.createElement("div");
  d.textContent = t == null ? "" : String(t);
  return d.innerHTML;
}

function riskBadge(level, prob) {
  if (!level) return '<span class="badge bg-secondary">لم يُقيَّم بعد</span>';
  const pct = prob != null ? " " + Math.round(prob * 1000) / 10 + "%" : "";
  return '<span class="badge ' + RISK[level].badge + '">' + RISK[level].ar + pct + "</span>";
}

// Navbar: اسم المستخدم + إخفاء روابط الدكاترة عن الطالب + تسجيل الخروج
function setupNav() {
  Auth.requireLogin();
  const user = Auth.user;
  const nameEl = document.getElementById("userName");
  if (user && nameEl) nameEl.textContent = user.full_name;
  const isStaff = user && (user.role === "doctor" || user.role === "admin");
  document.querySelectorAll("[data-staff-only]").forEach(el => { el.classList.toggle("d-none", !isStaff); });
  const out = document.getElementById("logoutBtn");
  if (out) out.addEventListener("click", () => Auth.clear());
  return user;
}

// HTML نتيجة الموديل (بيستخدمه الـ Dashboard وصفحة الطلاب)
function resultHtml(r) {
  const reasons = (r.reasons || []).map(x => "<li>" + escapeHtml(x) + "</li>").join("");
  return '<div class="fs-6">نسبة خطر التعثر</div>' +
    '<div class="display-5 fw-bold my-2">' + r.risk_percent + "%</div>" +
    '<div class="fs-5 fw-semibold">' + escapeHtml(r.risk_level_ar) + "</div>" +
    '<div class="small mt-2">توقع الموديل: ' + escapeHtml(r.predicted_class_ar) + "</div>" +
    (reasons ? '<ul class="result-reasons">' + reasons + "</ul>" : "") +
    '<div class="small mt-3 opacity-75">النتيجة تقدير من موديل تعلم آلة وليست حكمًا نهائيًا.</div>';
}

// فورم الدرجات (نفس مدخلات الموديل) — prefix عشان نقدر نستخدمه أكتر من مرة في نفس الصفحة
function recordFormHtml(prefix) {
  const num = (id, label, min, max, step, col, ph) =>
    '<div class="col-md-' + col + '"><label class="form-label small fw-semibold" for="' + prefix + id + '">' + label +
    '</label><input type="number" class="form-control custom-input" id="' + prefix + id + '" min="' + min +
    '" max="' + max + '"' + (step ? ' step="' + step + '"' : "") + ' placeholder="' + ph + '" required></div>';
  const yn = (id, label) =>
    '<div class="col-md-6"><label class="form-label small fw-semibold" for="' + prefix + id + '">' + label +
    '</label><select class="form-select custom-input" id="' + prefix + id + '"><option value="1">نعم</option><option value="0">لا</option></select></div>';
  return '<div class="row g-2">' +
    num("admission_grade", "درجة القبول (من 200)", 0, 200, "0.1", 6, "130") +
    num("age_at_enrollment", "السن عند الالتحاق", 15, 80, "", 6, "19") +
    '<div class="col-12 small fw-semibold text-sub mt-2">الترم الأول</div>' +
    num("sem1_enrolled", "المواد المسجلة", 0, 30, "", 4, "6") +
    num("sem1_approved", "المواد اللي نجح فيها", 0, 30, "", 4, "5") +
    num("sem1_grade", "المتوسط (من 20)", 0, 20, "0.1", 4, "12.5") +
    '<div class="col-12 small fw-semibold text-sub mt-2">الترم الثاني</div>' +
    num("sem2_enrolled", "المواد المسجلة", 0, 30, "", 4, "6") +
    num("sem2_approved", "المواد اللي نجح فيها", 0, 30, "", 4, "4") +
    num("sem2_grade", "المتوسط (من 20)", 0, 20, "0.1", 4, "11.8") +
    yn("tuition_up_to_date", "المصروفات مسددة؟") + yn("scholarship_holder", "حاصل على منحة؟") +
    "</div>";
}

// يقرا الفورم ويرجع الدرجات أو يرمي Error برسالة واضحة
function readRecord(prefix, container) {
  const root = container || document;
  const inputs = root.querySelectorAll("input[id^='" + prefix + "']");
  for (const el of inputs) {
    if (!el.checkValidity()) { el.reportValidity(); throw new Error("راجع الحقول: فيه قيمة ناقصة أو برا المدى المسموح."); }
  }
  const v = (id) => document.getElementById(prefix + id).value;
  const rec = {
    admission_grade: parseFloat(v("admission_grade")),
    age_at_enrollment: parseInt(v("age_at_enrollment")),
    sem1_enrolled: parseInt(v("sem1_enrolled")),
    sem1_approved: parseInt(v("sem1_approved")),
    sem1_grade: parseFloat(v("sem1_grade")),
    sem2_enrolled: parseInt(v("sem2_enrolled")),
    sem2_approved: parseInt(v("sem2_approved")),
    sem2_grade: parseFloat(v("sem2_grade")),
    tuition_up_to_date: v("tuition_up_to_date") === "1",
    scholarship_holder: v("scholarship_holder") === "1",
  };
  if (rec.sem1_approved > rec.sem1_enrolled || rec.sem2_approved > rec.sem2_enrolled) {
    throw new Error("عدد المواد اللي نجح فيها مينفعش يكون أكبر من المواد المسجلة.");
  }
  return rec;
}

const API_EXTRA = {
  updateStudent: (id, s) => apiRequest(`/api/students/${id}`, { method: "PUT", body: s }),
  deleteStudent: (id) => apiRequest(`/api/students/${id}`, { method: "DELETE" }),
  records: (id) => apiRequest(`/api/students/${id}/records`),
  myProfile: () => apiRequest("/api/students/me"),
};
Object.assign(API, API_EXTRA);
