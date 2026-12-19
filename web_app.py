#!/usr/bin/env python3
"""Веб-интерфейс EVE SomRa — только stdlib, без зависимостей."""
from __future__ import annotations
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

from eve_analyzer import BattleAnalyzer, FitGenerator, load_demo_battle, SHIPS, PVP_FITS, PVE_FITS
from eve_analyzer.report import format_isk

HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>EVE SomRa — Battle Analyzer & Fit Generator</title>
<style>
:root{--bg:#0a0e14;--panel:#11161f;--panel2:#161c28;--border:#232c3d;--accent:#4da3ff;--accent2:#ff6b4a;--green:#3ddc84;--text:#e6edf3;--muted:#8b98a9}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh}
header{background:linear-gradient(135deg,#0d1526,#1a0f2e);border-bottom:1px solid var(--border);padding:20px 32px;display:flex;align-items:center;gap:16px}
.logo{font-size:28px}
h1{font-size:22px;font-weight:700}
h1 span{color:var(--accent)}
.sub{color:var(--muted);font-size:13px;margin-top:2px}
nav{display:flex;gap:8px;padding:12px 32px;background:var(--panel);border-bottom:1px solid var(--border);flex-wrap:wrap}
nav button{background:var(--panel2);color:var(--text);border:1px solid var(--border);padding:8px 18px;border-radius:8px;cursor:pointer;font-size:14px}
nav button.active{background:var(--accent);color:#fff;border-color:var(--accent)}
main{max-width:1200px;margin:0 auto;padding:24px}
.card{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:20px;margin-bottom:20px}
.card h2{font-size:16px;margin-bottom:14px;color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.stat{background:var(--panel2);border:1px solid var(--border);border-radius:10px;padding:14px;text-align:center}
.stat .v{font-size:22px;font-weight:700;color:var(--accent)}
.stat .l{font-size:12px;color:var(--muted);margin-top:4px}
.bar{height:10px;background:var(--panel2);border-radius:5px;overflow:hidden;margin:6px 0}
.bar>div{height:100%;background:linear-gradient(90deg,var(--accent),var(--accent2))}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--border)}
th{color:var(--muted);font-size:12px;text-transform:uppercase}
select,input[type=text],input[type=number]{background:var(--panel2);color:var(--text);border:1px solid var(--border);border-radius:8px;padding:9px 12px;font-size:14px;width:100%}
.btn{background:var(--accent);color:#fff;border:none;padding:10px 22px;border-radius:8px;cursor:pointer;font-size:14px;font-weight:600}
.btn:hover{opacity:.9}
.btn2{background:var(--panel2);color:var(--text);border:1px solid var(--border)}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:end}
.row>div{flex:1;min-width:160px}
label{font-size:12px;color:var(--muted);display:block;margin-bottom:6px}
.fitbox{background:var(--panel2);border:1px solid var(--border);border-radius:10px;padding:16px;margin-bottom:14px}
.fitbox h3{font-size:15px;margin-bottom:10px}
.fitbox h3 span{color:var(--accent2);font-size:12px;background:#2a1a14;padding:2px 8px;border-radius:4px;margin-left:8px}
.fitbox pre{font-family:Consolas,monospace;font-size:13px;line-height:1.6;white-space:pre-wrap;color:#c9d1d9}
.tag{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600}
.tag-pvp{background:#3a1420;color:#ff8fa3}
.tag-pve{background:#142a1a;color:#7ee2a8}
.rec{background:#1a2333;border-left:3px solid var(--accent);padding:10px 14px;border-radius:0 8px 8px 0;margin-bottom:8px;font-size:14px}
.verdict{background:linear-gradient(135deg,#12233d,#1a2a4a);border:1px solid var(--accent);border-radius:10px;padding:16px;font-size:16px;margin-bottom:16px}
.hidden{display:none}
canvas{max-width:100%}
</style>
</head>
<body>
<header>
  <div class="logo">🚀</div>
  <div><h1>EVE <span>SomRa</span></h1><div class="sub">Battle Analyzer & Fit Generator — анализ боёв и фиты PvP / PvE</div></div>
</header>
<nav>
  <button class="active" onclick="showTab('battle',this)">⚔️ Анализ боя</button>
  <button onclick="showTab('fits',this)">🛠️ Генератор фитов</button>
  <button onclick="showTab('db',this)">📦 База кораблей</button>
</nav>
<main>
  <!-- BATTLE TAB -->
  <div id="tab-battle">
    <div class="card">
      <h2>⚔️ Анализ боя</h2>
      <div class="row">
        <div><label>Источник</label>
          <select id="src"><option value="demo">Демо-бой (Jita Gate Camp)</option><option value="zkill">zKillboard Battle ID</option></select>
        </div>
        <div id="battle-id-wrap" class="hidden"><label>Battle ID (zKillboard)</label><input type="text" id="battle-id" placeholder="например 12345678"></div>
        <div style="flex:0"><button class="btn" onclick="analyze()">Анализировать</button></div>
      </div>
    </div>
    <div id="battle-result"></div>
  </div>

  <!-- FITS TAB -->
  <div id="tab-fits" class="hidden">
    <div class="card">
      <h2>🛠️ Генератор фитов</h2>
      <div class="row">
        <div><label>Корабль</label><select id="fit-ship"></select></div>
        <div><label>Режим</label><select id="fit-mode"><option value="pvp">PvP — против игроков</option><option value="pve">PvE — против NPC</option></select></div>
        <div><label>Тип урона врага (для адаптации)</label><select id="fit-enemy"><option value="">— не указан —</option><option>EM</option><option>Thermal</option><option>Kinetic</option><option>Explosive</option></select></div>
        <div style="flex:0"><button class="btn" onclick="getFit()">Подобрать фит</button></div>
      </div>
    </div>
    <div id="fit-result"></div>
    <div class="card">
      <h2>📊 Сравнение фитов</h2>
      <div class="row">
        <div><label>Корабли (через запятую)</label><input type="text" id="cmp-ships" value="Ishtar, Vexor, Drake, Raven"></div>
        <div><label>Режим</label><select id="cmp-mode"><option value="pvp">PvP</option><option value="pve">PvE</option></select></div>
        <div style="flex:0"><button class="btn btn2" onclick="compareFits()">Сравнить</button></div>
      </div>
      <div id="cmp-result" style="margin-top:14px"></div>
    </div>
  </div>

  <!-- DB TAB -->
  <div id="tab-db" class="hidden">
    <div class="card">
      <h2>📦 База кораблей и фитов</h2>
      <div class="row">
        <div><label>Фильтр по классу</label><select id="db-class"><option value="">Все классы</option><option>frigate</option><option>cruiser</option><option>battlecruiser</option><option>battleship</option><option>capital</option></select></div>
        <div style="flex:0"><button class="btn btn2" onclick="loadDB()">Показать</button></div>
      </div>
      <div id="db-result" style="margin-top:14px"></div>
    </div>
  </div>
</main>
<script>
function showTab(id,btn){
  ['battle','fits','db'].forEach(t=>document.getElementById('tab-'+t).classList.toggle('hidden',t!==id));
  document.querySelectorAll('nav button').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
}
document.getElementById('src').addEventListener('change',e=>{
  document.getElementById('battle-id-wrap').classList.toggle('hidden',e.target.value!=='zkill');
});
async function api(path,params={}){
  const q=new URLSearchParams(params).toString();
  const r=await fetch(path+(q?'?'+q:'')); return r.json();
}
async function analyze(){
  const src=document.getElementById('src').value;
  const bid=document.getElementById('battle-id').value.trim();
  const box=document.getElementById('battle-result');
  box.innerHTML='<div class="card">Загрузка...</div>';
  let d;
  if(src==='zkill'&&bid){ d=await api('/api/analyze',{battle:bid}); }
  else{ d=await api('/api/analyze',{demo:'1'}); }
  if(d.error){ box.innerHTML=`<div class="card" style="color:#ff8fa3">${d.error}</div>`; return; }
  const r=d;
  let h=`<div class="verdict">🏆 ${r.verdict}</div>`;
  h+=`<div class="card"><div class="grid">
    <div class="stat"><div class="v">${r.total_killmails}</div><div class="l">Киллмейлов</div></div>
    <div class="stat"><div class="v">${fmt(r.total_isk_killed+r.total_isk_lost)}</div><div class="l">Общий ISK</div></div>
    <div class="stat"><div class="v">${(r.isk_efficiency*100).toFixed(0)}%</div><div class="l">ISK Efficiency</div></div>
    <div class="stat"><div class="v">${r.winner}</div><div class="l">Победитель</div></div>
    <div class="stat"><div class="v">${fmt(r.avg_ship_value)}</div><div class="l">Средняя цена корабля</div></div>
  </div></div>`;
  // Damage bars
  if(r.damage_by_type){
    h+=`<div class="card"><h2>💥 Урон по типам</h2>`;
    const tot=Object.values(r.damage_by_type).reduce((a,b)=>a+b,0)||1;
    for(const [k,v] of Object.entries(r.damage_by_type).sort((a,b)=>b[1]-a[1])){
      h+=`<div style="margin-bottom:8px"><div style="display:flex;justify-content:space-between;font-size:13px"><span>${k}</span><span>${(v/tot*100).toFixed(1)}%</span></div><div class="bar"><div style="width:${v/tot*100}%"></div></div></div>`;
    }
    h+=`</div>`;
  }
  // Losses
  h+=`<div class="card"><h2>💀 Потери</h2><div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">`;
  h+=`<div><b>По кораблям</b><table>${Object.entries(r.losses_by_ship||{}).map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join('')}</table></div>`;
  h+=`<div><b>По классам</b><table>${Object.entries(r.losses_by_class||{}).map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join('')}</table></div>`;
  h+=`</div></div>`;
  // Top
  if(r.top_attackers?.length){
    h+=`<div class="card"><h2>⭐ Топ атакующих</h2><table><tr><th>Пилот</th><th>Урон</th><th>Киллов</th><th>ISK убито</th></tr>${r.top_attackers.slice(0,5).map(a=>`<tr><td>${a.name}</td><td>${a.damage}</td><td>${a.kills}</td><td>${fmt(a.isk_killed)}</td></tr>`).join('')}</table></div>`;
  }
  // Recommendations
  h+=`<div class="card"><h2>💡 Рекомендации</h2>${(r.recommendations||[]).map(x=>`<div class="rec">${x}</div>`).join('')}</div>`;
  // Suggested fits
  if(r.suggested_fits?.length){
    h+=`<div class="card"><h2>🛠️ Предлагаемые фиты</h2>${r.suggested_fits.map(f=>fitHTML(f)).join('')}</div>`;
  }
  box.innerHTML=h;
}
function fitHTML(f){
  const sec=(t,arr)=>arr?.length?`<b>${t}:</b> ${arr.join(' · ')}<br>`:'';
  return `<div class="fitbox"><h3>${f.ship} — ${f.variant} <span class="tag ${f.mode==='pvp'?'tag-pvp':'tag-pve'}">${f.mode.toUpperCase()}</span></h3>
  <pre>${sec('HIGH',f.high)}${sec('MID',f.mid)}${sec('LOW',f.low)}${sec('RIGS',f.rigs)}${sec('DRONES',f.drones)}${sec('CARGO',f.cargo)}DPS: ${f.dps} | EHP: ${f.ehp} | ~${fmt(f.price_isk)}${f.notes?.length?'\\nЗаметки: '+f.notes.join(' | '):''}</pre></div>`;
}
function fmt(v){ if(v>=1e9)return (v/1e9).toFixed(2)+'B'; if(v>=1e6)return (v/1e6).toFixed(0)+'M'; if(v>=1e3)return (v/1e3).toFixed(0)+'K'; return v; }
async function getFit(){
  const ship=document.getElementById('fit-ship').value;
  const mode=document.getElementById('fit-mode').value;
  const enemy=document.getElementById('fit-enemy').value;
  const d=await api('/api/fit',{ship,mode,enemy});
  document.getElementById('fit-result').innerHTML=d.error?`<div class="card" style="color:#ff8fa3">${d.error}</div>`:`<div class="card"><h2>Ваш фит</h2>${fitHTML(d)}</div>`;
}
async function compareFits(){
  const ships=document.getElementById('cmp-ships').value;
  const mode=document.getElementById('cmp-mode').value;
  const d=await api('/api/compare',{ships,mode});
  document.getElementById('cmp-result').innerHTML=`<table><tr><th>Корабль</th><th>DPS</th><th>EHP</th><th>Цена</th></tr>${d.fits.map(f=>`<tr><td>${f.ship}</td><td>${f.dps}</td><td>${f.ehp}</td><td>${fmt(f.price)}</td></tr>`).join('')}</table><p style="margin-top:10px;color:var(--muted)">Лучший DPS: <b>${d.best_dps}</b> · Лучший EHP: <b>${d.best_ehp}</b> · Самый дешёвый: <b>${d.cheapest}</b></p>`;
}
async function loadDB(){
  const cls=document.getElementById('db-class').value;
  const d=await api('/api/ships',{cls});
  document.getElementById('db-result').innerHTML=`<table><tr><th>Корабль</th><th>Класс</th><th>Раса</th><th>Роль</th><th>PvP</th><th>PvE</th></tr>${d.map(s=>`<tr><td>${s.name}</td><td>${s.ship_class}</td><td>${s.race}</td><td>${s.role}</td><td>${s.has_pvp?'✅':'—'}</td><td>${s.has_pve?'✅':'—'}</td></tr>`).join('')}</table>`;
}
async function initShips(){
  const d=await api('/api/ships',{});
  const sel=document.getElementById('fit-ship');
  sel.innerHTML=d.filter(s=>s.has_pvp||s.has_pve).map(s=>`<option>${s.name}</option>`).join('');
}
initShips();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        def get(k, d=""):
            return q.get(k, [d])[0]

        if u.path == "/" or u.path == "/index.html":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if u.path == "/api/analyze":
            analyzer = BattleAnalyzer()
            if get("battle"):
                from eve_analyzer import ZKillboardFetcher
                battle = ZKillboardFetcher().fetch_battle(get("battle"))
                if not battle:
                    return self._json({"error": "Бой не найден на zKillboard. Проверьте ID."}, 404)
            else:
                battle = load_demo_battle()
            result = analyzer.analyze(battle)
            return self._json(result.to_dict())

        if u.path == "/api/fit":
            gen = FitGenerator()
            ship, mode, enemy = get("ship"), get("mode", "pvp"), get("enemy")
            fit = gen.get_fit(ship, mode)
            if not fit:
                return self._json({"error": f"Фит для {ship} не найден."}, 404)
            if enemy:
                fit = gen.adapt_to_enemy(fit, enemy, "")
            return self._json(fit.to_dict())

        if u.path == "/api/compare":
            gen = FitGenerator()
            ships = [s.strip() for s in get("ships").split(",") if s.strip()]
            mode = get("mode", "pvp")
            fits = [f for f in (gen.get_fit(s, mode) for s in ships) if f]
            return self._json(gen.compare(fits))

        if u.path == "/api/ships":
            cls = get("cls")
            out = []
            for s in SHIPS.values():
                if cls and s.ship_class != cls:
                    continue
                out.append({
                    "name": s.name, "ship_class": s.ship_class, "race": s.race, "role": s.role,
                    "has_pvp": s.name in PVP_FITS, "has_pve": s.name in PVE_FITS,
                })
            return self._json(out)

        if u.path == "/api/fits":
            mode = get("mode", "pvp")
            db = PVP_FITS if mode == "pvp" else PVE_FITS
            return self._json([f.to_dict() for f in db.values()])

        return self._json({"error": "Not found"}, 404)


def run(host="0.0.0.0", port=8080):
    server = HTTPServer((host, port), Handler)
    print(f"EVE SomRa Web UI: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлено.")


if __name__ == "__main__":
    run()
