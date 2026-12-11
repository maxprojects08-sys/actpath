"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { AuditProfilePayload, DemoItem, IntakeResponse, PointSuggestion, Role } from "@/lib/types";
import type { Subject, Understood } from "./App";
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

type QuestionId = "area" | "use" | "role";
interface Choice { value: string; label: string; hint?: string }

/** Big answer rows. The marker is a path node: hollow until chosen, gold when chosen. */
function Choices({ choices, value, onPick, labelledBy, expand, compact, autoFocus, className }: {
  choices: Choice[]; value: string | null; onPick: (v: string) => void; labelledBy: string;
  /** Shown right under the chosen row: a follow-up that belongs to that answer, on the same screen. */
  expand?: React.ReactNode; compact?: boolean; autoFocus?: boolean; className?: string;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const current = Math.max(0, choices.findIndex((c) => c.value === value));
  const onKey = (e: React.KeyboardEvent, i: number) => {
    const d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    refs.current[(i + d + choices.length) % choices.length]?.focus();
  };
  // Two to four answers are big rows you can't miss; a longer list is a ruled list, like a table of contents.
  const list = compact || choices.length > 4;
  useEffect(() => { if (autoFocus) refs.current[current]?.focus({ preventScroll: true }); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className={cx(className ?? "mt-8 lg:mt-1", "grid grid-cols-1", list ? "gap-2" : "gap-3")} role="radiogroup" aria-labelledby={labelledBy}>
      {choices.map(({ value: v, label, hint }, i) => {
        const on = value === v;
        if (list) return (
          <Fragment key={v}>
            <button ref={(el) => { refs.current[i] = el; }} role="radio" aria-checked={on}
              tabIndex={i === current ? 0 : -1} onKeyDown={(e) => onKey(e, i)} onClick={() => onPick(v)}
              className={cx("glass flex items-center gap-4 rounded-control px-5 py-3.5 text-left transition-colors duration-300 hover:bg-white/[0.06]",
                on && "spectrum")}>
              <Marker on={on} />
              <span className="min-w-0 flex-1">
                <span className={cx("block text-[16.5px] leading-snug sm:text-[18px]", on ? "font-semibold text-ink" : "font-medium text-ink-2")}>{label}</span>
                {hint && <span className="mt-1 block font-mono text-[12.5px] uppercase tracking-[0.12em] text-gold">{hint}</span>}
              </span>
            </button>
            {on && expand}
          </Fragment>
        );
        return (
          <button key={v} ref={(el) => { refs.current[i] = el; }} role="radio" aria-checked={on}
            tabIndex={i === current ? 0 : -1} onKeyDown={(e) => onKey(e, i)} onClick={() => onPick(v)}
            className={cx("glass flex min-h-[72px] items-start gap-4 rounded-[20px] px-5 py-5 text-left transition-colors duration-300 hover:bg-white/[0.06] sm:px-7",
              on && "spectrum")}>
            <span className="mt-[3px]"><Marker on={on} /></span>
            <span className="min-w-0 flex-1">
              <span className={cx("block text-[18px] font-semibold leading-snug sm:text-[21px]", on ? "text-ink" : "text-ink-2")}>{label}</span>
              {hint && <span className="mt-1.5 block text-[14.5px] leading-snug text-ink-3 sm:text-[15.5px]">{hint}</span>}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/** The answer marker: a hollow ring, or a glossy gold orb once chosen. */
function Marker({ on }: { on: boolean }) {
  return (
    <span aria-hidden className="grid size-[22px] shrink-0 place-items-center">
      {on ? <span className="orb orb-gold size-[18px]" /> : <span className="size-[18px] rounded-full border-2 border-white/30" />}
    </span>
  );
}

/** Progress as a short path: passed nodes ink, the current one gold, the rest hollow. */
function Progress({ count, at }: { count: number; at: number }) {
  return (
    <div className="flex items-center gap-3">
      <div aria-hidden className="flex items-center">
        {Array.from({ length: count }).map((_, i) => (
          <span key={i} className="flex items-center">
            {i > 0 && <span className={cx("h-[3px] w-8 rounded-full transition-colors duration-300 sm:w-12", i <= at ? "bg-gold" : "bg-white/15")} />}
            <span className={cx("size-3.5 rounded-full transition-colors duration-300",
              i <= at ? "orb orb-gold" : "border-2 border-white/25")} />
          </span>
        ))}
      </div>
      <span className="label tnum">{count === 1 ? "One question" : `Question ${at + 1} of ${count}`}</span>
    </div>
  );
}


/** Confidence at or above this is treated as understood from the text and not asked again. */
const SURE = 0.8;

/** Short plain labels for the facts the reader can pick up. Legal names and citations come from the API. */
const ROLE_LABEL: Record<string, string> = { provider: "You build it or sell it", deployer: "You use someone else's AI" };
const FLAG_LABEL: [string, string][] = [
  ["direct_human_interaction", "People interact with it directly"],
  ["generates_synthetic_content", "It generates or alters content"],
  ["emotion_recognition", "It recognises emotions"],
  ["biometric_categorisation", "It sorts people by biometric data"],
  ["used_at_workplace", "It is used at work"],
  ["deployer_is_public_body", "A public body uses it"],
  ["profiles_natural_persons", "It scores or rates people"],
  ["provides_gpai_model", "You provide a general-purpose AI model"],
  ["uses_gpai_model", "It is built on a general-purpose AI model"],
  ["annex_i_product", "It is part of a regulated product"],
];

const capital = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
/** Small counts read as words: "two questions", not "2 questions". */
const countWord = (n: number) => ["no", "one", "two", "three", "four"][n] ?? String(n);
/**
 * The words a reason quotes: "Matched phrase: we use" gives "we use". A bare code such as
 * "emotion_workplace_or_school" is not words from the text, so it gives nothing.
 */
const phraseOf = (reason: unknown) => {
  if (typeof reason !== "string") return undefined;
  const words = reason.replace(/^Matched phrases?:\s*/i, "").trim().replace(/^["'“‘]|["'”’]$/g, "");
  if (!words || /^[a-z0-9]+(_[a-z0-9]+)+$/i.test(words)) return undefined;
  return words;
};

/**
 * A plain name for a listed use, from the graph: the first search term the graph stores for that point
 * ("recruitment", "emotion recognition"), else the start of its official summary.
 */
function plainUse(point: PointSuggestion | undefined, code: string, facts: Record<string, unknown>): string {
  const near = (facts.nearby_annex_iii_points as { point_code: string; search_text?: string }[] | undefined)?.find((p) => p.point_code === code);
  const term = near?.search_text?.split(";")[0].trim();
  if (term) return capital(term);
  return (point?.description || point?.title || code).split(/[;,]/)[0].trim();
}

interface Topic { id: string; label: string; phrase?: string }

/** The everyday subject the text is about ("Email spam filtering"), when the engine names one. Read defensively. */
function readTopics(facts: Record<string, unknown>, reasons: Record<string, string>): Topic[] {
  const raw = facts.topics;
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((t): Topic[] => {
    if (!t || typeof t !== "object") return [];
    const { id, label, phrase } = t as Record<string, unknown>;
    if (typeof id !== "string" || typeof label !== "string" || !label.trim()) return [];
    return [{ id, label: label.trim(), phrase: (typeof phrase === "string" && phrase.trim()) || phraseOf(reasons[`topic:${id}`]) }];
  });
}

/** Facts that can lift an AI above minimal risk: Article 5, Annex III, Annex I, Article 50 and general-purpose AI. */
const LEGAL_FLAGS = ["annex_i_product", "direct_human_interaction", "generates_synthetic_content", "emotion_recognition",
  "biometric_categorisation", "public_interest_text", "provides_gpai_model", "uses_gpai_model"];
function hasLegalSignal(facts: Record<string, unknown>): boolean {
  const listed = (k: string) => Array.isArray(facts[k]) && (facts[k] as unknown[]).length > 0;
  return listed("possible_prohibited_practices") || listed("annex_iii_points") || LEGAL_FLAGS.some((k) => facts[k] === true);
}

/** "Email spam filtering" reads as "email spam filtering" mid-sentence; "GPT chatbots" keeps its capital. */
const midSentence = (t: string) => (/^[A-Z][a-z]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t);

interface Mark { start: number; end: number; n: number; first: boolean }

/** Lower case, curly quotes straightened, so "Employees’" in the text matches "employees'" in a reason. */
const fold = (t: string) => t.toLowerCase().replace(/[‘’]/g, "'").replace(/[“”]/g, '"');
const isWordChar = (c: string | undefined) => !!c && /[\p{L}\p{N}]/u.test(c);

/** Every whole-word place a phrase occurs; a reason listing several phrases ("a; b") is split. */
function spans(text: string, phrase: string): [number, number][] {
  const hay = fold(text);
  const find = (needle: string) => {
    const out: [number, number][] = [];
    const n = fold(needle).replace(/\s+/g, " ").trim();
    if (n.length < 2) return out;
    for (let i = hay.indexOf(n); i >= 0; i = hay.indexOf(n, i + 1)) {
      const whole = !isWordChar(hay[i - 1]) && !isWordChar(hay[i + n.length]);
      if (whole) out.push([i, i + n.length]);
    }
    return out;
  };
  const direct = find(phrase);
  if (direct.length) return direct;
  return phrase.split(/[;,|]/).flatMap((part) => find(part));
}

/**
 * Where each understood phrase sits in the person's own sentence. All occurrences are marked; the
 * first carries the note number. Where phrases overlap, the longer one wins; a fact whose words sit
 * entirely inside another mark keeps its note in the list, quoted, instead of a mark.
 */
function locate(text: string, facts: Understood[]): Mark[] {
  const candidates = facts.flatMap((f, i) => (f.phrase ? spans(text, f.phrase).map(([start, end]) => ({ start, end, n: i + 1 })) : []))
    .sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));
  const kept: Omit<Mark, "first">[] = [];
  for (const c of candidates) {
    if (kept.some((m) => c.start < m.end && c.end > m.start)) continue;
    kept.push(c);
  }
  kept.sort((a, b) => a.start - b.start);
  const seen = new Set<number>();
  return kept.map((m) => { const first = !seen.has(m.n); seen.add(m.n); return { ...m, first }; });
}

/**
 * "What we understood": the person's sentence, annotated like a careful reader would, with numbered
 * marks that point to the plain fact each phrase settled. Facts found without a phrase follow.
 */
function Reading({ text, facts: given, onEdit, judge, confidence, remaining, clear }: {
  text: string; facts: Understood[]; onEdit: (f: Understood) => void; judge: boolean;
  confidence: (f: Understood) => number | undefined; remaining: number; clear: boolean;
}) {
  const reduce = useReducedMotion();
  // The marks are drawn in one by one once the reading is shown: the answer to pressing Check.
  const [shown, setShown] = useState(false);
  useEffect(() => { const t = setTimeout(() => setShown(true), 30); return () => clearTimeout(t); }, []);
  // Number the notes in reading order: facts found in the sentence first, by where they appear.
  const firstAt = new Map(locate(text, given).filter((m) => m.first).map((m) => [given[m.n - 1].key, m.start]));
  // Topics lead, in the engine's order (most specific first); then facts in reading order.
  const facts = [...given].sort((a, b) => Number(b.kind === "topic") - Number(a.kind === "topic")
    || (a.kind === "topic" && b.kind === "topic" ? given.indexOf(a) - given.indexOf(b) : 0)
    || (firstAt.get(a.key) ?? Infinity) - (firstAt.get(b.key) ?? Infinity));
  const topic = facts.find((f) => f.kind === "topic");
  const marks = locate(text, facts);
  const marked = new Set(marks.map((m) => m.n));
  const [hot, setHot] = useState<number | null>(null);
  const parts: React.ReactNode[] = [];
  let last = 0;
  marks.forEach((m, i) => {
    if (m.start > last) parts.push(text.slice(last, m.start));
    parts.push(
      <mark key={`${m.n}-${m.start}`} onMouseEnter={() => setHot(m.n)} onMouseLeave={() => setHot(null)}
        style={{
          textDecorationColor: shown ? "var(--color-gold)" : "transparent",
          transition: reduce ? undefined : `text-decoration-color 350ms ease-out ${150 + i * 180}ms, background-color 150ms`,
        }}
        className={cx("rounded-md px-0.5 text-ink underline decoration-2 underline-offset-[7px] [box-decoration-break:clone] transition-colors", hot === m.n ? "bg-gold/30" : "bg-gold/15")}>
        {text.slice(m.start, m.end)}
      </mark>,
      m.first ? <sup key={`n${m.n}`} className="tnum ml-0.5 font-mono text-[12px] font-medium text-gold">{m.n}</sup> : null,
    );
    last = m.end;
  });
  if (last < text.length) parts.push(text.slice(last));
  const settled = facts.length;

  return (
    <section aria-labelledby="reading-title">
      <h2 id="reading-title" className="label">What we understood</h2>
      <p className="mt-3 text-[19px] font-medium leading-[1.55] text-ink-2 sm:mt-4 sm:text-[26px] sm:leading-[1.6]">{parts}</p>
      {settled === 0 ? (
        <p className="mt-4 max-w-[44ch] text-[15px] leading-relaxed text-ink-2">
          Nothing in your description matched what the Act looks at. {capital(countWord(remaining))} {remaining === 1 ? "question" : "questions"} will fill the gaps.
        </p>
      ) : (
        <>
          <ol className="mt-6 grid gap-2">
            {facts.map((f, i) => {
              const n = i + 1;
              const c = confidence(f);
              return (
                <li key={f.key} onMouseEnter={() => setHot(n)} onMouseLeave={() => setHot(null)}
                  className={cx("grid grid-cols-[22px_1fr_auto] items-baseline gap-x-3 rounded-control border px-4 py-3 transition-colors duration-300",
                    f.kind === "topic" ? "border-gold/40 bg-gold/[0.08]" : "border-line bg-white/[0.03]", hot === n && "bg-gold/15")}>
                  <span className="tnum font-mono text-[13px] font-medium text-gold">{marked.has(n) ? n : ""}</span>
                  <span className="min-w-0 text-[15.5px] leading-snug sm:text-[16.5px]">
                    {f.kind === "topic"
                      ? <span className="text-ink-2">{f === topic ? <>You&rsquo;re talking about </> : <>Also </>}
                          <span className="font-semibold text-gold">{midSentence(f.label)}</span>
                          {f.phrase && <span className="text-ink-3"> (&ldquo;{f.phrase}&rdquo;)</span>}</span>
                      : <span className="font-medium text-ink">{f.label}</span>}
                    {f.cite && <span className="cite ml-1.5 whitespace-nowrap text-[14px] text-ink-3">{f.cite}</span>}
                    {f.detail && <span className="block text-[13.5px] text-ink-2">{f.detail}</span>}
                    {!marked.has(n) && f.phrase && f.kind !== "topic" && <span className="block text-[13px] text-ink-3">From the words &ldquo;{f.phrase}&rdquo;</span>}
                    {judge && c !== undefined && <span className="block font-mono text-[11.5px] text-ink-3 sm:ml-1.5 sm:inline">{c.toFixed(2)}</span>}
                  </span>
                  {f.edit ? (
                    <button onClick={() => onEdit(f)} className="inline-flex min-h-6 items-center rounded-tag text-[13.5px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink"
                      aria-label={`Change: ${f.label}`}>Change</button>
                  ) : <span />}
                </li>
              );
            })}
          </ol>
          {clear && (
            <p className="mt-4 rounded-control border border-risk-ok/40 bg-risk-ok-soft px-4 py-3 text-[15.5px] leading-relaxed text-ink">
              In principle, {topic ? midSentence(topic.label) : "this"} raises no problem under the AI Act: nothing here matches a banned
              practice or a use the Act lists as high-risk. Unless your answers change that, it is likely minimal risk.
              <span className="mt-1 block text-[13.5px] text-ink-3">Legal information, not legal advice.</span>
            </p>
          )}
          <p className="mt-3 text-[14px] text-ink-3">
            {remaining === 0 ? "Your description covered everything."
              : remaining === 1 ? "Only one question left: your description covered the rest."
                : `${capital(countWord(remaining))} questions left: your description covered the rest.`}
          </p>
        </>
      )}
    </section>
  );
}

export default function Wizard({ judge, initialText = "", initialRole, onDone, onCancel }: {
  judge: boolean; initialText?: string; initialRole?: Role; onDone: (s: Subject) => void; onCancel: () => void;
}) {
  const [step, setStep] = useState(0);
  const [text, setText] = useState(initialText);
  const [examples, setExamples] = useState<DemoItem[]>([]);
  const [intake, setIntake] = useState<IntakeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [role, setRole] = useState<Role | null>(null);
  const [roleFromText, setRoleFromText] = useState(false);
  const [points, setPoints] = useState<string[]>([]);
  const [detected, setDetected] = useState<string[]>([]);
  const [usePicked, setUsePicked] = useState(false);
  // "None of these" on the list of uses counts only once the person chose it; nothing is pre-chosen there.
  const [pointNone, setPointNone] = useState(false);
  // In the calm case the areas are one tap away, behind "Yes".
  const [showAreas, setShowAreas] = useState(false);
  const [area, setArea] = useState<string | null>(null);

  useEffect(() => { api.demos().then((d) => setExamples(d.demos.slice(1, 7))).catch(() => undefined); }, []);
  const reduce = useReducedMotion();
  const [draftKey, setDraftKey] = useState(0);

  // At most three questions, one per screen, and only the ones that can change the answer: what it is
  // used for (a confirmation when the text named one use) and who you are (when the text did not say).
  // Facts the description settled are shown as understood, and can be changed, but are not asked again.
  const [queue, setQueue] = useState<QuestionId[]>([]);
  const [at, setAt] = useState(0);

  const analyse = async (input = text) => {
    setText(input);
    setLoading(true); setError(null);
    try {
      const result = await api.intake(input.trim());
      setIntake(result);
      const facts = result.suggested_facts as Record<string, unknown>;
      const conf = (facts.fact_confidence ?? {}) as { role?: number; annex_iii_points?: Record<string, number> };
      // A role picked on the home page wins over a role read from the text.
      const sureRole = initialRole ?? (facts.role && !facts.role_unclear && (conf.role ?? 1) >= SURE ? (facts.role as Role) : null);
      const sureUses = ((facts.annex_iii_points as string[]) ?? []).filter((c) => (conf.annex_iii_points?.[c] ?? 1) >= SURE);
      setRole(sureRole); setRoleFromText(!!sureRole);
      setDetected(sureUses);
      // A known everyday topic and nothing the Act looks at: the area answer is pre-set to "none of these",
      // so confirming it is one tap.
      const calm = readTopics(facts, (facts.fact_reasons ?? {}) as Record<string, string>).length > 0 && !hasLegalSignal(facts);
      // One clear use: pre-select it so confirming is one tap. Several: the person picks.
      setPoints(sureUses.length === 1 ? sureUses : []);
      setUsePicked(sureUses.length === 1 || calm);
      setPointNone(false); setShowAreas(false);
      setArea(null);
      const next: QuestionId[] = [sureUses.length > 0 ? "use" : "area"];
      if (!sureRole) next.push("role");
      setQueue(next); setAt(0);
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

  const facts = useMemo(() => (intake?.suggested_facts ?? {}) as Record<string, unknown>, [intake]);
  const reasons = useMemo(() => (facts.fact_reasons ?? {}) as Record<string, string>, [facts]);
  const allSuggestions = useMemo(() => intake?.annex_iii_points ?? [], [intake]);

  // Everything the text settled, in reading order of importance, with the phrase that settled it.
  const understood = useMemo<Understood[]>(() => {
    if (!intake) return [];
    const out: Understood[] = readTopics(facts, reasons).slice(0, 3)
      .map((t) => ({ key: `topic-${t.id}`, label: t.label, phrase: t.phrase, kind: "topic" as const }));
    if (roleFromText && role) out.push({ key: "role", label: ROLE_LABEL[role] ?? role, phrase: initialRole === role ? undefined : phraseOf(reasons.role), edit: "role" });
    for (const code of detected) {
      const point = allSuggestions.find((p) => p.point_code === code);
      out.push({ key: `use-${code}`, label: plainUse(point, code, facts), cite: point?.title, phrase: phraseOf(reasons[`Annex III ${code}`]), edit: "use" });
    }
    for (const code of (facts.possible_prohibited_practices as string[] | undefined) ?? []) {
      const key = Object.keys(reasons).find((k) => k.endsWith(`: ${code}`));
      const phrase = phraseOf(key ? reasons[key] : undefined);
      out.push({ key: `ban-${code}`, label: "May be a banned practice", cite: key?.split(":")[0], phrase: phrase && phrase !== code ? phrase : undefined });
    }
    for (const [key, label] of FLAG_LABEL) if (facts[key] === true) out.push({ key, label, phrase: phraseOf(reasons[key]) });
    return out;
  }, [intake, initialRole, facts, reasons, role, roleFromText, detected, allSuggestions]);

  const profile = useMemo<AuditProfilePayload>(() => {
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
      profiles_natural_persons: facts.profiles_natural_persons === true,
      human_final_decision: (facts.human_final_decision as boolean | null | undefined) ?? null,
    };
  }, [facts, text, role, points]);

  const finish = () => onDone({ input: { profile }, name: "Your AI system", description: text.trim(), understood });
  // Finish on the next render, once the last answer is in the profile.
  const [finishing, setFinishing] = useState(false);
  useEffect(() => { if (finishing) { setFinishing(false); finish(); } }); // eslint-disable-line react-hooks/exhaustive-deps

  const guessed = detected.length > 0;
  // The text named a topic and nothing the Act looks at, and no answer has said otherwise.
  const clear = intake !== null && readTopics(facts, reasons).length > 0 && !hasLegalSignal(facts) && points.length === 0 && area === null;
  const suggestions = guessed
    ? allSuggestions.filter((p) => detected.includes(p.point_code)).slice(0, 3)
    : allSuggestions.filter((p) => p.area === area);
  // Areas in the Act's own order, named by the graph.
  const areas = [...allSuggestions].sort((a, b) => a.point_code.localeCompare(b.point_code, "en", { numeric: true }))
    .reduce<string[]>((list, p) => (p.area && !list.includes(p.area) ? [...list, p.area] : list), []);
  const current = queue[at];

  /** Ask (again) about a fact: jump to its question, or add it after the current one. */
  const ask = (id: QuestionId) => {
    const target: QuestionId = id === "use" ? (queue.includes("use") ? "use" : "area") : id;
    const i = queue.indexOf(target);
    if (i >= 0) { setAt(i); return; }
    if (id === "role") setRoleFromText(false);
    setQueue((q) => [...q.slice(0, at + 1), target, ...q.slice(at + 1)]);
    setAt(at + 1);
  };
  /** "It's something else": swap the confirmation for the full list of areas. */
  const somethingElse = () => {
    setDetected([]); setPoints([]); setUsePicked(false); setArea(null);
    setQueue((q) => q.map((id) => (id === "use" ? "area" : id)));
  };
  /** The uses the Act lists in one area, closest to the description first. */
  const usesIn = (a: string | null) => allSuggestions.filter((p) => p.area === a).sort((x, y) => y.confidence - x.confidence);
  /**
   * Picking an area answers the question when the area has one listed use. When it has several, they open
   * right under the area, on the same screen: area and use are one question, not two.
   * Returns whether the answer is complete (so the wizard can move on).
   */
  const pickArea = (v: string) => {
    setUsePicked(true); setPointNone(false);
    if (v === "areas") { setShowAreas(true); setUsePicked(false); return false; }
    setQueue((q) => q.filter((id) => id !== "use"));
    if (v === "none") { setArea(null); setPoints([]); return true; }
    const inArea = usesIn(v);
    setArea(v);
    setPoints(inArea.length === 1 ? [inArea[0].point_code] : []);
    return inArea.length === 1;
  };
  const pickUse = (v: string) => { setUsePicked(true); setPointNone(v === "none"); setPoints(v === "none" ? [] : [v]); };
  // Move on after a pick, reading the queue as it is once the pick has been applied (a pick can add a question).
  const [stepping, setStepping] = useState(false);
  const advance = () => setTimeout(() => setStepping(true), 220);
  useEffect(() => {
    if (!stepping) return;
    setStepping(false);
    if (at + 1 < queue.length) setAt(at + 1); else setFinishing(true);
  }, [stepping, at, queue.length]);

  const confirming = current === "use" && guessed && detected.length === 1;
  const only = detected.length === 1 ? allSuggestions.find((p) => p.point_code === detected[0]) : undefined;
  const onlyLabel = detected.length === 1 ? plainUse(only, detected[0], facts) : "";

  // The uses of the chosen area, shown under it. The closest one to the description is marked, when the
  // match is clearly ahead of the rest, so the first text still shapes this answer.
  const areaUses = current === "area" && area ? usesIn(area) : [];
  const nearest = areaUses.length > 1 && areaUses[0].confidence >= 0.5 && areaUses[0].confidence - areaUses[1].confidence >= 0.05 ? areaUses[0].point_code : null;
  const useStep = areaUses.length > 1 ? (
    <div className="ml-3 border-l border-gold/40 py-2 pl-3 sm:ml-6 sm:pl-6">
      <p id="wizard-use" className="label mb-3">Which use in this area?</p>
      <Choices key={area} compact autoFocus={points.length === 0 && !pointNone} className="" labelledBy="wizard-use" value={points[0] ?? (pointNone ? "none" : null)}
        onPick={(v) => { pickUse(v); advance(); }}
        choices={[...areaUses.map((s) => ({ value: s.point_code, label: (s.description || s.title).split(";")[0].trim(), hint: s.point_code === nearest ? "Closest to what you wrote" : undefined })),
          { value: "none", label: "None of these" }]} />
    </div>
  ) : null;
  const complete = !(current === "area" && areaUses.length > 1 && points.length === 0 && !pointNone);

  const question: { title: string; choices: Choice[]; value: string | null; pick: (v: string) => boolean | void; note?: string } | null =
    current === "area" && clear && !showAreas ? {
      title: "Is it used in an area the Act lists as high-risk? We read it as no.",
      choices: [
        { value: "none", label: "No", hint: "Nothing in your description points to one" },
        { value: "areas", label: "Yes, show me the areas" },
      ],
      value: usePicked ? "none" : null,
      pick: pickArea,
    } : current === "area" ? {
      title: showAreas ? "Which area is it used in?"
        : understood.some((f) => f.kind !== "topic") ? "Is it also used in any of these areas?" : "Is it used in any of these areas?",
      choices: [...areas.map((a) => ({ value: a, label: a })), { value: "none", label: "None of these" }],
      value: area ?? (usePicked ? "none" : null),
      pick: pickArea,
    } : confirming ? {
      title: `We read this as ${onlyLabel.charAt(0).toLowerCase() + onlyLabel.slice(1)}. Is that right?`,
      choices: [
        { value: detected[0], label: "Yes, that's it", hint: [only?.description?.split(";")[0].trim(), only?.title].filter(Boolean).join(", ") },
        { value: "else", label: "No, it's something else" },
        { value: "none", label: "None of the uses the Act lists" },
      ],
      value: usePicked ? (points[0] ?? "none") : null,
      pick: (v) => { if (v === "else") { somethingElse(); return; } setUsePicked(true); setPoints(v === "none" ? [] : [v]); },
    } : current === "use" ? {
      title: guessed ? "Which of these is it mainly used for?" : "Which of these is closest?",
      choices: [...suggestions.map((s) => guessed
        ? { value: s.point_code, label: (s.description || s.title).split(";")[0].trim(), hint: s.area }
        : { value: s.point_code, label: (s.description || s.title).split(";")[0].trim() }), { value: "none", label: "None of these" }],
      value: points[0] ?? (pointNone ? "none" : null),
      pick: pickUse,
    } : current === "role" ? {
      title: "Did you build it, or do you use it?",
      choices: [{ value: "provider", label: ROLE_LABEL.provider }, { value: "deployer", label: ROLE_LABEL.deployer }],
      value: role,
      pick: (v) => { setRole(v as Role); },
    } : null;

  // Move focus to each new question so keyboard and screen-reader users land on it.
  const headingRef = useCallback((el: HTMLHeadingElement | null) => { el?.focus({ preventScroll: true }); }, []);
  const back = () => {
    if (current === "area" && clear && showAreas) { setShowAreas(false); setUsePicked(true); return; }
    if (at > 0) setAt(at - 1); else setStep(0);
  };
  const describing = step === 0 && !(loading && initialText);
  const confidence = (f: Understood) => {
    const conf = (facts.fact_confidence ?? {}) as Record<string, unknown>;
    if (f.key === "role") return conf.role as number | undefined;
    if (f.key.startsWith("use-")) return (conf.annex_iii_points as Record<string, number> | undefined)?.[f.key.slice(4)];
    if (f.key.startsWith("ban-")) return (conf.possible_prohibited_practices as Record<string, number> | undefined)?.[f.key.slice(4)];
    const v = conf[f.key];
    return typeof v === "number" && v > 0 ? v : undefined;
  };

  return (
    <div className="mx-auto max-w-[1920px] px-4 pt-6 sm:px-8 sm:pt-8 lg:px-16">
      <div className="flex min-h-8 items-center justify-between gap-4">
        {step === 1 && queue.length > 0 ? <Progress count={queue.length} at={at} /> : <span />}
        <button onClick={onCancel} className="inline-flex min-h-6 items-center rounded-tag text-[14.5px] text-ink-2 underline decoration-transparent underline-offset-4 hover:text-ink hover:decoration-ink-3">Cancel</button>
      </div>

      {step === 0 && (
        <div className="mt-8 sm:mt-12">
          {loading && initialText && (
            <section aria-live="polite" aria-busy="true" className="max-w-[760px]">
              <p className="label">Reading your description</p>
              <blockquote className="relative mt-6 max-w-[62ch] pl-7">
                <span aria-hidden className="absolute inset-y-1 left-0 w-[3px] overflow-hidden rounded-full bg-white/10">
                  <span className="block h-1/3 w-full animate-[thread_1.1s_ease-in-out_infinite] bg-gold shadow-[0_0_12px_#f5b915]" />
                </span>
                <span className="display block text-[30px] leading-[1.15] text-ink sm:text-[48px]">{text || initialText}</span>
              </blockquote>
            </section>
          )}
          {describing && (
            <section className="grid grid-cols-1 gap-x-12 lg:grid-cols-12">
              <h1 className="display text-[44px] leading-[1] text-ink sm:text-[72px] lg:col-span-5">What does your AI <span className="text-gold">do?</span></h1>
              <div className="mt-8 lg:col-span-7 lg:mt-3"><AskBox key={draftKey} initial={text} onAsk={(t) => void analyse(t)} busy={loading} submitLabel="Check" size="md" rows={2} />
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
        </div>
      )}

      {step === 1 && (
        <div className="mt-6 grid grid-cols-1 gap-x-16 gap-y-10 sm:mt-10 lg:grid-cols-12">
          <h1 className="sr-only">Check an AI</h1>
          <div className="glass self-start p-5 sm:p-8 lg:sticky lg:top-40 lg:col-span-5">
            <Reading text={text} facts={understood} judge={judge} confidence={confidence} remaining={queue.length - at} clear={clear}
              onEdit={(f) => f.edit && ask(f.edit as QuestionId)} />
            <button onClick={() => setStep(0)} className="mt-3 inline-flex min-h-6 items-center rounded-tag text-[14px] text-ink-2 underline decoration-line underline-offset-4 hover:text-ink hover:decoration-ink">Edit the description</button>
          </div>
          <AnimatePresence mode="wait" initial={false}>
            <motion.section key={current} className="lg:col-span-7"
              initial={reduce ? false : { opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={reduce ? { opacity: 0 } : { opacity: 0, x: -12 }}
              transition={{ duration: 0.18, ease: [0.2, 0.7, 0.2, 1] }}>
              {question && (
                <>
                  <h2 id="wizard-q" ref={headingRef} tabIndex={-1} className="display text-[34px] leading-[1.02] text-ink focus-visible:outline-none sm:text-[56px]">{question.title}</h2>
                  <div className="mt-6">
                    <Choices labelledBy="wizard-q" choices={question.choices} value={question.value} expand={useStep}
                      onPick={(v) => { if (question.pick(v) !== false && v !== "else") advance(); }} />
                  </div>
                  {judge && current === "use" && intake && (
                    <p className="mt-3 font-mono text-[12px] leading-relaxed text-ink-3">
                      Match scores: {suggestions.map((s) => `${s.point_code} ${s.confidence.toFixed(2)}`).join(", ")}. Indexes: {intake.matching.index_names_used.join(", ")}.
                    </p>
                  )}
                  <div className="mt-10 flex items-center justify-between">
                    <Button variant="ghost" className="-ml-3" onClick={back}>Back</Button>
                    {question.value !== null && complete && (
                      <Button onClick={() => (at + 1 < queue.length ? setAt(at + 1) : finish())}>{at + 1 < queue.length ? "Next" : "See result"}</Button>
                    )}
                  </div>
                </>
              )}
            </motion.section>
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
