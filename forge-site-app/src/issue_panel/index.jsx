import React, { useEffect, useState } from "react";
import ForgeReconciler, { Button, CodeBlock, Heading, Link, Select, Stack, Text, TextArea, Textfield } from "@forge/react";
import { invoke } from "@forge/bridge";

function Panel() {
  const [details, setDetails] = useState(null);
  const [runId, setRunId] = useState("");
  const [pageId, setPageId] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const refresh = async () => setDetails(await invoke("load"));
  useEffect(() => { refresh().catch(() => setMessage("Could not load this issue.")); }, []);

  async function generateContract() {
    setBusy(true);
    try {
      const { error } = await invoke("generateContract");
      setMessage(error ?? "Preflight contract saved.");
      if (!error) {
        try {
          await refresh();
        } catch {
          setMessage("Contract saved. Refresh the issue to see the latest version.");
        }
      }
    } catch {
      setMessage("Could not confirm contract generation. Refresh the issue before retrying.");
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    setBusy(true);
    try {
      const { data, error } = await invoke("approve", { runId, pageId: pageId.trim(), reason });
      setMessage(error ?? `Waiver recorded. Run status: ${data.status}. Audit chain: ${data.chain_valid ? "valid" : "invalid"}.`);
      if (!error) {
        setReason("");
        await refresh();
      }
    } catch {
      setMessage("Could not complete the waiver request. Refresh before retrying.");
    } finally {
      setBusy(false);
    }
  }

  const runs = details?.runs.data ?? [];
  return <Stack space="space.200">
    {message && <Text>{message}</Text>}
    {!details && !message && <Text>Loading SpecFirewall checks…</Text>}
    {details && <>
      <Heading size="small">Saved preflight contract</Heading>
      <Button isDisabled={busy} onClick={generateContract}>Generate contract</Button>
      {details.contract.data
        ? <CodeBlock language="markdown" text={details.contract.data.contract_markdown} />
        : <Text>{details.contract.error?.endsWith("returned 404") ? "No saved contract yet." : details.contract.error}</Text>}
      <Heading size="small">Linked ADRs</Heading>
      {details.links?.adr_pages.map(page => <Link key={page.page_id} href={page.url}>{page.title} ({page.page_id})</Link>)}
      {!details.links && <Text>ADR lookup failed. Check Jira and Confluence access and retry.</Text>}
      {details.links?.adr_pages.length === 0 && <Text>No accessible ADR links loaded.</Text>}
      <Heading size="small">Recent runs</Heading>
      {details.runs.error && <Text>{details.runs.error}</Text>}
      {runs.map(run => <Text key={run.run_id}>{run.created_at} · {run.source} · {run.status} · {run.run_id}</Text>)}
      <Heading size="small">Approve a waiver</Heading>
      <Text>Select the verification run and enter the ADR page ID and approval reason.</Text>
      <Select aria-label="Verification run" options={runs.filter(run => run.source === "bitbucket_pr" && /^[a-f0-9]{40}$/i.test(run.commit_sha ?? "") && ["BLOCKED", "NEEDS_REVIEW"].includes(run.status))
        .map(run => ({ label: `${run.status} · ${run.commit_sha.slice(0, 12)}`, value: run.run_id }))}
        onChange={option => setRunId(option?.value ?? "")} />
      <Textfield aria-label="ADR page ID" value={pageId} onChange={event => setPageId(event.target.value)} />
      <TextArea aria-label="Approval reason" value={reason} onChange={event => setReason(event.target.value)} />
      <Button isDisabled={busy || !runId || !pageId.trim() || !reason.trim()} onClick={approve}>Approve waiver</Button>
    </>}
  </Stack>;
}

ForgeReconciler.render(<Panel />);
