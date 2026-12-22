<!-- CHRONOOS-INTERNATIONAL-README -->
<div align="center">

# ChronoOS

### Secure Infrastructure · Connected Systems · Digital Sovereignty

**Open-source infrastructure engineering by Chrono Shield Networks.**

Building technology for secure systems, telecommunications, networking, edge computing and digital sovereignty.

[![Stars](https://img.shields.io/github/stars/contactochronoshield-cyber/ChronoOS-?style=for-the-badge&logo=github)](https://github.com/contactochronoshield-cyber/ChronoOS-/stargazers)
[![Forks](https://img.shields.io/github/forks/contactochronoshield-cyber/ChronoOS-?style=for-the-badge&logo=git)](https://github.com/contactochronoshield-cyber/ChronoOS-/forks)
[![Issues](https://img.shields.io/github/issues/contactochronoshield-cyber/ChronoOS-?style=for-the-badge)](https://github.com/contactochronoshield-cyber/ChronoOS-/issues)
[![Last Commit](https://img.shields.io/github/last-commit/contactochronoshield-cyber/ChronoOS-?style=for-the-badge)](https://github.com/contactochronoshield-cyber/ChronoOS-/commits/main)

[Website](https://chronoshieldnetworks.com) ·
[GitHub](https://github.com/contactochronoshield-cyber) ·
[Issues](https://github.com/contactochronoshield-cyber/ChronoOS-/issues) ·
[Contributors](https://github.com/contactochronoshield-cyber/ChronoOS-/graphs/contributors)

</div>

---

## What is ChronoOS?

ChronoOS is an open-source infrastructure software project focused on secure system engineering, network infrastructure, telecommunications, edge computing, hardware security and digital sovereignty.

Developed by Chrono Shield Networks, the project brings together system-level utilities and engineering components for connected, resilient and manageable digital environments.

## Engineering focus

- **Operating infrastructure:** system-level tools and components.
- **Cybersecurity:** integrity, authentication and hardware-oriented protection.
- **Networking:** network infrastructure and telecommunications.
- **Edge computing:** distributed and connected environments.
- **IoT and hardware:** device-oriented infrastructure and tooling.
- **Digital sovereignty:** greater control over technological infrastructure.

## Open-source project activity

Follow the real-time development of ChronoOS:

| Metric | GitHub |
|---|---|
| Stars | [View stargazers](https://github.com/contactochronoshield-cyber/ChronoOS-/stargazers) |
| Forks | [View forks](https://github.com/contactochronoshield-cyber/ChronoOS-/forks) |
| Contributors | [View contributors](https://github.com/contactochronoshield-cyber/ChronoOS-/graphs/contributors) |
| Commit activity | [View development](https://github.com/contactochronoshield-cyber/ChronoOS-/graphs/commit-activity) |
| Releases | [View releases](https://github.com/contactochronoshield-cyber/ChronoOS-/releases) |

## Join the project

We welcome developers, systems engineers, cybersecurity researchers and open-source contributors interested in infrastructure, networking, telecommunications and edge computing.

Explore the source code, review open issues and contribute improvements.

**Project website:** https://chronoshieldnetworks.com

**Organization:** https://github.com/contactochronoshield-cyber

---

# ChronoOS
### Independent infrastructure and sovereign systems project

ChronoOS is an operating-system and infrastructure project developed by
**Chrono Shield Networks**, bringing together system software, cybersecurity,
event integrity, networking, IoT, edge computing, and developer tools.

**Chrono Shield Networks** — technology organization
**Chrono Shield Networks** — infrastructure and telecommunications

ChronoOS is open for independent technical evaluation. Developers, researchers,
and companies can download and test the publicly available code and evaluation
images **without requesting prior authorization**.

[Source code](https://github.com/contactochronoshield-cyber/ChronoOS-) ·
[Issues](https://github.com/contactochronoshield-cyber/ChronoOS-/issues) ·
[Discussions](https://github.com/contactochronoshield-cyber/ChronoOS-/discussions)

## Project overview

ChronoOS brings together the following technology areas:

- System initialization, core utilities, and diagnostics.
- Chrono Ledger event records with hash chaining.
- Sentinel monitoring, event analysis, and security tooling.
- Chrono IoT Engine and device-event processing.
- Chrono CAN Guard for simulated CAN traffic and anomaly scenarios.
- ChronoOS 1.3 command-line tools, persistent event queue, signed-batch
  receiver, node identity, and update-verification workflows.
- Chrononet, edge, sensor, and connectivity-related components.
- Chrono CI Healer for diagnosing selected CI failures.

The repository contains multiple components and execution environments. Use
the instructions below to build and evaluate the parts relevant to your work.

## Build and test

Requirements: Bash, GNU Make, GCC, Python 3, and OpenSSL development headers
for components that link against libcrypto.

From the repository root:

```bash
make build
make check
make security
make integration
make test
```

ChronoOS 1.3 Python tests:

```bash
python3 chronoos-1.3/tests_cli.py
python3 chronoos-1.3/tests_phase4.py
```

A successful test run applies only to the tests that actually ran and the
environment in which they ran. It is not a certification or a complete
security audit.

## Run component evaluations

### Chrono CAN Guard

```bash
make build
./bin/chrono-can-guard demo
```

This runs the available simulated CAN scenario. It does not transmit frames to
a real vehicle or establish automotive safety certification.

### Chrono IoT Engine

```bash
make build
./bin/chrono-iot-demo
```

Review the script and its output to understand the scenario and data being
processed. Simulated input does not establish that physical sensors are
connected or that a field deployment has been validated.

### ChronoOS 1.3 on Termux

This is the ChronoOS 1.3 command-line environment running within Android
Termux; it is not a replacement for Android's operating system.

```bash
pkg update
pkg install python python-cryptography
chmod +x chronoos-1.3/chrono
mkdir -p ~/bin
ln -sf "$PWD/chronoos-1.3/chrono" ~/bin/chrono
```

If `~/bin` is not in `PATH`:

```bash
echo 'export PATH="$HOME/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

Check the installation:

```bash
chrono --help
chrono doctor
chrono status
chrono caps
```

Other available commands include:

```bash
chrono queue
chrono logs
chrono event KIND "message"
chrono daemon start
chrono daemon status
chrono daemon stop
chrono node
chrono server run
chrono server list
```

Review `chronoos-1.3/README.md` before server, enrollment, revocation, or
update operations. Protect private keys and use encrypted transport and
appropriate access controls.

## ARM64 system image

The repository may include an ARM64 initramfs image under `boot/`. Check the
repository's `boot/` directory for the exact image filename and accompanying
checksums. A test image should be run in an isolated QEMU virtual machine.

Example QEMU invocation (adjust the kernel and image paths to the files
provided by the checked-out revision):

```bash
qemu-system-aarch64 \
  -machine virt -cpu cortex-a57 -m 1024 \
  -nographic \
  -kernel PATH_TO_KERNEL_IMAGE \
  -initrd PATH_TO_CHRONOOS_INITRAMFS
```

An initramfs boot in QEMU demonstrates boot-path execution in that virtual
configuration. It does not by itself establish hardware compatibility,
production readiness, or validation of every subsystem.

## Open evaluation — no permission request required

**Developers, researchers, students, and companies are welcome to test the
publicly available ChronoOS materials. No registration, invitation, or prior
written authorization is required for evaluation within the scope of
[EVALUATION-LICENSE.md](EVALUATION-LICENSE.md).**

You can:

1. Clone or download the public repository.
2. Build the components supported by your environment.
3. Run the documented tests and isolated evaluations.
4. Open an issue with reproducible findings.
5. Submit a pull request with proposed documentation or code changes.

Use test data and isolated environments. Do not connect experimental builds to
production, safety-critical, vehicle, medical, or other critical systems.


## Chrono Vault — Cryptographic File Protection

Chrono Vault is a file-protection component within the ChronoOS security
ecosystem.

### Implemented capabilities

- AES-256-CTR encryption.
- HMAC-SHA-256 authentication and integrity verification.
- Separate encryption and authentication key derivation.
- Exact plaintext recovery verification before encrypted output installation.
- Rejection of incorrect keys and modified encrypted files.
- Protection against overwriting existing files.
- Temporary test-key support through `CHRONO_KEY_FILE`.

### Security validation

The isolated Chrono Vault test suite completed:

| Test | Result |
|---|---|
| Script syntax | PASS |
| Encryption and pre-installation verification | PASS |
| Exact recovery | PASS |
| Incorrect-key rejection | PASS |
| Tampered-file rejection | PASS |
| Existing encrypted-output preservation | PASS |
| Existing recovery-destination preservation | PASS |
| **Total** | **7/7 PASS** |

The Sentinel integrated test runner also completed with **8/8 tests passed**,
including the Chrono Vault suite.

These results represent controlled local tests, not independent security
certification or production qualification.

**Cryptographic scope:** the current implementation uses conventional
symmetric cryptography (AES-256-CTR and HMAC-SHA-256). It is not a
post-quantum cryptographic implementation. Post-quantum key establishment
remains a separate architectural direction.

Production deployments require secure key generation, backup, rotation,
recovery and access-control procedures. Never commit master keys or secrets.

## Sentinel — Integrated Security Validation

Sentinel brings together security-oriented components and controlled event
validation within the ChronoOS ecosystem.

The current integrated test runner validates component availability,
Ledger chain integrity, temporary authentication fixtures and Chrono Vault.

Latest locally observed result:

- Sentinel integrated runner: **8/8 passed**.
- Chrono Vault isolated suite: **7/7 passed**.
- Controlled telecom event fixture: `CHRONO-TEST-001`.

The telecom event fixture represents a simulated security event in a
controlled test environment. It is not evidence of a real-world attack.

## ChronoOS Anywhere — Android and Termux

The repository includes a Termux launcher at
`platforms/termux/chrono`.

Available command groups:

- `help`: display usage.
- `version`: inspect available versions.
- `doctor`: inspect the Android/Termux environment.
- `status`: query ChronoCTL status.
- `services`: query service information.
- `logs`: access the log interface.

The launcher requires the ChronoCTL component for operational commands.
Availability depends on the installed components and execution environment.

## Chrono Latido — mensajería de presencia firmada

Chrono Latido implementa mensajes de presencia firmados mediante Ed25519.
Su formato de mensaje tiene 90 bytes e incorpora validación de firma
y protección frente a repetición.

El componente incluye una cola en memoria y adaptadores de transporte
mediante callbacks. La conexión física con fibra, 5G, LoRa o radios
externas requiere sus respectivos adaptadores y configuración.

Consulta también la documentación de [Chrono Latido](latido/README.md).

Para ejecutar las pruebas automatizadas:

```bash
cd latido
python -m unittest -v
```

La validación del componente no implica que exista una conexión física
activa con una red o dispositivo externo.

## Chrono 5G Core y Chrono Private Networks

Chrono 5G Core incorpora una API propia de gestión de infraestructura
de telecomunicaciones, con persistencia SQLite, autenticación para rutas
protegidas y registro transaccional de auditoría.

### Funcionalidades implementadas

- Registro y consulta de nodos.
- Gestión de redes y suscriptores.
- Registro y consulta de telemetría.
- Protección de identificadores IMSI en el almacenamiento de la API.
- Cola transaccional de auditoría y preparación para Chrono Ledger.

### API de gestión

La API se inicia mediante `network/5g-core/start.sh` y escucha por defecto
en `127.0.0.1:8050`. Las rutas protegidas utilizan autenticación Bearer.
El token se almacena localmente en `~/.chrono-5g-api.token`.

Ejemplo de consulta local:

```bash
TOKEN_FILE="$HOME/.chrono-5g-api.token"
[[ -s "$TOKEN_FILE" ]] || { echo "[ERROR] Token no encontrado" >&2; exit 1; }
TOKEN="$(<"$TOKEN_FILE")"
curl -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:8050/api/nodes
```

### Integración con Open5GS

Open5GS es un proyecto externo de núcleo móvil 4G/5G considerado para
integración con Chrono. El instalador se encuentra en
`network/5g-core/deploy_chrono_5g.sh`.

La API de gestión de Chrono y Open5GS son componentes distintos.
La API actual no demuestra que Open5GS esté instalado, conectado ni
que los suscriptores estén aprovisionados en un núcleo móvil.

Un despliegue completo requiere un servidor Linux compatible, systemd
real, capacidades de red y kernel necesarias para el plano de usuario,
además de la configuración de RAN y equipos de usuario.
Termux y Ubuntu ejecutado dentro de PRoot no constituyen un entorno
de despliegue completo del núcleo móvil.

## Contributing

We welcome reproducible bug reports, test results, documentation improvements,
architecture discussions, and code contributions.

- [Open an issue](https://github.com/contactochronoshield-cyber/ChronoOS-/issues)
- [Start a discussion](https://github.com/contactochronoshield-cyber/ChronoOS-/discussions)
- [Submit a pull request](https://github.com/contactochronoshield-cyber/ChronoOS-/pulls)

Never include passwords, tokens, private keys, personal data, or confidential
customer information in issues or pull requests. See [SECURITY.md](SECURITY.md)
if present, or report suspected vulnerabilities privately to
contactochronoshield@gmail.com.

## Documentation

- `chronoos-1.3/README.md`
- `chronoos-1.3/SECURITY-AND-READINESS.md`
- `platforms/termux/README.md`
- `sentinel/README.md`
- `chrono-ci-healer/README.md`

## Project status

ChronoOS is an actively developed software project. Capabilities vary by
component, platform, and test coverage. Consult the source, component
documentation, and test results when evaluating a specific feature.

## License

The source and project assets remain proprietary to Chrono Shield Networks,
subject to the public evaluation permission in
[EVALUATION-LICENSE.md](EVALUATION-LICENSE.md). Evaluation is permitted
without prior authorization; commercial deployment, redistribution, and
derivative distribution require a separate written agreement.

---

**ChronoOS — Building independent infrastructure for a more connected and
resilient world.**

Developed by **Chrono Shield Networks**.


---

<!-- CHRONO-HARDWARE-ASSURANCE -->
# Chrono Hardware Assurance

ChronoOS incorpora un motor de inventario de hardware para identificar
el entorno donde se ejecuta y registrar las interfaces que el sistema
puede observar. Está diseñado para servir como base de compatibilidad
entre equipos Android, Linux, routers y dispositivos conectados.

## Disponible ahora

- Inventario de plataforma, arquitectura y versión de Python.
- Lectura de información de CPU, memoria y almacenamiento cuando el
  sistema operativo permite acceder a ella.
- Detección de interfaces de red expuestas por el host.
- Detección de puertos USB/serial disponibles.
- Detección de controladores Bluetooth e interfaces de sensores cuando
  son visibles para el proceso.
- Información de dispositivo Android mediante propiedades del sistema.
- Información de placa y versión de OpenWrt cuando las herramientas
  correspondientes están disponibles.
- Informe JSON con fecha, capacidades detectadas y capacidades omitidas.
- Pruebas automatizadas del motor mediante Python unittest.
- Workflow de GitHub Actions para ejecutar las pruebas en cambios
  y solicitudes de integración.

## Ejecución

Requisito: Python 3.

Desde la raíz del repositorio:

```bash
python tools/chrono-hw/chrono_hw.py --pretty
```

Para guardar un informe:

```bash
python tools/chrono-hw/chrono_hw.py --pretty \
  --output chrono-hardware-report.json
```

Para ejecutar las pruebas:

```bash
python -m unittest discover -s tests/hardware -v
```

En Android, el inventario se puede ejecutar desde Termux. En Linux y
OpenWrt se ejecuta en el propio equipo cuando Python está disponible.
La visibilidad de interfaces depende de los permisos y capacidades
expuestos por el sistema operativo.

## Compatibilidad y estado de validación

| Plataforma o dispositivo | Capacidad disponible | Estado |
|---|---|---|
| Android / Termux | Inventario del host y propiedades Android | Ejecutado y probado en Termux |
| Linux | Inventario de CPU, memoria, red y dispositivos expuestos | Motor implementado; requiere validación en cada equipo objetivo |
| OpenWrt | Inventario Linux y lectura de información de placa cuando `ubus` está disponible | Implementado; requiere prueba en router objetivo |
| micro:bit | Detección de puerto USB/serial si el host lo expone | Detección de interfaz; protocolo funcional pendiente |
| ESP32 | Detección de puerto USB/serial si el host lo expone | Detección de interfaz; comunicación funcional pendiente |
| Bluetooth y sensores | Detección de interfaces visibles para el host | Depende del dispositivo y sus permisos |

## Niveles de evidencia

- `INVENTORIED`: el entorno y los recursos accesibles fueron inventariados.
- `INTERFACE_DETECTED`: una interfaz física o lógica fue detectada.
- `FUNCTIONAL_PASS`: una prueba funcional específica del dispositivo pasó.
- `QUALIFIED`: el dispositivo superó las pruebas funcionales y los criterios
  de aceptación definidos para su perfil de despliegue.

La detección de un puerto no demuestra que una placa pueda comunicarse,
recibir firmware o entregar lecturas correctas. ChronoOS no declara un
dispositivo funcionalmente compatible hasta que existan pruebas específicas
y resultados verificables.

## Seguridad y alcance

El inventario inicial es de solo lectura. No flashea firmware, no reinicia
dispositivos, no cambia configuraciones del router y no transmite comandos
por puertos seriales.

Los workflows de GitHub Actions prueban el código en sus runners. No
sustituyen las pruebas físicas en cada modelo de teléfono, placa o router.

Consulta [docs/HARDWARE_ASSURANCE.md](docs/HARDWARE_ASSURANCE.md) para
la documentación técnica y los niveles de validación.
<!-- /CHRONO-HARDWARE-ASSURANCE -->

## Chrono Private Networks

Chrono Shield Networks desarrolla una propuesta de infraestructura de conectividad privada y soberana para empresas, instituciones y sectores que requieren mayor control sobre sus redes, dispositivos y datos.

Chrono Private Networks busca integrar capacidades de administración, seguridad, supervisión y conectividad en una arquitectura propia basada en ChronoOS.

### Sectores de aplicación

- **Minería:** conectividad para operaciones, sensores, telemetría y sistemas industriales.
- **Puertos y aeropuertos:** comunicaciones para infraestructura operativa y sistemas logísticos.
- **Industria y centros logísticos:** conectividad para equipos, automatización e inventario.
- **Transporte y flotas:** supervisión y comunicación de dispositivos y vehículos.
- **Empresas e instituciones:** redes privadas con políticas de acceso y administración propias.

### Capacidades de la arquitectura

- Administración y supervisión de nodos.
- Gestión de redes y suscriptores.
- Telemetría y seguimiento de infraestructura.
- Integración con mecanismos de seguridad y auditoría.
- Arquitecturas de computación de borde y servicios soberanos.
- Control administrativo sobre los entornos de conectividad.

El objetivo es ofrecer una plataforma que permita a las organizaciones administrar su infraestructura de conectividad con mayor autonomía y visibilidad operativa.

## Chrono 5G Core y ecosistema de integración

ChronoOS incorpora Chrono 5G Core API, un componente propio para la gestión de recursos de infraestructura de telecomunicaciones.

### Funcionalidades implementadas

- API HTTP para registrar y consultar nodos.
- Gestión de redes y suscriptores.
- Registro y consulta de telemetría.
- Persistencia local mediante SQLite.
- Protección de IMSI mediante almacenamiento de identificadores enmascarados y resúmenes criptográficos.
- Cola transaccional de auditoría (transactional outbox).
- Preparación para entregar eventos a Chrono Ledger.

**Validación registrada:** versión 0.2.0 de la API y siete pruebas automatizadas aprobadas.

La entrega de eventos al Ledger está desactivada por defecto y requiere habilitación explícita.

### Integración con tecnologías de telecomunicaciones

La arquitectura contempla un ecosistema de integración que incluye:

- **Open5GS:** tecnología open source considerada para integración como núcleo móvil 4G/5G.
- **UERANSIM:** herramienta de simulación para escenarios de validación de redes móviles.
- **RAN y gNB:** infraestructura de acceso radioeléctrico compatible, necesaria para despliegues móviles reales.

Open5GS y UERANSIM son proyectos de terceros. Chrono Shield Networks no reclama su autoría ni los presenta como desarrollos propios.

La API de Chrono 5G Core constituye una capa propia de gestión; no debe confundirse con un núcleo móvil Open5GS ya desplegado o integrado.

### Alcance de despliegue

Una red privada 4G/5G operativa requiere los componentes de núcleo móvil, infraestructura RAN o estaciones base, dispositivos compatibles, configuración de seguridad y las autorizaciones de espectro aplicables en cada jurisdicción.

Chrono Private Networks se plantea como una arquitectura de conectividad y administración integrable con ChronoOS, Sentinel, Chrono Ledger y los servicios de infraestructura soberana de Chrono Shield Networks.
