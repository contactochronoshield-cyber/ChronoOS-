# ChronoOS
### Independent operating-system and sovereign infrastructure project

ChronoOS is an operating-system and infrastructure project developed by
**Chrono Shield Systems**, bringing together system software, cybersecurity,
event integrity, networking, IoT, edge computing, and developer tools.

**Chrono Shield Systems** — technology organization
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

Developed by **Chrono Shield Systems**.
