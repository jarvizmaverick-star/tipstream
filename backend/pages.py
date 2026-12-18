"""Inline HTML pages: public tip page and TikTok Live Studio / OBS overlays."""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&'
         'family=Plus+Jakarta+Sans:wght@400;500;700&display=swap" rel="stylesheet">')

COMMON_JS = r"""
const rp = n => 'Rp ' + Number(n||0).toLocaleString('id-ID');
const H = {left:'flex-start',center:'center',right:'flex-end'}, V = {top:'flex-start',center:'center',bottom:'flex-end'};
function align(c){ document.body.style.justifyContent = H[c.align_h] || 'center'; document.body.style.alignItems = V[c.align_v] || 'center'; }
const esc = s => String(s||'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let actx;
function tone(f0, f1, dur, vol, delay){
  try{
    actx = actx || new (window.AudioContext||window.webkitAudioContext)();
    const t = actx.currentTime + (delay||0);
    const o = actx.createOscillator(), o2 = actx.createOscillator(), g = actx.createGain();
    o.type='sine'; o2.type='triangle';
    o.frequency.setValueAtTime(f0,t); o.frequency.exponentialRampToValueAtTime(f1,t+dur*0.6);
    o2.frequency.setValueAtTime(f0*2,t); o2.frequency.exponentialRampToValueAtTime(f1*2,t+dur*0.6);
    const g2 = actx.createGain(); g2.gain.value = 0.18;
    g.gain.setValueAtTime(0.0001,t); g.gain.exponentialRampToValueAtTime(vol,t+0.008);
    g.gain.exponentialRampToValueAtTime(0.0001,t+dur);
    o.connect(g); o2.connect(g2); g2.connect(g); g.connect(actx.destination);
    o.start(t); o2.start(t); o.stop(t+dur+0.02); o2.stop(t+dur+0.02);
  }catch(e){}
}
"""

TIP_PAGE = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Kirim Tip</title>""" + FONTS + r"""
<style>
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
body{font-family:'Plus Jakarta Sans',sans-serif;color:#F2F2F2;min-height:100vh;background:#050505;
background-image:radial-gradient(120% 70% at 10% 0%,#2a2a2a 0%,transparent 55%),radial-gradient(90% 60% at 100% 100%,#1d1d1d 0%,transparent 60%);}
.wrap{max-width:440px;margin:0 auto;padding:40px 20px 48px}
.badge{display:inline-flex;gap:8px;align-items:center;font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:#808080}
.dot{width:8px;height:8px;border-radius:9px;background:#fff;box-shadow:0 0 12px #fff;animation:pulse 1.6s infinite}
@keyframes pulse{50%{opacity:.35}}
h1{font-family:Outfit;font-weight:800;font-size:40px;line-height:1.05;margin:16px 0 8px;letter-spacing:-.02em}
.greet{color:#a3a3a3;font-size:15px;line-height:1.5}
.card{margin-top:28px;background:rgba(23,23,23,.72);backdrop-filter:blur(24px);-webkit-backdrop-filter:blur(24px);
border:1px solid #262626;border-radius:24px;padding:24px;animation:rise .35s ease-out both}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
label{display:block;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#808080;margin:18px 0 8px}
label:first-child{margin-top:0}
input,textarea{width:100%;background:#0d0d0d;border:1px solid #262626;border-radius:16px;color:#F2F2F2;
font:500 16px 'Plus Jakarta Sans';padding:16px;outline:none;transition:border-color .2s}
input:focus,textarea:focus{border-color:#8a8a8a}
textarea{resize:none;height:92px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{border:1px solid #333;background:transparent;color:#EAEAEA;border-radius:999px;padding:10px 16px;font:600 14px Outfit;cursor:pointer;transition:all .2s}
.chip.on{background:#fff;color:#000;border-color:#fff}
.btn{width:100%;margin-top:24px;border:0;border-radius:999px;padding:18px;font:800 17px Outfit;letter-spacing:.02em;cursor:pointer;
background:linear-gradient(135deg,#fff 0%,#cfcfcf 100%);color:#000;transition:transform .12s}
.btn:active{transform:scale(.97)} .btn:disabled{opacity:.5}
.ghost{background:transparent;color:#d4d4d4;border:1px solid #333;margin-top:12px}
.err{color:#c98d8d;font-size:14px;margin-top:12px;min-height:18px}
.qr{background:#fff;border-radius:20px;padding:14px;margin:8px auto 0;width:100%;max-width:300px}
.qr img{width:100%;display:block}
.total{font-family:Outfit;font-weight:800;font-size:34px;text-align:center;margin-top:18px}
.muted{color:#808080;font-size:13px;text-align:center;line-height:1.5;margin-top:6px}
.timer{font:600 14px Outfit;text-align:center;margin-top:10px;color:#d4d4d4}
.state{text-align:center;padding:16px 0}
.ring{width:64px;height:64px;border-radius:99px;border:2px solid #333;border-top-color:#fff;margin:8px auto 20px;animation:spin 1s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.big{font:800 26px Outfit;margin-bottom:8px}
.cnt{text-align:right;font-size:12px;color:#808080;margin-top:6px}
.mhint{font-size:12px;color:#a39171;margin-top:6px;display:none}
.pv{margin-top:20px}
.pvl{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:#808080;margin-bottom:8px}
.pvb{padding:16px 18px;text-align:center;border:1px solid rgba(255,255,255,.14);transition:all .2s}
.pvb .a{font:800 26px Outfit;line-height:1}
.pvb .t{font:600 14px Outfit;margin-top:6px;line-height:1.3}
.pvb .m{font-size:13px;opacity:.85;margin-top:6px;line-height:1.4;word-break:break-word}
.foot{text-align:center;color:#4a4a4a;font-size:12px;margin-top:28px;letter-spacing:.1em}
.kw{display:none}
.kh{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:14px}
.kt{font:800 20px Outfit}
.ka{color:#a3a3a3;font-size:13px;text-decoration:none}
.ki{display:flex;gap:12px;align-items:center;padding:10px;margin:0 -10px;border-radius:16px;text-decoration:none;color:inherit;transition:background .2s}
.ki:hover,.ki:active{background:rgba(255,255,255,.05)}
.kth{width:56px;height:56px;border-radius:12px;background:#111 center/cover no-repeat;flex-shrink:0;border:1px solid #262626}
.kn{font:700 15px Outfit;line-height:1.2}
.kc{color:#8a8a8a;font-size:12px;margin-top:3px;line-height:1.35;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden}
.kp{font:800 14px Outfit;margin-left:auto;white-space:nowrap;padding-left:8px}
</style></head><body><div class="wrap">
<div class="badge"><span class="dot"></span>Live Tipping</div>
<h1 id="name">…</h1><p class="greet" id="greet"></p>
<a class="chip" id="kjump" href="#konten" style="display:none;margin-top:16px;text-decoration:none" data-testid="tip-content-shortcut">Konten Berbayar ↓</a>
<div class="card" id="card"><div class="state"><div class="ring"></div></div></div>
<div class="card kw" id="konten" data-testid="tip-content-window"></div>
<div class="foot">PEMBAYARAN VIA QRIS · DIVERIFIKASI MANUAL</div>
</div>
<script>""" + COMMON_JS + r"""
const card = document.getElementById('card');
let P, amount = 0, tip, timerInt, pollInt;
const click = () => tone(520, 760, .12, .25);
async function j(url, opt){ const r = await fetch(url, opt || {}); const d = await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(typeof d.detail==='string'?d.detail:'Terjadi kesalahan'); return d; }
async function init(){
  try{ P = await j('/api/public/profile'); }catch(e){ card.innerHTML='<div class="state"><div class="big">Creator tidak ditemukan</div></div>'; return; }
  document.getElementById('name').textContent = P.creator_name;
  document.getElementById('greet').textContent = P.greeting;
  document.title = 'Tip untuk ' + P.creator_name;
  konten();
  if(!P.qris_ready){ card.innerHTML='<div class="state"><div class="big">Belum siap</div><p class="muted">Creator belum mengatur QRIS.</p></div>'; return; }
  form();
}
async function konten(){
  try{
    const D = await j('/api/public/contents'); if(!D.contents.length) return;
    const k = document.getElementById('konten'), list = D.contents.slice(0, 4);
    k.innerHTML = `<div class="kh"><div class="kt">Konten Berbayar</div><a class="ka" href="/api/konten" data-testid="tip-content-see-all">Lihat semua (${D.contents.length}) →</a></div>` +
      list.map(c => `<a class="ki" href="/api/konten?c=${encodeURIComponent(c.id)}" data-testid="tip-content-item-${c.id}">
      <div class="kth" style="${c.thumbnail_id ? `background-image:url('/api/media/${c.thumbnail_id}')` : ''}"></div>
      <div style="min-width:0"><div class="kn">${esc(c.title)}</div><div class="kc">${esc(c.caption)}</div></div><div class="kp">${rp(c.price)}</div></a>`).join('') +
      `<a class="btn ghost" href="/api/konten" style="display:block;text-align:center;text-decoration:none;margin-top:16px" data-testid="tip-content-open-button">Buka Toko Konten</a>`;
    k.style.display = 'block'; document.getElementById('kjump').style.display = 'inline-block';
  }catch(e){}
}
function form(){
  card.style.animation='none'; card.offsetHeight; card.style.animation='';
  card.innerHTML = `<label>Nama kamu</label><input id="f-name" maxlength="30" placeholder="Nama atau username" data-testid="tip-name-input">
  <label>Nominal</label><div class="chips" id="chips">${P.presets.map(p=>`<button class="chip" data-v="${p}" data-testid="tip-preset-${p}">${rp(p).replace('Rp ','')}</button>`).join('')}</div>
  <input id="f-amount" inputmode="numeric" style="margin-top:10px" placeholder="Nominal lain (min ${rp(P.min_amount)})" data-testid="tip-amount-input">
  ${P.message.enabled ? `<label>${esc(P.message.label)}</label><textarea id="f-msg" maxlength="${P.message.max_length}" placeholder="${esc(P.message.placeholder)}" data-testid="tip-message-input"></textarea>
  <div class="cnt" id="cnt" data-testid="tip-message-counter">0/${P.message.max_length}</div>
  <div class="mhint" id="mhint" data-testid="tip-message-min-hint">Pesan kustom tampil untuk tip minimal ${rp(P.message.min_amount)}</div>` : ''}
  <div class="pv" data-testid="tip-alert-preview"><div class="pvl">Begini tampilannya di live</div><div class="pvb" id="pvb"></div></div>
  <button class="btn" id="go" data-testid="tip-submit-button">Lanjut Bayar</button><div class="err" id="err" data-testid="tip-error"></div>`;
  const amt = document.getElementById('f-amount');
  document.querySelectorAll('.chip').forEach(c => c.onclick = () => { click();
    document.querySelectorAll('.chip').forEach(x=>x.classList.remove('on')); c.classList.add('on');
    amount = +c.dataset.v; amt.value = amount.toLocaleString('id-ID'); });
  amt.oninput = () => { const v = amt.value.replace(/\D/g,''); amount = +v; amt.value = v ? (+v).toLocaleString('id-ID') : '';
    document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on', +x.dataset.v===amount)); };
  document.getElementById('go').onclick = submit;
  const msg = document.getElementById('f-msg');
  if(msg) msg.oninput = () => { document.getElementById('cnt').textContent = `${msg.value.length}/${P.message.max_length}`; preview(); };
  document.getElementById('f-name').oninput = preview;
  document.querySelectorAll('.chip').forEach(c => c.addEventListener('click', preview));
  amt.addEventListener('input', preview);
  preview();
}
function preview(){
  const a = P.alert, b = document.getElementById('pvb'); if(!b) return;
  const er = document.getElementById('err'); if(er) er.textContent = '';
  const name = (document.getElementById('f-name').value.trim() || 'Kamu');
  const msgEl = document.getElementById('f-msg'); const msg = msgEl ? msgEl.value.trim() : '';
  const okMsg = msg && amount >= P.message.min_amount;
  const hint = document.getElementById('mhint'); if(hint) hint.style.display = (msg && !okMsg) ? 'block' : 'none';
  const am = Math.max(amount, P.min_amount);
  const title = esc(a.template).replace(/\{name\}/g, `<b>${esc(name)}</b>`).replace(/\{amount\}/g, rp(am)).replace(/\{message\}/g, okMsg ? esc(msg) : '');
  b.style.background = `linear-gradient(135deg, ${a.bg_from}, ${a.bg_to})`; b.style.color = a.text_color; b.style.borderRadius = Math.min(a.radius, 28) + 'px';
  b.innerHTML = `<div class="a" style="color:${a.accent_color}">${rp(am)}</div><div class="t">${title}</div>` +
    (a.show_message && okMsg && !a.template.includes('{message}') ? `<div class="m">“${esc(msg)}”</div>` : '') +
    (amount && amount < a.min_amount ? `<div class="m" style="opacity:.6">Alert tampil untuk tip minimal ${rp(a.min_amount)}</div>` : '');
}
async function submit(){
  const err = document.getElementById('err'), btn = document.getElementById('go');
  const name = document.getElementById('f-name').value.trim(), msgEl = document.getElementById('f-msg'), message = msgEl ? msgEl.value.trim() : '';
  if(!name) return err.textContent='Isi nama kamu dulu ya';
  if(amount < P.min_amount) return err.textContent='Minimal tip ' + rp(P.min_amount);
  if(message && amount < P.message.min_amount) return err.textContent='Pesan kustom hanya untuk tip minimal ' + rp(P.message.min_amount) + '. Naikkan nominal atau kosongkan pesan.';
  click(); btn.disabled = true; btn.textContent='Membuat QRIS…';
  try{ const d = await j('/api/public/tips',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,amount,message})});
    tip = d.tip; showQr(d); }
  catch(e){ err.textContent = e.message; btn.disabled=false; btn.textContent='Lanjut Bayar'; }
}
function showQr(d){
  card.style.animation='none'; card.offsetHeight; card.style.animation='';
  card.innerHTML = `<p class="muted" style="margin:0 0 10px">Scan dengan e-wallet / m-banking apa saja</p>
  <div class="qr"><img src="${d.qr}" alt="QRIS" data-testid="tip-qris-image"></div>
  <div class="total" data-testid="tip-total">${rp(tip.total)}</div>
  <p class="muted">Bayar <b>tepat</b> sesuai nominal (termasuk kode unik ${tip.unique_code}) agar mudah diverifikasi.<br>${esc(d.merchant)}</p>
  <div class="timer" id="timer"></div>
  <button class="btn" id="paid" data-testid="tip-paid-button">Saya sudah bayar</button>
  <div class="err" id="paid-err" data-testid="tip-paid-error"></div>
  <button class="btn ghost" id="back" data-testid="tip-cancel-button">Batal</button>`;
  const end = new Date(d.expires_at).getTime();
  const tick = () => { const s = Math.max(0, Math.floor((end-Date.now())/1000));
    const el = document.getElementById('timer'); if(!el) return;
    el.textContent = s ? `Berlaku ${String(Math.floor(s/60)).padStart(2,'0')}:${String(s%60).padStart(2,'0')}` : 'Waktu QRIS habis. Kalau kamu sudah bayar, tetap tekan "Saya sudah bayar".';
    el.setAttribute('data-expired', s ? '0' : '1');
    if(!s) clearInterval(timerInt); };
  tick(); timerInt = setInterval(tick, 1000);
  document.getElementById('back').onclick = () => { clearInterval(timerInt); amount = 0; form(); };
  const paid = document.getElementById('paid'), perr = document.getElementById('paid-err');
  let sending = false;
  paid.onclick = async () => {
    if(sending) return; sending = true; click();
    paid.disabled = true; paid.textContent = 'Mengirim konfirmasi…'; perr.textContent = '';
    const ctrl = new AbortController(); const to = setTimeout(() => ctrl.abort(), 15000);
    try{
      const d = await j(`/api/public/tips/${tip.id}/paid`, {method:'POST', signal: ctrl.signal});
      clearTimeout(to); clearInterval(timerInt);
      if(d.status === 'approved' || d.status === 'rejected') return done(d.status === 'approved');
      waiting();
    }catch(e){
      clearTimeout(to);
      perr.textContent = (e.name === 'AbortError' ? 'Koneksi lambat.' : (e.message && e.message !== 'Failed to fetch' && e.message !== 'Terjadi kesalahan' ? e.message : 'Gagal terhubung.')) + ' Tekan tombol lagi untuk mencoba ulang — aman diulang, tip tidak akan dobel.';
      paid.disabled = false; paid.textContent = 'Coba lagi: Saya sudah bayar';
      perr.scrollIntoView({behavior:'smooth', block:'center'});
    }finally{ sending = false; }
  };
}
function waiting(){
  card.innerHTML = `<div class="state" data-testid="tip-waiting-state"><div class="ring"></div><div class="big">Menunggu verifikasi</div>
  <p class="muted">Creator sedang mengecek mutasi. Tip kamu akan muncul di live setelah disetujui.</p></div>`;
  pollInt = setInterval(async () => { try{ const s = await j(`/api/public/tips/${tip.id}`);
    if(s.status==='approved'||s.status==='rejected'){ clearInterval(pollInt); done(s.status==='approved'); } }catch(e){} }, 3000);
}
function done(ok){
  if(ok){ tone(523,540,.35,.3); tone(784,800,.5,.25,.12); }
  card.innerHTML = `<div class="state" data-testid="tip-result-state"><div class="big">${ok?'Terima kasih!':'Tip ditolak'}</div>
  <p class="muted">${ok?'Tip kamu sudah dikonfirmasi dan tampil di live.':'Pembayaran tidak ditemukan. Hubungi creator jika kamu sudah membayar.'}</p>
  <button class="btn" id="again" data-testid="tip-again-button">Kirim tip lagi</button></div>`;
  document.getElementById('again').onclick = () => { amount = 0; form(); };
}
init();
</script></body></html>"""


ALERT_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>Tip Alert</title>""" + FONTS + r"""
<style>
html,body{margin:0;background:transparent;overflow:hidden;height:100%}
body{display:flex;align-items:center;justify-content:center;box-sizing:border-box;padding:32px;font-family:'Plus Jakarta Sans',sans-serif}
#wrap{opacity:0;max-width:86vw}
#idle{display:flex;flex-direction:column;align-items:center;gap:14px}
.i-float{animation:iFloat 2.4s ease-in-out infinite}
.i-pulse{animation:iPulse 1.6s ease-in-out infinite}
.i-shake{animation:iShake 2.2s ease-in-out infinite}
.i-wiggle{animation:iWiggle 1.8s ease-in-out infinite}
.i-bounce{animation:iBounce 1.4s cubic-bezier(.3,0,.4,1) infinite}
.i-swing{animation:iSwing 2.6s ease-in-out infinite;transform-origin:50% 0}
.i-glow #box,.i-glow #aimg{animation:iGlow 1.8s ease-in-out infinite}
@keyframes iFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-12px)}}
@keyframes iPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.05)}}
@keyframes iShake{0%,60%,100%{transform:translateX(0)}65%{transform:translateX(-8px)}70%{transform:translateX(8px)}75%{transform:translateX(-6px)}80%{transform:translateX(6px)}85%{transform:translateX(-3px)}90%{transform:translateX(3px)}}
@keyframes iWiggle{0%,100%{transform:rotate(0)}25%{transform:rotate(-2.5deg)}75%{transform:rotate(2.5deg)}}
@keyframes iBounce{0%,100%{transform:translateY(0)}30%{transform:translateY(-18px)}50%{transform:translateY(0)}65%{transform:translateY(-6px)}80%{transform:translateY(0)}}
@keyframes iSwing{0%,100%{transform:rotate(0)}25%{transform:rotate(3deg)}75%{transform:rotate(-3deg)}}
@keyframes iGlow{0%,100%{filter:drop-shadow(0 12px 30px rgba(0,0,0,.35)) drop-shadow(0 0 0 rgba(255,255,255,0))}50%{filter:drop-shadow(0 12px 30px rgba(0,0,0,.35)) drop-shadow(0 0 18px rgba(255,255,255,.65))}}
#aimg{display:none;object-fit:contain;max-height:60vh;filter:drop-shadow(0 12px 30px rgba(0,0,0,.35))}
#box{max-width:86vw;min-width:320px;padding:28px 36px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.45);border:1px solid rgba(255,255,255,.14)}
.amt{font-family:Outfit;font-weight:800;font-size:56px;letter-spacing:-.02em;line-height:1}
.ttl{font-family:Outfit;font-weight:600;font-size:26px;margin-top:12px;line-height:1.25}
.msg{font-size:20px;margin-top:12px;opacity:.85;line-height:1.4}
.show.pop{animation:popIn .45s cubic-bezier(.2,1.4,.4,1) forwards}
.show.slide{animation:slideIn .45s ease-out forwards}
.show.fade{animation:fadeIn .45s ease-out forwards}
.hide{animation:fadeOut .4s ease-in forwards}
@keyframes popIn{from{opacity:0;transform:scale(.6)}to{opacity:1;transform:scale(1)}}
@keyframes slideIn{from{opacity:0;transform:translateY(60px)}to{opacity:1;transform:none}}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
@keyframes fadeOut{from{opacity:1}to{opacity:0;transform:scale(.96)}}
</style></head><body><div id="wrap"><div id="idle"><img id="aimg" alt=""><div id="box"></div></div></div>
<script>""" + COMMON_JS + r"""
const key = new URLSearchParams(location.search).get('key');
const box = document.getElementById('box'), wrap = document.getElementById('wrap'), aimg = document.getElementById('aimg');
const preload = {};
function soundSrc(c){ return c.sound_source === 'custom' && c.sound_id ? `/api/media/${c.sound_id}` : `/api/sounds/${c.sound_preset || 'milky'}.wav`; }
function warm(c){ if(c.image_id && !preload[c.image_id]){ const i = new Image(); i.src = `/api/media/${c.image_id}`; preload[c.image_id] = i; }
  const s = soundSrc(c); if(!preload[s]){ const a = new Audio(); a.preload = 'auto'; a.src = s; preload[s] = a; } }
let cursor = null, queue = [], busy = false, cfg = null, seen = new Set();
async function poll(){
  try{
    const r = await fetch(`/api/overlay/data/alerts?key=${encodeURIComponent(key)}&after=${encodeURIComponent(cursor||'9')}`);
    const d = await r.json(); cfg = d.config; align(cfg); warm(cfg);
    if(cursor === null){ cursor = d.server_time; return; }
    d.alerts.forEach(a => { if(!seen.has(a.id)){ seen.add(a.id); queue.push(a); } cursor = a.approved_at > cursor ? a.approved_at : cursor; });
    next();
  }catch(e){}
}
function next(){
  if(busy || !queue.length || !cfg) return;
  busy = true; const a = queue.shift(), c = cfg;
  const title = esc(c.template).replace(/\{name\}/g, `<b>${esc(a.name)}</b>`).replace(/\{amount\}/g, rp(a.amount)).replace(/\{message\}/g, esc(a.message));
  const bg = c.show_bg !== false;
  box.style.background = bg ? `linear-gradient(135deg, ${c.bg_from}, ${c.bg_to})` : 'transparent';
  box.style.border = bg ? '' : 'none'; box.style.boxShadow = bg ? '' : 'none';
  box.style.textShadow = bg ? '' : '0 2px 12px rgba(0,0,0,.75), 0 0 2px rgba(0,0,0,.9)';
  box.style.color = c.text_color; box.style.borderRadius = c.radius + 'px';
  box.innerHTML = `<div class="amt" style="color:${c.accent_color}">${rp(a.amount)}</div><div class="ttl">${title}</div>` +
    (c.show_message && a.message && !c.template.includes('{message}') ? `<div class="msg">“${esc(a.message)}”</div>` : '');
  if(c.image_id){ aimg.src = `/api/media/${c.image_id}`; aimg.style.width = c.image_size + 'px'; aimg.style.display = 'block'; } else { aimg.style.display = 'none'; aimg.removeAttribute('src'); }
  const idle = document.getElementById('idle'); idle.className = '';
  wrap.className = 'show ' + c.animation;
  const idleT = setTimeout(() => { if(c.idle_anim && c.idle_anim !== 'none') idle.className = 'i-' + c.idle_anim; }, 480);
  if(c.sound){ const v = Math.max(0.01, Math.min(1, c.volume));
    try{ const au = new Audio(soundSrc(c)); au.volume = v; au.play().catch(() => { tone(523,540,.35,v*.5); tone(784,800,.55,v*.45,.12); }); }catch(e){} }
  setTimeout(() => { clearTimeout(idleT); wrap.className = 'hide'; setTimeout(() => { busy = false; next(); }, 450); }, Math.max(2, c.duration) * 1000);
}
poll(); setInterval(poll, 2000);
</script></body></html>"""


GOAL_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>Goal</title>""" + FONTS + r"""
<style>
html,body{margin:0;background:transparent;overflow:hidden;height:100%}
body{display:flex;align-items:flex-start;justify-content:center;padding:32px;font-family:'Plus Jakarta Sans',sans-serif;box-sizing:border-box}
#g{position:relative;width:min(640px,100%);box-sizing:border-box;padding:20px 24px 16px;border:1px solid rgba(255,255,255,.14);box-shadow:0 12px 40px rgba(0,0,0,.35);animation:fadeIn .45s ease-out}
@keyframes fadeIn{from{opacity:0}}
.row{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.t{font-family:Outfit;font-weight:800;font-size:24px}
.p{font-family:Outfit;font-weight:600;font-size:20px}
.wrap{position:relative;margin:14px 0 6px}
.track{height:18px;border-radius:99px;background:rgba(255,255,255,.12);overflow:hidden}
.bar{height:100%;border-radius:99px;width:0;transition:width .8s cubic-bezier(.2,.8,.2,1)}
.mk{position:absolute;top:-4px;width:2px;height:26px;border-radius:2px;transform:translateX(-1px);background:rgba(255,255,255,.35);transition:background .3s}
.mk.hit{background:currentColor;box-shadow:0 0 10px currentColor}
.mk i{position:absolute;top:-7px;left:50%;width:10px;height:10px;border-radius:9px;transform:translateX(-50%);background:inherit;border:2px solid rgba(0,0,0,.5)}
.labels{position:relative;height:18px;margin-bottom:6px}
.lb{position:absolute;transform:translateX(-50%);font-size:12px;white-space:nowrap;opacity:.55;font-weight:600}
.lb.hit{opacity:1}
.n{font-size:16px;opacity:.85}
#cel{position:fixed;inset:0;pointer-events:none;display:flex;align-items:center;justify-content:center}
.banner{font-family:Outfit;font-weight:800;padding:14px 26px;border-radius:999px;background:#fff;color:#000;font-size:22px;box-shadow:0 10px 40px rgba(0,0,0,.4);
animation:ban 3.2s cubic-bezier(.2,1.3,.4,1) forwards;text-align:center}
.banner small{display:block;font:600 13px 'Plus Jakarta Sans';letter-spacing:.18em;opacity:.6;margin-bottom:2px}
@keyframes ban{0%{opacity:0;transform:scale(.5)}12%{opacity:1;transform:scale(1)}85%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(.9)}}
.cf{position:fixed;top:50%;left:50%;width:8px;height:14px;border-radius:2px;animation:cf 1.6s ease-out forwards}
@keyframes cf{0%{opacity:1;transform:translate(0,0) rotate(0)}100%{opacity:0;transform:translate(var(--x),var(--y)) rotate(var(--r))}}
#g.glow{animation:glow 1.4s ease-out}
@keyframes glow{0%{box-shadow:0 0 0 0 rgba(255,255,255,.7)}100%{box-shadow:0 0 0 30px rgba(255,255,255,0)}}
</style></head><body><div id="g"><div class="row"><div class="t" id="t"></div><div class="p" id="p"></div></div>
<div class="wrap"><div class="track"><div class="bar" id="bar"></div></div><div id="mks"></div></div>
<div class="labels" id="lbs"></div><div class="n" id="n"></div></div><div id="cel"></div>
<script>""" + COMMON_JS + r"""
const key = new URLSearchParams(location.search).get('key');
let prev = null, testAt = null, cfg = null;
function confetti(){
  const cols = ['#FFFFFF','#D4D4D4','#8A8A8A','#F2F2F2','#5C5C5C'];
  for(let i=0;i<70;i++){
    const e = document.createElement('div'); e.className='cf';
    const a = Math.random()*Math.PI*2, d = 180 + Math.random()*320;
    e.style.setProperty('--x', Math.cos(a)*d+'px'); e.style.setProperty('--y', Math.sin(a)*d+'px');
    e.style.setProperty('--r', (Math.random()*720-360)+'deg'); e.style.background = cols[i%cols.length];
    e.style.animationDelay = (Math.random()*.15)+'s';
    document.body.appendChild(e); setTimeout(()=>e.remove(), 1900);
  }
}
const celQ = []; let celBusy = false;
function celebrate(title, label){ celQ.push([title,label]); runCel(); }
function runCel(){
  if(celBusy || !celQ.length) return; celBusy = true;
  const [title,label] = celQ.shift();
  if(cfg && cfg.sound){ tone(659,670,.3,.3); tone(880,890,.35,.28,.12); tone(1175,1190,.6,.22,.26); }
  confetti(); const g = document.getElementById('g'); g.classList.remove('glow'); void g.offsetWidth; g.classList.add('glow');
  document.getElementById('cel').innerHTML = `<div class="banner"><small>${esc(title)}</small>${esc(label)}</div>`;
  setTimeout(()=>{ document.getElementById('cel').innerHTML=''; celBusy=false; runCel(); }, 3300);
}
async function poll(){
  try{
    const d = await (await fetch(`/api/overlay/data/goal?key=${encodeURIComponent(key)}`)).json(); const c = d.config; cfg = c; align(c);
    const pct = c.target ? Math.min(100, d.current / c.target * 100) : 0;
    const g = document.getElementById('g');
    g.style.background = `linear-gradient(135deg, ${c.bg_from}, ${c.bg_to})`; g.style.color = c.text_color; g.style.borderRadius = c.radius + 'px';
    document.getElementById('t').textContent = c.title;
    document.getElementById('p').textContent = c.show_percent ? Math.floor(pct) + '%' : '';
    const bar = document.getElementById('bar'); bar.style.width = pct + '%';
    bar.style.background = `linear-gradient(90deg, ${c.bar_from}, ${c.bar_to})`;
    document.getElementById('n').textContent = `${rp(d.current)} / ${rp(c.target)}`;
    const ms = (c.milestones||[]).filter(m => m.amount < c.target);
    document.getElementById('mks').innerHTML = ms.map(m => { const l = m.amount/c.target*100;
      return `<div class="mk ${d.current>=m.amount?'hit':''}" style="left:${l}%"><i></i></div>`; }).join('');
    document.getElementById('lbs').innerHTML = ms.map(m => { const l = Math.min(92, Math.max(8, m.amount/c.target*100));
      return `<div class="lb ${d.current>=m.amount?'hit':''}" style="left:${l}%">${esc(m.label || rp(m.amount))}</div>`; }).join('');
    if(c.celebrate && prev !== null){
      ms.forEach(m => { if(prev < m.amount && d.current >= m.amount) celebrate('MILESTONE TERCAPAI', m.label || rp(m.amount)); });
      if(prev < c.target && d.current >= c.target) celebrate('GOAL TERCAPAI', c.title);
    }
    if(testAt !== null && d.test_at && d.test_at !== testAt) celebrate('MILESTONE TERCAPAI', (ms[0] && ms[0].label) || 'Tes perayaan');
    prev = d.current; testAt = d.test_at || '';
  }catch(e){}
}
poll(); setInterval(poll, 3000);
</script></body></html>"""


QR_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>QR Tip</title>""" + FONTS + r"""
<style>
html,body{margin:0;background:transparent;overflow:hidden;height:100%}
body{display:flex;align-items:flex-end;justify-content:flex-end;padding:32px;font-family:'Plus Jakarta Sans',sans-serif;box-sizing:border-box}
#q{display:inline-flex;flex-direction:column;align-items:center;padding:18px 18px 16px;border:1px solid rgba(255,255,255,.14);
box-shadow:0 12px 40px rgba(0,0,0,.35);opacity:0;animation:fadeIn .45s ease-out forwards}
#q.float{animation:fadeIn .45s ease-out forwards, float 4s ease-in-out .45s infinite}
@keyframes fadeIn{to{opacity:1}}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
.t{font-family:Outfit;font-weight:800;font-size:22px;margin-bottom:12px;text-align:center}
.img{border-radius:14px;overflow:hidden;line-height:0}
.img img{display:block}
.s{font-size:13px;opacity:.75;margin-top:10px;text-align:center;letter-spacing:.04em}
.l{font-size:11px;opacity:.55;margin-top:4px;text-align:center}
</style></head><body><div id="q"><div class="t" id="t"></div><div class="img"><img id="img" alt="QR"></div>
<div class="s" id="s"></div><div class="l" id="l"></div></div>
<script>""" + COMMON_JS + r"""
const key = new URLSearchParams(location.search).get('key');
const link = location.origin + '/api/tip';
let last = '';
async function poll(){
  try{
    const d = await (await fetch(`/api/overlay/data/qr?key=${encodeURIComponent(key)}`)).json(); const c = d.config;
    const sig = JSON.stringify(c); if(sig === last) return; last = sig; align(c);
    const q = document.getElementById('q');
    q.className = c.float_anim ? 'float' : '';
    q.style.background = `linear-gradient(135deg, ${c.bg_from}, ${c.bg_to})`; q.style.color = c.text_color; q.style.borderRadius = c.radius + 'px';
    document.getElementById('t').textContent = c.title;
    document.getElementById('s').textContent = c.subtitle;
    document.getElementById('l').textContent = c.show_link ? link.replace(/^https?:\/\//,'') : '';
    const img = document.getElementById('img'); img.style.width = img.style.height = c.size + 'px';
    img.src = `/api/qr?scale=12&data=${encodeURIComponent(link)}&dark=${encodeURIComponent(c.qr_dark)}&light=${encodeURIComponent(c.qr_light)}`;
  }catch(e){}
}
poll(); setInterval(poll, 4000);
</script></body></html>"""


TIP_CSS = TIP_PAGE[TIP_PAGE.index("<style>") + 7:TIP_PAGE.index("</style>")]

CONTENT_PAGE = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Konten</title>""" + FONTS + "<style>" + TIP_CSS + r"""
.grid{display:grid;gap:14px;margin-top:24px}
.item{display:flex;gap:14px;background:rgba(23,23,23,.72);border:1px solid #262626;border-radius:20px;padding:12px;cursor:pointer;transition:transform .12s,border-color .2s;animation:rise .35s ease-out both;text-align:left;color:inherit;font:inherit;width:100%}
.item:active{transform:scale(.98)} .item:hover{border-color:#444}
.th{width:92px;height:92px;border-radius:14px;background:#111 center/cover no-repeat;flex-shrink:0}
.it{font:800 17px Outfit;line-height:1.2}
.ic{color:#a3a3a3;font-size:13px;margin-top:4px;line-height:1.4}
.ip{font:800 15px Outfit;margin-top:8px}
.hero{width:100%;aspect-ratio:16/10;border-radius:18px;background:#111 center/cover no-repeat;margin-bottom:16px}
.desc{color:#cfcfcf;font-size:14px;line-height:1.6;white-space:pre-wrap;margin-top:10px}
.back{background:none;border:0;color:#a3a3a3;font:600 14px 'Plus Jakarta Sans';cursor:pointer;margin-bottom:12px;padding:8px 0}
.empty{color:#808080;text-align:center;padding:40px 0}
</style></head><body><div class="wrap">
<div class="badge"><span class="dot"></span>Konten Eksklusif</div>
<h1 id="name">…</h1><p class="greet">Beli konten, bayar via QRIS, lalu kamu diundang ke Google Drive lewat email.</p>
<div id="main"><div class="state"><div class="ring"></div></div></div>
<div class="foot">PEMBAYARAN VIA QRIS · DIVERIFIKASI MANUAL<br><a href="/api/tip" style="color:#808080;display:inline-block;margin-top:10px" data-testid="content-to-tip-link">← Kirim tip</a></div>
</div>
<script>""" + COMMON_JS + r"""
const main = document.getElementById('main');
let D, cur, tip, timerInt, pollInt;
const click = () => tone(520, 760, .12, .25);
const thumb = c => c.thumbnail_id ? `background-image:url('/api/media/${c.thumbnail_id}')` : '';
async function j(url, opt){ const r = await fetch(url, opt || {}); const d = await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(typeof d.detail==='string'?d.detail:'Terjadi kesalahan'); return d; }
async function init(){
  try{ D = await j('/api/public/contents'); }catch(e){ main.innerHTML='<div class="empty">Gagal memuat konten. Muat ulang halaman.</div>'; return; }
  document.getElementById('name').textContent = 'Konten ' + D.creator_name; document.title = 'Konten ' + D.creator_name;
  const pick = D.contents.find(c => c.id === new URLSearchParams(location.search).get('c'));
  pick ? detail(pick) : list();
}
function list(){
  clearInterval(timerInt); clearInterval(pollInt);
  if(!D.contents.length){ main.innerHTML = '<div class="empty" data-testid="content-empty">Belum ada konten.</div>'; return; }
  main.innerHTML = '<div class="grid">' + D.contents.map((c,i) => `<button class="item" data-i="${i}" style="animation-delay:${Math.min(i,6)*40}ms" data-testid="content-item-${c.id}">
    <div class="th" style="${thumb(c)}"></div><div><div class="it">${esc(c.title)}</div><div class="ic">${esc(c.caption)}</div><div class="ip">${rp(c.price)}</div></div></button>`).join('') + '</div>';
  main.querySelectorAll('.item').forEach(b => b.onclick = () => { click(); detail(D.contents[+b.dataset.i]); });
}
function detail(c){
  cur = c; window.scrollTo(0,0);
  main.innerHTML = `<div class="card"><button class="back" id="back" data-testid="content-back-button">← Semua konten</button>
  ${c.thumbnail_id ? `<div class="hero" style="${thumb(c)}"></div>` : ''}
  <div class="big" data-testid="content-detail-title">${esc(c.title)}</div><div class="ic">${esc(c.caption)}</div>
  <div class="desc">${esc(c.description)}</div><div class="total" style="text-align:left">${rp(c.price)}</div>
  ${D.qris_ready ? `<label style="margin-top:20px">Nama kamu</label><input id="f-name" maxlength="30" placeholder="Nama" data-testid="buy-name-input">
  <label>Email Google</label><input id="f-email" type="email" maxlength="120" placeholder="nama@gmail.com" autocapitalize="none" data-testid="buy-email-input">
  <p class="muted" style="text-align:left">Email ini yang akan diundang ke Google Drive. Pastikan benar.</p>
  <button class="btn" id="go" data-testid="buy-submit-button">Beli & Bayar</button><div class="err" id="err" data-testid="buy-error"></div>` : '<p class="muted">Pembayaran belum tersedia.</p>'}</div>`;
  document.getElementById('back').onclick = list;
  const go = document.getElementById('go'); if(go) go.onclick = buy;
}
async function buy(){
  const err = document.getElementById('err'), btn = document.getElementById('go');
  const name = document.getElementById('f-name').value.trim(), email = document.getElementById('f-email').value.trim();
  if(!name) return err.textContent = 'Isi nama kamu dulu ya';
  if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return err.textContent = 'Email tidak valid';
  click(); btn.disabled = true; btn.textContent = 'Membuat QRIS…'; err.textContent = '';
  try{ const d = await j(`/api/public/contents/${cur.id}/buy`, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name, email})}); tip = d.tip; showQr(d); }
  catch(e){ err.textContent = e.message; btn.disabled = false; btn.textContent = 'Beli & Bayar'; }
}
function showQr(d){
  main.innerHTML = `<div class="card"><p class="muted" style="margin:0 0 10px">${esc(cur.title)} · scan dengan e-wallet / m-banking apa saja</p>
  <div class="qr"><img src="${d.qr}" alt="QRIS" data-testid="buy-qris-image"></div>
  <div class="total" data-testid="buy-total">${rp(tip.total)}</div>
  <p class="muted">Bayar <b>tepat</b> sesuai nominal (termasuk kode unik ${tip.unique_code}) agar mudah diverifikasi.<br>${esc(d.merchant)}</p>
  <div class="timer" id="timer"></div>
  <button class="btn" id="paid" data-testid="buy-paid-button">Saya sudah bayar</button>
  <div class="err" id="paid-err" data-testid="buy-paid-error"></div>
  <button class="btn ghost" id="cancel" data-testid="buy-cancel-button">Batal</button></div>`;
  const end = new Date(d.expires_at).getTime();
  const tick = () => { const s = Math.max(0, Math.floor((end-Date.now())/1000)); const el = document.getElementById('timer'); if(!el) return;
    el.textContent = s ? `Berlaku ${String(Math.floor(s/60)).padStart(2,'0')}:${String(s%60).padStart(2,'0')}` : 'Waktu QRIS habis. Kalau kamu sudah bayar, tetap tekan "Saya sudah bayar".';
    if(!s) clearInterval(timerInt); };
  tick(); timerInt = setInterval(tick, 1000);
  document.getElementById('cancel').onclick = () => detail(cur);
  const paid = document.getElementById('paid'), perr = document.getElementById('paid-err'); let sending = false;
  paid.onclick = async () => {
    if(sending) return; sending = true; click(); paid.disabled = true; paid.textContent = 'Mengirim konfirmasi…'; perr.textContent = '';
    const ctrl = new AbortController(); const to = setTimeout(() => ctrl.abort(), 15000);
    try{ const r = await j(`/api/public/tips/${tip.id}/paid`, {method:'POST', signal: ctrl.signal}); clearTimeout(to); clearInterval(timerInt);
      if(r.status === 'approved' || r.status === 'rejected') return done(r.status === 'approved'); waiting(); }
    catch(e){ clearTimeout(to); perr.textContent = (e.name === 'AbortError' ? 'Koneksi lambat.' : 'Gagal terhubung.') + ' Tekan tombol lagi untuk mencoba ulang — aman diulang.';
      paid.disabled = false; paid.textContent = 'Coba lagi: Saya sudah bayar'; perr.scrollIntoView({behavior:'smooth', block:'center'}); }
    finally{ sending = false; }
  };
}
function waiting(){
  main.innerHTML = `<div class="card"><div class="state" data-testid="buy-waiting-state"><div class="ring"></div><div class="big">Menunggu verifikasi</div>
  <p class="muted">Creator sedang mengecek pembayaran kamu untuk <b>${esc(cur.title)}</b>. Halaman ini akan berubah otomatis.</p></div></div>`;
  pollInt = setInterval(async () => { try{ const s = await j(`/api/public/tips/${tip.id}`);
    if(s.status === 'approved' || s.status === 'rejected'){ clearInterval(pollInt); done(s.status === 'approved'); } }catch(e){} }, 3000);
}
function done(ok){
  if(ok){ tone(523,540,.35,.3); tone(784,800,.5,.25,.12); }
  main.innerHTML = `<div class="card"><div class="state" data-testid="buy-result-state"><div class="big">${ok ? 'Pembayaran berhasil' : 'Pembayaran ditolak'}</div>
  <p class="muted">${ok ? `Pembayaran berhasil, kamu akan diundang ke Google Drive lewat email <b>${esc(tip.email)}</b>.` : 'Pembayaran tidak ditemukan. Hubungi creator jika kamu sudah membayar.'}</p>
  <button class="btn ghost" id="again" data-testid="buy-back-button">Lihat konten lain</button></div></div>`;
  document.getElementById('again').onclick = list;
}
init();
</script></body></html>"""
