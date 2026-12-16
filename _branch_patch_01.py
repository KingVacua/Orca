from pathlib import Path


def replace(path, old, new):
    file = Path(path)
    text = file.read_text(encoding="utf-8")
    if old not in text:
        raise SystemExit("missing text in %s" % path)
    file.write_text(text.replace(old, new, 1), encoding="utf-8")

replace(
    "src/orca_registry/validator.py",
'        if not _is_slug(name):\n            errors.append(\n                f"{label}: name must be a slug matching {SLUG_PATTERN} "\n                "(lowercase letters, digits and hyphens)"\n            )\n        if name in seen_names:\n            errors.append(f"{label}: duplicate engine name")\n        seen_names.add(name)\n',
'        if not _is_slug(name):\n            errors.append(\n                f"{label}: name must be a slug matching {SLUG_PATTERN} "\n                "(lowercase letters, digits and hyphens)"\n            )\n        if isinstance(name, str):\n            if name in seen_names:\n                errors.append(f"{label}: duplicate engine name")\n            seen_names.add(name)\n',
)
