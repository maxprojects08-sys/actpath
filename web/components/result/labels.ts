// Short UI names for the graph's node labels. These name kinds of thing, not legal content.
export const KIND: Record<string, string> = {
  AnnexIIIPoint: "Listed use", AnnexIIIArea: "Area", RiskCategory: "Risk class", Obligation: "Duty", Role: "Role",
  Article: "Article", ApplicationDate: "Applies from", Profiling: "Profiling rule", Exception: "Exception", LegalVersion: "Law version",
  TextParagraph: "Official text", TextArticle: "Official text", TextPoint: "Official text", TextAnnex: "Official text", Penalty: "Penalty",
  VoluntaryCode: "Voluntary code", ProhibitedPractice: "Prohibited practice", ModelCategory: "Model type",
  ExceptionCondition: "Condition", ExceptionTask: "Qualifying task", Transition: "Transition", Scope: "Scope", ScopeCondition: "Scope condition",
};

export function kindOf(type: string) {
  return KIND[type] ?? type.replace(/([a-z])([A-Z])/g, "$1 $2");
}
