import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  Braces,
  CalendarDays,
  Check,
  ChevronDown,
  CircleAlert,
  CircleCheck,
  Download,
  FileText,
  GitBranch,
  Layers,
  LoaderCircle,
  ScanLine,
  ShieldCheck,
} from "lucide-react";
import { loadSample, type Output } from "./api";
import "./style.css";

const samples = [
  { key: "a", title: "German invoice", name: "Muster GmbH", lang: "DE" },
  {
    key: "b",
    title: "Financial discrepancy",
    name: "North Quay Demo Ltd",
    lang: "EN",
  },
  {
    key: "c",
    title: "Missing information",
    name: "Finch Example Ltd",
    lang: "EN",
  },
];
function save(output: Output) {
  const href = URL.createObjectURL(
    new Blob([JSON.stringify(output, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.download = "recorded-invoice.json";
  link.href = href;
  link.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
const value = (v: string | null) => v ?? <em>Missing</em>;
function Results({ output }: { output: Output }) {
  const { invoice: i, validation: v } = output.result;
  return (
    <>
      <div className="section-title">
        <h2>
          <FileText /> Invoice details
        </h2>
        <button className="export" onClick={() => save(output)}>
          <Braces /> Export JSON
        </button>
      </div>
      <div className="source">
        <span className="dot" /> Recorded sample{" "}
        <span>
          · {output.recording.provider} / {output.recording.model}
        </span>
      </div>
      <dl className="details">
        <div>
          <dt>Supplier name</dt>
          <dd>{value(i.supplier_name)}</dd>
        </div>
        <div>
          <dt>Invoice number</dt>
          <dd>{value(i.invoice_number)}</dd>
        </div>
        <div>
          <dt>Invoice date</dt>
          <dd>
            <CalendarDays />
            {value(i.invoice_date)}
          </dd>
        </div>
        <div>
          <dt>Due date</dt>
          <dd>
            <CalendarDays />
            {value(i.due_date)}
          </dd>
        </div>
      </dl>
      <div className="section-title">
        <h3>Financial summary</h3>
        <span className="currency">{i.currency ?? "Currency missing"}</span>
      </div>
      <dl className="money">
        {(["net", "tax", "gross"] as const).map((k) => (
          <div key={k}>
            <dt>{k} amount</dt>
            <dd>{value(i[`${k}_amount`])}</dd>
          </div>
        ))}
      </dl>
      <h3>Validation results</h3>
      <div className={v.requires_review ? "notice warn" : "notice good"}>
        {v.requires_review ? <CircleAlert /> : <CircleCheck />}
        <div>
          <strong>
            {v.requires_review
              ? "Human review required"
              : "No validation issues detected"}
          </strong>
          {!v.requires_review && (
            <p>Verify extracted values against the original before use.</p>
          )}
          {v.issues.map((x, j) => (
            <div className="issue" key={j}>
              <b>
                {x.severity} · {x.code}
              </b>
              <p>{x.message}</p>
              <small>Fields · {x.fields.join(", ")}</small>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

function App() {
  const [selected, select] = useState(0);
  const [output, setOutput] = useState<Output | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = useRef<AbortController | null>(null);
  async function choose(index: number) {
    select(index);
    current.current?.abort();
    const task = new AbortController();
    current.current = task;
    const timeout = setTimeout(() => task.abort(), 12000);
    setBusy(true);
    setOutput(null);
    setError("");
    try {
      const result = await loadSample(samples[index].key, task.signal);
      if (task === current.current) setOutput(result);
    } catch (e) {
      if (task === current.current)
        setError(e instanceof Error ? e.message : "Processing failed.");
    } finally {
      clearTimeout(timeout);
      if (task === current.current) setBusy(false);
    }
  }
  useEffect(() => {
    void choose(0);
    return () => current.current?.abort();
  }, []);
  return (
    <>
      <header>
        <div className="wrap flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="brand">
              <ScanLine />
            </span>
            <div>
              <b>Invoice Lens</b>
              <p>AI extraction & validation</p>
            </div>
          </div>
          <div className="flex items-center gap-5">
            <a
              className="github"
              href="https://github.com/FarjadSuhail/intelligent-invoice-platform"
              target="_blank"
              rel="noreferrer"
            >
              <GitBranch />
              GitHub
              <ArrowUpRight />
            </a>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="intro">
          <h1>Invoice workspace</h1>
          <p>
            Select a sample invoice to explore extracted fields and validation
            results.
          </p>
        </div>
        <div className="layout">
          <div>
            <section className="panel inputs">
              <h2>
                <Layers /> Sample invoices
              </h2>
              {samples.map((s, j) => (
                <div
                  key={s.key}
                  className={
                    "sample sample-" + s.key + (selected === j ? " active" : "")
                  }
                >
                  <button
                    aria-pressed={selected === j}
                    className="select"
                    onClick={() => choose(j)}
                  >
                    <span className="paper" aria-hidden="true">
                      <i />
                      <i />
                      <i />
                      <i />
                    </span>
                    <span>
                      <strong>{s.title}</strong>
                      <small>
                        {s.name} · {s.lang}
                      </small>
                    </span>
                    {selected === j && <Check className="tick" />}
                  </button>
                  <a
                    href={"/samples/" + s.key + ".pdf"}
                    download={s.title + ".pdf"}
                    aria-label={"Download " + s.title}
                  >
                    <Download />
                  </a>
                </div>
              ))}
            </section>
            <details>
              <summary>
                <ShieldCheck />
                How it works
                <ChevronDown />
              </summary>
              <p>
                These synthetic invoices were processed with local Qwen. Select
                a sample to see its recorded results or download the PDF to
                compare it with the original. Python checks the dates, missing
                fields and financial totals.
              </p>
            </details>
          </div>
          <section
            className="panel results"
            aria-live="polite"
            aria-busy={busy}
          >
            {error ? (
              <div className="empty" role="alert">
                <CircleAlert />
                <h2>Unable to load sample</h2>
                <p>{error}</p>
                <button className="export" onClick={() => choose(selected)}>
                  Try again
                </button>
              </div>
            ) : output ? (
              <Results output={output} />
            ) : (
              <div className="empty">
                <LoaderCircle className="animate-spin" /> Loading sample…
              </div>
            )}
          </section>
        </div>
      </main>
      <footer className="wrap flex justify-between gap-3 flex-wrap">
        <span>Invoice Lens · Intelligent Invoice Platform</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
