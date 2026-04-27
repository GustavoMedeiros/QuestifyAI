import React from "react";
import { CheckCircle2 } from "lucide-react";
import { resolveAssetUrl } from "../lib/api";

const Badge = ({ children, testId }) => (
    <span
        data-testid={testId}
        className="inline-flex items-center rounded-full border border-zinc-800 bg-zinc-950/40 px-2.5 py-0.5 text-[11px] font-medium text-zinc-400"
    >
        {children}
    </span>
);

const StatementItem = ({ item }) => {
    if (item.type === "image") {
        return (
            <div className="my-4 overflow-hidden rounded-lg border border-zinc-800 bg-zinc-950/40 p-3">
                <img
                    src={resolveAssetUrl(item.value)}
                    alt="figura da questão"
                    className="mx-auto max-h-[420px] w-auto object-contain"
                    loading="lazy"
                />
                <div className="mt-2 text-center font-mono text-[10px] text-zinc-600">
                    {item.value}
                </div>
            </div>
        );
    }
    return (
        <p className="text-[15px] leading-relaxed text-zinc-300">{item.value}</p>
    );
};

const AlternativeRow = ({ alt, correct }) => {
    const base =
        "flex items-start gap-3 rounded-lg border px-4 py-3 transition-colors";
    const cls = correct
        ? `${base} border-emerald-500/30 bg-emerald-500/10 text-emerald-50`
        : `${base} border-zinc-800 bg-transparent text-zinc-300 hover:border-zinc-700`;
    return (
        <div data-testid={`alt-${alt.key}`} className={cls}>
            <span className="mt-0.5 w-5 shrink-0 font-mono text-sm font-semibold">
                {alt.key})
            </span>
            <span className="flex-1 text-[14.5px] leading-relaxed">{alt.text}</span>
            {correct && (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
            )}
        </div>
    );
};

export const QuestionCard = ({ q, index }) => {
    const number = q.number || index + 1;
    return (
        <article
            data-testid={`question-card-${number}`}
            className="rounded-2xl border border-zinc-800 bg-zinc-950/30 p-6 md:p-8"
        >
            <header className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div className="font-display text-sm font-medium tracking-wider text-zinc-200">
                    QUESTÃO {String(number).padStart(2, "0")}
                </div>
                <div className="flex flex-wrap gap-2">
                    {q.subject && <Badge testId={`badge-subject-${number}`}>{q.subject}</Badge>}
                    {q.topic && <Badge testId={`badge-topic-${number}`}>{q.topic}</Badge>}
                    {q.difficulty && (
                        <Badge testId={`badge-difficulty-${number}`}>{q.difficulty}</Badge>
                    )}
                    {q.year && <Badge testId={`badge-year-${number}`}>{q.year}</Badge>}
                </div>
            </header>

            <div className="space-y-3">
                {(q.statement || []).map((item, i) => (
                    <StatementItem key={i} item={item} />
                ))}
            </div>

            {q.alternatives && q.alternatives.length > 0 && (
                <div className="mt-6 space-y-2.5">
                    {q.alternatives.map((alt) => (
                        <AlternativeRow
                            key={alt.key}
                            alt={alt}
                            correct={q.answer && alt.key === q.answer}
                        />
                    ))}
                </div>
            )}

            <footer className="mt-6 flex items-center justify-between border-t border-zinc-800/70 pt-4">
                <div className="text-sm">
                    {q.answer ? (
                        <span className="text-emerald-400">
                            Gabarito: <span className="font-semibold text-emerald-300">{q.answer}</span>
                        </span>
                    ) : (
                        <span className="text-zinc-500">Gabarito: —</span>
                    )}
                </div>
                <div className="font-mono text-[11px] text-zinc-500">{q.qid}</div>
            </footer>
        </article>
    );
};

export default QuestionCard;