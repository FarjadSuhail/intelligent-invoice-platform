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
  recording: {
    provider: string;
    model: string;
    recordedAt: string;
    sha256: string;
  };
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
export async function loadSample(
  key: string,
  signal: AbortSignal,
): Promise<Output> {
  const response = await fetch("/samples/" + key + ".json", { signal });
  if (!response.ok) throw Error("The recorded sample is unavailable.");
  const data = await response.json();
  if (!valid(data?.result)) throw Error("The recorded sample is invalid.");
  const { result, ...recording } = data;
  return { result, recording };
}
