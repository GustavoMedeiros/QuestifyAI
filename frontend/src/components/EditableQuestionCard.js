import React, { useState } from "react";
import { CheckCircle2, Plus, Trash2, Image as ImageIcon, Text as TextIcon } from "lucide-react";
import { resolveAssetUrl } from "../lib/api";

const baseInput =
    "w-full rounded-md border border-zinc-800 bg-zinc-950/70 px-3 py-2 text-[14px] leading-relaxed text-zinc-100 outline-none transition-colors placeholder:text-zinc-600 focus:border-zinc-600 focus:ring-1 focus:ring-zinc-600";

const StatementEditor = ({ items, onChange, qid }) => {
    const update = (idx, patch) => {
        const next = items.map((it, i) => (i === idx ? { ...it, ...patch } : it));
        onChange(next);
    };
    const remove = (idx) => onChange(items.filter((_, i) => i !== idx));
    const add = (type) =>
        onChange([...(items || []), { type, value: type === "text" ? "" : "" }]);

    return (
        <div className="space-y-3">
            {(items || []).map((item, i) => (
                <div
                    key={i}
                    className="group relative rounded-lg border border-zinc-800 bg-zinc-950/40 p-3"
                >
                    <div className="mb-1.5 flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-zinc-500">
                            {item.type === "image" ? (
                                <ImageIcon className="h-3 w-3" />
                            ) : (
                                <TextIcon className="h-3 w-3" />
                            )}
                            {item.type}
                        </span>
                        <button
                            type="button"
                            data-testid={`edit-statement-remove-${qid}-${i}`}
                            onClick={() => remove(i)}
                            className="text-zinc-600 opacity-0 transition-opacity hover:text-red-400 group-hover:opacity-100"
                        >
                            <Trash2 className="h-3.5 w-3.5" />
                        </button>
                    </div>

                    {item.type === "text" ? (
                        <textarea
                            data-testid={`edit-statement-text-${qid}-${i}`}
                            value={item.value || ""}
                            onChange={(e) => update(i, { value: e.target.value })}
                            rows={Math.max(2, (item.value || "").split("\n").length)}
                            className={`${baseInput} resize-none`}
                        />
                    ) : (
                        <div className="flex items-start gap-3">
                            {item.value && (
                                <img
                                    src={resolveAssetUrl(item.value)}
                                    alt="preview"
                                    className="max-h-24 shrink-0 rounded border border-zinc-800"
                                />
                            )}
                            <input
                                data-testid={`edit-statement-image-${qid}-${i}`}
                                value={item.value || ""}
                                onChange={(e) => update(i, { value: e.target.value })}
                                placeholder="assets/fig_xxxx.png"
                                className={`${baseInput} font-mono text-[12px]`}
                            />
                        </div>
                    )}
                </div>
            ))}
            <div className="flex gap-2">
                <button
                    type="button"
                    data-testid={`edit-statement-add-text-${qid}`}
                    onClick={() => add("text")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-zinc-800 bg-transparent px-3 py-1.5 text-xs text-zinc-300 transition-colors hover:bg-zinc-900"
                >
                    <Plus className="h-3.5 w-3.5" /> Texto
                </button>
                <button
                    type="button"
                    data-testid={`edit-statement-add-image-${qid}`}
                    onClick={() => add("image")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-zinc-800 bg-transparent px-3 py-1.5 text-xs text-zinc-300 transition-colors hover:bg-zinc-900"
                >
                    <Plus className="h-3.5 w-3.5" /> Imagem
                </button>
            </div>
        </div>
    );
};

const AlternativeEditor = ({ alts, answer, onAltsChange, onAnswerChange, qid }) => {
    const update = (idx, patch) => {
        onAltsChange(alts.map((a, i) => (i === idx ? { ...a, ...patch } : a)));
    };
    const remove = (idx) => {
        const removed = alts[idx];
        onAltsChange(alts.filter((_, i) => i !== idx));
        if (answer === removed?.key) onAnswerChange(null);
    };
    const add = () => {
        const used = new Set(alts.map((a) => a.key));
        const next = ["A", "B", "C", "D", "E"].find((k) => !used.has(k));
        if (!next) return;
        onAltsChange([...alts, { key: next, text: "" }]);
    };

    return (
        <div className="space-y-2.5">
            {alts.map((alt, i) => {
                const isCorrect = answer === alt.key;
                return (
                    <div
                        key={i}
                        className={`flex items-start gap-3 rounded-lg border px-3 py-2.5 transition-colors ${
                            isCorrect
                                ? "border-emerald-500/40 bg-emerald-500/10"
                                : "border-zinc-800 bg-zinc-950/40"
                        }`}
                    >
                        <select
                            data-testid={`edit-alt-key-${qid}-${i}`}
                            value={alt.key}
                            onChange={(e) => update(i, { key: e.target.value })}
                            className="h-9 rounded-md border border-zinc-800 bg-zinc-950 px-2 text-sm font-mono text-zinc-100 outline-none"
                        >
                            {["A", "B", "C", "D", "E"].map((k) => (
                                <option key={k} value={k} className="bg-zinc-950">
                                    {k}
                                </option>
                            ))}
                        </select>
                        <input
                            data-testid={`edit-alt-text-${qid}-${i}`}
                            value={alt.text || ""}
                            onChange={(e) => update(i, { text: e.target.value })}
                            className={`${baseInput} flex-1`}
                        />
                        <button
                            type="button"
                            data-testid={`edit-alt-correct-${qid}-${i}`}
                            onClick={() => onAnswerChange(isCorrect ? null : alt.key)}
                            title={isCorrect ? "É o gabarito" : "Marcar como gabarito"}
                            className={`mt-1 shrink-0 transition-colors ${
                                isCorrect ? "text-emerald-400" : "text-zinc-600 hover:text-emerald-400"
                            }`}
                        >
                            <CheckCircle2 className="h-5 w-5" />
                        </button>
                        <button
                            type="button"
                            data-testid={`edit-alt-remove-${qid}-${i}`}
                            onClick={() => remove(i)}
                            className="mt-1 shrink-0 text-zinc-600 transition-colors hover:text-red-400"
                        >
                            <Trash2 className="h-4 w-4" />
                        </button>
                    </div>
                );
            })}
            {alts.length < 5 && (
                <button
                    type="button"
                    data-testid={`edit-alt-add-${qid}`}
                    onClick={add}
                    className="inline-flex items-center gap-1.5 rounded-md border border-zinc-800 bg-transparent px-3 py-1.5 text-xs text-zinc-300 transition-colors hover:bg-zinc-900"
                >
                    <Plus className="h-3.5 w-3.5" /> Alternativa
                </button>
            )}
        </div>
    );
};

export const EditableQuestionCard = ({ q, index, onChange }) => {
    const number = q.number || index + 1;
    const update = (patch) => onChange({ ...q, ...patch });

    return (
        <article
            data-testid={`edit-question-card-${number}`}
            className="rounded-2xl border border-zinc-800 bg-zinc-950/30 p-6 md:p-7"
        >
            <header className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                    <div className="font-display text-sm font-medium tracking-wider text-zinc-200">
                        QUESTÃO
                    </div>
                    <input
                        data-testid={`edit-number-${q.qid}`}
                        type="number"
                        value={q.number ?? ""}
                        onChange={(e) => update({ number: Number(e.target.value) || null })}
                        className="w-20 rounded-md border border-zinc-800 bg-zinc-950 px-2 py-1 text-center font-mono text-sm text-zinc-100 outline-none focus:border-zinc-600"
                    />
                </div>
                <div className="text-[11px] font-mono text-zinc-500">{q.qid}</div>
            </header>

            <div className="mb-4 text-[11px] uppercase tracking-wider text-zinc-500">
                Enunciado
            </div>
            <StatementEditor
                items={q.statement || []}
                onChange={(items) => update({ statement: items })}
                qid={q.qid}
            />

            <div className="mb-3 mt-6 text-[11px] uppercase tracking-wider text-zinc-500">
                Alternativas
            </div>
            <AlternativeEditor
                alts={q.alternatives || []}
                answer={q.answer}
                onAltsChange={(alts) => update({ alternatives: alts })}
                onAnswerChange={(ans) => update({ answer: ans })}
                qid={q.qid}
            />

            <div className="mt-5 flex items-center gap-2 text-sm text-zinc-400">
                <span>Gabarito:</span>
                <select
                    data-testid={`edit-answer-${q.qid}`}
                    value={q.answer || ""}
                    onChange={(e) => update({ answer: e.target.value || null })}
                    className="rounded-md border border-zinc-800 bg-zinc-950 px-2 py-1 text-sm font-semibold text-emerald-300 outline-none"
                >
                    <option value="" className="bg-zinc-950">
                        —
                    </option>
                    {["A", "B", "C", "D", "E"].map((k) => (
                        <option key={k} value={k} className="bg-zinc-950">
                            {k}
                        </option>
                    ))}
                </select>
            </div>
        </article>
    );
};

export default EditableQuestionCard;