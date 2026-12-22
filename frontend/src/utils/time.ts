export const when = (s?: string | null) => (s ? s.slice(0, 16).replace("T", " ") : "No time");

// ISO timestamps get a compact "MM-DD HH:MM" label; plain category labels (severity, service) are kept as-is.
export const isoTick = (v: unknown) =>
  typeof v === "string" && v.includes("T") && !Number.isNaN(Date.parse(v))
    ? v.slice(5, 16).replace("T", " ")
    : String(v);

export const plusHour = (s: string) => new Date(Date.parse(s.slice(0, 19) + "Z") + 3600e3).toISOString();

// datetime-local inputs hold wall-clock time in the user's zone, so UTC values
// must be converted before filling them and converted back before POSTing.
export const toLocalInput = (utc: string) => {
  const d = new Date(utc);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};

export const localInputToUtc = (value: string) => new Date(value).toISOString();
