package com.vectorcast.plugins.vectorcastexecution.job;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import hudson.model.Result;
import hudson.plugins.git.GitSCM;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition;
import org.jenkinsci.plugins.workflow.job.WorkflowJob;
import org.jenkinsci.plugins.workflow.job.WorkflowRun;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.jvnet.hudson.test.JenkinsRule;
import org.jvnet.hudson.test.junit.jupiter.WithJenkins;

/** Runs the packaged post-SCM helper against a local Git repository. */
class PipelinePostScmCheckoutTest {
    private static final String LOCAL_CHECKOUT_PROPERTY = "hudson.plugins.git.GitSCM.ALLOW_LOCAL_CHECKOUT";
    private static String previousLocalCheckout;
    private static boolean previousGitScmLocalCheckout;

    @TempDir
    Path temporary;

    @BeforeAll
    static void allowLocalGitRemotesForFixture() {
        previousLocalCheckout = System.getProperty(LOCAL_CHECKOUT_PROPERTY);
        previousGitScmLocalCheckout = GitSCM.ALLOW_LOCAL_CHECKOUT;
        System.setProperty(LOCAL_CHECKOUT_PROPERTY, "true");
        // GitSCM snapshots the system property at class load, which may happen in an
        // earlier JenkinsRule test. Set the live flag for this local-only fixture.
        GitSCM.ALLOW_LOCAL_CHECKOUT = true;
    }

    @AfterAll
    static void restoreLocalGitRemotePolicy() {
        if (previousLocalCheckout == null) {
            System.clearProperty(LOCAL_CHECKOUT_PROPERTY);
        } else {
            System.setProperty(LOCAL_CHECKOUT_PROPERTY, previousLocalCheckout);
        }
        GitSCM.ALLOW_LOCAL_CHECKOUT = previousGitScmLocalCheckout;
    }

    @Test
    @WithJenkins
    void checkoutRunsBeforePostScmCommand(JenkinsRule rule) throws Exception {
        Path repository = temporary.resolve("repository");
        Files.createDirectories(repository);
        Files.writeString(repository.resolve("tracked.txt"), "from local Git\n", StandardCharsets.UTF_8);
        git(repository, "init");
        git(repository, "config", "user.name", "Jenkins test");
        git(repository, "config", "user.email", "jenkins-test@example.invalid");
        git(repository, "add", "tracked.txt");
        git(repository, "commit", "-m", "initial fixture");
        git(repository, "branch", "-M", "main");

        String template = readBaseJenkinsfile();
        int helperStart = template.indexOf("def getRepo(VC) {");
        int helperEnd = template.indexOf("def readIfExists", helperStart);
        assertTrue(helperStart >= 0, "Packaged Pipeline helper must exist");
        assertTrue(helperEnd > helperStart, "Packaged Pipeline helper must end before readIfExists");
        String getRepo = template.substring(helperStart, helperEnd);

        String remote = repository.toUri().toASCIIString();
        String pipeline = """
                def VC = [usingSCM: true, postSCMSteps: 'echo post-scm > post_scm_marker.txt', setup: '', useCI: false]
                def VectorCASTExecution = [getRunCommands: { config, cmds -> cmds }]
                def scmStep() { git url: '%s', branch: 'main' }
                def runCommands(cmds) {
                    if (isUnix()) {
                        sh(script: cmds)
                    } else {
                        bat(script: cmds)
                    }
                }
                %s
                node {
                    getRepo(VC)
                    if (!fileExists('tracked.txt')) {
                        error('SCM checkout did not place the tracked file in the workspace')
                    }
                }
                """.formatted(remote, getRepo);

        WorkflowJob job = rule.createProject(WorkflowJob.class, "post_scm_checkout");
        job.setDefinition(new CpsFlowDefinition(pipeline, false));
        WorkflowRun build = rule.buildAndAssertSuccess(job);

        Path workspace = Path.of(rule.jenkins.getWorkspaceFor(job).getRemote());
        assertEquals("from local Git", Files.readString(workspace.resolve("tracked.txt")).trim());
        assertEquals("post-scm", Files.readString(workspace.resolve("post_scm_marker.txt")).trim());
        assertEquals(Result.SUCCESS, build.getResult());
    }

    private String readBaseJenkinsfile() throws IOException {
        try (var resource = getClass().getResourceAsStream("/scripts/baseJenkinsfile.groovy")) {
            if (resource == null) {
                throw new IOException("Missing packaged baseJenkinsfile.groovy");
            }
            return new String(resource.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    private static void git(final Path repository, final String... arguments) throws Exception {
        List<String> command = new ArrayList<>();
        command.add("git");
        command.add("-C");
        command.add(repository.toString());
        command.addAll(List.of(arguments));
        Process process = new ProcessBuilder(command).redirectErrorStream(true).start();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        int result = process.waitFor();
        if (result != 0) {
            throw new IOException("Git command failed (" + result + "): " + String.join(" ", command)
                    + System.lineSeparator() + output);
        }
    }
}
