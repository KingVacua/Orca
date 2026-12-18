# Registry hardening audit

Scope: `src/orca_registry/validator.py`, `cli.py`, `events.py`, and `store.py`;
CLI commands `validate`, `summary`, and `heartbeat`. Tests use temporary
folders, fixture strings, and fake records only. No network, keys, or real
customer data are used.

| Risk | Status | Evidence |
|---|---|---|
| Missing registry file gives one plain finding naming the file and exits nonzero | pass | `test_registry_hardening.py::RegistryInputTests::test_missing_file_names_file_and_issue`; existing `_load` error path already named the file |
| Empty registry file gives one plain finding naming the file and exits nonzero | fixed | `test_empty_file_names_file_and_issue`; `validate` now prints file-named findings and no summary for invalid input |
| Invalid YAML or invalid JSON gives one plain finding naming the file and exits nonzero | pass | `test_invalid_yaml_names_file_and_issue`, `test_invalid_json_names_file_and_issue`; `_load` reports parse line and issue |
| Registry that is a list instead of a mapping is refused with a file-named finding | fixed | `test_list_registry_names_file_and_issue`; `validate` now names the file and exits 1 |
| Duplicate engine ids are refused with a file-named finding | fixed | `test_duplicate_engine_id_names_file_and_issue`; duplicate detection now includes the file name in CLI output |
| Missing required field is refused with a file-named finding | fixed | `test_missing_required_field_names_file_and_issue`; CLI now names the file for every validation error |
| Unknown top-level or engine field is refused | fixed | `test_unknown_engine_field_names_file_and_issue`, `test_unknown_top_level_field_names_file_and_issue`; explicit allowed-field sets added |
| Wrong field type is refused, including top-level `version`, `updated`, nullable fields, and engine fields | fixed | `test_wrong_engine_field_type_names_file_and_issue`, `test_wrong_top_level_field_type_names_file_and_issue`, `test_null_engine_name_is_refused`; `version`/`updated` and null engine fields are now checked |
| Huge registry file (5 MB padding) is refused with a plain finding | fixed | `test_huge_file_names_file_and_issue`; bounded 1 MiB read added before YAML parsing |
| Malformed event, unknown event type, and missing event fields are refused without traceback | pass | `EventAndStoreTests::test_malformed_event_is_refused_without_type_error`, `test_malformed_event_through_store_changes_nothing`, `test_unknown_event_type_is_refused`, `test_missing_event_field_is_refused`; existing envelope checks cover them |
| Duplicate event or evidence ids are refused on conflict | pass | `test_conflicting_duplicate_event_and_evidence_ids_refused`; exact duplicate event replay remains the documented idempotent result, conflicting duplicate raises `EventConflict` |
| Path-like store keys with `../`, a Windows separator, or an absolute path are refused | fixed | `test_path_like_store_keys_are_refused`; `safe_key` checks added for event and store keys |
| Store path with `..` traversal is refused | fixed | `test_store_path_with_parent_traversal_is_refused`; `SQLiteStore` rejects `..` path components |
| Symlink store directory pointing outside the store is refused | pass | `test_symlink_store_directory_outside_is_refused`; existing symlink parent check also covers files |
| Store writes are atomic and leave no temporary file on failure | pass | `test_failed_store_write_leaves_no_temp_file`; existing transaction rollback and process-death tests also cover this |
| Unknown CLI command, missing argument, extra argument, and bad path give plain output and nonzero exit | pass | `CliBehaviourTests`; existing usage paths return 2 for bad argument counts and 1 for path errors |
| `--help` gives plain usage and exits 0 | fixed | `CliBehaviourTests::test_help`; top-level and per-command help added |
| Summary output is deterministic and independent of input dict order | fixed | `RegistryInputTests::test_summary_is_deterministic_across_input_order`; status keys are sorted and summary JSON uses sorted keys |
| Invalid registry summary does not print a wrong summary and exits nonzero | fixed | `RegistryInputTests::test_invalid_summary_is_nonzero_and_plain`; `summary` validates before printing |
| Heartbeat read-only target or failed write leaves the previous file intact and no temp file behind | fixed | `HeartbeatOutputTests::test_read_only_target_keeps_previous_file`, `test_failed_write_keeps_previous_file_and_no_temp`, `test_invalid_registry_keeps_previous_file`; atomic temp-file replace with cleanup added |
| Heartbeat bad output path is a plain error, not a traceback | fixed | `HeartbeatOutputTests::test_output_path_directory_is_plain_error`; write errors and path checks are converted to `RegistryError` |
| No output path writes nothing outside the temporary test folder | pass | `CliBehaviourTests::test_missing_arguments_write_nothing`, `HeartbeatOutputTests::test_heartbeat_without_output_writes_nothing_outside_temp` |
| Safety: no network calls, no keys required, no environment value printed, no file outside temp touched | pass | `SafetyTests::test_no_network_sockets_used`, `test_environment_secret_is_not_printed`; all tests use temporary folders |

## Notes for follow-up

- Unknown-field refusal tightens the registry format. The allowed optional
  engine fields are `canonical_home`, `related`, `blockers`, and `note`. Any new
  registry field needs to be added to `OPTIONAL_ENGINE_FIELDS` (or
  `REQUIRED_ENGINE_FIELDS`) when it is introduced.
- The registry size limit is 1 MiB (`MAX_REGISTRY_BYTES`). The canonical
  registry is far smaller; change the limit if a legitimate future registry
  needs more room.
