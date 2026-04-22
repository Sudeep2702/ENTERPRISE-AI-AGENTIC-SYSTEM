"use client";

import { useState } from "react";
import { Info } from "lucide-react";

import { DecisionExplainabilityDrawer } from "@/components/decisions/DecisionExplainabilityDrawer";

type ExplainButtonProps = {
  cardId: string;
  isSimulated: boolean;
};

export function ExplainButton({ cardId, isSimulated }: ExplainButtonProps) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setIsOpen(true)}
        className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-gray-300 transition-colors hover:bg-white/10 hover:text-white"
      >
        <Info className="h-3.5 w-3.5" />
        <span>Explain</span>
      </button>

      <DecisionExplainabilityDrawer
        cardId={cardId}
        isSimulated={isSimulated}
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
      />
    </>
  );
}
