import React, { useEffect, useRef, useState } from "react";
import { Download, ChevronDown, FileJson, FileText, FileCode } from "lucide-react";
import { exportUrl } from "../lib/api";

const FORMATS = [
    { key: "json", label: "JSON", desc: "schema nativo", icon: FileJson, ext: ".json" },
    { key: "anki", label: "Anki", desc: "TSV importável", icon: FileText, ext: ".tsv" },
    { key: "moodle", label: "Moodle XML", desc: "banco de questões", icon: FileCode, ext: ".xml" },
];

export const ExportMenu = ({ extractionId, disabled }) => {
    const [open, setOpen] = useState(false);
    const ref = useRef(null);

    useEffect(() => {
        const onClick = (e) => {
            if (ref.current && !ref.current.contains(e.target)) setOpen(false);
        };
        document.addEventListener("mousedown", onClick);
        return () => document.removeEventListener("mousedown", onClick);
    }, []);

    return (
        <div ref={ref} className="relative">
            <button
                type="button"
                data-testid="export-menu-toggle"
                disabled={disabled}
                onClick={() => setOpen((o) => !o)}
                className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-medium text-black transition-colors enabled:hover:bg-zinc-200 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500"
            >
                <Download className="h-4 w-4" /> Exportar
                <ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} />
            </button>

            {open && (
                <div
                    data-testid="export-menu-panel"
                    className="absolute right-0 z-30 mt-2 w-64 overflow-hidden rounded-xl border border-zinc-800 bg-[#0d0d0f] shadow-xl"
                >
                    {FORMATS.map((f) => {
                        const Icon = f.icon;
                        return (
                            <a
                                key={f.key}
                                href={exportUrl(extractionId, f.key)}
                                data-testid={`export-option-${f.key}`}
                                download
                                onClick={() => setOpen(false)}
                                className="flex items-start gap-3 border-b border-zinc-800/70 px-4 py-3 transition-colors last:border-b-0 hover:bg-zinc-900"
                            >
                                <Icon className="mt-0.5 h-4 w-4 shrink-0 text-zinc-400" />
                                <div className="flex-1">
                                    <div className="flex items-center justify-between text-sm text-zinc-100">
                                        <span>{f.label}</span>
                                        <span className="font-mono text-[10px] text-zinc-500">
                                            {f.ext}
                                        </span>
                                    </div>
                                    <div className="mt-0.5 text-[11px] text-zinc-500">{f.desc}</div>
                                </div>
                            </a>
                        );
                    })}
                </div>
            )}
        </div>
    );
};

export default ExportMenu;