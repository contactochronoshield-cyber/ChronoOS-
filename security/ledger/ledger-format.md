# ChronoOS Security Ledger

The ledger uses append-only structured records.

Required fields:

- timestamp
- event_id
- event_type
- severity
- component
- actor
- target
- action
- result
- evidence_hash
- previous_record_hash

Recommended serialization:

JSON Lines (one canonical JSON object per line).

Security requirements:

- No plaintext credentials.
- No private keys.
- Canonical field ordering.
- UTF-8.
- UTC timestamps.
- SHA-256 evidence references.
- Previous-record hash chaining.
- Exclusive file locking.
- Atomic append.
- Verification before archival.

The ledger is an audit mechanism, not a trust root.

## C Ledger serialization and compatibility

The C ledger is stored at `security/ledger/chrono_ledger.jsonl`.

New records are valid JSON objects, one object per line, with these fields:
`timestamp`, `event`, `details`, `previous_hash`, and `hash`.

The SHA-256 value is calculated over the serialized record prefix containing
`timestamp`, `event`, `details`, and `previous_hash`, before adding the `hash`
field. The resulting `hash` is included inside the same JSON object.

Historical C records used a legacy serialization in which the object was
closed before the `hash` field was appended. Those records are retained
unchanged. The C reader supports their historical hash calculation.

The Python writer currently uses a separate file and a different schema.
It is not interchangeable with the C ledger until an explicit migration and
shared format are implemented.

The verifier checks the hash chain, and append refuses to continue when the
existing history is malformed or its hashes do not match. This description
does not claim that the ledger is a trust root.
