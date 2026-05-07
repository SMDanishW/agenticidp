import type { ValidationError } from "@/lib/types";

export default function ValidationPanel({ errors }: { errors: ValidationError[] }) {
  if (errors.length === 0) {
    return (
      <p className="text-emerald-400 text-sm flex items-center gap-1.5">
        <span>✓</span> All validation checks passed
      </p>
    );
  }

  return (
    <ul className="space-y-2">
      {errors.map((e, i) => (
        <li
          key={i}
          className={`flex items-start gap-2 text-sm rounded-lg p-3 ${
            e.severity === "error"
              ? "bg-red-950 border border-red-800 text-red-300"
              : "bg-amber-950 border border-amber-800 text-amber-300"
          }`}
        >
          <span className="mt-0.5 flex-shrink-0">{e.severity === "error" ? "✕" : "⚠"}</span>
          <div>
            <span className="font-medium">{e.field}</span>
            <span className="text-slate-400 mx-1">—</span>
            <span>{e.issue}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}
