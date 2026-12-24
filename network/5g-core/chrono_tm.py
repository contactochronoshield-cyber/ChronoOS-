#!/usr/bin/env python3
"""ChronoOS - Máquina del tiempo: cambios con reversión automática e historial firmado.

Protege carpetas de configuración (p. ej. /etc/open5gs). No revierte bases de datos.
  aplicar CARPETA --segundos 120 [--recargar CMD] -- COMANDO...
  confirmar            conserva el cambio pendiente
  volver N             regresa a la copia N (también pide confirmación)
  historia             lista y verifica el historial
  revisar [--arranque] revierte pendientes vencidos (usar --arranque al encender)
"""
import argparse, fcntl, getpass, hashlib, hmac, json, os, shutil, subprocess, sys, tarfile, tempfile, time
from contextlib import contextmanager
from pathlib import Path

STORE = Path(os.environ.get("CHRONO_TM", "~/.chrono-tm")).expanduser().resolve()
LOG, PEND = STORE / "log.jsonl", STORE / "pendiente.json"


def llave():
    f = STORE / "llave"
    if not f.exists():
        fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.write(fd, os.urandom(32))
        os.close(fd)
    return f.read_bytes()


@contextmanager
def candado():
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(STORE / "lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def firma(e):
    return hmac.new(llave(), json.dumps(e, sort_keys=True).encode(), hashlib.sha256).hexdigest()


def historial():
    """Lee el historial y falla si alguien lo alteró."""
    entradas, previa = [], ""
    for linea in LOG.read_text().splitlines() if LOG.exists() else []:
        e = json.loads(linea)
        mac = e.pop("mac")
        if e["previa"] != previa or not hmac.compare_digest(mac, firma(e)):
            sys.exit("ALERTA: el historial fue alterado")
        previa = mac
        entradas.append({**e, "mac": mac})
    return entradas


def anotar(accion, **datos):
    h = historial()
    e = {"n": len(h) + 1, "previa": h[-1]["mac"] if h else "", "accion": accion,
         "quien": os.environ.get("SUDO_USER") or getpass.getuser(),
         "cuando": time.strftime("%Y-%m-%d %H:%M:%S"), **datos}
    with LOG.open("a") as f:
        f.write(json.dumps({**e, "mac": firma(e)}) + "\n")
    return e["n"]


def copiar(carpeta):
    """Guarda una copia y la registra. Devuelve su número."""
    n = len(historial()) + 1
    archivo = STORE / f"copia-{n}.tar"
    with tarfile.open(archivo, "w") as t:
        t.add(carpeta, arcname=".")
    sha = hashlib.sha256(archivo.read_bytes()).hexdigest()
    return anotar("copia", carpeta=str(carpeta), sha=sha)


def restaurar(n):
    e = next((x for x in historial() if x["n"] == n and x["accion"] == "copia"), None)
    if not e:
        sys.exit(f"No existe la copia {n}")
    archivo, destino = STORE / f"copia-{n}.tar", Path(e["carpeta"])
    if hashlib.sha256(archivo.read_bytes()).hexdigest() != e["sha"]:
        sys.exit("ALERTA: la copia fue alterada")
    nueva = Path(tempfile.mkdtemp(dir=destino.parent))
    with tarfile.open(archivo) as t:
        extra = {"filter": "fully_trusted"} if hasattr(tarfile, "fully_trusted_filter") else {}
        t.extractall(nueva, **extra)
    vieja = Path(f"{nueva}.vieja")
    if destino.exists():
        destino.rename(vieja)
    nueva.rename(destino)
    shutil.rmtree(vieja, ignore_errors=True)


def recargar(cmd):
    if cmd and subprocess.call(cmd, shell=True) != 0:
        print("AVISO: falló el comando de recarga", file=sys.stderr)


def revertir(p, motivo):
    restaurar(p["copia"])
    recargar(p["recargar"])
    PEND.unlink()
    anotar("revertido", copia=p["copia"], motivo=motivo)


def iniciar(carpeta, segundos, cmd_recarga, cambio):
    """Copia, arranca el vigía y solo entonces hace el cambio."""
    with candado():
        if PEND.exists():
            sys.exit("Ya hay un cambio pendiente: confírmalo o espera la reversión")
        n = copiar(carpeta)
        p = {"copia": n, "recargar": cmd_recarga, "vence": time.time() + segundos}
        PEND.write_text(json.dumps(p))
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "_vigia", str(n)],
                         start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=(STORE / "vigia.err").open("a"))
    try:
        ok = cambio()
    except BaseException:
        ok = False
    with candado():
        if not PEND.exists():
            sys.exit("El plazo venció: el cambio se revirtió")
        if not ok:
            revertir(p, "falló el cambio")
            sys.exit("El cambio falló: revertido")
        recargar(cmd_recarga)
    print(f"Aplicado. Escribe 'confirmar' antes de {segundos}s o volverá a la copia {n}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    a = sub.add_parser("aplicar")
    a.add_argument("carpeta")
    a.add_argument("comando", nargs="+")
    v = sub.add_parser("volver")
    v.add_argument("n", type=int)
    for s in (a, v):
        s.add_argument("--segundos", type=int, default=120)
        s.add_argument("--recargar", default="")
    sub.add_parser("confirmar")
    sub.add_parser("historia")
    sub.add_parser("revisar").add_argument("--arranque", action="store_true")
    sub.add_parser("_vigia").add_argument("n", type=int)
    x = ap.parse_args()

    if x.orden == "aplicar":
        carpeta = Path(x.carpeta).resolve()
        if not carpeta.is_dir() or STORE.is_relative_to(carpeta) or carpeta == Path.cwd():
            sys.exit("Carpeta no válida (debe existir, no contener el historial ni ser la actual)")
        iniciar(carpeta, x.segundos, x.recargar, lambda: subprocess.call(x.comando) == 0)
    elif x.orden == "volver":
        with candado():
            e = next((e for e in historial() if e["n"] == x.n and e["accion"] == "copia"), None)
        if not e:
            sys.exit(f"No existe la copia {x.n}")
        iniciar(Path(e["carpeta"]), x.segundos, x.recargar, lambda: restaurar(x.n) or True)
    elif x.orden == "_vigia":
        while True:
            with candado():
                p = json.loads(PEND.read_text()) if PEND.exists() else None
                if not p or p["copia"] != x.n:
                    return
                if time.time() >= p["vence"]:
                    return revertir(p, "sin confirmación")
            time.sleep(1)
    else:
        with candado():
            p = json.loads(PEND.read_text()) if PEND.exists() else None
            if x.orden == "historia":
                for e in historial():
                    print(e["n"], e["cuando"], e["quien"], e["accion"], e.get("carpeta", e.get("copia", "")))
            elif x.orden == "confirmar":
                if not p or time.time() >= p["vence"]:
                    sys.exit("No hay un cambio que confirmar a tiempo")
                PEND.unlink()
                anotar("confirmado", copia=p["copia"])
                print("Cambio confirmado")
            elif p and (x.arranque or time.time() >= p["vence"]):
                revertir(p, "revisión")
                print("Cambio revertido")


if __name__ == "__main__":
    main()
