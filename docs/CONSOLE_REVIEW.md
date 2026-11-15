# Console review — 2026-11-14

Acceptance criteria: the supplied `console_brief.md`, features 1–11. Review covered the backend, frontend, CLI lease integration, existing task/runtime contracts and project documentation. All execution used fakes or a localhost console with no configured devices. No real device, ADB command against a device, prohibited CLI task, commit, dependency upgrade or MaaPlus file modification was performed.

## Acceptance coverage

“Done” means implemented and verified offline; it does not claim validation on an emulator.

| Brief feature | Status | Result / remaining limitation |
|---|---|---|
| 1. Multiple emulators | Partial | Persistence, injectable discovery, alias resolution, independent Apps and shared CLI/console identity leases work. There is one task execution stream per device, but a coordinator thread plus the MaaPlus execution thread, not literally one thread total. |
| 2. Task catalog | Done | Registry-derived catalog, names, hints, defaults and count capabilities; routine classification corrected. |
| 3. Device queues | Partial | CRUD, ordering, presets, explicit retries, results and interrupted recovery work. Nonempty `options` are rejected until validated override semantics exist; they are no longer silently ignored. |
| 4. Device/global controls | Done | Cooperative start/pause/resume/stop/skip, including global skip, startup races, stop while paused, duplicate starts and shutdown. Effective pause waits for the full tick. |
| 5. Live logs | Done | Bounded rings and transport queues, task filters, tracebacks, virtualized rendering, copy/export and buffered replay with deduplication/resynchronization. |
| 6. Scheduling | Done | Daily weekdays, intervals, once, local calendar calculation, persistent missed notices, UTF-8 foster timers and device-specific timer precedence. Missed runs are not replayed. |
| 7. Dashboard | Done | Controller connection, effective state, progress, queue length, next schedule, last error and global controls; websocket invalidation fixed. |
| 8. Screenshot preview | Partial | Existing-controller capture is protected across the entire tick and teardown; slow refresh works. An idle worker with no controller returns `worker_idle`; no separate preview connection is opened. |
| 9. Config/safety | Done | Settings validation, backup, form/raw editing, strict content-bound confirmation including inherited defaults, pre-build execution enforcement and CLI-equivalent safe mode. |
| 10. History | Done | Queue attempts and native traces merge without duplicating successful runs; counts, interrupted results and confined failure assets are retained. |
| 11. Notifications | Done | Task completion/failure and schedule events reach UI toasts; initial loading and failures have visible states. |

## Defects and regression evidence

Locations refer to the repaired code. Test prefixes below resolve to these files; each name is a pytest function or frontend test description:

- **S** — [test_console_security.py](../tests/test_console_security.py)
- **R** — [test_console_regressions.py](../tests/test_console_regressions.py)
- **C** — [test_console_control_races.py](../tests/test_console_control_races.py)
- **P** — [ConsoleProtocol.test.tsx](../console/web/src/__tests__/ConsoleProtocol.test.tsx)
- **V** — [ViewRaces.test.tsx](../console/web/src/__tests__/ViewRaces.test.tsx)

For S/R/C, names in the table have the `test_` prefix omitted.

| Repaired location | Symptom → fix | Regression |
|---|---|---|
| `yys/console/paths.py:6`, `config_store.py:24` | Config paths could escape the workspace or target unrelated files → resolve containment and require `.toml`, rejecting Windows alternate streams. | S `config_api_cannot_read_or_write_non_config_or_outside_files` |
| `yys/console/paths.py:20`, `service.py:284` | API-selected `adb_path` could execute another program → allow PATH `adb` or contained adb executable only, before process creation. Preserve the validated discovery alias so discovered devices remain addable. | S `adb_executable_is_validated_before_any_process`; `discovery_preserves_the_validated_path_adb_alias` |
| `yys/console/history.py:18`, `:70`, `:212` | Run/report symlinks and fallback roots could expose outside files → confine run roots, summaries and image resolution. | S `failure_run_symlink_cannot_escape_workspace`; existing history traversal tests |
| `yys/console/api.py:45` | A foreign site or rebinding Host could address the local API → validate local Host and Origin, including WebSockets. | S `local_server_rejects_foreign_origins_and_rebinding_hosts` |
| `yys/console/safety.py:9`, `config_store.py:163`, `api.py:280` | Diff-only checks missed inherited risky defaults; truthy strings could count as consent → inspect every active risk and accept only boolean `true`. | S `confirmation_cannot_be_forged_by_truthy_string_and_includes_defaults`; `approval_is_bound_to_exact_config_and_inherited_risks` |
| `yys/console/safety.py:49`, `worker.py:390` | Existing/raw-edited risky configs could execute without console confirmation → require an exact-content approval receipt before building an App, even with safe mode off. | S `approval_is_bound_to_exact_config_and_inherited_risks`; C `risky_task_cannot_build_app_without_confirmation_even_with_safe_mode_off` |
| `yys/console/task_settings.py:40` | Monthly activity skipped the required current-title check because it was enabled by default → validate all activity keys before connection. | S `activity_title_is_checked_even_for_enabled_by_default_monthly` |
| `yys/console/config_store.py:107`, `:120` | UTF-8 BOM accepted by settings loader failed editor parsing/roundtrip → normalize BOM consistently for parsing, saving and approval. | S `bom_config_roundtrip_uses_settings_load_semantics` |
| `yys/console/service.py:745`, `synchronization.py:30` | Simultaneous form read/merge/write lost one edit → serialize the entire config save transaction. | R `concurrent_form_saves_merge_without_losing_changes` |
| `yys/console/service.py:321`, `:355`, `worker.py:121` | Client-supplied/stale identity bypassed alias leases; invalid updates partially mutated devices → resolve identity server-side and again on start, validate a detached replacement and retain the CLI lease. | S `device_identity_is_resolved_not_client_supplied_and_bad_update_is_atomic`; `cli_bootstrap_still_acquires_device_lease_before_building`; C `forged_alias_identity_cannot_bypass_cli_or_console_lease` |
| `yys/console/worker.py:121`, `pool.py:175`, `synchronization.py:5` | Concurrent starts could create duplicate workers; shutdown could return with live workers; joins could hold control locks → atomic thread start, closed-state rejection, serialized requests and joins outside control locks. Active device edits are rejected. | C `concurrent_double_start_and_close_while_running` |
| `yys/console/runtime.py:24`, `worker.py:145` | MaaPlus startup initialization erased an early pause/stop; resume could disagree with manager state → reapply intent after initialization through the manager and expose effective state. | C `startup_control_is_not_lost_by_scheduler_initialization` (pause, resume and stop, including stop while paused) |
| `yys/console/runtime.py:19`, `worker.py:247`, `:337` | Handler-only locking excluded guards/navigation/capture; pause could be reported too early → protect the complete scheduler tick and controller teardown, and recheck controller ownership. | C `guards_are_inside_capture_and_pause_safe_point` |
| `yys/console/worker.py:220`, `service.py:625`, `:658`, `api.py:193` | Skip during startup disappeared, and fleet skip was absent → distinguish claimed work from pending work and implement global skip. | C `skip_before_task_claim_does_not_disappear`; R `global_skip_and_invalid_presets_and_schedules` |
| `yys/console/service.py:154`, `:196` | Worker claimed a still-pending shared object before durable persistence → atomically persist running/attempt metadata and return a detached item. Restart records `failed: interrupted` without replay. | R `claim_is_durable_atomic_and_not_shared_with_worker` |
| `yys/console/service.py:208`, `:216`, `:518` | Delayed callbacks could rewind terminal/retried items, and retries overwrote history → match attempt IDs, reject terminal rewinds and assign distinct attempt history IDs. | R `late_worker_updates_cannot_rewind_finished_or_retried_items` |
| `yys/console/history.py:121` | Concurrent device completions lost history entries during read-modify-write → serialize append and deduplicate IDs. | R `simultaneous_history_results_are_not_lost` |
| `yys/console/state_paths.py:7`, `yys/persistence.py`, `yys/state.py` | Devices shared daily/foster/purchase/cooldown journals → scope console task journals by resolved identity, seeding legacy uncertain intents once; preserve CLI defaults. | R `journals_are_per_identity_preserving_existing_intents` |
| `yys/console/service.py:431`, `:545`, `:695` | API silently coerced fractional/string/boolean budgets and ignored options; presets/schedules bypassed validation → require positive integer counts and reject unsupported options at all ingress paths. | S `queue_does_not_silently_coerce_task_budget`; `queue_options_cannot_smuggle_unvalidated_settings`; R `global_skip_and_invalid_presets_and_schedules` |
| `yys/console/worker.py:390`, `history.py:25`, `:130` | Daily/scroll dictionaries were treated like lists, yielding wrong counts; native DONE ticks showed unknown outcomes; queue/trace successes appeared twice → honor real result shapes, link run IDs and record terminal traces before close. | C `composite_task_result_shape_and_counts` (daily/scroll); R `history_understands_real_maaplus_done_tick` |
| `yys/console/logs.py:82`, `:98` | Bounded subscriber queues hid an unbounded stream of event-loop callbacks; overflow silently lost state → bounded thread ingress with one scheduled drain and explicit snapshot/log resync markers. | R `thread_ingress_is_bounded_and_schedules_only_one_loop_callback`; existing overflow test updated to assert resync |
| `yys/console/logs.py:252` | Exception logging called a nonexistent Handler formatter method and dropped records → use `logging.Formatter().formatException`, retaining task tags and traceback. | R `exception_logs_keep_traceback_and_task_filter` |
| `yys/console/api.py:306`, `:320` | Global WS clients lacked full backlog/queue recovery; replay truncation lost retained lines → send snapshots with all queues plus the full bounded per-device ring on connect/resync. | R `global_websocket_replays_every_buffered_line_and_queue_after_disconnect` |
| `yys/console/scheduler.py:58`, `models.py` | Empty weekday masks meant every day; invalid/zero intervals slipped through; fixed-offset local dates mishandled future calendar offsets → validate all rules and resolve each local wall date with system timezone rules. | R `empty_or_invalid_weekdays_never_mean_every_day`; `default_scheduler_uses_system_calendar_not_todays_fixed_offset`; `global_skip_and_invalid_presets_and_schedules`; existing once/interval/daily tests |
| `yys/console/scheduler.py:184` | Missed-run notices vanished on the second restart → persist notices until explicit clearing. | R `missed_notifications_survive_second_restart_until_cleared` |
| `yys/console/scheduler.py:106`, `:316`, `:344` | Invalid foster numbers could break scheduling; expired enablement fired retroactively; equivalent timestamps with changed offsets replayed → validate finite timestamps, read UTF-8/scoped state, report missed deadlines and compare instants. | R `corrupt_foster_deadline_cannot_break_schedules`; `foster_utf8_and_device_timer_precedence`; `enabling_expired_foster_timer_reports_missed_without_running`; `foster_deadline_not_replayed_when_local_utc_offset_changes` |
| `console/web/src/App.tsx:176`, `:243`, `api/types.ts` | UI expected a nonexistent `devices` field on `devices_updated`, leaving stale/broken dashboard state → treat events as invalidations, align API/WS types and refresh schedule snapshots. | P “handles the actual devices_updated invalidation payload without losing devices”; TypeScript check |
| `console/web/src/App.tsx:81`, `api/logBuffer.ts` | Live/replay overlap duplicated logs, reconnect sequence resets kept stale lines, and per-line updates churned the large buffer → batch live updates, merge/deduplicate, cap at 20,000 and replace on replay. | P “merges batches without duplicates and replaces old server buffers after reconnect”; “keeps a bounded sorted ring across overlapping replay batches” |
| `console/web/src/components/VirtualizedLogPane.tsx:121` | Filtering while paused deep in the buffer rendered an empty viewport → clamp the visible window to the filtered length. | `VirtualizedLogPane.test.tsx` “keeps filtered rows visible when auto-scroll is paused far down the buffer” |
| `console/web/src/views/DashboardView.tsx:76` | Progress updates continually restarted the screenshot timer, preventing refresh → depend on device IDs and interval rather than changing device objects. | V “does not postpone screenshot refresh on every progress update” |
| `console/web/src/views/ConfigEditorView.tsx:75` | A slow load for the previous device overwrote the selected device's editor → ignore obsolete request generations. | V “ignores a stale config load after switching devices” |
| `console/web/src/views/ConfigEditorView.tsx:62`, `:125` | Confirmation could submit text edited after the warning, approving unseen changes → freeze the exact warned payload and clear it on target change. | V “confirms exactly the config payload that produced the warning” |
| `console/web/src/components/QueuePanel.tsx:120`, `views/SchedulesView.tsx:148`, `yys/console/service.py:258` | Routine tasks submitted null counts incompatible with safe mode; two routine tasks were classified as battle → use explicit count 1 and correct catalog capabilities. | `QueuePanel.test.tsx` add assertion; `test_console_queues_schedules.py` catalog assertions; typecheck |
| `console/web/src/App.tsx`, frontend component imports | Initial request failures were console-only; root Astryx imports violated package entry-path requirements → visible loading/error/retry states and per-component imports, retaining theme/toasts. | P “shows initial loading and fetch failure, then supports retry”; “switches the Astryx root theme and preserves completion notifications”; production build |

## Engineering scope and remaining uncertainty

Extracted focused backend modules: `paths.py`, `safety.py`, `task_settings.py`, `runtime.py`, `synchronization.py`, `state_paths.py`; frontend log merging lives in `api/logBuffer.ts`. `config_store.py` is now about 225 lines. Service/worker orchestration remains above the brief's approximate 300-line target: a wholesale split during concurrency repairs would add risk. The literal single-thread requirement also remains partial as described above.

The least certain integration is the small `ConsoleScheduler` adapter over MaaPlus's private `_tick` and slot layout. Tests exercise the actual installed MaaPlus lifecycle with fake runtimes, but a future framework change needs this adapter rechecked. Shutdown is cooperative and waits for running workers; it cannot terminate a third-party call that never returns.

No physical connection, OCR flow or device screenshot was tested. Browser automation was unavailable because its host could not be reached, so there is no manual browser visual sign-off; frontend component tests cover state, theme, controls and rendering. Large-bundle optimization is still open; no restyling was performed. Log recovery is bounded by ring retention and is not durable logging across a process restart.

## Verification

Commands ran from this repository using its `tools/uv.ps1` wrapper for `uv run`, keeping caches/temp files and Python bytecode behavior inside the allowed workspace. Frontend npm commands used a repository-local npm cache. All required checks passed:

```text
uv run pytest -q
429 passed, 1 warning in 22.42s

cd console/web
npm run typecheck
> tsc --noEmit
[exit 0]

npm test
Test Files  5 passed (5)
     Tests  16 passed (16)
  Duration  2.10s

npm run build
dist/assets/index-BFeSlpAn.js  1,198.37 kB | gzip: 384.22 kB
(!) Some chunks are larger than 500 kB after minification.
✓ built in 375ms
```

Python's only warning is the installed Starlette TestClient/httpx deprecation. Both warnings are non-failing; no package versions were changed to suppress them. Baseline was 372 Python cases and 7 frontend tests; the final suite adds 57 Python cases and 9 frontend tests.

Device-free smoke test: `uv run yys console --host 127.0.0.1 --port 8876 --config-dir .tmp/review-smoke`; health/snapshot/SPA returned HTTP 200, snapshot contained 0 devices and 39 tasks, and WebSocket snapshot/ping/pong passed. The spawned server was stopped afterward; port 8876 has no listener. The wrapper did not propagate Ctrl-C, so the verified review server process was explicitly terminated; cooperative service shutdown is covered separately by regression tests.

Full output tails remain in `.tmp/review-pytest-final.log`, `.tmp/review-typecheck.log`, `.tmp/review-frontend-tests.log`, `.tmp/review-build.log` and `.tmp/review-smoke.log` (ignored local artifacts).

For normal setup, run `uv sync --extra console`, then `npm ci` and `npm run build` in `console/web`, then `uv run yys console` from the project root. See [CONSOLE.md](CONSOLE.md) for operation and safety confirmation details.

## Claude review — 2026-11-14

Re-ran everything: `uv run pytest -q` 430 passed; `npm run typecheck`, `npm test` (16), `npm run build` pass.
Opened the built console in a real browser (`yys console`, 127.0.0.1:8765, no task started): dashboard,
device discovery, workbench (queue/logs/controls), config editor, schedules and dark mode render with no
browser console errors; WebSocket shows connected; the foster timer from `.maaplus/state/foster.json`
is read correctly.

| Finding | Severity | Status |
|---|---|---|
| Alias identity on MuMu: `ro.serialno`/`ro.boot.serialno` are empty and `get-serialno` echoes the queried address, so `127.0.0.1:16384` and `emulator-5554` were two devices **with two leases** (two tasks could drive one emulator). | High (safety) | Fixed: `bootstrap.resolve_device_identity` probes `settings get secure android_id` (`android:<id>`), never accepts a value equal to the queried address; test `test_mumu_aliases_share_identity_through_android_id`. Verified live: discovery now shows one card `android:68b89b69fba6a5b1`. |
| `ConsoleScheduler.wrap` copies MaaPlus `Scheduler.__slots__` into a subclass and overrides private `_tick`. Safe today because the swap happens before tasks/handles are registered and the fleet registers the wrapped app, so nothing keeps the original object; but it depends on MaaPlus internals. | Medium (maintenance) | Open: add a public tick hook to MaaPlus and drop the copy. |
| Device entry added before the fix keeps the old stored identity (`127.0.0.1:16384`); identity is re-resolved on start per the Codex fixes. | Low | Re-add or edit the device to refresh the stored identity. |
| Queue table empty-state text clipped with a horizontal scrollbar at narrow widths. | Low (UI) | Open. |
| `service.py` 787 / `worker.py` 558 lines; frontend bundle 1.2 MB (no code splitting). | Low | Open. |

### First live task through the console — 2026-11-14 13:08

Device `YOK_AN10 #1` edited in the UI to `config.live.toml` + safe mode (identity refreshed to
`android:68b89b69fba6a5b1`); queued 单人觉醒 ×1; 启动. States went 空闲 → 运行中 → 空闲, the
item pending → 运行中 → 已完成 1/1 (13:08:29–13:09:36), live logs streamed over WebSocket, the safe-mode
switch was locked while running, and the game ended on the 觉醒 challenge page as the task always does.

| Finding | Status |
|---|---|
| Live log flooded: 412 lines for one minute, almost all per-tick `guard.checked` (IGNORE) and `task.tick` at INFO, burying useful lines and evicting them from the ring. | Fixed: `logs.is_routine_trace` drops them from the live log (still in run.jsonl); a guard that acts is shown at WARNING. Test `test_routine_per_tick_trace_events_do_not_reach_the_live_log`. |
| One unidentified intermittent test failure (1 of 9 full/console runs; not reproducible since). | Open: likely a timing-sensitive console concurrency test. |
| Message column truncated in the log pane at normal widths; auto-scroll switch appears off after the run. | Open (UI). |
| Battle tasks report no `result` JSON in the queue item (only completed count). | Open (BattleHandler has no result object). |

### Screenshot preview fix — 2026-11-14

| Finding | Fix |
|---|---|
| Preview never worked for an idle device: the worker has an idle-capture hook, but the server built `ConsoleService` without one, so every capture outside a running tick returned `worker_idle` and the UI showed nothing. | New `yys/console/capture.py:adb_idle_capture` (one `adb -s <serial> exec-out screencap -p`, validated adb path, 15 s timeout, PNG signature check), wired in `api.create_app`; taken under the device lease so it cannot overlap a CLI run or another alias. A held lease returns `device_busy`, failures `capture_failed` with the message. Tests: `tests/test_console_capture.py` (incl. that the production app wires it). |
| Dashboard showed raw reason codes and kept "尚未抓取" after a successful capture (it read the stale device snapshot). | Chinese messages per reason; capture time taken from the capture response. |

Verified live: dashboard 刷新截图 on the idle MuMu shows the current screen (1280×720) with 抓取于 13:20:29.

## UI simplification review — 2026-11-14 (Codex)

Acceptance source: `console_ux_brief.md` supplied with this review. Reviewed `console/web`, `yys/console`, both console documents and the safety/runtime tests. Changes stayed in this repository; no commits, dependency/version changes, MaaPlus edits, real devices/ADB or prohibited CLI commands. The temporary localhost console used `.tmp/ux-empty-console`, had **0 devices**, and was stopped (port 8879 has no listener).

### Specification coverage

Done means verified by source review, automated offline tests and/or the browser checks below; it does not imply a live emulator test.

| Acceptance area | Status | Evidence / qualification |
|---|---|---|
| Four top-level entries: 首页 / 计划 / 记录 / 设置 | Done | Astryx AppShell/SideNav; secondary pages loaded on demand. |
| 首页 with 0 / 1 / many devices | Done | Empty-state device-step entry, direct single-device controls, persistent multi-device selection and fleet overflow. |
| One primary control matching effective state; stop/skip | Done | All seven worker states tested; queue Add is secondary. |
| Quick actions, configured task/count, steppers, catalog hints | Done | Six defaults retained; only idle clicks auto-start; running/paused/transitional/error states enqueue only; disabled defaults show setup instructions. |
| Workbench content and exact vertical ordering | Partial | All content is reachable. Existing layout retained: progress is in the status header; queue and screenshot share a row at wider widths. Exact brief order was not imposed during this no-restyle review. |
| Queue operations; grouped searchable catalog; disabled tasks last | Done | Reorder/remove/retry/clear/save/apply/delete presets; paused items cannot be removed; disabled tasks carry reasons. |
| Collapsible logs, initially closed, remembered choice, lazy loading | Done | Persistence regression plus filtering/virtualization/copy/export tests. |
| 计划: plain-word dialog, task/preset picker, foster timer | Done | Three timing choices, selectable weekdays, one-minute intervals, edit/delete/enable and missed notices retained. |
| 记录 and 设置 tabs | Done | History/failure reports; 设备 / 配置 / 引导与提示 / 关于; form first and advanced raw TOML. |
| Guide steps 1–5 | Done | Welcome; automatic alias-merged discovery/manual fallback/retry; safe/custom config; mail or awakening trial; finish pointers. Mocked end-to-end path and actual safe-profile save assertions. |
| Skip/resume, completion, header ? and settings reopen | Done | Completion/skip remount tests, delayed-trial skip regression, both reopen entries. |
| Contextual tips, global switch and reset | Done | All five tips now mounted, including the previously missing start-button tip; persistence/reset/global-switch tests. |
| Typed defaults and data-driven guide/tip copy | Done | `guide/defaults.ts` plus backend overrides; settings form edits quick actions/order/counts, guide/tip switches and trial suggestion. |
| GET/PUT ui-config, validation, persistence and 恢复默认 | Done | Unknown keys/options/tasks and invalid counts rejected; restore defaults verified through the settings form. |
| 我的配置 creation never overwrites; existing safety confirmations | Done | Exclusive creation; repeated API calls preserve hashes; content-bound risky-switch approvals and backup tests remain passing. |
| Plain Chinese, actionable errors, responsive layout, light/dark | Done | Added discovery/capture/occupied-device/setup guidance. Browser checks at 800×720 and 1280×720; document width equals viewport width, queue scrollWidth equals clientWidth. |
| Lazy loading and reduced initial bundle | Done | 计划/记录/设置/guide/log chunks; entry JS 510.50 kB versus the earlier documented 1,198.37 kB. Vite still reports its 500 kB warning. |
| Tests and documentation | Done | 10 consecutive full Python passes, frontend typecheck/53 tests/build, updated CONSOLE.md and this report. |

### Bugs, fixes and regression tests

Frontend paths below are relative to `console/web/src`. Test abbreviations: **F** = `__tests__/FirstRunAndUiConfig.test.tsx`; **S** = `__tests__/SchedulesRegression.test.tsx`; **V** = `__tests__/ViewRaces.test.tsx`; **L** = `__tests__/StorageRegression.test.ts`.

| Repaired file:line | Symptom → fix | Regression evidence |
|---|---|---|
| `yys/console/paths.py:6` | Windows extended-prefix mismatch falsely rejected an in-workspace state path, preventing one worker from starting → normalize DOS/UNC representations for containment comparison only; retain the resolved IO target. | `tests/test_console_path_resolution.py`: equivalent DOS/UNC prefixes accepted, outside/sibling/device paths rejected; original concurrent-worker barrier unchanged. |
| `views/SchedulesView.tsx:85`, `:172` | Every new plan submitted invalid weekdays 1–7; editing lost weekday selection and re-enabled disabled plans → use 0–6, restore weekday controls and preserve enabled state. Restore backend-supported one-minute intervals. | S “saves … with valid zero-based weekdays” (all 3 kinds); “edits selected weekdays without enabling a disabled rule…” |
| `views/SchedulesView.tsx:101` | Device progress/snapshot updates erased unsaved foster choices → depend on persisted scalar settings rather than changing objects. | S “does not erase unsaved foster choices…” |
| `guide/FirstRunGuide.tsx:147` | Connecting a different emulator overwrote the selected device; adopting an alias rewrote its mode/config → add a new device or select an existing serial/identity without mutation. | F “adds a new guide device without replacing the selected one…” |
| `guide/FirstRunGuide.tsx:109`, `:121` | Worker updates reset the chosen mode; finishing discovery erased its error → separate step/discovery effects and initialize mode only on relevant changes. | F “keeps the chosen run mode…saves the actual safe profile”; “keeps discovery failure visible…” |
| `App.tsx:421`, `guide/FirstRunGuide.tsx:247` | Stale idle closure sent start after a pause; reopened guide always sent start even when paused → check current device state after enqueue and retain the original idle intent. | F “does not use an idle closure…”; six non-idle quick-action cases; “guide trial adds to a paused queue…” |
| `App.tsx:331` | A delayed guide operation replaced newer skip progress and could cause a later automatic reopen → merge step updates with current progress. | F “keeps a guide skip when a previously submitted trial finishes later”. |
| `guide/storage.ts:21` | Readable stale localStorage overrode fallback after quota/removal failures → track failed writes/removals and prefer current in-memory values. | L completion-with-quota and reset-with-removal-failure cases. |
| `App.tsx:514`, `utils/labels.ts:58` | Idle capture did not update the timestamp; skipped captures without a message were silent → update from the response and map reasons to actionable copy. | F “updates idle screenshot time…explains skipped captures”. |
| `components/QuickActionsGrid.tsx:61`, `:89` | Error-state cards promised automatic execution; disabled-default tasks lacked instructions; unknown cards remained clickable → queue-only copy for non-idle states, setup hints and unknown-task disablement. | F six non-idle cases and “shows setup instructions…disables unknown tasks”. |
| `views/HomeView.tsx:215`, `components/QueuePanel.tsx:262` | Start-button tip was defined but never rendered; paused item removal remained enabled → mount the tip and disable active/paused removal. Add-task button now secondary. | F “renders the start tip…”; QueuePanel “prevents removal of a paused task…”; ControlsBar state/action cases. |
| `views/ConfigEditorView.tsx:121`, `:169` | Old save/create responses could replace the newly selected config or show the previous target's confirmation → ignore responses from obsolete target/load generations. | V old save responses (success/confirmation), delayed create-from-example response; existing exact-content confirmation tests. |
| `yys/console/ui_config.py:93` | Explicit null count silently became 1 despite the positive-integer contract → only omitted counts default; null is rejected. | `tests/test_console_ui_config.py::test_ui_config_rejects_invalid_payloads` extended for null, injected options, string counts and over-limit counts. |

Additional coverage verifies settings 恢复默认, selected-device persistence on WebSocket snapshots, guide skip/remount, remembered logs, all primary control states, and catalog search.

### Nothing lost / safety

- **Settings → Devices** retains add/edit/delete, discovery and alias selection; **Home** retains per-device safe mode and fleet start/pause/resume/stop/skip.
- **Home queue/overflow** retains reorder/remove/retry, clear finished/all, and preset save/apply/delete. **Home preview** retains idle capture, manual refresh and five-second auto refresh. **Logs** retain filters, copy, clear and download.
- **Plans** retains task/preset schedules, weekdays, interval/once rules, enable/edit/delete, missed notices and foster renewal. **Settings → Config** retains form/raw TOML, validation, frozen-content risky-switch confirmation and backups. **History** retains failure reports/assets; WebSocket toasts remain tested.
- No task execution or risky-setting approval checks were removed. Safe guide mode saves exactly `config.live.toml` with `safe_mode: true`; custom creation never overwrites. UI-config accepts no task options. Disabled tasks still pass through task/config validation before any app is built.

### Flaky-test root cause

This was a **product race, not an insufficient test timeout**. Reproduced on isolated repetition 13, then again in a 100-case diagnostic at iteration 27. Persisted queues showed one device failed immediately with `Path escapes project directory`, while its peer timed out at the three-second barrier.

The diagnostic pair was `\\?\D:\…\.maaplus\state\devices\<hash>` versus root `D:\…`. Concurrent creation changes a missing ancestor during Windows `ntpath.realpath` processing; the initial and later missing-path errors can differ, causing Python to retain the extended prefix. `Path.is_relative_to` then sees different anchors. The fix compares equivalent extended/nonextended drive and UNC paths after resolution, without removing symlink containment or altering IO paths. Deterministic prefix tests cover the failure independently of timing. The original barrier remains **3.0 seconds**; no retry or relaxed outcome assertion was added. A temporary diagnostic harness passed **100/100** after the fix and was removed. Ten full-suite runs then passed consecutively.

### Verification tails and remaining limits

```text
uv run pytest -q — 10 consecutive runs, no retries or exclusions
1:  450 passed, 1 warning in 24.23s
2:  450 passed, 1 warning in 22.75s
3:  450 passed, 1 warning in 22.23s
4:  450 passed, 1 warning in 21.59s
5:  450 passed, 1 warning in 21.79s
6:  450 passed, 1 warning in 21.47s
7:  450 passed, 1 warning in 21.63s
8:  450 passed, 1 warning in 21.78s
9:  450 passed, 1 warning in 21.95s
10: 450 passed, 1 warning in 21.95s

console/web: npm run typecheck
> tsc --noEmit
exit 0

console/web: npm test
Test Files  8 passed (8)
     Tests  53 passed (53)
  Duration  7.37s

console/web: npm run build
index-j4Ep_ukS.js  510.50 kB | gzip: 162.74 kB
(!) Some chunks are larger than 500 kB after minification.
✓ built in 629ms
```

Python's sole warning remains Starlette's installed httpx TestClient deprecation. No dependency upgrade was made. Commands used `tools/uv.ps1` for workspace-contained Python caches/temp/bytecode behavior and a workspace npm cache.

Browser verification used the agent-browser-cli skill: real first-run/empty states against the zero-device server, then browser-only fixture devices/logs with mutating requests blocked. Inspected light/dark mode, workbench, logs, plan dialog and settings at 800×720 / 1280×720. Queue widths were 453/453 and 488/488 (client/scroll); document widths were exactly 800 and 1280. After reloading rebuilt assets, the browser error log was empty. Screenshots are `.tmp/ux-*.png`; fixtures and smoke results remain under `.tmp`. No live device screenshot was taken.

Local API smoke: 0 devices, 39 tasks, 6 quick actions, injected UI task options rejected with HTTP 400, config created once and second create returned `already_exists` with unchanged SHA-256. The review browser tab and console were closed; no listener on 8879.

Remaining: exact workbench vertical ordering is partial as described above; the entry bundle still triggers Vite's size advisory. No missing functional entry point was found. Live emulator behavior remains intentionally untested; the previously documented MaaPlus private scheduler adapter and cooperative-shutdown limitations remain. Full logs: `.tmp/ux-pytest-final-{1..10}.log`, `.tmp/ux-typecheck-final.log`, `.tmp/ux-frontend-final.log`, `.tmp/ux-build-final.log`, `.tmp/flaky-probe-fixed.log`, `.tmp/ux-smoke-results.json`, `.tmp/ux-server-stopped.log`.

### Claude review of the simplified UI — 2026-11-14

Re-ran: `uv run pytest -q` 450 passed; `npm run typecheck`, `npm test` (53), `npm run build` pass.
Browser walk-through at 800×600 with the real device entry (no task started):
- Four entries 首页 / 计划 / 记录 / 设置; with one device 首页 opens straight on it; one primary 开始 button,
  停止 disabled while idle; six 常用任务 cards with start-screen hints and count steppers; queue, 画面预览
  and a collapsed 查看日志 below.
- Guide from the header "?": 欢迎 → 连接模拟器 (discovery merged the two MuMu addresses, saved device
  preselected, manual address field) → 选择运行方式 (安全试运行 preselected, 我的配置 marked 需创建) →
  试一下 (领取邮箱 / 单人觉醒, "请先把游戏停在庭院") → 完成. After finishing: still one device,
  `config.live.toml` + safe mode unchanged, no `config.toml` created.
- 设置 → 引导与提示: guide/tips switches, reopen guide, reset tips, guide trial task, editable quick-action
  cards (add/reorder/delete/rename/default count).
- No browser console errors.

Open: on a first visit three contextual tip banners stack above the device card and push the controls
below the fold at 600 px height; consider showing one tip at a time.

## Mobile + opt-in LAN review — 2026-11-14 (Codex)

Reviewed against `console_mobile_brief.md`, the console docs, backend/CLI and frontend. All changes stayed in this repository; no commits, MaaPlus edits, dependency upgrades, real devices/ADB or prohibited automation commands. Browser checks used a zero-device console on port 8881 and browser-only fixtures with every mutating fetch blocked. The review tab and server were closed afterwards.

### Part A coverage

| Brief bullet | Status | Verification |
|---|---|---|
| One breakpoint hook: phone <768, tablet 768–1023, desktop ≥1024 | Done | `useBreakpoint`; source search finds no other app JS media queries; browser checks at 360/430/768/1024/1280. Tablet SideNav width <100; desktop ≥200. |
| Bottom four tabs, 56 px + safe area; compact single-line header/device picker/help; collapsed tablet nav | Done | Browser geometry and MobileAndLan tests; fixed extra outer page scroll caused by app height plus bottom padding. |
| Phone home: sticky state/safe badge/single primary, overflow stop/skip, two-column tasks/steppers, progress, aspect-preserving preview, row queue menus, fullscreen wrapping logs | Done | Browser sticky/full-width/touch/stepper/log assertions; all seven control states and all four queue overflow actions tested. Preview refresh, auto-refresh and fullscreen/long-press retained. |
| Fullscreen add/plan/guide/confirmation sheets, pinned primary, search reachable with keyboard | Done* | Guide footer moved to LayoutFooter; responsive confirmations added. Browser: guide/confirmation footer bottom 784/800 px; plan height 800 px; add-task search y≈118 and footer bottom 404 in a 420 px viewport. |
| Plans/history/devices as cards; scrollable settings tabs; internal-scroll TOML | Done | Source/component checks; plans already use rows/cards; history/device phone branches retained; editor keeps monospace/pre and internal overflow. |
| Targets ≥44 px, inputs ≥16 px, viewport-fit=cover, no horizontal page scroll at 360 | Done* | Browser finds no undersized phone/tablet home buttons, clipped quick steppers or page overflow. Input computed font 16 px; stylesheet covers portal controls too. |
| At most one contextual tip, all breakpoints | Done | Existing prioritized tip queue and dismissal regression pass; schedule tip only mounts on its own page. |
| Optional manifest/icon, no service worker | Done | Existing manifest and SVG icon retained; no service worker. |
| Light/dark, all breakpoints | Done | Browser verifies both modes at all five widths; fixed white phone navigation in dark mode. |

*Desktop browser emulation, including a reduced-height keyboard surrogate, is verified; physical iOS/Android keyboard behavior and native home-screen installation were not tested. This is a validation limit, not a claim of physical-device sign-off.

### Security checklist

| Requirement | Result |
|---|---|
| Default Host list / Origin policy / loopback without auth | PASS: exact original allowed-host list asserted; loopback origins at other ports accepted; foreign Host/Origin and `null` rejected. LAN-only origin tightening does not change the default rule. |
| Every `/api/*` route and WS authenticated; only pair/status exempt | PASS: test enumerates `app.routes` and requests every method without a session; WS closes 1008. Static landing response/built files contain no pairing token. |
| Remote operators cannot administer | PASS: route inventory classifies every read/write, enumerates all nine admin method/path pairs, verifies 403 with “请在电脑上操作” even when paired, and verifies loopback is not denied. New unclassified writes default to admin via a global dependency; a synthetic future write regression proves it. |
| Direct socket identity, proxy headers, mapped IPv6, forged loopback Host | PASS: `proxy_headers=False`, `forwarded_allow_ips=''`, including hostile environment settings; spoofed forwarding headers do not elevate; mapped loopback accepted, mapped remote peer with Host 127.0.0.1 remains remote. Uvicorn defaults confirmed against its official [settings](https://uvicorn.dev/settings/). |
| Origin / rebinding | PASS: LAN origin syntax, HTTP scheme, effective/default ports and credentials/path/fragment checks; matching malicious Host/Origin still rejected by TrustedHost. |
| Pairing / token / bounded state | PASS: compare_digest path, Unicode failures/rate limiting, 10 failures/60 s, recovery, ≤4096 tracked failure clients and ≤256 sessions, token rotation on revoke/restart, memory-only sessions. |
| Cookie / expiry / revocation | PASS: HttpOnly, SameSite=Strict, Path=/, HTTP-compatible; cookie renewed with idle lifetime; expired HTTP/WS rejected; revoke invalidates sessions and closes remote sockets. WS checks idle expiry at most every 30 s, or immediately on the next event. |
| Token logging / persistence | PASS: LAN access log disabled; real uvicorn TCP GET `/?pair=...` leaves no token in captured logs/workspace files. Existing log-store/run-file scan passes. Startup token print remains the sole intended log-like output; admin-only LAN info is deliberately available to the desktop. Landing/API responses use no-store and no-referrer. |
| CLI exposure | PASS: public/unknown/link-local/CGNAT host refusal; no-host LAN binds 0.0.0.0; discovery deduplicates and lists RFC1918 IPv4 only. |

### Bugs fixed and regressions

Frontend paths are relative to `console/web/src`. **B** = `tests/test_console_lan_review.py`; **M** = `__tests__/MobileAndLan.test.tsx`; **T** = `__tests__/AuthTransport.test.ts`; **V** = `tools/check_console_mobile.cjs` (real-browser assertions).

| Repaired file:line | Symptom → fix | Regression |
|---|---|---|
| `yys/console/server.py:65` | Uvicorn's default/environment proxy trust could replace socket identity → explicitly disable it and set an empty trusted-proxy list. | B `server_disables_proxy_trust_and_lan_access_logs` |
| `yys/console/api.py:54` | New write routes could omit the admin guard → global default-admin write dependency with explicit operator allowlist. | B `every_api_route_requires_auth_and_writes_are_classified`, `future_write_defaults_to_admin_and_loopback_can_use_it` |
| `yys/console/auth.py:138` | LAN origin comparison ignored scheme, accepted malformed origin URLs and mishandled equivalent default ports → strict parsing/effective-port comparison, preserving default mode. | B `lan_origin_is_a_real_origin` (13 cases), rebinding/default-policy cases |
| `yys/console/auth.py:263` | Non-ASCII token raised TypeError and escaped the failure limiter → compare UTF-8 bytes, including invalid Unicode replacement. | B `unicode_pairing_uses_digest_and_rate_limits` |
| `yys/console/api.py:543` | An accepted WS kept receiving data after idle expiry → bounded periodic validation without refreshing idle time on heartbeat. | B `open_websocket_expires_and_restart_loses_sessions` |
| `yys/console/api.py:73`, `:160` | Cookie expired after seven absolute days despite activity; auth URLs/responses lacked cache/referrer protections → renew cookie with authenticated activity, no-store/no-referrer. | B `session_cookie_slides_with_idle_lifetime`, real uvicorn/static-token checks |
| `App.tsx:247`, `:101` | StrictMode's second effect raced status against the first pairing exchange; auth-network failure assumed administrator → reuse exchange promise and fail closed; strip token before any await. | M delayed StrictMode exchange, rejected token, unavailable auth |
| `api/client.ts:45`, `:347`, `App.tsx:112` | Other API 401s left broken controls; rejected WS upgrades appear as browser 1006 and retried forever → centralized expiry event and HTTP status check, then pairing gate/reconnect. | T both transport cases; M expiry→pair→second WS connection |
| `views/DevicesDiscoveryView.tsx:194`, `ConfigEditorView.tsx:283`, `GuideSettingsTab.tsx:182` | Remote desktop device edits and config/UI switches remained interactive → disable all affected editors/actions with the existing Chinese reason. | M remote desktop device/config/guide controls |
| `styles.css:879`, `:1119`, `:1323`, `:1341`, `:1402` | Extra page scroll, clipped steppers, max-content log rows, small targets/fonts and white dark-mode tabs → constrain app to available height, fit count controls, width-bound wrapping logs, touch/font minima and dark surface. | V geometry/wrap/44px/16px/light-dark checks |
| `guide/FirstRunGuide.tsx:276`, `components/ResponsiveConfirm.tsx:7` | Guide action scrolled with content; confirmations stayed small on phone → LayoutFooter and fullscreen phone confirmation. | V pinned guide/confirmation/plan/add-task checks; existing guide/config confirmation suites |
| `utils/clipboard.ts:2`, `components/VirtualizedLogPane.tsx:1`, `views/LanAccessTab.tsx:1` | Plain HTTP has no Clipboard API, but optional chaining reported a successful copy → user-initiated selection/copy fallback with cleanup; failure is no longer reported as success. | `__tests__/Clipboard.test.ts`: HTTP fallback and unavailable-copy cases |
| `App.tsx:43`, `:45`, `components/MultiDeviceOverview.tsx:1` | Initial entry 538.66 kB exceeded budget → lazy-load authenticated workbench, desktop nav and multi-device overview. | V built entry ≤510,500 bytes; frontend capability tests/build |

At ≥1024 px the same four entries, device/fleet controls, queue/presets, preview/log tools, schedule/foster tools, history reports, config/safety confirmations, guide/UI preferences and LAN management remain reachable. No desktop capability was removed. Dependencies and existing safety/task validation were retained.

### Final verification tails

```text
uv run pytest -q (three consecutive final runs, no retries/exclusions)
483 passed, 1 warning in 24.99s
483 passed, 1 warning in 24.20s
483 passed, 1 warning in 23.74s

npm run typecheck
> tsc --noEmit
exit 0

npm test
Test Files 11 passed (11)
Tests      83 passed (83)
Duration   7.15s

npm run build
index-DmnEN8J2.js 478.67 kB | gzip 153.68 kB
✓ built in 630ms

node tools/check_console_mobile.cjs <review-tab-id>
PASS: 360/430/768/1024/1280, light + dark, sheets, keyboard-height surrogate,
      wrapping log, touch sizes, sticky controls, collapsed tablet nav, bundle budget
Entry bytes: 478678 (down 59.98 kB from 538.66 kB; below original ~510 kB)
```

Python's one warning is the existing Starlette/httpx TestClient deprecation. Logs are `.tmp/mobile-pytest-final-{1,2,3}.log`, `mobile-typecheck-final.log`, `mobile-frontend-final.log`, `mobile-build-final.log`, `mobile-browser-check.log` and `mobile-browser-results.json`. Browser regression runner creates and removes its own fixture HTML, blocks mutations and requires a zero-device server. No functional item remains missing from this brief; physical-device/keyboard/PWA testing remains unperformed, as do the previously documented emulator/runtime integration checks outside this review's scope.

Final clipboard-only follow-up passed typecheck/83 frontend tests/build; it does not change layout. Browser geometry was recorded before this follow-up; the final entry size was checked again against the same budget.

## Claude review — mobile layout and `--lan` (2026-11-14)

Re-ran everything and checked a real `yys console --lan` server from the machine's LAN address (a
non-loopback peer) in the browser pane at 375×812 light/dark and at 800 px, plus curl probes.

Verified: unpaired API 401; wrong token 401; foreign Origin 403; foreign Host 400; pairing sets an
HttpOnly session cookie and strips `?pair=`; paired phone gets snapshot 200 but add-device, discovery,
ui-config PUT and revoke-all 403; cross-origin request with a valid cookie 403; 断开所有手机 kills the
old session and the old token (both 401) and rotates the link; token absent from the uvicorn log and
`.maaplus/`. Phone: bottom tabs, no horizontal scroll at 375 px, remote 设置 shows "请在电脑上操作".

Fixed in this review (regression tests in `MobileAndLan.test.tsx` where testable):
- `guide/storage.ts` `readThemePreference`: with no saved choice the app was always light, so a
  phone in dark mode opened light → follows `prefers-color-scheme` until the user picks.
- `App.tsx` logs-open state: the remembered "log open" preference reopened the full-screen log sheet
  on every phone visit, hiding 首页 → not restored or saved on phones.
- `styles.css` `.lan-pairing-grid`: at 800 px long URLs squeezed the QR column to zero (QR drawn over
  the links, caption one character per line) → QR column `auto`, links `minmax(0, 1fr)`.
- `yys/console/server.py`: the LAN warning + pairing links were not flushed when stdout is redirected
  → `flush=True`.

Open: physical phone keyboard / add-to-home-screen untested; quick-action cards without a 次数 stepper
leave empty space beside cards with one (cosmetic).

## 时间轴复核与修正 — 2026-11-15

按 `console_timeline_brief.md`、`CONSOLE.md`、本文件及 `LIVE_TEST.md` / `PORTING.md` 复核。39 个任务的 `summary / stop_when / start_screen / notes / verified` 全部逐项比对当前 handlers、flows、steps、activities、decisions、settings 和 guards；文档中的旧行为不覆盖当前代码，实测范围以 LIVE_TEST 的具体结果为准。未改样式设计，仅修复长文本溢出；未提交 commit、未访问设备或 ADB、未执行游戏任务，未修改 MaaPlus。

### task_info 修正（前 → 后及依据）

以下是改动要点；未改的入口、停止条件也已核对。来源路径均相对仓库；实测结论另共同依据 `docs/LIVE_TEST.md`，移植范围共同依据 `docs/PORTING.md`。回归为 `tests/test_console_timeline_review.py::test_audited_task_contract` 的全部 39 个参数，以及 verified 集合和资源默认值测试。

| task key | 前 → 后 | 实现依据（`yys/` 下） |
| --- | --- | --- |
| solo | 未说明异常清理边界 → 体力不足/御魂满中止，异常不保证关加成，仅单人觉醒实测 | `handlers/battle.py`, `steps/buffs.py`, `guards.py` |
| sougenbi | 缺票正常停止且总能关加成 → 无独立缺票识别，不能入战会超时；仅痴阵实测 | `handlers/battle.py`, `steps/setup.py`, `steps/buffs.py` |
| spirit | 超时仍关闭加成 → 超时/守卫中止不保证关闭；保留三层实测范围 | `handlers/battle.py`, `steps/buffs.py` |
| awakening | 超时仍关闭加成 → 补充资源守卫及异常清理限制 | `handlers/battle.py`, `guards.py` |
| personal | 自动策略及保级用内部术语描述 → 明说保级第九格、降级可能故意认输；补充未实测分支 | `handlers/raid.py`, `decisions/raid.py`, `settings.py` |
| guild | 共翻完四屏 → 向下翻页四次；未选目标寮等停止条件具体化 | `handlers/raid.py`, `decisions/raid.py` |
| exploration | 轮换/喂食边界不清 → 不自动喂食或清御魂；宝箱、狗粮轮换未实测 | `handlers/exploration.py`, `guards.py`, `settings.py` |
| signin | “绝不会误点” → 文字白名单、不用一键完成；识别异常停止 | `flows/claims.py`, `decisions/claims.py` |
| agency | 恢复流程一概仅离线 → 区分旧事故后恢复与永久禁用后的独立恢复；一键完成不可配置重开 | `flows/agency.py`, `daily.py` |
| mail | verified=true（只有空邮箱返回）→ false，领取主分支未实测 | `flows/mail.py` |
| share | 必定生成二维码领奖 → 尝试；保留未装微信/QQ阻塞说明 | `flows/rewards.py`, `steps/share_reward.py` |
| bond | verified=true（无弹窗跳过）→ false，仅关闭已有弹窗，不发送祝福 | `flows/rewards.py` |
| flower | “可领取の” → 普通中文“当前花合战任务奖励” | `flows/rewards.py` |
| shop | 只读路径被算作整项验证 → verified=false；免费礼包一点击即领，无购买确认可取消 | `flows/shop.py`, `decisions/shop.py`, `settings.py` |
| weekly_shop | 购买范围/全买/货币不明确，verified=true → 固定商品全买及四种货币、日期意图日志；只读不等于购买验收，false | `flows/shop.py`, `decisions/shop.py`, `settings.py` |
| foster | “最优”、扫描及放入描述过强 → 优先卡可提前结束，实测放第一张Lv.19；不是选最佳式神，全周期续期未实测 | `flows/foster.py`, `decisions/foster.py` |
| bounty | 探索或碎片、当日预算、遇线索关闭 → 已接勾玉悬赏，仅碎片或秘闻；本次预算；不支持页面原地报错 | `flows/bounty.py`, `decisions/bounty.py` |
| illustration | 总会关闭回庭院、verified=true → 启用提示留原处，下载守卫取消；仅跳过实测，false | `flows/rewards.py`, `guards.py` |
| courtyard_bonus | “绝不会点击其它项目” → 白名单机制；永久勾玉卡实测，周末补给未单独实测 | `flows/claims.py`, `decisions/claims.py` |
| team | 超时也退出房间、邀请笼统默认关闭 → 超时报错不保证退出；主动邀请关，继续邀请/接受邀请默认开 | `flows/team.py`, `steps/team_invite.py`, `settings.py` |
| digui | 凌晨直接跳过/停止条件省略 → 可能先导航；补预算、默认一次失败重试及未测范围 | `flows/digui.py`, `settings.py` |
| secret | 返回/关加成保证未限定 → 补充异常不保证、可选分享未实测 | `flows/dungeon.py`, `flows/dungeon_hooks.py` |
| qiling | 罗盘“默认停止”、verified=true → 默认不点中级罗盘；显式使用后结算停止；只有探查胜利/结契战败实测，false；说明默认召唤/邀请及未移植路线 | `flows/qiling.py`, `steps/qiling.py`, `steps/qiling_team.py`, `settings.py` |
| hero_experience | 提醒设置及异常边界省略 → 默认勾选本周不提醒，满级/提醒未单独实测，异常不保证清理 | `flows/dungeon_hooks.py`, `settings.py` |
| hero_skill | 未授权升级也回探索、verified=true → 关闭升级时遇弹窗原地报错；普通配置升级/重置默认开；只有失败实测，false | `flows/dungeon_hooks.py`, `settings.py` |
| daily | 默认“安全子项”、仅成功项续跑跳过 → 明列默认四项及地鬼消耗；完成/只读/跳过均记账，地鬼正常失败结果可跳过继续 | `daily.py`, `settings.py` |
| scroll | 每轮资源规模省略 → 默认20章/30胜且受预算限制，个人突破可能主动认输；仅小轮次实测 | `scroll.py`, `settings.py` |
| liudao | 不买宁息商店、65秒重启、安全退出 → 会用局内金币买柔风，不买万相；65秒退战重试；异常原地报错；补充未测分支 | `handlers/liudao.py`, `decisions/liudao.py`, `settings.py` |
| liudao_jue | 技能优先级不实、异常退回、购买默认模糊 → 优先六道轰雷；购买/召唤商店默认开；读数不明原地报错 | `handlers/liudao_jue.py`, `decisions/liudao_jue.py`, `settings.py` |
| dark_domain | 完成次数、奖励满即全部结束、超时返回 → 次数是实际进攻预算；只跳过满额类别；默认10秒主动退战，超时原地报错 | `handlers/dark_domain.py`, `decisions/dark_domain.py`, `settings.py` |
| investigation | 超时返回、预设范围省略 → 支持预设但默认关；超时原地报错 | `handlers/activities.py`, `activities/specs.py`, `settings.py` |
| duel | “名仕停止可防掉分” → 不保证排名/胜率；保留胜负均计次及人工入口 | `decisions/activities.py`, `activities/screens.py` |
| hyakki | 随机选位“押中”、投豆能力模糊 → 固定区域随机间隔投豆，不追踪单个鬼怪 | `decisions/activities.py`, `handlers/activities.py` |
| ultra | 召唤默认值省略 → 自动召唤默认开，疲劳满停且不购买恢复 | `decisions/activities.py`, `settings.py` |
| dojo | “以保战绩” → 失败继续受预算限制，不保证战绩 | `decisions/activities.py`, `activities/screens.py` |
| lbs | 建房/邀请风险表述含混 → 建房和标记默认开，无好友邀请；只兼容加成结算，无加成开关管理 | `decisions/activities.py`, `activities/specs.py`, `settings.py` |
| monthly | 定时退战即任务停止 → 可能继续下一战直到预算；标题必填且人工就位 | `decisions/activities.py`, `handlers/activities.py`, `settings.py` |
| golden | 内部配置词描述默认禁用 → 普通中文明确默认未启用、人工确认开放及入口，保留未实测 | `activities/specs.py`, `handlers/activities.py`, `settings.py` |
| event_phase2 | 内部键值描述启动要求 → 默认未启用且标题必填，明确通用按钮兼容与人工入口 | `activities/specs.py`, `handlers/activities.py`, `settings.py` |

`verified` 从24项true收紧为17项：`solo, sougenbi, spirit, awakening, personal, guild, exploration, signin, flower, courtyard_bonus, foster, digui, secret, hero_experience, daily, scroll, liudao`。其含义仅为 LIVE_TEST 有成功主流程证据，notes 明示层数、变体、可选分支和未验收范围，不表示所有功能已测。七项降级为false：`mail, bond, illustration, shop, weekly_shop, qiling, hero_skill`；`agency` 等原false保持false。

### 验收覆盖

| 要求 | 结果 / 证据 |
| --- | --- |
| 全部任务五字段及实测标记 | 39项逐项审阅；39参数语义回归、精确verified集合和默认值回归 |
| running→queue→schedule→foster、顺延、idle waiting_start、暂停、进度 | 原 `test_console_timeline.py` 加 paused/daily、碰撞计划后寄养、禁用寄养回归；不启动worker |
| 每规则50次上限、interval、过期once、weekday、禁用、删除设备/预设 | 原cap/preset测试加本次occurrence/deleted-device/missing-preset测试；删除预设仍显示且标明无法执行 |
| 本地无夏令时日历、注入clock、今天/明天 | +07/+12固定偏移时钟测试；浏览器跨午夜标签、带偏移ISO、跨日结束时间测试；页面明示浏览器时区 |
| 历史窗口/估算 | 当日且最近12小时的终态记录；按设备过滤前不截全局100条；单位中位数×次数、默认表、未知、零/负/损坏样本和进度回归 |
| hours/all/单设备/404、纯计算及锁 | hours=1..168，非法参数422；all/单设备和未知404；I/O期间另一线程实际取得service/scheduler/worker锁；无设备访问 |
| 权限及路由枚举 | `/api/timeline`为operator；配对手机200、未配对401；现有安全/路由枚举测试通过；详情沿用原端点与权限/确认框 |
| 首页/计划tab/分组/现在/详情/动作 | 首页运行项+接下来3项、相对时间及跳转；时间轴首tab、计划列表次tab及寄养设置保留；队列上下移/确认删除、计划编辑/暂停、失败报告由组件测试覆盖 |
| WS/60s刷新/筛选/空态 | 250ms合并事件、同一筛选不并发请求、一次尾随刷新、固定60s轮询、卸载清理；旧筛选响应不覆盖；错误不伪装空态 |
| 手机/浅深色/无横滚 | 真实浏览器360/800/1280px × light/dark共6组；长计划名、详情面板、明天、配对operator按钮及删除确认均通过 |
| 包体与懒加载 | 最终入口479.57KB；完整时间轴随SchedulesView懒加载，首页资源中未加载该块；浏览器runner检查480000-byte预算 |

### 功能缺陷、定位与回归

行号以本次最终工作区为准；任务文字改动之外，新增回归也覆盖修复前可触发的失败条件。

| 文件:行 | 症状 → 修复 | 回归 |
| --- | --- | --- |
| `yys/console/task_info.py:23` | 行为/消费/停止保证或验证标记失实 → 上表逐项纠正 | `test_audited_task_contract`, `test_verified_matches_live_evidence_not_readonly_skip_or_failed_battle`, `test_documented_resource_defaults` |
| `yys/console/timeline.py:102` | 零成功或未知成功数用请求次数估算；坏时间/负时长污染或崩溃；trace符号链接可越出run目录 → 只收有效完成单位、正有限时长，校验trace边界 | `test_estimates_ignore_zero_negative_unknown_units_and_bad_dates`, `test_estimator_rejects_trace_link_outside_run` |
| `yys/console/timeline.py:318` | 暂停仍称运行、daily子项数显示3/1 → 显式paused，非战斗运行按一次任务计数 | `test_paused_daily_queue_missing_preset_and_io_outside_locks` |
| `yys/console/timeline.py:462` | 忙队列顺延提示覆盖已删除预设提示 → 同时显示顺延和无法执行 | 同上missing-preset回归 |
| `yys/console/timeline.py:523` | 历史混入昨天/未终结、其它设备100条挤掉当前设备、旧任务显示当前默认次数 → 当日12h终态、先过滤、实际观测计数；不读取失败报告正文 | `test_history_today_terminal_filtered_before_limit_and_daily_progress` |
| `yys/console/timeline.py:611` | 显式注入时钟仍用宿主日历 → occurrence采用该时钟时区 | `test_explicit_clock_controls_calendar_timezone` |
| `yys/console/history.py:150`, `api.py:493`, `service.py:787` | 详情“最近5次”被其它任务截断；带时区ISO按字符串排序错 → API先按任务/设备筛选、再按绝对时间排序截取；保留未分配设备CLI历史 | `test_history_api_filters_task_before_limit_and_sorts_absolute_time` |
| `console/web/src/components/TimelineDetailPanel.tsx:90` | 中文trace任务名遗漏、最近记录排序错 → 请求目标任务/设备，兼容名称并按实际时间排 | `Timeline.test.tsx` Chinese trace/last-five用例 |
| `console/web/src/hooks/useTimeline.ts:6` | WS突发请求风暴、计时器/闭包和旧筛选响应竞态、请求失败显示为空 → 共用合并/串行刷新hook、60s固定轮询、清理及错误状态 | `TimelineRefresh.test.tsx` 前4项（突发20次、慢请求、切设备、加载失败） |
| `console/web/src/components/TimelineView.tsx:77` | 打开的详情保留旧进度/已删除项 → 按当前entries重新解析，消失时关闭 | `Timeline.test.tsx` refreshed detail用例 |
| `console/web/src/utils/timeline.ts:44` | 午夜前明天仅显示钟点、跨日结束无日期、暂停/未知仍承诺完成 → 明天/跨日标签及暂停/未知说明 | `TimelineRefresh.test.tsx` 后2项 |
| `console/web/src/styles.css:1703` | 360px长计划名badge内部宽991px、卡片仅302px → 局部限制宽度并允许badge文字换行 | `tools/check_console_timeline.cjs` 卡片/页面/面板scrollWidth断言及6组截图 |

### 最终验证与限制

所有最终检查使用工作区缓存；Python通过 `./tools/uv.ps1 run pytest -q` 执行（等价调用uv，避免写入外部editable项目）。连续三轮完整测试，没有筛掉测试：

```text
pytest #1: 546 passed, 1 warning in 23.98s
pytest #2: 546 passed, 1 warning in 24.27s
pytest #3: 546 passed, 1 warning in 23.79s
npm run typecheck: exit 0
npm test: Test Files 13 passed (13); Tests 98 passed (98)
npm run build:
  SchedulesView-bDz7t14T.js  25.73 kB | gzip 8.22 kB
  index-CpkBSl3o.js         479.57 kB | gzip 153.98 kB
  built in 615ms
browser final build: PASS 360/800/1280 × light/dark; entry 479579 bytes
cleanup: dedicated tab closed; console stopped; port 8883 released; fixture removed
```

唯一Python warning是已有Starlette/httpx TestClient弃用提示。日志：`.tmp/timeline-pytest-final-{1,2,3}.log`、`timeline-typecheck-final.log`、`timeline-frontend-final.log`、`timeline-build-final.log`、`timeline-browser-check.log`；浏览器尺寸结果为 `.tmp/timeline-browser-results.json`，截图为 `.tmp/timeline-{width}-{theme}.png` 及详情图。可复用浏览器回归脚本 `tools/check_console_timeline.cjs` 要求无设备console，拦截全部变更请求，仅以fixture模拟手机操作权限。

最终构建已完整重跑六组浏览器检查，入口实测479579 bytes。无设备console的snapshot和timeline读取成功；检查后关闭专用浏览器页与本次console进程，确认8883端口不再监听，临时fixture HTML已移除。

未发现仍缺失的本次离线验收功能。未做实机运行、真实手机键盘/PWA或真实寄养全周期验收；本次不会把这些标为已测。暂停、手动开始、未知时长的未来位置仍是有说明的条件估算，并非执行承诺；每规则50次和当天最近12小时是明确展示边界。

## Claude review — 时间轴 (2026-11-15)

Spot-checked `task_info` for personal, liudao, foster, agency and awakening against the code and
LIVE_TEST.md: grounded, partial verification stated in notes. Checked a real console with the configured
device (two queue items added without starting, removed afterwards) at desktop and 375 px.

Fixed in this review:
- `yys/console/timeline.py` idle queue: every waiting item got expected_start = now, so the axis showed
  all of them at the same minute → chained in queue order from now (does not push `busy_until`).
  Test: `test_timeline_idle_queue_waiting_start` now asserts the chain.
- `yys/console/history.py` `_parse_run_jsonl`: `/api/timeline` took 6–7 s and `/api/history` 3.7 s
  because every request re-parsed ~450 MB of run.jsonl (183 runs after live tests) → cache by
  (mtime_ns, size), bounded, callers get copies; `service.py` warms it in a daemon thread at startup.
  Measured: timeline 0.09 s including the first request after start. Test:
  `tests/test_console_history_cache.py`.

Open: the detail panel's history rows mix "1/1" and "完成 0" labels for older run-trace entries
(cosmetic); `.maaplus/runs` is 12 GB of debug images from live tests and is never pruned.
