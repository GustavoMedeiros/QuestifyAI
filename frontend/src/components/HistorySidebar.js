import React from "react";
import { Clock, FileJson, Trash2, Plus } from "lucide-react";

const formatDate = (iso) => {
    if (!iso) return "";
    try {
        const d = new Date(iso);
        return d.toLocaleString("pt-BR", {
            day: "2-digit",
            month: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
        });
    } catch {
        return iso;
    }
};

export const HistorySidebar = ({ items, activeId, onOpen, onNew, onDelete, loading }) => {
    return (
        <aside className="flex h-full w-full flex-col border-r border-zinc-800/70 bg-zinc-950/40 md:w-[320px]">
            <div className="flex items-center justify-between border-b border-zinc-800/70 px-5 py-4">
                <div className="flex items-center gap-2 text-sm text-zinc-300">
                    <div className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                    <span className="font-display font-medium tracking-tight">
                        Academia Atena
                    </span>
                    <span className="text-zinc-600">·</span>
                    <span className="text-xs uppercase tracking-wider text-zinc-500">
                        Interno
                    </span>
                </div>
            </div>

            <div className="px-4 pt-4">
                <button
                    type="button"
                    data-testid="history-new-button"
                    onClick={onNew}
                    className="flex w-full items-center justify-center gap-2 rounded-lg bg-white px-3 py-2.5 text-sm font-medium text-black transition-colors hover:bg-zinc-200"
                >
                    <Plus className="h-4 w-4" />
                    Nova extração
                </button>
            </div>

            <div className="flex items-center gap-2 px-5 pb-2 pt-6 text-[11px] uppercase tracking-wider text-zinc-500">
                <Clock className="h-3 w-3" />
                Histórico
            </div>

            <div
                data-testid="history-list"
                className="scrollbar-thin flex-1 overflow-y-auto px-2 pb-4"
            >
                {loading && !items.length && (
                    <div className="space-y-2 px-3">
                        {[...Array(3)].map((_, i) => (
                            <div
                                key={i}
                                className="h-16 animate-pulse rounded-lg border border-zinc-800/50 bg-zinc-900/40"
                            />
                        ))}
                    </div>
                )}
                {!loading && items.length === 0 && (
                    <div className="px-5 py-8 text-sm text-zinc-500">
                        Nenhuma extração ainda. Envie um PDF para começar.
                    </div>
                )}
                {items.map((it) => {
                    const isActive = it.id === activeId;
                    return (
                        <button
                            key={it.id}
                            type="button"
                            data-testid={`history-item-${it.id}`}
                            onClick={() => onOpen(it.id)}
                            className={`group mb-1.5 flex w-full items-start gap-3 rounded-lg border px-3 py-3 text-left transition-colors ${
                                isActive
                                    ? "border-zinc-700 bg-zinc-900/80"
                                    : "border-transparent hover:border-zinc-800 hover:bg-zinc-900/40"
                            }`}
                        >
                            <FileJson className="mt-0.5 h-4 w-4 shrink-0 text-zinc-500 group-hover:text-zinc-300" />
                            <div className="min-w-0 flex-1">
                                <div className="truncate text-sm font-medium text-zinc-200">
                                    {it.filename || it.id}
                                </div>
                                <div className="mt-0.5 flex items-center gap-2 text-[11px] text-zinc-500">
                                    <span>{it.question_count} questões</span>
                                    {it.subject && (
                                        <>
                                            <span>·</span>
                                            <span className="truncate">{it.subject}</span>
                                        </>
                                    )}
                                </div>
                                <div className="mt-0.5 font-mono text-[10px] text-zinc-600">
                                    {formatDate(it.created_at)}
                                </div>
                            </div>
                            <span
                                role="button"
                                tabIndex={-1}
                                data-testid={`history-delete-${it.id}`}
                                onClick={(e) => {
                                    e.stopPropagation();
                                    onDelete(it.id);
                                }}
                                className="opacity-0 transition-opacity group-hover:opacity-100"
                                aria-label="Excluir"
                            >
                                <Trash2 className="h-4 w-4 text-zinc-600 hover:text-red-400" />
                            </span>
                        </button>
                    );
                })}
            </div>
        </aside>
    );
};

export default HistorySidebar;