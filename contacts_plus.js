/* J.A.R.V.I.S. CONTACTS + VOICE (phone app and laptop)
   PHONE BOOK — JARVIS can message or call anyone, no typing:
     - phone app: Android asks "Allow JARVIS to access your contacts?" → JARVIS reads the phone book
     - laptop: IMPORT CONTACTS FILE (.vcf / .csv from contacts.google.com → Export), or the PC bridge's contacts
     The phone book stays only on this device (localStorage), never uploaded.
   "Save Rahul's Instagram as rahul underscore 123" — saves an Instagram username by voice.
   "Change your voice" — next female voice. */
(() => {
  const BOOK_KEY = "jarvis.phonebook";
  let book = store.get(BOOK_KEY, []);            // [{name, phone, ig?, src}]
  const norm = s => String(s || "").toLowerCase().replace(/[^a-z0-9\u0C80-\u0CFF ]+/g, " ").replace(/\s+/g, " ").trim();
  const ALIAS = {mom: ["mom", "mother", "amma", "mummy", "mum", "mommy", "ಅಮ್ಮ"], dad: ["dad", "father", "appa", "papa", "daddy", "ಅಪ್ಪ"],
    brother: ["brother", "bro", "anna", "thammu", "ಅಣ್ಣ"], sister: ["sister", "akka", "tangi", "sis", "ಅಕ್ಕ"]};

  function saveBook(list, src) {
    const keep = book.filter(c => c.src !== src);
    const seen = new Set(keep.map(c => norm(c.name) + "|" + digits(c.phone)));
    for (const c of list) {
      const name = String(c.name || "").trim(); if (!name) continue;
      const k = norm(name) + "|" + digits(c.phone);
      if (seen.has(k)) continue; seen.add(k);
      keep.push({name, phone: String(c.phone || "").trim(), ig: String(c.ig || "").replace(/^@/, ""), src});
    }
    book = keep; store.set(BOOK_KEY, book); drawBookInfo();
    return list.length;
  }

  function sim(a, b) {                              // 0..1, how alike two words are
    if (a === b) return 1;
    const m = a.length, n = b.length; if (!m || !n) return 0;
    let prev = Array.from({length: n + 1}, (_, j) => j);
    for (let i = 1; i <= m; i++) {
      const cur = [i];
      for (let j = 1; j <= n; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = cur;
    }
    return 1 - prev[n] / Math.max(m, n);
  }
  function score(q, name) {
    const n = norm(name); if (!n || !q) return 0;
    if (n === q) return 100;
    if (n.startsWith(q + " ") || n.startsWith(q)) return 85;
    const qw = q.split(" "), nw = n.split(" ");
    for (const [k, words] of Object.entries(ALIAS)) if (words.includes(q) && nw.some(w => words.includes(w) || w === k)) return 80;
    if (qw.every(w => nw.includes(w))) return 75;
    if (nw.includes(qw[0])) return 65;
    if (n.includes(q)) return 60;
    const best = Math.max(...nw.map(w => sim(qw[0], w)));
    return best >= 0.75 ? 40 + best * 20 : 0;
  }

  /* find a person: your saved contacts first, then the phone book */
  const _find = findContact;
  findContact = function (name) {
    const mine = _find(name);
    const q = norm(name).replace(/^(my|to|the) /, "");
    let best = null, bs = 0;
    for (const c of book) { const s = score(q, c.name) + (digits(c.phone).length >= 10 ? 1 : 0); if (s > bs) { bs = s; best = c; } }
    const igFor = n => { const k = norm(n); const hit = contacts.find(c => c.ig && norm(c.name) === k) || book.find(c => c.ig && norm(c.name) === k); return hit ? hit.ig : ""; };
    if (mine && (digits(mine.phone).length >= 10 || mine.ig)) {
      if (!digits(mine.phone) && best && bs >= 75) return {...mine, phone: best.phone};
      return mine;
    }
    if (best && bs >= 55) return {name: best.name, phone: best.phone, ig: best.ig || igFor(best.name) || (mine && mine.ig) || ""};
    return mine;
  };

  /* tell the brain it may use any name (it used to say "I don't have that contact") */
  const _ins = instructions;
  instructions = function (text) {
    let s = _ins.apply(this, arguments);
    if (!book.length) return s;
    const words = norm(text).split(" ").filter(w => w.length > 2);
    const near = book.filter(c => norm(c.name).split(" ").some(w => words.includes(w))).slice(0, 8).map(c => c.name);
    s = s.replace(/Saved contacts: [^\n]*/, `Saved contacts: ${contacts.map(c => c.name).join(", ") || "none"}. The user's whole phone book (${book.length} people) is also available: for whatsapp, instagram and call, put the person's name as the user said it in target, even if it is not listed — JARVIS looks it up.${near.length ? " Phone book names that match this request: " + near.join(", ") + "." : ""}`);
    return s.replace(/target = exact saved contact name/g, "target = the person's name (saved contact or phone book)");
  };

  /* ---------- phone app: Android contacts permission ---------- */
  function loadFromApp() {
    if (!AJ || !AJ.contacts) return 0;
    try { const list = JSON.parse(AJ.contacts() || "[]"); if (list.length) return saveBook(list, "phone"); } catch (e) { console.warn(e); }
    return 0;
  }
  let contactsAsk = null;
  window.__ajContacts = ok => { const n = ok ? loadFromApp() : 0; if (contactsAsk) { contactsAsk(ok, n); contactsAsk = null; } };
  function askApp() {
    return new Promise(res => { contactsAsk = (ok, n) => res({ok, n}); try { AJ.requestContacts(); } catch { res({ok: false, n: 0}); } setTimeout(() => contactsAsk && (contactsAsk(false, 0), contactsAsk = null), 60000); });
  }
  if (AJ && AJ.hasContacts && AJ.hasContacts()) setTimeout(loadFromApp, 1500);   // refresh every start

  /* ---------- laptop: .vcf / .csv file ---------- */
  function parseVcf(t) {
    t = t.replace(/\r?\n[ \t]/g, "");                    // unfold long lines
    const out = [];
    for (const card of t.split(/BEGIN:VCARD/i).slice(1)) {
      const fn = (card.match(/^FN[^:\n]*:(.*)$/im) || [])[1] || ((card.match(/^N[^:\n]*:(.*)$/im) || [])[1] || "").split(";").filter(Boolean).reverse().join(" ");
      const tels = [...card.matchAll(/^(?:item\d+\.)?TEL[^:\n]*:(.*)$/gim)].map(m => m[1].trim());
      const name = (fn || "").replace(/\\,/g, ",").trim();
      for (const tel of tels.length ? tels : [""]) if (name && tel) out.push({name, phone: tel});
    }
    return out;
  }
  function parseCsv(t) {
    const rows = []; let row = [], cell = "", q = false;
    for (let i = 0; i < t.length; i++) {
      const ch = t[i];
      if (q) { if (ch === '"' && t[i + 1] === '"') { cell += '"'; i++; } else if (ch === '"') q = false; else cell += ch; }
      else if (ch === '"') q = true; else if (ch === ",") { row.push(cell); cell = ""; }
      else if (ch === "\n" || ch === "\r") { if (ch === "\r" && t[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = ""; }
      else cell += ch;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    const h = (rows.shift() || []).map(x => x.toLowerCase().trim());
    const col = re => h.findIndex(x => re.test(x));
    const iName = col(/^(name|display name|full name)$/), iFirst = col(/^first name$|^given name$/), iMid = col(/^middle name$/), iLast = col(/^last name$|^family name$/);
    const iPhones = h.map((x, i) => /phone.*value|^phone|mobile|^tel/.test(x) ? i : -1).filter(i => i >= 0);
    const out = [];
    for (const r of rows) {
      const name = (iName >= 0 && r[iName]) || [r[iFirst], r[iMid], r[iLast]].filter(Boolean).join(" ");
      for (const i of iPhones) for (const p of String(r[i] || "").split(":::")) if (name && p.trim()) out.push({name: name.trim(), phone: p.trim()});
    }
    return out;
  }
  async function importFile(file) {
    const t = await file.text();
    const list = /BEGIN:VCARD/i.test(t) ? parseVcf(t) : parseCsv(t);
    if (!list.length) { say("I couldn't find any contacts with phone numbers in that file."); return 0; }
    const n = saveBook(list, "file");
    const m = `Done. I imported ${n} phone numbers. Now just say: send Rahul hi on WhatsApp.`;
    say(m); speak(m, "en-IN"); return n;
  }

  /* ---------- the CONTACTS window: allow / import buttons ---------- */
  const cdlg = $("cdlg");
  if (cdlg) {
    const box = cdlg.firstElementChild || cdlg;
    box.insertAdjacentHTML("afterbegin", `
<div id="bookBox" style="border:1px solid rgba(var(--acc),.5);border-radius:8px;padding:9px 11px;margin-bottom:10px">
  <div style="font:700 12px var(--head);letter-spacing:.1em;color:var(--red);margin-bottom:5px">PHONE BOOK — NO TYPING</div>
  <div id="bookInfo" class="note"></div>
  <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
    <button class="btn main" id="bookAllow" type="button">ALLOW PHONE CONTACTS</button>
    <button class="btn main" id="bookFileB" type="button">IMPORT CONTACTS FILE</button>
    <input id="bookFile" type="file" accept=".vcf,.csv,text/vcard,text/csv" style="display:none">
    <button class="btn" id="bookClear" type="button">CLEAR PHONE BOOK</button>
  </div>
  <div id="bookHow" class="note" style="margin-top:6px"></div>
</div>`);
    $("bookAllow").style.display = AJ && AJ.requestContacts ? "" : "none";
    $("bookFileB").style.display = AJ ? "none" : "";
    $("bookHow").textContent = AJ ? "Android will ask “Allow JARVIS to access your contacts?” — tap Allow. They stay on this phone."
      : "Get the file: open contacts.google.com → Export → vCard, then pick it here. Or start the JARVIS bridge on the pen drive to use its contacts. They stay on this computer.";
    $("bookAllow").addEventListener("click", async () => {
      const r = await askApp();
      say(r.ok ? `I can see your contacts now: ${r.n} phone numbers.` : "Contacts permission was not given. Open Settings, Apps, JARVIS, Permissions, Contacts, and choose Allow.");
    });
    $("bookFileB").addEventListener("click", () => $("bookFile").click());
    $("bookFile").addEventListener("change", e => { const f = e.target.files && e.target.files[0]; if (f) importFile(f); e.target.value = ""; });
    $("bookClear").addEventListener("click", () => { book = []; store.set(BOOK_KEY, book); drawBookInfo(); say("Phone book cleared from this device."); });
  }
  function drawBookInfo() {
    const e = $("bookInfo"); if (!e) return;
    const by = s => book.filter(c => c.src === s).length;
    e.textContent = book.length ? `${book.length} numbers ready (phone ${by("phone")}, file ${by("file")}, PC ${by("pc")}).` : "No phone book yet.";
  }
  drawBookInfo();

  /* ---------- voice commands ---------- */
  const IGSAVE = /^(?:save|set|add|remember)\s+(.+?)(?:'s|s)?\s+(?:instagram|insta)(?:\s+(?:id|username|user name|handle|account|name))?\s+(?:is|as|to)\s+@?(.+)$/i;
  const SYNC = /\b(sync|load|import|get|read|allow|access|update|refresh)\b.*\b(my |the |phone |all )*contacts?\b/i;
  const VOICE = /\b(change|switch|next|another|different|new)\b.*\b(your |the )?voice\b|\bvoice\b.*\b(change|another)\b/i;
  const spokenUser = s => String(s).toLowerCase().replace(/\bunder ?score\b/g, "_").replace(/\b(dot|point)\b/g, ".").replace(/\bdash\b/g, "-")
    .replace(/[^a-z0-9._-]/g, "");
  /* ADD_CONTACT_PATCH helpers: spoken numbers → digits */
  const DIG = {zero: 0, oh: 0, o: 0, one: 1, two: 2, to: 2, too: 2, three: 3, four: 4, for: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9,
    "ಸೊನ್ನೆ": 0, "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5, "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9};
  function spokenNumber(s) {
    const w = String(s).toLowerCase().replace(/[-,.]/g, " ").split(/\s+/).filter(Boolean);
    let out = "", rep = 1;
    for (const x of w) {
      if (x === "double") { rep = 2; continue; }
      if (x === "triple") { rep = 3; continue; }
      if (/^\+?\d+$/.test(x)) { out += x.replace("+", ""); rep = 1; continue; }
      if (x in DIG) { out += String(DIG[x]).repeat(rep); rep = 1; continue; }
      if (/^(plus|number|is|as|to|with|phone|mobile)$/.test(x)) continue;
      return "";                                       // a non-number word: not a phone number
    }
    if (out.length === 12 && out.startsWith("91")) out = out.slice(2);
    if (out.length === 11 && out.startsWith("0")) out = out.slice(1);
    return out.length === 10 ? out : "";
  }
  function addContactMatch(p) {
    let m = p.match(/^(?:please\s+)?(?:add|save|create|make|new)\s+(?:a\s+)?(?:new\s+)?contacts?\s*(?:for|named|called|name|of)?\s*(.*)$/i);
    if (!m) m = p.match(/^(?:please\s+)?(?:save|add|store|remember)\s+(.+?)(?:'s|s)?\s+(?:phone\s+|mobile\s+|whatsapp\s+)?number\s*(.*)$/i);
    if (!m) return null;
    let rest = (m[2] !== undefined ? m[1] + " number " + m[2] : m[1]).trim(), words = rest.split(/\s+/);
    for (let k = 1; k < words.length; k++) {             // name = first words, number = the rest
      const num = spokenNumber(words.slice(k).join(" "));
      if (num) return {name: words.slice(0, k).join(" ").replace(/\s+(number|phone|mobile|is|as|with)$/i, "").trim() || "Contact", num};
    }
    return rest ? {name: rest, num: ""} : {name: "", num: ""};
  }
  const _h = handle;
  handle = async function (text, tapAt = 0) {
    const plain = String(text || "").trim().replace(/[!?।]+$/, "").replace(/\.$/, "").replace(/^(hey |hi |ok )?jarvis[, ]*/i, "").trim();
    if (AJ && pendingSend && Date.now() < pendingSend.until) {            // the one yes / no
      if (YES.test(plain)) { const p = pendingSend; pendingSend = null; you(text); sendNow(p); return; }
      if (NO.test(plain)) { pendingSend = null; you(text); say("Okay, not sent."); speak("Okay, not sent.", "en-IN"); return; }
    }
    if (AJ && AJ.openAppInfo && /^(open )?(jarvis )?app info$/i.test(plain)) { you(text); AJ.openAppInfo(); say("Opening App info. Tap the three dots at the top, then Allow restricted settings."); return; }
    const ig = plain.match(IGSAVE);
    if (ig) {
      you(text);
      const who = ig[1].trim(), user = spokenUser(ig[2]);
      if (!user) { say("Please say the Instagram username again."); return; }
      const hit = findContact(who), name = hit ? hit.name : who.replace(/\b\w/g, c => c.toUpperCase());
      const i = contacts.findIndex(c => norm(c.name) === norm(name));
      if (i >= 0) contacts[i].ig = user; else contacts.push({name, phone: hit ? hit.phone : "", ig: user});
      store.set("jarvis.contacts", contacts);
      const m = `Saved. ${name}'s Instagram is @${user}.`; say(m); speak(`Saved ${name}'s Instagram.`, "en-IN"); return;
    }
    /* ADD_CONTACT_PATCH: "add contact Rahul 98450 12345" / "save Rahul's number as nine eight four ..." */
    const ac = addContactMatch(plain);
    if (ac) {
      you(text);
      if (!ac.num) { const m = "Tell me the name and the number together, like: add contact Rahul 98450 12345."; say(m); speak(m, "en-IN"); return; }
      const name = ac.name.replace(/\b\w/g, c => c.toUpperCase());
      const i = contacts.findIndex(c => norm(c.name) === norm(name));
      if (i >= 0) contacts[i].phone = ac.num; else contacts.push({name, phone: ac.num, ig: ""});
      store.set("jarvis.contacts", contacts);
      let m = `Saved ${name}: ${ac.num.replace(/(\d{5})(\d{5})$/, "$1 $2")}. Now say: send ${name} hi on WhatsApp.`;
      if (AJ && AJ.addContact) { try { if (AJ.addContact(name, ac.num)) m += " I also opened your phone's contacts with it filled in: tap Save."; } catch {} }
      else if (AJ) m += " Install the new JARVIS app (2.4) so I can put it in your phone's contacts too.";
      say(m); speak(`Saved ${name}.`, "en-IN"); return;
    }
    if (SYNC.test(plain) && !/\bsend|message|call\b/i.test(plain)) {
      you(text);
      if (AJ && AJ.requestContacts) {
        const r = await askApp();
        const m = r.ok ? `Done. I can see ${r.n} phone numbers from your contacts.` : "You didn't allow contacts. Say it again and tap Allow, or open Settings, Apps, JARVIS, Permissions, Contacts.";
        say(m); speak(m, "en-IN"); return;
      }
      if (cdlg) { drawContacts(); cdlg.classList.add("open"); }
      const m = "On the laptop, press IMPORT CONTACTS FILE and pick the file from Google Contacts, Export, vCard. Or start the JARVIS bridge.";
      say(m); speak(m, "en-IN"); return;
    }
    if (VOICE.test(plain) && plain.split(" ").length <= 6) {
      you(text);
      let name = "";
      if (AJ && AJ.nextVoice) { try { name = AJ.nextVoice(); } catch {} }
      else {
        const list = voices.filter(v => /^en/i.test(v.lang) && /female|zira|neerja|heera|aria|jenny|sonia|libby|natasha|clara|emma|ava|michelle|samantha|google uk english female|swara/i.test(v.name));
        if (list.length) { const cur = list.findIndex(v => v.name === store.get("jarvis.voice", "")); const v = list[(cur + 1) % list.length]; store.set("jarvis.voice", v.name); name = v.name; }
      }
      const m = name ? `This is my new voice: ${name}. Say change your voice again for another one.` : "I couldn't find another female voice on this device.";
      say(m); speak(name ? "Hello! This is my new voice. Do you like it?" : m, "en-IN"); return;
    }
    return _h.apply(this, arguments);
  };

  /* ---------- ONE "yes" = sent (WhatsApp + Instagram, phone app) ---------- */
  const YES = /^(yes|yeah|yep|yup|ok|okay|send|send it|sure|do it|go ahead|haan|ha|han|houdu|howdu|ಹೌದು|ಹಾ|ಹಾಂ|ಕಳುಹಿಸು|ಸರಿ)\b/i;
  const NO = /^(no|nope|cancel|don'?t|stop|illa|beda|ಬೇಡ|ಇಲ್ಲ)\b/i;
  let waitingSend = null;
  function openChat(p) {
    if (p.kind === "ig") {
      if (AJ.instagram) return AJ.instagram(p.ig, p.text);
      try { navigator.clipboard && navigator.clipboard.writeText(p.text).catch(() => {}); } catch {}
      AJ.open("https://ig.me/m/" + encodeURIComponent(p.ig)); return false;
    }
    return AJ.whatsapp(p.phone, p.text);
  }
  function sendNow(p) {
    const where = p.kind === "ig" ? "Instagram" : "WhatsApp";
    if (AJ.autoSendOn && !AJ.autoSendOn() && AJ.openAutoSendSettings) {
      waitingSend = {p, at: Date.now()};
      const m = `One-time step so I can press Send for you: in this list tap “JARVIS auto send” and switch it on, then come back. I'll send it to ${p.name} straight away.`;
      say(m); speak("One time step. Switch on JARVIS auto send, then come back, and I will send it.", "en-IN");
      setTimeout(() => { try { AJ.openAutoSendSettings(); } catch {} }, 2500);
      return;
    }
    const auto = openChat(p);
    remember("event", `${where} to ${p.name}: ${p.text} (${auto ? "sent" : "opened"})`);
    const m = auto ? `Sending to ${p.name} on ${where}.` : p.kind === "ig" && !AJ.instagram ? `I opened Instagram with ${p.name}. The message is copied, paste it and tap send. Install the new JARVIS app so I can send it myself.` : `I opened the chat with ${p.name}. Tap send.`;
    say(m); speak(m, "en-IN");
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "visible" || !waitingSend) return;
    const w = waitingSend; waitingSend = null;
    if (Date.now() - w.at > 5 * 60000) return;
    setTimeout(() => {
      if (AJ.autoSendOn && AJ.autoSendOn()) { say("Thank you! Auto send is on. Sending now."); sendNow(w.p); return; }
      const m = "Auto send is still off. If the switch was grey: say “open app info”, tap the three dots at the top, choose “Allow restricted settings”, then switch on JARVIS auto send. For now I opened the chat, tap send.";
      say(m); speak("Auto send is still off. For now I opened the chat, please tap send.", "en-IN");
      openChat(w.p);
    }, 700);
  });
  const _aa = appAction;
  appAction = function (o, action, reply, lang) {
    if (AJ && (action === "instagram" || action === "whatsapp")) {
      const c = findContact(o.target), msg = String(o.message || "hi").trim() || "hi";
      if (action === "instagram") {
        if (!c || !c.ig) return {reply: `I don't know ${o.target}'s Instagram username yet. Say: save ${o.target}'s Instagram as, and then the username.`, opened: true};
        pendingSend = {kind: "ig", name: c.name, ig: c.ig.replace(/^@/, ""), text: msg, until: Date.now() + 25000};
        return {reply: `Should I send "${msg}" to ${c.name} on Instagram? Say yes or no.`, opened: true};
      }
      if (!c || phone(c).length < 11) return {reply: `I couldn't find a phone number for ${o.target}. Say “sync my contacts” and tap Allow.`, opened: true};
    }
    return _aa.apply(this, arguments);
  };

  /* laptop: use the chosen voice */
  const _pick = pickVoice;
  pickVoice = function (lang) {
    const want = store.get("jarvis.voice", "");
    if (want && !String(lang).startsWith("kn")) { if (!voices.length) loadVoices(); const v = voices.find(x => x.name === want); if (v) return v; }
    return _pick.apply(this, arguments);
  };

  HELP.splice(5, 0, ["📇 CONTACTS", AJ ? "Say “sync my contacts” and tap Allow: then “send Rahul hi on WhatsApp” or “call mom” works for anyone in your phone. “Save Rahul's Instagram as rahul underscore 123” saves an Instagram ID. “Add contact Rahul 98450 12345” saves a new number."
    : "CONTACTS → IMPORT CONTACTS FILE (contacts.google.com → Export → vCard): then “send Rahul hi on WhatsApp” works for anyone. “Save Rahul's Instagram as rahul underscore 123”."],
    ["🗣️ VOICE", "“Change your voice”: I switch to another female voice and remember it."]);
  window.JARVIS_BOOK = {add: saveBook, get list() { return book; }};
})();
