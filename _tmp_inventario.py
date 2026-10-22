import json, glob
for f in sorted(glob.glob("data/internal/paquetes/*.json")):
    p = json.load(open(f, encoding="utf-8"))
    send = [d.get("sendero") for d in p["itinerario"] if d.get("sendero")]
    print(p["id"], p.get("guia_asignado"), p.get("region"), p.get("temporada"), send)
