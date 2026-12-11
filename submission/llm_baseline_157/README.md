# 157-description LLM run: INVALID

All five runs (Gemini, GPT-6 Astra, Claude Haiku, Sonnet and Opus 5.5) were given the answer key (`llm_comparison_key_157.md`) in the same message as the prompt, by mistake. Opus said so explicitly. The scores are therefore not a baseline and must not be used anywhere (README, judge mode, video, Devpost).

To redo: open a new chat per model and paste only `llm_comparison_prompt_157.md`. Then run `python score157.py <names>`.
