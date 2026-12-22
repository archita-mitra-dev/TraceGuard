import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { isoTick } from "../utils/time";

export const Chart = ({ data, x = "window_start", y = "count" }: { data: any[]; x?: string; y?: string }) =>
  data.length ? (
    <ResponsiveContainer width="100%" height={180}>
      <BarChart data={data}>
        <XAxis dataKey={x} tickFormatter={isoTick} stroke="var(--text-3)" tick={{ fontSize: 11 }} />
        <YAxis allowDecimals={false} width={36} stroke="var(--text-3)" tick={{ fontSize: 11 }} />
        <Tooltip contentStyle={{ background: "var(--elevated)", border: "1px solid var(--border)", fontSize: 12 }} />
        <Bar dataKey={y} fill="var(--accent)" isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  ) : (
    <p className="text-fg3">No data yet.</p>
  );
