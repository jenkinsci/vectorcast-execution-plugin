package com.vectorcast.plugins.vectorcastexecution.job;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import edu.hm.hafner.coverage.Metric;
import hudson.model.Result;
import io.jenkins.plugins.coverage.metrics.model.Baseline;
import io.jenkins.plugins.coverage.metrics.steps.CoverageBuildAction;
import io.jenkins.plugins.util.QualityGateStatus;
import java.util.Optional;
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition;
import org.jenkinsci.plugins.workflow.job.WorkflowJob;
import org.jenkinsci.plugins.workflow.job.WorkflowRun;
import org.junit.jupiter.api.Test;
import org.jvnet.hudson.test.JenkinsRule;
import org.jvnet.hudson.test.junit.jupiter.WithJenkins;

/** Exercises the Jenkins Coverage Plugin Pipeline step with VectorCAST Cobertura. */
class PipelineCoveragePublicationTest {
    @Test
    @WithJenkins
    void publishesVectorCastCoberturaFromPipeline(JenkinsRule rule) throws Exception {
        String coverageXml = """
                <?xml version="1.0" encoding="UTF-8"?>
                <coverage line-rate="0.5" branch-rate="0.5" statement-rate="0.5"
                          mcdcpair-coverage-rate="0.0" function-coverage-rate="0.0"
                          version="VectorCAST 26" timestamp="2026-11-11 00:00:00">
                  <sources><source>./</source></sources>
                  <packages><package name="fixture" line-rate="0.5" branch-rate="0.5" complexity="1">
                    <classes><class name="fixture.c" filename="fixture.c" line-rate="0.5" branch-rate="0.5" complexity="1">
                      <methods/>
                      <lines>
                        <line number="1" hits="1" branch="true" condition-coverage="50% (1/2)">
                          <conditions><condition number="0" type="jump" coverage="50%"/></conditions>
                        </line>
                        <line number="2" hits="0" branch="false"/>
                      </lines>
                    </class></classes>
                  </package></packages>
                </coverage>
                """;
        String pipeline = """
                node {
                    writeFile file: 'xml_data/cobertura/coverage_results_fixture.xml', text: '''%s'''
                    recordCoverage tools: [[parser: 'VECTORCAST', pattern: 'xml_data/cobertura/coverage_results*.xml']]
                }
                """.formatted(coverageXml);

        WorkflowJob job = rule.createProject(WorkflowJob.class, "pipeline_cobertura_publication");
        job.setDefinition(new CpsFlowDefinition(pipeline, false));

        WorkflowRun build = rule.buildAndAssertSuccess(job);

        CoverageBuildAction action = build.getAction(CoverageBuildAction.class);
        assertNotNull(action, "The Pipeline Coverage Plugin step should attach a coverage action");
        assertTrue(action.hasValue(Baseline.PROJECT, Metric.LINE));
        assertEquals(50.0,
                action.getValueForMetric(Baseline.PROJECT, Metric.LINE).orElseThrow().asDouble());
    }

    @Test
    @WithJenkins
    void pipelineBranchDecreaseFailsAgainstTheDiscoveredReferenceBuild(JenkinsRule rule) throws Exception {
        String gates = """
                [
                    [baseline: 'PROJECT_DELTA', criticality: 'NOTE', metric: 'LINE', threshold: -0.001],
                    [baseline: 'PROJECT_DELTA', criticality: 'FAILURE', metric: 'BRANCH', threshold: -0.001]
                ]
                """;
        String pipeline = coverageHistoryPipeline(coverageXml(5, 2), coverageXml(4, 1), gates);
        WorkflowJob job = rule.createProject(WorkflowJob.class, "pipeline_coverage_history");
        job.setDefinition(new CpsFlowDefinition(pipeline, false));

        WorkflowRun baselineBuild = rule.buildAndAssertSuccess(job);
        assertNotNull(baselineBuild.getAction(CoverageBuildAction.class));

        WorkflowRun decreasedBuild = rule.buildAndAssertStatus(Result.FAILURE, job);
        CoverageBuildAction action = decreasedBuild.getAction(CoverageBuildAction.class);
        assertNotNull(action, "The failed Pipeline build should retain its coverage action");
        assertEquals(QualityGateStatus.FAILED, action.getQualityGateResult().getOverallStatus());
    }

    @Test
    @WithJenkins
    void pipelineStatementDecreaseIsReportedAsNote(JenkinsRule rule) throws Exception {
        String gates = "[[baseline: 'PROJECT_DELTA', criticality: 'NOTE', metric: 'LINE', threshold: -0.001]]";
        String pipeline = coverageHistoryPipeline(coverageXml(5, 2), coverageXml(4, 2), gates);
        WorkflowJob job = rule.createProject(WorkflowJob.class, "pipeline_statement_history_note");
        job.setDefinition(new CpsFlowDefinition(pipeline, false));

        rule.buildAndAssertSuccess(job);
        WorkflowRun decreasedBuild = rule.buildAndAssertSuccess(job);

        CoverageBuildAction action = decreasedBuild.getAction(CoverageBuildAction.class);
        assertNotNull(action, "The Pipeline build should retain its coverage action");
        assertEquals(40.0,
                action.getValueForMetric(Baseline.PROJECT, Metric.LINE).orElseThrow().asDouble());
        rule.assertLogContains("[Coverage] -> Some quality gates have been missed", decreasedBuild);
    }

    private static String coverageHistoryPipeline(
            final String referenceReport, final String currentReport, final String qualityGates) {
        return """
                node {
                    def report = currentBuild.number == 1 ? '''%s''' : '''%s'''
                    writeFile file: 'xml_data/cobertura/coverage_results_fixture.xml', text: report
                    discoverReferenceBuild()
                    recordCoverage qualityGates: %s, tools: [[parser: 'VECTORCAST', pattern: 'xml_data/cobertura/coverage_results*.xml']]
                }
                """.formatted(referenceReport, currentReport, qualityGates.strip());
    }

    private static String coverageXml(final int coveredLines, final int coveredBranches) {
        String branchCoverage = coveredBranches == 2 ? "100% (2/2)" : "50% (1/2)";
        String branchRate = coveredBranches == 2 ? "1.0" : "0.5";
        StringBuilder lines = new StringBuilder();
        for (int number = 1; number <= 10; number++) {
            int hits = number <= coveredLines ? 1 : 0;
            if (number == 1) {
                lines.append("<line number=\"1\" hits=\"")
                        .append(hits)
                        .append("\" branch=\"true\" condition-coverage=\"")
                        .append(branchCoverage)
                        .append("\"><conditions><condition number=\"0\" type=\"jump\" coverage=\"")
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
        double lineRate = coveredLines / 10.0;
        return """
                <?xml version="1.0" encoding="UTF-8"?>
                <coverage line-rate="%s" branch-rate="%s" statement-rate="%s" version="VectorCAST 26" timestamp="2026-11-11 00:00:00">
                  <sources><source>./</source></sources>
                  <packages><package name="fixture" line-rate="%s" branch-rate="%s" complexity="1">
                    <classes><class name="fixture.c" filename="fixture.c" line-rate="%s" branch-rate="%s" complexity="1">
                      <methods/><lines>%s</lines>
                    </class></classes>
                  </package></packages>
                </coverage>
                """.formatted(lineRate, branchRate, lineRate, lineRate, branchRate,
                lineRate, branchRate, lines);
    }
}
