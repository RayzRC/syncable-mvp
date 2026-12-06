(function () {
  const rangesScript = document.getElementById("confirmedRangesData");
  const confirmedByRoom = rangesScript ? JSON.parse(rangesScript.textContent || "{}") : {};

  const grid = document.getElementById("pubCalGrid");
  const monthLabel = document.getElementById("pubMonthLabel");
  const currentMonthInput = document.getElementById("pubCurrentMonth");
  const roomSelect = document.getElementById("pubRoomSelect");
  const checkInInput = document.getElementById("pubCheckIn");
  const checkOutInput = document.getElementById("pubCheckOut");
  const rangeError = document.getElementById("pubRangeError");
  const form = document.getElementById("publicBookingForm");
  const prevBtn = document.getElementById("pubPrevMonth");
  const nextBtn = document.getElementById("pubNextMonth");

  if (!grid || !roomSelect || !checkInInput || !checkOutInput) return;

  const todayIso = grid.dataset.today;
  let visibleMonth = grid.dataset.month; // YYYY-MM
  let pickStage = "checkin";

  const MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
  ];

  function isNightBooked(roomId, isoDate) {
    const spans = confirmedByRoom[String(roomId)] || [];
    return spans.some((s) => s.check_in <= isoDate && isoDate < s.check_out);
  }

  function rangeHasConflict(roomId, ci, co) {
    const spans = confirmedByRoom[String(roomId)] || [];
    return spans.some((s) => s.check_in < co && s.check_out > ci);
  }

  function showRangeError(msg) {
    if (!rangeError) return;
    if (msg) {
      rangeError.textContent = msg;
      rangeError.hidden = false;
    } else {
      rangeError.textContent = "";
      rangeError.hidden = true;
    }
  }

  function addMonths(ym, delta) {
    const [y, m] = ym.split("-").map(Number);
    const total = y * 12 + (m - 1) + delta;
    const ny = Math.floor(total / 12);
    const nm = (total % 12) + 1;
    return `${String(ny).padStart(4, "0")}-${String(nm).padStart(2, "0")}`;
  }

  function addDaysIso(iso, days) {
    const [y, m, d] = iso.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d + days));
    return dt.toISOString().slice(0, 10);
  }

  function renderCalendar() {
    const roomId = roomSelect.value;
    const [y, m] = visibleMonth.split("-").map(Number);
    monthLabel.textContent = `${MONTH_NAMES[m - 1]} ${y}`;
    if (currentMonthInput) currentMonthInput.value = visibleMonth;

    const firstDay = new Date(Date.UTC(y, m - 1, 1));
    const daysInMonth = new Date(Date.UTC(y, m, 0)).getUTCDate();
    // Monday=0 .. Sunday=6
    const startOffset = (firstDay.getUTCDay() + 6) % 7;

    const ci = checkInInput.value;
    const co = checkOutInput.value;

    grid.innerHTML = "";
    for (let i = 0; i < startOffset; i++) {
      const empty = document.createElement("div");
      empty.className = "pub-day is-empty";
      grid.appendChild(empty);
    }

    for (let dayNum = 1; dayNum <= daysInMonth; dayNum++) {
      const iso = `${visibleMonth}-${String(dayNum).padStart(2, "0")}`;
      const isPast = iso < todayIso;
      const isBooked = isNightBooked(roomId, iso);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pub-day";

      const numSpan = document.createElement("span");
      numSpan.textContent = String(dayNum);
      btn.appendChild(numSpan);

      if (isPast) {
        btn.classList.add("is-past");
        btn.disabled = true;
      } else if (isBooked) {
        // Allow tapping a booked day ONLY as a same-day check-out when check-in is already picked
        const canBeTurnoverCheckout =
          pickStage === "checkout" &&
          ci &&
          iso > ci &&
          !rangeHasConflict(roomId, ci, iso);

        if (canBeTurnoverCheckout) {
          btn.classList.add("is-booked", "is-checkout-candidate");
          const small = document.createElement("small");
          small.textContent = "Out OK";
          btn.appendChild(small);
          btn.addEventListener("click", () => onDayTap(iso, true));
        } else {
          btn.classList.add("is-booked");
          btn.disabled = true;
          const small = document.createElement("small");
          small.textContent = "Booked";
          btn.appendChild(small);
        }
      } else {
        btn.classList.add("is-free");
        if (iso === todayIso) btn.classList.add("is-today");
        const small = document.createElement("small");
        small.textContent = "Free";
        btn.appendChild(small);
        btn.addEventListener("click", () => onDayTap(iso, false));
      }

      if (ci && iso === ci) {
        btn.classList.add("is-selected-edge");
      } else if (co && iso === co) {
        btn.classList.add("is-selected-edge");
      } else if (ci && co && iso > ci && iso < co) {
        btn.classList.add("is-selected-range");
      }

      grid.appendChild(btn);
    }
  }

  function onDayTap(iso, isBookedDay) {
    const roomId = roomSelect.value;
    showRangeError("");

    if (pickStage === "checkin" || !checkInInput.value || iso <= checkInInput.value) {
      if (isBookedDay) return;
      checkInInput.value = iso;
      checkOutInput.value = "";
      pickStage = "checkout";
      renderCalendar();
      return;
    }

    const ci = checkInInput.value;
    if (rangeHasConflict(roomId, ci, iso)) {
      showRangeError("Those dates cross an unavailable night. Please pick consecutive free dates.");
      checkInInput.value = isBookedDay ? "" : iso;
      checkOutInput.value = "";
      pickStage = isBookedDay ? "checkin" : "checkout";
      renderCalendar();
      return;
    }

    checkOutInput.value = iso;
    pickStage = "checkin";
    renderCalendar();
  }

  function syncRoomSelection(roomId) {
    roomSelect.value = String(roomId);
    document.querySelectorAll('[data-room-choice="true"]').forEach((card) => {
      card.classList.toggle("is-selected", card.dataset.roomId === String(roomId));
    });
    showRangeError("");
    if (checkInInput.value && checkOutInput.value) {
      if (rangeHasConflict(roomId, checkInInput.value, checkOutInput.value)) {
        showRangeError("Selected dates are not available in this room. Please choose free dates.");
      }
    }
    renderCalendar();
  }

  document.querySelectorAll('[data-room-choice="true"]').forEach((card) => {
    card.addEventListener("click", () => syncRoomSelection(card.dataset.roomId));
  });

  roomSelect.addEventListener("change", () => syncRoomSelection(roomSelect.value));

  [prevBtn, nextBtn].forEach((link) => {
    if (!link) return;
    link.addEventListener("click", (e) => {
      e.preventDefault();
      const delta = Number(link.dataset.monthShift || "0");
      visibleMonth = addMonths(visibleMonth, delta);
      renderCalendar();
    });
  });

  function validateManualInputs() {
    const ci = checkInInput.value;
    const co = checkOutInput.value;
    const roomId = roomSelect.value;
    showRangeError("");

    if (ci && ci < todayIso) {
      showRangeError("Check-in date cannot be in the past.");
      return false;
    }
    if (ci && co && co <= ci) {
      showRangeError("Check-out date must be after check-in date.");
      return false;
    }
    if (ci && co && rangeHasConflict(roomId, ci, co)) {
      showRangeError("Selected dates overlap an already booked stay in this room.");
      return false;
    }
    return true;
  }

  checkInInput.addEventListener("change", () => {
    if (checkInInput.value && (!checkOutInput.value || checkOutInput.value <= checkInInput.value)) {
      const nextDay = addDaysIso(checkInInput.value, 1);
      if (!rangeHasConflict(roomSelect.value, checkInInput.value, nextDay)) {
        checkOutInput.value = nextDay;
      }
    }
    validateManualInputs();
    renderCalendar();
  });

  checkOutInput.addEventListener("change", () => {
    validateManualInputs();
    renderCalendar();
  });

  if (form) {
    form.addEventListener("submit", (e) => {
      if (!validateManualInputs()) {
        e.preventDefault();
      }
    });
  }

  renderCalendar();
})();
