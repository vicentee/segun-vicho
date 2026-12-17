#!/usr/bin/env python3
"""Ayudas para la GitHub Action (actualizar.yml). Solo librería estándar.

  python3 -I ci.py edad  <index.html>              horas desde que se generó ese reporte (999 si no se puede leer)
  python3 -I ci.py salud <web.json> <index.html>   problemas de fuentes en markdown; vacío si todo respondió
"""
import datetime, json, sys

WEB_MAX_H = 2      # scrape.py corre minutos antes: si web.json es más viejo, no pudo leer ningún sitio en esta corrida


def read_data(path):
    try:
        html = open(path, encoding="utf-8").read()
        i = html.index("const DATA = ") + len("const DATA = ")
        return json.JSONDecoder().raw_decode(html[i:])[0]
    except Exception:
        return None


def hours_since(stamp):
    t = datetime.datetime.strptime(stamp, "%Y-%m-%dT%H:%MZ")
    return (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - t).total_seconds() / 3600


def edad(index_path):
    d = read_data(index_path)
    try:
        return round(hours_since(d["generated_utc"]), 2)
    except Exception:
        return 999


def salud(web_path, index_path):
    out = []
    try:
        web = json.load(open(web_path, encoding="utf-8"))
    except Exception:
        web = {}
    meta = web.get("_meta") or {}
    upd = meta.get("updated_utc")
    if not upd:
        out.append("- **Sitios web:** no hay `web.json` legible. La mediana usó solo los modelos.")
    elif hours_since(upd) > WEB_MAX_H:
        out.append(f"- **Sitios web:** no se pudo leer ninguno en esta corrida. Se usó lo leído el {upd} "
                   f"(hace {hours_since(upd):.0f} h; sobre 36 h se descarta).")
    else:
        for line in meta.get("log", []):
            if "FALLÓ" in line or "sin modelos vigentes" in line:
                out.append(f"- **Sitio web:** {line}")
    d = read_data(index_path) or {}
    names = {"mat": "Matanzas", "pue": "Puertecillo", "top": "Topocalma"}
    for k, s in (d.get("spots") or {}).items():
        failed = (s.get("models") or {}).get("failed") or []
        if failed:
            out.append(f"- **Modelos sin respuesta en {names.get(k, k)}:** {', '.join(failed)}")
    if not out:
        return ""
    when = d.get("generated_utc", "?")
    return (f"La corrida del {when} (UTC) no pudo leer todas las fuentes:\n\n" + "\n".join(out) +
            "\n\nSi un sitio falla varias corridas seguidas, probablemente cambió su HTML: hay que ajustar `scrape.py`."
            "\nEste issue se actualiza en cada corrida y se cierra solo cuando todas las fuentes vuelven a responder.")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "edad":
        print(edad(sys.argv[2]))
    elif cmd == "salud":
        print(salud(sys.argv[2], sys.argv[3]), end="")
    else:
        sys.exit(__doc__)
