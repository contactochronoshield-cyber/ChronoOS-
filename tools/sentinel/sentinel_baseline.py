#!/usr/bin/env python3
"""ChronoOS Sentinel - detector de comportamiento con alertas verificables.

Aprende que es normal en un sitio a partir del Ledger (JSON Lines) y avisa
cuando algo se sale: evento nunca visto, frecuencia anormal u hora inusual.
Modelo estadistico simple y explicable, sin red ni dependencias externas.

Toque Chrono: cada alerta lleva su prueba (hash del modelo usado, ventana,
hashes de los registros que la causaron) y las alertas forman su propia
cadena de hashes. 'verify' reproduce cada alerta sin conexion y detecta
manipulacion. No escribe en el Ledger: no rompe su cadena.

Uso:
  sentinel_baseline.py learn  [--ledger R] [--baseline R]
  sentinel_baseline.py check  [--ledger R] [--baseline R] [--alerts R]
                              [--ventana HORAS] [--hasta ISO8601]
  sentinel_baseline.py verify [--ledger R] [--alerts R]
  sentinel_baseline.py selftest
Salida: 0 normal/verificado, 1 anomalias o verificacion fallida, 3 sin datos.
"""
import argparse, hashlib, json, math, os, random, sys, tempfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

LEDGER = os.environ.get("CHRONO_LEDGER_JSONL", "security/ledger/chrono_ledger.jsonl")
BASELINE = os.environ.get("CHRONO_BASELINE", "var/sentinel/baseline.json")
ALERTS = os.environ.get("CHRONO_ALERTS", "var/sentinel/alerts.jsonl")
MIN_RECORDS = 50
ZERO = "0" * 64


def sha(b):
    return hashlib.sha256(b).hexdigest()


def chash(o):
    return sha(json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def parse_ts(v):
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v, timezone.utc)
        s = str(v).strip()
        if s.replace(".", "", 1).isdigit():
            return datetime.fromtimestamp(float(s), timezone.utc)
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        d = datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc)
    except Exception:
        return None


def read_records(path):
    recs, skipped = [], 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                skipped += 1
                continue
            if not isinstance(o, dict):
                skipped += 1
                continue
            ev = o.get("event") or o.get("event_type")
            ts = parse_ts(o.get("timestamp"))
            if not ev or ts is None:
                skipped += 1
                continue
            recs.append((ts, str(ev), sha(line.encode("utf-8"))))
    return recs, skipped


def learn(recs):
    acc = defaultdict(lambda: {"total": 0, "hours": [0] * 24, "buckets": Counter()})
    for ts, ev, _ in recs:
        e = acc[ev]
        e["total"] += 1
        e["hours"][ts.hour] += 1
        e["buckets"][ts.strftime("%Y-%m-%dT%H")] += 1
    first = min(r[0] for r in recs)
    last = max(r[0] for r in recs)
    span = max(1, int((last - first).total_seconds() // 3600) + 1)
    model = {"version": 1, "records": len(recs), "span_hours": span,
             "learned_until": last.isoformat(), "events": {}}
    for ev, e in acc.items():
        mean = e["total"] / span
        var = sum(c * c for c in e["buckets"].values()) / span - mean * mean
        model["events"][ev] = {"total": e["total"], "mean_per_hour": mean,
                               "std_per_hour": math.sqrt(max(var, 0.0)),
                               "hours": e["hours"]}
    return model


def check(recs, model, window_hours, until):
    start = until - timedelta(hours=window_hours)
    win = [r for r in recs if start < r[0] <= until]
    counts = Counter(r[1] for r in win)
    alerts = []
    for ev, n in sorted(counts.items()):
        evid = [r[2] for r in win if r[1] == ev][:20]
        m = model["events"].get(ev)
        if m is None:
            alerts.append({"tipo": "EVENTO_NUEVO", "evento": ev, "cantidad": n, "evidencia": evid,
                "porque": "El evento '%s' nunca aparecio durante el aprendizaje (%d registros)." % (ev, model["records"])})
            continue
        expected = m["mean_per_hour"] * window_hours
        limit = expected + 3 * max(m["std_per_hour"], 1.0) * math.sqrt(window_hours)
        if n >= 5 and n > limit:
            alerts.append({"tipo": "FRECUENCIA", "evento": ev, "cantidad": n, "evidencia": evid,
                "porque": "'%s' ocurrio %d veces en %dh; lo normal es ~%.1f (limite %.1f)." % (ev, n, window_hours, expected, limit)})
        if m["total"] >= 30:
            hours = Counter(r[0].hour for r in win if r[1] == ev)
            for h, c in sorted(hours.items()):
                share = m["hours"][h] / m["total"]
                if share < 0.01:
                    ev_h = [r[2] for r in win if r[1] == ev and r[0].hour == h][:20]
                    alerts.append({"tipo": "HORA_INUSUAL", "evento": ev, "cantidad": c, "evidencia": ev_h,
                        "porque": "'%s' ocurrio %d veces a las %02d:00 UTC, hora en la que casi nunca ocurre (%.1f%% de lo aprendido)." % (ev, c, h, share * 100)})
    return alerts, len(win)


def last_hash(path):
    prev = ZERO
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        prev = json.loads(line).get("hash", prev)
                    except ValueError:
                        pass
    return prev


def cmd_learn(a):
    if not os.path.isfile(a.ledger):
        print("[sentinel-baseline] SIN DATOS: no existe %s" % a.ledger)
        return 3
    recs, skipped = read_records(a.ledger)
    if len(recs) < MIN_RECORDS:
        print("[sentinel-baseline] SIN DATOS SUFICIENTES: %d registros validos (minimo %d, omitidos %d)" % (len(recs), MIN_RECORDS, skipped))
        return 3
    model = learn(recs)
    os.makedirs(os.path.dirname(os.path.abspath(a.baseline)), exist_ok=True)
    with open(a.baseline, "w", encoding="utf-8") as f:
        json.dump(model, f, sort_keys=True)
    print("[sentinel-baseline] Aprendido: %d registros, %d tipos de evento, %dh de historia (omitidos %d)" % (len(recs), len(model["events"]), model["span_hours"], skipped))
    return 0


def cmd_check(a):
    for p, msg in ((a.baseline, "SIN BASELINE: ejecuta 'learn' primero"), (a.ledger, "SIN DATOS: no existe %s" % a.ledger)):
        if not os.path.isfile(p):
            print("[sentinel-baseline] " + msg)
            return 3
    with open(a.baseline, "rb") as f:
        raw = f.read()
    bsha = sha(raw)
    model = json.loads(raw.decode("utf-8"))
    recs, _ = read_records(a.ledger)
    until = parse_ts(a.hasta) if a.hasta else datetime.now(timezone.utc)
    if until is None:
        print("[sentinel-baseline] --hasta no es una fecha valida")
        return 3
    alerts, n = check(recs, model, a.ventana, until)
    print("[sentinel-baseline] Ventana %dh hasta %s: %d eventos analizados" % (a.ventana, until.isoformat(), n))
    if not alerts:
        print("[sentinel-baseline] ESTADO: NORMAL")
        return 0
    adir = os.path.dirname(os.path.abspath(a.alerts))
    snapdir = os.path.join(adir, "baselines")
    os.makedirs(snapdir, exist_ok=True)
    snap = os.path.join(snapdir, bsha + ".json")
    if not os.path.isfile(snap):
        with open(snap, "wb") as f:
            f.write(raw)
    prev = last_hash(a.alerts)
    with open(a.alerts, "a", encoding="utf-8") as f:
        for al in alerts:
            al.update({"baseline_sha256": bsha, "ventana_horas": a.ventana,
                       "hasta": until.isoformat(),
                       "detectado": datetime.now(timezone.utc).isoformat(), "prev": prev})
            al["hash"] = chash(al)
            prev = al["hash"]
            f.write(json.dumps(al, ensure_ascii=False) + "\n")
            print("[ALERTA %s] %s" % (al["tipo"], al["porque"]))
    print("[sentinel-baseline] ESTADO: ANOMALIAS (%d)" % len(alerts))
    return 1


def cmd_verify(a):
    for p in (a.alerts, a.ledger):
        if not os.path.isfile(p):
            print("[sentinel-verify] SIN DATOS: no existe %s" % p)
            return 3
    recs, _ = read_records(a.ledger)
    in_ledger = {r[2] for r in recs}
    snapdir = os.path.join(os.path.dirname(os.path.abspath(a.alerts)), "baselines")
    prev, total, bad = ZERO, 0, 0
    with open(a.alerts, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                print("[sentinel-verify] CADENA ROTA: la linea %d no es valida" % i)
                bad += 1
                break
            h = o.pop("hash", None)
            if o.get("prev") != prev or chash(o) != h:
                print("[sentinel-verify] CADENA ROTA: la alerta %d fue modificada o falta una anterior" % i)
                bad += 1
                break
            prev = h
            total += 1
            snap = os.path.join(snapdir, str(o.get("baseline_sha256")) + ".json")
            if not os.path.isfile(snap):
                print("[sentinel-verify] alerta %d: falta el modelo usado (no reproducible)" % i)
                bad += 1
                continue
            with open(snap, "rb") as sf:
                sraw = sf.read()
            if sha(sraw) != o["baseline_sha256"]:
                print("[sentinel-verify] alerta %d: el modelo guardado fue alterado" % i)
                bad += 1
                continue
            model = json.loads(sraw.decode("utf-8"))
            until = parse_ts(o["hasta"])
            again, _ = check(recs, model, o["ventana_horas"], until)
            same = any(x["tipo"] == o["tipo"] and x["evento"] == o["evento"] and x["cantidad"] == o["cantidad"] for x in again)
            missing = [e for e in o.get("evidencia", []) if e not in in_ledger]
            if not same:
                print("[sentinel-verify] alerta %d: NO REPRODUCIDA con el ledger actual" % i)
                bad += 1
            elif missing:
                print("[sentinel-verify] alerta %d: faltan %d registros de evidencia en el ledger" % (i, len(missing)))
                bad += 1
            else:
                print("[sentinel-verify] alerta %d: REPRODUCIDA (%s %s)" % (i, o["tipo"], o["evento"]))
    print("[sentinel-verify] Alertas revisadas: %d | Problemas: %d" % (total, bad))
    print("[sentinel-verify] Ultimo hash (guardalo fuera del equipo como ancla): %s" % prev)
    return 1 if bad else 0


def cmd_selftest(_):
    rnd = random.Random(7)
    base = datetime(2026, 12, 1, tzinfo=timezone.utc)
    lines = []
    for d in range(14):
        for h in range(24):
            t0 = base + timedelta(days=d, hours=h)
            plan = [("sensor_read", 12), ("sync", 1)]
            if 8 <= h < 18:
                plan.append(("login_ok", 5))
            for ev, k in plan:
                for _ in range(max(0, k + rnd.choice([-1, 0, 1]))):
                    t = t0 + timedelta(seconds=rnd.randint(0, 3599))
                    lines.append({"timestamp": t.isoformat().replace("+00:00", "Z"), "event": ev, "details": "x"})
    d = tempfile.mkdtemp()
    led, bas, alr = (os.path.join(d, n) for n in ("l.jsonl", "b.json", "a.jsonl"))
    with open(led, "w") as f:
        f.write("linea vieja no json\n")
        for o in lines:
            f.write(json.dumps(o) + "\n")
    A = argparse.Namespace
    assert cmd_learn(A(ledger=led, baseline=bas)) == 0
    with open(led, "a") as f:
        for ev, k in (("sensor_read", 12), ("sync", 1), ("login_ok", 5)):
            for i in range(k):
                f.write(json.dumps({"timestamp": "2026-12-15T10:%02d:00Z" % (i * 4), "event": ev}) + "\n")
    assert cmd_check(A(ledger=led, baseline=bas, ventana=1, hasta="2026-12-15T11:00:00Z", alerts=alr)) == 0
    with open(led, "a") as f:
        for i in range(60):
            f.write(json.dumps({"timestamp": "2026-12-16T03:%02d:%02dZ" % (i // 2, (i % 2) * 20), "event": "login_ok"}) + "\n")
        f.write(json.dumps({"timestamp": "2026-12-16T03:30:00Z", "event": "firmware_update"}) + "\n")
    assert cmd_check(A(ledger=led, baseline=bas, ventana=1, hasta="2026-12-16T04:00:00Z", alerts=alr)) == 1
    tipos = {json.loads(l)["tipo"] for l in open(alr)}
    assert {"EVENTO_NUEVO", "FRECUENCIA", "HORA_INUSUAL"} <= tipos, tipos
    assert cmd_verify(A(ledger=led, alerts=alr)) == 0, "verify debe aprobar lo intacto"
    orig = open(alr).read()
    open(alr, "w").write(orig.replace('"cantidad": 59', '"cantidad": 3', 1))
    assert cmd_verify(A(ledger=led, alerts=alr)) == 1, "debe detectar alerta alterada"
    open(alr, "w").write(orig)
    lo = open(led).read().split("\n")
    open(led, "w").write("\n".join(l for l in lo if "firmware_update" not in l))
    assert cmd_verify(A(ledger=led, alerts=alr)) == 1, "debe detectar evidencia borrada"
    print("[sentinel-baseline] SELFTEST: OK")
    return 0


def main():
    p = argparse.ArgumentParser(description="ChronoOS Sentinel baseline")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("learn", "check", "verify"):
        s = sub.add_parser(name)
        s.add_argument("--ledger", default=LEDGER)
        if name != "verify":
            s.add_argument("--baseline", default=BASELINE)
        if name != "learn":
            s.add_argument("--alerts", default=ALERTS)
        if name == "check":
            s.add_argument("--ventana", type=int, default=1)
            s.add_argument("--hasta", default=None)
    sub.add_parser("selftest")
    a = p.parse_args()
    return {"learn": cmd_learn, "check": cmd_check, "verify": cmd_verify, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
