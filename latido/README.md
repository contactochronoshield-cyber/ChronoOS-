# Chrono Latido (prototipo)

Cada nodo envía 90 bytes firmados (Ed25519): sigo vivo, mi integridad, mi alerta.
Usa el primer enlace que confirme; sin enlace, guarda en cola.

```bash
pkg install python python-cryptography   # Termux
cd latido
python demo.py
python -m unittest -v
```

## Límites actuales

- Los enlaces son simulados: falta el adaptador LoRa/ESP32.
- Cola y estado anti-repetición viven en memoria (se pierden al reiniciar).
- La firma prueba quién envió, no oculta el contenido (sin cifrado).
- "Integridad" es lo que declara el propio nodo; requiere TPM o arranque seguro para confiar más.
- La secuencia debe persistirse antes de usarlo en campo.
