package com.vectorcast.plugins.vectorcastexecution.job;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.cloudbees.hudson.plugins.folder.Folder;
import hudson.model.FreeStyleProject;
import hudson.model.FreeStyleBuild;
import hudson.model.Item;
import hudson.model.AbstractBuild;
import hudson.model.BuildListener;
import hudson.Launcher;
import hudson.plugins.git.GitSCM;
import hudson.security.Permission;
import hudson.tasks.Builder;
import hudson.FilePath;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import jenkins.model.Jenkins;
import org.htmlunit.html.HtmlForm;
import org.htmlunit.html.HtmlInput;
import org.htmlunit.html.HtmlPage;
import org.htmlunit.html.HtmlRadioButtonInput;
import org.htmlunit.html.HtmlSubmitInput;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.AfterAll;
import org.jvnet.hudson.test.JenkinsRule;
import org.jvnet.hudson.test.MockAuthorizationStrategy;
import org.jvnet.hudson.test.junit.jupiter.WithJenkins;

/** Exercises Jenkins' live SCM radio-list binding for a Freestyle job. */
@WithJenkins
class NewSingleJobScmTest {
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
        // GitSCM snapshots the system property when the plugin class loads. Other
        // JenkinsRule tests may load it before this fixture, so set the live flag too.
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
    void createsFreestyleJobWithGitScmFromTheRenderedForm(JenkinsRule rule) throws Exception {
        Path repository = temporary.resolve("repository");
        Files.createDirectories(repository);
        Files.writeString(repository.resolve("tracked.txt"), "from local Git\n", StandardCharsets.UTF_8);
        git(repository, "init");
        git(repository, "config", "user.name", "Jenkins test");
        git(repository, "config", "user.email", "jenkins-test@example.invalid");
        git(repository, "add", "tracked.txt");
        git(repository, "commit", "-m", "initial fixture");
        git(repository, "branch", "-M", "master");

        configureAuthorizedUser(rule);
        Folder folder = rule.jenkins.createProject(Folder.class, "scm-folder");
        var client = rule.createWebClient().login("devel");
        HtmlPage page = client.goTo("job/" + folder.getName() + "/VectorCAST/single-job/");
        HtmlForm form = page.getFormByName("create");

        input(form, "manageProjectName").setValueAttribute("project.vcm");
        selectGitRadio(form).setChecked(true);
        inputContaining(form, "url").setValueAttribute(repository.toUri().toASCIIString());

        HtmlPage result = form.getElementsByTagName("input").stream()
                .filter(HtmlSubmitInput.class::isInstance)
                .map(HtmlSubmitInput.class::cast)
                .findFirst()
                .orElseThrow()
                .click();

        assertTrue(
                folder.getItem("project_vcast_single") != null,
                () -> "submission URL=" + result.getUrl() + "; folder items="
                        + folder.getItems().stream().map(item -> item.getName()).toList() + "; response="
                        + result.asNormalizedText());
        FreeStyleProject project = assertInstanceOf(FreeStyleProject.class, folder.getItem("project_vcast_single"));
        GitSCM scm = assertInstanceOf(GitSCM.class, project.getScm());
        assertEquals(repository.toUri().toASCIIString(), scm.getUserRemoteConfigs().get(0).getUrl());
        assertFalse(scm.getBranches().isEmpty());

        // The generated VectorCAST builders need an installed VectorCAST toolchain.
        // Replace them with a tiny verifier so this test exercises the generated SCM
        // configuration and Jenkins' actual checkout without requiring VectorCAST.
        project.getBuildersList().clear();
        project.getBuildersList().add(new CheckoutVerifier());
        // Generated report publishers require reports from a VectorCAST build, which
        // this SCM-only test intentionally does not run.
        project.getPublishersList().clear();
        FreeStyleBuild build = rule.buildAndAssertSuccess(project);
        assertEquals("from local Git", build.getWorkspace().child("tracked.txt").readToString().trim());
    }

    private void configureAuthorizedUser(final JenkinsRule rule) {
        rule.jenkins.setSecurityRealm(rule.createDummySecurityRealm());
        MockAuthorizationStrategy strategy = new MockAuthorizationStrategy();
        strategy.grant(Jenkins.READ).everywhere().to("devel");
        for (Permission permission : Item.PERMISSIONS.getPermissions()) {
            strategy.grant(permission).everywhere().to("devel");
        }
        rule.jenkins.setAuthorizationStrategy(strategy);
    }

    private HtmlRadioButtonInput selectGitRadio(final HtmlForm form) {
        List<HtmlRadioButtonInput> radios = form.getInputsByName("scm").stream()
                .filter(HtmlRadioButtonInput.class::isInstance)
                .map(HtmlRadioButtonInput.class::cast)
                .toList();
        return radios.stream()
                .filter(radio ->
                        radio.getParentNode().asNormalizedText().toLowerCase().contains("git"))
                .findFirst()
                .orElseThrow(() -> new AssertionError("Git SCM radio was not rendered"));
    }

    private HtmlInput input(final HtmlForm form, final String name) {
        return form.getInputByName(name);
    }

    private HtmlInput inputContaining(final HtmlForm form, final String text) {
        return form.getElementsByTagName("input").stream()
                .filter(HtmlInput.class::isInstance)
                .map(HtmlInput.class::cast)
                .filter(input -> input.getNameAttribute().toLowerCase().contains(text.toLowerCase()))
                .findFirst()
                .orElseThrow(() -> new AssertionError("No input containing " + text));
    }

    private static void git(final Path repository, final String... arguments) throws Exception {
        java.util.ArrayList<String> command = new java.util.ArrayList<>();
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

    private static final class CheckoutVerifier extends Builder {
        @Override
        public boolean perform(
                final AbstractBuild<?, ?> build,
                final Launcher launcher,
                final BuildListener listener)
                throws InterruptedException, IOException {
            FilePath trackedFile = build.getWorkspace().child("tracked.txt");
            if (!trackedFile.exists()) {
                listener.error("The local Git checkout did not create tracked.txt");
                return false;
            }
            return true;
        }
    }
}
