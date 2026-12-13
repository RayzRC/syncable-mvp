"""English and Bahasa Melayu translations for SyncAble guest-facing pages."""

from __future__ import annotations

SUPPORTED_LANGS = ("en", "bm")

MONTH_NAMES = {
    "en": [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
    "bm": [
        "Januari", "Februari", "Mac", "April", "Mei", "Jun",
        "Julai", "Ogos", "September", "Oktober", "November", "Disember",
    ],
}

WEEKDAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "bm": ["Isn", "Sel", "Rab", "Kha", "Jum", "Sab", "Ahd"],
}

UNIT_TYPE_LABELS = {
    "en": {
        "Whole house": "Whole house",
        "Room": "Room",
        "Chalet": "Chalet",
    },
    "bm": {
        "Whole house": "Rumah sebuah",
        "Room": "Bilik",
        "Chalet": "Chalet",
    },
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "guest_booking": "Guest Booking",
        "booking_status_title": "Booking Status",
        "free_dates_pill": "Free Dates",
        "hero_tagline": "Check free dates and send a booking request. No online payment needed.",
        "pick_unit_heading": "1. Pick a Unit",
        "pick_unit_hint": "Tap a unit to check its free dates",
        "availability_heading": "Availability",
        "max": "Max",
        "guests_unit": "guests",
        "per_night": "night",
        "prev": "Prev",
        "next": "Next",
        "today_badge": "Today",
        "free_night": "Free night",
        "unavailable": "Unavailable",
        "your_stay": "Your stay",
        "pick_dates_hint": "Tap a green free date for Check-in, then tap a later date for Check-out (same-day check-out on a booked morning is allowed).",
        "cell_free": "Free",
        "cell_booked": "Booked",
        "cell_out_ok": "Out OK",
        "request_heading": "2. Request Booking",
        "request_heading_single": "Request Booking",
        "pending_until_confirmed": "Pending until confirmed",
        "unit_label": "Unit",
        "check_in": "Check-in",
        "check_out": "Check-out",
        "your_name": "Your Name",
        "your_name_ph": "e.g. Amirah Rosli",
        "phone_label": "WhatsApp / Phone Number",
        "phone_ph": "e.g. 0123456789 or +60123456789",
        "phone_hint": "Malaysian number only (9 to 12 digits). Shared privately with the host.",
        "notes_label": "Message for Host (optional)",
        "notes_ph": "e.g. Arriving around 3pm, 2 guests",
        "send_request": "Send Booking Request",
        "sending_request": "Sending...",
        "chat_host_wa": "Message Host on WhatsApp",
        "wa_inquiry_prefill": "Hi {homestay}, I would like to ask about booking a unit.",
        "wa_status_prefill": "Hi {homestay}, this is {guest} regarding my {room} booking ({check_in} to {check_out}).",
        # Private status page
        "new_request_banner": "Request sent! Save or bookmark this private link to check your booking status anytime.",
        "status_pending": "Pending",
        "status_confirmed": "Confirmed",
        "status_declined": "Declined",
        "desc_pending": "Your request is waiting for the host to confirm. Deposit details and house rules will appear here once confirmed.",
        "desc_confirmed": "Your stay is confirmed! Please review the deposit details and house rules below.",
        "desc_declined": "Sorry, the host could not accept these dates. Feel free to choose other free dates.",
        "guest_label": "Guest",
        "dates_label": "Dates",
        "nights_label": "Nights",
        "requested_on": "Requested on",
        "deposit_status_label": "Deposit Status",
        "deposit_paid": "Paid",
        "deposit_unpaid": "Unpaid",
        "deposit_details_heading": "Deposit Details",
        "deposit_direct_note": "Deposit is paid directly to the host after the host confirms your booking.",
        "deposit_amount_label": "Amount",
        "deposit_bank_label": "Bank / E-wallet",
        "deposit_account_label": "Account Number",
        "deposit_proof_label": "How to Send Proof",
        "house_rules_heading": "House Rules",
        "back_to_homestay": "View Homestay Availability",
        # Client/server validation
        "err_phone": "Please enter a valid Malaysian phone number (9 to 12 digits, e.g. 0123456789 or +60123456789).",
        "err_past": "Check-in date cannot be in the past.",
        "err_order": "Check-out date must be after check-in date.",
        "err_conflict": "Selected dates overlap an already booked stay in this unit.",
        "err_cross": "Those dates cross an unavailable night. Please pick consecutive free dates.",
        "err_duplicate": "You already have a pending request for this unit and dates.",
    },
    "bm": {
        "guest_booking": "Tempahan Tetamu",
        "booking_status_title": "Status Tempahan",
        "free_dates_pill": "Tarikh Kosong",
        "hero_tagline": "Semak tarikh kosong dan hantar permohonan tempahan. Tiada bayaran dalam talian diperlukan.",
        "pick_unit_heading": "1. Pilih Unit",
        "pick_unit_hint": "Ketik unit untuk lihat tarikh kosong",
        "availability_heading": "Tarikh Kosong",
        "max": "Maks",
        "guests_unit": "tetamu",
        "per_night": "malam",
        "prev": "Sebelum",
        "next": "Seterusnya",
        "today_badge": "Hari Ini",
        "free_night": "Malam kosong",
        "unavailable": "Penuh",
        "your_stay": "Pilihan anda",
        "pick_dates_hint": "Ketik tarikh hijau yang kosong untuk Daftar Masuk, kemudian ketik tarikh seterusnya untuk Daftar Keluar (daftar keluar pagi pada hari tempahan lain dibenarkan).",
        "cell_free": "Kosong",
        "cell_booked": "Penuh",
        "cell_out_ok": "Keluar OK",
        "request_heading": "2. Mohon Tempahan",
        "request_heading_single": "Mohon Tempahan",
        "pending_until_confirmed": "Menunggu pengesahan hos",
        "unit_label": "Unit",
        "check_in": "Daftar Masuk",
        "check_out": "Daftar Keluar",
        "your_name": "Nama Anda",
        "your_name_ph": "cth. Amirah Rosli",
        "phone_label": "Nombor WhatsApp / Telefon",
        "phone_ph": "cth. 0123456789 atau +60123456789",
        "phone_hint": "Nombor Malaysia sahaja (9 hingga 12 digit). Dilihat oleh hos sahaja.",
        "notes_label": "Nota untuk Hos (pilihan)",
        "notes_ph": "cth. Tiba sekitar 3 petang, 2 tetamu",
        "send_request": "Hantar Permohonan Tempahan",
        "sending_request": "Menghantar...",
        "chat_host_wa": "Mesej Hos di WhatsApp",
        "wa_inquiry_prefill": "Hai {homestay}, saya ingin bertanya tentang tempahan unit.",
        "wa_status_prefill": "Hai {homestay}, saya {guest} mengenai tempahan {room} ({check_in} hingga {check_out}).",
        # Private status page
        "new_request_banner": "Permohonan dihantar! Simpan pautan peribadi ini untuk semak status tempahan anda bila-bila masa.",
        "status_pending": "Menunggu Pengesahan",
        "status_confirmed": "Disahkan",
        "status_declined": "Ditolak",
        "desc_pending": "Permohonan anda sedang menunggu pengesahan hos. Maklumat deposit dan peraturan rumah akan dipaparkan di sini selepas disahkan.",
        "desc_confirmed": "Tempahan anda telah disahkan! Sila semak maklumat deposit dan peraturan rumah di bawah.",
        "desc_declined": "Maaf, hos tidak dapat menerima tarikh ini. Anda boleh pilih tarikh kosong yang lain.",
        "guest_label": "Tetamu",
        "dates_label": "Tarikh",
        "nights_label": "Malam",
        "requested_on": "Dimohon pada",
        "deposit_status_label": "Status Deposit",
        "deposit_paid": "Sudah Dibayar",
        "deposit_unpaid": "Belum Dibayar",
        "deposit_details_heading": "Maklumat Deposit",
        "deposit_direct_note": "Deposit dibayar terus kepada hos selepas hos mengesahkan tempahan anda.",
        "deposit_amount_label": "Jumlah",
        "deposit_bank_label": "Bank / E-dompet",
        "deposit_account_label": "Nombor Akaun",
        "deposit_proof_label": "Cara Hantar Bukti Bayaran",
        "house_rules_heading": "Peraturan Rumah",
        "back_to_homestay": "Lihat Tarikh Kosong Homestay",
        # Client/server validation
        "err_phone": "Sila masukkan nombor telefon Malaysia yang sah (9 hingga 12 digit, cth. 0123456789 atau +60123456789).",
        "err_past": "Tarikh daftar masuk tidak boleh pada masa lalu.",
        "err_order": "Tarikh daftar keluar mesti selepas tarikh daftar masuk.",
        "err_conflict": "Tarikh yang dipilih bertindih dengan tempahan sedia ada untuk unit ini.",
        "err_cross": "Tarikh tersebut melangkaui malam yang telah ditempah. Sila pilih tarikh kosong berturutan.",
        "err_duplicate": "Anda sudah menghantar permohonan yang masih menunggu untuk unit dan tarikh ini.",
    },
}


def resolve_lang(raw: str | None) -> str:
    """Return 'bm' or 'en', defaulting to 'en'."""
    if raw and raw.strip().lower() == "bm":
        return "bm"
    return "en"


def get_texts(lang: str) -> dict[str, str]:
    """Return translation dict for the requested language."""
    return TRANSLATIONS[resolve_lang(lang)]
