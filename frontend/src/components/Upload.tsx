import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../context/ToastContext";
import { api, useApi } from "../services/api";

export function Upload({ path, accept, format }: { path: string; accept: string; format?: boolean }) {
  const cache = useQueryClient();
  const toast = useToast();
  const formats = useApi(format ? "/logs-formats" : null);
  const m = useMutation({
    mutationFn: (body: FormData) => api(path, { method: "POST", body }),
    onSuccess: (d) => {
      cache.invalidateQueries();
      const msg = d.parsed !== undefined
        ? `Parsed ${d.parsed}, skipped ${d.skipped}, format ${d.detected_format}`
        : `Added ${d.executions} test runs`;
      toast(msg, "success");
    },
    onError: (e: Error) => toast(e.message, "error"),
  });
  return (
    <form className="flex flex-wrap gap-2 items-center" onSubmit={(e) => { e.preventDefault(); m.mutate(new FormData(e.currentTarget)); }}>
      <input type="file" name="file" accept={accept} required aria-label="File" />
      {format && (
        <select name="format" className="field" aria-label="Log format">
          <option value="auto">Detect format</option>
          {(formats.data?.formats ?? []).filter((f: any) => (f.id ?? f) !== "auto").map((f: any) => (
            <option key={f.id ?? f} value={f.id ?? f}>{f.label ?? f.id ?? f}</option>
          ))}
        </select>
      )}
      <button className="btn" disabled={m.isPending}>{m.isPending ? "Uploading…" : "Upload"}</button>
      <span role="status" className={m.error ? "text-critical" : "text-success"}>
        {m.error?.message ?? (m.data && (m.data.parsed !== undefined
          ? `Parsed ${m.data.parsed}, skipped ${m.data.skipped}, format ${m.data.detected_format}`
          : `Added ${m.data.executions} test runs`))}
      </span>
    </form>
  );
}
