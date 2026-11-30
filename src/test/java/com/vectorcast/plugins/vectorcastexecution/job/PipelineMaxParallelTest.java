package com.vectorcast.plugins.vectorcastexecution.job;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition;
import org.jenkinsci.plugins.workflow.job.WorkflowJob;
import org.jvnet.hudson.test.JenkinsRule;
import org.jvnet.hudson.test.junit.jupiter.WithJenkins;
import org.junit.jupiter.api.Test;

/** Executes the generated Pipeline's max-parallel batching loop with fake jobs. */
class PipelineMaxParallelTest {
    @Test
    @WithJenkins
    void limitsParallelBatchesAndRunsTheRemainder(JenkinsRule rule) throws Exception {
        String batchingLoop = readMaxParallelLoop();
        String pipeline = """
                node {
                    def VC = [maxParallel: 2]
                    def jobs = [:]
                    (1..5).each { index -> jobs["env${index}"] = "job-${index}" }
                    def observedBatches = []
                    def runFakeParallel = { batch -> observedBatches.add(batch.size()) }
                    %s
                    writeFile file: 'batch_sizes.txt', text: observedBatches.join(',')
                }
                """.formatted(batchingLoop);
        WorkflowJob job = rule.createProject(WorkflowJob.class, "pipeline_max_parallel");
        job.setDefinition(new CpsFlowDefinition(pipeline, false));

        rule.buildAndAssertSuccess(job);

        Path workspace = Path.of(rule.jenkins.getWorkspaceFor(job).getRemote());
        assertEquals("2,2,1", Files.readString(workspace.resolve("batch_sizes.txt")).trim());
    }

    private String readMaxParallelLoop() throws IOException {
        String pipelineBody;
        try (var resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            if (resource == null) {
                throw new IOException("Missing packaged baseJenkinsfile.groovy");
            }
            pipelineBody = new String(resource.readAllBytes(), StandardCharsets.UTF_8);
        }

        int start = pipelineBody.indexOf("if (VC.maxParallel) {");
        assertTrue(start >= 0, "The generated Pipeline must contain its max-parallel batching block");
        int openingBrace = pipelineBody.indexOf('{', start);
        int depth = 0;
        for (int position = openingBrace; position < pipelineBody.length(); position++) {
            char current = pipelineBody.charAt(position);
            if (current == '{') {
                depth++;
            } else if (current == '}' && --depth == 0) {
                return pipelineBody.substring(start, position + 1)
                        .replace("parallel(runningJobs)", "runFakeParallel(runningJobs)");
            }
        }
        throw new IOException("Unclosed max-parallel batching block in baseJenkinsfile.groovy");
    }
}
