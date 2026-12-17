#!/usr/bin/env python3
"""Compara las sesiones registradas ("¿Cómo estuvo?" en la página) con el pronóstico de esa hora.

Cada sesión llega como issue "Sesión: …" del dueño del repo, con un bloque ```json que arma la página.

Uso:
  python3 -I calibrar.py                       informe completo (lee los issues del repo)
  python3 -I calibrar.py --issue N             comentario para el issue N: esta sesión y el acumulado
  python3 -I calibrar.py --archivo s.json      desde el JSON de "Copiar todas" de la página, sin GitHub

Variables: GITHUB_REPOSITORY (por defecto vicentee/segun-vicho), GH_TOKEN o GITHUB_TOKEN (opcional; sin token
la API pública permite 60 consultas por hora).

Qué mide:
  - Nivel: pronóstico (0 no pasa … 3 épico) contra lo que dijiste. Sesgo > 0 = el puntaje fue optimista.
  - Tamaño: "más chico / parecido / más grande". Con ≥ 5 respuestas y un sesgo claro sugiere ajustar k del spot.
  - Viento: "mejor / parecido / peor".
  - Puntaje según cómo estuvo, para revisar los cortes de nivel (LCUT en template.html).
  - Nivel por dirección del swell, para decidir si un spot necesita su propia tabla (SPOTS[k].swellQ).
"""
import json, os, re, statistics, sys, urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "vicentee/segun-vicho")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
NAMES = {"mat": "Matanzas", "pue": "Puertecillo", "top": "Topocalma"}
LEVELS = ["no pasa", "igual sale", "bueno", "épico"]
MIN_N = 5           # sesiones por spot antes de sugerir cambios
LCUT = [2.5, 4.5, 6.5, 8.3]
DIR_BINS = [(190, 215), (215, 250), (250, 265), (265, 290)]
JSON_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)


def api(path):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "segun-vicho-calibrar",
                                          **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def parse(body):
    """El bloque JSON de un issue, validado; None si no sirve."""
    m = JSON_RE.search(body or "")
    if not m:
        return None
    try:
        s = json.loads(m.group(1))
        assert s["spot"] in NAMES and 0 <= int(s["real"]["nivel"]) <= 3 and isinstance(s["pron"], dict)
        s["hora"] = int(s["hora"])
        return s
    except Exception:
        return None


def from_issues():
    """{número de issue: sesión}, solo issues del dueño del repo con título 'Sesión:'."""
    owner, out, page = REPO.split("/")[0], {}, 1
    while True:
        batch = api(f"issues?state=all&creator={owner}&per_page=100&page={page}")
        for it in batch:
            if "pull_request" in it or not (it.get("title") or "").startswith("Sesión:"):
                continue
            s = parse(it.get("body"))
            if s:
                out[it["number"]] = s
        if len(batch) < 100:
            return out
        page += 1


def dedupe(sessions):
    """Una por spot, día y hora: la más nueva (issue más alto o última del archivo)."""
    seen = {}
    for s in sessions:
        seen[(s["spot"], s["fecha"], s["hora"])] = s
    return list(seen.values())


def k_values():
    try:
        tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), encoding="utf-8").read()
        return {k: float(v) for k, v in re.findall(r'(mat|pue|top):\{name:"[^"]+".*?,k:([\d.]+)', tpl)}
    except OSError:
        return {}


def fmt(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


def lvl(s):
    return LEVELS[min(3, int(s["pron"].get("nivel", 0)))]


def one(s):
    p, r = s["pron"], s["real"]
    d = int(p.get("nivel", 0)) - int(r["nivel"])
    verdict = ("**Acertó el nivel.**" if d == 0 else
               f"**El pronóstico fue optimista** por {abs(d)} nivel{'es' if abs(d) > 1 else ''}." if d > 0 else
               f"**El pronóstico se quedó corto** por {abs(d)} nivel{'es' if abs(d) > 1 else ''}.")
    size = {-1: "más chicas que lo pronosticado", 0: "del tamaño pronosticado", 1: "más grandes que lo pronosticado"}.get(r.get("tamano"))
    wind = {-1: "mejor que lo pronosticado", 0: "como estaba pronosticado", 1: "peor que lo pronosticado"}.get(r.get("viento"))
    lines = [f"### {NAMES[s['spot']]} · {s['fecha']} · {s['hora']:02d}:00",
             f"- Pronóstico: **{lvl(s)}** ({fmt(p.get('puntaje', 0))}/10), {fmt(p.get('ola') or 0)} m en la rompiente, "
             f"{fmt(p.get('periodo') or 0, 0)} s, {p.get('viento')} km/h",
             f"- Tú: **{LEVELS[int(r['nivel'])]}**" + (f", olas {size}" if size else "") + (f", viento {wind}" if wind else ""),
             f"- {verdict}"]
    return "\n".join(lines)


def summary(sessions, full=False):
    ks = k_values()
    out = [f"## Acumulado: {len(sessions)} {'sesión' if len(sessions) == 1 else 'sesiones'}", "",
           "| Spot | Sesiones | Nivel exacto | ±1 nivel | Sesgo de nivel | Tamaño (chico/parecido/grande) | Viento (mejor/igual/peor) |",
           "|---|---|---|---|---|---|---|"]
    tips = []
    for k in ["mat", "pue", "top"]:
        S = [s for s in sessions if s["spot"] == k]
        if not S:
            continue
        diffs = [int(s["pron"].get("nivel", 0)) - int(s["real"]["nivel"]) for s in S]
        exact = sum(d == 0 for d in diffs) / len(S)
        near = sum(abs(d) <= 1 for d in diffs) / len(S)
        bias = statistics.mean(diffs)
        tam = [s["real"].get("tamano") for s in S if s["real"].get("tamano") is not None]
        vie = [s["real"].get("viento") for s in S if s["real"].get("viento") is not None]
        c = lambda xs, v: sum(x == v for x in xs)
        out.append(f"| {NAMES[k]} | {len(S)} | {exact:.0%} | {near:.0%} | {'+' if bias > 0 else ''}{fmt(bias, 2)} | "
                   f"{c(tam, -1)}/{c(tam, 0)}/{c(tam, 1)} | {c(vie, -1)}/{c(vie, 0)}/{c(vie, 1)} |")
        if len(S) >= MIN_N and abs(bias) >= 0.5:
            tips.append(f"- **{NAMES[k]}:** el puntaje es {'optimista' if bias > 0 else 'pesimista'} "
                        f"({'+' if bias > 0 else ''}{fmt(bias, 2)} niveles en promedio). Revisa `lo`/`hi` del spot o la tabla de swell.")
        if len(tam) >= MIN_N:
            tb = statistics.mean(tam)      # > 0: el mar estuvo más grande de lo pronosticado → subir k
            if abs(tb) >= 0.3 and k in ks:
                new = ks[k] * (1 + 0.2 * tb)
                tips.append(f"- **{NAMES[k]}:** las olas salen {'más grandes' if tb > 0 else 'más chicas'} que el pronóstico "
                            f"({len(tam)} respuestas). Sugerencia: `k` de {fmt(ks[k], 2)} a ~{fmt(new, 2)} en `template.html`.")
        if len(vie) >= MIN_N:
            vb = statistics.mean(vie)
            if vb >= 0.3:
                tips.append(f"- **{NAMES[k]}:** el viento suele estar peor de lo pronosticado. Conviene castigar más el viento en este spot.")
    out.append("")
    if tips:
        out += ["**Sugerencias**", ""] + tips + [""]
    else:
        out.append(f"Sin ajustes sugeridos todavía (se necesitan al menos {MIN_N} sesiones por spot con un sesgo claro).")
        out.append("")
    if full:
        out += ["## Puntaje pronosticado según cómo estuvo", "",
                "Sirve para revisar los cortes de nivel (hoy: " + ", ".join(fmt(x) for x in LCUT) + ").", "",
                "| Cómo estuvo | Sesiones | Puntaje mediano | Rango |", "|---|---|---|---|"]
        for j, name in enumerate(LEVELS):
            sc = [float(s["pron"].get("puntaje", 0)) for s in sessions if int(s["real"]["nivel"]) == j]
            if sc:
                out.append(f"| {name} | {len(sc)} | {fmt(statistics.median(sc))} | {fmt(min(sc))}–{fmt(max(sc))} |")
        out += ["", "## Nivel según la dirección del swell", "",
                "Sesgo > 0 = el puntaje fue optimista con ese swell. Si un spot se aparta mucho, necesita su propia tabla (`swellQ`).", "",
                "| Spot | Dirección | Sesiones | Sesgo de nivel |", "|---|---|---|---|"]
        for k in ["mat", "pue", "top"]:
            for a, b in DIR_BINS + [(None, None)]:
                S = [s for s in sessions if s["spot"] == k and s["pron"].get("dir") is not None and
                     ((a is None and not any(x <= s["pron"]["dir"] < y for x, y in DIR_BINS)) or (a is not None and a <= s["pron"]["dir"] < b))]
                if S:
                    bias = statistics.mean(int(s["pron"].get("nivel", 0)) - int(s["real"]["nivel"]) for s in S)
                    out.append(f"| {NAMES[k]} | {f'{a}–{b}°' if a is not None else 'otra'} | {len(S)} | {'+' if bias > 0 else ''}{fmt(bias, 2)} |")
        out.append("")
    return "\n".join(out)


def main(argv):
    if "--archivo" in argv:
        raw = json.load(open(argv[argv.index("--archivo") + 1], encoding="utf-8"))
        sessions = dedupe([s for s in (parse("```json\n" + json.dumps(x) + "\n```") for x in raw) if s])
        print(summary(sessions, full=True))
        return
    issues = from_issues()
    sessions = dedupe([issues[n] for n in sorted(issues)])
    if "--issue" in argv:
        n = int(argv[argv.index("--issue") + 1])
        if n not in issues:
            print("No encontré el bloque de datos de esta sesión: ¿se editó el JSON del final?")
            return
        print(one(issues[n]) + "\n\n" + summary(sessions) +
              "\n<sub>Lo calcula `calibrar.py`. Informe completo: `python3 -I calibrar.py`.</sub>")
        return
    print(summary(sessions, full=True))


if __name__ == "__main__":
    main(sys.argv[1:])
