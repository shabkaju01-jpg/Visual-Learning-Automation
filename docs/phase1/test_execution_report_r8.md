# Phase 1 — Test Execution Report (Revision 8)

**Project:** Visual Learning Automation Studio (VLAS)  
**Phase:** 1 — Gemini Image Generation  
**Revision:** 8 (finalization run)  
**Branch:** `phase/1-gemini-integration` (worktree `.worktrees/phase1-gemini`)  
**Code state at run time:** commit `02c57a5` (implementation HEAD; this report and the doc corrections are committed on top of it)  
**Date:** 2026-12-15  

## Environment

| Item | Value |
|---|---|
| Python | 3.11.9 (MSC v.1932 64 bit, AMD64) |
| Pillow | 13.0.0 |
| google-genai | 1.75.0 (R8 pin `google-genai>=2.34.0,<3`; superseded 2026-12-15 by the SDK 2.x migration — installed 2.34.0, pin `google-genai>=2.34.0,<3`; see `known_issues_sdk2.md` and `test_execution_report_sdk2.md`) |
| pytest | 9.2.0 |
| Builder | `local_builder.py` listening on 127.0.0.1:8765, started from the worktree checkout with `PUPPETEER_EXECUTABLE_PATH` pinned to system Chrome; `/health` before the run returned `{"status":"ok","service":"vlas-builder","output":"<worktree>\\output"}` |
| Mermaid CLI | global `mmdc` resolved by `local_builder._resolve_mmdc()`; `PUPPETEER_EXECUTABLE_PATH` pinned to `C:\Program Files\Google\Chrome\Application\chrome.exe` for the in-process build suite — the Playwright-managed Chromium in this environment is missing `icudtl.dat` and cannot launch |
| GEMINI_API_KEY | not set in the environment and not present in the main checkout `.env` — live smoke verification recorded as PENDING below (skip path executed, exit code 0) |

## Results Summary

Skipped tests are never counted as passed. Counts below are the pytest/runner summaries verbatim from the captures in this report.

### Phase 1 integration suites (`tests/phase1/`)

| Command | Passed | Failed | Skipped |
|---|---|---|---|
| `py -3.11 -m pytest tests/phase1/test_image_validation.py -v` | 40 | 0 | 0 |
| `py -3.11 -m pytest tests/phase1/test_gemini_provider.py -v` | 31 | 0 | 0 |
| `py -3.11 -m pytest tests/phase1/test_image_service.py -v` | 28 | 0 | 0 |
| `py -3.11 -m pytest tests/phase1/test_pipeline_integration.py -v` | 10 | 0 | 0 |
| `py -3.11 -m pytest tests/phase1/test_regression_phase1.py -v` | 12 | 0 | 0 |
| `py -3.11 tests/phase1/smoke_test_gemini_live.py` | n/a (skip path) | 0 | n/a — SKIP with exit code 0; live verification PENDING (KI-R8-1) |

Phase 1 totals: 121 passed, 0 failed, 0 skipped across the five pytest suites.

### Phase 0 regression and artifact suites (repo root and `automation/tests/`)

| Command | Passed | Failed | Skipped |
|---|---|---|---|
| `py -3.11 -m pytest test_outputs.py -v` | 17 | 0 | 5 (PNG/PDF degraded-mode skips only) |
| `py -3.11 -m pytest test_regression.py -v` | 33 | 0 | 0 |
| `py -3.11 automation/tests/test_full_cycle.py` | 18 PASS | 0 FAIL | 0 |

All suites exited with code 0. Deviation note: the first execution of `test_outputs.py` in this session ran without `PUPPETEER_EXECUTABLE_PATH` pinned and produced 15 passed / 7 skipped (the two SVG tests skipped because the in-process build could not render SVG through the broken Playwright Chromium cache). The suite was re-run unchanged with the Chrome pin restored — the command above and the counts in the table are from that run, matching the Revision 8 baseline of 17 passed / 0 failed / 5 skipped. No test was deselected or removed.

## Command 1 — tests/phase1/test_image_validation.py (Phase 1)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packag
es\pytest_asyncio\plugin.py:299: PytestDeprecationWarning: The configuration 
option "asyncio_default_fixture_loop_scope" is unset.
At J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\p
hase1-gemini\docs\phase1\_run_r8_suites.ps1:19 char:12
+   $text = (& py @($x.c) *>&1 | Out-String)
+            ~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset. 
   :String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" 
caching scope. Future versions of pytest-asyncio will default the loop scope 
for asynchronous fixtures to "function" scope. Set the default fixture loop 
scope explicitly in order to avoid unexpected behavior in the future. Valid 
fixture loop scopes are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 40 items

tests/phase1/test_image_validation.py::TestValidPNG::test_valid_png_larger_passes PASSED [  2%]
tests/phase1/test_image_validation.py::TestValidPNG::test_valid_png_minimum_size_met PASSED [  5%]
tests/phase1/test_image_validation.py::TestValidPNG::test_valid_png_passes PASSED [  7%]
tests/phase1/test_image_validation.py::TestValidJPEG::test_valid_jpeg_minimum_size_met PASSED [ 10%]
tests/phase1/test_image_validation.py::TestValidJPEG::test_valid_jpeg_passes PASSED [ 12%]
tests/phase1/test_image_validation.py::TestEmptyBytes::test_empty_bytes_raises_validation_error PASSED [ 15%]
tests/phase1/test_image_validation.py::TestTooSmall::test_4095_bytes_png_raises_validation_error PASSED [ 17%]
tests/phase1/test_image_validation.py::TestTooSmall::test_512_bytes_raises_validation_error PASSED [ 20%]
tests/phase1/test_image_validation.py::TestTooSmall::test_zero_bytes_raises_validation_error PASSED [ 22%]
tests/phase1/test_image_validation.py::TestInvalidMagicBytes::test_gif_magic_raises_validation_error PASSED [ 25%]
tests/phase1/test_image_validation.py::TestInvalidMagicBytes::test_jpeg_magic_too_short_raises_validation_error PASSED [ 27%]
tests/phase1/test_image_validation.py::TestInvalidMagicBytes::test_pdf_magic_raises_validation_error PASSED [ 30%]
tests/phase1/test_image_validation.py::TestInvalidMagicBytes::test_random_bytes_no_valid_magic_raises_validation_error PASSED [ 32%]
tests/phase1/test_image_validation.py::TestValidateImageBytesWithPillow::test_corrupt_jpeg_valid_header PASSED [ 35%]
tests/phase1/test_image_validation.py::TestValidateImageBytesWithPillow::test_corrupt_png_valid_header PASSED [ 37%]
tests/phase1/test_image_validation.py::TestValidateImageBytesWithPillow::test_valid_jpeg_with_pillow PASSED [ 40%]
tests/phase1/test_image_validation.py::TestValidateImageBytesWithPillow::test_valid_png_with_pillow PASSED [ 42%]
tests/phase1/test_image_validation.py::TestValidateImageBytesWithPillow::test_zero_dimension_image PASSED [ 45%]
tests/phase1/test_image_validation.py::TestValidateImageBytesPurePython::test_pillow_fallback_jpeg_truncated PASSED [ 47%]
tests/phase1/test_image_validation.py::TestValidateImageBytesPurePython::test_pillow_fallback_jpeg_with_eoi_requires_dimensions PASSED [ 50%]
tests/phase1/test_image_validation.py::TestValidateImageBytesPurePython::test_pillow_fallback_png_truncated PASSED [ 52%]
tests/phase1/test_image_validation.py::TestValidateImageBytesPurePython::test_pillow_fallback_png_with_iend_requires_dimensions PASSED [ 55%]
tests/phase1/test_image_validation.py::TestValidateImageBytesEdgeCases::test_empty_bytes_raises PASSED [ 57%]
tests/phase1/test_image_validation.py::TestValidateImageBytesEdgeCases::test_none_raises PASSED [ 60%]
tests/phase1/test_image_validation.py::TestValidateImageBytesEdgeCases::test_too_small_raises PASSED [ 62%]
tests/phase1/test_image_validation.py::TestValidateImageBytesEdgeCases::test_unrecognized_format_raises PASSED [ 65%]
tests/phase1/test_image_validation.py::TestPillowGeneratedFixtures::test_corrupt_fixtures_verified_before_use PASSED [ 67%]
tests/phase1/test_image_validation.py::TestPillowGeneratedFixtures::test_corrupt_png_raises_validation_error PASSED [ 70%]
tests/phase1/test_image_validation.py::TestPillowGeneratedFixtures::test_truncated_jpeg_raises_validation_error PASSED [ 72%]
tests/phase1/test_image_validation.py::TestPillowGeneratedFixtures::test_truncated_png_raises_validation_error PASSED [ 75%]
tests/phase1/test_image_validation.py::TestPillowGeneratedFixtures::test_valid_jpeg_fixture_passes_validation PASSED [ 77%]
tests/phase1/test_image_validation.py::TestPillowGeneratedFixtures::test_valid_png_fixture_passes_validation PASSED [ 80%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_fallback_jpeg_dimensions_enforced PASSED [ 82%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_fallback_parses_real_dimensions PASSED [ 85%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_fallback_png_dimensions_enforced PASSED [ 87%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_jpeg_127x127_fails PASSED [ 90%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_jpeg_128x128_passes PASSED [ 92%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_png_127x128_fails PASSED [ 95%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_png_128x127_fails PASSED [ 97%]
tests/phase1/test_image_validation.py::TestMinimumDimensionEnforcement::test_png_128x128_passes PASSED [100%]

============================= 40 passed in 0.39s ==============================

```

Exit code: 0

## Command 2 — tests/phase1/test_gemini_provider.py (Phase 1)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packag
es\pytest_asyncio\plugin.py:299: PytestDeprecationWarning: The configuration 
option "asyncio_default_fixture_loop_scope" is unset.
At J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\p
hase1-gemini\docs\phase1\_run_r8_suites.ps1:19 char:12
+   $text = (& py @($x.c) *>&1 | Out-String)
+            ~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset. 
   :String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" 
caching scope. Future versions of pytest-asyncio will default the loop scope 
for asynchronous fixtures to "function" scope. Set the default fixture loop 
scope explicitly in order to avoid unexpected behavior in the future. Valid 
fixture loop scopes are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 31 items

tests/phase1/test_gemini_provider.py::TestGeminiProviderSuccess::test_generate_provider_name PASSED [  3%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderSuccess::test_generate_returns_bytes PASSED [  6%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderAuthError::test_401_raises_auth_error PASSED [  9%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderAuthError::test_permission_denied_does_not_raise_billing_error PASSED [ 12%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderAuthError::test_permission_denied_raises_auth_error PASSED [ 16%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderBillingError::test_billing_keyword_401_raises_billing_error PASSED [ 19%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderBillingError::test_billing_not_enabled_403_raises_billing_error PASSED [ 22%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderBillingError::test_upgrade_keyword_429_raises_billing_error PASSED [ 25%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderRateLimitError::test_429_no_billing_keyword_raises_rate_limit PASSED [ 29%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderTimeoutError::test_timeout_error_raises_gemini_timeout PASSED [ 32%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderTimeoutError::test_timeout_message_raises_gemini_timeout PASSED [ 35%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderEmptyResponse::test_output_image_data_none_raises_api_error PASSED [ 38%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderEmptyResponse::test_output_image_none_raises_api_error PASSED [ 41%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderNoCandidates::test_no_output_image_raises_api_error PASSED [ 45%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderEnvIsolation::test_config_api_key_none_when_env_empty_string PASSED [ 48%]
tests/phase1/test_gemini_provider.py::TestGeminiProviderEnvIsolation::test_config_api_key_none_when_env_unset PASSED [ 51%]
tests/phase1/test_gemini_provider.py::TestConstructorNoEnvMutation::test_constructor_does_not_mutate_environ PASSED [ 54%]
tests/phase1/test_gemini_provider.py::TestConstructorNoEnvMutation::test_constructor_raises_dependency_error_on_type_error PASSED [ 58%]
tests/phase1/test_gemini_provider.py::TestRedactKey::test_redact_key_empty PASSED [ 61%]
tests/phase1/test_gemini_provider.py::TestRedactKey::test_redact_key_long PASSED [ 64%]
tests/phase1/test_gemini_provider.py::TestRedactKey::test_redact_key_short PASSED [ 67%]
tests/phase1/test_gemini_provider.py::TestApiKeyRedaction::test_api_key_not_in_exception_message PASSED [ 70%]
tests/phase1/test_gemini_provider.py::TestApiKeyRedaction::test_api_key_not_in_log_output PASSED [ 74%]
tests/phase1/test_gemini_provider.py::TestNoCauseOnDomainErrors::test_no_cause_on_api_error PASSED [ 77%]
tests/phase1/test_gemini_provider.py::TestNoCauseOnDomainErrors::test_no_cause_on_auth_error PASSED [ 80%]
tests/phase1/test_gemini_provider.py::TestNoCauseOnDomainErrors::test_no_cause_on_billing_error PASSED [ 83%]
tests/phase1/test_gemini_provider.py::TestNoCauseOnDomainErrors::test_no_cause_on_rate_limit_error PASSED [ 87%]
tests/phase1/test_gemini_provider.py::TestApiKeyNotInChainOrTraceback::test_api_key_not_in_cause PASSED [ 90%]
tests/phase1/test_gemini_provider.py::TestApiKeyNotInChainOrTraceback::test_api_key_not_in_context PASSED [ 93%]
tests/phase1/test_gemini_provider.py::TestApiKeyNotInChainOrTraceback::test_api_key_not_in_metadata_json PASSED [ 96%]
tests/phase1/test_gemini_provider.py::TestApiKeyNotInChainOrTraceback::test_api_key_not_in_traceback PASSED [100%]

============================= 31 passed in 0.22s ==============================

```

Exit code: 0

## Command 3 — tests/phase1/test_image_service.py (Phase 1)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packag
es\pytest_asyncio\plugin.py:299: PytestDeprecationWarning: The configuration 
option "asyncio_default_fixture_loop_scope" is unset.
At J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\p
hase1-gemini\docs\phase1\_run_r8_suites.ps1:19 char:12
+   $text = (& py @($x.c) *>&1 | Out-String)
+            ~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset. 
   :String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" 
caching scope. Future versions of pytest-asyncio will default the loop scope 
for asynchronous fixtures to "function" scope. Set the default fixture loop 
scope explicitly in order to avoid unexpected behavior in the future. Valid 
fixture loop scopes are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 28 items

tests/phase1/test_image_service.py::TestAllPromptsSucceed::test_all_ok_metadata_records_ok_status PASSED [  3%]
tests/phase1/test_image_service.py::TestAllPromptsSucceed::test_all_ok_mode_is_provider_name PASSED [  7%]
tests/phase1/test_image_service.py::TestAllPromptsSucceed::test_image_files_written_to_folder PASSED [ 10%]
tests/phase1/test_image_service.py::TestPartialFailure::test_one_failure_gives_partial_mode PASSED [ 14%]
tests/phase1/test_image_service.py::TestPartialFailure::test_partial_manifest_has_mixed_statuses PASSED [ 17%]
tests/phase1/test_image_service.py::TestNullImageProviderPath::test_null_provider_name PASSED [ 21%]
tests/phase1/test_image_service.py::TestNullImageProviderPath::test_null_provider_raises_image_generation_error PASSED [ 25%]
tests/phase1/test_image_service.py::TestNullImageProviderPath::test_provider_none_no_mode_in_result PASSED [ 28%]
tests/phase1/test_image_service.py::TestNullImageProviderPath::test_provider_none_string_no_mode_in_result PASSED [ 32%]
tests/phase1/test_image_service.py::TestManualImageProvider::test_manual_provider_multiple_images PASSED [ 35%]
tests/phase1/test_image_service.py::TestManualImageProvider::test_manual_provider_name PASSED [ 39%]
tests/phase1/test_image_service.py::TestManualImageProvider::test_manual_provider_returns_supplied_bytes PASSED [ 42%]
tests/phase1/test_image_service.py::TestManualImageProvider::test_manual_service_run_produces_manual_mode PASSED [ 46%]
tests/phase1/test_image_service.py::TestBudgetExceeded::test_budget_exceeded_marks_remaining_as_failed PASSED [ 50%]
tests/phase1/test_image_service.py::TestShortCircuitNoProvider::test_no_image_provider_key_gives_no_mode PASSED [ 53%]
tests/phase1/test_image_service.py::TestShortCircuitNoProvider::test_provider_none_string_gives_no_mode PASSED [ 57%]
tests/phase1/test_image_service.py::TestPerRequestTimeout::test_budget_exhausted_after_one_image PASSED [ 60%]
tests/phase1/test_image_service.py::TestPerRequestTimeout::test_budget_exhausted_before_first_image PASSED [ 64%]
tests/phase1/test_image_service.py::TestPerRequestTimeout::test_per_request_timeout_calculated_correctly PASSED [ 67%]
tests/phase1/test_image_service.py::TestPerRequestTimeout::test_timeout_respects_remaining_budget PASSED [ 71%]
tests/phase1/test_image_service.py::TestTotalTimeoutEnvVar::test_total_timeout_default_is_240 PASSED [ 75%]
tests/phase1/test_image_service.py::TestTotalTimeoutEnvVar::test_total_timeout_env_var_controls_deadline PASSED [ 78%]
tests/phase1/test_image_service.py::TestDeadlineEnforcedDuringRetry::test_backoff_capped_to_remaining_budget PASSED [ 82%]
tests/phase1/test_image_service.py::TestDeadlineEnforcedDuringRetry::test_budget_exhausted_during_retry_backoff PASSED [ 85%]
tests/phase1/test_image_service.py::TestDeadlineEnforcedDuringRetry::test_no_sdk_call_after_deadline PASSED [ 89%]
tests/phase1/test_image_service.py::TestRetryTimeoutRecalculation::test_no_sdk_call_when_deadline_passed_on_retry PASSED [ 92%]
tests/phase1/test_image_service.py::TestRetryTimeoutRecalculation::test_retry_timeout_recalculated PASSED [ 96%]
tests/phase1/test_image_service.py::TestRetryTimeoutRecalculation::test_timeout_during_final_retry PASSED [100%]

============================= 28 passed in 0.25s ==============================

```

Exit code: 0

## Command 4 — tests/phase1/test_pipeline_integration.py (Phase 1, against the live builder on 127.0.0.1:8765)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packag
es\pytest_asyncio\plugin.py:299: PytestDeprecationWarning: The configuration 
option "asyncio_default_fixture_loop_scope" is unset.
At J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\p
hase1-gemini\docs\phase1\_run_r8_suites.ps1:19 char:12
+   $text = (& py @($x.c) *>&1 | Out-String)
+            ~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset. 
   :String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" 
caching scope. Future versions of pytest-asyncio will default the loop scope 
for asynchronous fixtures to "function" scope. Set the default fixture loop 
scope explicitly in order to avoid unexpected behavior in the future. Valid 
fixture loop scopes are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 10 items

tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_manual_empty_images_list_returns_400 PASSED [ 10%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_manual_invalid_base64_returns_400 PASSED [ 20%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_manual_valid_png_metadata_file_present PASSED [ 30%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_manual_valid_png_produces_illustration_images PASSED [ 40%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_metadata_json_schema PASSED [ 50%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_no_provider_existing_files_still_present PASSED [ 60%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_no_provider_no_key_no_error PASSED [ 70%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_no_provider_no_mode_or_none_mode PASSED [ 80%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_provider_none_existing_files_present PASSED [ 90%]
tests/phase1/test_pipeline_integration.py::TestPipelineIntegration::test_provider_none_no_metadata_file PASSED [100%]

============================= 10 passed in 21.29s =============================

```

Exit code: 0

## Command 5 — tests/phase1/test_regression_phase1.py (Phase 1, against the live builder on 127.0.0.1:8765)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packag
es\pytest_asyncio\plugin.py:299: PytestDeprecationWarning: The configuration 
option "asyncio_default_fixture_loop_scope" is unset.
At J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\p
hase1-gemini\docs\phase1\_run_r8_suites.ps1:19 char:12
+   $text = (& py @($x.c) *>&1 | Out-String)
+            ~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset. 
   :String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" 
caching scope. Future versions of pytest-asyncio will default the loop scope 
for asynchronous fixtures to "function" scope. Set the default fixture loop 
scope explicitly in order to avoid unexpected behavior in the future. Valid 
fixture loop scopes are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 12 items

tests/phase1/test_regression_phase1.py::TestHealthContractRegression::test_health_response_output_field_present PASSED [  8%]
tests/phase1/test_regression_phase1.py::TestHealthContractRegression::test_health_response_service_field PASSED [ 16%]
tests/phase1/test_regression_phase1.py::TestHealthContractRegression::test_health_response_status_ok PASSED [ 25%]
tests/phase1/test_regression_phase1.py::TestHealthContractRegression::test_health_returns_200 PASSED [ 33%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_build_manifest_present_in_output_folder PASSED [ 41%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_execution_id_in_response PASSED [ 50%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_rendering_mode_present_and_valid PASSED [ 58%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_source_artifacts_in_files PASSED [ 66%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_status_starts_with_completed PASSED [ 75%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_two_rapid_builds_produce_different_folders PASSED [ 83%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_valid_payload_all_existing_fields_present PASSED [ 91%]
tests/phase1/test_regression_phase1.py::TestBuildContractRegression::test_valid_payload_returns_200 PASSED [100%]

============================= 12 passed in 26.44s =============================

```

Exit code: 0

## Command 6 — test_outputs.py (Phase 0 artifact suite; run with `PUPPETEER_EXECUTABLE_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe`)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packages\pytest_asyncio\plugin.py:299: 
PytestDeprecationWarning: The configuration option "asyncio_default_fixture_loop_scope" is unset.
At line:1 char:98
+ ... e.exe'; $text = (& py -3.11 -m pytest test_outputs.py -v *>&1 | Out-S ...
+                      ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset.:String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" caching scope. Future versions of 
pytest-asyncio will default the loop scope for asynchronous fixtures to "function" scope. Set the default 
fixture loop scope explicitly in order to avoid unexpected behavior in the future. Valid fixture loop scopes 
are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
hypothesis profile 'default'
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 22 items

test_outputs.py::TestBuildArtifactsAndManifest::test_build_manifest_fields PASSED [  4%]
test_outputs.py::TestBuildArtifactsAndManifest::test_html_artifact PASSED [  9%]
test_outputs.py::TestBuildArtifactsAndManifest::test_json_artifact_is_valid_json PASSED [ 13%]
test_outputs.py::TestBuildArtifactsAndManifest::test_manifest_listed_in_response_files PASSED [ 18%]
test_outputs.py::TestBuildArtifactsAndManifest::test_mermaid_source_artifact PASSED [ 22%]
test_outputs.py::TestBuildArtifactsAndManifest::test_output_folder_name_has_hex_suffix PASSED [ 27%]
test_outputs.py::TestBuildArtifactsAndManifest::test_pdf_artifact_header_when_present SKIPPED [ 31%]
test_outputs.py::TestBuildArtifactsAndManifest::test_png_artifact_magic_when_present SKIPPED [ 36%]
test_outputs.py::TestBuildArtifactsAndManifest::test_rendered_artifacts_match_rendering_mode PASSED [ 40%]
test_outputs.py::TestBuildArtifactsAndManifest::test_source_artifacts_exist_nonempty PASSED [ 45%]
test_outputs.py::TestBuildArtifactsAndManifest::test_svg_artifact_valid_when_present PASSED [ 50%]
test_outputs.py::TestOutputFiles::test_all_eight_files_exist SKIPPED     [ 54%]
test_outputs.py::TestOutputFiles::test_all_files_nonempty PASSED         [ 59%]
test_outputs.py::TestOutputFiles::test_json_valid PASSED                 [ 63%]
test_outputs.py::TestOutputFiles::test_mermaid_valid PASSED              [ 68%]
test_outputs.py::TestOutputFiles::test_missing_asset_warning PASSED      [ 72%]
test_outputs.py::TestOutputFiles::test_pdf_valid SKIPPED (infographi...) [ 77%]
test_outputs.py::TestOutputFiles::test_png_dimensions SKIPPED (infog...) [ 81%]
test_outputs.py::TestOutputFiles::test_rendering_failure_structured_error PASSED [ 86%]
test_outputs.py::TestOutputFiles::test_svg_valid PASSED                  [ 90%]
test_outputs.py::TestForcedDegradedModes::test_partial_playwright_output_reports_only_the_missing_artifact PASSED [ 95%]
test_outputs.py::TestForcedDegradedModes::test_source_only_contract_when_no_render_tools_resolve PASSED [100%]

======================== 17 passed, 5 skipped in 5.30s ========================

```

Exit code: 0

## Command 7 — test_regression.py (Phase 0 regression suite)

```
py.exe : C:\Users\admin\AppData\Local\Programs\Python\Python311\Lib\site-packages\pytest_asyncio\plugin.py:299: 
PytestDeprecationWarning: The configuration option "asyncio_default_fixture_loop_scope" is unset.
At J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini\docs\phase1\_run_r8_
suites.ps1:19 char:12
+   $text = (& py @($x.c) *>&1 | Out-String)
+            ~~~~~~~~~~~~~~~~~
    + CategoryInfo          : NotSpecified: (C:\Users\admin\...cope" is unset.:String) [], RemoteException
    + FullyQualifiedErrorId : NativeCommandError
 
The event loop scope for asynchronous fixtures will default to the "fixture" caching scope. Future versions of 
pytest-asyncio will default the loop scope for asynchronous fixtures to "function" scope. Set the default 
fixture loop scope explicitly in order to avoid unexpected behavior in the future. Valid fixture loop scopes 
are: "function", "class", "module", "package", "session"

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\admin\AppData\Local\Programs\Python\Python311\python.exe
cachedir: .pytest_cache
hypothesis profile 'default'
metadata: {'Python': '3.11.9', 'Platform': 'Windows-10-10.0.26300-SP0', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.6.0'}, 'Plugins': {'anyio': '4.16.0', 'hypothesis': '6.173.2', 'asyncio': '1.4.0', 'cov': '5.0.0', 'json-report': '1.5.0', 'metadata': '3.1.1'}, 'JAVA_HOME': 'C:\\Program Files\\Java\\jdk-17'}
rootdir: J:\Android\GenAI\ShabKaju\Visual-Learning-Automation-Studio-MVP\.worktrees\phase1-gemini
plugins: anyio-4.16.0, hypothesis-6.173.2, asyncio-1.4.0, cov-5.0.0, json-report-1.5.0, metadata-3.1.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collecting ... collected 33 items

test_regression.py::TestHealthEndpoint::test_health_response_fields PASSED [  3%]
test_regression.py::TestHealthEndpoint::test_health_returns_200 PASSED   [  6%]
test_regression.py::TestBuildEndpoint::test_build_manifest_exists_after_build PASSED [  9%]
test_regression.py::TestBuildEndpoint::test_degraded_or_source_only_has_completed_with_warnings_status PASSED [ 12%]
test_regression.py::TestBuildEndpoint::test_empty_content_title_returns_400 PASSED [ 15%]
test_regression.py::TestBuildEndpoint::test_empty_topic_returns_400 PASSED [ 18%]
test_regression.py::TestBuildEndpoint::test_execution_id_in_response PASSED [ 21%]
test_regression.py::TestBuildEndpoint::test_key_concepts_as_string_returns_400 PASSED [ 24%]
test_regression.py::TestBuildEndpoint::test_missing_content_object_returns_400 PASSED [ 27%]
test_regression.py::TestBuildEndpoint::test_missing_topic_returns_400 PASSED [ 30%]
test_regression.py::TestBuildEndpoint::test_output_folder_exists_after_build PASSED [ 33%]
test_regression.py::TestBuildEndpoint::test_output_folder_name_pattern PASSED [ 36%]
test_regression.py::TestBuildEndpoint::test_rendering_mode_present_in_response PASSED [ 39%]
test_regression.py::TestBuildEndpoint::test_two_rapid_builds_produce_different_folders PASSED [ 42%]
test_regression.py::TestBuildEndpoint::test_valid_minimal_payload_returns_200 PASSED [ 45%]
test_regression.py::TestBuildEndpoint::test_valid_payload_response_has_required_keys PASSED [ 48%]
test_regression.py::TestBuildEndpoint::test_valid_payload_status_starts_with_completed PASSED [ 51%]
test_regression.py::TestBuildEndpoint::test_validation_error_has_details_field PASSED [ 54%]
test_regression.py::TestBuildEndpoint::test_whitespace_content_title_returns_400 PASSED [ 57%]
test_regression.py::TestBuildEndpoint::test_whitespace_topic_returns_400 PASSED [ 60%]
test_regression.py::TestBuildWithoutServer::test_validate_empty_title PASSED [ 63%]
test_regression.py::TestBuildWithoutServer::test_validate_key_concepts_string PASSED [ 66%]
test_regression.py::TestBuildWithoutServer::test_validate_missing_topic PASSED [ 69%]
test_regression.py::TestBuildWithoutServer::test_validate_too_many_key_concepts PASSED [ 72%]
test_regression.py::TestBuildWithoutServer::test_validate_topic_too_long PASSED [ 75%]
test_regression.py::TestBuildWithoutServer::test_validate_valid_payload_no_errors PASSED [ 78%]
test_regression.py::TestBuildWithoutServer::test_validate_whitespace_nested_member_rejected PASSED [ 81%]
test_regression.py::TestBuildWithoutServer::test_validate_whitespace_title_rejected PASSED [ 84%]
test_regression.py::TestBuildWithoutServer::test_validate_whitespace_topic_rejected PASSED [ 87%]
test_regression.py::TestReviewEndpoints::test_review_analyze_requires_phase_and_execution_ids PASSED [ 90%]
test_regression.py::TestReviewEndpoints::test_review_analyze_returns_decision_json PASSED [ 93%]
test_regression.py::TestReviewEndpoints::test_review_collect_requires_phase_and_execution_ids PASSED [ 96%]
test_regression.py::TestReviewEndpoints::test_review_collect_returns_manifest_json PASSED [100%]

============================= 33 passed in 34.09s =============================

```

Exit code: 0

## Command 8 — automation/tests/test_full_cycle.py (Phase 0 automation cycle)

```

=== Step 1: phase_complete ready_for_review ===
PASS: phase_complete exits 0
PASS: phase_complete prints execution_id
PASS: execution_id extracted from phase_complete output

=== Step 2: Inject fixture artifacts ===
PASS: Fixture review_result.json injected

=== Step 3: review_engine (CHANGES_REQUIRED fixture) ===
PASS: review_engine exits 0
PASS: decision.json written
PASS: Decision is CHANGES_REQUIRED (got CHANGES_REQUIRED)
PASS: Correction task file written
PASS: blocker_count >= 1 (got 1)

=== Step 4: phase_complete corrections_complete ===
PASS: phase_complete corrections_complete exits 0

=== Step 5: revalidation round 2 ===
PASS: review_engine round 2 exits 0
PASS: round 2 decision.json written
PASS: Round 2 decision is APPROVED (got APPROVED)

=== Step 6: Verify review history ===
PASS: review_history.json exists
PASS: Review history has 2 rounds (got 2)
PASS: Round 1 decision is CHANGES_REQUIRED
PASS: Round 2 (final) decision is APPROVED
PASS: test-phase-01_approved.json written after APPROVED decision

==================================================
Results: 18 PASS, 0 FAIL
CYCLE TEST: ALL PASSED

```

Exit code: 0

## Live Gemini Smoke Test

Command: `py -3.11 tests/phase1/smoke_test_gemini_live.py`

```
SKIP: GEMINI_API_KEY is not set in the environment.
      Set GEMINI_API_KEY to run the live smoke test.
```

Exit code: 0.

Live verification status: **PENDING** — `GEMINI_API_KEY` was not present in the environment or in the main checkout `.env`, so the live API path was not exercised (KI-R8-1). The skip path was executed and exits 0 with a clear message; the key value is never printed. Model, SDK version, result, dimensions, and file size for a live run will be recorded here once a billing-enabled key is available. **Production readiness is not claimed while live verification is pending.**
