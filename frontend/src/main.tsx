import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ArrowUpRight,
  Braces,
  CalendarDays,
  Check,
  ChevronDown,
  CircleAlert,
  CircleCheck,
  CloudUpload,
  Download,
  FileText,
  GitBranch,
  HardDrive,
  Layers,
  LoaderCircle,
  Radio,
  ScanLine,
  ShieldCheck,
  X,
} from "lucide-react";
import { api, hosted, processDocument, type Output } from "./api";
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
    new Blob(
      [JSON.stringify(output.recording ? output : output.result, null, 2)],
      { type: "application/json" },
    ),
  );
  const link = document.createElement("a");
  link.download = output.recording
    ? "recorded-invoice.json"
    : "live-invoice.json";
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
        <span className="dot" />{" "}
        {output.recording ? "Recorded sample" : "Live AI inference"}{" "}
        {output.recording && (
          <span>
            · {output.recording.provider} / {output.recording.model}
          </span>
        )}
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
  const [live, setLive] = useState(false);
  const [selected, select] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [output, setOutput] = useState<Output | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const current = useRef<AbortController | null>(null);
  const sample = samples[selected];
  function reset() {
    current.current?.abort();
    current.current = null;
    setBusy(false);
    setError("");
    setOutput(null);
    setFile(null);
  }
  async function run(isLive: boolean, index: number, upload: File | null) {
    current.current?.abort();
    const task = new AbortController();
    current.current = task;
    const timeout = setTimeout(() => task.abort(), isLive ? 185000 : 12000);
    setBusy(true);
    setOutput(null);
    setError("");
    try {
      const result = await processDocument(
        isLive,
        samples[index].key,
        upload,
        task.signal,
      );
      if (task === current.current) setOutput(result);
    } catch (e) {
      if (task === current.current)
        setError(e instanceof Error ? e.message : "Processing failed.");
    } finally {
      clearTimeout(timeout);
      if (task === current.current) setBusy(false);
    }
  }
  function choose(index: number) {
    reset();
    select(index);
    if (!live) void run(false, index, null);
  }
  function mode(next: boolean) {
    reset();
    setLive(next);
    if (!next) void run(false, selected, null);
  }
  useEffect(() => {
    void run(false, 0, null);
    return () => current.current?.abort();
  }, []);
  function upload(f?: File) {
    if (!f) return;
    if (!live) {
      setError(
        "Switch to Live AI before choosing a file. Recorded demo uses samples only.",
      );
      return;
    }
    reset();
    if (!f.name.toLowerCase().endsWith(".pdf")) setError("Choose a PDF file.");
    else if (!f.size) setError("The selected file is empty.");
    else if (f.size > 10485760) setError("Choose a PDF up to 10 MiB.");
    else setFile(f);
  }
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
            <div className="switch">
              <button aria-pressed={!live} onClick={() => mode(false)}>
                <Layers />
                Recorded demo
              </button>
              <button aria-pressed={live} onClick={() => mode(true)}>
                <Radio />
                Live AI
              </button>
            </div>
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
            Extract invoice data, check financial totals and spot missing
            details.
          </p>
        </div>
        <div className="layout">
          <section className="panel inputs">
            <h2>
              <Layers /> Document input
            </h2>
            <input
              hidden
              ref={input}
              type="file"
              accept=".pdf,application/pdf"
              onChange={(e) => {
                upload(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            {!live && !api ? (
              <div className="drop">
                <FileText />
                <strong>Three synthetic PDFs</strong>
                <span>Select a sample or download its original</span>
              </div>
            ) : file ? (
              <div className="picked">
                <FileText />
                <div className="min-w-0">
                  <b className="block truncate">{file.name}</b>
                  <p>{Math.ceil(file.size / 1024)} KiB · PDF</p>
                </div>
                <button aria-label="Remove file" onClick={reset}>
                  <X />
                </button>
              </div>
            ) : (
              <button
                className={"drop " + (drag ? "drag" : "")}
                onClick={() =>
                  live && api ? input.current?.click() : mode(true)
                }
                onDragOver={(e) => {
                  e.preventDefault();
                  setDrag(true);
                }}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDrag(false);
                  if (api) upload(e.dataTransfer.files[0]);
                }}
                disabled={live && !api}
              >
                <CloudUpload />
                <strong>
                  {!api
                    ? "Live uploads unavailable"
                    : !live
                      ? "Upload your own PDF"
                      : "Drop a PDF or browse files"}
                </strong>
                <span>
                  {!api
                    ? "Explore the synthetic samples below"
                    : !live
                      ? "Switch to Live AI to upload"
                      : "Text PDFs · 10 MiB · 50 pages"}
                </span>
              </button>
            )}
            {live && api && (
              <p className="privacy">
                Use synthetic or non-sensitive PDFs only.{" "}
                {hosted
                  ? "Hosted inference may send document text to Groq."
                  : "Local inference uses Ollama."}
              </p>
            )}
            <div className="divider">Sample invoices</div>
            {samples.map((s, j) => (
              <div
                key={s.key}
                className={
                  "sample sample-" +
                  s.key +
                  (!file && selected === j ? " active" : "")
                }
              >
                <button
                  aria-pressed={!file && selected === j}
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
                  {!file && selected === j && <Check className="tick" />}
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
            <button
              className="primary"
              disabled={busy || (live && !api)}
              onClick={() => {
                void run(live, selected, file);
                if (matchMedia("(max-width:810px)").matches)
                  document.querySelector(".results")?.scrollIntoView();
              }}
            >
              {busy ? (
                <LoaderCircle className="animate-spin" />
              ) : live ? (
                <ScanLine />
              ) : (
                <HardDrive />
              )}
              {busy
                ? live
                  ? "Processing invoice…"
                  : "Loading sample…"
                : live
                  ? "Process invoice"
                  : "View recorded result"}
              <ArrowRight />
            </button>
          </section>
          <section
            className="panel results"
            aria-live="polite"
            aria-busy={busy}
          >
            {error ? (
              <div className="empty" role="alert">
                <CircleAlert />
                <h2>Unable to process invoice</h2>
                <p>{error}</p>
                <button className="export" onClick={() => mode(false)}>
                  Explore recorded samples
                </button>
              </div>
            ) : output ? (
              <Results output={output} />
            ) : (
              <div className="empty">
                {busy ? (
                  <LoaderCircle className="animate-spin" />
                ) : (
                  <ScanLine />
                )}
                <h2>
                  {busy ? "Processing document" : "Ready for live extraction"}
                </h2>
                <p>{file?.name ?? sample.title}</p>
                <p>
                  {busy
                    ? "Waiting for the result…"
                    : api
                      ? "Select Process invoice to run the model."
                      : "Try the recorded demo to explore real sample results."}
                </p>
              </div>
            )}
          </section>
        </div>
        <details>
          <summary>
            <ShieldCheck />
            How it works
            <ChevronDown />
          </summary>
          <p>
            Recorded demo reads saved results from three synthetic PDFs. Live AI
            extracts selectable text with PyMuPDF and requests eight fields
            using a JSON schema. Pydantic checks the response and Python Decimal
            checks totals. Review the original PDF before relying on any result.
          </p>
        </details>
      </main>
      <footer className="wrap flex justify-between gap-3 flex-wrap">
        <span>Invoice Lens · Intelligent Invoice Platform</span>
        <span>Educational prototype · No payment approval</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
