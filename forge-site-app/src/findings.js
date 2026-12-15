/** Findings grouped by file and cited ADR sentence, so a sentence flagged by Tier 1 and Tier 2 shows once. */

export function groupByQuote(findings) {
  const groups = new Map();
  for (const [index, finding] of findings.entries()) {
    const quote = String(finding.quote ?? "").replace(/\s+/g, " ").trim();
    // A finding without a quote stays on its own.
    const key = quote ? `${finding.file}\n${quote}` : index;
    if (!groups.has(key)) groups.set(key, { file: finding.file, quote: finding.quote, findings: [] });
    groups.get(key).findings.push(finding);
  }
  return [...groups.values()];
}
