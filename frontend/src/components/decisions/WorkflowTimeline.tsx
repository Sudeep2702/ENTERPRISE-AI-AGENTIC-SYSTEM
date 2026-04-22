"use client";

import type { WorkflowHistoryEntry } from "@/types/decisionCard";

type WorkflowTimelineProps = {
  entries: WorkflowHistoryEntry[];
};

function actionLabel(action: string) {
  if (action === "approved") return "Approved";
  if (action === "rejected") return "Rejected";
  return "Created";
}

export function WorkflowTimeline({ entries }: WorkflowTimelineProps) {
  if (entries.length === 0) {
    return <p className="text-sm text-gray-400">No workflow actions recorded yet.</p>;
  }

  return (
    <div className="space-y-4">
      {entries.map((entry, index) => (
        <div key={`${entry.action}-${entry.timestamp}-${index}`} className="flex gap-4">
          <div className="flex flex-col items-center">
            <span className="h-2.5 w-2.5 rounded-full bg-primary" />
            {index < entries.length - 1 ? <span className="mt-1 h-full w-px bg-white/10" /> : null}
          </div>
          <div className="pb-2">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-sm font-medium text-white">{actionLabel(entry.action)}</p>
              <span className="text-xs text-gray-500">
                {new Date(entry.timestamp).toLocaleString("en-GB", {
                  day: "2-digit",
                  month: "short",
                  year: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
            </div>
            <p className="mt-1 text-xs text-gray-400">{entry.user}</p>
            {entry.reason ? <p className="mt-2 text-sm text-gray-300">{entry.reason}</p> : null}
          </div>
        </div>
      ))}
    </div>
  );
}
