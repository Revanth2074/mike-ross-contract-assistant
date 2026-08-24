import { useEffect, useState } from "react";
import { getModels } from "../api";
import type { ModelOption } from "../types";

interface Props {
  value: string;
  onChange: (modelId: string) => void;
}

export default function ModelSelector({ value, onChange }: Props) {
  const [models, setModels] = useState<ModelOption[]>([]);
  const [fallbackChain, setFallbackChain] = useState<string[]>([]);

  useEffect(() => {
    getModels()
      .then((res) => {
        setModels(res.models);
        setFallbackChain(res.fallback_chain);
        const def = res.models.find((m) => m.is_default);
        if (def && !value) onChange(def.id);
      })
      .catch(() => {
        // Backend unreachable — fall back to a hardcoded default so the
        // selector still renders something usable.
        setModels([{ id: "meta/llama-3.1-8b-instruct", label: "Llama 3.1 8B (NVIDIA · default)", is_default: true }]);
      });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="model-select-wrap">
      <label htmlFor="model-select">Model</label>
      <select
        id="model-select"
        className="model-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {m.label}
          </option>
        ))}
      </select>
      {fallbackChain.length > 0 && (
        <p className="fallback-note">
          If the selected model fails or is rate-limited, the run automatically retries with:{" "}
          {fallbackChain.join(" → ")}.
        </p>
      )}
    </div>
  );
}
