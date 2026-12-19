"""
Hotel Booking Ontology - GUI
DSC404 Knowledge Base Management, Final Project (Project 4)

Run:   pip install rdflib
       python hotel_gui.py            (uses the first .owl file in this folder)
       python hotel_gui.py "my file.owl"

The ontology file is read when the program starts, so any change you make in
Protege (save the .owl, then restart this program) shows up in the GUI.
"""
import glob
import json
import math
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

from rdflib import Graph, Literal, URIRef


class _NS:
    """Tiny namespace helper (works on every rdflib / Python version)."""
    def __init__(self, base):
        self._base = base

    def __getattr__(self, name):
        return URIRef(self._base + name)


RDF = _NS("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
OWL = _NS("http://www.w3.org/2002/07/owl#")

PORT = 8000
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- ontology --
def find_owl():
    if len(sys.argv) > 1:
        return sys.argv[1]
    files = sorted(glob.glob(os.path.join(HERE, "*.owl")))
    if not files:
        sys.exit("No .owl file found next to hotel_gui.py. "
                 "Put the ontology in this folder or pass its path.")
    return files[0]


OWL_FILE = find_owl()
G = Graph()
G.parse(OWL_FILE, format="xml")

ONT = next((str(s) for s in G.subjects(RDF.type, OWL.Ontology)), None)
NS = (ONT.rstrip("#/") + "#") if ONT else "https://example.org/hotel#"
PREFIX = f"PREFIX : <{NS}>\nPREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>\n" \
         f"PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n" \
         f"PREFIX owl: <http://www.w3.org/2002/07/owl#>\n" \
         f"PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"


def short(x):
    s = str(x)
    return s.split("#")[-1] if "#" in s else s.rsplit("/", 1)[-1]


def val(x):
    if x is None:
        return None
    if isinstance(x, Literal):
        v = x.toPython()
        return v.isoformat() if hasattr(v, "isoformat") else (
            float(v) if hasattr(v, "as_tuple") else v)
    return short(x)


def run(q):
    return list(G.query(PREFIX + q))


ROOM_TYPES = ("SingleRoom", "DoubleRoom", "Suite")


def get_rooms():
    rows = run("""
      SELECT ?room ?number ?hotelName ?cityName ?cap ?price ?free ?asOf ?type WHERE {
        ?room :atHotel ?h ; :roomNumber ?number ; :capacity ?cap ;
              :pricePerNight ?price ; :isAvailable ?free .
        ?h :placeName ?hotelName .
        OPTIONAL { ?h :inCity ?c . ?c :placeName ?cityName }
        OPTIONAL { ?room :asOf ?asOf }
        OPTIONAL { ?room a ?type . FILTER(?type IN (:SingleRoom, :DoubleRoom, :Suite)) }
      }""")
    out = []
    for r in rows:
        out.append({
            "id": short(r.room), "number": str(r.number), "hotel": str(r.hotelName),
            "city": str(r.cityName) if r.cityName else "", "capacity": int(r.cap),
            "price": float(r.price), "available": bool(r.free.toPython()),
            "asOf": val(r.asOf), "type": short(r.type) if r.type else "Room"})
    out.sort(key=lambda x: (x["price"], x["id"]))
    return out


def get_hotels():
    hotels = {}
    for r in run("""
      SELECT ?h ?name ?stars ?cityName WHERE {
        ?h a :Hotel ; :placeName ?name .
        OPTIONAL { ?h :starRating ?stars }
        OPTIONAL { ?h :inCity ?c . ?c :placeName ?cityName }
      }"""):
        hotels[short(r.h)] = {"id": short(r.h), "name": str(r.name),
                              "stars": int(r.stars) if r.stars else None,
                              "city": str(r.cityName) if r.cityName else "",
                              "services": [], "rooms": 0, "spa": False}
    for r in run("""SELECT ?h ?s ?sn WHERE { ?h :offersService ?s . ?s :serviceName ?sn }"""):
        if short(r.h) in hotels:
            hotels[short(r.h)]["services"].append(str(r.sn))
    for r in run("""SELECT ?h (COUNT(?r) AS ?n) WHERE { ?r :atHotel ?h } GROUP BY ?h"""):
        if short(r.h) in hotels:
            hotels[short(r.h)]["rooms"] = int(r.n)
    for r in run("""SELECT ?h WHERE { ?h :offersService :Spa }"""):
        if short(r.h) in hotels:
            hotels[short(r.h)]["spa"] = True
    return sorted(hotels.values(), key=lambda h: h["name"])


def get_bookings():
    rooms = {r["id"]: r for r in get_rooms()}
    out = []
    for r in run("""
      SELECT ?b ?guest ?room ?cin ?cout ?party WHERE {
        ?b a :Booking ; :madeBy ?g ; :booksRoom ?room ;
           :checkIn ?cin ; :checkOut ?cout .
        ?g :guestName ?guest .
        OPTIONAL { ?b :partySize ?party }
      } ORDER BY ?cin"""):
        cin, cout = r.cin.toPython(), r.cout.toPython()
        nights = max(1, math.ceil((cout - cin).total_seconds() / 86400))
        room = rooms.get(short(r.room), {})
        out.append({"id": short(r.b), "guest": str(r.guest), "room": short(r.room),
                    "hotel": room.get("hotel", ""), "number": room.get("number", ""),
                    "checkIn": cin.isoformat(), "checkOut": cout.isoformat(),
                    "nights": nights, "party": int(r.party) if r.party else None,
                    "total": nights * room["price"] if room else None})
    return out


def get_summary():
    def count(t):
        return len({s for s in G.subjects(RDF.type, t) if isinstance(s, URIRef)})
    rooms = get_rooms()
    asof = next((r["asOf"] for r in rooms if r["asOf"]), None)
    return {"file": os.path.basename(OWL_FILE), "namespace": NS,
            "classes": count(OWL.Class), "objectProperties": count(OWL.ObjectProperty),
            "dataProperties": count(OWL.DatatypeProperty),
            "individuals": count(OWL.NamedIndividual),
            "rooms": len(rooms), "available": sum(r["available"] for r in rooms),
            "asOf": asof}


# Questions that the report answers with DL Query; here as SPARQL equivalents.
INFER = {
    "available": ("AvailableRoom  =  Room and (isAvailable value true)",
                  "SELECT ?room ?hotel ?price WHERE { ?r :atHotel ?h ; :isAvailable true ; "
                  ":pricePerNight ?price ; :roomNumber ?num . ?h :placeName ?hn . "
                  "BIND(CONCAT(?hn, ' ', ?num) AS ?room) BIND(?hn AS ?hotel) } ORDER BY ?price"),
    "spa": ("SpaHotel  =  Hotel and (offersService value Spa)",
            "SELECT ?hotel WHERE { ?h a :Hotel ; :offersService :Spa ; :placeName ?hotel } ORDER BY ?hotel"),
    "egypt": ("locatedIn value Egypt   (inCity is a sub-property of the transitive locatedIn)",
              "SELECT ?place ?kind WHERE { ?p (:inCity|:locatedIn)+ :Egypt ; :placeName ?place . "
              "?p a ?k . FILTER(?k IN (:Hotel, :City)) BIND(REPLACE(STR(?k), '^.*#', '') AS ?kind) } ORDER BY ?kind ?place"),
}


def adjacent(room):
    rows = run(f"""SELECT DISTINCT ?x WHERE {{
        {{ :{room} :adjacentTo ?x }} UNION {{ ?x :adjacentTo :{room} }} }}""")
    return [short(r.x) for r in rows]


def sparql(q):
    q = q.strip()
    if "PREFIX :" not in q.replace("PREFIX  :", "PREFIX :"):
        q = PREFIX + q
    res = G.query(q)
    if res.type != "SELECT":
        raise ValueError("Only SELECT queries are supported.")
    cols = [str(v) for v in res.vars]
    rows = [[val(row[v]) if row[v] is not None else "" for v in res.vars] for row in res]
    return {"columns": cols, "rows": rows}


# --------------------------------------------------------------------- web --
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def json(self, obj, code=200):
        self.send(code, json.dumps(obj, default=str))

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                return self.send(200, PAGE, "text/html")
            if u.path == "/api/summary":
                return self.json(get_summary())
            if u.path == "/api/rooms":
                return self.json(get_rooms())
            if u.path == "/api/hotels":
                return self.json(get_hotels())
            if u.path == "/api/bookings":
                return self.json(get_bookings())
            if u.path == "/api/infer":
                name = q.get("name", [""])[0]
                if name == "adjacent":
                    room = q.get("room", [""])[0]
                    names = {r["id"] for r in get_rooms()}
                    if room not in names:
                        return self.json({"error": "Unknown room"}, 400)
                    return self.json({"dl": f"adjacentTo value {room}   (adjacentTo is symmetric)",
                                      "columns": ["room"], "rows": [[x] for x in adjacent(room)]})
                if name in INFER:
                    dl, query = INFER[name]
                    r = sparql(query)
                    r["dl"] = dl
                    return self.json(r)
                return self.json({"error": "Unknown question"}, 400)
            self.send(404, "Not found", "text/plain")
        except Exception as e:  # show the error in the GUI instead of crashing
            self.json({"error": str(e)}, 400)

    def do_POST(self):
        if urlparse(self.path).path != "/api/sparql":
            return self.send(404, "Not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
            self.json(sparql(body.get("query", "")))
        except Exception as e:
            self.json({"error": str(e)}, 400)


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hotel Booking Ontology</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1d2330;--mute:#667085;--line:#e3e6eb;--brand:#7a3fa0;--ok:#1a7f4b;--no:#b42318;--head:#efe9f5}
@media (prefers-color-scheme:dark){:root{--bg:#14161b;--card:#1d2027;--ink:#eceef2;--mute:#9aa3b2;--line:#2e333d;--brand:#c39be0;--ok:#4cc38a;--no:#f97066;--head:#2a2335}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--card);border-bottom:1px solid var(--line);padding:14px 22px}
h1{margin:0;font-size:20px}header p{margin:2px 0 0;color:var(--mute);font-size:13px}
.stats{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.chip{background:var(--head);border-radius:999px;padding:3px 11px;font-size:12.5px}
nav{display:flex;gap:4px;padding:10px 22px 0;flex-wrap:wrap}
nav button{border:1px solid var(--line);border-bottom:none;background:transparent;color:var(--ink);padding:8px 16px;border-radius:8px 8px 0 0;cursor:pointer;font:inherit}
nav button.on{background:var(--card);font-weight:600;color:var(--brand)}
main{background:var(--card);border-top:1px solid var(--line);padding:18px 22px;min-height:70vh}
.bar{display:flex;gap:12px;flex-wrap:wrap;align-items:end;margin-bottom:14px}
label{display:flex;flex-direction:column;font-size:12.5px;color:var(--mute);gap:3px}
select,input,textarea,button.act{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:7px;background:var(--bg);color:var(--ink)}
button.act{background:var(--brand);color:#fff;border-color:var(--brand);cursor:pointer}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
th{background:var(--head);font-size:13px;position:sticky;top:0}
.yes{color:var(--ok);font-weight:600}.no{color:var(--no);font-weight:600}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.card{border:1px solid var(--line);border-radius:10px;padding:14px;background:var(--bg)}
.card h3{margin:0 0 2px}.tag{display:inline-block;background:var(--head);border-radius:6px;padding:1px 8px;margin:2px 3px 0 0;font-size:12.5px}
.spa{background:var(--brand);color:#fff}
.note{color:var(--mute);font-size:13px;margin:8px 0}
code,pre{font-family:Consolas,monospace;font-size:12.5px;background:var(--bg);border:1px solid var(--line);border-radius:6px}
code{padding:2px 6px}pre{padding:10px;overflow:auto}
textarea{width:100%;height:170px;font-family:Consolas,monospace;font-size:13px}
.err{color:var(--no);margin:8px 0;white-space:pre-wrap}
</style></head><body>
<header><h1>Hotel Booking System Ontology</h1>
<p id="sub">Loading…</p><div class="stats" id="stats"></div></header>
<nav id="tabs"></nav><main id="view"></main>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const egp=n=>n==null?"":Number(n).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2})+" EGP";
const dt=s=>s?s.replace("T"," ").slice(0,16):"";
async function api(u,opt){const r=await fetch(u,opt);const j=await r.json();if(j.error)throw new Error(j.error);return j}
function table(cols,rows,fmt={}){
  if(!rows.length)return '<p class="note">No results.</p>';
  return '<div class="tw"><table><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
   rows.map(r=>'<tr>'+r.map((v,i)=>'<td>'+(fmt[i]?fmt[i](v):esc(v))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
const TABS={rooms,hotels,bookings,infer,sparql:sparqlTab};
const NAMES={rooms:"Rooms",hotels:"Hotels & services",bookings:"Bookings",infer:"Reasoner questions",sparql:"SPARQL"};
function show(t){document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.t===t));
  $("#view").innerHTML='<p class="note">Loading…</p>';TABS[t]().catch(e=>$("#view").innerHTML='<div class="err">'+esc(e.message)+'</div>')}
$("#tabs").innerHTML=Object.keys(NAMES).map(k=>`<button data-t="${k}" onclick="show('${k}')">${NAMES[k]}</button>`).join("");

async function rooms(){
  const R=await api("/api/rooms");
  const hs=[...new Set(R.map(r=>r.hotel))].sort(),ts=[...new Set(R.map(r=>r.type))].sort();
  $("#view").innerHTML=`<div class="bar">
   <label>Hotel<select id="fh"><option value="">All</option>${hs.map(h=>`<option>${esc(h)}</option>`).join("")}</select></label>
   <label>Room type<select id="ft"><option value="">All</option>${ts.map(h=>`<option>${esc(h)}</option>`).join("")}</select></label>
   <label>Max price / night<input id="fp" type="number" min="0" step="100" placeholder="no limit" style="width:130px"></label>
   <label>Min capacity<input id="fc" type="number" min="1" value="1" style="width:90px"></label>
   <label>Show<select id="fa"><option value="1">Available rooms only</option><option value="">All rooms</option></select></label></div>
   <div id="out"></div><p class="note" id="asof"></p>`;
  const go=()=>{const h=$("#fh").value,t=$("#ft").value,p=parseFloat($("#fp").value),c=parseInt($("#fc").value)||1,a=$("#fa").value;
    const L=R.filter(r=>(!h||r.hotel===h)&&(!t||r.type===t)&&(isNaN(p)||r.price<=p)&&r.capacity>=c&&(!a||r.available));
    $("#out").innerHTML=table(["Hotel","City","Room","Type","Capacity","Price / night","Status"],
      L.map(r=>[r.hotel,r.city,r.number,r.type,r.capacity,r.price,r.available]),
      {5:egp,6:v=>v?'<span class="yes">Available</span>':'<span class="no">Booked</span>'})+
      `<p class="note">${L.length} of ${R.length} rooms, cheapest first.</p>`};
  ["fh","ft","fp","fc","fa"].forEach(i=>$("#"+i).addEventListener("input",go));go();
  const a=R.find(r=>r.asOf);$("#asof").textContent=a?"Availability snapshot taken at "+dt(a.asOf)+" (from the asOf data property).":""}

async function hotels(){
  const H=await api("/api/hotels");
  $("#view").innerHTML='<div class="cards">'+H.map(h=>`<div class="card"><h3>${esc(h.name)}</h3>
   <div class="note" style="margin:0 0 8px">${esc(h.city)}${h.stars?" · "+"★".repeat(h.stars):""} · ${h.rooms} rooms</div>
   ${h.spa?'<span class="tag spa">SpaHotel (inferred)</span>':""}
   ${h.services.sort().map(s=>`<span class="tag">${esc(s)}</span>`).join("")||'<span class="note">No services</span>'}</div>`).join("")+'</div>'+
   '<p class="note">Services come from the offersService property. The SpaHotel badge is the defined class: Hotel and (offersService value Spa).</p>'}

async function bookings(){
  const B=await api("/api/bookings");
  $("#view").innerHTML=table(["Booking","Guest","Hotel","Room","Check-in","Check-out","Nights","Guests","Estimated total"],
    B.map(b=>[b.id,b.guest,b.hotel,b.number,dt(b.checkIn),dt(b.checkOut),b.nights,b.party,b.total]),{8:egp})+
   '<p class="note">Estimated total = nights × pricePerNight (calculated here, not stored in the ontology).</p>'}

async function infer(){
  const R=await api("/api/rooms");
  $("#view").innerHTML=`<div class="bar"><label>Question<select id="q">
   <option value="available">Which rooms are available? (defined class AvailableRoom)</option>
   <option value="spa">Which hotels offer a spa? (defined class SpaHotel)</option>
   <option value="egypt">What is located in Egypt? (transitive locatedIn)</option>
   <option value="adjacent">Which rooms are next to… (symmetric adjacentTo)</option></select></label>
   <label id="rw" style="display:none">Room<select id="rm">${R.map(r=>`<option value="${esc(r.id)}">${esc(r.id)}</option>`).join("")}</select></label>
   <button class="act" id="go">Run</button></div><div id="out"></div>`;
  const q=$("#q");q.onchange=()=>$("#rw").style.display=q.value==="adjacent"?"flex":"none";
  $("#go").onclick=async()=>{try{
    const r=await api("/api/infer?name="+q.value+(q.value==="adjacent"?"&room="+encodeURIComponent($("#rm").value):""));
    $("#out").innerHTML=`<p class="note">DL Query equivalent: <code>${esc(r.dl)}</code></p>`+table(r.columns,r.rows)
  }catch(e){$("#out").innerHTML='<div class="err">'+esc(e.message)+'</div>'}};$("#go").click()}

const SAMPLES={
"Available rooms, cheapest first (FILTER)":`SELECT ?hotelName ?roomNumber ?price WHERE {
  ?room :atHotel ?hotel ; :roomNumber ?roomNumber ;
        :pricePerNight ?price ; :isAvailable ?free .
  ?hotel :placeName ?hotelName .
  FILTER(?free = true)
} ORDER BY ?price`,
"Services offered by each hotel":`SELECT ?hotelName ?serviceName WHERE {
  ?hotel :placeName ?hotelName ; :offersService ?s .
  ?s :serviceName ?serviceName .
} ORDER BY ?hotelName`,
"Bookings per guest (aggregate)":`SELECT ?guestName (COUNT(?b) AS ?bookings) WHERE {
  ?b :madeBy ?g . ?g :guestName ?guestName .
} GROUP BY ?guestName`};
async function sparqlTab(){
  const k=Object.keys(SAMPLES);
  $("#view").innerHTML=`<div class="bar"><label>Example<select id="ex">${k.map(x=>`<option>${esc(x)}</option>`).join("")}</select></label>
   <button class="act" id="go">Run query</button></div><textarea id="qt" spellcheck="false"></textarea>
   <p class="note">The prefix <code>:</code> is added automatically. Only SELECT queries run here.</p><div id="out"></div>`;
  $("#qt").value=SAMPLES[k[0]];$("#ex").onchange=()=>$("#qt").value=SAMPLES[$("#ex").value];
  $("#go").onclick=async()=>{try{
    const r=await api("/api/sparql",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query:$("#qt").value})});
    $("#out").innerHTML=`<p class="note">${r.rows.length} row(s)</p>`+table(r.columns,r.rows)
  }catch(e){$("#out").innerHTML='<div class="err">'+esc(e.message)+'</div>'}};$("#go").click()}

(async()=>{try{const s=await api("/api/summary");
  $("#sub").textContent=`File: ${s.file}`+(s.asOf?` · availability as of ${dt(s.asOf)}`:"");
  $("#stats").innerHTML=[[s.classes,"classes"],[s.objectProperties,"object properties"],[s.dataProperties,"data properties"],[s.individuals,"individuals"],[s.available+" / "+s.rooms,"rooms available"]]
   .map(x=>`<span class="chip"><b>${x[0]}</b> ${x[1]}</span>`).join("");}catch(e){$("#sub").textContent=e.message}
  show("rooms")})();
</script></body></html>
"""


def main():
    srv = HTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    print(f"Hotel Booking GUI running on {url}\nOntology: {OWL_FILE}\nPress Ctrl+C to stop.")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
