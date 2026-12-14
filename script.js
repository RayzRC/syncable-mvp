// ===== EDIT THESE =====
var FORM_URL_EN = "https://forms.gle/3C5Fg9jueHsU5yro7";  // English form
var FORM_URL_MS = "https://forms.gle/vfRQ8uhR26V8T3tWA";     // paste your Bahasa Malaysia form link here (if empty, the English form is used)
var WA_NUMBER = "601136514588";       // e.g. "60123456789" (no + or spaces). Empty = WhatsApp button hidden
var FORM_SRC_ENTRY = "";  // optional: Google Form prefill id, e.g. "entry.123456789"
var EMAIL = "syncablesabah@gmail.com";
var PHONE_DISPLAY = "011 3651 4588";
var SOCIAL = {
  facebook: "https://www.facebook.com/share/1PBofJGQNT/",
  instagram: "https://www.instagram.com/syncablesabah",
  tiktok: "https://www.tiktok.com/@syncablesabah"
};
// ======================
var T = {
 "ms": {
  "nav_contact": "Hubungi",
  "foot_follow": "Ikuti kami",
  "foot_contact": "Hubungi kami",
  "c_open": "Lihat semua cara hubungi kami",
  "c_h1": "Hubungi kami",
  "c_lead": "Ada soalan, mahu cuba SyncAble, atau mahu kami bantu sediakan kalendar anda? Kami balas melalui WhatsApp.",
  "c_wa_h": "Cara paling cepat: WhatsApp",
  "c_wa_p": "Hantar mesej dalam Bahasa Malaysia atau English. Kami balas secepat mungkin.",
  "c_phone": "Telefon / WhatsApp",
  "c_email": "E-mel",
  "c_social_h": "Ikuti kami",
  "c_fb": "Halaman Facebook kami",
  "c_follow": "Buka",
  "nav_home": "Utama",
  "nav_about": "Tentang kami",
  "nav_join": "Daftar",
  "tapzoom": "Ketik gambar untuk besarkan.",
  "illus": "Contoh paparan kalendar hos (ilustrasi). Cuba demo sebenar di bawah.",
  "mk_t": "Demo Homestay",
  "mk_sub": "Kundasang, Sabah",
  "mk_pick": "Pilih tarikh kosong",
  "mk_in": "Daftar masuk",
  "mk_out": "Daftar keluar",
  "mk_dep": "Deposit: 50% daripada jumlah, dibayar terus kepada hos selepas disahkan.",
  "mk_btn": "Hantar permohonan tempahan",
  "illus_g": "Contoh halaman tetamu (ilustrasi). Cuba demo sebenar di atas.",
  "nav_demo": "Cuba demo",
  "try_guest": "Cuba sebagai tetamu",
  "try_host": "Cuba sebagai hos",
  "demo_h2": "Cuba sendiri",
  "dg_h": "Sebagai tetamu",
  "dg_p": "Pilih tarikh kosong dan hantar permohonan tempahan, seperti tetamu anda.",
  "dg_btn": "Buka halaman tetamu",
  "dh_h": "Sebagai hos",
  "dh_p": "Log masuk dengan akaun demo ini untuk lihat kalendar, sahkan tempahan dan tanda deposit:",
  "dh_btn": "Buka log masuk hos",
  "d_note": "Ini akaun demo dengan data palsu. Sesiapa boleh nampak data ini, jadi jangan masukkan nama atau nombor sebenar.",
  "pill": "Untuk homestay & chalet kecil di Sabah",
  "h1": "Satu kalendar untuk semua tempahan. Tiada lagi double booking.",
  "lead": "Tempahan dari Agoda, WhatsApp, walk-in dan travel agent masuk dalam satu tempat. Tetamu nampak tarikh kosong dan hantar permintaan. Anda sahkan. Tarikh terus ditutup.",
  "cta1": "Daftar awal (percuma)",
  "cta2": "Cuba demo tetamu",
  "h2a": "Kenapa kami buat ini",
  "s1": "hos yang kami temu bual pernah ada masalah kalendar, deposit atau tetamu tidak hadir.",
  "s2": "pernah kena double booking dan rugi duit.",
  "s3": "pemilik yang cuba demo kami berjaya guna sendiri. Skor kemudahan purata 4.6 / 5.",
  "src": "Sumber: temu bual Task 1 (5 hos Sabah) dan ujian MVP Disember 2026 (5 pemilik). Sampel kecil, projek pelajar.",
  "h2b": "Cara ia berfungsi",
  "st1": "<b>Masukkan tempahan</b> dari WhatsApp, walk-in atau Agoda dalam satu kalendar, siap label sumber.",
  "st2": "<b>Tetamu buka pautan anda</b>, nampak tarikh kosong sahaja (tanpa nama atau nombor), dan hantar permintaan.",
  "st3": "<b>Anda sahkan atau tolak.</b> Tarikh yang disahkan ditutup. Tetamu dapat butiran deposit dan peraturan rumah.",
  "demo": "Semua gambar guna data demo. Tiada pembayaran dikendalikan; tetamu bayar terus kepada hos.",
  "h2p": "Harga",
  "p1h": "Percuma sekarang",
  "p1": "Pengguna awal guna SyncAble tanpa bayaran semasa tempoh ujian.",
  "p2h": "Kemudian: komisen kecil",
  "p2": "Sasaran sehingga sekitar 10% setiap tempahan, bayar hanya bila ada tempahan.",
  "p3h": "Atau bayaran tetap",
  "p3": "Pilihan sekitar RM99 sebulan atau kurang. Harga akhir kami tentukan bersama pengguna awal.",
  "pnote": "Harga ini masih dalam ujian, bukan harga muktamad.",
  "h2c": "Jadi pengguna awal kami",
  "cta_p": "Isi borang ringkas (1 minit). Kami akan hubungi anda melalui WhatsApp untuk bantu sediakan kalendar anda. Percuma untuk pengguna awal.",
  "cta3": "Isi borang pendaftaran",
  "wa": "Chat dengan kami di WhatsApp",
  "pdpa": "Dengan mendaftar, anda bersetuju kami menghubungi anda tentang SyncAble. Data anda hanya untuk projek ini dan tidak dikongsi (PDPA).",
  "foot": "SyncAble ialah projek pelajar UMS (KT34302 Technopreneurship, Fakulti Komputeran dan Informatik). Kami tidak menjual apa-apa lagi, hanya menguji idea ini dengan pemilik homestay sebenar.",
  "a_h1": "Tentang kami",
  "a_lead": "Kami empat pelajar UMS yang mahu bantu homestay kecil di Sabah supaya tidak lagi pening dengan tempahan bertindih.",
  "a_h2a": "Kisah kami",
  "a_p1": "Ramai pemilik homestay di Sabah ambil tempahan dari banyak tempat: WhatsApp, Facebook, panggilan telefon, walk-in, Agoda dan Booking.com. Tarikh sering disimpan dalam chat atau buku nota, jadi senang tersilap.",
  "a_p2": "Untuk projek kursus Technopreneurship, kami temu bual 5 pemilik di Sabah. Empat daripada lima pernah ada masalah kalendar, deposit atau tetamu tidak hadir, dan tiga pernah kena double booking. Daripada situlah SyncAble bermula.",
  "a_h2b": "Misi kami",
  "a_m": "Beri pemilik homestay kecil satu kalendar yang mudah, dalam Bahasa Malaysia dan English, yang berfungsi di telefon dan masih membenarkan mereka berhubung dengan tetamu melalui WhatsApp.",
  "a_h2c": "Apa yang kami sudah buat",
  "t1h": "Nov 2026: Temu bual",
  "t1": "Bercakap dengan 5 pemilik homestay di Sabah untuk faham masalah sebenar.",
  "t2h": "Dis 2026: Bina MVP",
  "t2": "Bina kalendar hos, halaman tempahan tetamu dan halaman status, dengan sokongan BM dan English.",
  "t3h": "Dis 2026: Ujian pengguna",
  "t3": "5 pemilik dan 3 tetamu mencuba. Semua berjaya guna sendiri. Kami baiki 4 masalah yang mereka jumpa.",
  "t4h": "Seterusnya",
  "t4": "Kempen pra-pelancaran 7 hari untuk mencari pengguna awal.",
  "a_h2d": "Pasukan",
  "a_note": "Pelajar Fakulti Komputeran dan Informatik, Universiti Malaysia Sabah.",
  "a_h2e": "Prinsip kami",
  "a_v": "Kami jujur tentang angka kami. Sampel ujian kecil dan ini masih projek pelajar. Kami tidak guna ulasan palsu dan tidak beli pengikut.",
  "a_h2f": "Hubungi kami",
  "a_c": "Ada soalan atau mahu cuba? Isi borang pendaftaran atau chat dengan kami."
 },
 "en": {
  "nav_contact": "Contact",
  "foot_follow": "Follow us",
  "foot_contact": "Contact us",
  "c_open": "See all ways to contact us",
  "c_h1": "Contact us",
  "c_lead": "Have a question, want to try SyncAble, or want help setting up your calendar? We reply on WhatsApp.",
  "c_wa_h": "Fastest way: WhatsApp",
  "c_wa_p": "Send a message in Bahasa Malaysia or English. We reply as soon as we can.",
  "c_phone": "Phone / WhatsApp",
  "c_email": "Email",
  "c_social_h": "Follow us",
  "c_fb": "Our Facebook page",
  "c_follow": "Open",
  "nav_home": "Home",
  "nav_about": "About us",
  "nav_join": "Join",
  "tapzoom": "Tap the image to enlarge.",
  "illus": "Example of the host calendar (illustration). Try the real demo below.",
  "mk_t": "Demo Homestay",
  "mk_sub": "Kundasang, Sabah",
  "mk_pick": "Pick free dates",
  "mk_in": "Check-in",
  "mk_out": "Check-out",
  "mk_dep": "Deposit: 50% of the total, paid directly to the host after confirmation.",
  "mk_btn": "Send booking request",
  "illus_g": "Example of the guest page (illustration). Try the real demo above.",
  "nav_demo": "Try demo",
  "try_guest": "Try as guest",
  "try_host": "Try as host",
  "demo_h2": "Try it yourself",
  "dg_h": "As a guest",
  "dg_p": "Pick free dates and send a booking request, like your own guests would.",
  "dg_btn": "Open the guest page",
  "dh_h": "As a host",
  "dh_p": "Log in with this demo account to see the calendar, confirm bookings and mark deposits:",
  "dh_btn": "Open the host login",
  "d_note": "This is a demo account with fake data. Anyone can see this data, so do not enter real names or numbers.",
  "pill": "For small homestays & chalets in Sabah",
  "h1": "One calendar for every booking. No more double booking.",
  "lead": "Bookings from Agoda, WhatsApp, walk-ins and travel agents go in one place. Guests see free dates and send a request. You confirm. The dates close right away.",
  "cta1": "Join early (free)",
  "cta2": "Try the guest demo",
  "h2a": "Why we built this",
  "s1": "hosts we interviewed had a recent problem with their calendar, deposits or no-shows.",
  "s2": "had a double booking that cost them money.",
  "s3": "owners who tried our demo finished it alone. Average ease score 4.6 / 5.",
  "src": "Sources: Task 1 interviews (5 Sabah hosts) and MVP tests in December 2026 (5 owners). Small sample, student project.",
  "h2b": "How it works",
  "st1": "<b>Add your bookings</b> from WhatsApp, walk-ins or Agoda into one calendar, each with a source label.",
  "st2": "<b>Guests open your link</b>, see free dates only (no names or numbers), and send a request.",
  "st3": "<b>You confirm or decline.</b> Confirmed dates are blocked. The guest gets the deposit details and house rules.",
  "demo": "All screenshots use demo data. No payments are handled; guests pay the host directly.",
  "h2p": "Pricing",
  "p1h": "Free for now",
  "p1": "Early users use SyncAble for free during the test period.",
  "p2h": "Later: small commission",
  "p2": "Target of up to about 10% per booking, you pay only when you get bookings.",
  "p3h": "Or a flat fee",
  "p3": "An option of about RM99 a month or less. We will decide the final price together with early users.",
  "pnote": "These prices are still being tested and are not final.",
  "h2c": "Be one of our first users",
  "cta_p": "Fill in a short form (1 minute). We will contact you on WhatsApp to help set up your calendar. Free for early users.",
  "cta3": "Fill in the sign-up form",
  "wa": "Chat with us on WhatsApp",
  "pdpa": "By signing up you agree that we may contact you about SyncAble. Your data is used only for this project and is not shared (PDPA).",
  "foot": "SyncAble is a UMS student project (KT34302 Technopreneurship, Faculty of Computing and Informatics). We are not selling anything yet. We are testing this idea with real homestay owners.",
  "a_h1": "About us",
  "a_lead": "We are four UMS students who want to help small homestays in Sabah stop losing sleep over double bookings.",
  "a_h2a": "Our story",
  "a_p1": "Many homestay owners in Sabah take bookings from many places: WhatsApp, Facebook, phone calls, walk-ins, Agoda and Booking.com. Dates are often kept in chats or notebooks, so mistakes are easy to make.",
  "a_p2": "For our Technopreneurship course project, we interviewed 5 owners in Sabah. Four of the five had a recent problem with their calendar, deposits or no-shows, and three had a double booking. That is where SyncAble started.",
  "a_h2b": "Our mission",
  "a_m": "Give small homestay owners one simple calendar, in Bahasa Malaysia and English, that works on a phone and still lets them talk to guests on WhatsApp.",
  "a_h2c": "What we have done so far",
  "t1h": "Nov 2026: Interviews",
  "t1": "Talked to 5 homestay owners in Sabah to understand the real problem.",
  "t2h": "Dec 2026: Built the MVP",
  "t2": "Built the host calendar, the guest booking page and the status page, with BM and English.",
  "t3h": "Dec 2026: User testing",
  "t3": "5 owners and 3 guests tried it. All finished alone. We fixed the 4 problems they found.",
  "t4h": "Next",
  "t4": "A 7-day pre-launch campaign to find our first early users.",
  "a_h2d": "The team",
  "a_note": "Students of the Faculty of Computing and Informatics, Universiti Malaysia Sabah.",
  "a_h2e": "Our principles",
  "a_v": "We are honest about our numbers. Our test sample is small and this is still a student project. We do not use fake reviews and we do not buy followers.",
  "a_h2f": "Contact us",
  "a_c": "Have a question or want to try it? Fill in the sign-up form or chat with us."
 }
};
function setLang(l){
  document.documentElement.lang = l === "ms" ? "ms" : "en";
  document.querySelectorAll("[data-t]").forEach(function(e){
    var v = T[l][e.getAttribute("data-t")]; if (v) e.innerHTML = v;
  });
  document.getElementById("bm").className = l === "ms" ? "on" : "";
  document.getElementById("en").className = l === "en" ? "on" : "";
  try { localStorage.setItem("lang", l); } catch (e) {}
  if (typeof updateForm === "function") updateForm();
}
// footer: social icons + contact link on every page
(function(){
  var f = document.querySelector("footer"); if (!f) return;
  var ic = {
    facebook: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>',
    instagram: '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.4" cy="6.6" r="1" fill="currentColor" stroke="none"/></svg>',
    tiktok: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/></svg>',
    whatsapp: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z"/></svg>'
  };
  var names = {facebook:"Facebook", instagram:"Instagram", tiktok:"TikTok", whatsapp:"WhatsApp"};
  var links = "";
  ["facebook","instagram","tiktok"].forEach(function(k){
    links += '<a class="sbtn" href="' + SOCIAL[k] + '" target="_blank" rel="noopener" aria-label="SyncAble di ' + names[k] + '">' + ic[k] + '</a>';
  });
  if (WA_NUMBER) links += '<a class="sbtn" data-wa-icon href="#" target="_blank" rel="noopener" aria-label="SyncAble di WhatsApp">' + ic.whatsapp + '</a>';
  var box = document.createElement("div");
  box.className = "social";
  box.innerHTML = '<span data-t="foot_follow"></span><div class="sicons">' + links + '</div><a class="flink" href="contact.html" data-keep data-t="foot_contact"></a>';
  f.insertBefore(box, f.firstChild);
})();
var p = new URLSearchParams(location.search);
var src = (p.get("src") || "direct").replace(/[^a-z0-9_-]/gi, "").slice(0, 30);
var l0 = p.get("lang") || (function(){ try { return localStorage.getItem("lang"); } catch (e) { return null; } })() || "ms";
document.getElementById("bm").onclick = function(){ setLang("ms"); };
document.getElementById("en").onclick = function(){ setLang("en"); };
setLang(l0 === "en" ? "en" : "ms");

// keep ?src= when moving between pages
if (src !== "direct") {
  document.querySelectorAll("a[data-keep]").forEach(function(a){ a.href = a.getAttribute("href") + "?src=" + src; });
}
// sign-up form buttons (BM form for BM, EN form for EN)
function formUrl(){
  var l = document.documentElement.lang === "en" ? "en" : "ms";
  var u = l === "ms" ? (FORM_URL_MS || FORM_URL_EN) : (FORM_URL_EN || FORM_URL_MS);
  if (u && FORM_SRC_ENTRY) u += (u.indexOf("?") > -1 ? "&" : "?") + encodeURIComponent(FORM_SRC_ENTRY) + "=" + encodeURIComponent(src);
  return u;
}
function updateForm(){
  var u = formUrl();
  document.querySelectorAll("[data-form]").forEach(function(b){ if (u) b.href = u; });
  var td = document.getElementById("todo"); if (td) td.hidden = !!u;
}
updateForm();
// WhatsApp buttons
document.querySelectorAll("[data-wa],[data-wa-icon]").forEach(function(b){
  if (WA_NUMBER) {
    b.hidden = false;
    b.href = "https://wa.me/" + WA_NUMBER + "?text=" + encodeURIComponent("Hi SyncAble, saya berminat (sumber: " + src + ")");
  }
});

// contact page details + social cards
document.querySelectorAll("[data-social]").forEach(function(a){ a.href = SOCIAL[a.getAttribute("data-social")]; });
document.querySelectorAll("[data-phone]").forEach(function(a){ a.textContent = PHONE_DISPLAY; a.href = "tel:+" + WA_NUMBER; });
document.querySelectorAll("[data-email]").forEach(function(a){ a.textContent = EMAIL; a.href = "mailto:" + EMAIL; });

// tab bar highlight
(function(){
  var tabs = document.querySelectorAll(".tabbar a");
  if (!tabs.length) return;
  var onAbout = /about\.html/.test(location.pathname), onContact = /contact\.html/.test(location.pathname);
  function set(k){ tabs.forEach(function(a){ a.classList.toggle("on", a.getAttribute("data-tab") === k); }); }
  function spy(){
    var h = window.innerHeight * 0.45;
    var d = document.getElementById("demo"), j = document.getElementById("daftar");
    var jt = j ? j.getBoundingClientRect().top : 1e9, dt = d ? d.getBoundingClientRect().top : 1e9;
    var atEnd = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
    if (j && (jt < h || atEnd)) set("join");
    else if (d && dt < h) set("demo");
    else set(onAbout ? "about" : onContact ? "none" : "home");
  }
  window.addEventListener("scroll", spy, {passive:true}); spy();
})();

(function(){
  var ov=document.createElement('div');ov.className='lb';ov.hidden=true;
  var im=document.createElement('img');ov.appendChild(im);document.body.appendChild(ov);
  function close(){ov.hidden=true;document.body.classList.remove('lb-open');}
  document.querySelectorAll('img.zoomable').forEach(function(el){
    el.addEventListener('click',function(){im.src=el.src;im.alt=el.alt;ov.hidden=false;document.body.classList.add('lb-open');});
  });
  ov.addEventListener('click',close);
  document.addEventListener('keydown',function(e){if(e.key==='Escape')close();});
})();
