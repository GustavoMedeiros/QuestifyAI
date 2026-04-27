import React, { useCallback, useEffect, useMemo, useState } from "react";
import "@/App.css";
import { Loader2, ArrowLeft, Pencil, Save, X, Check } from "lucide-react";
import { Toaster, toast } from "sonner";
import { Dropzone } from "@/components/Dropzone";
import { HistorySidebar } from "@/components/HistorySidebar";
import { QuestionCard } from "@/components/QuestionCard";
import { EditableQuestionCard } from "@/components/EditableQuestionCard";
import { ExportMenu } from "@/components/ExportMenu";
import { JsonPreview } from "@/components/JsonPreview";
import {
    createExtraction,
    listExtractions,
    getExtraction,
    deleteExtraction,
    patchExtraction,
} from "@/lib/api";

const DIFFICULTIES = [
    { key: "easy", label: "Fácil" },
    { key: "medium", label: "Médio" },
    { key: "hard", label: "Difícil" },
];

const defaultForm = () => ({
    subject: "",
    topic: "",
    difficulty: "medium",
    year: new Date().getFullYear(),
    source: "",
});

function UploadView({ onSubmitted }) {
    const [file, setFile] = useState(null);
    const [form, setForm] = useState(defaultForm());
    const [loading, setLoading] = useState(false);

    const update = (k, v) => setForm((prev) => ({ ...prev, [k]: v }));

    const canSubmit = !!file && !loading;

    const submit = async (e) => {
        e.preventDefault();
        if (!canSubmit) return;
        setLoading(true);
        const t = toast.loading("Enviando PDF…");
        try {
            const initial = await createExtraction({ file, ...form });
            toast.success("Upload aceito · processando em background", {
                id: t,
                duration: 4000,
            });
            onSubmitted(initial);
        } catch (err) {
            console.error(err);
            toast.error("Falha ao iniciar o upload. Tente novamente.", { id: t });
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="mx-auto w-full max-w-3xl px-6 py-12 md:py-20">
            <div className="mb-10">
                <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-zinc-800 bg-zinc-950/60 px-3 py-1 text-xs text-zinc-400">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                    Uso interno · Academia Atena
                </div>
                <h1
                    data-testid="page-title"
                    className="font-display text-4xl font-bold tracking-tight text-white sm:text-5xl md:text-6xl"
                >
                    PDF → Questões{" "}
                    <span className="text-zinc-500">JSON</span>
                </h1>
                <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-zinc-400">
                    Envie uma prova em PDF e receba um JSON estruturado: enunciado,
                    imagens posicionadas, alternativas A–E e gabarito.
                </p>
            </div>

            <form
                onSubmit={submit}
                className="rounded-2xl border border-zinc-800/80 bg-zinc-950/30 p-6 md:p-8"
            >
                <div className="mb-5 flex items-center justify-between border-b border-zinc-800/70 pb-3">
                    <div className="text-[11px] uppercase tracking-wider text-zinc-500">
                        Metadados das questões
                    </div>
                </div>

                <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                    <Field label="Matéria (subject)">
                        <input
                            data-testid="form-subject"
                            type="text"
                            value={form.subject}
                            onChange={(e) => update("subject", e.target.value)}
                            placeholder="Química"
                            className={fieldCls}
                        />
                    </Field>
                    <Field label="Assunto (topic)">
                        <input
                            data-testid="form-topic"
                            type="text"
                            value={form.topic}
                            onChange={(e) => update("topic", e.target.value)}
                            placeholder="Isótopos"
                            className={fieldCls}
                        />
                    </Field>
                    <Field label="Dificuldade">
                        <select
                            data-testid="form-difficulty"
                            value={form.difficulty}
                            onChange={(e) => update("difficulty", e.target.value)}
                            className={fieldCls}
                        >
                            {DIFFICULTIES.map((d) => (
                                <option key={d.key} value={d.key} className="bg-zinc-950">
                                    {d.label}
                                </option>
                            ))}
                        </select>
                    </Field>
                    <Field label="Ano da prova">
                        <input
                            data-testid="form-year"
                            type="number"
                            value={form.year}
                            onChange={(e) => update("year", e.target.value)}
                            className={fieldCls}
                        />
                    </Field>
                    <div className="md:col-span-2">
                        <Field label="Fonte (opcional)">
                            <input
                                data-testid="form-source"
                                type="text"
                                value={form.source}
                                onChange={(e) => update("source", e.target.value)}
                                placeholder="ENEM 2024 · Lista interna · UFMG"
                                className={fieldCls}
                            />
                        </Field>
                    </div>
                </div>

                <div className="mt-8">
                    <div className="mb-2.5 text-[11px] uppercase tracking-wider text-zinc-500">
                        Arquivo
                    </div>
                    <Dropzone file={file} onFile={setFile} disabled={loading} />
                </div>

                <div className="mt-8 flex items-center justify-between">
                    <div className="text-xs text-zinc-500">
                        {loading ? "Enviando PDF…" : "Pronto para processar"}
                    </div>
                    <button
                        type="submit"
                        data-testid="form-submit"
                        disabled={!canSubmit}
                        className="inline-flex items-center gap-2 rounded-lg bg-white px-5 py-2.5 text-sm font-medium text-black transition-colors enabled:hover:bg-zinc-200 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500"
                    >
                        {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                        {loading ? "Extraindo…" : "Extrair questões"}
                    </button>
                </div>
            </form>
        </div>
    );
}

const fieldCls =
    "w-full rounded-lg border border-zinc-800 bg-zinc-950/80 px-3.5 py-2.5 text-sm text-zinc-100 outline-none transition-colors placeholder:text-zinc-600 focus:border-zinc-600 focus:ring-1 focus:ring-zinc-600";

const Field = ({ label, children }) => (
    <label className="block">
        <span className="mb-1.5 block text-[11px] uppercase tracking-wider text-zinc-500">
            {label}
        </span>
        {children}
    </label>
);

function ProcessingView({ extraction, onBack }) {
    const [startedAt] = useState(() => Date.now());
    const [elapsed, setElapsed] = useState(0);

    useEffect(() => {
        const i = setInterval(() => setElapsed(Math.floor((Date.now() - startedAt) / 1000)), 1000);
        return () => clearInterval(i);
    }, [startedAt]);

    return (
        <div className="mx-auto w-full max-w-2xl px-6 py-16 md:py-24">
            <button
                type="button"
                data-testid="processing-back"
                onClick={onBack}
                className="mb-10 inline-flex items-center gap-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-200"
            >
                <ArrowLeft className="h-4 w-4" />
                voltar
            </button>

            <div
                data-testid="processing-state"
                className="rounded-2xl border border-zinc-800 bg-zinc-950/30 p-8 md:p-12"
            >
                <div className="flex items-start gap-5">
                    <div className="relative">
                        <div className="h-12 w-12 rounded-full border border-zinc-800 bg-zinc-900" />
                        <Loader2 className="absolute left-3 top-3 h-6 w-6 animate-spin text-emerald-400" />
                    </div>
                    <div className="flex-1">
                        <div className="font-display text-xl font-semibold tracking-tight text-white md:text-2xl">
                            Processando seu PDF
                        </div>
                        <div className="mt-1 text-sm text-zinc-400">
                            Extraindo texto e imagens, depois enviando para o Gemini.
                            PDFs grandes podem levar alguns minutos.
                        </div>
                        <div className="mt-4 flex items-center gap-3 font-mono text-[12px] text-zinc-500">
                            <span data-testid="processing-elapsed">{elapsed}s</span>
                            <span className="text-zinc-700">·</span>
                            <span className="truncate">{extraction.filename}</span>
                            <span className="text-zinc-700">·</span>
                            <span>{extraction.id}</span>
                        </div>
                    </div>
                </div>

                <div className="mt-8 h-1 w-full overflow-hidden rounded-full bg-zinc-900">
                    <div className="h-full w-1/3 animate-pulse rounded-full bg-gradient-to-r from-emerald-500/40 to-emerald-400/80" />
                </div>

                <div className="mt-6 grid grid-cols-3 gap-3 text-[11px] uppercase tracking-wider text-zinc-500">
                    <div className="rounded-md border border-zinc-800/70 px-3 py-2">
                        <span className="text-emerald-400">●</span> upload
                    </div>
                    <div className="rounded-md border border-zinc-800/70 px-3 py-2">
                        <span className="text-emerald-400">●</span> extração
                    </div>
                    <div className="rounded-md border border-zinc-800/70 px-3 py-2">
                        <span className="text-emerald-400 motion-safe:animate-pulse">●</span> parsing
                    </div>
                </div>
            </div>

            <div className="mt-6 text-center text-xs text-zinc-600">
                Você pode fechar esta aba — o trabalho continua no servidor.
                Recarregue depois para ver o resultado.
            </div>
        </div>
    );
}


function ResultsView({ extraction, onBack, onUpdated }) {
    const [editing, setEditing] = useState(false);
    const [draft, setDraft] = useState(extraction.questions || []);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        setDraft(extraction.questions || []);
        setEditing(false);
    }, [extraction.id, extraction.questions]);

    const questions = editing ? draft : extraction.questions || [];

    const updateQuestion = (idx, next) =>
        setDraft((prev) => prev.map((q, i) => (i === idx ? next : q)));

    const save = async () => {
        setSaving(true);
        const t = toast.loading("Salvando alterações…");
        try {
            const updated = await patchExtraction(extraction.id, { questions: draft });
            toast.success("Questões atualizadas", { id: t });
            setEditing(false);
            onUpdated && onUpdated(updated);
        } catch (e) {
            console.error(e);
            toast.error("Falha ao salvar", { id: t });
        } finally {
            setSaving(false);
        }
    };

    const cancel = () => {
        setDraft(extraction.questions || []);
        setEditing(false);
    };

    return (
        <div className="mx-auto w-full max-w-4xl px-6 py-10 md:py-14">
            <div className="mb-8 flex items-center justify-between">
                <button
                    type="button"
                    data-testid="results-back"
                    onClick={onBack}
                    className="inline-flex items-center gap-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-200"
                >
                    <ArrowLeft className="h-4 w-4" />
                    voltar
                </button>
                <div className="flex items-center gap-2">
                    {!editing ? (
                        <>
                            <button
                                type="button"
                                data-testid="results-edit"
                                onClick={() => setEditing(true)}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-transparent px-3 py-2 text-sm text-zinc-300 transition-colors hover:bg-zinc-900"
                            >
                                <Pencil className="h-4 w-4" /> Editar
                            </button>
                            <ExportMenu extractionId={extraction.id} />
                        </>
                    ) : (
                        <>
                            <button
                                type="button"
                                data-testid="results-cancel"
                                onClick={cancel}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-transparent px-3 py-2 text-sm text-zinc-300 transition-colors hover:bg-zinc-900"
                            >
                                <X className="h-4 w-4" /> Cancelar
                            </button>
                            <button
                                type="button"
                                data-testid="results-save"
                                onClick={save}
                                disabled={saving}
                                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-medium text-emerald-950 transition-colors enabled:hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
                            >
                                {saving ? (
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                ) : (
                                    <Save className="h-4 w-4" />
                                )}
                                Salvar
                            </button>
                        </>
                    )}
                </div>
            </div>

            <div className="mb-8">
                <div className="inline-flex items-center gap-2 rounded-full border border-zinc-800 bg-zinc-950/60 px-3 py-1 text-xs text-zinc-400">
                    {extraction.filename}
                </div>
                <h2 className="mt-4 font-display text-2xl font-semibold tracking-tight text-white md:text-3xl">
                    {questions.length} {questions.length === 1 ? "questão" : "questões"}
                    {editing && (
                        <span className="ml-2 inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-300">
                            edição
                        </span>
                    )}
                </h2>
                <div className="mt-1 text-sm text-zinc-500">
                    {[
                        extraction.subject,
                        extraction.topic,
                        extraction.difficulty,
                        extraction.year,
                    ]
                        .filter(Boolean)
                        .join(" · ")}
                    {extraction.method && (
                        <span className="ml-2 rounded border border-zinc-800 px-1.5 py-0.5 font-mono text-[10px] text-zinc-500">
                            {extraction.method}
                        </span>
                    )}
                </div>
            </div>

            {questions.length === 0 && (
                <div className="rounded-xl border border-zinc-800 bg-zinc-950/40 p-8 text-center text-zinc-400">
                    Nenhuma questão foi identificada neste PDF.
                </div>
            )}

            <div className="space-y-6">
                {questions.map((q, i) =>
                    editing ? (
                        <EditableQuestionCard
                            key={`${q.qid}-${i}`}
                            q={q}
                            index={i}
                            onChange={(next) => updateQuestion(i, next)}
                        />
                    ) : (
                        <QuestionCard key={`${q.qid}-${i}`} q={q} index={i} />
                    ),
                )}
            </div>

            {!editing && questions.length > 0 && (
                <div className="mt-10">
                    <div className="mb-2.5 text-[11px] uppercase tracking-wider text-zinc-500">
                        Preview
                    </div>
                    <JsonPreview data={questions} />
                </div>
            )}
        </div>
    );
}

function App() {
    const [history, setHistory] = useState([]);
    const [loadingHistory, setLoadingHistory] = useState(true);
    const [active, setActive] = useState(null); // full extraction detail
    const [view, setView] = useState("upload"); // upload | results

    const refreshHistory = useCallback(async () => {
        try {
            const data = await listExtractions();
            setHistory(data || []);
        } catch (e) {
            console.error(e);
        } finally {
            setLoadingHistory(false);
        }
    }, []);

    useEffect(() => {
        refreshHistory();
    }, [refreshHistory]);

    const onSubmitted = (data) => {
        setActive(data);
        setView("results");
        setHistory((prev) => {
            if (prev.find((h) => h.id === data.id)) return prev;
            return [
                {
                    id: data.id,
                    filename: data.filename,
                    subject: data.subject,
                    topic: data.topic,
                    year: data.year,
                    difficulty: data.difficulty,
                    question_count: 0,
                    status: "processing",
                    method: null,
                    created_at: data.created_at,
                },
                ...prev,
            ];
        });
        refreshHistory();
    };

    useEffect(() => {
        if (!active || active.status !== "processing") return;
        let cancelled = false;
        const tick = async () => {
            try {
                const snap = await getExtraction(active.id);
                if (cancelled) return;
                setActive(snap);
                if (snap.status !== "processing") {
                    refreshHistory();
                    if (snap.status === "done") {
                        toast.success(`Concluído · ${snap.question_count} questões`);
                    } else if (snap.status === "empty") {
                        toast.error("Nenhuma questão identificada");
                    } else if (snap.status === "error") {
                        toast.error(`Falha: ${snap.error || "desconhecida"}`);
                    }
                }
            } catch (e) {
                console.error("[poll] error", e);
            }
        };
        const i = setInterval(tick, 2500);
        return () => {
            cancelled = true;
            clearInterval(i);
        };
    }, [active, refreshHistory]);

    const openItem = async (id) => {
        try {
            const data = await getExtraction(id);
            setActive(data);
            setView("results");
        } catch (e) {
            toast.error("Não foi possível carregar esta extração.");
        }
    };

    const deleteItem = async (id) => {
        try {
            await deleteExtraction(id);
            toast.success("Extração removida");
            if (active && active.id === id) {
                setActive(null);
                setView("upload");
            }
            refreshHistory();
        } catch (e) {
            toast.error("Falha ao excluir");
        }
    };

    const activeId = active?.id || null;

    return (
        <div className="ambient-bg App min-h-screen text-zinc-100">
            <Toaster
                theme="dark"
                position="top-right"
                toastOptions={{
                    style: {
                        background: "#09090b",
                        border: "1px solid #27272a",
                        color: "#fafafa",
                    },
                }}
            />
            <div className="flex h-screen w-full">
                <HistorySidebar
                    items={history}
                    activeId={activeId}
                    onOpen={openItem}
                    onNew={() => {
                        setActive(null);
                        setView("upload");
                    }}
                    onDelete={deleteItem}
                    loading={loadingHistory}
                />
                <main className="scrollbar-thin h-full flex-1 overflow-y-auto">
                    {view === "upload" && <UploadView onSubmitted={onSubmitted} />}
                    {view === "results" && active && active.status === "processing" && (
                        <ProcessingView
                            extraction={active}
                            onBack={() => setView("upload")}
                        />
                    )}
                    {view === "results" && active && active.status !== "processing" && (
                        <ResultsView
                            extraction={active}
                            onBack={() => setView("upload")}
                            onUpdated={(updated) => {
                                setActive(updated);
                                refreshHistory();
                            }}
                        />
                    )}
                </main>
            </div>
        </div>
    );
}

export default App;