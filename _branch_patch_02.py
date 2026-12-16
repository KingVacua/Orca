
replace(
    "src/orca_registry/cli.py",
'    registry_updated = data.get("updated")\n    if hasattr(registry_updated, "isoformat"):\n        registry_updated = registry_updated.isoformat()\n    snapshot = {\n',
'    registry_updated = data.get("updated")\n    if hasattr(registry_updated, "isoformat"):\n        registry_updated = registry_updated.isoformat()\n    engines = data.get("engines")\n    if not isinstance(engines, list):\n        engines = []\n    snapshot = {\n',
)
