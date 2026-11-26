(() => {
  "use strict";

  const I18N = {
    en: {
      connect: "Connect",
      disconnect: "Release",
      connected: "Connected",
      disconnected: "Disconnected",
      tab_overview: "Controls",
      tab_eq: "Equalizer",
      tab_touch: "Touch",
      tab_settings: "Device",
      battery_title: "BATTERY TELEMETRY",
      left: "Left",
      right: "Right",
      case: "Case",
      charging: "Charging",
      noise_control: "NOISE CONTROL",
      anc_on: "ANC",
      anc_off: "Off",
      anc_trans: "Transparency",
      earbud_vol_title: "EARBUDS INTERNAL VOLUME",
      earbud_vol_sub: "Controls the earbuds' built-in amplifier directly via Bluetooth SPP.",
      vol_max: "Max 100%",
      vol_max_release: "Boost 100% & Release SPP",
      vol_sync_title: "Auto Phone-Button Sync",
      vol_sync_sub: "Mirror phone volume keys to earbuds in background",
      game_mode: "Game Mode",
      game_mode_sub: "Low-latency audio sync",
      multipoint: "Dual Device (Multipoint)",
      multipoint_sub: "Stay connected to PC and phone together",
      find_buds: "Find My Earbuds",
      find_buds_sub: "Boosts volume to 100% & restores on stop (remove from ears)",
      ring: "Ring",
      stop_ring: "Stop",
      ring_l: "L",
      ring_both: "Both",
      ring_r: "R",
      connected_devices: "CONNECTED DEVICES",
      no_mp_devices: "Connect to earbuds to view linked devices.",
      eq_presets: "SOUND EFFECTS (EQ)",
      eq_reset: "Reset Flat",
      eq_apply: "Apply Custom EQ",
      touch_left: "LEFT EARBUD GESTURES",
      touch_right: "RIGHT EARBUD GESTURES",
      bt_device: "BLUETOOTH TARGET",
      scan_paired: "Scan Paired",
      select_device: "Paired Device",
      manual_mac: "Bluetooth MAC Address",
      spp_hint: "Tip: SpaceBuds Z has one SPP control channel. Click Release here before opening the phone app, or close the phone app before connecting here.",
      rename_title: "BLUETOOTH NAME",
      rename_label: "Device Name (max 31 chars)",
      save: "Save",
      hardware_info: "HARDWARE INFO",
      model: "Model",
      protocol: "Protocol",
      firmware: "Firmware",
      main_bud: "Primary Bud",
      mac_addr: "Classic MAC",
      ep_connected: "Active",
      ep_idle: "Saved",
      ep_disconnect: "Disconnect",
      ep_connect: "Connect",
      g_single: "Single Tap",
      g_double: "Double Tap",
      g_triple: "Triple Tap",
      g_long: "Long Press",
      fn_0: "None (Disabled)",
      fn_1: "Redial Last Call",
      fn_2: "Voice Assistant",
      fn_3: "Previous Track",
      fn_4: "Next Track",
      fn_5: "Volume Up",
      fn_6: "Volume Down",
      fn_7: "Play / Pause",
      fn_8: "Game Mode",
      fn_9: "Noise Control (ANC)",
    },
    ar: {
      connect: "اتصال",
      disconnect: "فصل التحكم",
      connected: "متصل",
      disconnected: "غير متصل",
      tab_overview: "التحكم",
      tab_eq: "المعادل EQ",
      tab_touch: "اللمس",
      tab_settings: "الجهاز",
      battery_title: "حالة البطارية",
      left: "اليسار",
      right: "اليمين",
      case: "العلبة",
      charging: "جاري الشحن",
      noise_control: "عزل الضوضاء",
      anc_on: "عزل ANC",
      anc_off: "إيقاف",
      anc_trans: "الشفافية",
      earbud_vol_title: "مستوى صوت السماعة الداخلي",
      earbud_vol_sub: "يتحكم مباشرة في مكبر الصوت الداخلي للسماعة عبر البلوتوث.",
      vol_max: "أقصى صوت 100%",
      vol_max_release: "رفع لـ 100% ثم فصل التحكم",
      vol_sync_title: "مزامنة أزرار صوت الموبايل",
      vol_sync_sub: "ربط أزرار الصوت تلقائياً مع صوت السماعة الداخلي في الخلفية",
      game_mode: "وضع الألعاب",
      game_mode_sub: "تقليل تأخير الصوت أثناء اللعب",
      multipoint: "ربط جهازين (Multipoint)",
      multipoint_sub: "الاتصال بالكمبيوتر والموبايل في نفس الوقت",
      find_buds: "العثور على السماعة",
      find_buds_sub: "يرفع الصوت لـ 100% ويرجّعه عند الإيقاف (انزعها من أذنك أولاً)",
      ring: "رنين",
      stop_ring: "إيقاف",
      ring_l: "يسار",
      ring_both: "الاثنين",
      ring_r: "يمين",
      connected_devices: "الأجهزة المرتبطة",
      no_mp_devices: "اتصل بالسماعة لعرض الأجهزة المرتبطة.",
      eq_presets: "تأثيرات الصوت (EQ)",
      eq_reset: "تصفير",
      eq_apply: "تطبيق التعديل",
      touch_left: "إيماءات السماعة اليسار",
      touch_right: "إيماءات السماعة اليمين",
      bt_device: "جهاز البلوتوث",
      scan_paired: "تحديث القائمة",
      select_device: "الأجهزة المقترنة",
      manual_mac: "عنوان MAC للبلوتوث",
      spp_hint: "معلومة: السماعة بتقبل تطبيق تحكم واحد فقط في نفس الوقت. اضغط (فصل التحكم) هنا قبل فتح تطبيق الموبايل، أو اقفل تطبيق الموبايل قبل الاتصال هنا.",
      rename_title: "اسم البلوتوث",
      rename_label: "اسم السماعة (بحد أقصى 31 حرف)",
      save: "حفظ",
      hardware_info: "معلومات الهاردوير",
      model: "الموديل",
      protocol: "البروتوكول",
      firmware: "السوفتوير",
      main_bud: "السماعة الأساسية",
      mac_addr: "عنوان MAC",
      ep_connected: "متصل",
      ep_idle: "محفوظ",
      ep_disconnect: "فصل",
      ep_connect: "ربط",
      g_single: "ضغطة واحدة",
      g_double: "ضغطتان",
      g_triple: "3 ضغطات",
      g_long: "ضغطة مطولة",
      fn_0: "معطل",
      fn_1: "إعادة الاتصال",
      fn_2: "المساعد الصوتي",
      fn_3: "المقطع السابق",
      fn_4: "المقطع التالي",
      fn_5: "رفع الصوت",
      fn_6: "خفض الصوت",
      fn_7: "تشغيل / إيقاف",
      fn_8: "وضع الألعاب",
      fn_9: "تبديل عزل الضوضاء",
    },
  };

  const BANDS = ["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"];
  const GESTURES = [
    ["single", "left_single", "right_single"],
    ["double", "left_double", "right_double"],
    ["triple", "left_triple", "right_triple"],
    ["long", "left_long", "right_long"],
  ];
  const KEY_FN_IDS = [0, 7, 4, 3, 5, 6, 9, 2, 8, 1];

  let lang = localStorage.getItem("spacebuds_lang") || "en";
  let currentState = null;
  let localGains = [3, 1, 0, -2, -4, -4, -2, 0, 1, 2];
  let alertTimer = null;
  let activeRingSide = null;
  let eqDragging = false;
  let eqDebounceTimer = null;
  let eqIgnoreServerUntil = 0;
  let localVolume = null;
  let volDragging = false;
  let volDebounceTimer = null;
  let volIgnoreServerUntil = 0;

  function updateVolumeUI(pct) {
    const valEl = $("vol-value");
    const fillEl = $("vol-fill");
    const thumbEl = $("vol-thumb");
    const faderEl = $("vol-fader");
    if (pct === null || pct === undefined) {
      if (valEl) valEl.textContent = "--%";
      if (fillEl) fillEl.style.width = "50%";
      if (thumbEl) thumbEl.style.left = "50%";
      document.querySelectorAll(".vol-chip").forEach((c) => c.classList.remove("active"));
      return;
    }
    const clamped = Math.max(0, Math.min(100, Math.round(pct)));
    localVolume = clamped;
    if (valEl) valEl.textContent = `${clamped}%`;
    if (fillEl) fillEl.style.width = `${clamped}%`;
    if (thumbEl) thumbEl.style.left = `${clamped}%`;
    if (faderEl) faderEl.setAttribute("aria-valuenow", String(clamped));
    document.querySelectorAll(".vol-chip").forEach((c) => {
      c.classList.toggle("active", parseInt(c.dataset.vol, 10) === clamped);
    });
  }

  function scheduleLiveVolume(pct) {
    volIgnoreServerUntil = Date.now() + 1200;
    if (volDebounceTimer) clearTimeout(volDebounceTimer);
    volDebounceTimer = setTimeout(() => {
      if (currentState && currentState.connected) {
        apiPost("/api/volume", { percent: pct }).catch(() => {});
      }
    }, 150);
  }

  function updateFindButtons() {
    document.querySelectorAll(".find-pill").forEach((btn) => {
      const isThis = activeRingSide === btn.dataset.ring;
      btn.classList.toggle("active", isThis);
      btn.setAttribute("aria-pressed", String(isThis));
    });
  }

  const $ = (id) => document.getElementById(id);

  function t(key) {
    return (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
  }

  function applyLanguage() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    $("lang-btn").textContent = lang === "ar" ? "EN" : "عربي";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key) el.textContent = t(key);
    });
    buildKeyControls();
    if (currentState) renderState(currentState);
  }

  function showAlert(msg, isSuccess = false) {
    const box = $("alert-banner");
    $("alert-text").textContent = msg;
    box.classList.toggle("success", isSuccess);
    box.hidden = false;
    if (alertTimer) clearTimeout(alertTimer);
    if (isSuccess) {
      alertTimer = setTimeout(() => { box.hidden = true; }, 3200);
    }
  }

  const IS_ANDROID = typeof window.AndroidBridge !== "undefined";
  let nativeReqSeq = 1;
  const nativePending = new Map();

  window.__nativeResolve = (reqId, data) => {
    const entry = nativePending.get(reqId);
    if (entry) {
      nativePending.delete(reqId);
      entry.resolve(data);
    }
  };

  window.__nativeEvent = (state) => {
    if (state) renderState(state);
  };

  function triggerHaptic() {
    if (IS_ANDROID && typeof window.AndroidBridge.haptic === "function") {
      try { window.AndroidBridge.haptic(); } catch (_e) {}
    }
  }

  function nativeCall(path, body = {}) {
    return new Promise((resolve, reject) => {
      const id = nativeReqSeq++;
      nativePending.set(id, { resolve, reject });
      try {
        window.AndroidBridge.call(id, path, JSON.stringify(body || {}));
      } catch (err) {
        nativePending.delete(id);
        reject(err);
      }
    });
  }

  async function apiGet(path) {
    if (IS_ANDROID) {
      return nativeCall(path, {});
    }
    const res = await fetch(path);
    return res.json();
  }

  async function apiPost(path, body = {}) {
    triggerHaptic();
    const data = IS_ANDROID
      ? await nativeCall(path, body)
      : await (await fetch(path, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        })).json();
    if (data.state) renderState(data.state);
    if (!data.ok) {
      showAlert(data.error || "Command failed");
      throw new Error(data.error || "Command failed");
    }
    return data;
  }

  function updateBattery(prefix, info) {
    const pctEl = $(`bat-${prefix}-pct`);
    const barEl = $(`bat-${prefix}-bar`);
    const chgEl = $(`bat-${prefix}-chg`);
    if (!info || info.percent === null || info.percent === undefined) {
      pctEl.textContent = "--%";
      barEl.style.width = "0%";
      barEl.classList.remove("low");
      chgEl.hidden = true;
      return;
    }
    pctEl.textContent = `${info.percent}%`;
    barEl.style.width = `${Math.max(4, Math.min(100, info.percent))}%`;
    barEl.classList.toggle("low", info.percent <= 20 && !info.charging);
    chgEl.hidden = !info.charging;
  }

  function drawEqCurve(gains) {
    const W = 400, H = 104, padX = 14, padY = 12;
    const step = (W - padX * 2) / (gains.length - 1);
    const pts = gains.map((g, idx) => {
      const x = padX + idx * step;
      const norm = (12 - Math.max(-12, Math.min(12, g))) / 24;
      const y = padY + norm * (H - padY * 2);
      return [x, y];
    });
    let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const [x0, y0] = pts[i];
      const [x1, y1] = pts[i + 1];
      const cx = ((x0 + x1) / 2).toFixed(1);
      d += ` C ${cx} ${y0.toFixed(1)}, ${cx} ${y1.toFixed(1)}, ${x1.toFixed(1)} ${y1.toFixed(1)}`;
    }
    $("eq-line").setAttribute("d", d);
    const area = `${d} L ${pts[pts.length - 1][0].toFixed(1)} ${H} L ${pts[0][0].toFixed(1)} ${H} Z`;
    $("eq-area").setAttribute("d", area);
  }

  function scheduleLiveCustomEq() {
    eqIgnoreServerUntil = Date.now() + 1400;
    if (eqDebounceTimer) clearTimeout(eqDebounceTimer);
    eqDebounceTimer = setTimeout(() => {
      if (currentState && currentState.connected) {
        apiPost("/api/eq", { preset: "custom", gains: localGains }).catch(() => {});
      }
    }, 240);
  }

  function updateSingleFaderUI(idx, val) {
    const clamped = Math.max(-12, Math.min(12, Math.round(val)));
    localGains[idx] = clamped;
    const db = $(`eq-db-${idx}`);
    const thumb = $(`eq-thumb-${idx}`);
    const fill = $(`eq-fill-${idx}`);
    const fader = $(`eq-fader-${idx}`);
    if (db) db.textContent = clamped > 0 ? `+${clamped}` : String(clamped);
    // Map +12 -> 8%, 0 -> 50%, -12 -> 92%
    const pct = 50 - (clamped / 12) * 42;
    if (thumb) thumb.style.top = `${pct}%`;
    if (fill) {
      if (clamped >= 0) {
        fill.style.top = `${pct}%`;
        fill.style.height = `${50 - pct}%`;
      } else {
        fill.style.top = "50%";
        fill.style.height = `${pct - 50}%`;
      }
    }
    if (fader) fader.setAttribute("aria-valuenow", String(clamped));
  }

  function buildEqSliders() {
    const container = $("eq-sliders");
    container.innerHTML = "";
    BANDS.forEach((label, idx) => {
      const col = document.createElement("div");
      col.className = "eq-col";

      const db = document.createElement("div");
      db.className = "eq-db";
      db.id = `eq-db-${idx}`;
      db.textContent = "0";

      const fader = document.createElement("div");
      fader.className = "eq-fader";
      fader.id = `eq-fader-${idx}`;
      fader.setAttribute("role", "slider");
      fader.setAttribute("tabindex", "0");
      fader.setAttribute("aria-label", `${label} Hz gain`);
      fader.setAttribute("aria-valuemin", "-12");
      fader.setAttribute("aria-valuemax", "12");
      fader.setAttribute("aria-valuenow", String(localGains[idx] || 0));

      const track = document.createElement("div");
      track.className = "eq-track";
      const zero = document.createElement("div");
      zero.className = "eq-zero";
      const fill = document.createElement("div");
      fill.className = "eq-fill";
      fill.id = `eq-fill-${idx}`;
      const thumb = document.createElement("div");
      thumb.className = "eq-thumb";
      thumb.id = `eq-thumb-${idx}`;

      fader.append(track, zero, fill, thumb);

      const applyFromClientY = (clientY) => {
        const rect = fader.getBoundingClientRect();
        const pad = 10;
        const rel = Math.max(0, Math.min(1, (clientY - rect.top - pad) / (rect.height - pad * 2)));
        const val = Math.round(12 - rel * 24);
        if (val !== localGains[idx]) {
          updateSingleFaderUI(idx, val);
          drawEqCurve(localGains);
          document.querySelectorAll(".preset-chip").forEach((c) => c.classList.remove("active"));
          $("eq-active-badge").textContent = "Custom";
          scheduleLiveCustomEq();
        }
      };

      fader.addEventListener("pointerdown", (e) => {
        if (!currentState || !currentState.connected) return;
        e.preventDefault();
        eqDragging = true;
        col.classList.add("active");
        fader.setPointerCapture(e.pointerId);
        applyFromClientY(e.clientY);
      });

      fader.addEventListener("pointermove", (e) => {
        if (!eqDragging || !fader.hasPointerCapture(e.pointerId)) return;
        applyFromClientY(e.clientY);
      });

      const endDrag = (e) => {
        if (fader.hasPointerCapture(e.pointerId)) {
          fader.releasePointerCapture(e.pointerId);
        }
        eqDragging = false;
        col.classList.remove("active");
      };
      fader.addEventListener("pointerup", endDrag);
      fader.addEventListener("pointercancel", endDrag);

      fader.addEventListener("wheel", (e) => {
        if (!currentState || !currentState.connected) return;
        e.preventDefault();
        const delta = e.deltaY < 0 ? 1 : -1;
        updateSingleFaderUI(idx, localGains[idx] + delta);
        drawEqCurve(localGains);
        document.querySelectorAll(".preset-chip").forEach((c) => c.classList.remove("active"));
        $("eq-active-badge").textContent = "Custom";
        scheduleLiveCustomEq();
      }, { passive: false });

      fader.addEventListener("keydown", (e) => {
        if (!currentState || !currentState.connected) return;
        let next = null;
        if (e.key === "ArrowUp" || e.key === "ArrowRight") next = localGains[idx] + 1;
        else if (e.key === "ArrowDown" || e.key === "ArrowLeft") next = localGains[idx] - 1;
        else if (e.key === "Home") next = 0;
        if (next !== null) {
          e.preventDefault();
          updateSingleFaderUI(idx, next);
          drawEqCurve(localGains);
          document.querySelectorAll(".preset-chip").forEach((c) => c.classList.remove("active"));
          $("eq-active-badge").textContent = "Custom";
          scheduleLiveCustomEq();
        }
      });

      const freq = document.createElement("div");
      freq.className = "eq-freq";
      freq.textContent = label;

      col.append(db, fader, freq);
      container.appendChild(col);
    });
    syncEqSliders(localGains);
  }

  function syncEqSliders(gains) {
    localGains = gains.slice(0, 10);
    localGains.forEach((val, idx) => updateSingleFaderUI(idx, val));
    drawEqCurve(localGains);
  }

  function buildKeyControls() {
    const buildSide = (containerId, sideIdx) => {
      const el = $(containerId);
      el.innerHTML = "";
      GESTURES.forEach(([shortKey, leftKey, rightKey]) => {
        const gestureKey = sideIdx === 0 ? leftKey : rightKey;
        const row = document.createElement("div");
        row.className = "key-row";

        const label = document.createElement("label");
        label.className = "key-label";
        label.htmlFor = `sel-${gestureKey}`;
        label.textContent = t(`g_${shortKey}`);

        const sel = document.createElement("select");
        sel.className = "key-select";
        sel.id = `sel-${gestureKey}`;
        KEY_FN_IDS.forEach((fid) => {
          const opt = document.createElement("option");
          opt.value = String(fid);
          opt.textContent = t(`fn_${fid}`);
          sel.appendChild(opt);
        });
        sel.addEventListener("change", async () => {
          sel.disabled = true;
          try {
            await apiPost("/api/key", { gesture: gestureKey, function_id: parseInt(sel.value, 10) });
            showAlert(lang === "ar" ? "تم حفظ تخصيص اللمس" : "Touch control updated", true);
          } finally {
            sel.disabled = false;
          }
        });

        row.append(label, sel);
        el.appendChild(row);
      });
    };
    buildSide("keys-left", 0);
    buildSide("keys-right", 1);
  }

  function renderMultipointList(devices) {
    const list = $("mp-list");
    $("mp-count").textContent = String((devices || []).length);
    if (!devices || devices.length === 0) {
      list.innerHTML = `<div class="empty-note">${t("no_mp_devices")}</div>`;
      return;
    }
    list.innerHTML = "";
    devices.forEach((dev) => {
      const item = document.createElement("div");
      item.className = "mp-item";

      const meta = document.createElement("div");
      meta.className = "mp-meta";
      const name = document.createElement("div");
      name.className = "mp-name";
      name.textContent = dev.name || dev.mac;
      const mac = document.createElement("div");
      mac.className = "mp-mac";
      mac.textContent = dev.mac;
      meta.append(name, mac);

      const actions = document.createElement("div");
      actions.className = "mp-actions";

      const badge = document.createElement("span");
      badge.className = `mp-status ${dev.connected ? "" : "idle"}`;
      badge.textContent = dev.connected ? t("ep_connected") : t("ep_idle");

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mini-btn";
      btn.textContent = dev.connected ? t("ep_disconnect") : t("ep_connect");
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        try {
          await apiPost("/api/multipoint/action", {
            action: dev.connected ? "disconnect" : "connect",
            mac: dev.mac,
          });
        } finally {
          btn.disabled = false;
        }
      });

      actions.append(badge, btn);
      item.append(meta, actions);
      list.appendChild(item);
    });
  }

  function renderState(s) {
    currentState = s;
    $("device-title").textContent = s.name || "oraimo SpaceBuds Z";
    $("conn-dot").className = `status-dot ${s.connected ? "online" : "offline"}`;
    $("conn-label").textContent = s.connected ? t("connected") : t("disconnected");

    const connBtn = $("conn-btn");
    connBtn.textContent = s.connected ? t("disconnect") : t("connect");
    connBtn.classList.toggle("danger", s.connected);

    const fw = $("fw-badge");
    if (s.firmware) {
      fw.textContent = s.firmware;
      fw.hidden = false;
    } else {
      fw.hidden = true;
    }

    $("tws-pill").textContent = s.tws_connected ? "TWS OK" : "SINGLE";
    if (s.battery) {
      updateBattery("left", s.battery.left);
      updateBattery("right", s.battery.right);
      updateBattery("case", s.battery.case);
    }

    // ANC
    const ancMap = { anc: t("anc_on"), off: t("anc_off"), transparency: t("anc_trans") };
    $("anc-active-label").textContent = ancMap[s.anc_mode] || t("anc_off");
    document.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.anc === s.anc_mode);
      btn.disabled = !s.connected;
    });

    // Toggles
    $("toggle-game").checked = !!s.game_mode;
    $("toggle-game").disabled = !s.connected;
    $("toggle-multipoint").checked = !!s.multipoint_enabled;
    $("toggle-multipoint").disabled = !s.connected;

    // Earbuds internal volume
    if (!volDragging && Date.now() >= volIgnoreServerUntil) {
      updateVolumeUI(s.earbud_volume);
    }
    $("vol-fader").classList.toggle("disabled", !s.connected);
    document.querySelectorAll(".vol-chip").forEach((c) => { c.disabled = !s.connected; });
    const syncEl = $("toggle-vol-sync");
    if (syncEl) {
      syncEl.checked = !!s.volume_sync_enabled;
    }

    activeRingSide = s.find_active ? (s.find_side || "both") : null;
    updateFindButtons();

    renderMultipointList(s.multipoint_devices);

    // EQ
    if (s.eq) {
      const preset = s.eq.preset || "custom";
      const editing = eqDragging || Date.now() < eqIgnoreServerUntil;
      if (!editing) {
        $("eq-active-badge").textContent = preset === "havybass" ? "HavyBass" : preset.charAt(0).toUpperCase() + preset.slice(1);
        document.querySelectorAll(".preset-chip").forEach((chip) => {
          chip.classList.toggle("active", chip.dataset.preset === preset);
          chip.disabled = !s.connected;
        });
        if (Array.isArray(s.eq.gains) && s.eq.gains.length === 10) {
          syncEqSliders(s.eq.gains);
        }
      } else {
        document.querySelectorAll(".preset-chip").forEach((chip) => { chip.disabled = !s.connected; });
      }
      document.querySelectorAll(".eq-fader").forEach((f) => f.classList.toggle("disabled", !s.connected));
      $("eq-apply-btn").disabled = !s.connected;
      $("eq-reset-btn").disabled = !s.connected;
    }

    // Keys
    if (s.keys) {
      Object.entries(s.keys).forEach(([k, val]) => {
        const sel = $(`sel-${k}`);
        if (sel) {
          sel.value = String(val);
          sel.disabled = !s.connected;
        }
      });
    }

    // Device info
    $("info-fw").textContent = s.firmware || "--";
    $("info-main").textContent = s.main_side ? s.main_side.toUpperCase() : "--";
    $("info-mac").textContent = s.mac || "--";
    if (!$("mac-input").matches(":focus") && s.mac) {
      $("mac-input").value = s.mac;
    }
    if (!$("rename-input").matches(":focus") && s.name) {
      $("rename-input").value = s.name;
    }
    $("rename-btn").disabled = !s.connected;
  }

  async function loadPairedDevices() {
    try {
      const data = await apiGet("/api/devices");
      const sel = $("mac-select");
      sel.innerHTML = "";
      (data.devices || []).forEach((d) => {
        const opt = document.createElement("option");
        opt.value = d.mac;
        opt.textContent = `${d.name} (${d.mac})${d.connected ? " •" : ""}`;
        sel.appendChild(opt);
      });
      if (currentState && currentState.mac) {
        sel.value = currentState.mac;
      }
    } catch (_e) {}
  }

  function bindEvents() {
    // Tabs
    document.querySelectorAll(".tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.tab;
        document.querySelectorAll(".tab").forEach((el) => {
          const active = el === tab;
          el.classList.toggle("active", active);
          el.setAttribute("aria-selected", String(active));
        });
        document.querySelectorAll(".tab-panel").forEach((panel) => {
          const active = panel.id === `panel-${target}`;
          panel.classList.toggle("active", active);
          panel.hidden = !active;
        });
      });
    });

    $("alert-close").addEventListener("click", () => { $("alert-banner").hidden = true; });

    $("lang-btn").addEventListener("click", () => {
      lang = lang === "en" ? "ar" : "en";
      localStorage.setItem("spacebuds_lang", lang);
      applyLanguage();
    });

    $("conn-btn").addEventListener("click", async () => {
      const btn = $("conn-btn");
      btn.disabled = true;
      try {
        if (currentState && currentState.connected) {
          await apiPost("/api/disconnect");
          showAlert(lang === "ar" ? "تم فصل قناة التحكم — تقدر تفتح تطبيق الموبايل دلوقتي" : "Control channel released", true);
        } else {
          await apiPost("/api/connect", { mac: $("mac-input").value.trim() || undefined });
          $("alert-banner").hidden = true;
        }
      } finally {
        btn.disabled = false;
      }
    });

    $("refresh-btn").addEventListener("click", async () => {
      if (!currentState || !currentState.connected) {
        await apiPost("/api/connect", { mac: $("mac-input").value.trim() || undefined });
      } else {
        await apiPost("/api/refresh");
      }
    });

    document.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => apiPost("/api/anc", { mode: btn.dataset.anc }));
    });

    // Earbuds internal hardware volume slider & quick presets
    const volFader = $("vol-fader");
    const applyVolFromClientX = (clientX) => {
      const rect = volFader.getBoundingClientRect();
      const rel = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
      const val = Math.round(rel * 100);
      if (val !== localVolume) {
        updateVolumeUI(val);
        scheduleLiveVolume(val);
      }
    };
    volFader.addEventListener("pointerdown", (e) => {
      if (!currentState || !currentState.connected) return;
      e.preventDefault();
      volDragging = true;
      volFader.classList.add("dragging");
      volFader.setPointerCapture(e.pointerId);
      applyVolFromClientX(e.clientX);
    });
    volFader.addEventListener("pointermove", (e) => {
      if (!volDragging || !volFader.hasPointerCapture(e.pointerId)) return;
      applyVolFromClientX(e.clientX);
    });
    const endVolDrag = (e) => {
      if (volFader.hasPointerCapture(e.pointerId)) {
        volFader.releasePointerCapture(e.pointerId);
      }
      volDragging = false;
      volFader.classList.remove("dragging");
    };
    volFader.addEventListener("pointerup", endVolDrag);
    volFader.addEventListener("pointercancel", endVolDrag);
    volFader.addEventListener("wheel", (e) => {
      if (!currentState || !currentState.connected) return;
      e.preventDefault();
      const base = localVolume === null ? 50 : localVolume;
      const next = Math.max(0, Math.min(100, base + (e.deltaY < 0 ? 5 : -5)));
      updateVolumeUI(next);
      scheduleLiveVolume(next);
    }, { passive: false });
    volFader.addEventListener("keydown", (e) => {
      if (!currentState || !currentState.connected) return;
      const base = localVolume === null ? 50 : localVolume;
      let next = null;
      if (e.key === "ArrowRight" || e.key === "ArrowUp") next = Math.min(100, base + 5);
      else if (e.key === "ArrowLeft" || e.key === "ArrowDown") next = Math.max(0, base - 5);
      else if (e.key === "Home") next = 0;
      else if (e.key === "End") next = 100;
      if (next !== null) {
        e.preventDefault();
        updateVolumeUI(next);
        scheduleLiveVolume(next);
      }
    });
    document.querySelectorAll(".vol-chip").forEach((chip) => {
      chip.addEventListener("click", async () => {
        const pct = parseInt(chip.dataset.vol, 10);
        volIgnoreServerUntil = 0;
        if (volDebounceTimer) clearTimeout(volDebounceTimer);
        updateVolumeUI(pct);
        await apiPost("/api/volume", { percent: pct });
        showAlert(
          lang === "ar" ? `تم ضبط صوت السماعة الداخلي على ${pct}%` : `Earbuds internal volume set to ${pct}%`,
          true
        );
      });
    });

    const maxRelBtn = $("vol-max-release-btn");
    if (maxRelBtn) {
      maxRelBtn.addEventListener("click", async () => {
        maxRelBtn.disabled = true;
        try {
          await apiPost("/api/volume-max-release", {});
          showAlert(
            lang === "ar"
              ? "تم رفع صوت السماعة لـ 100% وفصل قناة التحكم — تقدر تفتح تطبيق oraimo sound عادي"
              : "Earbuds boosted to 100% & SPP released",
            true
          );
        } finally {
          maxRelBtn.disabled = false;
        }
      });
    }

    const syncToggle = $("toggle-vol-sync");
    if (syncToggle) {
      syncToggle.addEventListener("change", (e) => {
        apiPost("/api/volume-sync", { enabled: e.target.checked }).then(() => {
          showAlert(
            e.target.checked
              ? (lang === "ar" ? "تم تفعيل مزامنة أزرار الصوت تلقائياً" : "Auto Phone-Button Volume Sync active")
              : (lang === "ar" ? "تم إيقاف مزامنة أزرار الصوت" : "Auto Volume Sync stopped"),
            true
          );
        }).catch(() => {
          e.target.checked = !e.target.checked;
        });
      });
    }

    $("toggle-game").addEventListener("change", (e) => {
      apiPost("/api/game-mode", { enabled: e.target.checked }).catch(() => {
        e.target.checked = !e.target.checked;
      });
    });

    $("toggle-multipoint").addEventListener("change", (e) => {
      apiPost("/api/multipoint", { enabled: e.target.checked }).catch(() => {
        e.target.checked = !e.target.checked;
      });
    });

    // Stereo locating chime played via Python backend (PipeWire pw-play / Windows winsound)
    document.querySelectorAll(".find-pill").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const side = btn.dataset.ring;
        const nextSide = activeRingSide === side ? "off" : side;
        await apiPost("/api/find", { side: nextSide });
      });
    });

    document.querySelectorAll(".preset-chip").forEach((chip) => {
      chip.addEventListener("click", async () => {
        eqIgnoreServerUntil = 0;
        if (eqDebounceTimer) clearTimeout(eqDebounceTimer);
        await apiPost("/api/eq", { preset: chip.dataset.preset });
        showAlert(lang === "ar" ? "تم تطبيق وضع الصوت" : "EQ preset applied", true);
      });
    });

    $("eq-reset-btn").addEventListener("click", async () => {
      eqIgnoreServerUntil = 0;
      if (eqDebounceTimer) clearTimeout(eqDebounceTimer);
      await apiPost("/api/eq", { preset: "flat" });
    });

    $("eq-apply-btn").addEventListener("click", async () => {
      eqIgnoreServerUntil = 0;
      if (eqDebounceTimer) clearTimeout(eqDebounceTimer);
      await apiPost("/api/eq", { preset: "custom", gains: localGains });
      showAlert(lang === "ar" ? "تم حفظ الـ EQ المخصص على السماعة" : "Custom EQ applied", true);
    });

    $("scan-devices-btn").addEventListener("click", loadPairedDevices);

    $("mac-select").addEventListener("change", (e) => {
      if (e.target.value) $("mac-input").value = e.target.value;
    });

    $("save-connect-btn").addEventListener("click", async () => {
      const mac = $("mac-input").value.trim();
      await apiPost("/api/connect", { mac });
      showAlert(lang === "ar" ? "تم الاتصال بنجاح" : "Connected", true);
    });

    $("rename-btn").addEventListener("click", async () => {
      const name = $("rename-input").value.trim();
      if (!name) return;
      await apiPost("/api/rename", { name });
      showAlert(lang === "ar" ? "تم تغيير اسم السماعة" : "Bluetooth name updated", true);
    });
  }

  function startEventStream() {
    if (IS_ANDROID) return;
    const es = new EventSource("/api/events");
    es.onmessage = (ev) => {
      try {
        renderState(JSON.parse(ev.data));
      } catch (_e) {}
    };
  }

  if (IS_ANDROID) {
    document.body.classList.add("android-app");
    document.querySelectorAll("[data-android-only]").forEach((el) => { el.hidden = false; });
  }

  buildEqSliders();
  applyLanguage();
  bindEvents();
  apiGet("/api/state")
    .then((d) => { if (d && d.state) renderState(d.state); })
    .then(loadPairedDevices)
    .then(startEventStream);
})();
