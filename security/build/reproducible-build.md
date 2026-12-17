# ChronoOS Reproducible Build Policy

A release build MUST record:

- source revision
- compiler/interpreter version
- dependency versions
- operating-system/build image
- build flags
- generated artifact hashes
- build timestamp policy
- dependency hashes

The same source and declared environment should reproduce identical
or documented-equivalent artifacts.

Release artifacts MUST be generated outside runtime data directories.
