
replace(
    "src/orca_registry/cli.py",
'            for engine in data.get("engines", [])\n        ],\n',
'            for engine in engines\n            if isinstance(engine, dict)\n        ],\n',
)
replace(
    "README.md",
'| `tests/` | 88 standard-library tests, including validation of the canonical registry |',
'| `tests/` | 91 standard-library tests, including validation of the canonical registry |',
)
