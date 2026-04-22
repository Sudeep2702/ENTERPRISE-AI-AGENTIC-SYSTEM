"use client";

import type { AlternativeAction } from "@/types/decisionCard";

type AlternativeCardProps = {
  alternative: AlternativeAction;
};

export function AlternativeCard({ alternative }: AlternativeCardProps) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/5 p-4">
      <p className="font-semibold text-white">{alternative.title}</p>
      <p className="mt-2 text-sm leading-6 text-gray-300">{alternative.description}</p>
      <p className="mt-3 text-sm italic text-gray-400">Trade-off: {alternative.trade_off}</p>
    </div>
  );
}
