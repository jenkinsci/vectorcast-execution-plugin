package com.vectorcast.plugins.vectorcastexecution.job;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class PipelineScriptRendererTest {
    @Test
    void generatedJobsCreateIndexAfterReportsInWorkspaceRoot() throws Exception {
        for (String resourceName : new String[] {
            "/scripts/baselineSingleJobWindows.txt",
            "/scripts/baselineSingleJobLinux.txt",
            "/com/vectorcast/plugins/vectorcastexecution/default-scripts/VectorCASTMetrics.groovy"
        }) {
            try (InputStream resource = getClass().getResourceAsStream(resourceName)) {
                assertTrue(resource != null, resourceName + " must exist");
                String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
                assertTrue(body.contains("vcast_exec.py"), resourceName);
                assertTrue(body.contains("--aggregate --metrics --fullstatus --fixup-reports"), resourceName);
                if (resourceName.endsWith("VectorCASTMetrics.groovy")) {
                    assertTrue(body.contains("--noindex"), resourceName);
                    assertTrue(body.contains("VC.useCBT ? '--aggregate-rebuild' : ''"), resourceName);
                    assertTrue(body.contains("create_index_html.py"), resourceName);
                    assertTrue(body.contains("--output-dir"), resourceName);
                    assertTrue(
                            body.indexOf("create_index_html.py") > body.indexOf("parallel_full_reports.py"),
                            resourceName);
                } else {
                    assertFalse(body.contains("--noindex"), resourceName);
                }
            }
        }
    }

    @Test
    void generatedPipelineExecutesPerEnvironmentMetricsCommands() throws Exception {
        try (InputStream resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            assertTrue(resource != null, "Pipeline body resource must exist");
            String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
            assertTrue(body.contains("runCommands(ret.cmds)"));
        }
    }

    @Test
    void generatedPipelineArchivesReportsBeforeParallelEnvironmentWork() throws Exception {
        try (InputStream resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            assertTrue(resource != null, "Pipeline body resource must exist");
            String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
            int archive = body.indexOf("archive_extract_reports.py --archive");
            int getJobs = body.indexOf("getjobs.py ${VC.mpName} --type");
            int environmentWork = body.indexOf("System Test Build Execute Stage");
            assertTrue(archive >= 0, "Pipeline should archive reports before parallel environment work");
            assertTrue(getJobs > archive, "Environment discovery follows report archiving");
            assertTrue(environmentWork > getJobs, "Build-execute work follows environment discovery");
        }
    }

    @Test
    void generatedPipelineUsesJenkinsCoverageHistoryGates() throws Exception {
        try (InputStream resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            assertTrue(resource != null, "Pipeline body resource must exist");
            String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
            assertTrue(body.contains("if (VC.useCoverHist)"));
            assertTrue(body.contains("criticality: 'NOTE', metric: 'LINE', threshold: -0.001"));
            assertTrue(body.contains("criticality: 'FAILURE', metric: 'BRANCH', threshold: -0.001"));
            assertTrue(body.contains("baseline: 'PROJECT_DELTA'"));
            assertTrue(body.contains("parser: 'VECTORCAST', pattern: 'xml_data/cobertura/coverage_results*.xml'"));
            assertTrue(body.contains("No VectorCAST coverage metrics to publish"));
        }
    }

    @Test
    void generatedPipelineRunsPostScmCommandsAfterCheckout() throws Exception {
        try (InputStream resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            assertTrue(resource != null, "Pipeline body resource must exist");
            String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
            int checkout = body.indexOf("scmStep()", body.indexOf("def getRepo(VC)"));
            int postScm = body.indexOf("if (VC.postSCMSteps)", checkout);
            int runCommands = body.indexOf("runCommands(cmds)", postScm);
            assertTrue(checkout >= 0, "Repository checkout must run");
            assertTrue(postScm > checkout, "Post-SCM commands must follow checkout");
            assertTrue(runCommands > postScm, "Post-SCM commands must be executed");
            assertTrue(body.contains("VectorCASTExecution.getRunCommands(VC, VC.postSCMSteps)"));
        }
    }

    @Test
    void failedEnvironmentBuildIsClassifiedAsAPipelineFailure() throws Exception {
        try (InputStream resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            assertTrue(resource != null, "Pipeline body resource must exist");
            String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
            assertTrue(body.contains("\"Environment was not successfully built\""));
            assertTrue(body.contains("if (failureFlag) throw new Exception"));
        }
    }

    @Test
    void environmentBuildUsesConfiguredSharedArtifactWorkspace() throws Exception {
        try (InputStream resource = getClass()
                .getResourceAsStream(
                        "/com/vectorcast/plugins/vectorcastexecution/default-scripts/VectorCASTExecution.groovy")) {
            assertTrue(resource != null, "Execution bridge resource must exist");
            String body = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
            assertTrue(body.contains("${VC.sharedBldDir ?: ''} --level"));
        }
    }

    @Test
    void rendersNamedValuesWithGroovySafeStringLiterals() throws Exception {
        PipelineJobConfiguration configuration = new PipelineJobConfiguration(
                "project's.vcm",
                "source setup.sh\nexport MODE=$MODE",
                "run \"preamble\"",
                "cleanup",
                "git 'https://example.invalid'",
                "git submodule update && echo \"$HOME\"",
                "--workspace=C:/shared",
                "linux-agent",
                30,
                2,
                4,
                false,
                true,
                false,
                "0.81-SNAPSHOT",
                "lint",
                "lint.xml",
                "squore",
                true,
                true,
                false,
                true,
                false,
                true,
                "external.vcr");

        String header = PipelineScriptRenderer.render(configuration);

        assertTrue(header.contains("def VC_Manage_Project = 'project\\'s.vcm'"));
        assertTrue(header.contains("def VC_EnvSetup = \"source setup.sh\\n" + "export MODE=\\$MODE\""));
        assertTrue(header.contains("def VC_useCBT = \"\""));
        assertTrue(header.contains("def VC_useCILicense = \"--ci\""));
        assertTrue(header.contains("def VC_useCoverageHistory = true"));
        assertTrue(header.contains(
                "def VC_postScmStepsCmds = \"git submodule update && echo \\\"\\$HOME\\\"\""));
        assertTrue(header.contains("def scmStep () { git 'https://example.invalid' }"));
        assertFalse(header.contains("VC_useCoveragePlugin"));
        assertFalse(header.contains("{{"));
    }
}
