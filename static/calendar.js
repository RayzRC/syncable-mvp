(function () {
  const addModal = document.getElementById("addBookingModal");
  const openBtn = document.getElementById("openAddBookingBtn");
  const openMobileBtn = document.getElementById("openAddBookingMobileBtn");
  const closeBtn = document.getElementById("closeAddBookingBtn");
  const cancelBtn = document.getElementById("cancelAddBookingBtn");

  const roomSelect = document.getElementById("bookingRoomId");
  const checkInInput = document.getElementById("bookingCheckIn");
  const checkOutInput = document.getElementById("bookingCheckOut");
  const dateWarning = document.getElementById("clientDateWarning");
  const manualForm = document.getElementById("manualBookingForm");

  const detailModal = document.getElementById("bookingDetailModal");
  const closeDetailBtn = document.getElementById("closeDetailBtn");
  const closeDetailDoneBtn = document.getElementById("closeDetailDoneBtn");

  function addOneDay(isoDate) {
    const parts = isoDate.split("-").map(Number);
    if (parts.length !== 3) return isoDate;
    const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2] + 1));
    return d.toISOString().slice(0, 10);
  }

  function openAddModal(prefill) {
    if (!addModal) return;
    if (prefill) {
      if (prefill.roomId && roomSelect) {
        roomSelect.value = prefill.roomId;
      }
      if (prefill.date && checkInInput && checkOutInput) {
        checkInInput.value = prefill.date;
        checkOutInput.value = addOneDay(prefill.date);
      }
    }
    validateDates();
    addModal.hidden = false;
  }

  function closeAddModal() {
    if (addModal) addModal.hidden = true;
  }

  function validateDates() {
    if (!checkInInput || !checkOutInput || !dateWarning) return true;
    const ci = checkInInput.value;
    const co = checkOutInput.value;
    const invalid = Boolean(ci && co && co <= ci);
    dateWarning.hidden = !invalid;
    return !invalid;
  }

  if (openBtn) openBtn.addEventListener("click", () => openAddModal());
  if (openMobileBtn) openMobileBtn.addEventListener("click", () => openAddModal());
  if (closeBtn) closeBtn.addEventListener("click", closeAddModal);
  if (cancelBtn) cancelBtn.addEventListener("click", closeAddModal);

  if (addModal) {
    addModal.addEventListener("click", (e) => {
      if (e.target === addModal) closeAddModal();
    });
  }

  document.querySelectorAll('[data-add-booking="true"]').forEach((cell) => {
    cell.addEventListener("click", () => {
      openAddModal({
        roomId: cell.dataset.roomId,
        date: cell.dataset.date,
      });
    });
  });

  if (checkInInput) {
    checkInInput.addEventListener("change", () => {
      if (checkInInput.value && (!checkOutInput.value || checkOutInput.value <= checkInInput.value)) {
        checkOutInput.value = addOneDay(checkInInput.value);
      }
      validateDates();
    });
  }
  if (checkOutInput) {
    checkOutInput.addEventListener("change", validateDates);
  }
  if (manualForm) {
    manualForm.addEventListener("submit", (e) => {
      if (!validateDates()) {
        e.preventDefault();
      }
    });
  }

  function openDetailModal(btn) {
    if (!detailModal) return;
    document.getElementById("detailGuestName").textContent = btn.dataset.guestName || "";
    document.getElementById("detailSource").textContent = btn.dataset.source || "";
    document.getElementById("detailRoom").textContent = btn.dataset.roomName || "";
    const nights = btn.dataset.nights || "";
    document.getElementById("detailDates").textContent =
      `${btn.dataset.checkIn} → ${btn.dataset.checkOut} (${nights} night${nights === "1" ? "" : "s"})`;
    document.getElementById("detailPhone").textContent = btn.dataset.guestPhone || "";
    document.getElementById("detailStatus").textContent =
      `${capitalize(btn.dataset.status)} · Deposit ${capitalize(btn.dataset.deposit)}`;

    const notes = (btn.dataset.notes || "").trim();
    const notesWrap = document.getElementById("detailNotesWrap");
    if (notes) {
      document.getElementById("detailNotes").textContent = notes;
      notesWrap.hidden = false;
    } else {
      notesWrap.hidden = true;
    }

    const pendingActions = document.getElementById("detailPendingActions");
    const confirmForm = document.getElementById("detailConfirmForm");
    const declineForm = document.getElementById("detailDeclineForm");
    const bookingId = btn.dataset.bookingId;
    if (pendingActions && confirmForm && declineForm) {
      if (btn.dataset.status === "pending" && bookingId) {
        confirmForm.action = `/bookings/${bookingId}/confirm`;
        declineForm.action = `/bookings/${bookingId}/decline`;
        pendingActions.hidden = false;
      } else {
        pendingActions.hidden = true;
      }
    }

    detailModal.hidden = false;
  }

  function closeDetailModal() {
    if (detailModal) detailModal.hidden = true;
  }

  function capitalize(text) {
    if (!text) return "";
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  document.querySelectorAll('[data-booking-inspect="true"]').forEach((bar) => {
    bar.addEventListener("click", () => openDetailModal(bar));
  });

  if (closeDetailBtn) closeDetailBtn.addEventListener("click", closeDetailModal);
  if (closeDetailDoneBtn) closeDetailDoneBtn.addEventListener("click", closeDetailModal);
  if (detailModal) {
    detailModal.addEventListener("click", (e) => {
      if (e.target === detailModal) closeDetailModal();
    });
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeAddModal();
      closeDetailModal();
    }
  });
})();
