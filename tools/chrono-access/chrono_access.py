#!/usr/bin/env python3
"""Chrono Access Receipt (CAR) v0.1 - FUNCIONAL (revision independiente pendiente).

Acceso con dos factores (PIN + TOTP) que deja un RECIBO firmado y encadenado
por cada decision (concedida o denegada), verificable sin conexion.
Usa solo primitivas estandar: scrypt, AES-GCM, HMAC-SHA1 (TOTP, RFC 6238),
Ed25519 y SHA-256. NO inventa criptografia. NO ha sido auditado por terceros.

Uso:
  chrono_access.py enroll USUARIO
  chrono_access.py login  USUARIO [--strict-context]
  chrono_access.py pubkey
  chrono_access.py verify [--pubkey ARCHIVO_O_BASE64]
  chrono_access.py selftest
Datos en $CHRONO_ACCESS_HOME (por defecto ~/.chrono-access).
Salida: 0 correcto, 1 denegado o verificacion fallida, 2 uso incorrecto.
"""
import argparse, base64, getpass, hashlib, hmac, json, os, platform
import socket, struct, sys, tempfile, time, uuid
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HOME = os.environ.get("CHRONO_ACCESS_HOME", os.path.expanduser("~/.chrono-access"))
SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}
MAXMEM = 64 * 1024 * 1024
MIN_PIN = 6
ZERO = "0" * 64


def b64e(b): return base64.b64encode(b).decode("ascii")
def b64d(s): return base64.b64decode(s.encode("ascii"))
def sha(b): return hashlib.sha256(b).hexdigest()
def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
def iso(now): return datetime.fromtimestamp(now, timezone.utc).isoformat().replace("+00:00", "Z")


def kdf(secret, salt):
    return hashlib.scrypt(secret.encode("utf-8"), salt=salt, maxmem=MAXMEM, dklen=32, **SCRYPT)


def write_private(path, data):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def context_fingerprint():
    parts = [platform.system(), platform.machine(), socket.gethostname()]
    for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            parts.append(open(p).read().strip())
            break
        except OSError:
            pass
    return sha("|".join(parts).encode("utf-8"))


class Store:
    def __init__(self, home):
        self.home = home
        os.makedirs(home, mode=0o700, exist_ok=True)
        self.users_p = os.path.join(home, "users.json")
        self.key_p = os.path.join(home, "device_key.b64")
        self.rec_p = os.path.join(home, "receipts.jsonl")

    def users(self):
        if not os.path.isfile(self.users_p):
            return {}
        with open(self.users_p, encoding="utf-8") as f:
            return json.load(f)

    def save_users(self, u):
        write_private(self.users_p, json.dumps(u, sort_keys=True).encode("utf-8"))

    def key(self):
        if os.path.isfile(self.key_p):
            raw = b64d(open(self.key_p).read().strip())
            return Ed25519PrivateKey.from_private_bytes(raw)
        k = Ed25519PrivateKey.generate()
        raw = k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
        write_private(self.key_p, b64e(raw).encode("ascii"))
        return k

    def pub_raw(self):
        return self.key().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)

    def last_hash(self):
        prev = ZERO
        if os.path.isfile(self.rec_p):
            for line in open(self.rec_p, encoding="utf-8"):
                line = line.strip()
                if line:
                    prev = sha(canon(json.loads(line)))
        return prev


# ---- TOTP (RFC 6238) ----
def hotp(secret, counter, digits=6):
    mac = hmac.new(secret, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = mac[-1] & 0x0F
    return str((struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % (10 ** digits)).zfill(digits)


def totp(secret, now, step=30, digits=6):
    return hotp(secret, int(now // step), digits)


def verify_totp(secret, code, now, step=30, window=1):
    base = int(now // step)
    hit = None
    for d in range(-window, window + 1):
        if hmac.compare_digest(str(code).strip().zfill(6), hotp(secret, base + d)):
            hit = base + d
    return hit


# ---- Recibos ----
def emit(store, typ, user, result, reason, risk, now):
    key = store.key()
    pub = store.pub_raw()
    rec = {"version": 1, "receipt_id": uuid.uuid4().hex, "type": typ, "user": str(user)[:64],
           "result": result, "reason": reason, "risk": risk, "issued_at": iso(now),
           "issuer": sha(pub)[:16], "alg": "ed25519", "prev": store.last_hash()}
    rec["signature"] = b64e(key.sign(canon(rec)))
    with open(store.rec_p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
    return rec


def verify_receipts(path, pub_raw):
    """Devuelve (ok, cantidad, problemas, ultimo_hash)."""
    if not os.path.isfile(path):
        return False, 0, ["no existe el archivo de recibos"], ZERO
    pub = Ed25519PublicKey.from_public_bytes(pub_raw)
    prev, n, problems, seen = ZERO, 0, [], set()
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            sig = b64d(rec.pop("signature"))
            full = dict(rec, signature=b64e(sig))
        except Exception:
            problems.append("recibo %d: formato invalido" % i)
            break
        if rec.get("prev") != prev:
            problems.append("recibo %d: cadena rota (falta o cambio un recibo anterior)" % i)
            break
        try:
            pub.verify(sig, canon(rec))
        except InvalidSignature:
            problems.append("recibo %d: firma invalida" % i)
            break
        if rec.get("receipt_id") in seen:
            problems.append("recibo %d: identificador repetido" % i)
            break
        seen.add(rec.get("receipt_id"))
        prev = sha(canon(full))
        n += 1
    return (not problems), n, problems, prev


# ---- Operaciones ----
def enroll(store, user, pin, now, ctx):
    users = store.users()
    if not user or user in users:
        raise ValueError("usuario vacio o ya existente")
    if len(pin) < MIN_PIN:
        raise ValueError("el PIN debe tener al menos %d caracteres" % MIN_PIN)
    salt, salt2, nonce, secret = os.urandom(16), os.urandom(16), os.urandom(12), os.urandom(20)
    enc = AESGCM(kdf(pin, salt2)).encrypt(nonce, secret, user.encode("utf-8"))
    users[user] = {"salt": b64e(salt), "pin_hash": b64e(kdf(pin, salt)), "salt2": b64e(salt2),
                   "nonce": b64e(nonce), "totp_enc": b64e(enc), "failures": 0, "locked_until": 0,
                   "last_step": 0, "contexts": [ctx], "created": iso(now)}
    store.save_users(users)
    emit(store, "ENROLL", user, "granted", "enrolled", {"context": "match"}, now)
    b32 = base64.b32encode(secret).decode("ascii").rstrip("=")
    return b32, "otpauth://totp/ChronoAccess:%s?secret=%s&issuer=ChronoAccess" % (user, b32)


def login(store, user, pin, code, now, ctx, strict_context=False):
    users = store.users()
    u = users.get(user)
    if u is None:
        kdf(pin, b"\0" * 16)  # iguala el tiempo de respuesta
        emit(store, "ACCESS", user, "denied", "invalid_credentials", {"context": "unknown"}, now)
        return False, "credenciales invalidas"
    if now < u["locked_until"]:
        emit(store, "ACCESS", user, "denied", "locked", {"context": "unknown"}, now)
        return False, "cuenta bloqueada temporalmente"
    pin_ok = hmac.compare_digest(kdf(pin, b64d(u["salt"])), b64d(u["pin_hash"]))
    step = None
    if pin_ok:
        secret = AESGCM(kdf(pin, b64d(u["salt2"]))).decrypt(b64d(u["nonce"]), b64d(u["totp_enc"]), user.encode("utf-8"))
        step = verify_totp(secret, code, now)
    if not (pin_ok and step is not None and step > u["last_step"]):
        u["failures"] += 1
        if u["failures"] >= 3:
            u["locked_until"] = now + min(900, 30 * 2 ** (u["failures"] - 3))
        store.save_users(users)
        emit(store, "ACCESS", user, "denied", "invalid_credentials", {"context": "unknown"}, now)
        return False, "credenciales invalidas"
    ctx_res = "match" if ctx in u["contexts"] else "changed"
    u["failures"], u["locked_until"], u["last_step"] = 0, 0, step
    store.save_users(users)
    if ctx_res == "changed" and strict_context:
        emit(store, "ACCESS", user, "denied", "context_changed", {"context": ctx_res}, now)
        return False, "contexto distinto al registrado"
    emit(store, "ACCESS", user, "granted", "ok", {"context": ctx_res}, now)
    return True, "acceso concedido" + ("" if ctx_res == "match" else " (AVISO: contexto distinto)")


# ---- CLI ----
def cmd_enroll(a):
    pin = getpass.getpass("PIN nuevo (min %d caracteres): " % MIN_PIN)
    if pin != getpass.getpass("Repite el PIN: "):
        print("[chrono-access] Los PIN no coinciden")
        return 1
    try:
        b32, uri = enroll(Store(HOME), a.usuario, pin, time.time(), context_fingerprint())
    except ValueError as e:
        print("[chrono-access] %s" % e)
        return 1
    print("[chrono-access] Usuario registrado: %s" % a.usuario)
    print("[chrono-access] Clave para tu app de codigos (guardala ahora, no se vuelve a mostrar):")
    print("  %s\n  %s" % (b32, uri))
    return 0


def cmd_login(a):
    pin = getpass.getpass("PIN: ")
    code = input("Codigo de 6 digitos: ")
    ok, msg = login(Store(HOME), a.usuario, pin, code, time.time(), context_fingerprint(), a.strict_context)
    print("[chrono-access] %s" % msg.upper() if ok else "[chrono-access] DENEGADO: %s" % msg)
    return 0 if ok else 1


def load_pub(arg, store):
    if arg is None:
        return store.pub_raw()
    txt = open(arg).read().strip() if os.path.isfile(arg) else arg
    return b64d(txt)


def cmd_verify(a):
    store = Store(HOME)
    ok, n, problems, last = verify_receipts(store.rec_p, load_pub(a.pubkey, store))
    for p in problems:
        print("[chrono-access] " + p)
    print("[chrono-access] Recibos revisados: %d | %s" % (n, "CADENA Y FIRMAS CORRECTAS" if ok else "VERIFICACION FALLIDA"))
    print("[chrono-access] Ultimo hash (guardalo fuera del equipo como ancla): %s" % last)
    return 0 if ok else 1


def cmd_pubkey(_):
    print(b64e(Store(HOME).pub_raw()))
    return 0


def cmd_selftest(_):
    # Vector oficial RFC 6238 (SHA-1, 8 digitos, t=59): 94287082
    assert hotp(b"12345678901234567890", 59 // 30, 8) == "94287082", "vector RFC 6238"
    d = tempfile.mkdtemp()
    s = Store(d)
    t0 = 1_800_000_000.0
    b32, _ = enroll(s, "alicia", "pin-seguro-1", t0, "ctxA")
    try:
        enroll(s, "bob", "123", t0, "ctxA"); assert False, "PIN corto debe rechazarse"
    except ValueError:
        pass
    secret = base64.b32decode(b32 + "=" * (-len(b32) % 8))
    ok, _ = login(s, "alicia", "pin-seguro-1", totp(secret, t0 + 30), t0 + 30, "ctxA"); assert ok, "login correcto"
    ok, _ = login(s, "alicia", "pin-seguro-1", totp(secret, t0 + 30), t0 + 31, "ctxA"); assert not ok, "repeticion del codigo"
    ok, _ = login(s, "alicia", "otro-pin-xx", totp(secret, t0 + 60), t0 + 60, "ctxA"); assert not ok, "PIN malo"
    ok, _ = login(s, "alicia", "pin-seguro-1", "000000", t0 + 61, "ctxA"); assert not ok, "codigo malo"
    ok, _ = login(s, "alicia", "otro-pin-xx", "000000", t0 + 62, "ctxA"); assert not ok, "tercer fallo"
    ok, msg = login(s, "alicia", "pin-seguro-1", totp(secret, t0 + 63), t0 + 63, "ctxA")
    assert not ok and "bloqueada" in msg, "debe estar bloqueada aunque las credenciales sean correctas"
    ok, _ = login(s, "alicia", "pin-seguro-1", totp(secret, t0 + 200), t0 + 200, "ctxA"); assert ok, "tras la espera"
    ok, msg = login(s, "alicia", "pin-seguro-1", totp(secret, t0 + 260), t0 + 260, "ctxB")
    assert ok and "AVISO" in msg, "contexto distinto: aviso, sin bloqueo"
    ok, msg = login(s, "alicia", "pin-seguro-1", totp(secret, t0 + 330), t0 + 330, "ctxB", True)
    assert not ok and "contexto" in msg, "modo estricto"
    ok, _ = login(s, "nadie", "xxxxxxxx", "123456", t0 + 400, "ctxA"); assert not ok, "usuario inexistente"
    raw = open(s.users_p).read()
    assert "pin-seguro-1" not in raw and b32 not in raw, "el PIN y la clave TOTP no deben estar en claro"
    pub = s.pub_raw()
    good, n, problems, _ = verify_receipts(s.rec_p, pub)
    assert good and n >= 10, problems
    lines = open(s.rec_p).read().splitlines()
    orig = "\n".join(lines) + "\n"
    open(s.rec_p, "w").write(orig.replace('"result":"granted"', '"result":"denied"', 1) if '"result":"granted"' in orig
                              else orig.replace('"result": "granted"', '"result": "denied"', 1))
    assert not verify_receipts(s.rec_p, pub)[0], "recibo alterado"
    open(s.rec_p, "w").write("\n".join(lines[:3] + lines[4:]) + "\n")
    assert not verify_receipts(s.rec_p, pub)[0], "recibo borrado"
    open(s.rec_p, "w").write(orig)
    other = Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    assert not verify_receipts(s.rec_p, other)[0], "llave publica equivocada"
    assert verify_receipts(s.rec_p, pub)[0], "restaurado"
    assert (os.stat(s.users_p).st_mode & 0o077) == 0 and (os.stat(s.key_p).st_mode & 0o077) == 0, "permisos 0600"
    print("[chrono-access] SELFTEST: OK (%d recibos verificados)" % n)
    return 0


def main():
    p = argparse.ArgumentParser(description="Chrono Access Receipt v0.1 (v0.1)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("enroll").add_argument("usuario")
    lg = sub.add_parser("login"); lg.add_argument("usuario"); lg.add_argument("--strict-context", action="store_true")
    sub.add_parser("pubkey")
    sub.add_parser("verify").add_argument("--pubkey", default=None)
    sub.add_parser("selftest")
    a = p.parse_args()
    return {"enroll": cmd_enroll, "login": cmd_login, "pubkey": cmd_pubkey,
            "verify": cmd_verify, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
