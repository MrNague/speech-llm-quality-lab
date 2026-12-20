# Fictional samples

Every value here is invented. Use these files to build the interface before real results exist. Never report them as measurements.

All IDs start with `sample-`. Each line of a `.jsonl` file is one record that follows the schema of the same name (`runs.jsonl` follows `run`).

A missing score has `"value": null` and a reason. Show it as "Not available", never as 0.

Error severity has no format yet: show "Not available" until T6 (#40).

Recordings: use `tests/fixtures/generated/audio_manifest.jsonl`.
