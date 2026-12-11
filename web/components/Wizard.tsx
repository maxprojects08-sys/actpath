"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { AuditProfilePayload, DemoItem, FactReason, IntakeResponse, Role } from "@/lib/types";
import type { Subject } from "./App";
import AskBox from "./AskBox";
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
    <div className="mt-6">
      <button onClick={() => setOpen(!open)} aria-expanded={open}
        className="rounded-tag text-[14.5px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">
        {open ? "Hide why we ask" : "Why we ask"}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.2 }} className="overflow-hidden">
            <p className="mt-3 max-w-[62ch] border-l-2 border-line pl-4 text-[15px] leading-relaxed text-ink-2">
              {reason.text} <span className="cite whitespace-nowrap text-ink">{reason.article}</span>
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

type QuestionId = "area" | "use" | "role" | "profiles" | "human";
interface Choice { value: string; label: string; hint?: string }

/** Big answer rows. The marker is a path node: hollow until chosen, gold when chosen. */
function Choices({ choices, value, onPick, labelledBy }: { choices: Choice[]; value: string | null; onPick: (v: string) => void; labelledBy: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const current = Math.max(0, choices.findIndex((c) => c.value === value));
  const onKey = (e: React.KeyboardEvent, i: number) => {
    const d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    refs.current[(i + d + choices.length) % choices.length]?.focus();
  };
  // Two to four answers are big rows you can't miss; a longer list is a ruled list, like a table of contents.
  const list = choices.length > 4;
  return (
    <div className={cx("mt-8 grid grid-cols-1 lg:mt-1", list ? "border-t border-line" : "gap-2.5")} role="radiogroup" aria-labelledby={labelledBy}>
      {choices.map(({ value: v, label, hint }, i) => {
        const on = value === v;
        if (list) return (
          <button key={v} ref={(el) => { refs.current[i] = el; }} role="radio" aria-checked={on}
            tabIndex={i === current ? 0 : -1} onKeyDown={(e) => onKey(e, i)} onClick={() => onPick(v)}
            className={cx("flex items-start gap-4 border-b border-line px-3 py-3.5 text-left transition-colors duration-150 hover:bg-card",
              on && "bg-card")}>
            <span aria-hidden className={cx("mt-[3px] grid size-[18px] shrink-0 place-items-center rounded-full border-2 transition-colors duration-150",
              on ? "border-ink bg-ink" : "border-ink-3/70 bg-card")}>
              <span className={cx("size-2 rounded-full bg-gold transition-transform duration-150", on ? "scale-100" : "scale-0")} />
            </span>
            <span className={cx("min-w-0 flex-1 text-[16.5px] leading-snug", on ? "font-semibold" : "font-medium")}>{label}</span>
          </button>
        );
        return (
          <button key={v} ref={(el) => { refs.current[i] = el; }} role="radio" aria-checked={on}
            tabIndex={i === current ? 0 : -1} onKeyDown={(e) => onKey(e, i)} onClick={() => onPick(v)}
            className={cx("flex min-h-[60px] items-start gap-4 rounded-control bg-card px-4 py-4 text-left transition-[box-shadow,background-color] duration-150 sm:px-5",
              on ? "shadow-[inset_0_0_0_2px_var(--color-ink)]" : "shadow-[inset_0_0_0_1px_var(--color-line)] hover:shadow-[inset_0_0_0_1px_var(--color-ink-3)]")}>
            <span aria-hidden className={cx("mt-[5px] grid size-[18px] shrink-0 place-items-center rounded-full border-2 transition-colors duration-150",
              on ? "border-ink bg-ink" : "border-ink-3/70 bg-card")}>
              <span className={cx("size-2 rounded-full transition-transform duration-150", on ? "scale-100 bg-gold" : "scale-0 bg-gold")} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-[17px] font-medium leading-snug sm:text-[18px]">{label}</span>
              {hint && <span className="mt-1 block text-[14.5px] leading-snug text-ink-3">{hint}</span>}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/** Progress as a short path: passed nodes ink, the current one gold, the rest hollow. */
function Progress({ count, at }: { count: number; at: number }) {
  return (
    <div className="flex items-center gap-3">
      <div aria-hidden className="flex items-center">
        {Array.from({ length: count }).map((_, i) => (
          <span key={i} className="flex items-center">
            {i > 0 && <span className={cx("h-[2px] w-7 transition-colors duration-200 sm:w-10", i <= at ? "bg-ink" : "bg-line")} />}
            <span className={cx("size-3 rounded-full border-2 transition-colors duration-200",
              i < at ? "border-ink bg-ink" : i === at ? "border-gold bg-gold" : "border-line bg-paper")} />
          </span>
        ))}
      </div>
      <span className="tnum text-[14px] text-ink-2">Question {at + 1} of {count}</span>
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
  const reduce = useReducedMotion();
  const [draftKey, setDraftKey] = useState(0);
  // "Why we ask" is the summary of the graph node each answer feeds, not text written in the app.
  const [reasons, setReasons] = useState<Record<string, FactReason>>({});
  useEffect(() => { api.intakeReasons().then((r) => setReasons(r.reasons)).catch(() => undefined); }, []);

  // At most three questions, one per screen. Facts the description already settled are not asked again.
  const [queue, setQueue] = useState<QuestionId[]>([]);
  const [at, setAt] = useState(0);

  const analyse = async (input = text) => {
    setText(input);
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
      choices: [{ value: "provider", label: "We build it or sell it" }, { value: "deployer", label: "We use someone else's AI" }],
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

  // Move focus to each new question so keyboard and screen-reader users land on it.
  const headingRef = useCallback((el: HTMLHeadingElement | null) => { el?.focus({ preventScroll: true }); }, []);
  const back = () => (at > 0 ? setAt(at - 1) : setStep(0));
  const describing = step === 0 && !(loading && initialText);

  return (
    <div className="mx-auto max-w-6xl px-5 pt-8 sm:px-8 sm:pt-12">
      <div className="flex min-h-8 items-center justify-between gap-4">
        {step === 1 && queue.length > 0 ? <Progress count={queue.length} at={at} /> : <span />}
        <button onClick={onCancel} className="rounded-tag text-[14.5px] text-ink-2 underline decoration-transparent underline-offset-4 hover:text-ink hover:decoration-ink-3">Cancel</button>
      </div>

      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={step === 0 ? "describe" : current}
          initial={reduce ? false : { opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={reduce ? { opacity: 0 } : { opacity: 0, x: -12 }}
          transition={{ duration: 0.18, ease: [0.2, 0.7, 0.2, 1] }} className="mt-8 sm:mt-12">
          {step === 0 && loading && initialText && (
            <section aria-live="polite" aria-busy="true" className="max-w-[760px]">
              <p className="text-[15px] text-ink-2">Reading your description</p>
              <blockquote className="relative mt-4 max-w-[62ch] pl-6">
                <span aria-hidden className="absolute inset-y-1 left-0 w-[2px] overflow-hidden bg-line">
                  <span className="block h-1/3 w-full animate-[thread_1.1s_ease-in-out_infinite] bg-gold" />
                </span>
                <span className="display block text-[24px] leading-snug sm:text-[28px]">{text || initialText}</span>
              </blockquote>
            </section>
          )}
          {describing && (
            <section className="grid grid-cols-1 gap-x-12 lg:grid-cols-12">
              <h1 className="display text-[36px] font-semibold leading-[1.04] tracking-[-0.015em] sm:text-[52px] lg:col-span-5">What does your AI do?</h1>
              <div className="mt-7 lg:col-span-7 lg:mt-2"><AskBox key={draftKey} initial={text} onAsk={(t) => void analyse(t)} busy={loading} submitLabel="Continue" />
              {examples.length > 0 && (
                <p className="mt-5 text-[14.5px] leading-relaxed text-ink-2">
                  <span className="text-ink-3">Start from an example: </span>
                  {examples.slice(0, 4).map((ex, i, list) => (
                    <span key={ex.id}>
                      <button onClick={() => { setText(ex.description); setDraftKey((k) => k + 1); }}
                        className="rounded-tag text-ink underline decoration-line underline-offset-[5px] hover:decoration-ink">{ex.title}</button>
                      {i < list.length - 1 ? ", " : ""}
                    </span>
                  ))}
                </p>
              )}
              {error && <div className="mt-6"><ErrorNote message={error} onRetry={() => void analyse()} /></div>}
              </div>
            </section>
          )}

          {step === 1 && question && (
            <section className="grid grid-cols-1 gap-x-12 lg:grid-cols-12">
              <div className="self-start lg:sticky lg:top-24 lg:col-span-5">
                <h1 id="wizard-q" ref={headingRef} tabIndex={-1} className="display text-[32px] font-semibold leading-[1.06] tracking-[-0.015em] focus-visible:outline-none sm:text-[46px]">{question.title}</h1>
                {text && (
                  <blockquote className="display mt-6 hidden max-w-[40ch] border-l-2 border-gold pl-4 text-[17px] leading-relaxed text-ink-2 lg:block">
                    <span className="sr-only">Your description: </span>{text}
                  </blockquote>
                )}
              </div>
              <div className="lg:col-span-7">
              <Choices labelledBy="wizard-q" choices={question.choices} value={question.value} onPick={(v) => { question.pick(v); advance(); }} />
              {judge && current === "use" && intake && (
                <p className="mt-3 font-mono text-[12px] leading-relaxed text-ink-3">
                  Match scores: {suggestions.map((s) => `${s.point_code} ${s.confidence.toFixed(2)}`).join(", ")}. Indexes: {intake.matching.index_names_used.join(", ")}.
                </p>
              )}
              {question.reason && <Why reason={question.reason} />}
              <div className="mt-10 flex items-center justify-between border-t border-line pt-5">
                <Button variant="ghost" className="-ml-3" onClick={back}>Back</Button>
                {question.value !== null && (
                  <Button onClick={() => (at + 1 < queue.length ? setAt(at + 1) : finish())}>{at + 1 < queue.length ? "Next" : "See result"}</Button>
                )}
              </div>
              </div>
            </section>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
