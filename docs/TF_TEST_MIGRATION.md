# Jenkins plugin test migration

The plugin repository now owns the replacement tests for the listed
`campaign_jenkins_plugin` cases. The VectorCAST Test Framework is not part of
the plugin test or verification workflow. No TF cases should be run to validate
this repository.

The source inventory contains 50 cases. The plugin test suite divides them by
what they exercise:

- Jenkins job forms, generated scripts, Pipeline behavior, and packaged Python
  logic run as regular tests from `src/test/java` and `src/test/python`.
- Real Manage/DataAPI/build-execute behavior runs as opt-in integration tests
  from `src/test/python/integration` on a configured VectorCAST machine.
- The integration tier uses the selected `VECTORCAST_DIR`; run it once for
  each supported VectorCAST release that needs coverage. It must not invoke the
  Test Framework.

## Migrated cases

| Original TF cases | Plugin tests | What is checked |
|---|---|---|
| `test_pipeline_use_external_imported_results`, `test_pipeline_use_local_imported_results`, `test_single_use_external_imported_results`, `test_single_use_local_imported_results` | `NewPipelineTest` and `NewSingleJobTest` imported-results cases; `test_vcast_exec_imported_results.py` | Both job forms retain the selected local/external result source; the script loads imported results before incremental build-execute. |
| `test_pipeline_job_ci_license_option`, `test_single_job_ci_license_env_var` | `NewPipelineTest.testOptions`, `NewSingleJobTest.testTrueOptions` | CI-license form state and generated command/environment values. |
| PC-Lint Plus Pipeline and single-job tests | `NewPipelineTest.testAdditionalTools`, `NewSingleJobTest.testAdditionalTools`; `test_pclp_gitlab_report.py` | Commands, result archive patterns, and GitLab Code Quality serialization. |
| Squore Pipeline and single-job tests | `NewPipelineTest.testAdditionalTools`, `NewSingleJobTest.testAdditionalTools` | Command and result archive configuration for both job types. |
| Strict-import Pipeline default/off and single-job default/off | `NewPipelineTest.testOptions`; `NewSingleJobTest.testDefaultOptions`, `testFalseOptions`, `testTrueOptions` | Defaults and generated strict-import switches for both job types. |
| Pipeline archive extraction | `test_archive_extract_reports.py`; `PipelineScriptRendererTest.generatedPipelineArchivesReportsBeforeParallelEnvironmentWork` | Archive/restore helper behavior and Pipeline ordering before environment discovery/build work. |
| `test_cbt`, `test_cbt_tup`, `test_migrated_unit_cbt`; legacy CBT coverage | `integration/test_dataapi_cbt.py`, `integration/test_dataapi_cover_cbt.py` | Real incremental build, changed source/test inputs, coverage deltas, and Manage incremental rebuild report. Run against the agreed 2023 SP7 and 2025 SP8 installations by selecting each `VECTORCAST_DIR`. |
| Coverage history branch failure and statement note | `PipelineCoveragePublicationTest`; `PipelineScriptRendererTest.generatedPipelineUsesJenkinsCoverageHistoryGates`; `VectorCASTCoverageRecorderTest` | Jenkins Coverage Plugin parsing and quality gates: branch decrease fails; line decrease is a note. |
| Function-call coverage and function/function-call coverage | `VectorCASTCoverageRecorderTest`; `test_cobertura_lis_mcdc.py`; `test_cobertura_empty_report.py` | Extended Cobertura function, function-call, branch, and MC/DC values and their publication in Jenkins. |
| Compile-error build failure | `VectorCASTGroovyBridgeTest.pipelineFailureLogProducesAFailurePlan`; `PipelineScriptRendererTest.failedEnvironmentBuildIsClassifiedAsAPipelineFailure` | Build log failure detection and Pipeline failure propagation. |
| Enabled-environment filtering | `test_generate_junit_filtering.py`; `test_getjobs.py` | Disabled environments are excluded from job discovery and JUnit reporting. |
| Migrated Cover CBT and SCM | `integration/test_dataapi_cover_cbt.py`; `NewPipelineTest`; `NewSingleJobScmTest`; `PipelinePostScmCheckoutTest` | Real Cover/DataAPI incremental behavior plus plugin SCM configuration, checkout, and post-checkout command ordering. |
| Maximum parallel jobs | `PipelineMaxParallelTest`; `test_getjobs.py` | Bounded Pipeline batches and environment job selection. |
| Post-SCM commands, single checkout, SCM, SCM 2024, shared artifact directory with CBT, single checkout with CBT | `PipelinePostScmCheckoutTest`; `NewPipelineTest`; `NewSingleJobScmTest`; `PipelineScriptRendererTest` | SCM checkout, checkout ordering, commands, shared build workspace, and single-checkout settings. Select the VectorCAST release under test when exercising runtime compatibility. |
| GitLab Pipeline and single-job tests | `test_vcast_exec_gitlab_index.py`; `NewPipelineTest`; `NewSingleJobTest`; `test_runtime_scripts.py` | GitLab/Jenkins detection precedence, index-generation handoff, job configuration, and workspace-root index output. |
| Jenkins Coverage Pipeline and single-job tests | `PipelineCoveragePublicationTest`; `VectorCASTCoverageRecorderTest` | Pipeline `recordCoverage` parsing and Freestyle coverage recorder behavior. |
| RGW multi-environment parallel operation | `test_patch_rgw_directory.py`; `test_parallel_full_reports.py` | RGW path rewriting and report-worker dispatch using controlled fake workers. |
| `test_cba_cvg`, `test_coded_test`, `test_variant_logic`, `test_set_project_dir_env_var` | `test_cobertura_empty_report.py`; `test_report_xml.py`; `test_vcast_exec_environment.py` | CBA/CVG report shape, test-case filtering, variant behavior, and Manage project environment setup. |
| `test_disabled_level_omit_from_jobs`, `test_get_job_type_cover`, `test_get_job_type_unit` | `test_getjobs.py` | Unit/Cover classification and omission of disabled environments with DataAPI-shaped fixtures. |
| `test_sonarqube` | `test_sonarqube_reports.py` | Version-gated SonarQube invocation and generated test-result XML. |
| Single-job default | `NewSingleJobTest`; `VectorCASTPostBuildPublisherTest` | Freestyle defaults, generated commands, artifact archiving, and post-build summary. |

`test_no_reporting` is retired: the corresponding plugin option was removed.
Its old behavior is covered by the no-coverage/missing-report cases in
`VectorCASTCoverageRecorderTest` and `test_cobertura_empty_report.py`; there is
no legacy option toggle to preserve.

## Running plugin tests

Run all Java tests with Maven and the complete plugin Python suite with
VectorCAST `vpython` (not the Test Framework runner):

```cmd
mvn -B -ntp test
D:\dev\VCAST\2026sp4\vpython.exe -m unittest discover -s src\test\python -p "test_*.py" -v
```

The plugin Python suite ran 88 tests under VectorCAST `vpython`: 75 passed and
13 opt-in DataAPI/Manage integration cases skipped because their enablement
variables were unset. GitHub Actions runs the portable Python subset and
records script coverage; it cannot import VectorCAST's proprietary DataAPI.
Maven runs JenkinsRule and Java unit tests. None of these commands runs the
Test Framework.

## Opt-in VectorCAST integration tests

These exercise real DataAPI/Manage behavior and require a licensed VectorCAST
installation and compatible compiler. They create disposable projects under
`target` in the plugin checkout. Run them from a Windows command prompt using
the VectorCAST `vpython`; include the install's `mingw\bin` in `PATH`.

```cmd
run_dataapi_integration.bat 2026sp4
```

The Cobertura integration command creates version-matched branch-only, MC/DC,
and mixed-coverage projects automatically, then supplies their paths to the
tests. No test is skipped for missing project-path variables.

To check a compatibility release (for example, the agreed 2023 SP7 and 2025
SP8 baselines), repeat the applicable integration command with that release's
`VECTORCAST_DIR`. The tests remain plugin-owned and do not call `run.py` or
`build_setup`.

## Coverage boundaries

The regular plugin tests verify the plugin contract with JenkinsRule, local
Git repositories, Cobertura fixtures, mocked DataAPI objects, or fake worker
processes. The opt-in integration tests verify actual DataAPI and Manage
behavior. A fixture-based pass is not evidence that a real VectorCAST build
passed; report the two tiers separately.
