import React, { useCallback, useRef, useState } from "react";
import { FileUp, FileText, X } from "lucide-react";

export const Dropzone = ({ file, onFile, disabled }) => {
    const inputRef = useRef(null);
    const [dragOver, setDragOver] = useState(false);

    const handleFiles = useCallback(
        (files) => {
            if (!files || !files.length) return;
            const pdf = Array.from(files).find((f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf"));
            if (pdf) onFile(pdf);
        },
        [onFile],
    );

    const onDrop = (e) => {
        e.preventDefault();
        setDragOver(false);
        if (disabled) return;
        handleFiles(e.dataTransfer.files);
    };

    if (file) {
        return (
            <div
                data-testid="upload-file-selected"
                className="flex items-center justify-between gap-4 rounded-xl border border-zinc-800 bg-zinc-900/40 px-5 py-4"
            >
                <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-950">
                        <FileText className="h-5 w-5 text-zinc-300" />
                    </div>
                    <div className="min-w-0">
                        <div className="truncate text-sm font-medium text-zinc-100">{file.name}</div>
                        <div className="text-xs text-zinc-500">
                            {(file.size / 1024 / 1024).toFixed(2)} MB
                        </div>
                    </div>
                </div>
                <button
                    type="button"
                    data-testid="upload-remove-file"
                    onClick={() => onFile(null)}
                    className="rounded-md p-2 text-zinc-500 transition-colors hover:bg-zinc-900 hover:text-zinc-200"
                    aria-label="Remover arquivo"
                    disabled={disabled}
                >
                    <X className="h-4 w-4" />
                </button>
            </div>
        );
    }

    return (
        <label
            data-testid="upload-dropzone"
            htmlFor="pdf-input"
            onDragOver={(e) => {
                e.preventDefault();
                if (!disabled) setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-xl px-6 py-14 text-center ${
                dragOver ? "dropzone-active" : "dropzone-idle"
            } ${disabled ? "pointer-events-none opacity-50" : ""}`}
        >
            <input
                id="pdf-input"
                ref={inputRef}
                type="file"
                accept="application/pdf"
                className="hidden"
                data-testid="upload-file-input"
                onChange={(e) => handleFiles(e.target.files)}
                disabled={disabled}
            />
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-zinc-800 bg-zinc-900">
                <FileUp className="h-5 w-5 text-zinc-300" />
            </div>
            <div className="text-sm text-zinc-300">
                Arraste um PDF aqui ou{" "}
                <span className="font-medium text-white underline underline-offset-4">
                    clique para selecionar
                </span>
            </div>
            <div className="mt-2 text-xs text-zinc-500">somente .pdf · máx ~25 MB</div>
        </label>
    );
};

export default Dropzone;