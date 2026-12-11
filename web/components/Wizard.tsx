"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Check, HelpCircle, Loader2, Store, Wrench } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { AuditProfilePayload, DemoItem, FactReason, IntakeResponse, Role } from "@/lib/types";
import type { Subject } from "./App";
import { DemoIcon } from "./icons";
import { Button, ErrorNote, Pill, cx } from "./ui";

const PROFILE_KEYS: (keyof AuditProfilePayload)[] = [
  "annex_iii_areas", "annex_iii_points", "annex_i_product", "annex_i_non_safety_only_use", "annex_i_failure_endangers_safety",
  "annex_i_conformity_assessment_only_non_safety_risks", "possible_prohibited_practices", "direct_human_interaction",
  "generates_synthetic_content", "emotion_recognition", "biometric_categorisation", "public_interest_text", "uses_gpai_model",
  "provides_gpai_model", "uses_third_party_gpai_model", "gpai_systemic_risk", "exception_no_significant_risk",
  "exception_no_material_influence", "exception_task_codes", "profiles_natural_persons", "deployer_is_public_body",
  "deployer_is_employer", "used_at_workplace", "deployer_provides_public_services", "affected_person_explanation_trigger",
  "human_final_decision",
];

const STEPS = ["Describe", "Your role", "Quick checks", "Result"];

function Stepper({ step }: { step: number }) {
  return (
    <ol className="flex items-center gap-2" aria-label="Progress">
      {STEPS.map((label, i) => (
        <li key={label} className="flex items-center gap-2" aria-current={i === step ? "step" : undefined}>
          <span className={cx(
            "grid size-7 place-items-center rounded-full text-[13px] font-semibold transition-colors",
            i < step ? "bg-ink text-white" : i === step ? "bg-gold text-ink" : "bg-line-2 text-ink-3",
          )}>
            {i < step ? <Check className="size-3.5" aria-hidden /> : i + 1}
          </span>
          <span className={cx("hidden text-[14px] sm:inline", i === step ? "font-medium text-ink" : "text-ink-3")}>{label}</span>
          {i < STEPS.length - 1 && <span className="mx-1 h-px w-6 bg-line sm:w-10" aria-hidden />}
        </li>
      ))}
    </ol>
  );
}

function Why({ reason }: { reason: FactReason }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-2">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="inline-flex items-center gap-1 text-[13px] text-ink-3 hover:text-ink">
        <HelpCircle className="size-3.5" aria-hidden /> Why we ask
      </button>
      <AnimatePresence>
        {open && (
          <motion.p initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden text-[13.5px] leading-relaxed text-ink-2">
            <span className="block pt-1.5">Your answer feeds this rule in the graph: {reason.text}</span>
            <span className="block pt-1 font-mono text-[11.5px] text-ink-3">{reason.article}</span>
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
}

function YesNo({ value, onChange, labels = ["Yes", "No"] }: { value: boolean | null; onChange: (v: boolean) => void; labels?: [string, string] }) {
  return (
    <div className="mt-3 flex gap-2" role="radiogroup">
      {[true, false].map((option, i) => (
        <button
          key={String(option)}
          role="radio"
          aria-checked={value === option}
          onClick={() => onChange(option)}
          className={cx("rounded-full px-4 py-1.5 text-[14px] ring-1 transition-colors", value === option ? "bg-ink text-white ring-ink" : "bg-card ring-line hover:ring-ink-3")}
        >
          {labels[i]}
        </button>
      ))}
    </div>
  );
}

export default function Wizard({ judge, onDone, onCancel }: { judge: boolean; onDone: (s: Subject) => void; onCancel: () => void }) {
  const [step, setStep] = useState(0);
  const [text, setText] = useState("");
  const [examples, setExamples] = useState<DemoItem[]>([]);
  const [intake, setIntake] = useState<IntakeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [role, setRole] = useState<Role | null>(null);
  const [points, setPoints] = useState<string[]>([]);
  const [profiles, setProfiles] = useState<boolean | null>(null);
  const [humanDecides, setHumanDecides] = useState<boolean | null>(null);

  useEffect(() => { api.demos().then((d) => setExamples(d.demos.slice(1, 7))).catch(() => undefined); }, []);
  // "Why we ask" is the summary of the graph node each answer feeds, not text written in the app.
  const [reasons, setReasons] = useState<Record<string, FactReason>>({});
  useEffect(() => { api.intakeReasons().then((r) => setReasons(r.reasons)).catch(() => undefined); }, []);

  const analyse = async () => {
    setLoading(true); setError(null);
    try {
      const result = await api.intake(text.trim());
      setIntake(result);
      const facts = result.suggested_facts as Record<string, unknown>;
      setRole((facts.role as Role | null) ?? null);
      setPoints((facts.annex_iii_points as string[]) ?? []);
      setProfiles(typeof facts.profiles_natural_persons === "boolean" && facts.profiles_natural_persons ? true : null);
      setStep(1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally { setLoading(false); }
  };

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
      annex_iii_points: points,
      profiles_natural_persons: profiles === true,
      human_final_decision: humanDecides,
    };
  }, [intake, text, role, points, profiles, humanDecides]);

  const finish = () => onDone({ input: { profile }, name: "Your AI system", description: text.trim() });
  const suggestions = intake?.annex_iii_points ?? [];

  return (
    <div className="mx-auto max-w-3xl px-5 pt-10 sm:px-8">
      <div className="flex items-center justify-between gap-4">
        <Stepper step={step} />
        <button onClick={onCancel} className="text-[14px] text-ink-3 hover:text-ink">Cancel</button>
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={step} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -16 }} transition={{ duration: 0.22 }} className="mt-10">
          {step === 0 && (
            <section>
              <h1 className="display text-[34px] font-semibold leading-tight sm:text-[40px]">What does your AI do?</h1>
              <p className="mt-2 text-[16px] text-ink-2">Two or three sentences in your own words. Mention who uses it and what it decides.</p>
              <label htmlFor="describe" className="sr-only">Describe your AI system</label>
              <textarea
                id="describe"
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={5}
                placeholder="For example: our software reads job applications, scores each candidate and suggests who to invite to an interview."
                className="mt-6 w-full resize-none rounded-2xl bg-card p-4 text-[16px] leading-relaxed ring-1 ring-line placeholder:text-ink-3 focus:outline-none focus:ring-2 focus:ring-gold"
              />
              <div className="mt-4">
                <div className="text-[13px] text-ink-3">Or start from an example</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {examples.map((ex) => (
                    <button key={ex.id} onClick={() => setText(ex.description)} className="inline-flex items-center gap-2 rounded-full bg-card py-1.5 pl-2.5 pr-3.5 text-[13.5px] ring-1 ring-line hover:ring-ink-3">
                      <DemoIcon id={ex.id} className="size-4 text-ink-3" />{ex.title}
                    </button>
                  ))}
                </div>
              </div>
              {error && <div className="mt-4"><ErrorNote message={error} onRetry={analyse} /></div>}
              <div className="mt-8 flex justify-end">
                <Button onClick={analyse} disabled={text.trim().length < 12 || loading}>
                  {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null} Continue <ArrowRight className="size-4" aria-hidden />
                </Button>
              </div>
            </section>
          )}

          {step === 1 && (
            <section>
              <h1 className="display text-[34px] font-semibold leading-tight sm:text-[40px]">Who are you in this story?</h1>
              <p className="mt-2 text-[16px] text-ink-2">Your duties depend on whether you make the AI or use it.</p>
              <div className="mt-6 grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Your role">
                {([
                  ["provider", Wrench, "We build it or sell it", "You develop the AI, or put it on the market under your name."],
                  ["deployer", Store, "We use someone else's AI", "You bought or licensed the tool and use it in your work."],
                ] as const).map(([value, Icon, title, body]) => (
                  <button key={value} role="radio" aria-checked={role === value} onClick={() => setRole(value)}
                    className={cx("rounded-2xl bg-card p-5 text-left ring-1 transition-all", role === value ? "ring-2 ring-ink" : "ring-line hover:ring-ink-3")}>
                    <span className={cx("grid size-10 place-items-center rounded-xl", role === value ? "bg-gold text-ink" : "bg-line-2 text-ink-2")}><Icon className="size-5" aria-hidden /></span>
                    <span className="mt-4 block text-[17px] font-medium">{title}</span>
                    <span className="mt-1 block text-[14px] text-ink-3">{body}</span>
                  </button>
                ))}
              </div>
              {intake && (intake.suggested_facts as Record<string, unknown>).role ? (
                <p className="mt-3 text-[13px] text-ink-3">Pre-selected from your description. Change it if it is wrong.</p>
              ) : null}
              <div className="mt-8 flex justify-between">
                <Button variant="ghost" onClick={() => setStep(0)}><ArrowLeft className="size-4" aria-hidden /> Back</Button>
                <Button onClick={() => setStep(2)} disabled={!role}>Continue <ArrowRight className="size-4" aria-hidden /></Button>
              </div>
            </section>
          )}

          {step === 2 && (
            <section>
              <h1 className="display text-[34px] font-semibold leading-tight sm:text-[40px]">Two quick checks</h1>
              <p className="mt-2 text-[16px] text-ink-2">These facts change the answer the most.</p>

              {suggestions.length > 0 && (
                <div className="mt-6 rounded-2xl bg-card p-5 ring-1 ring-line">
                  <div className="text-[14px] font-medium">This sounds like a use listed in the Act</div>
                  <p className="mt-1 text-[13.5px] text-ink-3">The search only suggests a match. The graph rules decide the risk class.</p>
                  <div className="mt-3 space-y-2">
                    {suggestions.slice(0, 3).map((s) => {
                      const on = points.includes(s.point_code);
                      const cand = intake?.matching.candidates.find((c) => c.point_code === s.point_code);
                      return (
                        <label key={s.point_code} className={cx("flex cursor-pointer items-start gap-3 rounded-xl p-3 ring-1 transition-colors", on ? "bg-gold-soft ring-gold/40" : "ring-line-2 hover:ring-line")}>
                          <input type="checkbox" checked={on} onChange={() => setPoints(on ? points.filter((p) => p !== s.point_code) : [...points, s.point_code])} className="mt-1 accent-[#16213b]" />
                          <span className="min-w-0 flex-1">
                            <span className="block text-[14.5px] font-medium">{s.title}</span>
                            <span className="block text-[13.5px] text-ink-2">{s.description}</span>
                            {judge && cand && (
                              <span className="mt-1.5 flex flex-wrap gap-1.5 font-mono text-[11.5px] text-ink-3">
                                <Pill className="bg-line-2">vector {cand.vector_score?.toFixed(3) ?? "n/a"}</Pill>
                                <Pill className="bg-line-2">full-text {cand.fulltext_score?.toFixed(2) ?? "n/a"}</Pill>
                                <Pill className="bg-line-2">rank {cand.combined_rank}</Pill>
                              </span>
                            )}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                  {judge && intake && <p className="mt-3 font-mono text-[11.5px] text-ink-3">indexes: {intake.matching.index_names_used.join(", ")}. {intake.matching.note}</p>}
                </div>
              )}

              <div className="mt-4 rounded-2xl bg-card p-5 ring-1 ring-line">
                <div className="text-[15px] font-medium">Does it build a picture of individual people?</div>
                <p className="mt-1 text-[13.5px] text-ink-3">For example scoring their skills, behaviour, reliability or personality.</p>
                <YesNo value={profiles} onChange={setProfiles} />
                {reasons.profiles_natural_persons && <Why reason={reasons.profiles_natural_persons} />}
              </div>
              <div className="mt-4 rounded-2xl bg-card p-5 ring-1 ring-line">
                <div className="text-[15px] font-medium">Does a person make the final decision?</div>
                <p className="mt-1 text-[13.5px] text-ink-3">A human reviews every case and can ignore what the AI suggests.</p>
                <YesNo value={humanDecides} onChange={setHumanDecides} />
                {reasons.human_final_decision && <Why reason={reasons.human_final_decision} />}
              </div>

              <div className="mt-8 flex justify-between">
                <Button variant="ghost" onClick={() => setStep(1)}><ArrowLeft className="size-4" aria-hidden /> Back</Button>
                <Button onClick={finish}>See my result <ArrowRight className="size-4" aria-hidden /></Button>
              </div>
            </section>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
