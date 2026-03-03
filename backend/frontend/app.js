const API = {
  async call(path, options = {}) {
    const url = new URL(path, window.location.origin).toString();
    const res = await fetch(url, {
      credentials: "include",
      headers: { "accept": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const ct = res.headers.get("content-type") || "";
    const body = ct.includes("application/json") ? await res.json().catch(() => ({})) : await res.text();
    if (!res.ok) {
      const detail = body?.detail || body?.message || res.statusText;
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return body;
  },
  login(username, password) {
    return this.call("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
  },
  me() { return this.call("/auth/me"); },
  listDoctors() { return this.call("/auth/doctors"); },
  createPatient(data) {
    return this.call("/patients/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  },
  searchPatients(q) { return this.call(`/patients/search?q=${encodeURIComponent(q)}`); },
  createAppointment(data) {
    return this.call("/appointments/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  },
  recordPayment(data) {
    return this.call("/payments/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  },
  dailyCollection(dateStr) { return this.call(`/payments/reports/daily?date_value=${encodeURIComponent(dateStr)}`); },
  monthlyRevenue(year, month) { return this.call(`/payments/reports/monthly?year=${year}&month=${month}`); },
  todaySchedule() { return this.call("/appointments/schedule/today"); },
  doctorsSearch(q) { return this.call(`/auth/doctors${q ? `?q=${encodeURIComponent(q)}` : ""}`); },
};

const qs = (s) => document.querySelector(s);
const qsa = (s) => Array.from(document.querySelectorAll(s));

function setUserBadge(u) {
  qs("#userBadge").textContent = u ? `${u.name} (${u.role})` : "Not signed in";
}
function showMsg(el, text, ok = false) {
  el.textContent = text;
  el.classList.remove("ok", "err");
  el.classList.add(ok ? "ok" : "err");
}

function colorForDoctor(id) {
  const hue = (Number(id) * 57) % 360;
  return `hsl(${hue},70%,60%)`;
}

function buildTimeOptions(step = 30) {
  const times = [];
  for (let h = 0; h < 24; h++) {
    for (let m = 0; m < 60; m += step) {
      const hh = String(h).padStart(2, "0");
      const mm = String(m).padStart(2, "0");
      times.push(`${hh}:${mm}:00`);
    }
  }
  return times;
}
function populateTimeSelects() {
  const startSel = qs("#a_start");
  const endSel = qs("#a_end");
  if (!startSel || !endSel) return;
  if (startSel.options.length === 0 || endSel.options.length === 0) {
    const times = buildTimeOptions(30);
    startSel.innerHTML = "";
    endSel.innerHTML = "";
    for (const t of times) {
      const o1 = document.createElement("option");
      o1.value = t;
      o1.textContent = t;
      startSel.appendChild(o1);
      const o2 = document.createElement("option");
      o2.value = t;
      o2.textContent = t;
      endSel.appendChild(o2);
    }
    startSel.value = "10:00:00";
    endSel.value = "10:30:00";
  }
  // ensure end > start
  startSel.addEventListener("change", () => {
    if (endSel.value <= startSel.value) {
      const idx = Array.from(endSel.options).findIndex((o) => o.value > startSel.value);
      if (idx >= 0) endSel.selectedIndex = idx;
    }
  });
}

async function bootstrap() {
  // Tabs
  qsa(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      qsa(".tab").forEach((b) => b.classList.remove("active"));
      qsa(".tabpane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const id = btn.getAttribute("data-tab");
      qs(`#tab${id[0].toUpperCase()}${id.slice(1)}`).classList.add("active");
      if (id === "appointments") populateTimeSelects();
    });
  });

  // Try fetch me
  try {
    const u = await API.me();
    setUserBadge(u);
    qs("#authSection").classList.add("hidden");
    qs("#consoleSection").classList.remove("hidden");
  } catch (_) {}

  // Adaptive clinic mode
  let clinicMode = "single";
  try {
    const cm = await API.call("/config/clinic-mode");
    clinicMode = cm.clinic_mode || "single";
  } catch {}
  if (clinicMode === "single") {
    // Hide doctor search on appointment form and auto-assign default
    const doctorBlock = qs("#a_doctor_search")?.parentElement;
    if (doctorBlock) doctorBlock.style.display = "none";
    try {
      const docs = await API.doctorsSearch("");
      if (docs.length) {
        const did = qs("#a_doctor_id");
        if (did) did.value = docs[0].id;
      }
    } catch {}
  }

  // Populate time dropdowns on initial load too
  populateTimeSelects();

  // Inline calendar for appointment date
  const apptCal = qs("#apptCalendar");
  const apptPrev = qs("#apptPrev");
  const apptNext = qs("#apptNext");
  const apptToday = qs("#apptToday");
  const apptMonthLabel = qs("#apptMonthLabel");
  let apptMonth = new Date();
  function fmtDate(d){
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }
  function monthRange(date){ const y=date.getFullYear(), m=date.getMonth(); const first=new Date(y,m,1); const last=new Date(y,m+1,0); return {first,last}; }
  function addDays(d,n){ const x=new Date(d); x.setDate(x.getDate()+n); return x; }
  function renderApptCalendar(){
    if(!apptCal || !apptMonthLabel) return;
    const {first,last} = monthRange(apptMonth);
    apptMonthLabel.textContent = first.toLocaleString(undefined,{month:'long', year:'numeric'});
    const startGrid = addDays(first, -((first.getDay()+6)%7));
    const grid = document.createElement("div");
    grid.className = "micro-cal";
    const headerNames = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    for(const h of headerNames){
      const hd=document.createElement("div");
      hd.className="micro-header";
      hd.textContent=h;
      grid.appendChild(hd);
    }
    const selectedValue = qs("#a_date").value;
    const today = new Date();
    const todayStr = fmtDate(today);
    for(let i=0;i<42;i++){
      const d = addDays(startGrid, i);
      const cell = document.createElement("div");
      cell.className = "micro-cell";
      const isOtherMonth = d.getMonth() !== apptMonth.getMonth();
      if (isOtherMonth) cell.classList.add("other");
      const dateStr = fmtDate(d);
      if (dateStr === todayStr) cell.classList.add("today");
      if (selectedValue && dateStr === selectedValue) cell.classList.add("selected");
      const title=document.createElement("div"); title.className="d"; title.textContent=d.getDate(); cell.appendChild(title);
      cell.onclick = ()=>{ const input=qs("#a_date"); input.value = fmtDate(d); const disp=qs("#a_date_display"); disp.value = `${String(d.getDate()).padStart(2,"0")}-${String(d.getMonth()+1).padStart(2,"0")}-${d.getFullYear()}`; renderApptCalendar(); updateSummary(); };
      grid.appendChild(cell);
    }
    apptCal.innerHTML=''; apptCal.appendChild(grid);
  }
  if (apptPrev && apptNext && apptToday) {
    apptPrev.onclick = ()=>{ apptMonth.setMonth(apptMonth.getMonth()-1); renderApptCalendar(); };
    apptNext.onclick = ()=>{ apptMonth.setMonth(apptMonth.getMonth()+1); renderApptCalendar(); };
    apptToday.onclick = ()=>{ apptMonth = new Date(); renderApptCalendar(); };
    renderApptCalendar();
  }

  // Time inputs summary
  const summary = qs("#selectedSummary");
  const startInput = qs("#a_start_time");
  const endInput = qs("#a_end_time");
  function padTimeToSeconds(v){ if(!v) return ""; return v.length===5 ? v+":00" : v; }
  function updateSummary(){
    const dateISO = qs("#a_date").value;
    const d = qs("#a_date_display").value;
    const s = startInput?.value || "";
    const e = endInput?.value || "";
    if (dateISO && s && e) summary.textContent = `Selected: ${d}, from ${s} to ${e}`;
    else summary.textContent = "";
  }
  function parseLocalDateTime(dateISO, timeHHMM){
    if (!dateISO || !timeHHMM) return null;
    const [Y,M,D] = dateISO.split("-").map(Number);
    const [h,m] = timeHHMM.split(":").map(Number);
    return new Date(Y, M-1, D, h, m, 0);
  }
  if (startInput) startInput.addEventListener("change", ()=>{
    // ensure end > start if end is set
    if (endInput && endInput.value && endInput.value <= startInput.value) {
      const [h,m] = startInput.value.split(":").map(Number);
      let mm = m + 30; let hh = h;
      if (mm >= 60) { mm -= 60; hh++; }
      endInput.value = `${String(hh).padStart(2,"0")}:${String(mm).padStart(2,"0")}`;
    }
    updateSummary();
  });
  if (endInput) endInput.addEventListener("change", updateSummary);

  // Searchable patient and doctor
  function debounce(fn, ms){ let t; return (...args)=>{ clearTimeout(t); t=setTimeout(()=>fn(...args), ms); }; }
  const pSearch = qs("#a_patient_search");
  const pList = qs("#a_patient_list");
  const dSearch = qs("#a_doctor_search");
  const dList = qs("#a_doctor_list");
  if (pSearch && pList) {
    pSearch.addEventListener("input", debounce(async ()=>{
      const q = pSearch.value.trim();
      pList.innerHTML = "";
      if (!q) return;
      try{
        const items = await API.searchPatients(q);
        for(const p of items){
          const li=document.createElement("li");
          li.textContent = `${p.id} · ${p.full_name} · ${p.phone}`;
          li.style.cursor='pointer';
          li.onclick = ()=>{ qs("#a_patient_id").value = p.id; pList.innerHTML=""; pSearch.value=`${p.full_name}`; };
          pList.appendChild(li);
        }
      }catch(e){ pList.innerHTML = `<li class="err">${e.message||"Search failed"}</li>`; }
    }, 250));
  }
  if (dSearch && dList) {
    dSearch.addEventListener("input", debounce(async ()=>{
      const q = dSearch.value.trim();
      dList.innerHTML = "";
      if (!q) return;
      try{
        const items = await API.doctorsSearch(q);
        for(const d of items){
          const li=document.createElement("li");
          li.textContent = `${d.id} · ${d.name}${d.specialization? " · "+d.specialization:""}`;
          li.style.cursor='pointer';
          li.onclick = ()=>{ qs("#a_doctor_id").value = d.id; dList.innerHTML=""; dSearch.value=`${d.name}`; };
          dList.appendChild(li);
        }
      }catch(e){ dList.innerHTML = `<li class="err">${e.message||"Search failed"}</li>`; }
    }, 250));
  }

  // Login
  qs("#loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const username = qs("#username").value.trim();
    const password = qs("#password").value;
    const msg = qs("#authMsg");
    msg.textContent = "";
    try {
      const u = await API.login(username, password);
      setUserBadge(u);
      qs("#authSection").classList.add("hidden");
      qs("#consoleSection").classList.remove("hidden");
      showMsg(msg, "Signed in", true);
    } catch (err) {
      showMsg(msg, err.message || "Login failed");
    }
  });

  // Create patient
  qs("#createPatientForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const full_name = qs("#p_full_name").value.trim();
    const phone = qs("#p_phone").value.trim();
    const msg = qs("#createPatientMsg");
    msg.textContent = "";
    try {
      const p = await API.createPatient({ full_name, phone });
      showMsg(msg, `Patient created: ${p.full_name} (${p.patient_code}) · id=${p.id}`, true);
      // Auto-fill appointment form with new patient id
      const pid = qs("#a_patient_id");
      if (pid) pid.value = p.id;
    } catch (err) {
      showMsg(msg, err.message || "Failed to create patient");
    }
  });

  // Search patients
  qs("#btnSearch").addEventListener("click", async () => {
    const q = qs("#p_query").value.trim();
    const list = qs("#patientResults");
    list.innerHTML = "";
    if (!q) return;
    try {
      const items = await API.searchPatients(q);
      if (items.length === 0) {
        list.innerHTML = "<li>No results</li>";
        return;
        }
      for (const p of items) {
        const li = document.createElement("li");
        li.textContent = `${p.id} · ${p.full_name} · ${p.phone} · ${p.patient_code}`;
        li.style.cursor = "pointer";
        li.title = "Click to use this patient id in appointment form";
        li.addEventListener("click", () => {
          const pid = qs("#a_patient_id");
          if (pid) pid.value = p.id;
        });
        list.appendChild(li);
      }
    } catch (err) {
      list.innerHTML = `<li class="err">${err.message || "Search failed"}</li>`;
    }
  });

  // Create appointment
  qs("#createApptForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const startClock = qs("#a_start_time").value;
    const endClock = qs("#a_end_time").value;
    const start_time = padTimeToSeconds(startClock);
    const end_time = padTimeToSeconds(endClock);
    const dateISO = qs("#a_date").value;
    // client-side future check using local time
    const startDT = parseLocalDateTime(dateISO, startClock);
    if (startDT && startDT <= new Date()) {
      showMsg(qs("#createApptMsg"), "Start time must be in the future");
      return;
    }
    if (!startClock || !endClock) {
      showMsg(qs("#createApptMsg"), "Select start and end time");
      return;
    }
    if (endClock <= startClock) {
      showMsg(qs("#createApptMsg"), "End time must be after start time");
      return;
    }
    const payload = {
      patient_id: Number(qs("#a_patient_id").value),
      doctor_id: Number(qs("#a_doctor_id").value),
      appointment_date: dateISO,
      start_time,
      end_time,
      notes: qs("#a_notes").value || undefined,
    };
    const msg = qs("#createApptMsg");
    msg.textContent = "";
    try {
      const a = await API.createAppointment(payload);
      showMsg(msg, `Created appointment #${a.id} (${a.start_time} - ${a.end_time})`, true);
      // refresh Today page indicators if present
      if (window.refreshTodayIndicators) {
        try { window.refreshTodayIndicators(); } catch {}
      }
    } catch (err) {
      showMsg(msg, err.message || "Failed to create appointment");
    }
  });

  // Populate time dropdowns
  // (handled by populateTimeSelects)

  // Doctors panel
  const docList = qs("#doctorResults");
  const btnLoadDoctors = qs("#btnLoadDoctors");
  if (btnLoadDoctors) {
    btnLoadDoctors.addEventListener("click", async () => {
      docList.innerHTML = "";
      try {
        const doctors = await API.listDoctors();
        if (doctors.length === 0) {
          docList.innerHTML = "<li>No doctors</li>";
          return;
        }
        for (const d of doctors) {
          const li = document.createElement("li");
          li.textContent = `${d.id} · ${d.name} · ${d.email ?? ""}`;
          li.style.cursor = "pointer";
          li.title = "Click to use this doctor id in appointment form";
          li.addEventListener("click", () => {
            const did = qs("#a_doctor_id");
            if (did) did.value = d.id;
          });
          docList.appendChild(li);
        }
      } catch (err) {
        docList.innerHTML = `<li class="err">${err.message || "Failed to load doctors"}</li>`;
      }
    });
  }

  // Doctors page cards and stats
  async function loadDoctorStatsAndList(){
    try{
      const cards = qs("#doctorCards");
      const totalEl = qs("#docTotal");
      const activeEl = qs("#docActiveToday");
      if (!cards || !totalEl || !activeEl) return;
      const docs = await API.doctorsSearch("");
      totalEl.textContent = docs.length;
      cards.innerHTML = "";
      for(const d of docs){
        const card=document.createElement("div"); card.className="doctor-card";
        const name=document.createElement("div"); name.className="name"; name.textContent=d.name;
        const sub=document.createElement("div"); sub.className="sub"; sub.textContent = `${d.specialization||''}${d.experience_years? ' · '+d.experience_years+' yrs':''}`;
        const badge=document.createElement("span"); badge.className="badge"; badge.textContent = d.active?'Active':'Inactive';
        card.appendChild(name); card.appendChild(sub); card.appendChild(badge);
        card.onclick = ()=>{ const did = qs("#a_doctor_id"); if (did) did.value = d.id; const dSearch=qs("#a_doctor_search"); if (dSearch) dSearch.value=d.name; };
        cards.appendChild(card);
      }
      // active today
      let todayISO = (function(){ const d=new Date(); const y=d.getFullYear(); const m=String(d.getMonth()+1).padStart(2,"0"); const day=String(d.getDate()).padStart(2,"0"); return `${y}-${m}-${day}`; })();
      let evs = []; try{ evs = await API.call(`/appointments/calendar?start=${todayISO}&end=${todayISO}`);}catch{}
      const set = new Set(evs.map(e=>e.doctor_id));
      activeEl.textContent = set.size;
    }catch{}
  }
  loadDoctorStatsAndList();
  const btnShowAddDoctor = qs("#btnShowAddDoctor");
  if (btnShowAddDoctor) btnShowAddDoctor.addEventListener("click", ()=>{ const form=qs("#createDoctorForm"); if(form) form.classList.toggle("hidden"); });
  const btnCreateDoctor = qs("#btnCreateDoctor");
  if (btnCreateDoctor) btnCreateDoctor.addEventListener("click", async ()=>{
    const msg = qs("#createDoctorMsg");
    msg.textContent="";
    try{
      const data = {
        name: qs("#d_name").value,
        specialization: qs("#d_spec").value,
        phone: qs("#d_phone").value,
        email: qs("#d_email").value,
        experience: Number(qs("#d_exp").value||0),
        is_active: qs("#d_active").value
      };
      await API.call('/auth/doctors',{ method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data) });
      msg.textContent="Doctor created";
      loadDoctorStatsAndList();
    }catch(e){ msg.textContent = e.message || "Failed"; }
  });

  // Payments panel
  const payForm = qs("#paymentForm");
  if (payForm) {
    payForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const msg = qs("#payMsg");
      msg.textContent = "";
      const payload = {
        appointment_id: Number(qs("#pay_appointment_id").value),
        patient_id: Number(qs("#pay_patient_id").value),
        amount: Number(qs("#pay_amount").value),
        payment_method: qs("#pay_method").value,
        payment_status: qs("#pay_status").value,
        notes: qs("#pay_notes").value || undefined,
      };
      try {
        const p = await API.recordPayment(payload);
        showMsg(msg, `Recorded payment #${p.id} · ₹${p.amount} · receipt ${p.receipt_number}`, true);
      } catch (err) {
        showMsg(msg, err.message || "Payment failed");
      }
    });
  }

  const reportsList = qs("#reportResults");
  const btnDaily = qs("#btnDaily");
  const btnMonthly = qs("#btnMonthly");
  if (btnDaily) {
    btnDaily.addEventListener("click", async () => {
      reportsList.innerHTML = "";
      const dd = qs("#daily_date").value || (function(){ const d=new Date(); const y=d.getFullYear(); const m=String(d.getMonth()+1).padStart(2,"0"); const day=String(d.getDate()).padStart(2,"0"); return `${y}-${m}-${day}`; })();
      try {
        const r = await API.dailyCollection(dd);
        reportsList.innerHTML = `<li>Daily ${r.date}: ₹${r.total_collected.toFixed(2)}</li>`;
      } catch (err) {
        reportsList.innerHTML = `<li class="err">${err.message || "Daily report failed"}</li>`;
      }
    });
  }
  if (btnMonthly) {
    btnMonthly.addEventListener("click", async () => {
      reportsList.innerHTML = "";
      const ym = qs("#rev_month").value;
      if (!ym || ym.length < 7) {
        reportsList.innerHTML = "<li class='err'>Pick a month</li>";
        return;
      }
      const y = Number(ym.slice(0, 4));
      const m = Number(ym.slice(5, 7));
      try {
        const r = await API.monthlyRevenue(y, m);
        reportsList.innerHTML = `<li>Monthly ${r.year}-${String(r.month).padStart(2,"0")}: Collected ₹${r.total_collected.toFixed(2)} | Pending ₹${r.pending_amount.toFixed(2)}</li>`;
      } catch (err) {
        reportsList.innerHTML = `<li class="err">${err.message || "Monthly report failed"}</li>`;
      }
    });
  }

  // Payments quick amounts
  qsa('[data-amt]').forEach((btn)=> {
    btn.addEventListener('click', ()=> {
      const amt = btn.getAttribute('data-amt');
      const input = qs('#pay_amount');
      if (input) input.value = amt;
    });
  });

  // Today schedule
  const btnSchedule = qs("#btnSchedule");
  const scheduleGrid = qs("#scheduleGrid");
  const monthGrid = qs("#monthGrid");
  const prevMonthBtn = qs("#prevMonth");
  const nextMonthBtn = qs("#nextMonth");
  const todayMonthBtn = qs("#todayMonth");
  const monthLabel = qs("#monthLabel");

  function fmtDate(d){ return d.toISOString().slice(0,10); }
  function monthRange(date){ const y=date.getFullYear(), m=date.getMonth(); const first=new Date(y,m,1); const last=new Date(y,m+1,0); return {first,last}; }
  function addDays(d,n){ const x=new Date(d); x.setDate(x.getDate()+n); return x; }
  let currentMonth = new Date();
  let selectedDate = new Date();

  async function renderMonthCounts(){
    if (!monthGrid || !monthLabel) return;
    const {first,last} = monthRange(currentMonth);
    monthLabel.textContent = first.toLocaleString(undefined,{month:'long', year:'numeric'});
    // Fetch events in range
    let events=[];
    try { events = await API.call(`/appointments/calendar?start=${fmtDate(first)}&end=${fmtDate(last)}`); } catch {}
    const byDay = {};
    for(const e of events){ (byDay[e.date] ||= []).push(e); }
    const startGrid = addDays(first, -((first.getDay()+6)%7)); // Monday-first grid
    const grid = document.createElement("div");
    grid.style.display='grid';
    grid.style.gridTemplateColumns='repeat(7, 1fr)';
    grid.style.gap='8px';
    const headerNames = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    for(const h of headerNames){ const hd=document.createElement("div"); hd.textContent=h; hd.style.color='var(--muted)'; hd.style.textAlign='center'; grid.appendChild(hd); }
    for(let i=0;i<42;i++){
      const d = addDays(startGrid, i);
      const cell = document.createElement("div");
      cell.style.border='1px solid var(--border)'; cell.style.borderRadius='10px'; cell.style.padding='8px'; cell.style.minHeight='70px'; cell.style.background='#0b1222';
      const isOtherMonth = d.getMonth() !== currentMonth.getMonth();
      const dateStr = fmtDate(d);
      const title=document.createElement("div"); title.textContent=d.getDate(); title.style.color = isOtherMonth ? 'var(--muted)' : 'var(--text)'; title.style.fontWeight='600'; cell.appendChild(title);
      const evs = (byDay[dateStr]||[]);
      const dots = document.createElement("div"); dots.className = "dots";
      if (evs.length === 0) { const dash=document.createElement("div"); dash.style.color='var(--muted)'; dash.textContent='—'; dots.appendChild(dash); }
      else {
        for (let k=0; k<Math.min(4, evs.length); k++) {
          const dot = document.createElement("div"); dot.className="dot";
          dot.style.background = colorForDoctor(evs[k].doctor_id || 0);
          dots.appendChild(dot);
        }
      }
      cell.appendChild(dots);
      cell.style.cursor='pointer'; cell.onclick = ()=>{ selectedDate = d; renderScheduleForDate(d, byDay[dateStr]||[]); };
      grid.appendChild(cell);
    }
    monthGrid.innerHTML=''; monthGrid.appendChild(grid);
  }

  function renderScheduleForDate(d, evs){
    if (!scheduleGrid) return;
    const items = evs.map(e=>({ patient_name: e.title.split(" (")[0], start_time: e.start_time, end_time: e.end_time }));
    const grid=document.createElement("div");
    grid.style.display='grid'; grid.style.gridTemplateColumns='120px 1fr'; grid.style.rowGap='6px';
    for(let h=8;h<=20;h++){
      const label=document.createElement("div"); label.textContent=String(h).padStart(2,"0")+":00"; label.style.color='var(--muted)';
      const slot=document.createElement("div"); slot.style.border='1px solid var(--border)'; slot.style.borderRadius='10px'; slot.style.minHeight='36px'; slot.style.background='#0b1222';
      const appts = items.filter(it=> Number(it.start_time.slice(0,2))===h);
      if(appts.length){ slot.style.background='linear-gradient(135deg, var(--accent), var(--accent-2))'; slot.style.color='#0a0f1f'; slot.style.padding='6px 8px'; slot.textContent=appts.map(it=>`${it.patient_name} (${it.start_time}-${it.end_time})`).join(" • "); }
      grid.appendChild(label); grid.appendChild(slot);
    }
    scheduleGrid.innerHTML=''; const header=document.createElement("div"); header.style.margin='8px 0'; header.textContent = `Selected: ${fmtDate(d)}`; scheduleGrid.appendChild(header); scheduleGrid.appendChild(grid);
  }

  if (prevMonthBtn && nextMonthBtn && todayMonthBtn) {
    prevMonthBtn.onclick = ()=>{ currentMonth.setMonth(currentMonth.getMonth()-1); renderMonthCounts(); };
    nextMonthBtn.onclick = ()=>{ currentMonth.setMonth(currentMonth.getMonth()+1); renderMonthCounts(); };
    todayMonthBtn.onclick = ()=>{ currentMonth = new Date(); selectedDate = new Date(); renderMonthCounts(); };
    renderMonthCounts();
  }
  // expose for external refresh after booking
  window.refreshTodayIndicators = renderMonthCounts;
  if (btnSchedule) {
    btnSchedule.addEventListener("click", async () => {
      scheduleGrid.innerHTML = "";
      try {
        const items = await API.todaySchedule();
        const grid = document.createElement("div");
        grid.style.display = "grid";
        grid.style.gridTemplateColumns = "120px 1fr";
        grid.style.rowGap = "6px";
        for (let h = 8; h <= 20; h++) {
          const label = document.createElement("div");
          label.textContent = String(h).padStart(2, "0") + ":00";
          label.style.color = "var(--muted)";
          const slot = document.createElement("div");
          slot.style.border = "1px solid var(--border)";
          slot.style.borderRadius = "10px";
          slot.style.minHeight = "36px";
          slot.style.background = "#0b1222";
          const appts = items.filter((it) => Number(it.start_time.slice(0, 2)) === h);
          if (appts.length) {
            slot.style.background = "linear-gradient(135deg, var(--accent), var(--accent-2))";
            slot.style.color = "#0a0f1f";
            slot.style.padding = "6px 8px";
            slot.textContent = appts.map((it) => `${it.patient_name} (${it.start_time}-${it.end_time})`).join(" • ");
          }
          grid.appendChild(label);
          grid.appendChild(slot);
        }
        scheduleGrid.appendChild(grid);
      } catch (err) {
        scheduleGrid.innerHTML = `<div class="err">${err.message || "Schedule load failed"}</div>`;
      }
    });
  }
}

bootstrap();
