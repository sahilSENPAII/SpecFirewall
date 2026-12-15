import React, { useEffect, useState } from "react";
import ForgeReconciler, {
  BarChart,
  DynamicTable,
  Heading,
  Inline,
  Label,
  LoadingButton,
  Lozenge,
  SectionMessage,
  Select,
  Spinner,
  Stack,
  Tab,
  TabList,
  TabPanel,
  Tabs,
  Text,
  TextArea,
  Textfield,
} from "@forge/react";
import { invoke } from "@forge/bridge";
import { age } from "../age.js";
import { groupByQuote } from "../findings.js";
import { examples } from "./examples.js";

const windows = [7, 30, 90].map((days) => ({ label: `Last ${days} days`, value: days }));
const lozenges = { PASS: "success", BLOCKED: "removed", NEEDS_REVIEW: "moved", OVERRIDDEN: "inprogress" };
const unreachable = { error: "the Control Tower resolver did not respond" };
const percent = (rate) => `${Math.round(rate * 100)}%`;
const milliseconds = (value) => (value === null ? "n/a" : `${Math.round(value)} ms`);

const Table = ({ head, rows, empty }) => (
  <DynamicTable
    head={{ cells: head.map((content) => ({ key: content, content })) }}
    rows={rows.map((cells, row) => ({
      key: String(row),
      cells: cells.map((content, cell) => ({ key: String(cell), content: typeof content === "number" ? String(content) : content })),
    }))}
    emptyView={empty}
  />
);

const Failure = ({ what, error }) => (
  <SectionMessage appearance="error">
    <Text>{`Could not load ${what}: ${error}.`}</Text>
  </SectionMessage>
);

function Summary({ summary }) {
  const blockRate = summary.total_runs ? summary.by_status.BLOCKED / summary.total_runs : 0;
  const stats = [
    ["Total runs", summary.total_runs],
    ["Block rate", percent(blockRate)],
    ["NEEDS_REVIEW rate", percent(summary.needs_review_rate)],
    ["TIER2_UNAVAILABLE rate", percent(summary.tier2_unavailable_rate)],
    ["Latency p50", milliseconds(summary.latency_p50_ms)],
    ["Latency p95", milliseconds(summary.latency_p95_ms)],
    ["Waivers", summary.waiver_count],
  ];
  return (
    <Stack space="space.300">
      <Inline space="space.400" shouldWrap>
        {stats.map(([label, value]) => (
          <Stack key={label} space="space.050">
            <Text size="small">{label}</Text>
            <Heading as="h3" size="medium">{String(value)}</Heading>
          </Stack>
        ))}
      </Inline>
      {summary.chain_valid ? (
        <Inline>
          <Lozenge appearance="success" isBold>Audit chain verified</Lozenge>
        </Inline>
      ) : (
        <SectionMessage appearance="error" title="Audit chain verification failed">
          <Text>The waiver audit log does not verify. Do not rely on waiver history until it is investigated.</Text>
        </SectionMessage>
      )}
      <BarChart
        title="Runs by status"
        data={Object.entries(summary.by_status).map(([status, runs]) => ({ status, runs }))}
        xAccessor="status"
        yAccessor="runs"
        height={260}
      />
      <Heading as="h3" size="small">Top violated ADRs</Heading>
      <Table
        head={["ADR", "Page ID", "Blocking findings"]}
        rows={summary.top_adr_pages.map((page) => [page.title ?? "Not compiled", page.adr_page_id, page.block_findings])}
        empty="No blocking findings in this window."
      />
      <Heading as="h3" size="small">Top rules</Heading>
      <Table
        head={["Rule", "ADR page", "Blocking findings"]}
        rows={summary.top_rules.map((rule) => [rule.rule_id, rule.adr_page_id, rule.block_findings])}
        empty="No blocking findings in this window."
      />
    </Stack>
  );
}

function Overview() {
  const [days, setDays] = useState(7);
  const [overview, setOverview] = useState(null);

  useEffect(() => {
    let current = true;
    setOverview(null);
    invoke("getOverview", { days }).then(
      (result) => current && setOverview(result),
      () => current && setOverview({ summary: unreachable, blocked: unreachable, recent: unreachable }),
    );
    return () => {
      current = false;
    };
  }, [days]);

  return (
    <Stack space="space.300">
      <Inline space="space.100" alignBlock="center">
        <Label labelFor="window">Window</Label>
        <Select
          inputId="window"
          options={windows}
          value={windows.find((option) => option.value === days)}
          onChange={(option) => setDays(option.value)}
        />
      </Inline>
      {!overview ? (
        <Spinner label="Loading compliance data" />
      ) : (
        <Stack space="space.400">
          {overview.summary.error ? <Failure what="the compliance summary" error={overview.summary.error} /> : <Summary summary={overview.summary.data} />}
          <Heading as="h3" size="small">Blocked PRs</Heading>
          {overview.blocked.error ? (
            <Failure what="blocked PRs" error={overview.blocked.error} />
          ) : (
            <Table
              head={["PR", "Issue", "Commit", "Blocking ADR pages", "Age"]}
              rows={overview.blocked.data.map((run) => [
                run.pr_id,
                run.jira_issue_key,
                run.commit_sha.slice(0, 12),
                run.blocking_adr_page_ids.join(", "),
                age(run.created_at),
              ])}
              empty="No pull requests are blocked."
            />
          )}
          <Heading as="h3" size="small">Recent runs</Heading>
          {overview.recent.error ? (
            <Failure what="recent runs" error={overview.recent.error} />
          ) : (
            <Table
              head={["Status", "Source", "Issue", "PR", "Violations", "Tier 2", "Latency", "Age"]}
              rows={overview.recent.data.map((run) => [
                <Lozenge appearance={lozenges[run.status]}>{run.status}</Lozenge>,
                run.source,
                run.jira_issue_key,
                run.pr_id ?? "",
                run.violation_count,
                run.tier2_status,
                `${run.latency_ms} ms`,
                age(run.created_at),
              ])}
              empty="No verification runs yet."
            />
          )}
        </Stack>
      )}
    </Stack>
  );
}

const Citation = ({ group, appearance }) => (
  <SectionMessage appearance={appearance} title={group.file}>
    <Stack space="space.100">
      <Text as="em">{`"${group.quote}"`}</Text>
      {group.findings.map((finding, index) => (
        <Text key={index}>{`Line ${finding.line} · ${finding.severity} ${finding.rule_id}: ${finding.message}`}</Text>
      ))}
    </Stack>
  </SectionMessage>
);

function CheckResult({ result }) {
  if (result.error) {
    return (
      <SectionMessage appearance="error">
        <Text>{`The check failed: ${result.error}.`}</Text>
      </SectionMessage>
    );
  }
  const run = result.data;
  return (
    <Stack space="space.200">
      <Inline space="space.100" alignBlock="center">
        <Lozenge appearance={lozenges[run.status]} isBold>{run.status}</Lozenge>
        <Text>{`tier2_status ${run.tier2_status} · ${run.latency_ms} ms · run ${run.run_id}`}</Text>
      </Inline>
      {run.violations.length === 0 && run.needs_review.length === 0 && <Text>No ADR violations found.</Text>}
      {run.violations.length > 0 && <Heading as="h3" size="small">Violations</Heading>}
      {groupByQuote(run.violations).map((group, index) => (
        <Citation key={index} group={group} appearance={group.findings.some((finding) => finding.severity === "BLOCK") ? "error" : "warning"} />
      ))}
      {run.needs_review.length > 0 && <Heading as="h3" size="small">Needs review (the ADR citation could not be validated)</Heading>}
      {groupByQuote(run.needs_review).map((group, index) => (
        <Citation key={index} group={group} appearance="discovery" />
      ))}
    </Stack>
  );
}

function JudgeSimulator() {
  const [issueKey, setIssueKey] = useState("PAY-2");
  const [diff, setDiff] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);

  async function runCheck() {
    setRunning(true);
    setResult(null);
    try {
      setResult(await invoke("runCheck", { issueKey: issueKey.trim(), diff }));
    } catch {
      setResult(unreachable);
    }
    setRunning(false);
  }

  return (
    // Fill the tab width so the form does not start narrow before an example widens it.
    <Stack space="space.200" grow="fill">
      <Stack space="space.050">
        <Label labelFor="issue-key">Jira issue key</Label>
        <Textfield id="issue-key" value={issueKey} onChange={(event) => setIssueKey(event.target.value)} />
      </Stack>
      <Stack space="space.050">
        <Label labelFor="example">Load example</Label>
        <Select
          inputId="example"
          placeholder="Choose an example diff"
          options={examples.map(({ label, value }) => ({ label, value }))}
          onChange={(option) => setDiff(examples.find((example) => example.value === option.value).diff)}
        />
      </Stack>
      <Stack space="space.050">
        <Label labelFor="diff">Unified diff</Label>
        <TextArea id="diff" value={diff} onChange={(event) => setDiff(event.target.value)} isMonospaced minimumRows={14} resize="vertical" />
      </Stack>
      <Inline>
        <LoadingButton appearance="primary" isLoading={running} isDisabled={!issueKey.trim() || !diff.trim()} onClick={runCheck}>
          Run check
        </LoadingButton>
      </Inline>
      {result && <CheckResult result={result} />}
    </Stack>
  );
}

const App = () => (
  <Tabs id="control-tower">
    <TabList>
      <Tab>Overview</Tab>
      <Tab>Judge Simulator</Tab>
    </TabList>
    <TabPanel>
      <Overview />
    </TabPanel>
    <TabPanel>
      <JudgeSimulator />
    </TabPanel>
  </Tabs>
);

ForgeReconciler.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
