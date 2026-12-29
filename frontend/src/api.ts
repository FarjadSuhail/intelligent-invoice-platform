const keys = [
  "invoice_number",
  "supplier_name",
  "invoice_date",
  "due_date",
  "currency",
  "net_amount",
  "tax_amount",
  "gross_amount",
] as const;
type Invoice = Record<(typeof keys)[number], string | null>;
type Issue = {
  severity: "error" | "warning";
  code: string;
  message: string;
  fields: string[];
};
export type Result = {
  invoice: Invoice;
  validation: { requires_review: boolean; issues: Issue[] };
};
export type Output = {
  result: Result;
  recording?: {
    provider: string;
    model: string;
    recordedAt: string;
    sha256: string;
  };
};
export const api =
  import.meta.env.VITE_API_URL?.replace(/\/$/, "") ||
  (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");
export const hosted = import.meta.env.VITE_HOSTED !== "false";
const errors: Record<number, string> = {
  400: "This PDF is empty, protected or unreadable.",
  403: "Live uploads are disabled on this server.",
  411: "The server needs a file size. Select the file again.",
  413: "Use a PDF up to 10 MiB and 50 pages.",
  415: "Choose a PDF document.",
  422: "Choose a text-based PDF with selectable text on every page. Scans are unsupported.",
  429: "Request limit or provider quota reached. Please try later.",
  502: "The model did not return valid invoice data.",
  503: "The inference service is unavailable. Check that the model is running.",
  504: "Inference timed out. Try a shorter invoice.",
};
function valid(value: unknown): value is Result {
  if (!value || typeof value !== "object") return false;
  const { invoice: i, validation: v } = value as Result;
  return (
    !!i &&
    keys.every(
      (k) =>
        i[k] === null ||
        (typeof i[k] === "string" &&
          (!k.endsWith("_amount") || /^-?\d+\.\d{2}$/.test(i[k]))),
    ) &&
    Array.isArray(v?.issues) &&
    v.requires_review === v.issues.length > 0 &&
    v.issues.every(
      (x) =>
        x &&
        ["error", "warning"].includes(x.severity) &&
        typeof x.code === "string" &&
        typeof x.message === "string" &&
        Array.isArray(x.fields) &&
        x.fields.every((f) => typeof f === "string"),
    )
  );
}
export async function processDocument(
  live: boolean,
  key: string,
  file: File | null,
  signal: AbortSignal,
): Promise<Output> {
  try {
    let response: Response;
    if (live) {
      if (!api)
        throw Error("Live processing is unavailable in this deployment.");
      if (!file) {
        const pdf = await fetch("/samples/" + key + ".pdf", { signal });
        if (!pdf.ok) throw Error("Sample PDF unavailable.");
        file = new File([await pdf.blob()], key + ".pdf", {
          type: "application/pdf",
        });
      }
      const form = new FormData();
      form.append("file", file);
      response = await fetch(api + "/invoices/process", {
        method: "POST",
        body: form,
        signal,
      });
    } else {
      response = await fetch("/samples/" + key + ".json", { signal });
    }
    if (!response.ok)
      throw Error(
        errors[response.status] ||
          "Unable to process this document. Please try again later.",
      );
    const data = await response.json();
    const result = live ? data : data?.result;
    if (!valid(result))
      throw Error("Invalid invoice response. No data was displayed.");
    return live
      ? { result }
      : {
          result,
          recording: {
            model: data.model,
            provider: data.provider,
            recordedAt: data.recordedAt,
            sha256: data.sha256,
          },
        };
  } catch (e) {
    if (signal.aborted) throw Error(errors[504]);
    if (e instanceof TypeError)
      throw Error(
        "Cannot reach the service. Check the connection and API settings.",
      );
    if (e instanceof SyntaxError) throw Error("Invalid extraction response.");
    throw e;
  }
}
