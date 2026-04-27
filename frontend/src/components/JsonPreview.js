import React, { useState } from "react";
import { Copy, Check } from "lucide-react";

export const JsonPreview = ({ data }) => {
    const [copied, setCopied] = useState(false);
    const text = JSON.stringify(data || [], null, 2);

    const copy = async () => {
        try {
            await navigator.clipboard.writeText(text);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
        } catch (e) {
            console.error(e);
        }
    };

    return (
        <div
            data-testid="json-preview"
            className="relative rounded-xl border border-zinc-800 bg-[#0d0d0f]"
        >
            <div className="flex items-center justify-between border-b border-zinc-800/80 px-4 py-2.5">
                <div className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                    output.json · {Array.isArray(data) ? data.length : 0} items
                </div>
                <button
                    type="button"
                    data-testid="json-copy-button"
                    onClick={copy}
                    className="inline-flex items-center gap-1.5 rounded-md border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-xs text-zinc-300 transition-colors hover:bg-zinc-900"
                >
                    {copied ? (
                        <>
                            <Check className="h-3.5 w-3.5 text-emerald-400" /> copiado
                        </>
                    ) : (
                        <>
                            <Copy className="h-3.5 w-3.5" /> copiar
                        </>
                    )}
                </button>
            </div>
            <pre className="scrollbar-thin max-h-[520px] overflow-auto p-4 font-mono text-[12.5px] leading-relaxed text-zinc-400">
                {text}
            </pre>
        </div>
    );
};

export default JsonPreview;