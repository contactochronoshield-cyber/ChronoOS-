# Chrono Access Receipt (CAR) — v0.1

Acceso con **PIN + código TOTP** que deja un **recibo firmado y encadenado**
por cada intento (concedido o denegado), **verificable sin conexión**.

**Estado: v0.1 funcional.** Revisión criptográfica independiente: pendiente.
Usa solo criptografía estándar (scrypt, AES-GCM, TOTP RFC 6238, Ed25519, SHA-256).
Si la revisas, escríbenos: toda crítica es bienvenida.

## Probarlo en 1 minuto

    # Termux:  pkg install python python-cryptography
    # Otros:   pip install cryptography
    git clone https://github.com/contactochronoshield-cyber/ChronoOS-
    cd ChronoOS-/tools/chrono-access
    python3 chrono_access.py selftest
    python3 chrono_access.py enroll alicia     # muestra la clave para tu app de códigos
    python3 chrono_access.py login alicia
    python3 chrono_access.py verify            # comprueba cadena y firmas

## Qué lo diferencia

1. **Recibo de acceso:** cada decisión queda firmada (Ed25519) y encadenada
   por hash; borrar o editar un recibo rompe la verificación.
2. **Sin servidor ni internet:** todo se verifica en local.
3. **Contexto como señal, no como secreto:** si el equipo cambia, se avisa
   en el recibo (o se deniega con `--strict-context`).
4. **Defensas básicas:** scrypt con sal, secreto TOTP cifrado con el PIN,
   bloqueo creciente tras fallos, rechazo de códigos repetidos, PIN fuera
   de la línea de comandos.

## Qué NO hace todavía (hoja de ruta)

- WebAuthn/FIDO2 (resistente a phishing): v0.2.
- Sesión atada al dispositivo (robar el token no basta): v0.2.
- Integración con el ledger de ChronoOS: v0.2.
- Revisión criptográfica independiente: pendiente.

El ancla: `verify` imprime el último hash; guárdalo fuera del equipo.
Quien controle todo el equipo podría rehacer la cadena, y el ancla lo delata.

## Licencia

Esta carpeta se licencia por separado: ver `LICENSE` (Apache-2.0).
