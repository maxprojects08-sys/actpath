import { Bot, Building2, CreditCard, FileText, GraduationCap, Mail, Megaphone, ScanFace, Sparkles, UserSearch, Vote } from "lucide-react";

const MAP: Record<string, typeof Bot> = {
  "recruitment-screening": UserSearch,
  "ambiguous-hiring-role": UserSearch,
  "customer-support-chatbot": Bot,
  "biometric-policing-scenario": ScanFace,
  "school-exam-emotion-monitoring": GraduationCap,
  "credit-scoring": CreditCard,
  "cv-formatting-tool": FileText,
  "deepfake-generator-for-public-interest-content": Megaphone,
  "electoral-microtargeting": Vote,
  "spam-filter": Mail,
  "general-purpose-ai-model-provider": Sparkles,
};

export function DemoIcon({ id, className = "size-5" }: { id: string; className?: string }) {
  const Icon = MAP[id] ?? Building2;
  return <Icon className={className} aria-hidden strokeWidth={1.75} />;
}
