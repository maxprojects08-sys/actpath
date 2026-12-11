"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Check, HelpCircle, Loader2, Store, Wrench } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { AuditProfilePayload, DemoItem, FactReason, IntakeResponse, Role } from "@/lib/types";
import type { Subject } from "./App";
import { DemoIcon } from "./icons";
import { Button, ErrorNote, cx } from "./ui";

const PROFILE_KEYS: (keyof AuditProfilePayload)[] = [
  "annex_iii_areas", "annex_iii_points", "annex_i_product", "annex_i_non_safety_only_use", "annex_i_failure_endangers_safety",
  "annex_i_conformity_assessment_only_non_safety_risks", "possible_prohibited_practices", "direct_human_interaction",
  "generates_synthetic_content", "emotion_recognition", "biometric_categorisation", "public_interest_text", "uses_gpai_model",
  "provides_gpai_model", "uses_third_party_gpai_model", "gpai_systemic_risk", "exception_no_significant_risk",
  "exception_no_material_influence", "exception_task_codes", "profiles_natural_persons", "deployer_is_public_body",
  "deployer_is_employer", "used_at_workplace", "deployer_provides_public_services", "affected_person_explanation_trigger",
  "human_final_decision",
];

/** The graph's own summary of a listed use, up to its first clause break; never cut mid-sentence. */
function clauseText(summary: string): string {
  return summary.split(";")[0].trim();
}

function Why({ reason }: { reason: FactReason }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-4">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="inline-flex items-center gap-1 text-[13px] text-ink-3 hover:text-ink">
        <HelpCircle className="size-3.5" aria-hidden /> Why?
      </button>
      <AnimatePresence>
        {open && (
          <motion.p initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden text-[13.5px] leading-relaxed text-ink-2">
            <span className="block pt-1.5">{reason.text} <span className="font-mono text-[11.5px] text-ink-3">{reason.article}</span></span>
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
}

type QuestionId = "area" | "use" | "role" | "profiles" | "human";
interface Choice { value: string; label: string; hint?: string; icon?: typeof Wrench }

function Choices({ choices, value, onPick }: { choices: Choice[]; value: string | null; onPick: (v: string) => void }) {
  return (
    <div className="mt-7 grid grid-cols-1 gap-3" role="radiogroup">
      {choices.map(({ value: v, label, hint, icon: Icon }, i) => (
        <motion.button key={v} role="radio" aria-checked={value === v} onClick={() => onPick(v)}
          initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.04 * i }}
          className={cx("flex items-center gap-4 rounded-2xl bg-card px-5 py-4 text-left text-[16.5px] font-medium ring-1 transition-all",
            value === v ? "ring-2 ring-ink" : "ring-line hover:ring-ink-3")}>
          <span className={cx("grid size-8 shrink-0 place-items-center rounded-full text-[14px] font-semibold", value === v ? "bg-gold text-ink" : "bg-line-2 text-ink-2")}>
            {Icon ? <Icon className="size-4" aria-hidden /> : value === v ? <Check className="size-4" aria-hidden /> : String.fromCharCode(65 + i)}
          </span>
          <span className="min-w-0 flex-1">
            {label}
            {hint && <span className="mt-0.5 block text-[14px] font-normal leading-snug text-ink-2">{hint}</span>}
          </span>
        </motion.button>
      ))}
    </div>
  );
}

export default function Wizard({ judge, initialText = "", onDone, onCancel }: { judge: boolean; initialText?: string; onDone: (s: Subject) => void; onCancel: () => void }) {
  const [step, setStep] = useState(0);
  const [text, setText] = useState(initialText);
  const [examples, setExamples] = useState<DemoItem[]>([]);
  const [intake, setIntake] = useState<IntakeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [role, setRole] = useState<Role | null>(null);
  const [points, setPoints] = useState<string[]>([]);
  const [profiles, setProfiles] = useState<boolean | null>(null);
  const [humanDecides, setHumanDecides] = useState<boolean | null>(null);
  const [guessed, setGuessed] = useState(false);
  const [usePicked, setUsePicked] = useState(false);
  const [area, setArea] = useState<string | null>(null);

  useEffect(() => { api.demos().then((d) => setExamples(d.demos.slice(1, 7))).catch(() => undefined); }, []);
  // "Why we ask" is the summary of the graph node each answer feeds, not text written in the app.
  const [reasons, setReasons] = useState<Record<string, FactReason>>({});
  useEffect(() => { api.intakeReasons().then((r) => setReasons(r.reasons)).catch(() => undefined); }, []);

  // At most three questions, one per screen. Facts the description already settled are not asked again.
  const [queue, setQueue] = useState<QuestionId[]>([]);
  const [at, setAt] = useState(0);

  const analyse = async (input = text) => {
    setLoading(true); setError(null);
    try {
      const result = await api.intake(input.trim());
      setIntake(result);
      const facts = result.suggested_facts as Record<string, unknown>;
      const detectedRole = (facts.role as Role | null) ?? null;
      const detectedPoints = (facts.annex_iii_points as string[]) ?? [];
      const detectedProfiling = facts.profiles_natural_persons === true;
      setRole(detectedRole);
      // Nothing is pre-selected: a guessed use is only kept once the person picks it.
      setPoints([]);
      setProfiles(detectedProfiling ? true : null);
      setHumanDecides(null); setUsePicked(false);
      const next: QuestionId[] = [];
      // Always ask: a missed keyword must never hide the listed uses. Without a keyword hit the nearest uses are offered.
      setGuessed(detectedPoints.length > 0);
      setArea(null);
      next.push(detectedPoints.length > 0 ? "use" : "area");
      if (!detectedRole || facts.role_unclear) next.push("role");
      if (!detectedProfiling) next.push("profiles");
      next.push("human");
      // A fact left open here is asked on the result page only if it changes the answer.
      setQueue(next.slice(0, 3)); setAt(0);
      setStep(1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally { setLoading(false); }
  };

  // Text typed on the home page goes straight to the first question.
  const started = useRef(false);
  useEffect(() => {
    if (started.current || initialText.trim().length < 12) return;
    started.current = true;
    void analyse(initialText);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const profile = useMemo<AuditProfilePayload>(() => {
    const facts = (intake?.suggested_facts ?? {}) as Record<string, unknown>;
    const out: Record<string, unknown> = {};
    for (const key of PROFILE_KEYS) if (key in facts) out[key] = facts[key];
    return {
      ...(out as AuditProfilePayload),
      system_name: text.trim().split(/[.,;]/)[0].slice(0, 60) || "My AI system",
      system_description: text.trim(),
      intended_purpose: text.trim(),
      role,
      ...(role ? { role_unclear: false } : {}),
      annex_iii_points: points,
      profiles_natural_persons: profiles === true,
      human_final_decision: humanDecides,
    };
  }, [intake, text, role, points, profiles, humanDecides]);

  const finish = () => onDone({ input: { profile }, name: "Your AI system", description: text.trim() });
  // Finish on the next render, once the last answer is in the profile.
  const [finishing, setFinishing] = useState(false);
  useEffect(() => { if (finishing) { setFinishing(false); finish(); } }); // eslint-disable-line react-hooks/exhaustive-deps

  const detectedCodes = ((intake?.suggested_facts as Record<string, unknown> | undefined)?.annex_iii_points as string[] | undefined) ?? [];
  const allSuggestions = intake?.annex_iii_points ?? [];
  const suggestions = guessed
    ? allSuggestions.filter((p) => detectedCodes.includes(p.point_code)).slice(0, 3)
    : allSuggestions.filter((p) => p.area === area);
  // Areas in the Act's own order, named by the graph.
  const areas = [...allSuggestions].sort((a, b) => a.point_code.localeCompare(b.point_code, "en", { numeric: true }))
    .reduce<string[]>((list, p) => (p.area && !list.includes(p.area) ? [...list, p.area] : list), []);
  const pickArea = (v: string) => {
    setUsePicked(true);
    if (v === "none") { setArea(null); setPoints([]); setQueue((q) => q.filter((id) => id !== "use")); return; }
    const inArea = allSuggestions.filter((p) => p.area === v);
    setArea(v);
    if (inArea.length === 1) { setPoints([inArea[0].point_code]); setQueue((q) => q.filter((id) => id !== "use")); return; }
    setPoints([]);
    setQueue((q) => (q.includes("use") ? q : [...q.slice(0, at + 1), "use", ...q.slice(at + 1)]));
  };
  const current = queue[at];
  const advance = () => setTimeout(() => { if (at + 1 < queue.length) setAt(at + 1); else setFinishing(true); }, 220);

  const question: { title: string; choices: Choice[]; value: string | null; pick: (v: string) => void; reason?: FactReason } | null =
    current === "area" ? {
      title: "Is it used in any of these areas?",
      choices: [...areas.map((a) => ({ value: a, label: a })), { value: "none", label: "None of these" }],
      value: usePicked ? (area ?? "none") : null,
      pick: pickArea,
    } : current === "use" ? {
      title: guessed ? "What is it mainly used for?" : "Which of these is closest?",
      choices: [...suggestions.map((s) => guessed
        ? { value: s.point_code, label: clauseText(s.description || s.title), hint: s.area }
        : { value: s.point_code, label: clauseText(s.description || s.title) }), { value: "none", label: "None of these" }],
      value: guessed ? (usePicked ? (points[0] ?? "none") : null) : (points[0] ?? null),
      pick: (v) => { setUsePicked(true); setPoints(v === "none" ? [] : [v]); },
    } : current === "role" ? {
      title: "Who are you?",
      choices: [{ value: "provider", label: "We build it or sell it", icon: Wrench }, { value: "deployer", label: "We use someone else's AI", icon: Store }],
      value: role,
      pick: (v) => setRole(v as Role),
    } : current === "profiles" ? {
      title: "Does it score or rate individual people?",
      choices: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }],
      value: profiles === null ? null : profiles ? "yes" : "no",
      pick: (v) => setProfiles(v === "yes"),
      reason: reasons.profiles_natural_persons,
    } : current === "human" ? {
      title: "Does a person make the final decision?",
      choices: [{ value: "yes", label: "Yes, a person decides" }, { value: "no", label: "No, the AI decides" }, { value: "unsure", label: "Not sure" }],
      value: humanDecides === null ? null : humanDecides ? "yes" : "no",
      pick: (v) => setHumanDecides(v === "unsure" ? null : v === "yes"),
      reason: reasons.human_final_decision,
    } : null;

  return (
    <div className="mx-auto max-w-2xl px-5 pt-10 sm:px-8">
      <div className="flex items-center justify-between gap-4">
        {step === 0 ? <span className="text-[13px] text-ink-3">Step 1</span> : (
          <div className="flex items-center gap-1.5" aria-label={`Question ${at + 1} of ${queue.length}`}>
            {queue.map((q, i) => <span key={q} className={cx("h-1.5 rounded-full transition-all", i < at ? "w-6 bg-ink" : i === at ? "w-10 bg-gold" : "w-6 bg-line")} />)}
            <span className="ml-2 text-[13px] text-ink-3">{at + 1}/{queue.length}</span>
          </div>
        )}
        <button onClick={onCancel} className="text-[14px] text-ink-3 hover:text-ink">Cancel</button>
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={step === 0 ? "describe" : current} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -16 }} transition={{ duration: 0.2 }} className="mt-10">
          {step === 0 && loading && initialText && (
            <section className="grid place-items-center py-24 text-ink-2" aria-live="polite">
              <Loader2 className="size-7 animate-spin text-gold" aria-hidden />
              <p className="mt-4 text-[16px]">Reading your description…</p>
            </section>
          )}
          {step === 0 && !(loading && initialText) && (
            <section>
              <h1 className="display text-[34px] font-semibold leading-tight sm:text-[40px]">What does your AI do?</h1>
              <label htmlFor="describe" className="sr-only">Describe your AI system</label>
              <textarea
                id="describe"
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && text.trim().length >= 12) void analyse(); }}
                rows={4}
                placeholder="e.g. It reads job applications and ranks candidates for interview."
                className="mt-6 w-full resize-none rounded-2xl bg-card p-4 text-[16px] leading-relaxed ring-1 ring-line placeholder:text-ink-3 focus:outline-none focus:ring-2 focus:ring-gold"
              />
              <div className="mt-3 flex flex-wrap gap-2">
                {examples.slice(0, 4).map((ex) => (
                  <button key={ex.id} onClick={() => setText(ex.description)} className="inline-flex items-center gap-2 rounded-full bg-card py-1.5 pl-2.5 pr-3.5 text-[13px] text-ink-2 ring-1 ring-line hover:ring-ink-3">
                    <DemoIcon id={ex.id} className="size-3.5 text-ink-3" />{ex.title}
                  </button>
                ))}
              </div>
              {error && <div className="mt-4"><ErrorNote message={error} onRetry={() => void analyse()} /></div>}
              <div className="mt-8 flex justify-end">
                <Button onClick={() => void analyse()} disabled={text.trim().length < 12 || loading}>
                  {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null} Continue <ArrowRight className="size-4" aria-hidden />
                </Button>
              </div>
            </section>
          )}

          {step === 1 && question && (
            <section>
              <h1 className="display text-[30px] font-semibold leading-tight sm:text-[36px]">{question.title}</h1>
              <Choices choices={question.choices} value={question.value} onPick={(v) => { question.pick(v); advance(); }} />
              {judge && current === "use" && intake && (
                <p className="mt-3 font-mono text-[11.5px] text-ink-3">
                  {suggestions.map((s) => `${s.point_code} ${s.confidence.toFixed(2)}`).join(" · ")} · indexes: {intake.matching.index_names_used.join(", ")}
                </p>
              )}
              {question.reason && <Why reason={question.reason} />}
              <div className="mt-8 flex justify-between">
                <Button variant="ghost" onClick={() => (at > 0 ? setAt(at - 1) : setStep(0))}><ArrowLeft className="size-4" aria-hidden /> Back</Button>
                {question.value !== null && <Button variant="secondary" onClick={() => (at + 1 < queue.length ? setAt(at + 1) : finish())}>{at + 1 < queue.length ? "Next" : "See result"} <ArrowRight className="size-4" aria-hidden /></Button>}
              </div>
            </section>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
