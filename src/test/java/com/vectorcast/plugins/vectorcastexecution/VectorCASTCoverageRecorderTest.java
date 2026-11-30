package com.vectorcast.plugins.vectorcastexecution;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import edu.hm.hafner.coverage.Metric;
import hudson.FilePath;
import hudson.Launcher;
import hudson.model.AbstractBuild;
import hudson.model.BuildListener;
import hudson.model.FreeStyleBuild;
import hudson.model.FreeStyleProject;
import hudson.model.Result;
import hudson.tasks.Builder;
import io.jenkins.plugins.coverage.metrics.model.Baseline;
import io.jenkins.plugins.coverage.metrics.steps.CoverageBuildAction;
import io.jenkins.plugins.coverage.metrics.steps.CoverageQualityGate;
import io.jenkins.plugins.coverage.metrics.steps.CoverageRecorder;
import io.jenkins.plugins.coverage.metrics.steps.CoverageTool;
import io.jenkins.plugins.coverage.metrics.steps.CoverageTool.Parser;
import io.jenkins.plugins.forensics.reference.SimpleReferenceRecorder;
import io.jenkins.plugins.util.QualityGate.QualityGateCriticality;
import io.jenkins.plugins.util.QualityGateStatus;
import java.io.File;
import java.io.IOException;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.jvnet.hudson.test.JenkinsRule;
import org.jvnet.hudson.test.junit.jupiter.WithJenkins;

/** Verifies VectorCAST Cobertura parsing and Jenkins Coverage history behavior. */
@WithJenkins
class VectorCASTCoverageRecorderTest {
    @Test
    void recordsCoberturaAndAppliesCoverageHistoryGates(JenkinsRule rule) throws Exception {
        CoverageTool tool = new CoverageTool();
        FreeStyleProject noReportProject = rule.createFreeStyleProject("no_coverage_report");
        tool.setParser(Parser.VECTORCAST);
        tool.setPattern("xml_data/cobertura/coverage_results*.xml");
        CoverageRecorder noReportRecorder = new CoverageRecorder();
        noReportRecorder.setTools(List.of(tool));
        noReportProject.getPublishersList().add(noReportRecorder);

        FreeStyleBuild noReportBuild = rule.buildAndAssertSuccess(noReportProject);

        File coverageDirectory = new File(noReportBuild.getWorkspace().getRemote(),
                "xml_data/cobertura");
        assertFalse(coverageDirectory.exists(), "This build has no Cobertura report to publish");

        FreeStyleProject project = rule.createFreeStyleProject("cobertura_report");
        project.getBuildersList().add(new CoberturaReportWriter());
        tool.setParser(Parser.VECTORCAST);
        tool.setPattern("xml_data/cobertura/coverage_results*.xml");
        CoverageRecorder recorder = new CoverageRecorder();
        recorder.setTools(List.of(tool));
        CoverageQualityGate lineNote = new CoverageQualityGate(Metric.LINE);
        lineNote.setBaseline(Baseline.PROJECT_DELTA);
        lineNote.setThreshold(-0.001);
        lineNote.setCriticality(QualityGateCriticality.NOTE);
        CoverageQualityGate branchFailure = new CoverageQualityGate(Metric.BRANCH);
        branchFailure.setBaseline(Baseline.PROJECT_DELTA);
        branchFailure.setThreshold(-0.001);
        branchFailure.setCriticality(QualityGateCriticality.FAILURE);
        recorder.setQualityGates(List.of(lineNote));
        // Coverage deltas are inactive unless a reference build is recorded.
        project.getPublishersList().add(new SimpleReferenceRecorder());
        project.getPublishersList().add(recorder);

        FreeStyleBuild build = rule.buildAndAssertSuccess(project);

        CoverageBuildAction action = build.getAction(CoverageBuildAction.class);
        assertNotNull(action, "The Coverage Plugin should attach the parsed report to the build");
        assertTrue(action.hasValue(Baseline.PROJECT, Metric.LINE));
        assertEquals(
                50.0,
                action.getValueForMetric(Baseline.PROJECT, Metric.LINE)
                        .orElseThrow()
                        .asDouble());
        assertTrue(action.hasValue(Baseline.PROJECT, Metric.METHOD));
        assertTrue(action.hasValue(Baseline.PROJECT, Metric.MCDC_PAIR));
        assertTrue(action.hasValue(Baseline.PROJECT, Metric.FUNCTION_CALL));
        assertEquals(
                50.0,
                action.getValueForMetric(Baseline.PROJECT, Metric.MCDC_PAIR)
                        .orElseThrow()
                        .asDouble());
        assertEquals(
                50.0,
                action.getValueForMetric(Baseline.PROJECT, Metric.METHOD)
                        .orElseThrow()
                        .asDouble());
        assertEquals(
                75.0,
                action.getValueForMetric(Baseline.PROJECT, Metric.FUNCTION_CALL)
                        .orElseThrow()
                        .asDouble());

        // QualityGateStatus.NOTE is a Jenkins UNSTABLE result while keeping the
        // gate non-failing; its detail remains visible on the coverage action.
        FreeStyleBuild lineDecrease = rule.buildAndAssertStatus(Result.UNSTABLE, project);
        CoverageBuildAction lineDecreaseAction = lineDecrease.getAction(CoverageBuildAction.class);
        assertNotNull(lineDecreaseAction);
        assertEquals(QualityGateStatus.NOTE,
                lineDecreaseAction.getQualityGateResult().getOverallStatus());

        recorder.setQualityGates(List.of(lineNote, branchFailure));
        FreeStyleBuild branchDecrease = rule.buildAndAssertStatus(Result.FAILURE, project);
        CoverageBuildAction branchDecreaseAction = branchDecrease.getAction(CoverageBuildAction.class);
        assertNotNull(branchDecreaseAction);
        assertEquals(QualityGateStatus.FAILED,
                branchDecreaseAction.getQualityGateResult().getOverallStatus());
    }

    private static final class CoberturaReportWriter extends Builder {
        @Override
        public boolean perform(
                final AbstractBuild<?, ?> build,
                final Launcher launcher,
                final BuildListener listener)
                throws InterruptedException, IOException {
            FilePath directory = build.getWorkspace().child("xml_data/cobertura");
            directory.mkdirs();
            directory.child("coverage_results_fixture.xml")
                    .write(coverageReport(build.getNumber()), "UTF-8");
            return true;
        }

        private static String coverageReport(final int buildNumber) {
            int coveredLines = buildNumber == 1 ? 5 : buildNumber == 2 ? 4 : 3;
            String branchCoverage = buildNumber < 3 ? "100% (2/2)" : "50% (1/2)";
            double lineRate = coveredLines / 10.0;
            double branchRate = buildNumber < 3 ? 1.0 : 0.5;
            StringBuilder lines = new StringBuilder();
            for (int number = 1; number <= 10; number++) {
                int hits = number <= coveredLines ? 1 : 0;
                if (number == 1) {
                    lines.append("<line number=\"1\" hits=\"")
                            .append(hits)
                            .append("\" branch=\"true\" condition-coverage=\"")
                            .append(branchCoverage)
                            .append("\" mcdcpair-coverage=\"50% (1/2)\" functioncall-coverage=\"75% (3/4)\"")
                            .append("><conditions><condition number=\"0\" type=\"jump\" coverage=\"")
                            .append(branchCoverage.substring(0, branchCoverage.indexOf(' ')))
                            .append("\"/></conditions></line>");
                } else {
                    lines.append("<line number=\"")
                            .append(number)
                            .append("\" hits=\"")
                            .append(hits)
                            .append("\" branch=\"false\"/>");
                }
            }
            return """
                    <?xml version="1.0" encoding="UTF-8"?>
                    <coverage line-rate="%s" branch-rate="%s" statement-rate="%s" mcdcpair-coverage-rate="0.5" function-coverage-rate="0.5" functioncall-coverage-rate="0.75" version="VectorCAST 26" timestamp="2026-11-09 00:00:00">
                      <sources><source>./</source></sources>
                      <packages><package name="fixture" line-rate="%s" branch-rate="%s" complexity="1" mcdcpair-coverage="50%% (1/2)" function-coverage="50%% (1/2)" functioncall-coverage="75%% (3/4)">
                        <classes><class name="fixture.c" filename="fixture.c" line-rate="%s" branch-rate="%s" complexity="1" mcdcpair-coverage="50%% (1/2)" function-coverage="50%% (1/2)" functioncall-coverage="75%% (3/4)">
                          <methods><method name="example" signature="()" line-rate="%s" branch-rate="%s" complexity="1" mcdcpair-coverage="50%% (1/2)" function-coverage="50%% (1/2)" functioncall-coverage="75%% (3/4)"/></methods>
                          <lines>%s</lines>
                        </class></classes>
                      </package></packages>
                    </coverage>
                    """.formatted(lineRate, branchRate, lineRate, lineRate, branchRate,
                    lineRate, branchRate, lineRate, branchRate, lines);
        }
    }
}
