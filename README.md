# ChronoOS 1.4

**Gestión segura de redes 5G privadas y registro verificable para entornos industriales.**
Desarrollado en Colombia por Chrono Shield Networks.

## Qué incluye

| Componente | Qué hace |
|---|---|
| Núcleo 5G privado | Instalador de Open5GS y MongoDB para Ubuntu 22.04 y 24.04 |
| API de gestión 5G | Acceso con token; nodos, redes, telemetría y alta o baja de SIMs |
| Registro encadenado | Cada evento queda enlazado con el anterior mediante su huella |
| Motor de reglas con aprobación | Las acciones sensibles esperan la decisión de una persona |
| Máquina del tiempo | Revierte cambios de configuración que nadie confirma |

## Instalación del núcleo 5G

En un servidor Ubuntu dedicado:

```sh
cd network/5g-core
sudo ./deploy_chrono_5g.sh check
sudo ./deploy_chrono_5g.sh install
sudo ./deploy_chrono_5g.sh status
```

## API de gestión

```sh
cd network/5g-core
pip install -r requirements.txt uvicorn
export CHRONO_API_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Para crear las SIM en Open5GS, definir `CHRONO_OPEN5GS_ENABLED=1`.

## Máquina del tiempo

```sh
sudo python3 network/5g-core/chrono_tm.py aplicar /etc/open5gs --segundos 600 -- nano /etc/open5gs/amf.yaml
sudo python3 network/5g-core/chrono_tm.py confirmar
```

## Verificación

```sh
make test
cd network/5g-core && python -m pytest tests
```

## Alcance de esta versión

- La radio (antena) y el espectro se definen y validan en cada proyecto.
- La integración con PLC, OPC UA y control de maquinaria no está incluida.
- Las reglas sobre vehículos y PLC registran avisos; no aíslan equipos.
- La aplicación Android presenta una simulación visual de planta.

## Licencia y contacto

Condiciones de uso en [LICENSE](LICENSE) y [EVALUATION-LICENSE.md](EVALUATION-LICENSE.md).
El uso comercial se acuerda con Chrono Shield Networks.

Teléfono: 316 493 7227 ·
[LinkedIn](https://www.linkedin.com/in/chrono-systems-a55a503a0)
